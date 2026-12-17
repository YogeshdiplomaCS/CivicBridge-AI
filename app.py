"""CivicBridge AI: CSR and public welfare navigator."""
import csv
import hashlib
import html
import io
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

import streamlit as st

from ai_router import (FORCE_GEMINI, INCOME_FLOOR_LAKH, VERIFIED_PROGRAMS_DB, analyze_suspicious_message,
                       answer_followup, draft_application_letter, generate_aid_plan, search_programs, STATES)

st.set_page_config(page_title="CivicBridge AI | CSR & Welfare Navigator", page_icon="🌉", layout="wide")

# Colours use translucent neutrals so every card reads well in light and dark themes.
st.markdown("""<style>
.block-container{padding-top:2rem;max-width:1250px}
.hero{background:linear-gradient(120deg,#312e81 0%,#0f766e 100%);color:#fff;padding:28px 34px;border-radius:18px;margin-bottom:18px;box-shadow:0 8px 24px rgba(49,46,129,.25)}
.hero h1{color:#fff;margin:0;padding:0;font-size:2.4rem}.hero p{margin:6px 0 14px;font-size:1.05rem;opacity:.95}
.chip{display:inline-block;background:rgba(255,255,255,.18);padding:5px 14px;border-radius:20px;margin:0 8px 6px 0;font-size:.85rem;font-weight:600}
.kpi{background:rgba(127,127,127,.09);border:1px solid rgba(127,127,127,.25);border-left:6px solid var(--c);border-radius:14px;padding:12px 16px;min-height:108px;margin-bottom:8px}
.kl{font-size:.75rem;font-weight:700;opacity:.7;text-transform:uppercase;letter-spacing:.04em}.kv{font-size:1.25rem;font-weight:800;margin:3px 0;line-height:1.25}.ks{font-size:.82rem;opacity:.75}
.card{background:rgba(127,127,127,.08);border:1px solid rgba(127,127,127,.25);border-top:5px solid var(--c);border-radius:14px;padding:16px 18px;margin-bottom:14px;color:inherit}
.card h4{margin:10px 0 6px;font-size:1.08rem;color:inherit}.card p{margin:6px 0;font-size:.93rem}
.badge{display:inline-block;padding:3px 11px;border-radius:20px;font-size:.76rem;font-weight:700;color:#fff;background:var(--c)}
.score{float:right;font-weight:800;color:var(--c);font-size:1.02rem}.amount{font-size:1.05rem;font-weight:700;color:var(--c)}
.track{height:8px;background:rgba(127,127,127,.28);border-radius:8px;overflow:hidden;margin:6px 0 2px}.fill{height:100%;background:linear-gradient(90deg,#4f46e5,#0d9488);border-radius:8px}
.small{font-size:.8rem;opacity:.75}
mark{background:rgba(245,158,11,.45);color:inherit;padding:0 2px;border-radius:3px}
a.btn{display:inline-block;background:linear-gradient(90deg,#4f46e5,#0d9488);color:#fff!important;padding:7px 16px;border-radius:10px;font-weight:700;text-decoration:none;font-size:.88rem}
.summary{background:rgba(79,70,229,.12);border-left:6px solid #4f46e5;border-radius:12px;padding:16px 20px;margin:10px 0 18px}
.warn{background:rgba(245,158,11,.14);border-left:6px solid #f59e0b;border-radius:12px;padding:14px 20px;margin-bottom:10px}
.step{display:flex;gap:14px;align-items:flex-start;margin-bottom:12px}
.num{flex:0 0 34px;height:34px;border-radius:50%;background:#4f46e5;color:#fff;font-weight:800;display:flex;align-items:center;justify-content:center}
.risk{font-size:2.6rem;font-weight:900;line-height:1}
[data-testid="stBaseButton-primary"],button[kind="primary"]{background:linear-gradient(90deg,#4f46e5,#0d9488)!important;border:0!important;color:#fff!important}
[data-testid="stProgress"] [role="progressbar"]>div{background:linear-gradient(90deg,#4f46e5,#0d9488)!important}
[data-baseweb="tab-highlight"]{background:#4f46e5!important}
button[data-baseweb="tab"]{font-weight:700;font-size:1rem}
[data-testid="stSidebar"]{border-right:1px solid rgba(127,127,127,.25)}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]{justify-content:flex-start;text-align:left;border:1px solid rgba(79,70,229,.55);border-radius:10px;font-weight:600}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover{background:rgba(79,70,229,.14)}
.brand{display:flex;gap:12px;align-items:center;background:linear-gradient(120deg,#312e81,#0f766e);color:#fff;padding:14px 16px;border-radius:14px;margin-bottom:6px}
.brand .logo{font-size:2rem}.brand span{font-size:.8rem;opacity:.9}
.sec{font-size:.72rem;font-weight:800;letter-spacing:.09em;text-transform:uppercase;opacity:.65;margin:18px 0 8px}
.pill{display:inline-block;padding:3px 11px;border-radius:14px;font-size:.74rem;font-weight:700;margin:0 6px 5px 0;background:rgba(127,127,127,.2)}
.on{background:rgba(22,163,74,.22);color:#16a34a}
</style>""", unsafe_allow_html=True)

