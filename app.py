import streamlit as st
import pandas as pd
import numpy as np
import os
import json
import uuid
import random
import time
import logging
from datetime import datetime, timezone
from pymongo import MongoClient
from groq import Groq

# Import our analytics module
from db_connection import (
    get_db, create_indexes, log_session_start, log_page_time,
    log_dropdown_selection, log_text_input, log_button_click,
    log_search_query, log_diet_plan, log_health_query, log_feedback,
    get_total_users, get_total_visits, get_total_searches,
    get_total_button_clicks, get_total_dropdown_selections,
    get_page_visit_analytics, get_most_searched_terms,
    get_most_selected_dropdown_values, get_daily_activity,
    get_button_click_breakdown, get_recent_sessions,
    get_dropdown_breakdown_by_field, get_avg_feedback_rating,
    LocalMongoDB, LocalMongoCollection, test_active_mongodb
)

# Import authentication module
from auth import (
    check_authentication, logout, render_auth_page,
    create_default_admin, get_user_role
)

# ---------------- PAGE CONFIG & CUSTOM STYLING ----------------
st.set_page_config(page_title="Healthcare AI Dashboard", page_icon="🧬", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');

/* Global styles and clean professional light background */
html, body, [data-testid="stAppViewContainer"] {
    font-family: 'Outfit', -apple-system, BlinkMacSystemFont, sans-serif !important;
    background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%) !important;
    color: #1e293b !important;
}

/* Header style with a clinical fluid gradient */
h1 {
    font-family: 'Outfit', sans-serif !important;
    font-weight: 700 !important;
    background: linear-gradient(135deg, #0284c7 0%, #0d9488 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    text-align: center;
    padding-bottom: 0.5rem;
    margin-bottom: 2rem;
    font-size: 2.8rem !important;
}

h2, h3 {
    font-family: 'Outfit', sans-serif !important;
    color: #0f766e !important;
    font-weight: 600 !important;
    border-bottom: 1px solid rgba(13, 148, 136, 0.2);
    padding-bottom: 0.4rem;
}

/* Sidebar styling - crisp light blue/gray background */
section[data-testid="stSidebar"] {
    background-color: #f8fafc !important;
    border-right: 1px solid #e2e8f0 !important;
}

section[data-testid="stSidebar"] .stMarkdown h3,
section[data-testid="stSidebar"] .stMarkdown h1,
section[data-testid="stSidebar"] label {
    color: #0f766e !important;
    font-weight: 600 !important;
}

/* Buttons style - Professional medical blue gradient buttons */
.stButton>button {
    background: linear-gradient(135deg, #0ea5e9 0%, #0284c7 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    padding: 0.6rem 1.5rem !important;
    font-weight: 600 !important;
    font-family: 'Outfit', sans-serif !important;
    box-shadow: 0 4px 12px rgba(14, 165, 233, 0.15) !important;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
    width: 100%;
}

.stButton>button:hover {
    background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%) !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 16px rgba(14, 165, 233, 0.25) !important;
}

.stButton>button:active {
    transform: translateY(0) !important;
}

/* Metric card dashboard components (Clean white card with shadow) */
div.stMetric {
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
    padding: 1.2rem !important;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.05) !important;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

div.stMetric:hover {
    transform: translateY(-5px) !important;
    border-color: #0ea5e9 !important;
    box-shadow: 0 10px 25px rgba(14, 165, 233, 0.1) !important;
}

div[data-testid="stMetricValue"] {
    font-weight: 700 !important;
    color: #0f172a !important;
    font-size: 1.9rem !important;
}

div[data-testid="stMetricLabel"] {
    color: #475569 !important;
    font-size: 0.95rem !important;
    font-weight: 500 !important;
}

/* Inputs, Textareas, Selectboxes */
div[data-baseweb="select"], div[data-baseweb="input"], textarea, input {
    background-color: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 12px !important;
    color: #0f172a !important;
}

/* Alerts customization */
div[data-testid="stNotification"] {
    border-radius: 12px !important;
    border: 1px solid #e2e8f0 !important;
    background-color: #ffffff !important;
}

/* Chat container styles (Clean message bubble theme) */
div[data-testid="stChatMessage"] {
    background-color: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
    padding: 1.1rem !important;
    margin-bottom: 0.9rem !important;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.02) !important;
}

div[data-testid="stChatMessageContent"] {
    color: #334155 !important;
    font-size: 1rem !important;
}

/* DataFrame UI component */
.stDataFrame {
    border-radius: 12px !important;
    overflow: hidden !important;
    border: 1px solid #e2e8f0 !important;
}

/* Progress bar customization */
div[data-testid="stProgress"] > div > div > div {
    background: linear-gradient(90deg, #0ea5e9, #0d9488) !important;
}

/* Spacers & dividers */
hr {
    border: 0;
    height: 1px;
    background: linear-gradient(90deg, rgba(13,148,136,0), rgba(13,148,136,0.15), rgba(13,148,136,0));
    margin: 2rem 0;
}

/* Admin dashboard stat cards */
.admin-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 1.4rem;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.04);
    text-align: center;
    transition: transform 0.2s ease;
}

.admin-card:hover {
    transform: translateY(-3px);
    border-color: #0ea5e9;
}

.admin-stat-value {
    font-size: 2.4rem;
    font-weight: 700;
    color: #0284c7;
    margin: 0;
}

