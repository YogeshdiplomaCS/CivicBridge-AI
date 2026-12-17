---
title: CivicBridge AI
emoji: 🌉
colorFrom: blue
colorTo: green
sdk: streamlit
app_file: app.py
pinned: false
---

# 🌉 CivicBridge AI

Helps students, farmers and first-time entrepreneurs find the right CSR grants and public welfare schemes, prepare their documents, and avoid middlemen. Built for the Teens in AI Global Challenge 2027, Track 8: AI for Social Good & CSR.

## Screenshots
<!-- Replace with real screenshots after your first run -->
| Aid Matcher | Directory | Scam Shield |
|---|---|---|
| `docs/matcher.png` | `docs/directory.png` | `docs/shield.png` |

## Architecture
```
app.py  (Streamlit UI: KPI row + 3 tabs, session cache)
  └─ ai_router.py
       ├─ VERIFIED_PROGRAMS_DB   20 curated programs, official URLs, income limits, documents
       ├─ shortlist_programs()   deterministic eligibility filter (category, gender, region, income)
       ├─ generate_aid_plan()    AI picks 3 ids from the shortlist
       │     Groq openai/gpt-oss-120b -> Gemini gemini-3.8-flash -> offline rules engine
       └─ analyze_suspicious_message()   keyword rules + optional AI opinion
```
**Why it does not invent links:** the AI can only choose program ids from the shortlist. Names, amounts, income limits, documents and URLs are copied from the database, never written by the AI. Replies that fail Pydantic validation or pick ids outside the shortlist trigger failover. With no API keys the app still works in offline mode (English only). Response time is measured in milliseconds for every plan.

## Run locally (Python 3.11 or 3.12)
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Optional `.env` (never commit it):
```
GROQ_API_KEY=your_groq_key
GEMINI_API_KEY=your_gemini_key
```

## Deploy on Streamlit Community Cloud (free)
1. Push `app.py`, `ai_router.py`, `requirements.txt` and `README.md` to a public GitHub repository.
2. Sign in at share.streamlit.io and select **Create app**.
3. Choose the repository and branch, and set the main file to `app.py`.
4. Under **Advanced settings > Secrets**, add:
   ```toml
   GROQ_API_KEY = "your_groq_key"
   GEMINI_API_KEY = "your_gemini_key"
   ```
5. Deploy. Test all three demo profiles and the three scam samples.

**Hugging Face Spaces:** the built-in Streamlit SDK is deprecated. Use the Docker SDK instead (change `sdk: streamlit` to `sdk: docker`, add `app_port: 7860`, add a Dockerfile that runs `streamlit run app.py --server.port=7860 --server.address=0.0.0.0`, and add the keys as Space secrets).

## Keeping the directory accurate
Program details change every year. Before each demo or submission, open every link in `VERIFIED_PROGRAMS_DB`, compare benefit, income limit and documents with the official page, and fix the entry in `ai_router.py`. Scholarship calls open and close on fixed dates, so entries marked "See current call" must be checked on the day.

## Responsible AI
- Scores are estimates, not guarantees. The app gives guidance, not legal or financial advice.
- The scam checker can miss scams and is a keyword aid, not proof of safety.
- Profile text is sent to Groq or Google when AI mode is on. Do not enter ID numbers or bank details.