CATEGORIES = ["Student", "Farmer", "Women Entrepreneur", "Job Seeker", "Person with Disability", "Senior Citizen", "Other"]
INCOMES = list(INCOME_FLOOR_LAKH)
LANGUAGES = ["English (Default)", "Kannada (ಕನ್ನಡ)", "Hindi (हिंदी)", "Spanish (Español)"]
ENGINES = ["Auto-Router (Groq -> Gemini Fallback)", FORCE_GEMINI]
DEMOS = {
    "17yo Diploma CS Student in Karnataka": ("Student", INCOMES[1], "I am a 17-year-old studying a Diploma in Computer Science and need a scholarship for fees and a laptop."),
    "Smallholder Farmer Seeking Agri-CSR Aid": ("Farmer", INCOMES[0], "I farm under 2 acres and need help with drip irrigation, crop insurance and farm credit."),
    "First-Gen Women Micro-Entrepreneur": ("Women Entrepreneur", INCOMES[1], "I am a first-generation woman entrepreneur starting a home tailoring unit and need a loan and training."),
}
SAMPLES = {
    "Fake ₹500 Scholarship Fee SMS": "Congratulations! Your scholarship of ₹50,000 is approved. Pay ₹500 processing fee today only at bit.ly/nsp-claim or it will be cancelled.",
    "WhatsApp Agent Asking Aadhaar OTP": "I am a scholarship agent. Send me your Aadhaar number and the OTP you just received and I will get your money approved. Guaranteed in 2 days, small commission only.",
    "Genuine NSP Portal Reminder": "Reminder: the last date for institute verification on the National Scholarship Portal is 31 December. Visit scholarships.gov.in and log in with your own application ID.",
}
INDIGO, TEAL, PURPLE, AMBER = "#4f46e5", "#0d9488", "#7c3aed", "#d97706"


def esc(text) -> str:
    return html.escape(str(text)).replace("$", "&#36;")


def md(text: str) -> str:
    return text.replace("$", "\\$")


def load_demo(name: str) -> None:
    s = st.session_state
    s.category, s.income, s.goal = DEMOS[name]
    s.region, s.run = "Karnataka, India", True


def load_sample(name: str) -> None:
    st.session_state.scam_text, st.session_state.scan = SAMPLES[name], True


def highlight(text: str, words) -> str:
    out = esc(text)
    for w in sorted({w for w in words if len(w) > 2}, key=len, reverse=True):
        out = re.sub(f"(?i)({re.escape(w)}[a-z]*)", r"<mark>\1</mark>", out)
    return out


def set_query(q: str) -> None:
    st.session_state.dir_query = q


def show_all() -> None:
    st.session_state.dir_mine, st.session_state.dir_query = False, ""


