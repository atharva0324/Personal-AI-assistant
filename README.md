cat > README.md <<'EOF'
# Personal AI Assistant (n8n + Streamlit)

A personal assistant I use through a Streamlit chat app. It is backed by an n8n workflow: a **router agent** delegates to **specialist agents**, with **human approval** before risky actions.

## What it does
- 📅 Calendar: read and create Google Calendar events
- ✉️ Email: search, read and draft Gmail (sends only after my "yes")
- 💸 Expenses: add, list, total and delete rows in Google Sheets (deletes need approval)
- 📝 Notes: create Google Docs
- 🔎 Web search via SerpApi
- ☀️ A proactive 7am "Your Day" briefing (separate scheduled workflow)
- 🧠 Conversation memory in Postgres (Supabase)

## Architecture

![n8n workflow](images/workflow.png)
```
Streamlit -> n8n Webhook -> router AI Agent -> calendar / email / expense / notes agents + search tool
                                  |
                            Postgres chat memory
```

The router never does the work itself. It picks a specialist, passes full details, and combines the answers. Emails and deletions follow an approval handshake: the specialist returns a draft, the router shows it and waits for the user's next "yes", and only then calls the specialist again to act.

## Evaluation
I tested it with n8n's built-in Evaluations (Correctness plus Tools Used).
- **v1, single router doing everything:** the first eval run had several failing cases. (Fill in the exact count.)
- **v2, router plus specialists, tighter prompts, memory and guardrails:** on an 18-case set (routing, approvals, honesty, no-op), 15 passed cleanly, 2 were partial and 1 was inconclusive.
- **Next:** prompt-injection defense, because the injection case was not properly tested yet.

## Run the frontend
```bash
pip install -r requirements.txt
export N8N_WEBHOOK_URL="https://YOUR-N8N-INSTANCE.app.n8n.cloud/webhook/YOUR-WEBHOOK-ID"
streamlit run app.py
```
The webhook URL is a secret: anyone who has it can talk to your assistant. Keep it out of the repo.

## Notes
The n8n workflow JSON is not included. If you export it, remove credentials and URLs first.
EOF