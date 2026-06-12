"""
Authentication Module — Healthcare AI Dashboard
auth.py

Provides:
  - Password hashing / verification (bcrypt)
  - Email & password-strength validation
  - User registration, login, password reset
  - Admin account seeding
  - Streamlit UI pages for Login / Register / Forgot Password
  - Session helpers: check_authentication, logout

MongoDB `users` collection schema:
  {
    "email": "user@example.com",
    "password_hash": "$2b$12$...",
    "role": "user" | "admin",
    "security_question": "What is your pet's name?",
    "security_answer_hash": "$2b$12$...",
    "created_at": "ISO-8601",
    "last_login": "ISO-8601"
  }
"""

import re
import logging
from datetime import datetime, timezone

import bcrypt
import streamlit as st

logger = logging.getLogger("healthcare.auth")

# ═══════════════════════════════════════════════════════════════════════════════
# PASSWORD HASHING
# ═══════════════════════════════════════════════════════════════════════════════

def hash_password(password: str) -> str:
    """Hash a password using bcrypt with a random salt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception as exc:
        logger.error("verify_password error: %s", exc)
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════

def validate_email(email: str) -> tuple[bool, str]:
    """Validate email format. Returns (is_valid, error_message)."""
    if not email or not email.strip():
        return False, "Email is required."
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    if not re.match(pattern, email.strip()):
        return False, "Please enter a valid email address."
    return True, ""


def validate_password_strength(password: str) -> tuple[bool, str]:
    """
    Enforce password policy:
      - At least 8 characters
      - At least 1 uppercase letter
      - At least 1 lowercase letter
      - At least 1 digit
      - At least 1 special character
    Returns (is_valid, error_message).
    """
    if not password:
        return False, "Password is required."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit."
    if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>\/?]", password):
        return False, "Password must contain at least one special character (!@#$%^&* etc.)."
    return True, ""


# ═══════════════════════════════════════════════════════════════════════════════
# SECURITY QUESTIONS
# ═══════════════════════════════════════════════════════════════════════════════

SECURITY_QUESTIONS = [
    "What is your pet's name?",
    "What city were you born in?",
    "What is your mother's maiden name?",
    "What was the name of your first school?",
    "What is your favorite book?",
]


# ═══════════════════════════════════════════════════════════════════════════════
# USER CRUD
# ═══════════════════════════════════════════════════════════════════════════════

def register_user(
    db,
    email: str,
    password: str,
    confirm_password: str,
    security_question: str,
    security_answer: str,
) -> tuple[bool, str]:
    """
    Register a new user.
    Returns (success, message).
    """
    email = email.strip().lower()

    # Validate email
    valid, msg = validate_email(email)
    if not valid:
        return False, msg

    # Validate password strength
    valid, msg = validate_password_strength(password)
    if not valid:
        return False, msg

    # Confirm passwords match
    if password != confirm_password:
        return False, "Passwords do not match."

    # Validate security answer
    if not security_answer or not security_answer.strip():
        return False, "Security answer is required."

    # Check duplicate email
    try:
        existing = db["users"].find_one({"email": email})
        if existing:
            return False, "An account with this email already exists."
    except Exception as exc:
        logger.error("register_user duplicate check error: %s", exc)
        return False, "Database error. Please try again."

    # Insert user
    try:
        db["users"].insert_one({
            "email": email,
            "password_hash": hash_password(password),
            "role": "user",
            "security_question": security_question,
            "security_answer_hash": hash_password(security_answer.strip().lower()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "last_login": None,
        })
        logger.info("User registered: %s", email)
        return True, "Account created successfully! You can now log in."
    except Exception as exc:
        logger.error("register_user insert error: %s", exc)
        return False, "Registration failed. Please try again."


def authenticate_user(db, email: str, password: str) -> tuple[bool, str, dict | None]:
    """
    Authenticate a user by email + password.
    Returns (success, message, user_doc_or_None).
    """
    email = email.strip().lower()

    if not email or not password:
        return False, "Email and password are required.", None

    try:
        user = db["users"].find_one({"email": email})
        if not user:
            return False, "Invalid email or password.", None

        if not verify_password(password, user.get("password_hash", "")):
            return False, "Invalid email or password.", None

        # Update last_login
        try:
            db["users"].update_one(
                {"email": email},
                {"$set": {"last_login": datetime.now(timezone.utc).isoformat()}},
            )
        except Exception:
            pass  # Non-critical

        logger.info("User authenticated: %s (role=%s)", email, user.get("role"))
        return True, "Login successful!", user

    except Exception as exc:
        logger.error("authenticate_user error: %s", exc)
        return False, "Authentication error. Please try again.", None


def reset_password(
    db, email: str, security_answer: str, new_password: str, confirm_password: str
) -> tuple[bool, str]:
    """
    Reset a user's password after verifying their security answer.
    Returns (success, message).
    """
    email = email.strip().lower()

    if not email:
        return False, "Email is required."

    # Validate new password
    valid, msg = validate_password_strength(new_password)
    if not valid:
        return False, msg

    if new_password != confirm_password:
        return False, "New passwords do not match."

    try:
        user = db["users"].find_one({"email": email})
        if not user:
            return False, "No account found with this email."

        # Verify security answer
        stored_hash = user.get("security_answer_hash", "")
        if not verify_password(security_answer.strip().lower(), stored_hash):
            return False, "Incorrect security answer."

        # Update password
        db["users"].update_one(
            {"email": email},
            {"$set": {"password_hash": hash_password(new_password)}},
        )
        logger.info("Password reset for: %s", email)
        return True, "Password reset successfully! You can now log in with your new password."

    except Exception as exc:
        logger.error("reset_password error: %s", exc)
        return False, "Password reset failed. Please try again."


def get_security_question(db, email: str) -> str | None:
    """Get the security question for a given email. Returns None if not found."""
    email = email.strip().lower()
    try:
        user = db["users"].find_one({"email": email})
        if user:
            return user.get("security_question")
    except Exception as exc:
        logger.error("get_security_question error: %s", exc)
    return None


def get_user_role(db, email: str) -> str:
    """Returns 'admin' or 'user'. Defaults to 'user'."""
    try:
        user = db["users"].find_one({"email": email.strip().lower()})
        if user:
            return user.get("role", "user")
    except Exception as exc:
        logger.error("get_user_role error: %s", exc)
    return "user"


def create_default_admin(db):
    """Seed a default admin account if configured in secrets and no admin exists."""
    try:
        # Check if any admin already exists
        all_users = list(db["users"].find())
        admin_exists = any(u.get("role") == "admin" for u in all_users)
        if admin_exists:
            return

        import os
        # Try to retrieve admin details from st.secrets or environment
        admin_email = ""
        try:
            if "ADMIN_EMAIL" in st.secrets:
                admin_email = st.secrets["ADMIN_EMAIL"]
        except Exception:
            pass
        if not admin_email:
            admin_email = os.environ.get("ADMIN_EMAIL", "admin@healthcare.ai")

        admin_password = ""
        try:
            if "ADMIN_PASSWORD" in st.secrets:
                admin_password = st.secrets["ADMIN_PASSWORD"]
        except Exception:
            pass
        if not admin_password:
            admin_password = os.environ.get("ADMIN_PASSWORD", "")

        admin_sec_answer = ""
        try:
            if "ADMIN_SECURITY_ANSWER" in st.secrets:
                admin_sec_answer = st.secrets["ADMIN_SECURITY_ANSWER"]
        except Exception:
            pass
        if not admin_sec_answer:
            admin_sec_answer = os.environ.get("ADMIN_SECURITY_ANSWER", "")

        if not admin_password:
            logger.warning("Admin seeding skipped: ADMIN_PASSWORD is not set in secrets or environment variables.")
            return

        db["users"].insert_one({
            "email": admin_email.strip().lower(),
            "password_hash": hash_password(admin_password),
            "role": "admin",
            "security_question": "What is your pet's name?",
            "security_answer_hash": hash_password(admin_sec_answer.strip().lower() if admin_sec_answer else "admin"),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "last_login": None,
        })
        logger.info("Default admin account created: %s", admin_email)
    except Exception as exc:
        logger.error("create_default_admin error: %s", exc)


# ═══════════════════════════════════════════════════════════════════════════════
# SESSION HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def check_authentication() -> bool:
    """Returns True if the user is currently authenticated."""
    return st.session_state.get("authenticated", False)


def logout():
    """Clear all auth-related session state keys."""
    keys_to_clear = [
        "authenticated", "user_email", "user_role",
        "auth_tab",
    ]
    for key in keys_to_clear:
        if key in st.session_state:
            del st.session_state[key]


# ═══════════════════════════════════════════════════════════════════════════════
# STREAMLIT AUTH UI — CUSTOM STYLED
# ═══════════════════════════════════════════════════════════════════════════════

_AUTH_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');

/* Auth page background */
.auth-container {
    max-width: 480px;
    margin: 0 auto;
    padding: 2.5rem 2rem;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 20px;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.06);
}

.auth-header {
    text-align: center;
    margin-bottom: 1.5rem;
}

.auth-header h2 {
    font-family: 'Outfit', sans-serif !important;
    font-weight: 700 !important;
    background: linear-gradient(135deg, #0284c7, #0d9488);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 1.8rem !important;
    margin: 0 !important;
    border-bottom: none !important;
    padding-bottom: 0 !important;
}

.auth-subtitle {
    color: #64748b;
    font-size: 0.95rem;
    margin-top: 0.3rem;
    font-family: 'Outfit', sans-serif;
}

.auth-logo {
    font-size: 3rem;
    text-align: center;
    margin-bottom: 0.5rem;
}

.password-rules {
    font-size: 0.78rem;
    color: #94a3b8;
    line-height: 1.6;
    margin-top: 0.3rem;
    padding: 0.6rem;
    background: #f8fafc;
    border-radius: 8px;
    border: 1px solid #e2e8f0;
}

.auth-footer {
    text-align: center;
    margin-top: 1.5rem;
    color: #64748b;
    font-size: 0.85rem;
}

/* Override tab styling inside auth area */
.stTabs [data-baseweb="tab-list"] {
    gap: 0;
    justify-content: center;
    background: #f1f5f9;
    border-radius: 12px;
    padding: 4px;
}

.stTabs [data-baseweb="tab"] {
    border-radius: 10px;
    font-family: 'Outfit', sans-serif !important;
    font-weight: 600;
    padding: 0.5rem 1.5rem;
    color: #64748b;
}

.stTabs [aria-selected="true"] {
    background: #ffffff !important;
    color: #0284c7 !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.06);
}
</style>
"""