def kpi(col, color: str, icon: str, label: str, value: str, sub: str) -> None:
    col.markdown(f'<div class="kpi" style="--c:{color}"><div class="kl">{icon} {esc(label)}</div>'
                 f'<div class="kv">{esc(value)}</div><div class="ks">{esc(sub)}</div></div>', unsafe_allow_html=True)


def program_card(p: dict, score=None, why: str = "", docs_ready=None, docs_list: bool = False, mark=()) -> str:
    color = PURPLE if p["provider_type"] == "CSR Grant" else TEAL
    url = p.get("official_url") or p["url"]
    extra = f'<span class="score">{score}% match</span>' if score else ""
    if docs_ready:
        done, total = docs_ready
        extra_bar = (f'<div class="track"><div class="fill" style="width:{100 * done // total}%"></div></div>'
                     f'<div class="small">{done} of {total} documents ready</div>')
    else:
        extra_bar = ""
    if docs_list:
        items = "".join(f"<li>{esc(d)}</li>" for d in p["documents"])
        extra_bar = f"<details><summary><b>Required documents</b></summary><ul>{items}</ul></details>"
    return (f'<div class="card" style="--c:{color}"><span class="badge">{esc(p["provider_type"])}</span>{extra}'
            f'<h4>{highlight(p["name"], mark)}</h4><div class="amount">{esc(p.get("benefit_amount") or p["benefit"])}</div>'
            f'<p>{esc(why)}</p><p class="small"><b>Income limit:</b> {esc(p["income_limit"])}</p>{extra_bar}'
            f'<p><a class="btn" href="{esc(url)}" target="_blank" rel="noopener noreferrer">Open {esc(urlparse(url).netloc)} ↗</a></p></div>')


def build_report(profile: dict, plan: dict, ready: set, percent: int) -> str:
    lines = ["CIVICBRIDGE AI: PERSONAL ACTION PLAN", f"Engine: {plan['model_used']} ({plan['latency_ms']} ms)",
             f"Profile: {profile['category']}, {profile['region']}, {profile['income']}", f"Goal: {profile['goal']}",
             "", plan["summary"], "", "MATCHED PROGRAMS"]
    for p in plan["matched_programs"]:
        lines += ["", f"{p['name']} [{p['provider_type']}] (estimated match {p['match_score']}%)",
                  f"Benefit: {p['benefit_amount']}", f"Income limit: {p['income_limit']}", f"Why: {p['why_eligible']}",
                  f"Official portal: {p['official_url']}"]
        lines += [f"  [{'x' if d.strip().lower() in ready else ' '}] {d}" for d in p["required_documents"]]
    lines += ["", f"Document readiness: {percent}%", "", "ACTION PLAN"]
    lines += [f"{i}. {s}" for i, s in enumerate(plan["action_plan"], 1)]
    lines += ["", "FRAUD SHIELD"] + [f"- {w}" for w in plan["fraud_shield_warnings"]]
    lines += ["", "Guidance only. Confirm eligibility, amounts and deadlines on the official portal."]
    return "\n".join(lines)


st.session_state.setdefault("cache", {})
st.session_state.setdefault("region", "Karnataka, India")

with st.sidebar:
    st.markdown('<div class="brand"><div class="logo">🌉</div><div><b>CivicBridge AI</b><br><span>Find aid. Apply safely.</span></div></div>',
                unsafe_allow_html=True)
    st.markdown('<div class="sec">⚡ Quick demo profiles</div>', unsafe_allow_html=True)
    for demo in DEMOS:
        st.button(demo, key=f"side-{demo}", on_click=load_demo, args=(demo,), width="stretch")
    st.markdown('<div class="sec">👤 Your profile</div>', unsafe_allow_html=True)
    with st.container(border=True):
        category = st.selectbox("Applicant category", CATEGORIES, key="category")
        region = st.text_input("Region / country", key="region")
        income = st.selectbox("Annual household income", INCOMES, key="income")
        goal = st.text_area("Specific goal (include your age)", key="goal", max_chars=500, height=105,
                            help="Do not enter ID numbers, bank details or passwords.")
    with st.expander("🌐 Language and AI engine"):
        language = st.selectbox("Language", LANGUAGES)
        engine = st.selectbox("AI engine", ENGINES)
    clicked = st.button("🔎 Find my support", type="primary", width="stretch")
    groq_ok, gem_ok = bool(os.getenv("GROQ_API_KEY")), bool(os.getenv("GEMINI_API_KEY"))
    st.markdown('<div class="sec">Engine status</div>'
                f'<span class="pill {"on" if groq_ok else ""}">Groq {"ready" if groq_ok else "no key"}</span>'
                f'<span class="pill {"on" if gem_ok else ""}">Gemini {"ready" if gem_ok else "no key"}</span>'
                + ("" if groq_ok or gem_ok else '<div class="small">Offline mode: English only.</div>'),
                unsafe_allow_html=True)