.admin-stat-label {
    font-size: 0.9rem;
    font-weight: 500;
    color: #64748b;
    margin: 0.2rem 0 0;
}
</style>
""", unsafe_allow_html=True)

# (Local fallback classes moved to db_connection.py for unified setup)

# ---------------- SESSION & CONFIG STATE INITIALIZATION ----------------
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "current_chat" not in st.session_state:
    st.session_state.current_chat = "Chat 1"

if "chat_sessions" not in st.session_state:
    st.session_state.chat_sessions = {
        "Chat 1": {"title": "New Conversation", "messages": []}
    }

# Backwards compatibility for older list-based chat structure
updated_sessions = {}
for key, val in st.session_state.chat_sessions.items():
    if isinstance(val, list):
        title = "New Conversation"
        if len(val) > 0 and val[0].get("role") == "user":
            user_msg = val[0].get("content", "")
            title = user_msg[:25] + "..." if len(user_msg) > 25 else user_msg
        updated_sessions[key] = {"title": title, "messages": val}
    else:
        updated_sessions[key] = val
st.session_state.chat_sessions = updated_sessions

if "ayurvedic_messages" not in st.session_state:
    st.session_state.ayurvedic_messages = []

# Helper to get secret from Streamlit secrets or environment variables
def get_secure_secret(key):
    # Try streamlit secrets first
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    # Try environment variables next
    return os.environ.get(key, "")

# Auth session state defaults
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user_email" not in st.session_state:
    st.session_state.user_email = ""
if "user_role" not in st.session_state:
    st.session_state.user_role = ""

# Track page visit timing
if "page_enter_time" not in st.session_state:
    st.session_state.page_enter_time = time.time()
if "last_page" not in st.session_state:
    st.session_state.last_page = None

# ---------------- CONNECTIVITY & CACHING ----------------

@st.cache_resource
def get_cached_db(url):
    return get_db(url)

@st.cache_resource
def get_cached_groq(key):
    client_ai = None
    ai_mode = "Local Rules"
    groq_error = None
    if key and key not in ("", "GROQ_KEY") and "your_actual" not in key:
        try:
            client_ai = Groq(api_key=key)
            ai_mode = "Groq Llama-3"
        except Exception as e:
            client_ai = None
            ai_mode = "Local Rules (Error)"
            groq_error = e
    return client_ai, ai_mode, groq_error

def run_startup_diagnostics(force=False):
    # Initialize session state keys
    if "mongodb_connected" not in st.session_state or force:
        st.session_state.mongodb_connected = False
        st.session_state.mongodb_mode = "Local DB"
        st.session_state.mongodb_error = None
        st.session_state.mongodb_msg = "Not tested"
    if "groq_connected" not in st.session_state or force:
        st.session_state.groq_connected = False
        st.session_state.groq_mode = "Local Rules"
        st.session_state.groq_error = None
        st.session_state.groq_msg = "Not tested"
    if "diagnostics_run" not in st.session_state or force:
        st.session_state.diagnostics_run = False

    if not st.session_state.diagnostics_run or force:
        m_url = get_secure_secret("MONGO_URL")
        g_key = get_secure_secret("GROQ_KEY")
        
        # If forcing, clear the Streamlit resource cache to attempt fresh connections
        if force:
            st.cache_resource.clear()
            
        fresh_db, fresh_db_mode, fresh_mongo_err = get_cached_db(m_url)
        fresh_client, fresh_ai_mode, fresh_groq_err = get_cached_groq(g_key)
        
        # Active MongoDB verification
        mongodb_connected = False
        mongodb_msg = ""
        if fresh_db_mode == "Cloud MongoDB Atlas":
            success, msg = test_active_mongodb(fresh_db)
            mongodb_connected = success
            mongodb_msg = msg
        else:
            if not m_url or m_url == "MONGO_URL" or "<username>" in m_url or "your_actual" in m_url:
                mongodb_msg = "MongoDB Atlas is not configured (placeholder or empty). Falling back to local database."
            else:
                mongodb_msg = f"MongoDB connection failed: {fresh_mongo_err or 'unknown error'}. Falling back to local database."
        
        # Active Groq verification
        groq_connected = False
        groq_msg = ""
        if fresh_ai_mode == "Groq Llama-3" and fresh_client:
            try:
                # Active ping test
                test_completion = fresh_client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[{"role": "user", "content": "Ping"}],
                    max_tokens=5
                )
                response_text = test_completion.choices[0].message.content.strip()
                groq_connected = True
                groq_msg = f"Groq active test passed successfully. Response: '{response_text}'"
            except Exception as exc:
                groq_connected = False
                groq_msg = f"Groq API connection test failed: {exc}"
        else:
            if not g_key or g_key == "GROQ_KEY" or "your_actual" in g_key:
                groq_msg = "Groq API key is not configured (placeholder or empty). Falling back to rule-based responses."
            else:
                groq_msg = f"Groq client initialization failed: {fresh_groq_err or 'unknown error'}. Falling back to rule-based responses."
                
        st.session_state.mongodb_connected = mongodb_connected
        st.session_state.mongodb_mode = fresh_db_mode
        st.session_state.mongodb_error = str(fresh_mongo_err) if fresh_mongo_err else None
        st.session_state.mongodb_msg = mongodb_msg
        
        st.session_state.groq_connected = groq_connected
        st.session_state.groq_mode = fresh_ai_mode
        st.session_state.groq_error = str(fresh_groq_err) if fresh_groq_err else None
        st.session_state.groq_msg = groq_msg
        
        st.session_state.diagnostics_run = True

# Execute diagnostics automatically on startup
run_startup_diagnostics()

# Establish current db and client_ai objects
mongo_url = get_secure_secret("MONGO_URL")
db, db_mode, mongo_error = get_cached_db(mongo_url)

# Fallback DB enforcement
if not st.session_state.mongodb_connected:
    db = LocalMongoDB()
    db_mode = st.session_state.mongodb_mode
else:
    db_mode = "Cloud MongoDB Atlas"

# Establish current Groq client
groq_key = get_secure_secret("GROQ_KEY")
client_ai, ai_mode, groq_error = get_cached_groq(groq_key)

# Fallback AI enforcement
if not st.session_state.groq_connected:
    client_ai = None
    ai_mode = st.session_state.groq_mode
else:
    ai_mode = "Groq Llama-3"

# ── SYSTEM CONNECTION STATUS INDICATORS ──────────────────────────────────────
st.sidebar.markdown("### 🔌 System Status")

# MongoDB Connected ✅ / ❌
if st.session_state.mongodb_connected:
    st.sidebar.markdown("**MongoDB Connected** ✅")
    st.sidebar.caption(f"_{st.session_state.mongodb_msg}_")
else:
    st.sidebar.markdown("**MongoDB Connected** ❌")
    st.sidebar.error(st.session_state.mongodb_msg)

# Groq Connected ✅ / ❌
if st.session_state.groq_connected:
    st.sidebar.markdown("**Groq Connected** ✅")
    st.sidebar.caption(f"_{st.session_state.groq_msg}_")
else:
    st.sidebar.markdown("**Groq Connected** ❌")
    st.sidebar.error(st.session_state.groq_msg)

# Re-run Diagnostics Button
if st.sidebar.button("🔄 Re-run Diagnostics", key="rerun_diagnostics_btn"):
    run_startup_diagnostics(force=True)
    try:
        st.rerun()
    except AttributeError:
        st.experimental_rerun()

# Credentials setup guide when any service is unconfigured or failed
if not st.session_state.mongodb_connected or not st.session_state.groq_connected:
    with st.sidebar.expander("📂 Secrets Setup Guide", expanded=True):
        st.markdown(
            "To configure MongoDB Atlas and Groq, paste your credentials into the local secrets file:\n\n"
            "**File Path:**\n"
            "`c:\\Users\\user\\OneDrive\\healthcare project\\antigravity healthcare\\.streamlit\\secrets.toml`"
        )
        st.code(
            '# .streamlit/secrets.toml\n'
            'MONGO_URL = "mongodb+srv://<username>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority"\n'
            'GROQ_KEY = "gsk_your_actual_groq_api_key_here"',
            language="toml"
        )
        st.caption("After updating the file, click **Re-run Diagnostics** above to connect.")

st.sidebar.markdown("---")

# Seed default admin account using whatever DB object we have
create_default_admin(db)

# ═══════════════════════════════════════════════════════════════════════════════
# AUTHENTICATION GATE — blocks entire app until user logs in
# ═══════════════════════════════════════════════════════════════════════════════
if not check_authentication():
    render_auth_page(db)
    st.stop()

# ── From here on, user is authenticated ──────────────────────────────────────
USER_EMAIL = st.session_state.user_email
USER_ROLE = st.session_state.user_role

# Initialize Atlas-specific collections
chat_history = db["chat_history"]
fitness_col = db["fitness"]
reminders_col = db["reminders"]
goals_col = db["goals"]
medical_history_col = db["medical_history"]

# Log session start
log_session_start(db, st.session_state.session_id)

# ---------------- LOCAL AI FALLBACKS ----------------
def get_mock_healthcare_response(user_query):
    query = user_query.lower()
    if "fever" in query or "temp" in query:
        return "It sounds like you might have a fever. Stay hydrated and rest. If the temperature is very high or persists beyond 3 days, consult a General Physician."
    elif "cold" in query or "cough" in query:
        return "For a cold or cough, warm liquids like ginger tea or honey water are soothing. Steaming helps congestion. Seek medical care for shortness of breath."
    elif "headache" in query or "migraine" in query:
        return "Headaches can be triggered by stress, dehydration, or lack of sleep. Drink water, rest in a quiet dark room, or apply a cool compress. See a doctor if sudden and severe."
    elif "diet" in query or "eat" in query or "food" in query:
        return "A healthy diet focuses on whole foods: vegetables, fruits, lean proteins, and whole grains. Minimize processed foods and excess sugar. Drink at least 2-3 liters of water daily!"
    elif "exercise" in query or "workout" in query or "steps" in query:
        return "Aim for at least 150 minutes of moderate aerobic exercise per week. Start slow and stay consistent!"
    elif "stress" in query or "anxiety" in query or "sleep" in query:
        return "Practice mindfulness, yoga, or deep breathing. Limit screen time before bed, keep a consistent sleep schedule."
    elif "heart" in query or "chest" in query or "cardiac" in query:
        return "⚠️ URGENT: If experiencing chest pain, shortness of breath, or suspected heart attack — call emergency services (112/108) immediately. Do not delay. Sit upright, loosen clothing, chew an aspirin if not allergic."
    elif "breathing" in query or "asthma" in query or "breath" in query:
        return "If you have severe difficulty breathing, seek emergency help immediately. For mild issues: sit upright, use prescribed inhalers, practice pursed-lip breathing. Avoid triggers like dust and smoke."
    elif "diabetes" in query or "sugar" in query or "glucose" in query:
        return "For diabetes: monitor blood glucose regularly, follow a low-glycemic diet, exercise daily, take medications as prescribed. Watch for hypo/hyperglycemia signs. Consult your endocrinologist."
    elif "blood pressure" in query or "hypertension" in query:
        return "Monitor blood pressure regularly. Reduce sodium, exercise, manage stress, limit alcohol. Take medications consistently. If BP exceeds 180/120, seek immediate medical attention."
    else:
        return "For general health: maintain a balanced diet, stay physically active, drink plenty of water, and get 7-8 hours of sleep. Consult a doctor for specific symptoms."

def get_mock_ayurvedic_response(user_query):
    query = user_query.lower()
    if "cold" in query or "cough" in query:
        return "Warm Tulsi tea with ginger and black pepper, steaming with eucalyptus oil. Avoid cold/heavy foods."
    elif "stress" in query or "anxiety" in query:
        return "Ashwagandha for stress relief, daily self-massage (Abhyanga) with warm sesame oil, and pranayama breathing exercises."
    elif "immunity" in query or "prevent" in query:
        return "Chyawanprash, turmeric milk (Haldi Doodh), herbs like Amla, Guduchi, and Tulsi daily."
    elif "digestion" in query or "stomach" in query or "bloat" in query:
        return "Drink warm water, chew fresh ginger with salt before meals. Fennel, cumin, and coriander herbs are excellent for digestion."
    else:
        return "Ayurvedic wellness balances your doshas (Vata, Pitta, Kapha) through seasonal eating, daily routines (Dinacharya), herbal teas, and gentle yoga."

def ai_chatbot(user_query):
    if client_ai:
        try:
            response = client_ai.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "You are a professional AI Healthcare Assistant. Give short, clear, safe answers about health, symptoms, fitness, diet, and medicine. Always recommend consulting doctors for serious conditions."},
                    {"role": "user", "content": user_query}
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            return get_mock_healthcare_response(user_query)
    return get_mock_healthcare_response(user_query)

def ayurvedic_ai_chatbot(user_query):
    if client_ai:
        try:
            response = client_ai.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "You are an expert Ayurvedic healthcare assistant. Provide safe, professional advice about Ayurvedic medicines, herbs, yoga, and wellness."},
                    {"role": "user", "content": user_query}
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            return get_mock_ayurvedic_response(user_query)
    return get_mock_ayurvedic_response(user_query)

# =========================================================
# TRACKED INPUT WRAPPERS (AUTO-LOG ALL INTERACTIONS)
# =========================================================
SESSION_ID = st.session_state.session_id

def tracked_selectbox(label, options, key=None, page="Unknown", field_name=None, **kwargs):
    """Selectbox that automatically logs the chosen value."""
    result = st.selectbox(label, options, key=key, **kwargs)
    fname = field_name or label
    # Only log on actual changes using previous state
    prev_key = f"_prev_{key or label}"
    if st.session_state.get(prev_key) != result:
        log_dropdown_selection(db, SESSION_ID, page, fname, result)
        st.session_state[prev_key] = result
    return result

def tracked_text_input(label, key=None, page="Unknown", field_name=None, **kwargs):
    """Text input that automatically logs the entered value when changed."""
    result = st.text_input(label, key=key, **kwargs)
    fname = field_name or label
    if result and result.strip():
        prev_key = f"_prev_ti_{key or label}"
        if st.session_state.get(prev_key) != result:
            log_text_input(db, SESSION_ID, page, fname, result)
            st.session_state[prev_key] = result
    return result

def tracked_text_area(label, key=None, page="Unknown", field_name=None, **kwargs):
    """Text area that automatically logs the entered content."""
    result = st.text_area(label, key=key, **kwargs)
    fname = field_name or label
    if result and result.strip():
        prev_key = f"_prev_ta_{key or label}"
        if st.session_state.get(prev_key) != result:
            log_text_input(db, SESSION_ID, page, fname, result)
            st.session_state[prev_key] = result
    return result

def tracked_button(label, key=None, page="Unknown", button_name=None, **kwargs):
    """Button that automatically logs click events."""
    clicked = st.button(label, key=key, **kwargs)
    if clicked:
        bname = button_name or label
        log_button_click(db, SESSION_ID, page, bname)
    return clicked

# =========================================================
# PAGE TIME TRACKING HELPER
# =========================================================
def track_page_entry(page_name):
    """Call at the top of every page to track time on previous page."""
    if st.session_state.last_page and st.session_state.last_page != page_name:
        duration = time.time() - st.session_state.page_enter_time
        log_page_time(db, SESSION_ID, st.session_state.last_page, duration)
    if st.session_state.last_page != page_name:
        st.session_state.page_enter_time = time.time()
        st.session_state.last_page = page_name

# =========================================================
# REUSABLE PAGE FEEDBACK WIDGET
# =========================================================
def page_feedback(page_name: str):
    """Renders a collapsible feedback expander at the bottom of any page."""
    st.markdown("---")
    with st.expander("💬 Rate this page — share your feedback", expanded=False):
        fb_col1, fb_col2 = st.columns([3, 1])
        with fb_col1:
            fb_text = st.text_area(
                "Your thoughts (optional)",
                placeholder="Tell us what you liked or how we can improve...",
                key=f"_fb_text_{page_name}",
                height=80,
            )
        with fb_col2:
            fb_rating = st.select_slider(
                "⭐ Rating",
                options=[1, 2, 3, 4, 5],
                value=5,
                key=f"_fb_rating_{page_name}",
            )
        if st.button("Submit Feedback", key=f"_fb_btn_{page_name}"):
            log_feedback(db, SESSION_ID, page_name, fb_text or "(no comment)", fb_rating)
            log_button_click(db, SESSION_ID, page_name, "Submit Feedback")
            st.success("✅ Thank you for your feedback!")

# =========================================================
# SIDEBAR — USER INFO & LOGOUT
# =========================================================
_role_badge = "🛡️ Admin" if USER_ROLE == "admin" else "👤 User"
st.sidebar.markdown(f"""
<div style="background: linear-gradient(135deg, #f0f9ff, #e0f2fe); border: 1px solid #bae6fd;
            border-radius: 12px; padding: 0.8rem 1rem; margin-bottom: 0.8rem; text-align: center;">
    <div style="font-size: 0.8rem; color: #64748b; font-weight: 500;">Signed in as</div>
    <div style="font-size: 0.95rem; font-weight: 700; color: #0284c7; word-break: break-all;">{USER_EMAIL}</div>
    <div style="font-size: 0.75rem; margin-top: 0.2rem; color: #0d9488; font-weight: 600;">{_role_badge}</div>