def render_auth_page(db):
    """
    Render the full authentication page with Login / Register / Forgot Password tabs.
    This is shown when the user is NOT authenticated.
    """
    st.markdown(_AUTH_CSS, unsafe_allow_html=True)

    # Center the auth card
    col_left, col_center, col_right = st.columns([1, 2, 1])

    with col_center:
        st.markdown("""
        <div class="auth-header">
            <div class="auth-logo">🧬</div>
            <h2>Smart Healthcare AI</h2>
            <p class="auth-subtitle">Sign in to access your health dashboard</p>
        </div>
        """, unsafe_allow_html=True)

        tab_login, tab_register, tab_forgot = st.tabs(["🔐 Login", "📝 Register", "🔑 Forgot Password"])

        with tab_login:
            _render_login_form(db)

        with tab_register:
            _render_register_form(db)

        with tab_forgot:
            _render_forgot_password_form(db)

        st.markdown("""
        <div class="auth-footer">
            🔒 Secured with industry-standard bcrypt encryption
        </div>
        """, unsafe_allow_html=True)


def _render_login_form(db):
    """Login form UI."""
    with st.form("login_form", clear_on_submit=False):
        email = st.text_input(
            "📧 Email",
            placeholder="you@example.com",
            key="login_email",
        )
        password = st.text_input(
            "🔑 Password",
            type="password",
            placeholder="Enter your password",
            key="login_password",
        )
        submitted = st.form_submit_button("Sign In", use_container_width=True)

    if submitted:
        success, message, user = authenticate_user(db, email, password)
        if success:
            st.session_state.authenticated = True
            st.session_state.user_email = user["email"]
            st.session_state.user_role = user.get("role", "user")
            st.success(f"✅ {message}")
            st.rerun()
        else:
            st.error(f"❌ {message}")