st.markdown('<div class="hero"><h1>🌉 CivicBridge AI</h1><p>Find the CSR grants and government schemes you qualify for, '
            'get your documents ready, and stay safe from middlemen.</p>'
            '<span class="chip">1 · Choose a profile</span><span class="chip">2 · Get matched</span>'
            '<span class="chip">3 · Prepare documents</span><span class="chip">4 · Apply on official portals</span></div>',
            unsafe_allow_html=True)

profile = {"category": category, "region": region.strip(), "income": income, "goal": goal.strip(),
           "language": language, "engine": engine}
key = hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()[:16]

if st.session_state.pop("run", False) or clicked:
    if not profile["goal"] or not profile["region"]:
        st.warning("Add your region and goal, then try again.")
    else:
        if key not in st.session_state.cache:
            with st.spinner("Matching programs..."):
                st.session_state.cache[key] = generate_aid_plan(profile)
        st.session_state.shown = (key, profile)

shown = st.session_state.get("shown")
plan = st.session_state.cache[shown[0]] if shown else None
documents = {}
if plan:
    for p in plan["matched_programs"]:
        for d in p["required_documents"]:
            documents.setdefault(d.strip().lower(), d.strip())
ready = {n for n in documents if st.session_state.get(f"doc-{shown[0]}-{n}")}
percent = round(100 * len(ready) / len(documents)) if documents else 0

k1, k2, k3, k4 = st.columns(4)
kpi(k1, INDIGO, "🎯", "Programs Matched", "3 Curated Matches" if plan else "—", "From official-portal programs")
kpi(k2, TEAL, "📄", "Document Readiness", f"{percent}%" if plan else "—",
    f"{len(ready)} of {len(documents)} documents ready" if plan else "Run a match to start")
kpi(k3, PURPLE, "⚡", "AI Engine & Speed", f"{plan['model_used'].split(' (')[0]} • {plan['latency_ms']}ms" if plan else "—",
    "Backup or offline mode used" if plan and plan["fallback_note"] else "Primary engine")
kpi(k4, "#16a34a", "🛡️", "Fraud Risk Status", "Protected • Official Portals Only", "No fees. Never share an OTP.")

tab_match, tab_dir, tab_shield, tab_track, tab_ask = st.tabs([
    "🎯 AI Aid Matcher & Action Plan", "📚 CSR & Welfare Directory", "🛡️ Scam & Middleman Shield",
    "📋 Compare & Track", "💬 Ask & Letter"])