</div>
""", unsafe_allow_html=True)

if st.sidebar.button("🔓 Logout", key="btn_logout", use_container_width=True):
    logout()
    st.rerun()

st.sidebar.markdown("---")

# =========================================================
# SIDEBAR CHAT CONTROL
# =========================================================
st.sidebar.title("💬 Chats")

if st.sidebar.button("➕ New Chat"):
    new_id = f"Chat_{uuid.uuid4().hex[:6]}"
    st.session_state.chat_sessions[new_id] = {"title": "New Conversation", "messages": []}
    st.session_state.current_chat = new_id
    log_button_click(db, SESSION_ID, "Sidebar", "New Chat")
    st.rerun()

st.sidebar.markdown("### Your Chats")
for chat_id, chat_data in st.session_state.chat_sessions.items():
    title = chat_data["title"]
    button_label = f"👉 {title}" if chat_id == st.session_state.current_chat else f"💬 {title}"
    if st.sidebar.button(button_label, key=f"chat_{chat_id}"):
        st.session_state.current_chat = chat_id
        log_button_click(db, SESSION_ID, "Sidebar", f"Switch Chat: {title}")
        st.rerun()

st.sidebar.markdown("---")

# Build navigation list — Admin Dashboard only for admins
_nav_pages = [
    "Chatbot", "Medication", "Fitness", "Dashboard",
    "Report", "Goals", "Medical History", "Ayurvedic",
    "Diet", "Doctor Recommendation", "Upload Data",
    "Backend Status", "Setup Guide", "MongoDB Debug"
]
if USER_ROLE == "admin":
    _nav_pages.append("Admin Dashboard")

option = tracked_selectbox(
    "Choose Option",
    _nav_pages,
    key="main_nav_option",
    page="Navigation",
    field_name="Page Selection"
)

st.sidebar.markdown(f"**Session:** `{SESSION_ID[:8]}...`")


# ---------------- HEADER TITLE ----------------
st.markdown("<h1>🧬 Smart Healthcare AI</h1>", unsafe_allow_html=True)

# =========================================================
# 🤖 CHATBOT SECTION
# =========================================================
if option == "Chatbot":
    track_page_entry("Chatbot")
    st.header("🤖 AI Healthcare Assistant")

    chat_id = st.session_state.current_chat
    if chat_id not in st.session_state.chat_sessions:
        first_key = list(st.session_state.chat_sessions.keys())[0] if st.session_state.chat_sessions else "Chat 1"
        st.session_state.chat_sessions.setdefault(first_key, {"title": "New Conversation", "messages": []})
        chat_id = first_key
        st.session_state.current_chat = chat_id

    chat_info = st.session_state.chat_sessions[chat_id]
    messages = chat_info["messages"]

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    user_input = st.chat_input("Ask health question...")

    if user_input:
        messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.write(user_input)

        # Log the search/query
        log_search_query(db, SESSION_ID, user_input)

        # Auto-name the chat from first message
        if chat_info["title"] == "New Conversation":
            words = user_input.split()
            first_words = " ".join(words[:4])
            title = first_words + "..." if len(words) > 4 else first_words
            st.session_state.chat_sessions[chat_id]["title"] = title or "Chat"

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                response = ai_chatbot(user_input)
                st.write(response)

        messages.append({"role": "assistant", "content": response})
        st.session_state.chat_sessions[chat_id]["messages"] = messages

        # Log health query
        log_health_query(db, SESSION_ID, user_input, response, "Healthcare AI")

        chat_history.insert_one({
            "chat": chat_id, 
            "user": user_input, 
            "bot": response,
            "user_email": USER_EMAIL,
            "session_id": SESSION_ID,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        st.rerun()

    page_feedback("Chatbot")

# =========================================================
# 🌿 AYURVEDIC CHATBOT
# =========================================================
elif option == "Ayurvedic":
    track_page_entry("Ayurvedic")
    st.header("🌿 Ayurvedic AI Assistant")
    st.write("""Ask about Ayurvedic medicines, herbs, home remedies, yoga, and natural healing.""")

    ayurvedic_messages = st.session_state.ayurvedic_messages

    for msg in ayurvedic_messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    user_input = st.chat_input("Ask Ayurvedic Question...")

    if user_input:
        ayurvedic_messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.write(user_input)

        log_search_query(db, SESSION_ID, user_input)

        with st.chat_message("assistant"):
            with st.spinner("Generating Ayurvedic Advice..."):
                response = ayurvedic_ai_chatbot(user_input)
                st.write(response)

        ayurvedic_messages.append({"role": "assistant", "content": response})
        st.session_state.ayurvedic_messages = ayurvedic_messages
        log_health_query(db, SESSION_ID, user_input, response, "Ayurvedic AI")

    st.markdown("---")
    st.warning("⚠️ Ayurvedic advice is for educational purposes only. Consult a medical professional for serious conditions.")
    page_feedback("Ayurvedic")

# =========================================================
# 💊 MEDICATION MANAGER
# =========================================================
elif option == "Medication":
    track_page_entry("Medication")
    st.header("💊 Advanced Medication Manager")

    col1, col2 = st.columns(2)
    with col1:
        medicine_name = tracked_text_input("Medicine Name", key="med_name", page="Medication", field_name="Medicine Name")
        medicine_type = tracked_selectbox(
            "Medicine Type", ["Tablet", "Syrup", "Capsule", "Injection"],
            key="med_type", page="Medication", field_name="Medicine Type"
        )
    with col2:
        if medicine_type in ["Tablet", "Capsule"]:
            quantity = st.number_input("Number of Tablets/Capsules", min_value=1, step=1, value=1, key="med_qty")
            dosage = f"{quantity} Tablet(s)"
        elif medicine_type == "Syrup":
            syrup_ml = st.number_input("Syrup Quantity (ml)", min_value=1, value=5, key="med_syrup")
            dosage = f"{syrup_ml} ml"
        else:
            dosage = tracked_text_input("Injection Dosage", value="1 ml / Unit", key="med_dose", page="Medication", field_name="Injection Dosage")
        medicine_time = st.time_input("Reminder Time", key="med_time")

    if tracked_button("Save Medication", key="btn_save_med", page="Medication", button_name="Save Medication"):
        if medicine_name.strip() == "":
            st.error("Please enter a medicine name.")
        else:
            reminders_col.insert_one({
                "medicine": medicine_name, "type": medicine_type,
                "dosage": dosage, "time": str(medicine_time),
                "user_email": USER_EMAIL,
                "session_id": SESSION_ID, "timestamp": datetime.now(timezone.utc).isoformat()
            })
            st.success("✅ Medication Saved Successfully!")
            st.rerun()

    st.markdown("---")
    st.subheader("📋 Saved Medications")
    med_data = list(reminders_col.find({"user_email": USER_EMAIL}))
    if med_data:
        df = pd.DataFrame(med_data)
        if "_id" in df.columns:
            df = df.drop("_id", axis=1)
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No medications scheduled yet.")
    page_feedback("Medication")

# =========================================================
# 🏃 FITNESS TRACKER
# =========================================================
elif option == "Fitness":
    track_page_entry("Fitness")
    st.header("🏃 Smart Fitness Tracker")

    col1, col2 = st.columns(2)
    with col1:
        steps = st.number_input("Steps Walked", min_value=0, value=5000, step=500, key="fit_steps")
        calories = st.number_input("Calories Burned", min_value=0, value=200, step=20, key="fit_cal")
        duration = st.number_input("Workout Duration (Minutes)", min_value=0, value=30, step=5, key="fit_dur")
    with col2:
        water = st.number_input("Water Intake (Litres)", min_value=0.0, value=1.5, step=0.1, key="fit_water")
        weight = st.number_input("Current Weight (kg)", min_value=0.0, value=70.0, step=0.5, key="fit_weight")
        exercise = tracked_selectbox(
            "Exercise Type", ["Walking", "Running", "Gym", "Yoga", "Cycling"],
            key="fit_exercise", page="Fitness", field_name="Exercise Type"
        )

    distance = round(steps * 0.0008, 2)
    st.write(f"📏 **Estimated Distance:** {distance} km")

    if tracked_button("Save Fitness", key="btn_save_fitness", page="Fitness", button_name="Save Fitness"):
        fitness_col.insert_one({
            "steps": steps, "calories": calories, "duration": duration,
            "water": water, "weight": weight, "exercise": exercise,
            "distance": distance, "user_email": USER_EMAIL,
            "session_id": SESSION_ID,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        st.success("✅ Fitness Data Saved!")
        st.rerun()

    st.markdown("---")
    st.subheader("📊 Fitness Records")
    data = list(fitness_col.find({"user_email": USER_EMAIL}))
    if data:
        df = pd.DataFrame(data)
        if "_id" in df.columns:
            df = df.drop("_id", axis=1)
        st.dataframe(df, use_container_width=True)
        st.subheader("📈 Quick Trends")
        st.line_chart(df[["steps", "calories"]])
        avg_steps = df["steps"].mean()
        if avg_steps < 3000:
            st.warning("⚠️ Low Activity Level. Try walking more daily.")
        elif avg_steps < 7000:
            st.info("👍 Moderate Activity Level. Keep it up!")
        else:
            st.success("🔥 Excellent Activity Level. Fantastic fitness status!")
    else:
        st.info("No fitness logs found. Start logging today!")
    page_feedback("Fitness")

# =========================================================
# 📊 DASHBOARD
# =========================================================
elif option == "Dashboard":
    track_page_entry("Dashboard")
    st.header("📊 Smart Health Dashboard")
    data = list(fitness_col.find({"user_email": USER_EMAIL}))

    if data:
        df = pd.DataFrame(data)
        if "_id" in df.columns:
            df = df.drop("_id", axis=1)

        total_steps = int(df["steps"].sum())
        avg_steps = round(df["steps"].mean(), 2)
        total_calories = int(df["calories"].sum())
        avg_water = round(df["water"].mean(), 2) if "water" in df.columns else 0.0
        total_duration = int(df["duration"].sum()) if "duration" in df.columns else 0

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("👣 Total Steps", f"{total_steps:,}")
        col2.metric("🔥 Calories Burned", f"{total_calories:,} kcal")
        col3.metric("💧 Avg Water Intake", f"{avg_water} L")
        col4.metric("⏱ Total Workout", f"{total_duration} min")

        st.markdown("---")
        goal = 10000
        progress = min(total_steps / goal, 1.0)
        st.subheader("🎯 Daily Goal Progress")
        st.progress(progress)
        st.write(f"**{round(progress * 100, 2)}%** of daily goal ({goal:,} steps) completed")

        st.markdown("---")
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("📈 Steps & Calories Trend")
            st.line_chart(df[["steps", "calories"]])
        with c2:
            if "water" in df.columns:
                st.subheader("💧 Daily Hydration Logs")
                st.bar_chart(df["water"])

        st.markdown("---")
        col_score, col_sugg = st.columns([1, 2])
        with col_score:
            st.subheader("❤️ Health Score")
            score = 0
            if avg_steps > 7000: score += 40
            elif avg_steps > 4000: score += 20
            if avg_water >= 2.0: score += 30
            elif avg_water >= 1.0: score += 15
            if total_duration >= 30: score += 30
            st.metric("Health Score", f"{score}/100")
            if score < 40: st.error("Needs Attention ⚠️")
            elif score < 75: st.info("Fair Lifestyle 👍")
            else: st.success("Great Health Status 🔥")
        with col_sugg:
            st.subheader("🤖 Smart AI Suggestions")
            if avg_water < 2.0: st.warning("💧 Drink at least 2 Litres of water daily.")
            if avg_steps < 5000: st.warning("🚶 Increase walking steps to avoid sedentary habits.")
            if total_duration < 20: st.warning("🏃 Try quick 20-30 min physical routines.")
            if score >= 75: st.success("🏆 Excellent! Keep maintaining this daily routine!")

        st.markdown("---")
        st.subheader("📋 Recent Records")
        st.dataframe(df.tail(5), use_container_width=True)
    else:
        st.info("👋 Welcome to your Health Dashboard!")
        st.warning("⚠️ No fitness data recorded yet. Visit the **🏃 Fitness** tab to start logging.")
    page_feedback("Dashboard")

# =========================================================
# 📄 HEALTH REPORT
# =========================================================
elif option == "Report":
    track_page_entry("Report")
    st.header("📄 Smart Health Report")
    data = list(fitness_col.find({"user_email": USER_EMAIL}))

    if data:
        df = pd.DataFrame(data)
        if "_id" in df.columns:
            df = df.drop("_id", axis=1)

        avg_steps = round(df["steps"].mean(), 2)
        avg_calories = round(df["calories"].mean(), 2)
        avg_water = round(df["water"].mean(), 2) if "water" in df.columns else 0
        avg_duration = round(df["duration"].mean(), 2) if "duration" in df.columns else 0

        st.subheader("📊 Average Health Metrics")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("👣 Avg Steps / Day", avg_steps)
        col2.metric("🔥 Avg Calories", avg_calories)
        col3.metric("💧 Avg Water", f"{avg_water} L")
        col4.metric("⏱ Avg Workout", f"{avg_duration} min")

        st.markdown("---")
        st.subheader("🏅 Overall Activity Analysis")
        if avg_steps < 3000:
            st.error("⚠️ Low Activity Level")
            st.write("Walk at least 30 minutes daily. Set quick stretch breaks every hour.")
        elif avg_steps < 7000:
            st.warning("👍 Moderate Activity Level")
            st.write("Try setting a target of 10,000 steps. Add jogging twice a week.")
        else:
            st.success("🔥 Excellent Activity Level")
            st.write("Spectacular fitness! Continue this consistent regime with adequate rest.")

        st.subheader("💧 Hydration Level")
        if avg_water < 2.0:
            st.warning("Drink at least 2-3 Litres daily.")
        else:
            st.success("Excellent hydration consistency!")

        st.subheader("🏃 Workout Analysis")
        if avg_duration < 20:
            st.warning("Increase moderate exercise duration with cardio or yoga.")
        else:
            st.success("Excellent exercise dedication!")

        st.markdown("---")
        st.subheader("🏆 Overall Health Rating")
        score = 0
        if avg_steps >= 7000: score += 40
        elif avg_steps >= 4000: score += 20
        if avg_water >= 2.0: score += 30
        if avg_duration >= 30: score += 30
        st.metric("Overall Rating Score", f"{score}/100")
        if score < 40: st.error("❌ Health improvement highly recommended.")
        elif score < 70: st.info("👍 Fair lifestyle. Keep improving your metrics.")
        else: st.success("🔥 Healthy Lifestyle champion!")

        st.markdown("---")
        st.subheader("📋 Recent Logs Preview")
        st.dataframe(df.tail(), use_container_width=True)
    else:
        st.warning("No fitness data available. Add logs in the Fitness tab first.")
    page_feedback("Report")

# =========================================================
# 🎯 SMART GOALS
# =========================================================
elif option == "Goals":
    track_page_entry("Goals")
    st.header("🎯 Smart Health Goals")

    col1, col2 = st.columns(2)
    with col1:
        step_goal = st.number_input("Daily Step Goal", min_value=0, value=10000, step=1000, key="g_steps")
        water_goal = st.number_input("Daily Water Goal (Litres)", min_value=0.0, value=2.0, step=0.5, key="g_water")
    with col2:
        workout_goal = st.number_input("Workout Goal (Minutes)", min_value=0, value=30, step=5, key="g_workout")
        weight_goal = st.number_input("Target Weight (kg)", min_value=0.0, value=65.0, step=1.0, key="g_weight")

    if tracked_button("Save Goals", key="btn_save_goals", page="Goals", button_name="Save Goals"):
        goals_col.insert_one({
            "step_goal": step_goal, "water_goal": water_goal,
            "workout_goal": workout_goal, "weight_goal": weight_goal,
            "user_email": USER_EMAIL,
            "session_id": SESSION_ID, "timestamp": datetime.now(timezone.utc).isoformat()
        })
        st.success("✅ Goals Saved Successfully!")
        st.rerun()

    st.markdown("---")
    fitness_data = list(fitness_col.find({"user_email": USER_EMAIL}))
    goal_data = list(goals_col.find({"user_email": USER_EMAIL}))

    if fitness_data and goal_data:
        df = pd.DataFrame(fitness_data)
        latest_goal = goal_data[-1]

        current_steps = df["steps"].sum()
        current_water = df["water"].mean() if "water" in df.columns else 0.0
        current_workout = df["duration"].mean() if "duration" in df.columns else 0.0

        step_progress = min(current_steps / latest_goal["step_goal"], 1.0) if latest_goal.get("step_goal", 0) > 0 else 1.0
        water_progress = min(current_water / latest_goal["water_goal"], 1.0) if latest_goal.get("water_goal", 0) > 0 else 1.0
        workout_progress = min(current_workout / latest_goal["workout_goal"], 1.0) if latest_goal.get("workout_goal", 0) > 0 else 1.0

        st.subheader("📊 Goal Progress Status")
        st.write(f"👣 **Steps:** {current_steps:,} / {latest_goal.get('step_goal', 0):,}")
        st.progress(step_progress)
        st.write(f"💧 **Water Average:** {round(current_water, 2)} / {latest_goal.get('water_goal', 0)} L")
        st.progress(water_progress)
        st.write(f"🏃 **Workout Average:** {round(current_workout, 2)} / {latest_goal.get('workout_goal', 0)} min")
        st.progress(workout_progress)

        st.markdown("---")
        total_score = (step_progress + water_progress + workout_progress) / 3
        if total_score < 0.5:
            st.warning("⚠️ Beginner Level.")
        elif total_score < 1.0:
            st.info("👍 Active Lifestyle status. Good consistency!")
        else:
            st.success("🔥 Fitness Champion! Goals achieved!")

        st.info(f"🌟 {random.choice(['Small steps lead to big results! 💪', 'Health is wealth! ❤️', 'Stay consistent! 🔥', 'Every step counts! 🚶'])}")
    else:
        st.warning("Save your goals above and log fitness records to see progress.")
    page_feedback("Goals")

# =========================================================
# 🏥 MEDICAL HISTORY
# =========================================================
elif option == "Medical History":
    track_page_entry("Medical History")
    st.header("🏥 Medical History Log")

    st.subheader("👤 Personal Details")
    col1, col2 = st.columns(2)
    with col1:
        name = tracked_text_input("Full Name", placeholder="John Doe", key="mh_name", page="Medical History", field_name="Full Name")
        age = st.number_input("Age", min_value=0, value=30, key="mh_age")
        gender = tracked_selectbox("Gender", ["Male", "Female", "Other"], key="mh_gender", page="Medical History", field_name="Gender")
    with col2:
        blood_group = tracked_selectbox("Blood Group", ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"], key="mh_blood", page="Medical History", field_name="Blood Group")
        phone = tracked_text_input("Phone Number", key="mh_phone", page="Medical History", field_name="Phone")
        emergency_contact = tracked_text_input("Emergency Contact", key="mh_emerg", page="Medical History", field_name="Emergency Contact")

    st.markdown("---")
    st.subheader("🩺 Medical Information")
    col3, col4 = st.columns(2)
    with col3:
        disease = tracked_text_area("Diseases / Conditions", placeholder="Diabetes, Hypertension...", key="mh_disease", page="Medical History", field_name="Diseases")
        allergies = tracked_text_area("Allergies", placeholder="Penicillin, Dust...", key="mh_allergy", page="Medical History", field_name="Allergies")
    with col4:
        medications = tracked_text_area("Current Medications", placeholder="Aspirin, Insulin...", key="mh_meds", page="Medical History", field_name="Medications")
        family_history = tracked_text_area("Family History", placeholder="Heart history, Diabetes...", key="mh_fam", page="Medical History", field_name="Family History")

    st.markdown("---")
    st.subheader("🏥 Insurance Details")
    col5, col6 = st.columns(2)
    with col5:
        insurance_provider = tracked_text_input("Insurance Provider", key="mh_ins", page="Medical History", field_name="Insurance Provider")
    with col6:
        policy_number = tracked_text_input("Policy Number", key="mh_policy", page="Medical History", field_name="Policy Number")

    st.markdown("---")
    st.subheader("👨‍⚕️ Doctor Details")
    col7, col8 = st.columns(2)
    with col7:
        doctor_name = tracked_text_input("Primary Physician Name", key="mh_doc", page="Medical History", field_name="Doctor Name")
    with col8:
        last_checkup = st.date_input("Last Checkup Date", key="mh_checkup")

    st.markdown("---")
    uploaded_file = st.file_uploader("Upload Medical Reports (PDF/Images)", type=["pdf", "png", "jpg", "jpeg"])

    if tracked_button("Save Medical History", key="btn_save_mh", page="Medical History", button_name="Save Medical History"):
        if name.strip() == "":
            st.error("Please enter a name to save the record.")
        else:
            medical_history_col.insert_one({
                "name": name, "age": age, "gender": gender, "blood_group": blood_group,
                "phone": phone, "emergency_contact": emergency_contact,
                "disease": disease, "allergies": allergies, "medications": medications,
                "family_history": family_history, "insurance_provider": insurance_provider,
                "policy_number": policy_number, "doctor_name": doctor_name,
                "last_checkup": str(last_checkup),
                "uploaded_report": uploaded_file.name if uploaded_file else "No File",
                "user_email": USER_EMAIL,
                "session_id": SESSION_ID, "timestamp": datetime.now(timezone.utc).isoformat()
            })
            st.success("✅ Medical History Saved Successfully!")
            st.rerun()

    st.markdown("---")
    st.subheader("📋 Saved Records")
    records = list(medical_history_col.find({"user_email": USER_EMAIL}))
    if records:
        df = pd.DataFrame(records)
        if "_id" in df.columns:
            df = df.drop("_id", axis=1)
        st.dataframe(df, use_container_width=True)

        if disease:
            disease_lower = disease.lower()
            if "diabetes" in disease_lower:
                st.warning("🍬 **Diabetes:** Reduce sugar, exercise regularly, monitor blood glucose.")
            if "bp" in disease_lower or "blood pressure" in disease_lower:
                st.warning("❤️ **Hypertension:** Monitor sodium, avoid stress, check BP regularly.")
            if "asthma" in disease_lower:
                st.warning("🌬 **Asthma:** Avoid dust/smoke, carry inhaler at all times.")

        risk_score = 0
        if disease and disease.strip(): risk_score += 30
        if allergies and allergies.strip(): risk_score += 20
        if age > 50: risk_score += 30
        if family_history and family_history.strip(): risk_score += 20
        st.metric("Health Risk Score", f"{risk_score}/100")
        if risk_score < 30: st.success("✅ Low Health Risk.")
        elif risk_score < 70: st.info("⚠️ Moderate Health Risk. Periodic checkups recommended.")
        else: st.error("❌ High Health Risk. Regular doctor visits advised.")
    else:
        st.info("No medical records logged yet.")
    page_feedback("Medical History")

# =========================================================
# 📤 UPLOAD DATA
# =========================================================
elif option == "Upload Data":
    track_page_entry("Upload Data")
    st.header("📤 Upload Health Data")
    st.write("Upload healthcare logs in JSON or CSV format.")

    file = st.file_uploader("Upload JSON/CSV", type=["json", "csv"])
    if file:
        log_button_click(db, SESSION_ID, "Upload Data", f"Upload File: {file.name}")
        try:
            if file.name.endswith(".csv"):
                df = pd.read_csv(file)
                st.success("✅ CSV Loaded successfully!")
                st.dataframe(df, use_container_width=True)
                st.metric("Total Records Found", len(df))
            elif file.name.endswith(".json"):
                df = pd.read_json(file)
                st.success("✅ JSON Loaded successfully!")
                st.dataframe(df, use_container_width=True)
                st.metric("Total Records Found", len(df))
        except Exception as e:
            st.error(f"Error parsing file: {e}")
    page_feedback("Upload Data")

# =========================================================
# 🥗 INDIAN DIET PLANNER
# =========================================================
elif option == "Diet":
    track_page_entry("Diet")
    st.header("🥗 Indian Diet Planner")

    goal = tracked_selectbox(
        "Choose Goal", ["Weight Loss", "Weight Gain", "Diabetes", "Immunity", "Fitness"],
        key="diet_goal", page="Diet", field_name="Diet Goal"
    )

    diet_plans = {
        "Weight Loss": ["🥣 **Breakfast:** Oats Upma or Vegetable Dalia + Green Tea", "🥗 **Lunch:** 2 Multigrain Rotis + Dal + Salad + Curd", "🥣 **Evening:** Roasted chana + Green Tea", "🍲 **Dinner:** Vegetable soup or Grilled Paneer with greens"],
        "Weight Gain": ["🥛 **Breakfast:** Banana shake with almonds + stuffed paneer paratha", "🍚 **Lunch:** Rice + 2 chapatis + Dal + Paneer curry + Salad", "🥜 **Evening:** Peanut butter toast or mixed nuts", "🍛 **Dinner:** Dal Khichdi + Potato sabzi + 1 glass milk"],
        "Diabetes": ["🌾 **Breakfast:** Methi Missi Roti + curd or Vegetable Oats", "🥬 **Lunch:** Salad + 2 Jowar/Bajra Chapati + Green vegetables + Dal", "🍵 **Evening:** Roasted makhana + sugar-free tea", "🥗 **Dinner:** High-fiber vegetable salad + Moong dal cheela"],
        "Immunity": ["🍊 **Breakfast:** Citrus fruits salad + Amla juice + Poha with peanuts", "🌿 **Lunch:** Curd rice + Spinach sabzi + Garlic dal", "🥛 **Evening:** Ginger-Tulsi Kadha or Turmeric milk", "🍲 **Dinner:** Vegetable soup + Kadhi chawal"],
        "Fitness": ["🥚 **Breakfast:** Oatmeal with peanut butter + 3 Egg whites", "🍗 **Lunch:** Grilled chicken or Soya chunks + Brown rice + Broccoli", "🥛 **Evening:** Whey protein or Sattu drink", "🍲 **Dinner:** Paneer bhurji or baked fish with mushrooms"]
    }

    st.subheader(f"📋 Diet Plan for {goal}")
    for item in diet_plans[goal]:
        st.write(item)

    # Log diet plan view
    log_diet_plan(db, SESSION_ID, goal, diet_plans[goal])
    page_feedback("Diet")

# =========================================================
# 👨‍⚕️ DOCTOR RECOMMENDATIONS
# =========================================================
elif option == "Doctor Recommendation":
    track_page_entry("Doctor Recommendation")
    st.header("👨‍⚕️ Doctor Recommendations")

    col1, col2 = st.columns(2)
    with col1:
        city = tracked_text_input("Enter Your City", placeholder="e.g. Mumbai, Delhi", key="doc_city", page="Doctor Recommendation", field_name="City")
    with col2:
        speciality = tracked_selectbox(
            "Choose Speciality",
            ["General Physician", "Cardiologist", "Dermatologist", "Ayurvedic Specialist", "Orthopedic Surgeon"],
            key="doc_spec", page="Doctor Recommendation", field_name="Speciality"
        )

    if city.strip() != "":
        log_search_query(db, SESSION_ID, f"Doctors in {city} - {speciality}")
        st.subheader(f"Recommended {speciality}s in {city}")

        doctors = [
            {"name": "Dr. A. K. Sharma", "rating": "4.8 ⭐", "exp": "15 years experience"},
            {"name": "Dr. Sunita Reddy", "rating": "4.7 ⭐", "exp": "12 years experience"},
            {"name": "Dr. Vikas Patel", "rating": "4.9 ⭐", "exp": "18 years experience"}
        ]

        for doc in doctors:
            st.markdown(f"""
            <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 1rem; margin-bottom: 0.8rem; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);">
                <h4 style="margin: 0; color: #0f766e;">👨‍⚕️ {doc['name']}</h4>
                <p style="margin: 0.3rem 0; font-size: 0.9rem; color: #475569;">{speciality} • {doc['exp']}</p>
                <span style="font-weight: 600; color: #f59e0b;">{doc['rating']}</span>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("Enter your city name to see doctor listings.")
    page_feedback("Doctor Recommendation")

