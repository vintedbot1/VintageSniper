import os
import sqlite3
from datetime import datetime, timezone
from urllib.parse import quote_plus

import pandas as pd
import requests
import streamlit as st

DB_PATH = os.getenv("DB_PATH", "vintagesniper.db")

# November profile based on the user's supplied Kleidio sales summary.
PRIORITY_CATEGORIES = ["Sweatshirts", "Hoodies", "Daunenjacken", "Strick", "Trackpants"]
LOW_PRIORITY_ITEMS = [
    "Stone Island Sweatshirt",
    "Ralph Lauren Polo",
    "Carhartt-Jacke",
]
BENCHMARKS = {
    "Adidas Trackjacket": {"buy": 16.60, "sell": 39.90, "max_buy": 20.00},
    "Adidas Tracksuit": {"buy": 18.00, "sell": 49.50, "max_buy": 22.00},
    "Ralph Lauren Sweatshirt": {"buy": 20.00, "sell": 35.00, "max_buy": 20.00},
    "Blauer Daunenjacke": {"buy": 48.00, "sell": 90.00, "max_buy": 48.00},
}
CATEGORIES = [
    "Trackjackets", "Trainingsanzüge", "Sweatshirts", "Hoodies", "Daunenjacken",
    "Strick", "Trackpants", "Polos", "Jeans", "Jacken", "Sneaker", "Sonstiges"
]
CONDITIONS = ["Neu mit Etikett", "Neu ohne Etikett", "Sehr gut", "Gut", "Akzeptabel", "Unbekannt"]
STATUSES = ["Neu", "Favorit", "Prüfen", "Gekauft", "Verkauft", "Ignoriert"]

st.set_page_config(page_title="VintageSniper", page_icon="🎯", layout="wide")
st.markdown("""
<style>
.stApp { background: linear-gradient(135deg,#101312 0%,#1b211d 55%,#111614 100%); }
.block-container { padding-top:2rem; max-width:1200px; }
[data-testid="stMetric"] { background:#202923; border:1px solid #35443a; padding:16px; border-radius:14px; }
div.stButton > button, div.stDownloadButton > button { border-radius:10px; min-height:2.7rem; }
</style>
""", unsafe_allow_html=True)

def get_db():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("""
    CREATE TABLE IF NOT EXISTS deals (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      created_at TEXT NOT NULL,
      title TEXT NOT NULL,
      brand TEXT,
      category TEXT,
      size TEXT,
      condition TEXT,
      url TEXT,
      buy_price REAL DEFAULT 0,
      shipping REAL DEFAULT 0,
      other_costs REAL DEFAULT 0,
      resale_price REAL DEFAULT 0,
      authenticity_risk INTEGER DEFAULT 0,
      notes TEXT,
      status TEXT DEFAULT 'Neu',
      is_favorite INTEGER DEFAULT 0
    )""")
    con.commit()
    return con

con = get_db()

def money(value):
    return f"{float(value or 0):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")

def safe_secrets_webhook():
    try:
        return st.secrets.get("DISCORD_WEBHOOK_URL", os.getenv("DISCORD_WEBHOOK_URL", ""))
    except Exception:
        return os.getenv("DISCORD_WEBHOOK_URL", "")

def notify_discord(message):
    webhook = safe_secrets_webhook()
    if not webhook:
        return False, "Noch kein Discord-Webhook hinterlegt."
    try:
        response = requests.post(webhook, json={"content": message[:1900]}, timeout=10)
        response.raise_for_status()
        return True, "Discord-Nachricht gesendet."
    except Exception as exc:
        return False, f"Discord-Fehler: {exc}"

def vinted_url(term, max_price=0):
    url = f"https://www.vinted.de/catalog?search_text={quote_plus(term)}&order=newest_first"
    if max_price and max_price > 0:
        url += f"&price_to={int(max_price)}"
    return url

def deal_score(row):
    buy = float(row["buy_price"] or 0)
    costs = buy + float(row["shipping"] or 0) + float(row["other_costs"] or 0)
    resale = float(row["resale_price"] or 0)
    profit = resale - costs
    roi = profit / costs * 100 if costs > 0 else 0
    risk = int(row["authenticity_risk"] or 0)
    category = str(row["category"] or "")
    title = str(row["title"] or "").lower()
    low_priority = any(term.lower() in title for term in ["stone island", "ralph lauren polo", "carhartt"])
    preferred = category in PRIORITY_CATEGORIES or any(term in title for term in ["trackjacket", "tracksuit"])
    condition = str(row["condition"] or "").lower()
    condition_points = 10 if condition.startswith(("neu", "sehr gut")) else 6 if condition == "gut" else 2
    score = 35 + (15 if preferred else 0) + condition_points
    score += max(-15, min(25, profit / 2))
    score += max(-10, min(15, roi / 10))
    score -= risk * 0.35
    if low_priority:
        score -= 35
    score = max(0, min(100, round(score)))
    if low_priority:
        verdict = "⛔ Niedrige Priorität"
    elif profit <= 0 or risk >= 70:
        verdict = "🔴 Eher nicht kaufen"
    elif score >= 70 and risk < 40:
        verdict = "🟢 Starker Deal"
    elif score >= 45:
        verdict = "🟡 Prüfen"
    else:
        verdict = "🔴 Schwacher Deal"
    return score, profit, roi, verdict, costs

