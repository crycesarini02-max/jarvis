"""
JARVIS - assistente personale
-----------------------------
Cervello:    Gemini (gratis) con Groq come riserva automatica
Ricerche:    Tavily (gratis, 1000 ricerche/mese) oppure DuckDuckGo (senza chiave)
Memoria:     Supabase (database gratuito) - se manca, ricorda solo fino alla chiusura
Interfaccia: Streamlit in stile HUD, utilizzabile da computer e smartphone

Non serve modificare questo file: tutte le chiavi vanno nei "Secrets" di Streamlit.
"""

import base64
import hashlib
import hmac
import io
import json
import math
import re
import tempfile
import time
import uuid
import wave
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI

# ---------------------------------------------------------------------------
# Impostazioni della pagina e stile HUD
# ---------------------------------------------------------------------------
st.set_page_config(page_title="J.A.R.V.I.S.", page_icon="◉", layout="wide",
                   initial_sidebar_state="collapsed")

CIANO = "#7DD3FC"

STILE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700&family=Rajdhani:wght@500;600;700&family=Inter:wght@300;400;500&family=JetBrains+Mono:wght@300;400&display=swap');

/* --- sfondo a griglia --- */
[data-testid="stAppViewContainer"] {
    background:
        radial-gradient(ellipse at 50% 35%, rgba(18, 40, 52, 0.55) 0%, rgba(5, 8, 10, 0) 60%),
        linear-gradient(rgba(125, 211, 252, 0.035) 1px, transparent 1px),
        linear-gradient(90deg, rgba(125, 211, 252, 0.035) 1px, transparent 1px),
        #05080A;
    background-size: auto, 44px 44px, 44px 44px, auto;
}
[data-testid="stHeader"] {background: transparent;}
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stToolbar"] {visibility: hidden;}
.block-container {padding-top: 1.6rem; padding-bottom: 7rem; max-width: 1500px;}
html, body, .stMarkdown, input, textarea {font-family: 'Inter', sans-serif;}

/* --- freccetta per aprire il menu laterale --- */
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapsedControl"] * {visibility: visible !important;}
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button {
    color: #7DD3FC !important; border: 1px solid rgba(125, 211, 252, 0.45) !important;
    background: rgba(8, 18, 24, 0.85) !important; border-radius: 0 !important;}
.st-key-pannello_cartella {
    border: 1px solid rgba(125, 211, 252, 0.18);
    background: linear-gradient(180deg, rgba(12, 24, 31, 0.72), rgba(6, 12, 16, 0.72));
    padding: 14px 16px 16px 16px; gap: 0.3rem !important;
    clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 14px 100%, 0 calc(100% - 14px));
}

