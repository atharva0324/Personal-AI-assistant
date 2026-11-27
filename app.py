"""
Personal AI Assistant: Streamlit frontend for the n8n agent workflow.

Run:
    pip install -r requirements.txt
    streamlit run app.py

The frontend talks to your n8n Webhook node exactly like test_webhook.py does:
    POST  {"user": "<message>", "sessionId": "<uuid>"}
    ->    [{"output": "<agent reply>"}]
"""

import os
import re
import time
import uuid
from datetime import datetime

import requests
import streamlit as st

# ─────────────────────────────────────────────────────────────────────────────
# Config: change these and nothing else
# ─────────────────────────────────────────────────────────────────────────────
USER_NAME = "Atharva"
DEFAULT_WEBHOOK_URL = (
    "https://taatu.app.n8n.cloud/webhook/0bae0c7a-ccb2-45d8-b6fc-34fc59a65ffe"
)
# Override without touching code:  export N8N_WEBHOOK_URL="https://.../webhook/..."
WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", DEFAULT_WEBHOOK_URL)
REQUEST_TIMEOUT_SECONDS = 120  # agents that call several tools can be slow

# What the agent can do (mirrors the "TOOL CAPABILITIES" note in the n8n workflow)
CAPABILITIES = [
    (":material/travel_explore:", "Web search"),
    (":material/calendar_month:", "Google Calendar"),
    (":material/mail:", "Gmail"),
    (":material/payments:", "Expense tracking"),
    (":material/description:", "Notes in Google Docs"),
    (":material/task_alt:", "Tasks"),
]

# One-click starters. Kept read-only on purpose, so a click never changes anything.
SUGGESTIONS = [
    (":material/calendar_month:", "What's on my calendar this week?"),
    (":material/mail:", "Summarize my latest emails"),
    (":material/travel_explore:", "What's the latest news in AI today?"),
    (":material/payments:", "How much have I spent this month?"),
]