st.title("🎯 VintageSniper")
st.caption("Vintage-Deal-Dashboard · November-Profil integriert")
st.warning("Diese Version verwaltet und bewertet Angebote, öffnet Vinted-Suchen und sendet Discord-Benachrichtigungen. Sie führt keine automatischen Likes, Käufe oder Preisangebote auf Vinted aus. Dafür ist eine offizielle bzw. ausdrücklich erlaubte Plattform-Schnittstelle nötig.")

rows = pd.read_sql_query("SELECT * FROM deals ORDER BY id DESC", con)
if not rows.empty:
    scored = rows.copy()
    scored[["score", "profit", "roi", "verdict", "total_cost"]] = scored.apply(
        lambda row: pd.Series(deal_score(row)), axis=1
    )
else:
    scored = rows.copy()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Gespeicherte Deals", len(rows))
m2.metric("Favoriten", int((rows["is_favorite"] == 1).sum()) if not rows.empty else 0)
m3.metric("Starke Deals", int((scored["verdict"] == "🟢 Starker Deal").sum()) if not scored.empty else 0)
m4.metric("Geschätzter Gewinn", money(scored["profit"].clip(lower=0).sum()) if not scored.empty else "0,00 €")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Deals", "➕ Artikel hinzufügen", "🎯 November-Profil", "💬 Discord", "💾 Backup"])

with tab1:
    st.subheader("Deine Deals")
    if scored.empty:
        st.info("Noch keine Artikel gespeichert. Füge im nächsten Tab deinen ersten Deal hinzu.")
    else:
        f1, f2, f3 = st.columns(3)
        verdict_filter = f1.selectbox("Bewertung", ["Alle"] + list(scored["verdict"].dropna().unique()))
        status_filter = f2.selectbox("Status", ["Alle"] + STATUSES)
        favorites_only = f3.toggle("Nur Favoriten")
        view = scored.copy()
        if verdict_filter != "Alle":
            view = view[view["verdict"] == verdict_filter]
        if status_filter != "Alle":
            view = view[view["status"] == status_filter]
        if favorites_only:
            view = view[view["is_favorite"] == 1]
        st.dataframe(
            view[["id", "title", "brand", "category", "buy_price", "resale_price", "profit", "roi", "score", "verdict", "status", "is_favorite"]],
            use_container_width=True, hide_index=True,
            column_config={
                "buy_price": st.column_config.NumberColumn("Einkauf", format="%.2f €"),
                "resale_price": st.column_config.NumberColumn("Verkauf", format="%.2f €"),
                "profit": st.column_config.NumberColumn("Gewinn", format="%.2f €"),
                "roi": st.column_config.NumberColumn("ROI", format="%.1f %%"),
                "is_favorite": st.column_config.CheckboxColumn("Favorit"),
            },
        )
        if not view.empty:
            selected_id = st.selectbox("Deal auswählen", view["id"].tolist(),
                format_func=lambda value: f"#{value} – {view.loc[view.id == value, 'title'].iloc[0]}")
            selected = scored[scored.id == selected_id].iloc[0]
            original = rows[rows.id == selected_id].iloc[0]
            b1, b2, b3 = st.columns(3)
            if b1.button("⭐ Favorit umschalten", use_container_width=True):
                con.execute("UPDATE deals SET is_favorite=1-is_favorite WHERE id=?", (int(selected_id),))
                con.commit()
                st.rerun()
            new_status = b2.selectbox("Status", STATUSES, index=STATUSES.index(original["status"]) if original["status"] in STATUSES else 0)
            if b3.button("Status speichern", use_container_width=True):
                con.execute("UPDATE deals SET status=? WHERE id=?", (new_status, int(selected_id)))
                con.commit()
                st.rerun()
            st.write(f"**{selected['verdict']}** · Deal-Score **{selected['score']}/100**")
            st.write(f"Gesamtkosten: **{money(selected['total_cost'])}** · geschätzter Gewinn: **{money(selected['profit'])}** · ROI: **{selected['roi']:.1f}%**")
            if selected["url"]:
                st.link_button("Angebot öffnen", selected["url"])
            if st.button("Deal an Discord senden"):
                ok, msg = notify_discord(f"🎯 **VintageSniper**\n{selected['title']}\nEinkauf: {money(selected['buy_price'])} · geschätzter Gewinn: {money(selected['profit'])}\nScore: {selected['score']}/100 – {selected['verdict']}\n{selected['url']}")
                (st.success if ok else st.warning)(msg)