with tab_match:
    if not plan:
        st.markdown("### Start in one click")
        for col, demo in zip(st.columns(3), DEMOS):
            col.button(demo, key=f"main-{demo}", on_click=load_demo, args=(demo,), width="stretch")
        st.caption("Or fill in the sidebar and select **Find my support**.")
        for col, (icon, title, text) in zip(st.columns(3), [
                ("🎯", "Matched to you", "Programs are filtered by your category, income, region and gender rules."),
                ("📄", "Ready to apply", "A live checklist shows exactly which documents you still need."),
                ("🛡️", "Safe from scams", "Official links only, plus a checker for suspicious messages.")]):
            col.markdown(f'<div class="card" style="--c:{INDIGO}"><h4>{icon} {title}</h4><p>{text}</p></div>',
                         unsafe_allow_html=True)
    else:
        if shown[0] != key:
            st.warning("Your inputs changed. Select **Find my support** to update these results.")
        st.markdown(f'<span class="badge" style="--c:{INDIGO}">⚡ {esc(plan["model_used"])}</span>', unsafe_allow_html=True)
        if plan["fallback_note"]:
            st.caption("A backup engine or the offline rules engine was used because the primary engine was unavailable.")
        st.markdown(f'<div class="summary"><b>Executive summary</b><br>{esc(plan["summary"])}</div>', unsafe_allow_html=True)
        for col, p in zip(st.columns(3), plan["matched_programs"]):
            done = sum(d.strip().lower() in ready for d in p["required_documents"])
            col.markdown(program_card(p, p["match_score"], p["why_eligible"], (done, len(p["required_documents"]))),
                         unsafe_allow_html=True)
        st.caption("Programs come from CivicBridge's curated list; the AI only ranks and explains them. "
                   "Confirm every detail on the official portal.")

        st.subheader("📄 Document readiness checklist")
        cols = st.columns(2)
        for i, (norm, label) in enumerate(documents.items()):
            cols[i % 2].checkbox(md(label), key=f"doc-{shown[0]}-{norm}")
        st.progress(percent / 100, text=f"Readiness: {percent}% ({len(ready)} of {len(documents)} documents)")

        st.subheader("🗺️ Your application roadmap")
        st.markdown("".join(f'<div class="step"><div class="num">{n}</div><div>{esc(s)}</div></div>'
                            for n, s in enumerate(plan["action_plan"], 1)), unsafe_allow_html=True)
        st.subheader("🛡️ Fraud and middleman warnings")
        st.markdown("".join(f'<div class="warn">⚠️ {esc(w)}</div>' for w in plan["fraud_shield_warnings"]),
                    unsafe_allow_html=True)
        st.download_button("⬇️ Download Full Action Plan (.txt)", build_report(shown[1], plan, ready, percent),
                           file_name="CivicBridge_Action_Plan.txt", mime="text/plain", type="primary")

with tab_dir:
    mine = st.toggle("🎯 Show only programs that fit me", value=True, key="dir_mine",
                     help="Uses the category, income, region and goal from the left panel.")
    if mine:
        st.markdown(f'<div class="summary">Personalised for <b>{esc(category)}</b> • {esc(region or "any region")} • '
                    f'{esc(income)}. Other people\'s schemes are hidden. Switch the toggle off to browse everything.</div>',
                    unsafe_allow_html=True)
    c1, c2, c3 = st.columns([3, 2, 2])
    query = c1.text_input("🔍 Search programs", key="dir_query", placeholder="scholarship, crop insurance, loan...")
    state = c2.selectbox("📍 State", ["My profile region", "All India", *STATES], key="dir_state")
    group = "All" if mine else c3.selectbox("Category", ["All", "Student", "Farmer", "Entrepreneur"])
    kind = st.segmented_control("Type", ["All", "CSR Grant", "Public Welfare"], default="All", key="dir_kind") or "All"
    chips = ["scholarship", "loan", "insurance", "training", "irrigation"]
    for col, word in zip(st.columns(len(chips)), chips):
        col.button(f"#{word}", key=f"chip-{word}", on_click=set_query, args=(word,), width="stretch")

    area = "*" if state == "All India" else (region if state == "My profile region" else state)
    found = search_programs(query, group, kind, area, profile if mine else None)
    results = found["results"]
    if found["corrected"]:
        st.caption(f"Showing results for **{found['corrected']}**")
    st.markdown(f"**{len(results)} program{'s' if len(results) != 1 else ''}** "
                f"{'for you' if mine else 'in the full directory'}" + (f" matching “{esc(query)}”" if query else ""))
    local = [p for p in VERIFIED_PROGRAMS_DB.values() if p["region"] != "ALL" and p["region"].lower() in area.lower()]
    if area not in ("*", "") and not local:
        st.info(f"No scheme specific to {area} is in our list yet, so national programs are shown. Many state "
                "scholarships are also on the National Scholarship Portal or your state's own portal. Ask your college.")
    if not results:
        st.markdown('<div class="card" style="--c:#d97706"><h4>No matching programs</h4><p>Nothing in the list fits this '
                    'search for you. Try a simpler word such as <b>scholarship</b>, <b>loan</b> or <b>insurance</b>, '
                    'change the state, or browse every program.</p></div>', unsafe_allow_html=True)
        if mine:
            st.button("Show all programs", on_click=show_all)
    for col, items in zip(st.columns(2), (results[0::2], results[1::2])):
        for p, _ in items:
            col.markdown(program_card(p, why=p["who"], docs_list=True, mark=found["tokens"]), unsafe_allow_html=True)

