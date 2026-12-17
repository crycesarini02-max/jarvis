"""
JARVIS - assistente personale minimale
--------------------------------------
Cervello:   Gemini (gratis) con Groq come riserva automatica
Ricerche:   Tavily (gratis, 1000 ricerche/mese) oppure DuckDuckGo (senza chiave)
Memoria:    Supabase (database gratuito) - se manca, ricorda solo fino alla chiusura
Interfaccia: Streamlit, utilizzabile da computer e smartphone

Non serve modificare questo file: tutte le chiavi vanno nei "Secrets" di Streamlit.
"""

import hmac
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import streamlit as st
from openai import OpenAI

# ---------------------------------------------------------------------------
# Impostazioni della pagina e stile
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Jarvis", page_icon="◉", layout="centered")

STILE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500&display=swap');
html, body, [class*="css"], .stMarkdown, .stChatMessage, input, textarea, button {
    font-family: 'Inter', sans-serif !important;
}
#MainMenu, footer, header [data-testid="stToolbar"], [data-testid="stDecoration"] {visibility: hidden;}
.block-container {padding-top: 2.2rem; max-width: 760px;}
.jv-testa {display:flex; flex-direction:column; align-items:center; margin: 0.4rem 0 1.6rem 0;}
.jv-orb {
    width: 64px; height: 64px; border-radius: 50%;
    border: 1.5px solid rgba(125, 211, 252, 0.85);
    box-shadow: 0 0 22px rgba(125, 211, 252, 0.35), inset 0 0 14px rgba(125, 211, 252, 0.25);
    position: relative; animation: respiro 4s ease-in-out infinite;
}
.jv-orb::after {
    content: ""; position: absolute; inset: 18px; border-radius: 50%;
    background: radial-gradient(circle, rgba(125,211,252,0.95) 0%, rgba(125,211,252,0.05) 70%);
}
@keyframes respiro {
    0%, 100% {transform: scale(1); opacity: 0.85;}
    50% {transform: scale(1.06); opacity: 1;}
}
.jv-nome {margin-top: 0.9rem; letter-spacing: 0.55em; font-weight: 300; font-size: 1.05rem; color: #E6E8EB; padding-left: 0.55em;}
.jv-sotto {margin-top: 0.25rem; font-size: 0.78rem; color: #7B828C; letter-spacing: 0.08em;}
[data-testid="stChatMessage"] {background: transparent; padding: 0.4rem 0;}
[data-testid="stChatInput"] textarea {font-size: 16px !important;}  /* evita lo zoom su iPhone */
.jv-ricordo {font-size: 0.85rem; color: #C9CDD2; line-height: 1.35;}
</style>
"""
st.markdown(STILE, unsafe_allow_html=True)

FUSO = ZoneInfo("Europe/Rome")
MAX_MESSAGGI_CONTESTO = 20  # quanti messaggi recenti Jarvis rilegge a ogni risposta


def segreto(nome, predefinito=None):
    """Legge un valore dai Secrets di Streamlit senza andare in errore se manca."""
    try:
        valore = st.secrets[nome]
        return valore if str(valore).strip() else predefinito
    except Exception:
        return predefinito


def intestazione():
    st.markdown(
        '<div class="jv-testa"><div class="jv-orb"></div>'
        '<div class="jv-nome">JARVIS</div>'
        '<div class="jv-sotto">al suo servizio</div></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Accesso protetto da password
# ---------------------------------------------------------------------------
def controllo_password():
    password = segreto("APP_PASSWORD")
    if not password or st.session_state.get("autorizzato"):
        return
    intestazione()
    with st.form("accesso"):
        tentativo = st.text_input("Password", type="password", label_visibility="collapsed",
                                  placeholder="Password")
        entra = st.form_submit_button("Entra", use_container_width=True)
    if entra:
        if hmac.compare_digest(tentativo.encode(), str(password).encode()):
            st.session_state.autorizzato = True
            st.rerun()
        else:
            st.error("Password non corretta.")
    st.stop()


controllo_password()


# ---------------------------------------------------------------------------
# Memoria (Supabase). Se non configurata, usa la memoria temporanea.
# ---------------------------------------------------------------------------
class Memoria:
    def __init__(self):
        self.url = (segreto("SUPABASE_URL") or "").rstrip("/")
        self.chiave = segreto("SUPABASE_KEY")
        self.attiva = bool(self.url and self.chiave)
        if "ricordi_temp" not in st.session_state:
            st.session_state.ricordi_temp = []

    def _chiama(self, metodo, tabella, parametri=None, dati=None):
        intestazioni = {
            "apikey": self.chiave,
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
        r = requests.request(metodo, f"{self.url}/rest/v1/{tabella}", headers=intestazioni,
                             params=parametri, json=dati, timeout=15)
        r.raise_for_status()
        return r.json() if r.text else []

    # --- ricordi a lungo termine ---
    def ricordi(self):
        if not self.attiva:
            return st.session_state.ricordi_temp
        return self._chiama("GET", "ricordi", {"select": "id,testo", "order": "id.asc"})

    def salva_ricordo(self, testo):
        testo = testo.strip()
        if any(r["testo"].lower() == testo.lower() for r in self.ricordi()):
            return "Lo sapevo già."
        if not self.attiva:
            nuovo_id = max([r["id"] for r in st.session_state.ricordi_temp], default=0) + 1
            st.session_state.ricordi_temp.append({"id": nuovo_id, "testo": testo})
            return f"Ricordo salvato (temporaneo) con numero {nuovo_id}."
        riga = self._chiama("POST", "ricordi", dati={"testo": testo})
        return f"Ricordo salvato con numero {riga[0]['id']}."

    def dimentica(self, id_ricordo):
        id_ricordo = int(id_ricordo)
        if not self.attiva:
            st.session_state.ricordi_temp = [r for r in st.session_state.ricordi_temp if r["id"] != id_ricordo]
        else:
            self._chiama("DELETE", "ricordi", {"id": f"eq.{id_ricordo}"})
        return f"Ricordo {id_ricordo} eliminato."

    # --- cronologia della conversazione ---
    def carica_conversazione(self):
        if not self.attiva:
            return []
        righe = self._chiama("GET", "messaggi", {"select": "ruolo,contenuto", "order": "id.desc",
                                                 "limit": str(MAX_MESSAGGI_CONTESTO * 2)})
        return [{"role": r["ruolo"], "content": r["contenuto"]} for r in reversed(righe)]

    def salva_messaggio(self, ruolo, contenuto):
        if self.attiva:
            self._chiama("POST", "messaggi", dati={"ruolo": ruolo, "contenuto": contenuto})

    def cancella_conversazione(self):
        if self.attiva:
            self._chiama("DELETE", "messaggi", {"id": "gt.0"})


memoria = Memoria()


# ---------------------------------------------------------------------------
# Strumenti che Jarvis può usare da solo
# ---------------------------------------------------------------------------
def cerca_sul_web(query, quanti=5):
    quanti = max(1, min(int(quanti or 5), 8))
    chiave_tavily = segreto("TAVILY_API_KEY")
    if chiave_tavily:
        try:
            r = requests.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {chiave_tavily}"},
                json={"query": query, "max_results": quanti, "include_answer": True},
                timeout=25,
            )
            r.raise_for_status()
            d = r.json()
            righe = []
            if d.get("answer"):
                righe.append(f"Sintesi: {d['answer']}")
            for x in d.get("results", []):
                righe.append(f"- {x.get('title')}\n  {x.get('url')}\n  {(x.get('content') or '')[:500]}")
            if righe:
                return "\n".join(righe)
        except Exception:
            pass  # se Tavily non risponde, prova DuckDuckGo
    try:
        from ddgs import DDGS
        risultati = DDGS().text(query, region="it-it", max_results=quanti)
        if not risultati:
            return "Nessun risultato trovato."
        return "\n".join(f"- {x.get('title')}\n  {x.get('href')}\n  {x.get('body')}" for x in risultati)
    except Exception as e:
        return f"La ricerca non è riuscita: {e}"


def leggi_pagina(url):
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (Jarvis personale)"})
        r.raise_for_status()
        testo = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", r.text)
        testo = re.sub(r"(?s)<[^>]+>", " ", testo)
        testo = re.sub(r"&nbsp;|&#160;", " ", testo)
        testo = re.sub(r"\s+", " ", testo).strip()
        return testo[:8000] or "La pagina non contiene testo leggibile."
    except Exception as e:
        return f"Non riesco ad aprire la pagina: {e}"


STRUMENTI = [
    {"type": "function", "function": {
        "name": "cerca_sul_web",
        "description": "Cerca informazioni aggiornate su internet: notizie, prezzi, orari, meteo, fatti recenti, "
                       "qualsiasi cosa che potrebbe essere cambiata o che non conosci.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "La ricerca, breve e precisa"},
            "quanti": {"type": "integer", "description": "Numero di risultati (1-8)"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "leggi_pagina",
        "description": "Apre una pagina web e ne restituisce il testo, per leggere i dettagli di un risultato.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string", "description": "Indirizzo completo della pagina"}},
            "required": ["url"]}}},
    {"type": "function", "function": {
        "name": "salva_ricordo",
        "description": "Salva nella memoria permanente un'informazione utile sull'utente (preferenze, persone, "
                       "progetti, abitudini) o qualcosa che l'utente chiede di ricordare. Una frase breve e chiara.",
        "parameters": {"type": "object", "properties": {
            "testo": {"type": "string", "description": "Il fatto da ricordare, in terza persona"}},
            "required": ["testo"]}}},
    {"type": "function", "function": {
        "name": "dimentica_ricordo",
        "description": "Elimina un ricordo dalla memoria permanente usando il suo numero.",
        "parameters": {"type": "object", "properties": {
            "numero": {"type": "integer", "description": "Il numero del ricordo"}},
            "required": ["numero"]}}},
]


def esegui_strumento(nome, argomenti):
    try:
        if nome == "cerca_sul_web":
            return cerca_sul_web(argomenti.get("query", ""), argomenti.get("quanti", 5))
        if nome == "leggi_pagina":
            return leggi_pagina(argomenti.get("url", ""))
        if nome == "salva_ricordo":
            return memoria.salva_ricordo(argomenti.get("testo", ""))
        if nome == "dimentica_ricordo":
            return memoria.dimentica(argomenti.get("numero"))
        return f"Strumento sconosciuto: {nome}"
    except Exception as e:
        return f"Errore durante {nome}: {e}"


ETICHETTE = {
    "cerca_sul_web": lambda a: f"Cerco: {a.get('query', '')}",
    "leggi_pagina": lambda a: f"Leggo: {a.get('url', '')}",
    "salva_ricordo": lambda a: f"Memorizzo: {a.get('testo', '')}",
    "dimentica_ricordo": lambda a: f"Dimentico il ricordo {a.get('numero', '')}",
}


# ---------------------------------------------------------------------------
# Cervello: Gemini, con Groq come riserva se Gemini è al limite
# ---------------------------------------------------------------------------
def cervelli():
    elenco = []
    if segreto("GEMINI_API_KEY"):
        elenco.append(("Gemini", OpenAI(
            api_key=segreto("GEMINI_API_KEY"),
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            max_retries=1, timeout=90),
            segreto("GEMINI_MODEL", "gemini-3.5-flash-lite")))
    if segreto("GROQ_API_KEY"):
        elenco.append(("Groq", OpenAI(
            api_key=segreto("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
            max_retries=1, timeout=90),
            segreto("GROQ_MODEL", "openai/gpt-oss-120b")))
    return elenco


def istruzioni_di_sistema(ricordi):
    ora = datetime.now(FUSO)
    giorni = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
    mesi = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
            "settembre", "ottobre", "novembre", "dicembre"]
    adesso = f"{giorni[ora.weekday()]} {ora.day} {mesi[ora.month - 1]} {ora.year}, ore {ora:%H:%M}"
    elenco = "\n".join(f"[{r['id']}] {r['testo']}" for r in ricordi) or "(ancora nessun ricordo)"
    return f"""Sei JARVIS, l'assistente personale dell'utente. Stile: elegante, calmo, preciso, con un tocco di ironia garbata.
Rispondi in italiano (salvo richiesta diversa), in modo chiaro e conciso; usa elenchi solo quando aiutano davvero.

Data e ora attuali (Italia): {adesso}.

Cosa ricordi dell'utente (memoria permanente, il numero tra parentesi serve per eliminare un ricordo):
{elenco}

Regole:
- Per tutto ciò che può essere cambiato di recente (notizie, prezzi, meteo, orari, risultati, persone in carica) usa cerca_sul_web prima di rispondere, e indica le fonti con i link.
- Se un risultato non basta, usa leggi_pagina sul link più promettente.
- Quando l'utente ti dice qualcosa di stabile su di sé (nome, gusti, famiglia, lavoro, obiettivi) o ti chiede di ricordare qualcosa, usa salva_ricordo. Non salvare mai password, codici o dati bancari.
- Se un ricordo è sbagliato o superato, eliminalo con dimentica_ricordo ed eventualmente salvane uno nuovo.
- Non inventare: se non sai una cosa e non riesci a trovarla, dillo."""


def pensa(storia, stato):
    """Fa ragionare il modello, gli lascia usare gli strumenti e restituisce la risposta finale."""
    elenco_cervelli = cervelli()
    if not elenco_cervelli:
        return "Non ho ancora un cervello: manca la chiave GEMINI_API_KEY (o GROQ_API_KEY) nei Secrets di Streamlit."

    ultimo_errore = None
    for nome, client, modello in elenco_cervelli:
        messaggi = [{"role": "system", "content": istruzioni_di_sistema(memoria.ricordi())}]
        messaggi += storia[-MAX_MESSAGGI_CONTESTO:]
        try:
            for _ in range(8):  # al massimo 8 giri di strumenti per domanda
                risposta = client.chat.completions.create(model=modello, messages=messaggi, tools=STRUMENTI)
                msg = risposta.choices[0].message
                if not msg.tool_calls:
                    return (msg.content or "").strip() or "…"
                messaggi.append({
                    "role": "assistant",
                    "content": msg.content,
                    "tool_calls": [tc.model_dump(exclude_none=True) for tc in msg.tool_calls],
                })
                for tc in msg.tool_calls:
                    try:
                        argomenti = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        argomenti = {}
                    etichetta = ETICHETTE.get(tc.function.name, lambda a: tc.function.name)(argomenti)
                    stato.update(label=etichetta)
                    stato.write(etichetta)
                    esito = esegui_strumento(tc.function.name, argomenti)
                    messaggi.append({"role": "tool", "tool_call_id": tc.id, "content": str(esito)})
            return "Ho fatto troppi passaggi senza arrivare a una conclusione. Può riformulare la domanda?"
        except Exception as e:
            ultimo_errore = f"{nome}: {e}"
            stato.write(f"{nome} non disponibile, provo un'alternativa…")
            continue
    return f"Al momento non riesco a pensare. Ultimo errore → {ultimo_errore}"


# ---------------------------------------------------------------------------
# Interfaccia
# ---------------------------------------------------------------------------
if "storia" not in st.session_state:
    try:
        st.session_state.storia = memoria.carica_conversazione()
    except Exception as e:
        st.session_state.storia = []
        st.warning(f"Non riesco a leggere la memoria: {e}")

with st.sidebar:
    st.markdown("#### Memoria")
    try:
        elenco_ricordi = memoria.ricordi()
    except Exception as e:
        elenco_ricordi = []
        st.caption(f"Memoria non raggiungibile: {e}")
    if not elenco_ricordi:
        st.caption("Ancora nessun ricordo. Mi racconti qualcosa di lei.")
    for r in elenco_ricordi:
        c1, c2 = st.columns([0.85, 0.15])
        c1.markdown(f'<div class="jv-ricordo">{r["testo"]}</div>', unsafe_allow_html=True)
        if c2.button("✕", key=f"del{r['id']}", help="Dimentica"):
            memoria.dimentica(r["id"])
            st.rerun()
    st.divider()
    if st.button("Nuova conversazione", use_container_width=True):
        memoria.cancella_conversazione()
        st.session_state.storia = []
        st.rerun()
    nomi = ", ".join(n for n, _, _ in cervelli()) or "nessuno"
    st.caption(f"Cervello: {nomi}  \nMemoria: {'permanente' if memoria.attiva else 'temporanea'}  \n"
               f"Ricerca: {'Tavily' if segreto('TAVILY_API_KEY') else 'DuckDuckGo'}")

intestazione()

AVATAR = {"user": ":material/person:", "assistant": ":material/blur_on:"}
for m in st.session_state.storia:
    with st.chat_message(m["role"], avatar=AVATAR[m["role"]]):
        st.markdown(m["content"])

domanda = st.chat_input("Come posso aiutarla?")
if domanda:
    st.session_state.storia.append({"role": "user", "content": domanda})
    with st.chat_message("user", avatar=AVATAR["user"]):
        st.markdown(domanda)
    with st.chat_message("assistant", avatar=AVATAR["assistant"]):
        with st.status("Sto pensando…", expanded=False) as stato:
            risposta = pensa(st.session_state.storia, stato)
            stato.update(label="Fatto", state="complete")
        st.markdown(risposta)
    st.session_state.storia.append({"role": "assistant", "content": risposta})
    try:
        memoria.salva_messaggio("user", domanda)
        memoria.salva_messaggio("assistant", risposta)
    except Exception as e:
        st.caption(f"Non sono riuscito a salvare la conversazione: {e}")