# =========================================================
# 🧬 BACKEND STATUS AUDIT PAGE
# =========================================================
elif option == "Backend Status":
    track_page_entry("Backend Status")
    st.header("🧬 Backend Connection & Status Audit")
    st.markdown("Perform comprehensive database, API connection, and CRUD verification checks in real-time.")

    # ── ROW 1: MongoDB & Groq AI Connection Status ─────────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("🗄️ MongoDB Connection")
        if db_mode == "Cloud MongoDB Atlas":
            st.success("🟢 **MongoDB Status:** Connected to Cloud MongoDB Atlas")
            st.info("🔗 **URL:** *[Redacted for Security]*")
        elif db_mode == "Local DB (Fallback)":
            st.warning("🟡 **MongoDB Status:** Local DB Fallback (Cloud Connection Failed)")
            if 'mongo_error' in globals() and mongo_error:
                st.error(f"❌ **Connection Error:** `{mongo_error}`")
        else:
            st.info("💾 **Database Status:** Running Local JSON Database")
            st.write("To use MongoDB Atlas, configure the `MONGO_URL` secret or environment variable.")

    with col2:
        st.subheader("🤖 Groq API Connection")
        if ai_mode == "Groq Llama-3":
            st.success("🟢 **Groq API Status:** Authenticated & Active")
            st.info("🔑 **API Key:** *[Redacted for Security]*")
        else:
            st.warning(f"⚪ **Groq API Status:** Inactive ({ai_mode})")
            if 'groq_error' in globals() and groq_error:
                st.error(f"❌ **API Key/Connection Error:** `{groq_error}`")
            else:
                st.write("Using Local Rule-based fallback system. Configure a Groq API Key in secrets or environment variables.")

    st.markdown("---")

    # ── ROW 2: Database Write & Read Verification Test ───────────────────────
    st.subheader("🧪 Active Database CRUD Test")
    st.markdown("Click the button below to execute a real-time write, read, and delete validation test on the active database.")

    test_cols = st.columns([1, 2])
    with test_cols[0]:
        run_crud_test = st.button("🚀 Run Active CRUD Test", key="btn_run_crud_status_test")
    
    with test_cols[1]:
        if run_crud_test:
            with st.spinner("Executing CRUD checks..."):
                try:
                    test_id = f"audit_test_{uuid.uuid4().hex[:8]}"
                    test_collection = db["backend_status_tests"]
                    
                    # 1. Write Check
                    write_start = time.time()
                    test_collection.insert_one({
                        "test_id": test_id,
                        "session_id": SESSION_ID,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "message": "Backend status audit check write"
                    })
                    write_dur = (time.time() - write_start) * 1000
                    st.write(f"📝 **Write Step:** Successful (Took `{write_dur:.2f} ms`)")

                    # 2. Read Check
                    read_start = time.time()
                    found_doc = test_collection.find_one({"test_id": test_id})
                    read_dur = (time.time() - read_start) * 1000
                    
                    if found_doc and found_doc.get("test_id") == test_id:
                        st.write(f"🔍 **Read Step:** Successful — retrieved matching test record (Took `{read_dur:.2f} ms`)")
                    else:
                        st.error("❌ **Read Step Failed:** Record written but could not be queried/retrieved.")
                        raise Exception("Read check mismatch or returned None.")

                    # 3. Delete Check
                    if hasattr(test_collection, "delete_one"):
                        delete_start = time.time()
                        deleted = test_collection.delete_one({"test_id": test_id})
                        delete_dur = (time.time() - delete_start) * 1000
                        if deleted:
                            st.write(f"🗑️ **Cleanup Step:** Successful — test record removed (Took `{delete_dur:.2f} ms`)")
                        else:
                            st.warning("⚠️ **Cleanup Step Warning:** Delete returned false/no documents matched.")
                    else:
                        st.info("ℹ️ **Cleanup Step:** Skip (Delete operation not supported by fallback).")

                    st.success("🎉 **CRUD Verification Result:** Complete Database functionality verified!")
                except Exception as ex:
                    st.error(f"❌ **CRUD Verification Failed:** `{ex}`")

    st.markdown("---")

    # ── ROW 3: Collections Records Explorer ────────────────────────────────────
    st.subheader("🗂️ Live Database Collections Inspector")
    st.markdown("View the latest saved records from all collections in the active database.")

    collections_to_inspect = {
        "user_sessions": "User session history",
        "search_history": "All chatbot searches and queries",
        "dropdown_selections": "Dropdown selection events",
        "button_clicks": "Button click events",
        "text_inputs": "Text input events",
        "diet_plans": "Generated Indian Diet plans",
        "health_queries": "Healthcare AI & Ayurvedic Q&A pairs",
        "user_feedback": "User feedback ratings & text comments",
        "chat_history": "Legacy Chatbot messages",
        "reminders": "Medication schedules",
        "fitness": "Fitness tracker entries",
        "goals": "Saved physical goals",
        "medical_history": "Medical history sheets"
    }

    selected_col_name = st.selectbox(
        "Select Collection to Inspect",
        options=list(collections_to_inspect.keys()),
        format_func=lambda x: f"{x} — ({collections_to_inspect[x]})",
        key="status_col_inspect_picker"
    )

    limit_records = st.slider("Max records to fetch", min_value=1, max_value=50, value=10)

    try:
        col_ref = db[selected_col_name]
        records_list = list(col_ref.find())
        if records_list:
            df_records = pd.DataFrame(records_list)
            # Remove MongoDB Object ID to render cleanly
            if "_id" in df_records.columns:
                df_records = df_records.drop("_id", axis=1)
            
            # Sort by timestamp descending if available
            possible_time_keys = ["timestamp", "start_time", "last_active"]
            time_key_found = next((k for k in possible_time_keys if k in df_records.columns), None)
            if time_key_found:
                df_records = df_records.sort_values(by=time_key_found, ascending=False)

            st.write(f"Showing latest `{min(len(df_records), limit_records)}` records (Total count: `{len(df_records)}`):")
            st.dataframe(df_records.head(limit_records), use_container_width=True)
        else:
            st.info(f"The collection `{selected_col_name}` is currently empty.")
    except Exception as ex:
        st.error(f"Error loading records from collection `{selected_col_name}`: {ex}")

    page_feedback("Backend Status")