with tab2:
    st.subheader("Artikel manuell speichern")
    with st.form("new_deal", clear_on_submit=True):
        title = st.text_input("Artikelname *", placeholder="z. B. Adidas Trackjacket")
        col1, col2 = st.columns(2)
        brand = col1.text_input("Marke")
        category = col2.selectbox("Kategorie", CATEGORIES)
        col3, col4 = st.columns(2)
        size = col3.text_input("Größe")
        condition = col4.selectbox("Zustand", CONDITIONS)
        url = st.text_input("Vinted-Link (optional)")
        col5, col6, col7 = st.columns(3)
        buy = col5.number_input("Einkaufspreis (€)", min_value=0.0, step=1.0)
        shipping = col6.number_input("Versand (€)", min_value=0.0, step=0.5)
        extra = col7.number_input("Sonstige Kosten (€)", min_value=0.0, step=0.5)
        col8, col9 = st.columns(2)
        resale = col8.number_input("Erwarteter Verkaufspreis (€)", min_value=0.0, step=1.0)
        risk = col9.slider("Fälschungsrisiko", 0, 100, 10)
        notes = st.text_area("Notizen / Mängel / Echtheitsprüfung")
        submitted = st.form_submit_button("Artikel speichern", type="primary", use_container_width=True)
    if submitted:
        if not title.strip():
            st.error("Bitte einen Artikelnamen eingeben.")
        elif url.strip() and not url.startswith(("https://", "http://")):
            st.error("Der Link muss mit http:// oder https:// beginnen.")
        else:
            con.execute("""INSERT INTO deals
            (created_at,title,brand,category,size,condition,url,buy_price,shipping,other_costs,resale_price,authenticity_risk,notes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (datetime.now(timezone.utc).isoformat(), title.strip(), brand, category, size, condition, url.strip(), buy, shipping, extra, resale, risk, notes))
            con.commit()
            st.success("Artikel gespeichert.")
            st.rerun()

with tab3:
    st.subheader("Dein November-Profil")
    st.markdown("**Bevorzugte Kategorien**")
    st.write("Sweatshirts · Hoodies · Daunenjacken · Strick · Trackpants")
    st.markdown("**Eher zurückstellen**")
    st.write("Stone Island Sweatshirts · Ralph Lauren Polos · Carhartt-Jacken")
    st.markdown("**Preis-Benchmarks aus deinen Angaben**")
    benchmark_table = []
    for name, values in BENCHMARKS.items():
        benchmark_table.append({
            "Artikel": name, "Ø Einkauf": money(values["buy"]),
            "Ø Verkauf": money(values["sell"]),
            "Differenz vor Kosten": money(values["sell"] - values["buy"]),
            "Einkaufslimit im Profil": money(values["max_buy"]),
        })
    st.dataframe(pd.DataFrame(benchmark_table), use_container_width=True, hide_index=True)
    st.info("Dein konkreter Vinted-Such-Tipp: „adidas trackjacket“, neueste zuerst, Einkauf maximal 20 €. Die Differenz ist noch kein Nettogewinn; Versand, Gebühren und Zustand müssen berücksichtigt werden.")
    st.markdown("**Schnellsuche**")
    for term, limit in [("adidas trackjacket", 20), ("adidas tracksuit", 22), ("Ralph Lauren sweatshirt", 20), ("Blauer Daunenjacke", 48)]:
        st.link_button(f"{term} · max. {limit} €", vinted_url(term, limit), use_container_width=True)

with tab4:
    st.subheader("Discord-Benachrichtigungen")
    st.write("Erstelle in Discord einen Webhook: Servereinstellungen → Integrationen → Webhooks. Hinterlege die URL danach in Streamlit unter App settings → Secrets:")
    st.code('DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/DEINE_WEBHOOK_URL"', language="toml")
    st.warning("Die Webhook-URL ist geheim. Nicht in GitHub hochladen oder öffentlich teilen.")
    if st.button("Discord-Verbindung testen"):
        ok, msg = notify_discord("✅ VintageSniper ist mit diesem Discord-Channel verbunden.")
        (st.success if ok else st.warning)(msg)
    st.caption("Dies ist eine Discord-Channel-Benachrichtigung, kein vollständiger Discord-Bot.")

with tab5:
    st.subheader("CSV-Backup")
    if not rows.empty:
        st.download_button("Deals als CSV herunterladen", rows.to_csv(index=False).encode("utf-8-sig"),
            file_name="vintagesniper_backup.csv", mime="text/csv")
    st.caption("Bitte regelmäßig sichern. Bei kostenlosen App-Instanzen können lokale Dateien bei Neustarts oder Neuveröffentlichungen verloren gehen.")

st.divider()
st.caption("VintageSniper · unabhängiges Community-Projekt · keine offizielle Verbindung zu Vinted oder Kleidio")
