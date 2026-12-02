# VintageSniper

Kostenloser Streamlit-MVP für Vintage-Reselling: Deals speichern, bewerten, Favoriten verwalten, November-Preisprofil nutzen und Discord-Benachrichtigungen senden.

## Dateien
- `app.py` – Website
- `requirements.txt` – Python-Abhängigkeiten
- `README.md` – Anleitung

## Lokal starten
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Kostenlos mit Streamlit Community Cloud veröffentlichen
1. Alle drei Dateien in ein GitHub-Repository hochladen.
2. https://share.streamlit.io öffnen und mit GitHub anmelden.
3. Create app auswählen.
4. Repository und Branch auswählen.
5. Main file path: `app.py`
6. Deploy.

## Discord
In Discord Servereinstellungen → Integrationen → Webhooks einen Webhook erstellen.
In Streamlit App settings → Secrets eintragen:
```toml
DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/DEINE_WEBHOOK_URL"
```
Webhook-URL geheim halten und niemals in GitHub hochladen.

## Enthaltenes November-Profil
Bevorzugt: Sweatshirts, Hoodies, Daunenjacken, Strick und Trackpants.
Zurückstellen: Stone Island Sweatshirts, Ralph Lauren Polos, Carhartt-Jacken.
Preis-Benchmarks und Suchlinks sind im Tab „November-Profil“ enthalten und basieren auf den vom Nutzer bereitgestellten Angaben.

## Grenzen
Diese App führt keine automatischen Vinted-Likes, Käufe oder Angebote aus. Solche Aktionen benötigen eine offizielle oder ausdrücklich erlaubte Plattform-Schnittstelle. Die aktuelle Version bietet Deal-Verwaltung, manuelle Bewertung, Vinted-Suchlinks und Discord-Webhook-Benachrichtigungen.
SQLite wird lokal gespeichert; auf kostenlosen Cloud-Instanzen regelmäßig CSV-Backups herunterladen.