with tab_shield:
    st.markdown("Real scholarships and schemes **never** ask for fees, OTPs or passwords. Try a sample or paste a message.")
    for col, name in zip(st.columns(3), SAMPLES):
        col.button(name, on_click=load_sample, args=(name,), width="stretch")
    text = st.text_area("Message to check", key="scam_text", height=130, max_chars=2000)
    use_ai = st.toggle("Add AI analysis when an API key is available", value=True)
    scan = st.session_state.pop("scan", False)
    if (st.button("🔍 Analyze message", type="primary") or scan) and text.strip():
        with st.spinner("Analyzing..."):
            result = analyze_suspicious_message(text, use_ai, engine)
        score = result["score"]
        color = "#dc2626" if score >= 60 else AMBER if score >= 30 else "#16a34a"
        st.markdown(f'<div class="card" style="--c:{color}"><div class="risk" style="color:{color}">{score}/100</div>'
                    f'<div class="small">RISK SCORE</div><div class="track"><div class="fill" style="width:{score}%;'
                    f'background:{color}"></div></div><h4>{esc(result["verdict"])}</h4></div>', unsafe_allow_html=True)
        for flag in result["flags"]:
            st.markdown(f"- 🚩 {flag}")
        if result["ai_note"]:
            st.info(f"AI analysis: {md(result['ai_note'])}")
        st.caption(f"Analysis: {result['engine']} • {result['latency_ms']}ms • rule score {result['rule_score']}")

STATUSES = ["Not started", "Collecting documents", "Submitted", "Under review", "Approved", "Rejected"]


def persist(widget, label: str, key: str, default, **kwargs):
    """Widget whose value survives switching between profiles."""
    store = st.session_state.setdefault("store", {})
    if key not in st.session_state:
        st.session_state[key] = store.get(key, default)
    store[key] = widget(label, key=key, **kwargs)
    return store[key]


def to_csv(rows: list) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:  # a leading quote stops spreadsheets from running text as a formula
        writer.writerow({k: ("'" + str(v) if str(v).startswith(("=", "+", "-", "@")) else v) for k, v in row.items()})
    return buffer.getvalue().encode("utf-8-sig")


def build_calendar(events: list) -> str:
    def clean(t):
        return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", " ")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CivicBridge AI//EN"]
    for i, (day, title) in enumerate(events):
        lines += ["BEGIN:VEVENT", f"UID:{stamp}-{i}@civicbridge", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}", f"SUMMARY:{clean(title)}", "END:VEVENT"]
    return "\r\n".join(lines + ["END:VCALENDAR", ""])