def _render_register_form(db):
    """Registration form UI."""
    with st.form("register_form", clear_on_submit=True):
        email = st.text_input(
            "📧 Email",
            placeholder="you@example.com",
            key="reg_email",
        )
        col1, col2 = st.columns(2)
        with col1:
            password = st.text_input(
                "🔑 Password",
                type="password",
                placeholder="Create password",
                key="reg_password",
            )
        with col2:
            confirm = st.text_input(
                "🔑 Confirm Password",
                type="password",
                placeholder="Confirm password",
                key="reg_confirm",
            )

        st.markdown("""
        <div class="password-rules">
            <strong>Password requirements:</strong><br>
            ✦ At least 8 characters &nbsp;
            ✦ 1 uppercase letter &nbsp;
            ✦ 1 lowercase letter<br>
            ✦ 1 digit &nbsp;
            ✦ 1 special character (!@#$%^&*)
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")
        sec_question = st.selectbox(
            "🛡️ Security Question",
            SECURITY_QUESTIONS,
            key="reg_sec_q",
        )
        sec_answer = st.text_input(
            "🛡️ Your Answer",
            placeholder="Answer to your security question",
            key="reg_sec_a",
        )

        submitted = st.form_submit_button("Create Account", use_container_width=True)

    if submitted:
        success, message = register_user(
            db, email, password, confirm, sec_question, sec_answer
        )
        if success:
            st.success(f"✅ {message}")
            st.balloons()
        else:
            st.error(f"❌ {message}")


def _render_forgot_password_form(db):
    """Forgot password form UI — two-step process."""

    # Step 1: Enter email to fetch security question
    email = st.text_input(
        "📧 Enter your registered email",
        placeholder="you@example.com",
        key="forgot_email",
    )

    if st.button("Find Account", key="btn_find_account", use_container_width=True):
        if email and email.strip():
            question = get_security_question(db, email)
            if question:
                st.session_state._forgot_question = question
                st.session_state._forgot_email = email.strip().lower()
                st.rerun()
            else:
                st.error("❌ No account found with this email.")
        else:
            st.warning("Please enter your email address.")

    # Step 2: If we have the security question, show reset form
    if st.session_state.get("_forgot_question"):
        st.markdown("---")
        st.info(f"🛡️ **Security Question:** {st.session_state._forgot_question}")

        with st.form("reset_form", clear_on_submit=True):
            sec_answer = st.text_input(
                "Your Answer",
                placeholder="Answer the security question",
                key="reset_sec_a",
            )
            col1, col2 = st.columns(2)
            with col1:
                new_password = st.text_input(
                    "🔑 New Password",
                    type="password",
                    placeholder="New password",
                    key="reset_new_pw",
                )
            with col2:
                confirm_password = st.text_input(
                    "🔑 Confirm Password",
                    type="password",
                    placeholder="Confirm new password",
                    key="reset_confirm_pw",
                )
            submitted = st.form_submit_button("Reset Password", use_container_width=True)

        if submitted:
            success, message = reset_password(
                db,
                st.session_state._forgot_email,
                sec_answer,
                new_password,
                confirm_password,
            )
            if success:
                st.success(f"✅ {message}")
                # Clean up forgot state
                for k in ("_forgot_question", "_forgot_email"):
                    if k in st.session_state:
                        del st.session_state[k]
            else:
                st.error(f"❌ {message}")
