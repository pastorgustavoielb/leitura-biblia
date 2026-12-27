# Leitura da Bíblia

App Streamlit para marcar capítulos lidos e guardar anotações e destaques. Login com Google.

## Segredos (Streamlit Cloud > Settings > Secrets)

```toml
SUPABASE_URL = "https://jndtwxvqlofsvqigjvch.supabase.co"
SUPABASE_SECRET_KEY = "sb_secret_..."
API_BIBLE_KEY = "..."  # opcional: texto bíblico (api.bible, uso não comercial)

[auth]
redirect_uri = "https://SEU-APP.streamlit.app/oauth2callback"
cookie_secret = "uma-senha-longa-e-aleatoria"
client_id = "..."
client_secret = "..."
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```