# =========================================================
# 🛡️ ADMIN DASHBOARD
# =========================================================
elif option == "Admin Dashboard":
    track_page_entry("Admin Dashboard")

    # ── ADMIN ROLE GUARD ─────────────────────────────────────────────────────
    if USER_ROLE != "admin":
        st.error("🚫 **Access Denied** — Admin privileges required.")
        st.info("This page is restricted to administrator accounts only.")
        st.stop()

    st.header("🛡️ Admin Analytics Dashboard")
    st.markdown("Real-time insights into user interactions, search trends, and app usage.")

    # ── CONNECTION & DATA STATUS ─────────────────────────────────────────────
    admin_st1, admin_st2, admin_st3 = st.columns(3)
    with admin_st1:
        if db_mode == "Cloud MongoDB Atlas":
            st.success("🟢 MongoDB: Connected")
        elif db_mode == "Local DB (Fallback)":
            st.warning("🟡 MongoDB: Disconnected")
        else:
            st.info("💾 Local DB Active")
    with admin_st2:
        if ai_mode == "Groq Llama-3":
            st.success("🟢 AI: Groq Llama-3")
        else:
            st.info("🤖 AI: Local Rules")
    with admin_st3:
        if tracked_button("🧪 Insert Test Data", key="btn_admin_test_data", page="Admin Dashboard", button_name="Insert Test Data"):
            test_id = f"test_{uuid.uuid4().hex[:8]}"
            log_search_query(db, SESSION_ID, f"Admin test query {test_id}")
            log_button_click(db, SESSION_ID, "Admin Dashboard", f"Test Click {test_id}")
            st.success(f"✅ Test data inserted! ID: {test_id}")
            st.rerun()

    st.markdown("---")

    # ── ROW 1: 6 KPI Cards ──────────────────────────────────────────────────
    total_users        = get_total_users(db)
    total_visits       = get_total_visits(db)
    total_searches     = get_total_searches(db)
    total_btn_clicks   = get_total_button_clicks(db)
    total_dropdowns    = get_total_dropdown_selections(db)
    feedback_count     = len(list(db["user_feedback"].find()))
    avg_rating         = get_avg_feedback_rating(db)

    st.markdown("""
    <style>
    .kpi-row { display:flex; gap:1rem; flex-wrap:wrap; margin-bottom:1.5rem; }
    .kpi-card {
        flex:1; min-width:140px;
        background:#ffffff;
        border:1px solid #e2e8f0;
        border-radius:16px;
        padding:1.2rem 1rem;
        text-align:center;
        box-shadow:0 4px 16px rgba(0,0,0,0.04);
        transition:transform .2s;
    }
    .kpi-card:hover { transform:translateY(-4px); border-color:#0ea5e9; }
    .kpi-val  { font-size:2rem; font-weight:700; color:#0284c7; margin:0; }
    .kpi-lbl  { font-size:0.8rem; font-weight:500; color:#64748b; margin:0.2rem 0 0; }
    </style>
    """, unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="kpi-row">
          <div class="kpi-card"><p class="kpi-val">{total_users}</p><p class="kpi-lbl">👥 Total Users</p></div>
          <div class="kpi-card"><p class="kpi-val">{total_visits}</p><p class="kpi-lbl">📄 Page Visits</p></div>
          <div class="kpi-card"><p class="kpi-val">{total_searches}</p><p class="kpi-lbl">🔍 Searches</p></div>
          <div class="kpi-card"><p class="kpi-val">{total_btn_clicks}</p><p class="kpi-lbl">🖱️ Button Clicks</p></div>
          <div class="kpi-card"><p class="kpi-val">{total_dropdowns}</p><p class="kpi-lbl">🔽 Dropdown Picks</p></div>
          <div class="kpi-card"><p class="kpi-val">{feedback_count}</p><p class="kpi-lbl">💬 Feedback ({avg_rating}⭐)</p></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("---")

    # ── PAGE ANALYTICS ──────────────────────────────────────────────────────
    st.subheader("📊 Page Visit Analytics")
    page_analytics = get_page_visit_analytics(db)
    if page_analytics:
        df_pages = pd.DataFrame(page_analytics).set_index("page")
        c1, c2 = st.columns(2)
        with c1:
            st.write("**Visit Counts per Page**")
            st.bar_chart(df_pages["visits"])
        with c2:
            st.write("**Avg Time Spent (seconds)**")
            st.bar_chart(df_pages["avg_time_seconds"])
        st.dataframe(df_pages, use_container_width=True)
    else:
        st.info("No page visit data yet — navigate around the app first.")

    st.markdown("---")

    # ── SEARCH ANALYTICS ────────────────────────────────────────────────────
    st.subheader("🔍 Most Searched Terms")
    top_searches = get_most_searched_terms(db, limit=10)
    if top_searches:
        df_searches = pd.DataFrame(top_searches).set_index("term")
        st.bar_chart(df_searches["count"])
        st.dataframe(df_searches, use_container_width=True)
    else:
        st.info("No search queries recorded yet.")

    st.markdown("---")

    # ── DROPDOWN ANALYTICS ──────────────────────────────────────────────────
    st.subheader("🔽 Dropdown Selection Analytics")
    tab_overall, tab_byfield = st.tabs(["Overall Top Picks", "By Field"])

    with tab_overall:
        top_dropdowns = get_most_selected_dropdown_values(db, limit=10)
        if top_dropdowns:
            df_dropdowns = pd.DataFrame(top_dropdowns).set_index("selection")
            st.bar_chart(df_dropdowns["count"])
            st.dataframe(df_dropdowns, use_container_width=True)
        else:
            st.info("No dropdown data yet.")

    with tab_byfield:
        breakdown = get_dropdown_breakdown_by_field(db)
        if breakdown:
            field_pick = st.selectbox(
                "Select a field to inspect",
                list(breakdown.keys()),
                key="admin_field_pick",
            )
            df_field = pd.DataFrame(breakdown[field_pick]).set_index("value")
            st.bar_chart(df_field["count"])
            st.dataframe(df_field, use_container_width=True)
        else:
            st.info("No dropdown data yet.")

    st.markdown("---")

    # ── BUTTON CLICK BREAKDOWN ───────────────────────────────────────────────
    st.subheader("🖱️ Button Click Breakdown")
    btn_breakdown = get_button_click_breakdown(db, limit=15)
    if btn_breakdown:
        df_btns = pd.DataFrame(btn_breakdown)
        df_btns["label"] = df_btns["page"] + " → " + df_btns["button"]
        df_btns = df_btns.set_index("label")
        st.bar_chart(df_btns["count"])
        st.dataframe(df_btns[["page", "button", "count"]], use_container_width=True)
    else:
        st.info("No button click data yet.")

    st.markdown("---")

    # ── DAILY ACTIVITY ───────────────────────────────────────────────────────
    st.subheader("📅 Daily Activity — Last 7 Days")
    daily_activity = get_daily_activity(db, limit=7)
    if daily_activity:
        df_daily = pd.DataFrame(daily_activity).set_index("date")
        st.line_chart(df_daily[["searches", "clicks", "dropdowns"]])
        st.caption("🔵 Searches   🟠 Button Clicks   🟢 Dropdown Selections")
        st.dataframe(df_daily, use_container_width=True)
    else:
        st.info("No daily activity data yet.")

    st.markdown("---")

    # ── RECENT SESSIONS TABLE ────────────────────────────────────────────────
    st.subheader("👥 Recent User Sessions")
    recent_sessions = get_recent_sessions(db, limit=20)
    if recent_sessions:
        df_sess = pd.DataFrame(recent_sessions)
        st.dataframe(df_sess, use_container_width=True)
    else:
        st.info("No session data yet.")

    st.markdown("---")

    # ── USER FEEDBACK LOG ────────────────────────────────────────────────────
    st.subheader("💬 User Feedback Log")
    feedback_records = list(db["user_feedback"].find())
    if feedback_records:
        df_fb = pd.DataFrame(feedback_records)
        if "_id" in df_fb.columns:
            df_fb = df_fb.drop("_id", axis=1)
        # Star rating distribution
        if "rating" in df_fb.columns:
            rating_dist = df_fb["rating"].value_counts().sort_index()
            fb_c1, fb_c2 = st.columns([1, 2])
            with fb_c1:
                st.metric("⭐ Average Rating", f"{avg_rating} / 5")
                st.bar_chart(rating_dist)
            with fb_c2:
                st.dataframe(df_fb.tail(15), use_container_width=True)
        else:
            st.dataframe(df_fb, use_container_width=True)
    else:
        st.info("No feedback submitted yet.")

    st.markdown("---")

    # ── HEALTH QUERY LOGS ────────────────────────────────────────────────────
    st.subheader("🤖 Health Query Logs (Latest 20)")
    queries = list(db["health_queries"].find())
    if queries:
        df_q = pd.DataFrame(queries)
        if "_id" in df_q.columns:
            df_q = df_q.drop("_id", axis=1)
        st.dataframe(df_q.tail(20), use_container_width=True)
    else:
        st.info("No health queries recorded yet.")

    st.markdown("---")

    # ── USER MANAGEMENT ──────────────────────────────────────────────────────
    st.subheader("👥 Registered Users")
    all_users = list(db["users"].find())
    if all_users:
        users_display = []
        for u in all_users:
            users_display.append({
                "Email": u.get("email", ""),
                "Role": u.get("role", "user").capitalize(),
                "Created": (u.get("created_at") or "")[:19].replace("T", " "),
                "Last Login": (u.get("last_login") or "Never")[:19].replace("T", " ") if u.get("last_login") else "Never",
            })
        df_users = pd.DataFrame(users_display)
        st.dataframe(df_users, use_container_width=True, hide_index=True)
        st.metric("Total Registered Users", len(all_users))
    else:
        st.info("No registered users found.")

# =========================================================
# ⚙️ SETUP GUIDE
# =========================================================
elif option == "Setup Guide":
    track_page_entry("Setup Guide")
    st.header("⚙️ Setup & Configuration Guide")
    st.markdown("Configure your Healthcare AI Dashboard with MongoDB Atlas and Groq AI.")

    # ── MONGODB SETUP ────────────────────────────────────────────────────────
    st.subheader("🗄️ MongoDB Atlas Connection")
    st.markdown("""
**Step 1:** Create a free account at [mongodb.com/atlas](https://www.mongodb.com/atlas)

**Step 2:** Create a free cluster (M0 tier works perfectly)

**Step 3:** In **Database Access**, create a database user with a password

**Step 4:** In **Network Access**, add your IP address (or `0.0.0.0/0` for all IPs)

**Step 5:** Click **Connect** → **Connect your application** → Copy the connection string

**Step 6:** Save it as a Streamlit secret or environment variable under the name `MONGO_URL`. For local testing, rename the `.streamlit/secrets.toml.template` file to `secrets.toml` and paste it there.
    """)

    st.markdown("**Your connection string should look like this:**")
    st.code("mongodb+srv://<username>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority", language="text")

    st.info("💡 Replace `<username>`, `<password>`, and `<cluster>` with your actual MongoDB Atlas credentials. Make sure to URL-encode any special characters in your password.")

    st.markdown("---")

    # ── GROQ API SETUP ───────────────────────────────────────────────────────
    st.subheader("🤖 Groq API Key (AI Chatbot)")
    st.markdown("""
**Step 1:** Create a free account at [console.groq.com](https://console.groq.com)

**Step 2:** Go to **API Keys** → Generate a new key

**Step 3:** Copy the key (starts with `gsk_...`)

**Step 4:** Save it as a Streamlit secret or environment variable under the name `GROQ_KEY`. For local testing, add it to your `.streamlit/secrets.toml` file.
    """)
    st.warning("⚠️ Without a Groq key, the chatbot uses built-in rule-based responses instead of AI.")

    st.markdown("---")

    # ── CONNECTION TEST ──────────────────────────────────────────────────────
    st.subheader("🔌 Connection Status & Testing")

    test_col1, test_col2 = st.columns(2)
    with test_col1:
        st.markdown("**Database Status**")
        if db_mode == "Cloud MongoDB Atlas":
            st.success("🟢 Connected to MongoDB Atlas")
        elif db_mode == "Local DB (Fallback)":
            st.warning("🟡 MongoDB connection failed — using Local Fallback DB")
        else:
            st.info("⚪ No MongoDB URL configured — using Local JSON DB")

        if tracked_button("🔄 Test MongoDB Connection", key="btn_test_mongo_conn", page="Setup Guide", button_name="Test MongoDB Connection"):
            test_url = get_secure_secret("MONGO_URL")
            if test_url and test_url not in ("", "MONGO_URL"):
                try:
                    import certifi
                    test_client = MongoClient(test_url, serverSelectionTimeoutMS=3000, tlsCAFile=certifi.where())
                    info = test_client.server_info()
                    st.success(f"✅ Connected! MongoDB version: {info.get('version', 'unknown')}")
                    test_client.close()
                except Exception as e:
                    st.error(f"❌ Connection failed: {e}")
            else:
                st.warning("No MongoDB URL configured. Please configure the `MONGO_URL` secret or environment variable.")

    with test_col2:
        st.markdown("**AI Status**")
        if ai_mode == "Groq Llama-3":
            st.success("🟢 Groq AI active (Llama-3.1-8b)")
        else:
            st.info("⚪ Using local rule-based AI (no Groq key)")

    st.markdown("---")

    # ── SAMPLE DATA TEST ─────────────────────────────────────────────────────
    st.subheader("🧪 Insert & Verify Sample Data")
    st.markdown("Test that your database is saving data correctly by inserting sample records.")

    if tracked_button("📝 Insert Sample Data & Verify", key="btn_insert_sample_data", page="Setup Guide", button_name="Insert Sample Data"):
        try:
            test_id = f"test_{uuid.uuid4().hex[:8]}"
            log_search_query(db, SESSION_ID, f"Sample test query {test_id}")
            log_button_click(db, SESSION_ID, "Setup Guide", f"Test Click {test_id}")
            log_dropdown_selection(db, SESSION_ID, "Setup Guide", "Test Field", f"Test Value {test_id}")

            # Verify the data was saved
            searches = list(db["search_history"].find())
            found = any(test_id in str(s.get("search_text", "")) for s in searches)

            if found:
                st.success(f"✅ Sample data inserted and verified successfully! (Test ID: `{test_id}`)")
                st.balloons()
            else:
                st.warning("⚠️ Data was inserted but could not be verified immediately. Check your database.")
        except Exception as e:
            st.error(f"❌ Error: {e}")

    st.markdown("---")

    # ── CURRENT CONFIG SUMMARY ───────────────────────────────────────────────
    st.subheader("📊 Current Configuration")
    config_df = pd.DataFrame({
        "Setting": ["Database Mode", "AI Mode", "Session ID", "Local Data File"],
        "Value": [db_mode, ai_mode, SESSION_ID[:12] + "...", "healthcare_db.json"],
        "Status": [
            "✅ Cloud" if db_mode == "Cloud MongoDB Atlas" else "💾 Local",
            "✅ AI" if ai_mode == "Groq Llama-3" else "🤖 Rules",
            "✅ Active",
            "✅ Active" if db_mode != "Cloud MongoDB Atlas" else "💤 Backup",
        ]
    })
    st.dataframe(config_df, use_container_width=True, hide_index=True)

    page_feedback("Setup Guide")

# =========================================================
# 🛠️ MONGODB DEBUG PAGE
# =========================================================
elif option == "MongoDB Debug":
    track_page_entry("MongoDB Debug")
    st.header("🛠️ MongoDB Connectivity Diagnostics")
    st.markdown("Perform low-level testing, password masking, user verification, and active command pings to diagnose Atlas issues.")

    # 1. Check loaded source
    secrets_status = "Not Found"
    loaded_source = "None"
    url_source_val = ""
    
    try:
        if "MONGO_URL" in st.secrets:
            secrets_status = "Found in secrets.toml"
            loaded_source = "secrets.toml"
            url_source_val = st.secrets["MONGO_URL"]
    except Exception:
        pass
        
    if secrets_status == "Not Found":
        env_val = os.environ.get("MONGO_URL", "")
        if env_val:
            secrets_status = "Found in Environment Variables"
            loaded_source = "Environment Variables"
            url_source_val = env_val
            
    # 2. Extract & Mask details
    masked_url = "Not Configured"
    username_found = "None Detected"
    
    if url_source_val:
        # Mask the URL
        try:
            if "://" in url_source_val:
                scheme, rest = url_source_val.split("://", 1)
                if "@" in rest:
                     credentials, server = rest.split("@", 1)
                     if ":" in credentials:
                         user, pwd = credentials.split(":", 1)
                         masked_url = f"{scheme}://{user}:********@{server}"
                         username_found = user
                     else:
                         masked_url = f"{scheme}://{credentials}@{server}"
                         username_found = credentials
                else:
                     masked_url = url_source_val
            else:
                masked_url = url_source_val
        except Exception as e:
            masked_url = f"Failed to parse URL for masking: {e}"

    # Display connection details
    st.subheader("📋 Connection Configuration Info")
    info_col1, info_col2 = st.columns(2)
    with info_col1:
        st.markdown(f"**Configuration Source:** `{loaded_source}`")
        st.markdown(f"**Username Extracted:** `{username_found}`")
    with info_col2:
        st.markdown(f"**Masked Connection URL:**")
        st.code(masked_url, language="text")

    st.markdown("---")

    # 3. Live connection testing & pinging
    st.subheader("⚡ Live Connection Ping & Operations Test")
    st.markdown("Click below to establish a direct connection to MongoDB and run an admin `ping` command.")

    if st.button("🔌 Run Active Connection Diagnostics", key="btn_run_mongo_diagnostics"):
        if not url_source_val or url_source_val == "MONGO_URL":
            st.error("❌ Cannot run ping test: No MONGO_URL is configured.")
        elif "<username>" in url_source_val or "your_actual" in url_source_val:
            st.warning("⚠️ MONGO_URL is still configured with placeholder values. Please update `.streamlit/secrets.toml` first.")
        else:
            with st.spinner("Connecting to MongoDB and pinging server..."):
                try:
                    import certifi
                    # Short timeouts to prevent blocking UI
                    test_client = MongoClient(
                        url_source_val,
                        serverSelectionTimeoutMS=4000,
                        connectTimeoutMS=4000,
                        tlsCAFile=certifi.where()
                    )
                    
                    # 1. Run low-level admin ping command
                    ping_res = test_client.admin.command("ping")
                    st.success("🟢 admin.command('ping') succeeded! Network connection to MongoDB cluster is open.")
                    
                    # 2. Get server info
                    server_info = test_client.server_info()
                    st.json(server_info)
                    
                    # 3. Active read/write test using db_connection's helper
                    st.markdown("### 🧪 Performing Active Read/Write Test...")
                    test_db = test_client["healthcare_db"]
                    rw_ok, rw_msg = test_active_mongodb(test_db)
                    if rw_ok:
                        st.success(f"✅ Active Write-Read-Delete Test: {rw_msg}")
                    else:
                        st.error(f"❌ Active Write-Read-Delete Test Failed: {rw_msg}")
                        
                    test_client.close()
                except Exception as exc:
                    st.error("❌ MongoDB Diagnostics Failed!")
                    
                    # Show the exact authentication failure details
                    st.subheader("🔍 Exact Authentication / Connection Failure Details")
                    
                    import traceback
                    err_tb = traceback.format_exc()
                    st.code(err_tb, language="python")
                    
                    err_msg = str(exc)
                    st.markdown("### 💡 Recommended Solutions:")
                    if "Authentication failed" in err_msg or "authSource" in err_msg or "bad auth" in err_msg:
                        st.markdown(
                            "1. **Incorrect Credentials:** Check that the username and password in your connection string match a user configured in MongoDB Atlas (Database Access tab).\n"
                            "2. **Special Characters in Password:** If your password contains special characters (like `@`, :, `/`, `+`, etc.), they **MUST** be URL-encoded. For example, `@` becomes `%40`, `+` becomes `%2B`. Try changing the database user password to an alphanumeric one (letters and numbers only) to avoid character encoding issues."
                        )
                    elif "timeout" in err_msg.lower() or "ServerSelectionTimeoutError" in err_tb:
                        st.markdown(
                            "1. **IP Whitelist Missing:** The connection timed out. Go to the MongoDB Atlas dashboard, navigate to **Network Access**, and ensure your current IP address is whitelisted. To test, you can whitelist `0.0.0.0/0` (allows all IP addresses).\n"
                            "2. **Network/Firewall Block:** Check if your local internet or firewall is blocking ports `27015` or `27017` which MongoDB Atlas uses."
                        )
                    else:
                        st.markdown(
                            "1. Double check the cluster name in the connection string.\n"
                            "2. Verify that your connection string prefix is `mongodb+srv://`.\n"
                            "3. Verify that you have python package `certifi` installed properly."
                        )

    page_feedback("MongoDB Debug")