/* --- pannelli laterali --- */
.pnl {
    border: 1px solid rgba(125, 211, 252, 0.18);
    background: linear-gradient(180deg, rgba(12, 24, 31, 0.72), rgba(6, 12, 16, 0.72));
    padding: 14px 16px 16px 16px; margin-bottom: 18px;
    clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 14px 100%, 0 calc(100% - 14px));
}
.pnl-titolo {
    font-family: 'Rajdhani', sans-serif; font-weight: 700; font-size: 0.78rem;
    letter-spacing: 0.22em; color: #7DD3FC; margin-bottom: 10px;
}
.pnl-titolo::before {content: "◆ "; font-size: 0.6rem; opacity: 0.8;}
.riga {display: flex; justify-content: space-between; font-family: 'Rajdhani', sans-serif;
       font-size: 0.92rem; color: #9FB3BF; margin: 4px 0 2px 0;}
.riga b {color: #D8E6EE; font-weight: 600;}
.barra {height: 4px; background: rgba(125, 211, 252, 0.10); margin-bottom: 8px;}
.barra > div {height: 100%; background: linear-gradient(90deg, rgba(125,211,252,0.35), #7DD3FC);
              box-shadow: 0 0 8px rgba(125, 211, 252, 0.5);}
.numeri {display: flex; gap: 22px; margin-top: 10px;}
.numeri div {font-family: 'Rajdhani', sans-serif; color: #6F8592; font-size: 0.72rem; letter-spacing: 0.12em;}
.numeri span {display: block; font-family: 'JetBrains Mono', monospace; color: #E6EEF3;
              font-size: 1.35rem; font-weight: 300; letter-spacing: 0;}
.ricordo {font-size: 0.84rem; color: #B9C7CF; padding: 6px 0; border-bottom: 1px solid rgba(125,211,252,0.08);}
.ricordo:last-child {border-bottom: none;}
.azione {font-family: 'JetBrains Mono', monospace; font-size: 0.8rem; color: #CFE3EC; word-break: break-word;}

/* --- anello HUD --- */
.st-key-hud {
    position: relative !important; width: 100% !important; max-width: 600px;
    aspect-ratio: 1 / 1; margin: 0 auto; gap: 0 !important; container-type: inline-size;
}
.st-key-hud [data-testid="stElementContainer"],
.st-key-hud .stMarkdown, .st-key-hud [data-testid="stMarkdownContainer"] {position: static;}
.hud-bg {position: absolute; inset: 0; z-index: 1; pointer-events: none;}
.hud-bg svg {position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible;}
.hud-ruota {transform-origin: 50px 50px; animation: ruota 60s linear infinite;}
.hud-ruota-inv {transform-origin: 50px 50px; animation: ruota 90s linear infinite reverse;}
@keyframes ruota {to {transform: rotate(360deg);}}
.hud-centro {position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); text-align: center;}
.hud-nome {font-family: 'Orbitron', sans-serif; font-weight: 700; font-size: 6.4cqw; letter-spacing: 0.08em;
           color: #DCE6EC; text-shadow: 0 0 18px rgba(125, 211, 252, 0.35); white-space: nowrap;}
.hud-stato {position: absolute; left: 50%; top: 73%; transform: translateX(-50%);
            font-family: 'Rajdhani', sans-serif; font-weight: 700; letter-spacing: 0.35em;
            font-size: max(9px, 2.1cqw); color: #CFE3EC; padding: 0.7cqw 2.4cqw 0.7cqw 2.8cqw;
            border: 1px solid rgba(125, 211, 252, 0.35); background: rgba(8, 18, 24, 0.85); white-space: nowrap;}
.hud-stato.attivo {color: #05080A; background: #7DD3FC; box-shadow: 0 0 18px rgba(125,211,252,0.6);
                   animation: pulsa 1.2s ease-in-out infinite;}
@keyframes pulsa {50% {opacity: 0.65;}}
.hud-suggerimento {position: absolute; left: 50%; top: 79.5%; transform: translateX(-50%);
                   font-family: 'Rajdhani', sans-serif; font-size: max(8px, 1.6cqw); letter-spacing: 0.25em;
                   color: #5C717D; white-space: nowrap;}
.hud-etichetta {position: absolute; transform: translate(-50%, 0); font-family: 'Rajdhani', sans-serif;
                font-weight: 600; font-size: max(8px, 1.75cqw); letter-spacing: 0.14em; color: #9FB3BF;
                white-space: nowrap;}

/* --- anello che parla --- */
.anello-voce {transform-origin: 50px 50px; transform: scale(calc(1 + var(--voce, 0) * 0.16));
              transition: transform 60ms linear;}
.st-key-hud.parla .hud-ruota {animation-duration: 7s;}
.st-key-hud.parla .hud-ruota-inv {animation-duration: 10s;}
.st-key-hud.parla .hud-nome {text-shadow: 0 0 calc(14px + var(--voce, 0) * 46px) rgba(125, 211, 252, 0.95);}
.hud-stato {pointer-events: auto; cursor: pointer; z-index: 4;}
.hud-tocco {position: absolute; left: 50%; top: 50%; width: 44%; height: 44%; transform: translate(-50%, -50%);
            border-radius: 50%; pointer-events: auto; cursor: pointer; z-index: 2;
            -webkit-tap-highlight-color: transparent;}
.hud-tocco:hover {box-shadow: inset 0 0 40px rgba(125, 211, 252, 0.12);}
.st-key-hud.ascolta .hud-nome {color: #7DD3FC;}
.st-key-hud.orecchie .hud-tocco {animation: orecchie 2.8s ease-in-out infinite;}
@keyframes orecchie {
    0%, 100% {box-shadow: 0 0 0 1px rgba(125, 211, 252, 0.25), inset 0 0 26px rgba(125, 211, 252, 0.10);}
    50% {box-shadow: 0 0 0 2px rgba(125, 211, 252, 0.55), inset 0 0 46px rgba(125, 211, 252, 0.22);}
}
.st-key-hud.ascolta .hud-ruota {animation-duration: 12s;}
.st-key-microfono {position: absolute !important; width: 0 !important; height: 0 !important; overflow: hidden;}
[data-testid="stDialog"] div[role="dialog"] {background: #0A1216; border: 1px solid rgba(125, 211, 252, 0.3);
                                             border-radius: 0;}
#jarvis-riattiva-cartella, #jarvis-attiva-voce {position: fixed; left: 50%; bottom: 96px; transform: translateX(-50%); z-index: 1000;
    font-family: 'Rajdhani', sans-serif; font-weight: 700; letter-spacing: 0.25em; font-size: 13px;
    color: #05080A; background: #7DD3FC; border: none; padding: 12px 22px; cursor: pointer;
    box-shadow: 0 0 24px rgba(125, 211, 252, 0.6);}

/* --- pulsanti dei nodi --- */
.st-key-hud [class*="st-key-nodo_"] {position: absolute !important; z-index: 3; width: auto !important;
                                     transform: translate(-50%, -50%);}
.st-key-hud [class*="st-key-nodo_"] button {
    width: max(38px, 8.6cqw); height: max(38px, 8.6cqw); min-height: 0; padding: 0;
    border-radius: 50%; border: 1px solid rgba(125, 211, 252, 0.6);
    background: radial-gradient(circle at 50% 40%, #0F2530 0%, #060B0E 75%);
    box-shadow: 0 0 14px rgba(125, 211, 252, 0.22), inset 0 0 10px rgba(125, 211, 252, 0.12);
    color: #7DD3FC; transition: box-shadow .2s, transform .2s;
}
.st-key-hud [class*="st-key-nodo_"] button:hover {
    box-shadow: 0 0 22px rgba(125, 211, 252, 0.6), inset 0 0 12px rgba(125, 211, 252, 0.25);
    transform: scale(1.08); border-color: #7DD3FC; color: #E6F6FD;
}
.st-key-hud [class*="st-key-nodo_"] button p,
.st-key-hud [class*="st-key-nodo_"] button span {font-size: max(17px, 3.6cqw) !important;}

/* --- chat --- */
.st-key-chat {max-width: 820px; margin: 0 auto;}
[data-testid="stChatMessage"] {
    background: rgba(8, 16, 21, 0.6); border: 1px solid rgba(125, 211, 252, 0.10);
    border-left: 2px solid rgba(125, 211, 252, 0.55); padding: 0.75rem 1rem; border-radius: 0;
}
[data-testid="stBottomBlockContainer"] {max-width: 820px; margin: 0 auto; background: transparent;}
[data-testid="stBottom"] > div {background: transparent;}
[data-testid="stChatInput"] {border-radius: 0; border: 1px solid rgba(125, 211, 252, 0.35);
                             background: rgba(8, 16, 21, 0.92);}
[data-testid="stChatInput"] textarea {font-size: 16px !important;}  /* evita lo zoom su iPhone */
.accesso {display: flex; flex-direction: column; align-items: center; margin: 12vh 0 2rem 0;}
.accesso .hud-nome {font-size: 2.2rem;}
.accesso-sotto {font-family: 'Rajdhani', sans-serif; letter-spacing: 0.35em; color: #5C717D; margin-top: 0.6rem;}

/* --- telefono --- */
@media (max-width: 900px) {
    .st-key-lato_sx, .st-key-lato_dx {display: none !important;}
    .block-container {padding-left: 0.8rem; padding-right: 0.8rem; padding-top: 1rem;}
    .hud-suggerimento {display: none;}
}
</style>
"""
st.markdown(STILE, unsafe_allow_html=True)

FUSO = ZoneInfo("Europe/Rome")
MAX_MESSAGGI_CONTESTO = 12  # quanti messaggi recenti Jarvis rilegge a ogni risposta


def segreto(nome, predefinito=None):
    """Legge un valore dai Secrets di Streamlit senza andare in errore se manca."""
    try:
        valore = st.secrets[nome]
        return valore if str(valore).strip() else predefinito
    except Exception:
        return predefinito


# ---------------------------------------------------------------------------
# Accesso protetto da password
# ---------------------------------------------------------------------------
def controllo_password():
    password = segreto("APP_PASSWORD")
    if not password or st.session_state.get("autorizzato"):
        return
    st.markdown('<div class="accesso"><div class="hud-nome">J.A.R.V.I.S.</div>'
                '<div class="accesso-sotto">IDENTIFICAZIONE RICHIESTA</div></div>', unsafe_allow_html=True)
    _, centro, _ = st.columns([1, 1, 1])
    with centro:
        with st.form("accesso"):
            tentativo = st.text_input("Password", type="password", label_visibility="collapsed",
                                      placeholder="Password")
            entra = st.form_submit_button("Accedi", use_container_width=True)
        if entra:
            if hmac.compare_digest(tentativo.encode(), str(password).encode()):
                st.session_state.autorizzato = True
                st.rerun()
            else:
                st.error("Password non corretta.")
    st.stop()


controllo_password()

if "domande" not in st.session_state:
    st.session_state.domande = 0
    st.session_state.ultima_azione = "Nessuna operazione"
    st.session_state.avvio = datetime.now(FUSO)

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
    quanti = max(1, min(int(quanti or 4), 5))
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
                righe.append(f"- {x.get('title')}\n  {x.get('url')}\n  {(x.get('content') or '')[:300]}")
            if righe:
                return "\n".join(righe)
        except Exception:
            pass  # se Tavily non risponde, prova DuckDuckGo
    try:
        from ddgs import DDGS
        risultati = DDGS().text(query, region="it-it", max_results=quanti)
        if not risultati:
            return "Nessun risultato trovato."
        return "\n".join(f"- {x.get('title')}\n  {x.get('href')}\n  {(x.get('body') or '')[:300]}" for x in risultati)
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
        return testo[:3500] or "La pagina non contiene testo leggibile."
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
    {"type": "function", "function": {
        "name": "salva_file",
        "description": "Crea un file di testo nella cartella del computer collegata dall'utente, oppure aggiunge "
                       "righe in fondo a un file che esiste già. Usalo solo quando l'utente lo chiede.",
        "parameters": {"type": "object", "properties": {
            "nome": {"type": "string", "description": "Nome breve del file, es. 'lista della spesa.txt'"},
            "contenuto": {"type": "string", "description": "Il testo da scrivere, semplice e ordinato"},
            "modo": {"type": "string", "enum": ["crea", "aggiungi"],
                     "description": "'crea' per un file nuovo, 'aggiungi' per scrivere in fondo a un file esistente"}},
            "required": ["nome", "contenuto"]}}},
    {"type": "function", "function": {
        "name": "invia_telegram",
        "description": "Manda un messaggio su Telegram all'utente stesso (es. una lista, un promemoria, un testo). "
                       "Usalo solo quando l'utente chiede di mandargli qualcosa su Telegram.",
        "parameters": {"type": "object", "properties": {
            "testo": {"type": "string", "description": "Il testo del messaggio, pronto da leggere"}},
            "required": ["testo"]}}},
    {"type": "function", "function": {
        "name": "azione_pc",
        "description": "Fa eseguire un'azione sul computer dell'utente tramite il suo aiutante. Usala solo "
                       "quando l'utente chiede di fare qualcosa sul computer.",
        "parameters": {"type": "object", "properties": {
            "azione": {"type": "string", "enum": ["apri_app", "chiudi_app", "apri_sito", "volume", "musica",
                                                  "blocca_schermo", "notifica", "azione_personale",
                                                  "crea_cartella", "crea_file", "trova_file", "leggi_file",
                                                  "crea_pdf"],
                       "description": "apri_app/chiudi_app: nome dell'app; apri_sito: indirizzo; volume: numero "
                                      "0-100 oppure su, giu, muto, riattiva; musica: play_pausa, successivo, "
                                      "precedente; notifica: testo da mostrare; azione_personale: nome esatto "
                                      "di una delle azioni personali del computer; crea_cartella e crea_file: "
                                      "percorso come 'Scrivania/Progetti' o 'Documenti/Scuola/appunti.txt' "
                                      "(senza indicazioni va sulla Scrivania); trova_file: parte del nome "
                                      "del file da cercare; leggi_file: percorso restituito da trova_file "
                                      "(legge pdf, docx, txt); crea_pdf: percorso del PDF da creare"},
            "valore": {"type": "string", "description": "Il dettaglio dell'azione (vedi sopra)"},
            "contenuto": {"type": "string", "description": "Solo per crea_file e crea_pdf: il testo"},
            "titolo": {"type": "string", "description": "Solo per crea_pdf: il titolo del documento"},
            "dispositivo": {"type": "string", "description": "Nome del computer, se ce n'è più di uno"}},
            "required": ["azione"]}}},
]


def eta_secondi(iso):
    pulita = re.sub(r"\.\d+", "", str(iso)).replace("Z", "+00:00")
    return (datetime.now(ZoneInfo("UTC")) - datetime.fromisoformat(pulita)).total_seconds()


def computer_collegati():
    """I computer con l'aiutante acceso (si fanno sentire ogni 30 secondi)."""
    if not memoria.attiva:
        return []
    try:
        righe = memoria._chiama("GET", "dispositivi", {"select": "nome,sistema,azioni,ultimo_contatto"})
    except Exception:
        return []
    return [r for r in righe if eta_secondi(r["ultimo_contatto"]) < 90]


def azione_pc(azione, valore="", dispositivo=None, contenuto="", titolo=""):
    collegati = computer_collegati()
    if not collegati:
        return "Nessun computer collegato: l'aiutante di Jarvis non è acceso (o il computer è spento)."
    nomi = [c["nome"] for c in collegati]
    if dispositivo and dispositivo not in nomi:
        dispositivo = next((n for n in nomi if n.lower() == str(dispositivo).lower()), None)
        if not dispositivo:
            return f"Non trovo quel computer. Quelli accesi sono: {', '.join(nomi)}."
    if not dispositivo:
        dispositivo = nomi[0]
    if azione == "crea_file":
        valore = json.dumps({"percorso": str(valore or ""), "contenuto": str(contenuto or "")}, ensure_ascii=False)
    if azione == "crea_pdf":
        valore = json.dumps({"percorso": str(valore or ""), "titolo": str(titolo or ""),
                             "contenuto": str(contenuto or "")}, ensure_ascii=False)
    riga = memoria._chiama("POST", "comandi", dati={"azione": azione, "valore": str(valore or ""),
                                                    "dispositivo": dispositivo})
    id_comando = riga[0]["id"]
    for _ in range(30 if azione in ("leggi_file", "trova_file") else 12):  # aspetta la risposta del computer
        time.sleep(1)
        stato = memoria._chiama("GET", "comandi", {"select": "stato,esito", "id": f"eq.{id_comando}"})
        if stato and stato[0]["stato"] in ("fatto", "errore", "scaduto"):
            return f"{dispositivo}: {stato[0]['esito']}"
    return f"Ordine inviato a {dispositivo}, ma non ha ancora risposto."


def salva_file(nome, contenuto, modo="crea"):
    """Mette il file in coda: lo scrive il browser, nella cartella che l'utente ha collegato."""
    if not str(contenuto).strip():
        return "Non c'è nessun testo da salvare."
    st.session_state.setdefault("coda_file", []).append({
        "id": uuid.uuid4().hex, "nome": str(nome).strip() or "nota.txt",
        "contenuto": str(contenuto), "modo": "aggiungi" if modo == "aggiungi" else "crea"})
    cartella = st.session_state.get("nome_cartella")
    if cartella:
        return f"Fatto: il file viene salvato ora nella cartella '{cartella}' del computer."
    return "Nessuna cartella collegata: il file viene scaricato nella cartella Download del dispositivo."


def telegram(metodo, **dati):
    token = segreto("TELEGRAM_TOKEN")
    if not token:
        raise RuntimeError("manca TELEGRAM_TOKEN nei Secrets")
    risposta = requests.post(f"https://api.telegram.org/bot{token}/{metodo}", json=dati, timeout=20).json()
    if not risposta.get("ok"):
        raise RuntimeError(risposta.get("description", "errore di Telegram"))
    return risposta["result"]


def invia_telegram(testo):
    if not segreto("TELEGRAM_TOKEN"):
        return "Telegram non è configurato: manca TELEGRAM_TOKEN nei Secrets."
    if not segreto("TELEGRAM_CHAT_ID"):
        return "Telegram non è ancora collegato: manca TELEGRAM_CHAT_ID nei Secrets (vedi il menu laterale)."
    telegram("sendMessage", chat_id=str(segreto("TELEGRAM_CHAT_ID")), text=str(testo).strip()[:4000])
    return "Messaggio inviato su Telegram."


def segreto_webhook():
    """Codice segreto condiviso con la funzione jarvis-telegram: solo Telegram conosce questo valore."""
    return hashlib.sha256(("jarvis-webhook:" + str(segreto("TELEGRAM_TOKEN"))).encode()).hexdigest()[:48]


def attiva_chat_telegram():
    url = (segreto("SUPABASE_URL") or "").rstrip("/") + "/functions/v1/jarvis-telegram"
    telegram("setWebhook", url=url, secret_token=segreto_webhook(), allowed_updates=["message"],
             drop_pending_updates=True)


@st.cache_data(ttl=120, show_spinner=False)
def stato_chat_telegram(_token):
    try:
        info = telegram("getWebhookInfo")
        return bool(info.get("url")), info.get("last_error_message") or ""
    except Exception as e:
        return False, str(e)


def trova_chat_telegram():
    """Cerca chi ha scritto /start al bot nelle ultime 24 ore."""
    chat = {}
    for aggiornamento in telegram("getUpdates", timeout=0):
        c = (aggiornamento.get("message") or {}).get("chat") or {}
        if c.get("type") == "private":
            chat[c["id"]] = " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x)
    return chat


# ---------------------------------------------------------------------------
# Segretario: quaderni, promemoria e agenda (tutto salvato su Supabase)
# ---------------------------------------------------------------------------
GIORNI_IT = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
           "settembre", "ottobre", "novembre", "dicembre"]


def con_zona(testo):
    """'2026-12-18 18:30' -> '2026-12-18 18:30 Europe/Rome' (ci pensa il database a fare i conti)."""
    s = str(testo or "").strip().replace("T", " ")
    if re.search(r"(Z|[+-]\d\d:?\d\d)$", s):
        return s
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        s += " 09:00"
    return s + " Europe/Rome"


def da_iso(iso):
    return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(FUSO)


def ora_it(iso):
    d = da_iso(iso)
    return f"{GIORNI_IT[d.weekday()]} {d.day} {MESI_IT[d.month - 1]} alle {d:%H:%M}"


def oggi():
    return datetime.now(FUSO).date()


def data_valida(testo, predefinita):
    try:
        return datetime.strptime(str(testo).strip()[:10], "%Y-%m-%d").date() if testo else predefinita
    except ValueError:
        return predefinita


def serve_memoria():
    if not memoria.attiva:
        raise RuntimeError("serve la memoria permanente (Supabase)")


def aggiungi_appunto(quaderno, testo, giorno=None):
    serve_memoria()
    quaderno = str(quaderno or "Appunti").strip()
    quaderno = quaderno[:1].upper() + quaderno[1:]
    g = data_valida(giorno, oggi())
    memoria._chiama("POST", "appunti", dati={"quaderno": quaderno, "giorno": g.isoformat(), "testo": str(testo).strip()})
    file = "" if computer_collegati() else " Il file sul computer si aggiornerà appena l'aiutante sarà acceso."
    return f"Aggiunto al quaderno {quaderno} per {GIORNI_IT[g.weekday()]} {g.day} {MESI_IT[g.month - 1]}.{file}"


def leggi_appunti(quaderno, dal=None, al=None):
    serve_memoria()
    inizio = data_valida(dal, oggi())
    fine = data_valida(al, inizio)
    righe = memoria._chiama("GET", "appunti", [
        ("select", "giorno,testo,creato"), ("quaderno", f"ilike.{str(quaderno).strip()}"),
        ("giorno", f"gte.{inizio.isoformat()}"), ("giorno", f"lte.{fine.isoformat()}"),
        ("order", "giorno.asc,creato.asc")])
    if not righe:
        return f"Nel quaderno {quaderno} non c'è niente in quel periodo."
    return "\n".join(f"{r['giorno']} {da_iso(r['creato']):%H:%M} · {r['testo']}" for r in righe)


def crea_promemoria(testo, quando, ripeti="nessuna", impegno=None):
    serve_memoria()
    ripeti = ripeti if ripeti in ("nessuna", "ogni_giorno", "ogni_settimana", "ogni_mese") else "nessuna"
    dati = {"testo": str(testo).strip(), "quando": con_zona(quando), "ripeti": ripeti}
    if impegno:
        dati["impegno"] = impegno
    riga = memoria._chiama("POST", "promemoria", dati=dati)[0]
    avviso = ""
    if da_iso(riga["quando"]) < datetime.now(FUSO):
        avviso = " Attenzione: quell'orario è già passato."
    if not (segreto("TELEGRAM_TOKEN") and segreto("TELEGRAM_CHAT_ID")):
        avviso += " Telegram non è collegato, quindi non potrò avvisarla."
    ripetizione = {"ogni_giorno": ", ogni giorno", "ogni_settimana": ", ogni settimana",
                   "ogni_mese": ", ogni mese"}.get(ripeti, "")
    return f"Promemoria {riga['id']} fissato per {ora_it(riga['quando'])}{ripetizione}.{avviso}"


def elenca_promemoria():
    serve_memoria()
    righe = memoria._chiama("GET", "promemoria", [("select", "id,testo,quando,ripeti"), ("inviato", "eq.false"),
                                                  ("order", "quando.asc"), ("limit", "30")])
    if not righe:
        return "Nessun promemoria in programma."
    return "\n".join(f"[{r['id']}] {ora_it(r['quando'])} · {r['testo']}"
                     + ("" if r["ripeti"] == "nessuna" else f" ({r['ripeti'].replace('_', ' ')})") for r in righe)


def cancella_promemoria(numero):
    serve_memoria()
    memoria._chiama("DELETE", "promemoria", {"id": f"eq.{int(numero)}"})
    return f"Promemoria {numero} cancellato."


def aggiungi_impegno(titolo, inizio, fine=None, luogo="", preavviso_minuti=30):
    serve_memoria()
    dati = {"titolo": str(titolo).strip(), "inizio": con_zona(inizio), "luogo": str(luogo or "").strip()}
    if fine:
        dati["fine"] = con_zona(fine)
    riga = memoria._chiama("POST", "agenda", dati=dati)[0]
    testo = f"Impegno {riga['id']} segnato: {riga['titolo']}, {ora_it(riga['inizio'])}"
    testo += f" ({dati['luogo']})." if dati["luogo"] else "."
    minuti = int(preavviso_minuti or 0)
    if minuti > 0:
        avviso = (da_iso(riga["inizio"]) - timedelta(minutes=minuti)).isoformat()
        crea_promemoria(f"Tra {minuti} minuti: {riga['titolo']}" + (f" ({dati['luogo']})" if dati["luogo"] else ""),
                        avviso, impegno=riga["id"])
        testo += f" La avviserò {minuti} minuti prima."
    return testo


def elenca_impegni(dal=None, al=None):
    serve_memoria()
    inizio = data_valida(dal, oggi())
    fine = data_valida(al, inizio + timedelta(days=7))
    righe = memoria._chiama("GET", "agenda", [
        ("select", "id,titolo,inizio,luogo"), ("inizio", f"gte.{con_zona(inizio.isoformat() + ' 00:00')}"),
        ("inizio", f"lt.{con_zona((fine + timedelta(days=1)).isoformat() + ' 00:00')}"), ("order", "inizio.asc")])
    if not righe:
        return "Nessun impegno in quel periodo."
    return "\n".join(f"[{r['id']}] {ora_it(r['inizio'])} · {r['titolo']}" + (f" ({r['luogo']})" if r.get("luogo") else "")
                     for r in righe)


def cancella_impegno(numero):
    serve_memoria()
    memoria._chiama("DELETE", "agenda", {"id": f"eq.{int(numero)}"})  # cancella anche il suo promemoria
    return f"Impegno {numero} cancellato."


STRUMENTI += [
    {"type": "function", "function": {
        "name": "aggiungi_appunto",
        "description": "Aggiunge una voce a un quaderno dell'utente (es. Dieta, Allenamenti, Spese, Diario). "
                       "Ogni quaderno diventa una cartella sul computer, con un file di testo per giorno.",
        "parameters": {"type": "object", "properties": {
            "quaderno": {"type": "string", "description": "Nome del quaderno, es. 'Dieta'"},
            "testo": {"type": "string", "description": "La voce, chiara e completa, es. 'Colazione: latte e due fette biscottate'"},
            "giorno": {"type": "string", "description": "AAAA-MM-GG, solo se non è oggi"}},
            "required": ["quaderno", "testo"]}}},
    {"type": "function", "function": {
        "name": "leggi_appunti",
        "description": "Legge le voci di un quaderno in un periodo (per rispondere a domande come 'cosa ho mangiato ieri?').",
        "parameters": {"type": "object", "properties": {
            "quaderno": {"type": "string"},
            "dal": {"type": "string", "description": "AAAA-MM-GG, predefinito oggi"},
            "al": {"type": "string", "description": "AAAA-MM-GG, predefinito uguale a 'dal'"}},
            "required": ["quaderno"]}}},
    {"type": "function", "function": {
        "name": "crea_promemoria",
        "description": "Fissa un promemoria che arriverà all'utente su Telegram all'ora indicata.",
        "parameters": {"type": "object", "properties": {
            "testo": {"type": "string", "description": "Cosa ricordare"},
            "quando": {"type": "string", "description": "Data e ora italiane, formato 'AAAA-MM-GG HH:MM'"},
            "ripeti": {"type": "string", "enum": ["nessuna", "ogni_giorno", "ogni_settimana", "ogni_mese"]}},
            "required": ["testo", "quando"]}}},
    {"type": "function", "function": {
        "name": "elenca_promemoria",
        "description": "Elenca i promemoria in programma, con il loro numero.",
        "parameters": {"type": "object", "properties": {"nota": {"type": "string", "description": "Facoltativo, lascia vuoto"}}}}},
    {"type": "function", "function": {
        "name": "cancella_promemoria",
        "description": "Cancella un promemoria usando il suo numero.",
        "parameters": {"type": "object", "properties": {"numero": {"type": "integer"}}, "required": ["numero"]}}},
    {"type": "function", "function": {
        "name": "aggiungi_impegno",
        "description": "Segna un impegno in agenda (appuntamento, visita, lezione, evento). Di norma avvisa 30 minuti prima.",
        "parameters": {"type": "object", "properties": {
            "titolo": {"type": "string"},
            "inizio": {"type": "string", "description": "Data e ora italiane, 'AAAA-MM-GG HH:MM'"},
            "fine": {"type": "string", "description": "Facoltativo, 'AAAA-MM-GG HH:MM'"},
            "luogo": {"type": "string"},
            "preavviso_minuti": {"type": "integer", "description": "Minuti di anticipo dell'avviso (0 = nessun avviso)"}},
            "required": ["titolo", "inizio"]}}},
    {"type": "function", "function": {
        "name": "elenca_impegni",
        "description": "Elenca gli impegni in agenda in un periodo, con il loro numero.",
        "parameters": {"type": "object", "properties": {
            "dal": {"type": "string", "description": "AAAA-MM-GG, predefinito oggi"},
            "al": {"type": "string", "description": "AAAA-MM-GG, predefinito tra 7 giorni"}}, "required": []}}},
    {"type": "function", "function": {
        "name": "cancella_impegno",
        "description": "Cancella un impegno dall'agenda usando il suo numero.",
        "parameters": {"type": "object", "properties": {"numero": {"type": "integer"}}, "required": ["numero"]}}},
]

FUNZIONI_SEGRETARIO = {
    "aggiungi_appunto": lambda a: aggiungi_appunto(a.get("quaderno"), a.get("testo", ""), a.get("giorno")),
    "leggi_appunti": lambda a: leggi_appunti(a.get("quaderno", ""), a.get("dal"), a.get("al")),
    "crea_promemoria": lambda a: crea_promemoria(a.get("testo", ""), a.get("quando", ""), a.get("ripeti", "nessuna")),
    "elenca_promemoria": lambda a: elenca_promemoria(),
    "cancella_promemoria": lambda a: cancella_promemoria(a.get("numero")),
    "aggiungi_impegno": lambda a: aggiungi_impegno(a.get("titolo", ""), a.get("inizio", ""), a.get("fine"),
                                                    a.get("luogo", ""), a.get("preavviso_minuti", 30)),
    "elenca_impegni": lambda a: elenca_impegni(a.get("dal"), a.get("al")),
    "cancella_impegno": lambda a: cancella_impegno(a.get("numero")),
}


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
        if nome == "salva_file":
            return salva_file(argomenti.get("nome", ""), argomenti.get("contenuto", ""), argomenti.get("modo", "crea"))
        if nome == "invia_telegram":
            return invia_telegram(argomenti.get("testo", ""))
        if nome in FUNZIONI_SEGRETARIO:
            return FUNZIONI_SEGRETARIO[nome](argomenti)
        if nome == "azione_pc":
            return azione_pc(argomenti.get("azione", ""), argomenti.get("valore", ""), argomenti.get("dispositivo"),
                             argomenti.get("contenuto", ""), argomenti.get("titolo", ""))
        return f"Strumento sconosciuto: {nome}"
    except Exception as e:
        return f"Errore durante {nome}: {e}"


ETICHETTE = {
    "cerca_sul_web": lambda a: f"Cerco: {a.get('query', '')}",
    "leggi_pagina": lambda a: f"Leggo: {a.get('url', '')}",
    "salva_ricordo": lambda a: f"Memorizzo: {a.get('testo', '')}",
    "dimentica_ricordo": lambda a: f"Dimentico il ricordo {a.get('numero', '')}",
    "salva_file": lambda a: f"Salvo il file: {a.get('nome', '')}",
    "invia_telegram": lambda a: "Invio un messaggio su Telegram",
    "aggiungi_appunto": lambda a: f"Scrivo nel quaderno {a.get('quaderno', '')}",
    "leggi_appunti": lambda a: f"Leggo il quaderno {a.get('quaderno', '')}",
    "crea_promemoria": lambda a: "Fisso un promemoria",
    "elenca_promemoria": lambda a: "Guardo i promemoria",
    "cancella_promemoria": lambda a: "Cancello un promemoria",
    "aggiungi_impegno": lambda a: "Segno in agenda",
    "elenca_impegni": lambda a: "Guardo l'agenda",
    "cancella_impegno": lambda a: "Cancello un impegno",
    "azione_pc": lambda a: f"Comando al computer: {a.get('azione', '')} {a.get('valore', '')}".strip(),
}


# ---------------------------------------------------------------------------
# Cervello: Gemini, con Groq come riserva se Gemini è al limite
# ---------------------------------------------------------------------------
def cervelli():
    elenco = []
    if segreto("MISTRAL_API_KEY"):
        elenco.append(("Mistral", OpenAI(
            api_key=segreto("MISTRAL_API_KEY"),
            base_url="https://api.mistral.ai/v1",
            max_retries=0, timeout=90),
            segreto("MISTRAL_MODEL", "mistral-large-latest")))
    if segreto("GROQ_API_KEY"):
        elenco.append(("Groq", OpenAI(
            api_key=segreto("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
            max_retries=1, timeout=90),
            segreto("GROQ_MODEL", "openai/gpt-oss-120b")))
        elenco.append(("Groq 2", OpenAI(
            api_key=segreto("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
            max_retries=1, timeout=90),
            segreto("GROQ_MODEL_2", "openai/gpt-oss-20b")))
    if segreto("GEMINI_API_KEY"):
        elenco.append(("Gemini", OpenAI(
            api_key=segreto("GEMINI_API_KEY"),
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            max_retries=1, timeout=90),
            segreto("GEMINI_MODEL", "gemini-3.5-flash-lite")))
    return elenco


def istruzioni_di_sistema(ricordi):
    ora = datetime.now(FUSO)
    giorni = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
    mesi = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
            "settembre", "ottobre", "novembre", "dicembre"]
    adesso = f"{giorni[ora.weekday()]} {ora.day} {mesi[ora.month - 1]} {ora.year}, ore {ora:%H:%M}"
    elenco = "\n".join(f"[{r['id']}] {r['testo']}" for r in ricordi) or "(ancora nessun ricordo)"
    cartella = st.session_state.get("nome_cartella") or "nessuna (i file verranno scaricati nella cartella Download)"
    tg = "collegato" if segreto("TELEGRAM_TOKEN") and segreto("TELEGRAM_CHAT_ID") else "non ancora collegato"
    pc = "; ".join(f"{c['nome']} ({c['sistema']}), azioni personali: {', '.join(c.get('azioni') or []) or 'nessuna'}"
                   for c in computer_collegati()) or "nessuno acceso"
    return f"""Sei JARVIS, l'assistente personale dell'utente. Stile: elegante, calmo, preciso, con un tocco di ironia garbata.
Rispondi in italiano (salvo richiesta diversa). Parli a voce: risposte brevi e naturali, di norma 2-4 frasi, senza elenchi puntati, titoli o formattazione.

Data e ora attuali (Italia): {adesso}.

Cosa ricordi dell'utente (memoria permanente, il numero tra parentesi serve per eliminare un ricordo):
{elenco}

Regole:
- Per tutto ciò che può essere cambiato di recente (notizie, prezzi, meteo, orari, risultati, persone in carica) usa cerca_sul_web prima di rispondere.
- Se un risultato non basta, usa leggi_pagina sul link più promettente.
- Quando l'utente ti dice qualcosa di stabile su di sé (nome, gusti, famiglia, lavoro, obiettivi) o ti chiede di ricordare qualcosa, usa salva_ricordo. Non salvare mai password, codici o dati bancari.
- Se un ricordo è sbagliato o superato, eliminalo con dimentica_ricordo ed eventualmente salvane uno nuovo.
- Non citare le fonti, non nominare i siti consultati e non inserire link, a meno che l'utente non lo chieda esplicitamente.
- Vai dritto al punto: niente premesse, niente riepiloghi finali, niente domande di cortesia alla fine.
- Se l'utente chiede più dettagli, allora puoi essere più ampio.
- Cartella del computer collegata: {cartella}. Usa salva_file solo quando l'utente chiede di creare o aggiornare un file: nome breve e chiaro, testo semplice (per le liste, una voce per riga).
- Telegram: {tg}. Usa invia_telegram solo quando l'utente chiede di mandargli qualcosa su Telegram; il messaggio arriva solo a lui. Se Telegram non è collegato, diglielo.
- Computer con l'aiutante acceso: {pc}. Usa azione_pc solo quando l'utente chiede di fare qualcosa sul computer (aprire o chiudere app e siti, volume, musica, bloccare lo schermo, una notifica, una delle sue azioni personali, creare cartelle o file). Se un computer è acceso e l'utente chiede di creare una cartella o un file sul computer, usa azione_pc con crea_cartella o crea_file; usa salva_file solo se nessun computer è acceso.
- Documenti sul computer: per analizzare un file del computer usa prima azione_pc trova_file (se non conosci il percorso esatto), poi leggi_file. Per "fammi un resoconto in PDF" scrivi un resoconto ordinato (titoli con #, punti elenco con -) e salvalo con azione_pc crea_pdf (di norma sulla Scrivania); poi rispondi a voce con una sintesi di due frasi.
- Quando ricevi il contenuto di un file allegato, analizzalo come chiesto; se l'utente non dice cosa fare, fai un riassunto chiaro. Per le azioni personali usa il nome esatto dell'elenco. Se nessun computer è acceso, diglielo.
- Quaderni: quando l'utente ti chiede di annotare qualcosa in un quaderno (es. "aggiungi alla dieta quello che ho mangiato a colazione"), usa aggiungi_appunto con un testo chiaro che inizia con il momento, es. "Colazione: …". Se dice "ieri" o un altro giorno, passa la data. Per domande su cosa ha scritto, usa leggi_appunti.
- Promemoria e agenda: per "ricordami…" usa crea_promemoria; per appuntamenti e impegni usa aggiungi_impegno (avvisa da solo 30 minuti prima). Calcola sempre data e ora esatte partendo da data e ora attuali. Per cancellare, prima elenca e poi usa il numero.
- Dopo aver salvato un file, mandato un messaggio o fatto un'azione sul computer, conferma in una frase.
- Non inventare: se non sai una cosa e non riesci a trovarla, dillo."""


def contesto(storia, quanti, lunghezza):
    """Gli ultimi messaggi, accorciati: meno testo da rileggere = meno limiti raggiunti.
    Un file allegato negli ultimi messaggi resta intero, così si possono fare domande su di esso."""
    recenti = storia[-quanti:]
    risultato = []
    for i, m in enumerate(recenti):
        limite = 40000 if "[File allegato: " in m["content"] and i >= len(recenti) - 6 else lunghezza
        testo = m["content"] if len(m["content"]) <= limite else m["content"][:limite] + "…"
        risultato.append({"role": m["role"], "content": testo})
    return risultato


_ultima_chiamata = {"Mistral": 0.0}


def chiedi(client, modello, messaggi, nome=""):
    """Una chiamata al modello; se il limite al minuto è appena superato, aspetta e riprova una volta."""
    def chiama():
        if nome == "Mistral":  # piano gratuito: al massimo 1 richiesta al secondo
            attesa_minima = 1.1 - (time.time() - _ultima_chiamata["Mistral"])
            if attesa_minima > 0:
                time.sleep(attesa_minima)
            _ultima_chiamata["Mistral"] = time.time()
        return client.chat.completions.create(model=modello, messages=messaggi, tools=STRUMENTI)
    try:
        return chiama()
    except Exception as e:
        attesa = re.search(r"try again in ([\d.]+)s", str(e))
        if attesa and float(attesa.group(1)) <= 20:
            time.sleep(float(attesa.group(1)) + 0.5)
            return chiama()
        if "429" in str(e) and nome == "Mistral":
            time.sleep(2.5)
            return chiama()
        raise


def pensa(storia, stato):
    """Fa ragionare il modello, gli lascia usare gli strumenti e restituisce la risposta finale."""
    elenco_cervelli = cervelli()
    if not elenco_cervelli:
        return "Non ho ancora un cervello: manca MISTRAL_API_KEY (o GROQ_API_KEY) nei Secrets di Streamlit."

    errori = []
    for nome, client, modello in elenco_cervelli:
        # Groq gratuito accetta poco testo al minuto: gli diamo una memoria a breve termine più corta
        quanti, lunghezza = (6, 600) if nome.startswith("Groq") else (MAX_MESSAGGI_CONTESTO, 1500)
        messaggi = [{"role": "system", "content": istruzioni_di_sistema(memoria.ricordi())}]
        messaggi += contesto(storia, quanti, lunghezza)
        try:
            for _ in range(6):  # al massimo 6 giri di strumenti per domanda
                risposta = chiedi(client, modello, messaggi, nome)
                msg = risposta.choices[0].message
                if not msg.tool_calls:
                    return (msg.content or "").strip() or "…"
                messaggi.append({
                    "role": "assistant",
                    "content": msg.content or ("" if nome == "Mistral" else None),
                    "tool_calls": [tc.model_dump(exclude_none=True) for tc in msg.tool_calls],
                })
                for tc in msg.tool_calls:
                    try:
                        argomenti = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        argomenti = {}
                    etichetta = ETICHETTE.get(tc.function.name, lambda a: tc.function.name)(argomenti)
                    stato.update(label=etichetta)
                    st.session_state.ultima_azione = etichetta
                    stato.write(etichetta)
                    esito = esegui_strumento(tc.function.name, argomenti)
                    risposta_strumento = {"role": "tool", "tool_call_id": tc.id, "content": str(esito)}
                    if nome == "Mistral":
                        risposta_strumento["name"] = tc.function.name
                    messaggi.append(risposta_strumento)
            return "Ho fatto troppi passaggi senza arrivare a una conclusione. Può riformulare la domanda?"
        except Exception as e:
            errori.append(f"{nome}: {str(e)[:220]}")
            stato.write(f"{nome} non disponibile, provo un'alternativa…")
            continue
    st.session_state.ultima_azione = " | ".join(errori)
    return ("Mi scusi, in questo momento ho raggiunto i limiti gratuiti dei miei cervelli. "
            "Riprovi tra un minuto; se succede spesso, apra il pannello Ultima operazione per i dettagli.")



# ---------------------------------------------------------------------------
# Interfaccia HUD
# ---------------------------------------------------------------------------
# Le icone attorno all'anello: (etichetta, icona, richiesta da inviare a Jarvis).
# Per cambiarne una basta modificare la riga corrispondente.
NODI = [
    ("CHAT", ":material/folder_open:", "__CHAT__"),  # apre la cartella con la conversazione
    ("NOTIZIE", ":material/newspaper:",
     "Quali sono le notizie più importanti di oggi, in Italia e nel mondo?"),
    ("METEO", ":material/partly_cloudy_day:",
     "Che tempo fa oggi e domani dove vivo? Se non sai dove vivo, chiedimelo."),
    ("MERCATI", ":material/monitoring:",
     "Come stanno andando oggi i mercati? Principali indici, euro/dollaro e bitcoin."),
    ("TECNOLOGIA", ":material/memory:",
     "Quali sono le novità più interessanti di oggi nel mondo della tecnologia?"),
    ("SPORT", ":material/sports_soccer:",
     "Dammi i risultati e le notizie sportive più importanti di oggi."),
    ("MUSICA", ":material/music_note:",
     "Consigliami qualche brano da ascoltare oggi in base ai miei gusti. Se non li conosci ancora, chiedimeli."),
    ("CINEMA", ":material/movie:",
     "Cosa c'è di interessante da vedere al cinema o in streaming in questo periodo?"),
    ("RICETTE", ":material/restaurant:",
     "Proponimi una ricetta per stasera, semplice e veloce."),
    ("VIAGGI", ":material/flight_takeoff:",
     "Proponimi un'idea per una gita o un weekend fuori porta, partendo da dove vivo."),
    ("MEMORIA", ":material/neurology:",
     "Cosa ricordi di me?"),
    ("BLOCCA", ":material/lock:", None),  # chiude la sessione e richiede la password
]
RAGGIO_NODI = 42  # distanza delle icone dal centro, in percentuale


def angolo(i):
    return -math.pi / 2 + 2 * math.pi * i / len(NODI)


def posizione(i, raggio=RAGGIO_NODI):
    return 50 + raggio * math.cos(angolo(i)), 50 + raggio * math.sin(angolo(i))


def svg_anello():
    raggi = []
    for i in range(len(NODI)):
        c, s = math.cos(angolo(i)), math.sin(angolo(i))
        raggi.append(f'<line x1="{50 + 22.5 * c:.2f}" y1="{50 + 22.5 * s:.2f}" x2="{50 + 37.5 * c:.2f}" '
                     f'y2="{50 + 37.5 * s:.2f}" stroke="{CIANO}" stroke-opacity="0.16" stroke-width="0.15"/>')
    cerchio = f'cx="50" cy="50" fill="none" stroke="{CIANO}"'
    return (
        '<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">'
        '<defs><filter id="bagliore" x="-20%" y="-20%" width="140%" height="140%">'
        '<feGaussianBlur stdDeviation="0.7" result="b"/><feMerge><feMergeNode in="b"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
        f'<circle {cerchio} r="49" stroke-opacity="0.07" stroke-width="0.15"/>'
        f'<circle {cerchio} r="{RAGGIO_NODI}" stroke-opacity="0.4" stroke-width="0.3" '
        'stroke-dasharray="0.2 1.15" stroke-linecap="round"/>'
        + "".join(raggi) +
        '<g class="hud-ruota">'
        f'<circle {cerchio} r="33.5" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="0.12 1.3"/>'
        f'<circle {cerchio} r="35.5" stroke-opacity="0.35" stroke-width="0.2" stroke-dasharray="18 7 4 9 26 6"/>'
        '</g>'
        '<g class="anello-voce">'
        '<g class="hud-ruota-inv">'
        f'<circle {cerchio} r="28" stroke-opacity="0.75" stroke-width="0.7" '
        'stroke-dasharray="24 5 9 13 34 7" filter="url(#bagliore)"/>'
        '</g>'
        f'<circle {cerchio} r="22.5" stroke-opacity="0.95" stroke-width="0.45" filter="url(#bagliore)"/>'
        f'<circle {cerchio} r="20.5" stroke-opacity="0.22" stroke-width="0.15"/>'
        '</g>'
        '</svg>'
    )


SVG_ANELLO = svg_anello()


def hud_html(stato="STANDBY", attivo=False):
    etichette = []
    for i, (nome, _, _) in enumerate(NODI):
        x, y = posizione(i)
        etichette.append(f'<div class="hud-etichetta" style="left:{x:.2f}%;top:{y + 5.4:.2f}%">{nome}</div>')
    return (
        '<div class="hud-bg">' + SVG_ANELLO + "".join(etichette) +
        '<div class="hud-centro"><div class="hud-nome">J.A.R.V.I.S.</div></div>'
        '<div class="hud-tocco" title="Accendi o spegni le orecchie"></div>'
        f'<div class="hud-stato{" attivo" if attivo else ""}">◆ {stato}</div>'
        '<div class="hud-suggerimento">TOCCA IL CENTRO PER ACCENDERE LE ORECCHIE</div>'
        '</div>'
    )


OROLOGIO = """
<html><head>
<link href="https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;600&family=JetBrains+Mono:wght@300&display=swap" rel="stylesheet">
<style>
body {margin: 0; background: transparent; overflow: hidden;}
.ora {font-family: 'Rajdhani', sans-serif; font-weight: 500; font-size: 68px; line-height: 1;
      color: #AFC0C9; letter-spacing: 2px;}
.sec {font-family: 'JetBrains Mono', monospace; font-size: 15px; color: #7DD3FC; vertical-align: top; margin-left: 6px;}
.data {margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(125, 211, 252, 0.28); display: inline-block;
       font-family: 'Rajdhani', sans-serif; font-weight: 600; letter-spacing: 0.28em; font-size: 12px; color: #6F8592;}
</style></head><body>
<div class="ora"><span id="o">--:--</span><span class="sec" id="s"></span></div>
<div class="data" id="d"></div>
<script>
function aggiorna() {
  const adesso = new Date();
  const parti = new Intl.DateTimeFormat('it-IT', {timeZone: 'Europe/Rome', hour: '2-digit', minute: '2-digit',
                                                 second: '2-digit', hour12: false}).formatToParts(adesso);
  const v = t => parti.find(p => p.type === t).value;
  document.getElementById('o').textContent = v('hour') + ':' + v('minute');
  document.getElementById('s').textContent = v('second');
  document.getElementById('d').textContent = adesso.toLocaleDateString('it-IT', {timeZone: 'Europe/Rome',
      weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'}).toUpperCase();
}
aggiorna(); setInterval(aggiorna, 1000);
</script></body></html>
"""

def barra(etichetta, valore, massimo):
    pct = 0 if not massimo else max(0, min(100, round(valore / massimo * 100)))
    return (f'<div class="riga"><span>{etichetta}</span><b>{valore} / {massimo}</b></div>'
            f'<div class="barra"><div style="width:{pct}%"></div></div>')



# ---------------------------------------------------------------------------
# Voce: ascolto (Groq Whisper) e parola (Kokoro, con la voce del browser come riserva)
# ---------------------------------------------------------------------------
URL_KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
FILE_KOKORO = ["kokoro-v1.0.int8.onnx", "voices-v1.0.bin"]
VOCE_MAX_CARATTERI = int(segreto("VOCE_MAX_CARATTERI", 700))


def trascrivi(audio_byte, tipo="audio/webm"):
    """Trasforma la registrazione del microfono in testo, con Whisper su Groq (gratis)."""
    estensione = {"audio/mp4": "mp4", "audio/ogg": "ogg", "audio/wav": "wav", "audio/mpeg": "mp3"}.get(
        tipo.split(";")[0].strip(), "webm")
    chiave = segreto("GROQ_API_KEY")
    if not chiave:
        raise RuntimeError("per usare il microfono serve GROQ_API_KEY nei Secrets")
    client = OpenAI(api_key=chiave, base_url="https://api.groq.com/openai/v1", timeout=60)
    risultato = client.audio.transcriptions.create(
        model=segreto("WHISPER_MODEL", "whisper-large-v3-turbo"),
        file=(f"voce.{estensione}", audio_byte, tipo.split(";")[0].strip() or "audio/webm"),
        language="it",
    )
    return (risultato.text or "").strip()


def testo_da_leggere(testo):
    """Toglie link, simboli e codice, e tiene solo l'inizio della risposta."""
    t = re.sub(r"```.*?```", " ", testo, flags=re.S)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"(?m)^\s*([-•*]|\d+[.)])\s+", "", t)
    t = re.sub(r"[*_#>`|~]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > VOCE_MAX_CARATTERI:
        taglio = t[:VOCE_MAX_CARATTERI]
        fine = max(taglio.rfind(". "), taglio.rfind("! "), taglio.rfind("? "))
        t = taglio[:fine + 1] if fine > 80 else taglio.rsplit(" ", 1)[0] + "…"
    return t


@st.cache_resource(show_spinner=False)
def carica_kokoro():
    """Scarica una sola volta il modello di voce (circa 140 MB) e lo tiene pronto."""
    from kokoro_onnx import Kokoro
    cartella = Path(tempfile.gettempdir()) / "kokoro"
    cartella.mkdir(exist_ok=True)
    percorsi = []
    for nome in FILE_KOKORO:
        destinazione = cartella / nome
        if not destinazione.exists():
            temporaneo = destinazione.with_suffix(".parziale")
            with requests.get(URL_KOKORO + nome, stream=True, timeout=300) as r:
                r.raise_for_status()
                with open(temporaneo, "wb") as f:
                    for blocco in r.iter_content(1 << 20):
                        f.write(blocco)
            temporaneo.rename(destinazione)
        percorsi.append(str(destinazione))
    return Kokoro(*percorsi)


def sintetizza(testo):
    """Restituisce l'audio WAV della frase, letto dalla voce di Kokoro."""
    import numpy as np
    kokoro = carica_kokoro()
    campioni, frequenza = kokoro.create(
        testo,
        voice=segreto("VOCE", "im_nicola"),
        speed=float(segreto("VOCE_VELOCITA", 1.0)),
        lang="it",
    )
    pcm = (np.clip(campioni, -1, 1) * 32767).astype("<i2").tobytes()
    uscita = io.BytesIO()
    with wave.open(uscita, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(frequenza)
        w.writeframes(pcm)
    return uscita.getvalue()


# Questo codice gira nella pagina del browser: suona la voce e fa pulsare l'anello
VOCE_JS = r"""
if (!window.__jarvisVoce) {
  const V = window.__jarvisVoce = {ctx: null, sorgente: null, raf: null};
  V.sblocca = function () {
    try {
      if (!V.ctx) V.ctx = new (window.AudioContext || window.webkitAudioContext)();
      if (V.ctx.state === 'suspended') V.ctx.resume();
    } catch (e) {}
  };
  ['pointerdown', 'touchend', 'keydown'].forEach(ev => document.addEventListener(ev, V.sblocca, true));
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.hud-stato')) V.ferma(); }, true);
  V.hud = () => document.querySelector('.st-key-hud');
  V.livello = v => { const h = V.hud(); if (h) h.style.setProperty('--voce', Math.max(0, Math.min(1, v)).toFixed(3)); };
  V.inizio = function () {
    const h = V.hud(); if (!h) return;
    h.classList.add('parla');
    const s = h.querySelector('.hud-stato');
    if (s) { s.textContent = '◆ IN COMUNICAZIONE'; s.classList.add('attivo'); }
  };
  V.fine = function () {
    cancelAnimationFrame(V.raf); V.livello(0);
    const h = V.hud(); if (!h) return;
    h.classList.remove('parla');
    const s = h.querySelector('.hud-stato');
    if (s) { s.textContent = '◆ STANDBY'; s.classList.remove('attivo'); }
  };
  V.dopo = function () {
    const M = window.__jarvisMic;
    if (M && M.orecchie && M.avvia) setTimeout(() => M.avvia(), 400);
  };
  V.ferma = function () {
    try { if (V.sorgente) { V.sorgente.onended = null; V.sorgente.stop(); } } catch (e) {}
    try { if (window.speechSynthesis) speechSynthesis.cancel(); } catch (e) {}
    V.sorgente = null; V.fine();
  };
  V.pulsante = function (azione) {
    let b = document.getElementById('jarvis-attiva-voce');
    if (!b) { b = document.createElement('button'); b.id = 'jarvis-attiva-voce'; document.body.appendChild(b); }
    b.textContent = '🔊  ASCOLTA JARVIS';
    b.onclick = () => { V.sblocca(); b.remove(); setTimeout(azione, 80); };
  };
  V.parlaAudio = async function (b64) {
    V.ferma(); V.sblocca();
    if (!V.ctx || V.ctx.state !== 'running') { V.pulsante(() => V.parlaAudio(b64)); return; }
    const bin = atob(b64); const byte = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) byte[i] = bin.charCodeAt(i);
    const audio = await V.ctx.decodeAudioData(byte.buffer);
    const src = V.ctx.createBufferSource(); src.buffer = audio;
    const an = V.ctx.createAnalyser(); an.fftSize = 1024;
    src.connect(an); an.connect(V.ctx.destination);
    const dati = new Uint8Array(an.fftSize); let morbido = 0;
    const ciclo = () => {
      an.getByteTimeDomainData(dati);
      let s = 0; for (const v of dati) { const x = (v - 128) / 128; s += x * x; }
      morbido = morbido * 0.6 + Math.sqrt(s / dati.length) * 4.5 * 0.4;
      V.livello(morbido); V.raf = requestAnimationFrame(ciclo);
    };
    src.onended = () => { V.fine(); V.dopo(); }; V.sorgente = src; V.inizio(); src.start(); ciclo();
  };
  V.parlaTesto = function (testo) {
    V.ferma();
    if (!window.speechSynthesis) return;
    const u = new SpeechSynthesisUtterance(testo); u.lang = 'it-IT';
    const voci = speechSynthesis.getVoices().filter(v => v.lang && v.lang.toLowerCase().startsWith('it'));
    if (voci.length) u.voice = voci[0];
    const ciclo = () => { V.livello(0.25 + Math.random() * 0.55); V.raf = setTimeout(() => requestAnimationFrame(ciclo), 90); };
    u.onstart = () => { V.inizio(); ciclo(); };
    u.onend = () => { clearTimeout(V.raf); V.fine(); V.dopo(); };
    u.onerror = () => { clearTimeout(V.raf); V.fine(); };
    speechSynthesis.speak(u);
  };
}
"""


def componente_voce(comando=""):
    """Inserisce nella pagina il motore della voce ed eventualmente fa parlare Jarvis."""
    components.html(
        "<script>try{const W=window.parent;W.Function(" + json.dumps(VOCE_JS) + ")();"
        + comando + "}catch(e){console.log('Voce Jarvis:',e);}</script>",
        height=0,
    )


# --- caricamento della conversazione salvata ---
if "storia" not in st.session_state:
    try:
        st.session_state.storia = memoria.carica_conversazione()
    except Exception as e:
        st.session_state.storia = []
        st.warning(f"Non riesco a leggere la memoria: {e}")

try:
    elenco_ricordi = memoria.ricordi()
    errore_memoria = None
except Exception as e:
    elenco_ricordi, errore_memoria = [], str(e)

nomi_cervelli = [n for n, _, _ in cervelli()]

# --- cartella del computer: il browser (Chrome) scrive i file che Jarvis prepara ---
CARTELLA_JS = r"""
export default function (component) {
  const {parentElement, setStateValue, setTriggerValue, data} = component;
  const F = window.__jarvisFile = window.__jarvisFile || {fatti: new Set()};
  F.stato = setStateValue; F.esito = setTriggerValue; F.data = data;
  const btn = parentElement.querySelector('#collega');
  const info = parentElement.querySelector('#info');
  const supportato = 'showDirectoryPicker' in window;

  const db = () => new Promise((ok, ko) => {
    const r = indexedDB.open('jarvis', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('cartelle');
    r.onsuccess = () => ok(r.result); r.onerror = () => ko(r.error);
  });
  const salvaHandle = async h => { const d = await db(); d.transaction('cartelle', 'readwrite').objectStore('cartelle').put(h, 'principale'); };
  const leggiHandle = async () => {
    const d = await db();
    return new Promise(ok => {
      const q = d.transaction('cartelle').objectStore('cartelle').get('principale');
      q.onsuccess = () => ok(q.result || null); q.onerror = () => ok(null);
    });
  };

  const aggiorna = () => {
    if (!supportato) { btn.style.display = 'none'; info.textContent = 'Questo browser non può usare cartelle: i file verranno scaricati.'; return; }
    if (F.cartella) { info.textContent = 'Collegata: ' + F.cartella.name; btn.textContent = 'Cambia cartella'; }
    else if (F.inAttesa) { info.textContent = 'Da riattivare: ' + F.inAttesa.name; btn.textContent = 'Riattiva la cartella'; }
    else { info.textContent = 'Nessuna cartella collegata'; btn.textContent = 'Collega una cartella'; }
  };
  const annuncia = () => F.stato('cartella', F.cartella ? F.cartella.name : '');

  const riattiva = async () => {
    try {
      if (F.inAttesa && (await F.inAttesa.requestPermission({mode: 'readwrite'})) === 'granted') {
        F.cartella = F.inAttesa; F.inAttesa = null; return true;
      }
    } catch (e) {}
    return false;
  };
  btn.onclick = async () => {
    try {
      if (!(await riattiva())) {
        F.cartella = await window.showDirectoryPicker({id: 'jarvis', mode: 'readwrite'});
        F.inAttesa = null; await salvaHandle(F.cartella);
      }
    } catch (e) {}
    aggiorna(); annuncia(); esegui();
  };

  const pulisci = n => (String(n || 'nota').replace(/[\\/:*?"<>|]/g, '-').trim() || 'nota');
  const esiste = async nome => { try { await F.cartella.getFileHandle(nome); return true; } catch (e) { return false; } };
  const scrivi = async op => {
    let nome = pulisci(op.nome);
    if (!/\.[a-z0-9]{1,5}$/i.test(nome)) nome += '.txt';
    if (!F.cartella) {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([op.contenuto], {type: 'text/plain;charset=utf-8'}));
      a.download = nome; document.body.appendChild(a); a.click(); a.remove();
      return {id: op.id, ok: true, messaggio: 'Scaricato ' + nome};
    }
    if (op.modo === 'aggiungi') {
      const fh = await F.cartella.getFileHandle(nome, {create: true});
      const vecchio = await (await fh.getFile()).text();
      const w = await fh.createWritable();
      await w.write(vecchio.trim() ? vecchio.replace(/\s*$/, '') + '\n' + op.contenuto : op.contenuto);
      await w.close();
      return {id: op.id, ok: true, messaggio: 'Aggiunto a ' + nome + ' in ' + F.cartella.name};
    }
    const est = (nome.match(/(\.[^.]+)$/) || [''])[0], base = nome.slice(0, nome.length - est.length);
    let finale = nome, n = 2;
    while (await esiste(finale)) finale = base + ' (' + (n++) + ')' + est;   // non sovrascrive mai
    const fh = await F.cartella.getFileHandle(finale, {create: true});
    const w = await fh.createWritable(); await w.write(op.contenuto); await w.close();
    return {id: op.id, ok: true, messaggio: 'Creato ' + finale + ' in ' + F.cartella.name};
  };

  const pulsanteRiattiva = () => {
    let b = document.getElementById('jarvis-riattiva-cartella');
    if (!b) { b = document.createElement('button'); b.id = 'jarvis-riattiva-cartella'; document.body.appendChild(b); }
    b.textContent = '📁  CONSENTI A JARVIS DI SCRIVERE IN ' + F.inAttesa.name.toUpperCase();
    b.onclick = async () => { b.remove(); await riattiva(); aggiorna(); annuncia(); esegui(true); };
  };
  const esegui = async (forza) => {
    const ops = ((F.data && F.data.operazioni) || []).filter(o => !F.fatti.has(o.id));
    if (!ops.length || F.inCorso) return;
    if (!F.cartella && F.inAttesa && !forza) { pulsanteRiattiva(); return; }
    F.inCorso = true; const esiti = [];
    for (const op of ops) {
      F.fatti.add(op.id);
      try { esiti.push(await scrivi(op)); }
      catch (e) { esiti.push({id: op.id, ok: false, messaggio: String((e && e.message) || e)}); }
    }
    F.inCorso = false; F.esito('esiti', esiti);
  };

  aggiorna();
  if (!F.caricata) {
    F.caricata = true;
    if (supportato) {
      leggiHandle().then(async h => {
        if (h) {
          const permesso = await h.queryPermission({mode: 'readwrite'});
          if (permesso === 'granted') F.cartella = h; else F.inAttesa = h;
        }
        aggiorna(); annuncia(); esegui();
      }).catch(() => { esegui(); });
    } else { esegui(); }
  } else { esegui(); }
}
"""

CARTELLA_CSS = """
#info {font-family: 'Rajdhani', sans-serif; font-size: 0.9rem; color: #9FB3BF; margin-bottom: 8px;}
#collega {width: 100%; padding: 8px 10px; cursor: pointer; font-family: 'Rajdhani', sans-serif; font-weight: 700;
          letter-spacing: 0.12em; color: #7DD3FC; background: transparent; border: 1px solid rgba(125, 211, 252, 0.5);}
#collega:hover {background: rgba(125, 211, 252, 0.1);}
"""

try:
    from streamlit.components import v2 as componenti_v2
    CARTELLA = componenti_v2.component(
        "jarvis_cartella", html='<div id="info"></div><button id="collega">Collega una cartella</button>',
        css=CARTELLA_CSS, js=CARTELLA_JS)
except Exception:
    CARTELLA = None

# --- menu laterale (si apre con la freccetta in alto a sinistra) ---
with st.sidebar:
    st.markdown("#### Memoria")
    if errore_memoria:
        st.caption(f"Memoria non raggiungibile: {errore_memoria}")
    elif not elenco_ricordi:
        st.caption("Ancora nessun ricordo.")
    for r in elenco_ricordi:
        c1, c2 = st.columns([0.85, 0.15])
        c1.markdown(f'<div class="ricordo">{escape(r["testo"])}</div>', unsafe_allow_html=True)
        if c2.button("✕", key=f"del{r['id']}", help="Dimentica"):
            memoria.dimentica(r["id"])
            st.rerun()
    st.divider()
    st.toggle("Risposte a voce", value=True, key="voce_attiva",
              help="Jarvis legge ad alta voce le risposte")

    st.markdown("#### Telegram")
    if not segreto("TELEGRAM_TOKEN"):
        st.caption("Non configurato: manca TELEGRAM_TOKEN nei Secrets.")
    elif segreto("TELEGRAM_CHAT_ID"):
        attiva, ultimo_errore = stato_chat_telegram(segreto("TELEGRAM_TOKEN"))
        st.caption("Messaggi da Jarvis: collegati ✓  \n"
                   + ("Chat su Telegram: attiva ✓" if attiva else "Chat su Telegram: non ancora attiva"))
        if ultimo_errore:
            st.caption(f"Ultimo errore della chat: {ultimo_errore}")
        if st.button("Riattiva la chat su Telegram" if attiva else "Attiva la chat su Telegram",
                     use_container_width=True):
            try:
                attiva_chat_telegram()
                stato_chat_telegram.clear()
                st.success("Fatto! Ora può scrivere o mandare vocali a Jarvis su Telegram.")
            except Exception as e:
                st.error(f"Telegram: {e}")
    else:
        st.caption("Scriva /start al suo bot su Telegram, poi prema il pulsante.")
        if st.button("Trova il mio codice Telegram", use_container_width=True):
            try:
                chat = trova_chat_telegram()
                if not chat:
                    st.warning("Nessun messaggio trovato: scriva /start al bot e riprovi.")
                for id_chat, nome_chat in chat.items():
                    st.caption(f"Chat di {nome_chat or 'sconosciuto'}: copi questa riga nei Secrets.")
                    st.code(f'TELEGRAM_CHAT_ID = "{id_chat}"', language=None)
            except Exception as e:
                st.error(f"Telegram: {e}")
    if st.button("Nuova conversazione", use_container_width=True):
        memoria.cancella_conversazione()
        st.session_state.storia = []
        st.rerun()

# --- posizione delle icone attorno all'anello ---
st.markdown("<style>" + "".join(
    f".st-key-hud .st-key-nodo_{i} {{left:{x:.2f}%; top:{y:.2f}%;}}"
    for i, (x, y) in ((i, posizione(i)) for i in range(len(NODI)))) + "</style>", unsafe_allow_html=True)

col_sx, col_centro, col_dx = st.columns([1, 1.75, 1], gap="large")

with col_sx:
    with st.container(key="lato_sx"):
        components.html(OROLOGIO, height=125)
        ricordi_html = "".join(f'<div class="ricordo">{escape(r["testo"])}</div>'
                               for r in elenco_ricordi[-5:][::-1])
        st.markdown(
            '<div class="pnl"><div class="pnl-titolo">MEMORIA</div>'
            + (ricordi_html or '<div class="ricordo">Ancora nessun ricordo. Mi racconti qualcosa di lei.</div>')
            + '</div>', unsafe_allow_html=True)
        with st.container(key="pannello_cartella"):
            st.markdown('<div class="pnl-titolo">CARTELLA DEL COMPUTER</div>', unsafe_allow_html=True)
            if CARTELLA is not None:
                esito_cartella = CARTELLA(key="comp_cartella", data={"operazioni": st.session_state.get("coda_file", [])},
                                          on_cartella_change=lambda: None, on_esiti_change=lambda: None)
                nome_cartella = getattr(esito_cartella, "cartella", None)
                if nome_cartella is not None:
                    st.session_state.nome_cartella = nome_cartella
                esiti = getattr(esito_cartella, "esiti", None)
                if esiti:
                    fatti = {e.get("id") for e in esiti}
                    st.session_state.coda_file = [o for o in st.session_state.get("coda_file", []) if o["id"] not in fatti]
                    st.session_state.ultima_azione = " · ".join(e.get("messaggio", "") for e in esiti)
                    for e in esiti:
                        if not e.get("ok"):
                            st.toast(f"File non salvato: {e.get('messaggio')}")
            else:
                st.caption("Aggiorni Streamlit per collegare una cartella.")
comando = None
with col_centro:
    with st.container(key="hud"):
        sfondo = st.empty()
        sfondo.markdown(hud_html(), unsafe_allow_html=True)
        for i, (nome, icona, richiesta) in enumerate(NODI):
            if st.button(icona, key=f"nodo_{i}", help=nome.capitalize()):
                comando = (nome, richiesta)

with col_dx:
    with st.container(key="lato_dx"):
        st.markdown(
            '<div class="pnl"><div class="pnl-titolo">STATO DEL SISTEMA</div>'
            + barra("Contesto conversazione", min(len(st.session_state.storia), MAX_MESSAGGI_CONTESTO),
                    MAX_MESSAGGI_CONTESTO)
            + barra("Ricordi salvati", len(elenco_ricordi), 50)
            + barra("Domande in questa sessione", st.session_state.domande, 50)
            + f'<div class="riga"><span>Cervello</span><b>{" · ".join(nomi_cervelli) or "nessuno"}</b></div>'
            + f'<div class="riga"><span>Memoria</span><b>{"permanente" if memoria.attiva else "temporanea"}</b></div>'
            + f'<div class="riga"><span>Ricerca</span><b>{"Tavily" if segreto("TAVILY_API_KEY") else "DuckDuckGo"}</b></div>'
            + f'<div class="riga"><span>Computer</span><b>{escape(", ".join(c["nome"] for c in computer_collegati()) or "nessuno")}</b></div>'
            + '<div class="numeri">'
            + f'<div>RICORDI<span>{len(elenco_ricordi)}</span></div>'
            + f'<div>DOMANDE<span>{st.session_state.domande}</span></div>'
            + f'<div>ONLINE DALLE<span>{st.session_state.avvio:%H:%M}</span></div>'
            + '</div></div>'
            + '<div class="pnl"><div class="pnl-titolo">ULTIMA OPERAZIONE</div>'
            + f'<div class="azione">{escape(st.session_state.ultima_azione)}</div></div>',
            unsafe_allow_html=True)

# --- microfono: tocca il centro dell'anello, parla, Jarvis capisce da solo quando hai finito ---
MICROFONO_JS = r"""
export default function (component) {
  const M = window.__jarvisMic = window.__jarvisMic || {attivo: false, orecchie: false};
  M.invia = component.setTriggerValue;
  if (M.pronto) return;
  M.pronto = true;

  const hud = () => document.querySelector('.st-key-hud');
  const stato = (testo, acceso) => {
    const s = document.querySelector('.hud-stato');
    if (s) { s.textContent = '◆ ' + testo; s.classList.toggle('attivo', !!acceso); }
  };
  const segna = () => { const h = hud(); if (h) h.classList.toggle('orecchie', !!M.orecchie); };
  const livello = v => { const h = hud(); if (h) h.style.setProperty('--voce', Math.max(0, Math.min(1, v)).toFixed(3)); };

  M.avvia = async function () {
    if (M.attivo) return;
    const V = window.__jarvisVoce;
    if (V) { V.ferma(); V.sblocca(); }
    let flusso;
    try {
      flusso = await navigator.mediaDevices.getUserMedia(
        {audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}});
    } catch (e) {
      stato('MICROFONO NON CONSENTITO'); setTimeout(() => stato('STANDBY'), 3500); return;
    }
    M.attivo = true; segna();
    let ctx = V && V.ctx;
    if (!ctx) { ctx = new (window.AudioContext || window.webkitAudioContext)(); if (V) V.ctx = ctx; }
    if (ctx.state === 'suspended') { try { await ctx.resume(); } catch (e) {} }
    const fonte = ctx.createMediaStreamSource(flusso);
    const an = ctx.createAnalyser(); an.fftSize = 1024; fonte.connect(an);
    const dati = new Float32Array(an.fftSize);
    const tipi = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'];
    const tipo = tipi.find(t => window.MediaRecorder && MediaRecorder.isTypeSupported(t)) || '';
    const rec = new MediaRecorder(flusso, tipo ? {mimeType: tipo} : undefined);
    const pezzi = [];
    rec.ondataavailable = e => { if (e.data && e.data.size) pezzi.push(e.data); };

    const inizio = performance.now();
    let parlato = false, ultimoSuono = inizio, tempoSopra = 0, prec = inizio;
    let rumore = 0, misure = 0, invia = false;
    const h = hud(); if (h) h.classList.add('ascolta');
    stato(M.orecchie ? 'ORECCHIE ACCESE' : 'IN ASCOLTO', true);

    const chiudi = (conInvio) => {
      if (!M.attivo) return;
      M.attivo = false; invia = conInvio;
      cancelAnimationFrame(M.raf);
      try { rec.stop(); } catch (e) {}
    };
    M.ferma = () => chiudi(parlato);
    M.annulla = () => chiudi(false);

    rec.onstop = () => {
      flusso.getTracks().forEach(t => t.stop());
      try { fonte.disconnect(); } catch (e) {}
      const h2 = hud(); if (h2) h2.classList.remove('ascolta');
      livello(0);
      if (!invia || !pezzi.length) {
        if (M.orecchie) { setTimeout(() => M.avvia(), 150); return; }   // orecchie accese: continua ad ascoltare
        stato(parlato ? 'STANDBY' : 'NON HO SENTITO NULLA');
        if (!parlato) setTimeout(() => stato('STANDBY'), 2500);
        return;
      }
      stato('ELABORAZIONE', true);
      const blob = new Blob(pezzi, {type: rec.mimeType || tipo || 'audio/webm'});
      const lettore = new FileReader();
      lettore.onloadend = () => M.invia('audio', {dati: String(lettore.result).split(',')[1], tipo: blob.type});
      lettore.readAsDataURL(blob);
    };
    rec.start(250);

    const ciclo = () => {
      an.getFloatTimeDomainData(dati);
      let s = 0; for (const v of dati) s += v * v;
      const rms = Math.sqrt(s / dati.length);
      const ora = performance.now(), dt = ora - prec, trascorso = ora - inizio; prec = ora;
      if (trascorso < 350) { rumore = (rumore * misure + rms) / (misure + 1); misure++; }
      const soglia = Math.max(0.015, Math.min(0.06, rumore * 2.5));
      livello(rms * 7);
      if (rms > soglia) {
        tempoSopra += dt; ultimoSuono = ora;
        if (tempoSopra > 200 && !parlato) { parlato = true; stato('TI ASCOLTO', true); }
      }
      else { tempoSopra = Math.max(0, tempoSopra - dt / 2); }
      if (parlato && ora - ultimoSuono > 1300) return chiudi(true);   // silenzio dopo aver parlato: invio
      if (!parlato && trascorso > (M.orecchie ? 60000 : 8000)) return chiudi(false);  // silenzio: riparte
      if (trascorso > 45000) return chiudi(parlato);                  // limite di sicurezza
      M.raf = requestAnimationFrame(ciclo);
    };
    ciclo();
  };

  M.riprendi = function () {
    segna();
    const V = window.__jarvisVoce;
    const occupato = (V && V.sorgente) || (window.speechSynthesis && speechSynthesis.speaking);
    if (M.orecchie && !M.attivo && !occupato) M.avvia();
  };

  // Tocco sul centro dell'anello: accende o spegne le orecchie
  document.addEventListener('click', e => {
    if (!e.target.closest || !e.target.closest('.hud-tocco')) return;
    if (!M.orecchie) {
      M.orecchie = true; segna();
      if (window.__jarvisVoce) window.__jarvisVoce.sblocca();
      if (!M.attivo) M.avvia();
    } else {
      M.orecchie = false; segna();
      if (M.attivo) M.annulla();
      if (window.__jarvisVoce) window.__jarvisVoce.ferma();
      stato('ORECCHIE SPENTE'); setTimeout(() => stato('STANDBY'), 1500);
    }
  }, true);
}
"""

try:
    from streamlit.components import v2 as componenti_v2
    MICROFONO = componenti_v2.component("jarvis_microfono", html="<span></span>", js=MICROFONO_JS)
except Exception:
    MICROFONO = None  # versione di Streamlit troppo vecchia: resta solo la scrittura

audio_mic = None
if MICROFONO is not None:
    with st.container(key="microfono"):
        esito_mic = MICROFONO(key="mic", on_audio_change=lambda: None)
    audio_mic = getattr(esito_mic, "audio", None)


# --- la cartella CHAT: cronologia e campo per scrivere ---
@st.dialog("Conversazione", width="large")
def finestra_chat():
    avatar = {"user": ":material/person:", "assistant": ":material/blur_on:"}
    if not st.session_state.storia:
        st.caption("Ancora nessun messaggio. Tocchi il centro dell'anello e parli, oppure scriva qui sotto.")
    for m in st.session_state.storia[-40:]:
        with st.chat_message(m["role"], avatar=avatar[m["role"]]):
            st.markdown(m["content"])
    with st.form("scrivi", clear_on_submit=True, border=False):
        testo = st.text_input("Scrivi a Jarvis", label_visibility="collapsed", placeholder="Scriva a Jarvis…")
        allegato = st.file_uploader("Allega un file (PDF, Word, testo)", type=["pdf", "docx", "txt", "md", "csv"])
        c1, c2 = st.columns(2)
        invia = c1.form_submit_button("Invia", use_container_width=True, type="primary")
        nuova = c2.form_submit_button("Nuova conversazione", use_container_width=True)
    if invia and (testo.strip() or allegato):
        richiesta = testo.strip() or "Fammi un riassunto chiaro di questo documento."
        if allegato:
            try:
                contenuto = testo_allegato(allegato)
                st.session_state.allegato_nome = allegato.name
                richiesta += f"\n\n[File allegato: {allegato.name}]\n{contenuto}"
            except Exception as e:
                st.error(f"Non riesco a leggere il file: {e}")
                return
        st.session_state.domanda_pendente = richiesta
        st.rerun()
    if nuova:
        memoria.cancella_conversazione()
        st.session_state.storia = []
        st.rerun()


def testo_allegato(file):
    """Estrae il testo da un file caricato (PDF, Word o testo semplice)."""
    nome = file.name.lower()
    dati = file.getvalue()
    if nome.endswith(".pdf"):
        from pypdf import PdfReader
        testo = "\n".join((pagina.extract_text() or "") for pagina in PdfReader(io.BytesIO(dati)).pages)
    elif nome.endswith(".docx"):
        import zipfile
        with zipfile.ZipFile(io.BytesIO(dati)) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
        testo = re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml)).replace("&amp;", "&")
    else:
        testo = dati.decode("utf-8", "replace")
    testo = re.sub(r"\n{3,}", "\n\n", testo).strip()
    if not testo:
        raise RuntimeError("il file non contiene testo leggibile (forse è una scansione)")
    return testo[:40000] + ("\n[testo tagliato: il file è molto lungo]" if len(testo) > 40000 else "")


class StatoHud:
    """Mostra sotto l'anello cosa sta facendo Jarvis mentre ragiona."""
    VOCI = {"Cerco": "RICERCA IN CORSO", "Leggo": "LETTURA", "Memorizzo": "MEMORIZZO",
            "Dimentico": "AGGIORNO LA MEMORIA", "Salvo": "SALVO IL FILE", "Invio": "INVIO SU TELEGRAM",
            "Comando": "COMANDO AL COMPUTER",
            "Scrivo": "SCRIVO NEL QUADERNO", "Leggo il": "LEGGO IL QUADERNO", "Fisso": "PROMEMORIA",
            "Guardo": "CONSULTO L'AGENDA", "Segno": "AGENDA", "Cancello": "AGGIORNO L'AGENDA"}

    def __init__(self, posto):
        self.posto = posto

    def update(self, label="", **_):
        testo = next((v for k, v in self.VOCI.items() if str(label).startswith(k)), "ELABORAZIONE")
        self.posto.markdown(hud_html(testo, attivo=True), unsafe_allow_html=True)

    def write(self, *_, **__):
        pass


if comando and comando[1] is None:  # BLOCCA
    st.session_state.autorizzato = False
    st.rerun()
if comando and comando[1] == "__CHAT__":
    finestra_chat()

domanda = st.session_state.pop("domanda_pendente", None)
if audio_mic and not domanda:
    sfondo.markdown(hud_html("TRASCRIZIONE", attivo=True), unsafe_allow_html=True)
    try:
        domanda = trascrivi(base64.b64decode(audio_mic["dati"]), audio_mic.get("tipo") or "audio/webm")
        st.session_state.ultima_azione = f"Ho sentito: {domanda}" if domanda else "Non ho capito l'audio"
    except Exception as e:
        st.session_state.ultima_azione = f"Microfono: {e}"
    if not domanda:
        sfondo.markdown(hud_html("NON HO CAPITO, RIPROVI"), unsafe_allow_html=True)
if not domanda and comando and comando[1] not in (None, "__CHAT__"):
    domanda = comando[1]

if domanda:
    st.session_state.storia.append({"role": "user", "content": domanda})
    sfondo.markdown(hud_html("ELABORAZIONE", attivo=True), unsafe_allow_html=True)
    risposta = pensa(st.session_state.storia, StatoHud(sfondo))
    da_leggere = testo_da_leggere(risposta) if st.session_state.get("voce_attiva", True) else ""
    if da_leggere:
        sfondo.markdown(hud_html("PREPARO LA VOCE", attivo=True), unsafe_allow_html=True)
        try:
            audio_voce = sintetizza(da_leggere)
            st.session_state.da_dire = ("audio", base64.b64encode(audio_voce).decode())
        except Exception as e:
            st.session_state.da_dire = ("testo", da_leggere)
            st.session_state.ultima_azione = f"Kokoro non disponibile, uso la voce del browser ({e})"
    st.session_state.storia.append({"role": "assistant", "content": risposta})
    st.session_state.domande += 1
    try:
        if "\n\n[File allegato: " in domanda:  # nella memoria salva solo la richiesta, non tutto il file
            domanda = domanda.split("\n\n[File allegato: ")[0] + f" [allegato: {st.session_state.pop('allegato_nome', 'file')}]"
        memoria.salva_messaggio("user", domanda)
        memoria.salva_messaggio("assistant", risposta)
    except Exception as e:
        st.session_state.ultima_azione = f"Conversazione non salvata: {e}"
    st.rerun()  # ridisegna l'HUD con i numeri aggiornati e fa parlare Jarvis

da_dire = st.session_state.pop("da_dire", None)
if da_dire:
    funzione = "parlaAudio" if da_dire[0] == "audio" else "parlaTesto"
    componente_voce(f"W.__jarvisVoce.{funzione}({json.dumps(da_dire[1])});")
else:
    st.session_state.giro = st.session_state.get("giro", 0) + 1  # forza l'esecuzione a ogni giro
    componente_voce(f"/*{st.session_state.giro}*/ if (W.__jarvisMic && W.__jarvisMic.riprendi) W.__jarvisMic.riprendi();")