st.set_page_config(
    page_title="Your Assistant",
    page_icon="✦",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# Styling
# ─────────────────────────────────────────────────────────────────────────────
SPARK_SVG = (
    '<svg viewBox="0 0 24 24" width="{s}" height="{s}" fill="currentColor" '
    'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<path d="M12 1.5c.6 5.6 4.9 9.9 10.5 10.5-5.6.6-9.9 4.9-10.5 10.5'
    "-.6-5.6-4.9-9.9-10.5-10.5C7.1 11.4 11.4 7.1 12 1.5z\"/></svg>"
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&family=Inter:wght@400;500;600&display=swap');

:root {
  --bg: #FAF9F5;
  --surface: #FFFFFF;
  --sidebar: #F0EEE6;
  --ink: #141413;
  --muted: #6F6E66;
  --line: #E6E3D8;
  --clay: #D97757;
  --clay-dark: #C15F3C;
  --clay-soft: rgba(217, 119, 87, 0.12);
  --user-bubble: #EFECE2;
  --serif: 'Newsreader', 'Iowan Old Style', Georgia, serif;
  --sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

/* Apply our font everywhere EXCEPT icon glyphs and code (overriding those breaks them) */
.stApp *:not([data-testid="stIconMaterial"]):not(code):not(pre):not(pre *) { font-family: var(--sans); }
.stApp .brand, .stApp .hero h1 { font-family: var(--serif) !important; }
.stApp { background: var(--bg); color: var(--ink); }

/* Chrome we don't want */
#MainMenu, footer, .stAppDeployButton, [data-testid="stDecoration"] { display: none !important; }
header[data-testid="stHeader"] { background: transparent; }

/* Main column */
.block-container {
  max-width: 760px;
  padding-top: 2.5rem;
  padding-bottom: 9rem;
}

/* ── Sidebar ───────────────────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
  background: var(--sidebar);
  border-right: 1px solid var(--line);
}
section[data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }

.brand {
  display: flex; align-items: center; gap: .6rem;
  font-family: var(--serif); font-size: 1.45rem; font-weight: 500;
  color: var(--ink); margin: .2rem 0 1.2rem;
}
.brand .mark { color: var(--clay); display: flex; }

.side-label {
  font-size: .72rem; letter-spacing: .08em; text-transform: uppercase;
  color: var(--muted); font-weight: 600; margin: 1.6rem 0 .6rem;
}
.st-key-caps p { font-size: .93rem; margin: 0; padding: .38rem .15rem; color: var(--ink); }
.st-key-caps span[data-testid="stIconMaterial"] { color: var(--clay-dark); margin-right: .35rem; }

.mode-pill {
  display: inline-flex; align-items: center; gap: .45rem;
  font-size: .78rem; padding: .28rem .65rem; border-radius: 999px;
  background: var(--surface); border: 1px solid var(--line); color: var(--muted);
  margin-bottom: .6rem;
}
.mode-pill .dot { width: 7px; height: 7px; border-radius: 50%; background: #E0A63A; }
.mode-pill.live .dot { background: #4C9F70; }

[data-testid="stButton"], .st-key-new_chat, .st-key-suggestions [data-testid="stElementContainer"] { width: 100% !important; }
/* ── Buttons (sidebar "New chat") ──────────────────────────────────────── */
.st-key-new_chat button { width: 100%; justify-content: flex-start; gap: .5rem; }
.st-key-new_chat button {
  background: var(--surface); border: 1px solid var(--line); color: var(--ink);
  border-radius: 12px; font-weight: 500; padding: .55rem .9rem;
  box-shadow: 0 1px 2px rgba(20,20,19,.04);
  transition: all .15s ease;
}
.st-key-new_chat button:hover {
  border-color: var(--clay); color: var(--clay-dark);
  box-shadow: 0 2px 10px rgba(217,119,87,.15);
}

/* ── Welcome ───────────────────────────────────────────────────────────── */
.hero { text-align: center; padding: 5.5vh 0 2.2rem; }
.hero .spark { color: var(--clay); display: inline-flex; margin-bottom: 1rem; animation: float 5s ease-in-out infinite; }
.hero h1 {
  font-family: var(--serif); font-weight: 400; font-size: 2.9rem; line-height: 1.15;
  letter-spacing: -0.02em; color: var(--ink); margin: 0; padding: 0;
}
.hero p { color: var(--muted); font-size: 1.08rem; margin: .7rem 0 0; }
@keyframes float { 0%,100% { transform: translateY(0) rotate(0); } 50% { transform: translateY(-5px) rotate(8deg); } }

/* Suggestion cards */
.st-key-suggestions button {
  width: 100%; min-height: 78px; justify-content: flex-start; text-align: left; gap: .7rem;
  background: var(--surface); border: 1px solid var(--line); border-radius: 16px;
  padding: 1rem 1.15rem; color: var(--ink); font-weight: 450; font-size: .95rem;
  box-shadow: 0 1px 2px rgba(20,20,19,.03);
  transition: transform .15s ease, box-shadow .15s ease, border-color .15s ease;
}
.st-key-suggestions button:hover {
  transform: translateY(-2px); border-color: var(--clay); color: var(--ink);
  box-shadow: 0 8px 22px rgba(20,20,19,.07);
}
.st-key-suggestions button > div { justify-content: flex-start !important; width: 100%; }
.st-key-suggestions button p { font-size: .95rem; text-align: left; }
.st-key-suggestions button span[data-testid="stIconMaterial"] { color: var(--clay); }
.hint { text-align: center; color: var(--muted); font-size: .85rem; margin-top: 1.4rem; }

/* ── Messages ──────────────────────────────────────────────────────────── */
[data-testid="stChatMessage"] {
  background: transparent; padding: .55rem 0; gap: .9rem; align-items: flex-start;
  animation: rise .35s ease both;
}
@keyframes rise { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }

/* user: right-aligned soft bubble, no avatar */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  flex-direction: row-reverse;
}
[data-testid="stChatMessageAvatarUser"] { display: none; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {
  background: var(--user-bubble); border-radius: 20px 20px 6px 20px;
  padding: .8rem 1.1rem; max-width: 82%; flex: 0 1 auto; width: fit-content; margin: 0 0 0 auto !important; color: var(--ink);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) { justify-content: flex-start; }

/* assistant: clean text on the page, clay sparkle avatar */
[data-testid="stChatMessageAvatarAssistant"], [data-testid="stChatMessageAvatarCustom"] {
  background: var(--clay) !important; color: #fff !important;
  border-radius: 10px; width: 2rem; height: 2rem;
}
[data-testid="stChatMessageAvatarCustom"] *, [data-testid="stChatMessageAvatarAssistant"] * { color: #fff !important; }
[data-testid="stChatMessageContent"] p, [data-testid="stChatMessageContent"] li {
  font-size: 1.02rem; line-height: 1.7;
}
[data-testid="stChatMessageContent"] a { color: var(--clay-dark); }
[data-testid="stChatMessageContent"] code {
  background: var(--user-bubble); color: var(--clay-dark); border-radius: 6px; padding: .1rem .35rem;
}

/* thinking indicator */
.thinking { display: inline-flex; align-items: center; gap: .6rem; color: var(--muted); padding: .35rem 0; font-size: .98rem; }
.thinking .spark { color: var(--clay); display: flex; animation: spin 2.4s linear infinite; }
.thinking .dots span {
  display: inline-block; width: 4px; height: 4px; margin-left: 3px; border-radius: 50%;
  background: var(--muted); animation: blink 1.2s infinite both;
}
.thinking .dots span:nth-child(2) { animation-delay: .2s; }
.thinking .dots span:nth-child(3) { animation-delay: .4s; }
@keyframes blink { 0%,80%,100% { opacity: .2; } 40% { opacity: 1; } }
@keyframes spin { to { transform: rotate(360deg); } }

/* error callout */
.err {
  background: #FDF1EC; border: 1px solid #F2CFC2; color: #8A3B20;
  border-radius: 14px; padding: .9rem 1.1rem; font-size: .96rem; line-height: 1.55;
}
.err b { color: #6E2D17; }

/* ── Chat input ────────────────────────────────────────────────────────── */
[data-testid="stBottom"], [data-testid="stBottom"] > div { background: transparent !important; }
[data-testid="stBottomBlockContainer"] { max-width: 760px; padding-bottom: 1.4rem; }
[data-testid="stBottom"]::before {
  content: ""; position: absolute; inset: -30px 0 0 0; z-index: -1; pointer-events: none;
  background: linear-gradient(to bottom, rgba(250,249,245,0), var(--bg) 40%);
}
[data-testid="stChatInput"] {
  background: var(--surface); border: 1px solid var(--line); border-radius: 22px;
  box-shadow: 0 4px 24px rgba(20,20,19,.07); padding: .2rem .35rem;
  transition: border-color .15s ease, box-shadow .15s ease;
}
[data-testid="stChatInput"]:focus-within {
  border-color: var(--clay); box-shadow: 0 4px 24px rgba(20,20,19,.07), 0 0 0 3px var(--clay-soft);
}
[data-testid="stChatInput"] div, [data-testid="stChatInput"] textarea {
  background: transparent !important; border: none !important; box-shadow: none !important; outline: none !important;
}
[data-testid="stChatInput"] textarea { color: var(--ink); font-size: 1rem; }
[data-testid="stChatInput"] textarea::placeholder { color: #9B9A92; }
[data-testid="stChatInputSubmitButton"] {
  border: none !important; box-shadow: none !important;
  background: var(--clay) !important; color: #fff !important; border-radius: 12px !important;
}
[data-testid="stChatInputSubmitButton"]:hover { background: var(--clay-dark) !important; }
[data-testid="stChatInputSubmitButton"]:disabled { background: #E9E6DB !important; color: #B3B1A6 !important; }

/* Expander + text input in the sidebar */
section[data-testid="stSidebar"] [data-testid="stExpander"] {
  background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
}
section[data-testid="stSidebar"] input { border-radius: 10px; font-size: .8rem; }

@media (max-width: 640px) {
  .block-container { padding-top: 4rem; }
  .hero h1 { font-size: 2.1rem; }
}
</style>
"""

THINKING_HTML = (
    '<div class="thinking"><span class="spark">'
    + SPARK_SVG.format(s=16)
    + '</span><span>Thinking</span><span class="dots"><span></span><span></span><span></span></span></div>'
)


# ─────────────────────────────────────────────────────────────────────────────
# Talking to n8n
# ─────────────────────────────────────────────────────────────────────────────
class AgentError(Exception):
    """An error with a message that is safe and useful to show the user."""


def ask_agent(prompt: str, session_id: str, url: str) -> str:
    """POST the message to the n8n webhook and return the agent's text reply."""
    try:
        resp = requests.post(
            url,
            json={"user": prompt, "sessionId": session_id},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.exceptions.Timeout:
        raise AgentError(
            f"The assistant took longer than {REQUEST_TIMEOUT_SECONDS}s to answer. "
            "Check the **Executions** tab in n8n to see where the workflow got stuck."
        )
    except requests.exceptions.ConnectionError:
        raise AgentError(
            "I couldn't reach your n8n server. Check your internet connection and "
            "the webhook URL in the sidebar."
        )

    if resp.status_code == 404 and "/webhook-test/" in url:
        raise AgentError(
            "n8n isn't listening right now. Test webhooks only work after you click "
            "**Execute workflow** in the n8n editor (and then only for one request). "
            "Activate the workflow and switch to the production URL "
            "(`/webhook/` instead of `/webhook-test/`) to skip that step."
        )
    if not resp.ok:
        raise AgentError(
            f"n8n answered with HTTP {resp.status_code}. "
            "Open the **Executions** tab in n8n to see what failed."
        )

    try:
        data = resp.json()
    except ValueError:
        raise AgentError(
            "The workflow finished but sent back an empty or invalid reply. "
            "Check that **Respond to Webhook** returns the agent's output."
        )

    # Expected shape: [{"output": "..."}]  (same as test_webhook.py)
    item = data[0] if isinstance(data, list) and data else data
    if isinstance(item, dict):
        text = item.get("output") or item.get("text") or item.get("response")
        if text:
            return str(text)
    elif isinstance(item, str) and item.strip():
        return item
    raise AgentError(
        "I got a response from n8n, but couldn't find the agent's `output` in it."
    )


def stream_words(text: str):
    """Reveal a finished reply word by word. Total reveal time is capped at ~2.5s."""
    chunks = re.findall(r"\S+\s*", text)
    delay = min(0.022, 2.5 / max(len(chunks), 1))
    for chunk in chunks:
        yield chunk
        time.sleep(delay)


# ─────────────────────────────────────────────────────────────────────────────
# State
# ─────────────────────────────────────────────────────────────────────────────
def new_chat():
    st.session_state.messages = []
    st.session_state.session_id = str(uuid.uuid4())


if "messages" not in st.session_state:
    new_chat()
if "pending" not in st.session_state:
    st.session_state.pending = None


def queue(prompt: str):
    st.session_state.pending = prompt


# ─────────────────────────────────────────────────────────────────────────────
# UI
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(CSS, unsafe_allow_html=True)

with st.sidebar:
    st.markdown(
        f'<div class="brand"><span class="mark">{SPARK_SVG.format(s=24)}</span>Assistant</div>',
        unsafe_allow_html=True,
    )
    st.button(
        "New conversation",
        icon=":material/edit_square:",
        key="new_chat",
        on_click=new_chat,
    )

    st.markdown('<div class="side-label">What I can do</div>', unsafe_allow_html=True)
    with st.container(key="caps"):
        for icon, label in CAPABILITIES:
            st.markdown(f"{icon} {label}")  # the :material/..: shortcode renders as an icon

    st.markdown('<div class="side-label">Connection</div>', unsafe_allow_html=True)
    webhook_url = st.session_state.get("webhook_url", WEBHOOK_URL)
    is_test = "/webhook-test/" in webhook_url
    st.markdown(
        f'<div class="mode-pill {"" if is_test else "live"}"><span class="dot"></span>'
        f'{"Test webhook" if is_test else "Production webhook"}</div>',
        unsafe_allow_html=True,
    )
    with st.expander("Webhook settings"):
        st.text_input("n8n webhook URL", value=WEBHOOK_URL, key="webhook_url")
        st.caption(
            "Test URLs only answer after you press **Execute workflow** in n8n."
        )

webhook_url = st.session_state.get("webhook_url", WEBHOOK_URL)

# New input: typed, or clicked from a suggestion card (read early so the welcome screen can hide)
typed = st.chat_input("Message your assistant…")
prompt = typed or st.session_state.pending
st.session_state.pending = None

# Welcome screen (only before the first message). Lives in a placeholder so it
# can be cleared the instant a message is sent instead of lingering while we wait.
welcome = st.empty()
if st.session_state.messages or prompt:
    welcome.empty()
else:
    hour = datetime.now().hour
    greeting = (
        "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
    )
    with welcome.container():
        st.markdown(
            f'<div class="hero"><div class="spark">{SPARK_SVG.format(s=44)}</div>'
            f"<h1>{greeting}, {USER_NAME}</h1>"
            f"<p>How can I help you today?</p></div>",
            unsafe_allow_html=True,
        )
        with st.container(key="suggestions"):
            cols = st.columns(2)
            for i, (icon, text) in enumerate(SUGGESTIONS):
                with cols[i % 2]:
                    st.button(
                        text, icon=icon, key=f"sugg_{i}", on_click=queue, args=(text,)
                    )
        st.markdown(
            '<div class="hint">I can also write notes in Google Docs and manage your '
            "tasks. Just ask.</div>",
            unsafe_allow_html=True,
        )

# History
for msg in st.session_state.messages:
    avatar = ":material/auto_awesome:" if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        if msg.get("error"):
            st.markdown(f'<div class="err">{msg["content"]}</div>', unsafe_allow_html=True)
        else:
            st.markdown(msg["content"])

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        slot = st.empty()
        slot.markdown(THINKING_HTML, unsafe_allow_html=True)
        try:
            reply = ask_agent(prompt, st.session_state.session_id, webhook_url)
            slot.empty()
            st.write_stream(stream_words(reply))
            st.session_state.messages.append({"role": "assistant", "content": reply})
        except AgentError as e:
            slot.empty()
            # Convert **bold** and `code` so the callout reads nicely inside raw HTML
            html = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", str(e))
            html = re.sub(r"`(.+?)`", r"<code>\1</code>", html)
            st.markdown(f'<div class="err">{html}</div>', unsafe_allow_html=True)
            st.session_state.messages.append(
                {"role": "assistant", "content": html, "error": True}
            )
    st.rerun()