with tab_track:
    if not plan:
        st.info("Run a match first to compare programs and track your applications.")
    else:
        st.subheader("📊 Compare your matches")
        rows = [{"Program": p["name"], "Type": p["provider_type"], "Match %": p["match_score"], "Benefit": p["benefit_amount"],
                 "Income limit": p["income_limit"], "Documents": len(p["required_documents"]), "Portal": p["official_url"]}
                for p in plan["matched_programs"]]
        st.dataframe(rows, hide_index=True, width="stretch", column_config={
            "Match %": st.column_config.ProgressColumn("Match %", min_value=0, max_value=100, format="%d%%"),
            "Portal": st.column_config.LinkColumn("Official portal")})
        st.download_button("⬇️ Download comparison (CSV)", to_csv(rows), "CivicBridge_Comparison.csv", "text/csv")

        st.subheader("📋 Application tracker")
        st.caption("Enter the deadline from the official portal. Nothing here is saved after you close the browser, so download the CSV.")
        tracked, events = [], []
        for i, p in enumerate(plan["matched_programs"]):
            with st.container(border=True):
                st.markdown(f"**{p['name']}**")
                c1, c2, c3 = st.columns([1, 1, 2])
                status = persist(c1.selectbox, "Status", f"status-{shown[0]}-{i}", STATUSES[0], options=STATUSES)
                due = persist(c2.date_input, "Deadline", f"due-{shown[0]}-{i}", None, format="DD/MM/YYYY")
                note = persist(c3.text_input, "Notes", f"note-{shown[0]}-{i}", "")
                tracked.append({"Program": p["name"], "Status": status, "Deadline": due or "", "Notes": note})
                if due:
                    days = (due - date.today()).days
                    c2.caption(f"{days} days left" if days >= 0 else "⚠️ Deadline passed")
                    if days >= 0:
                        events += [(due, f"Deadline: {p['name']}"), (max(date.today(), due - timedelta(days=7)), f"Finish documents: {p['name']}")]
        sent = sum(r["Status"] in ("Submitted", "Under review", "Approved") for r in tracked)
        st.metric("Applications sent", f"{sent} of {len(tracked)}")
        d1, d2 = st.columns(2)
        d1.download_button("⬇️ Download tracker (CSV)", to_csv(tracked), "CivicBridge_Tracker.csv", "text/csv", width="stretch")
        if events:
            d2.download_button("📅 Add deadlines to calendar (.ics)", build_calendar(events), "CivicBridge_Deadlines.ics",
                               "text/calendar", width="stretch")

with tab_ask:
    if not plan:
        st.info("Run a match first, then ask questions about your plan or draft an application letter.")
    else:
        chat = st.session_state.setdefault("chats", {}).setdefault(shown[0], [])
        st.subheader("💬 Ask a follow-up question")
        question = st.text_input("Your question", key=f"q-{shown[0]}", max_chars=300,
                                 placeholder="Which documents take the longest to get?")
        if st.button("Ask CivicBridge", key=f"ask-{shown[0]}", type="primary") and question.strip():
            with st.spinner("Thinking..."):
                reply = answer_followup(question, shown[1], plan, [(t["q"], t["a"]) for t in chat])
            chat.append({"q": question, "a": reply["answer"], "meta": f"{reply['engine']} • {reply['latency_ms']}ms"})
        for turn in reversed(chat):
            with st.container(border=True):
                st.markdown(f"**You:** {md(turn['q'])}")
                st.markdown(md(turn["a"]))
                st.caption(turn["meta"])

        st.subheader("✉️ Application letter")
        by_name = {p["name"]: p for p in plan["matched_programs"]}
        choice = st.selectbox("Program", list(by_name), key=f"lp-{shown[0]}")
        letter_key = f"letter-{shown[0]}-{choice}"
        if st.button("Draft letter", key=f"dl-{shown[0]}"):
            with st.spinner("Drafting..."):
                st.session_state[letter_key] = draft_application_letter(shown[1], by_name[choice], True)
            st.session_state.pop(f"edit-{letter_key}", None)
            st.session_state.get("store", {}).pop(f"edit-{letter_key}", None)
        if letter_key in st.session_state:
            made = st.session_state[letter_key]
            st.caption(f"Draft by {made['engine']} • {made['latency_ms']}ms. Fill in the [brackets] before sending.")
            edited = persist(st.text_area, "Edit before sending", f"edit-{letter_key}", made["letter"], height=340)
            st.download_button("⬇️ Download letter (.txt)", edited, "CivicBridge_Letter.txt", "text/plain")

st.divider()
st.caption("CivicBridge AI gives guidance, not legal or financial advice. Scores are estimates. "
           "Always confirm details on the official portal and never pay an agent.")