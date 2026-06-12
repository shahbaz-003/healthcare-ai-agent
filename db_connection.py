"""
MongoDB Atlas Connection & Analytics Module
Healthcare AI Dashboard — db_connection.py

Collections:
  - user_sessions       : One doc per session; tracks pages visited & time spent
  - search_history      : Every chatbot/search query
  - dropdown_selections : Every selectbox change (page, field, value, timestamp)
  - text_inputs         : Every text/textarea entry
  - button_clicks       : Every button press
  - diet_plans          : Diet plan views / goal selections
  - health_queries      : Full AI Q&A pairs
  - user_feedback       : User ratings & comments

Schemas (all collections include session_id + timestamp):
  user_sessions      : {session_id, start_time, last_active, time_spent{}, pages_visited{}}
  search_history     : {session_id, search_text, timestamp}
  dropdown_selections: {session_id, page_name, field_name, value, timestamp}
  text_inputs        : {session_id, page_name, field_name, value, timestamp}
  button_clicks      : {session_id, page_name, button_name, timestamp}
  diet_plans         : {session_id, goal, plan_details, timestamp}
  health_queries     : {session_id, query_text, response_text, ai_type, timestamp}
  user_feedback      : {session_id, page_name, feedback_text, rating, timestamp}
"""

import os
import logging
import json
import uuid
import certifi
from datetime import datetime, timezone
from pymongo import MongoClient, ASCENDING, DESCENDING

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s"
)
logger = logging.getLogger("healthcare.db")


# ── Local MongoDB Fallback System ─────────────────────────────────────────────
class LocalMongoCollection:
    def __init__(self, db_file, collection_name):
        self.db_file = db_file
        self.collection_name = collection_name

    def _read_data(self):
        if not os.path.exists(self.db_file):
            return []
        try:
            with open(self.db_file, "r") as f:
                data = json.load(f)
                return data.get(self.collection_name, [])
        except Exception as exc:
            logger.error("LocalMongoCollection read error for %s: %s", self.collection_name, exc, exc_info=True)
            return []

    def _write_data(self, data):
        all_data = {}
        if os.path.exists(self.db_file):
            try:
                with open(self.db_file, "r") as f:
                    all_data = json.load(f)
            except Exception as exc:
                logger.error("LocalMongoCollection load error during write for %s: %s", self.collection_name, exc)
        all_data[self.collection_name] = data
        try:
            with open(self.db_file, "w") as f:
                json.dump(all_data, f, indent=4, default=str)
        except Exception as exc:
            logger.error("LocalMongoCollection write error for %s: %s", self.collection_name, exc, exc_info=True)

    def find(self, query=None):
        data = self._read_data()
        if not query:
            return data
        return [item for item in data if all(item.get(k) == v for k, v in query.items())]

    def find_one(self, query=None):
        data = self._read_data()
        if not data:
            return None
        if query:
            for item in data:
                match = all(item.get(k) == v for k, v in query.items())
                if match:
                    return item
            return None  # Corrected fallback bug (previously returned data[0] if query had no matches)
        return data[0] if data else None

    def insert_one(self, document):
        doc = dict(document)
        if "_id" not in doc:
            doc["_id"] = str(uuid.uuid4())
        data = self._read_data()
        data.append(doc)
        self._write_data(data)
        return doc

    def count_documents(self, query=None):
        data = self._read_data()
        if not query:
            return len(data)
        return len([item for item in data if all(item.get(k) == v for k, v in query.items())])

    def update_one(self, filter_query, update, upsert=False):
        """Support $set and $inc operators for local JSON fallback."""
        data = self._read_data()
        target = None
        for item in data:
            if all(item.get(k) == v for k, v in filter_query.items()):
                target = item
                break

        if target is None and upsert:
            target = dict(filter_query)
            target["_id"] = str(uuid.uuid4())
            data.append(target)

        if target is None:
            return

        # Handle $set operator
        if "$set" in update:
            for k, v in update["$set"].items():
                target[k] = v

        # Handle $inc operator (supports dot notation for nested fields)
        if "$inc" in update:
            for k, v in update["$inc"].items():
                if "." in k:
                    parts = k.split(".", 1)
                    target.setdefault(parts[0], {})
                    target[parts[0]][parts[1]] = target[parts[0]].get(parts[1], 0) + v
                else:
                    target[k] = target.get(k, 0) + v

        # Handle direct field updates (no $ operator)
        for k, v in update.items():
            if not k.startswith("$"):
                target[k] = v

        self._write_data(data)

    def delete_one(self, filter_query):
        """Delete the first document matching the query."""
        data = self._read_data()
        for i, item in enumerate(data):
            if all(item.get(k) == v for k, v in filter_query.items()):
                data.pop(i)
                self._write_data(data)
                return True
        return False

    def delete_many(self, filter_query):
        """Delete all documents matching the query."""
        data = self._read_data()
        if not filter_query:
            count = len(data)
            self._write_data([])
            return count
        remaining = [item for item in data if not all(item.get(k) == v for k, v in filter_query.items())]
        removed = len(data) - len(remaining)
        self._write_data(remaining)
        return removed

    def create_index(self, *args, **kwargs):
        """Dummy index creator for compatibility with pymongo Collection API."""
        pass


class LocalMongoDB:
    def __init__(self, db_file="healthcare_db.json"):
        self.db_file = db_file

    def __getitem__(self, name):
        return LocalMongoCollection(self.db_file, name)


# ═══════════════════════════════════════════════════════════════════════════════
# CONNECTION
# ═══════════════════════════════════════════════════════════════════════════════

def get_db(mongo_url=None):
    """
    Connect to MongoDB Atlas.
    Returns (db_object, mode_string, error_exception_or_none).
    Falls back to LocalMongoDB if connection fails.
    """
    if not mongo_url:
        try:
            import streamlit as st
            if "MONGO_URL" in st.secrets:
                mongo_url = st.secrets["MONGO_URL"]
        except Exception:
            pass

    if not mongo_url:
        mongo_url = os.environ.get("MONGO_URL", "")

    # Check for placeholder values
    if mongo_url:
        mongo_url_str = str(mongo_url).strip()
        if not mongo_url_str or mongo_url_str == "MONGO_URL":
            return LocalMongoDB(), "Local DB", None
        if "<username>" in mongo_url_str or "<password>" in mongo_url_str or "<cluster>" in mongo_url_str or "your_actual" in mongo_url_str:
            exc = ValueError("MongoDB Atlas URL contains placeholder values (<username>, <password>, or <cluster>). Please configure real credentials.")
            logger.warning("MongoDB Atlas connection skipped: URL contains placeholders.")
            return LocalMongoDB(), "Local DB (Unconfigured)", exc

    if mongo_url and mongo_url not in ("", "MONGO_URL"):
        try:
            logger.info("Attempting MongoDB Atlas connection (TLS=True, timeout=10000ms, certifi=%s)...", certifi.where())
            client = MongoClient(
                mongo_url,
                tls=True,
                tlsCAFile=certifi.where(),
                serverSelectionTimeoutMS=10000,
                connectTimeoutMS=10000
            )
            logger.info("Verifying connection to MongoDB Atlas by calling server_info()...")
            client.server_info()          # Raises if unreachable / TLS handshake fails
            db = client["healthcare_db"]
            create_indexes(db)
            logger.info("Connected to MongoDB Atlas successfully.")
            return db, "Cloud MongoDB Atlas", None
        except Exception as exc:
            logger.error("MongoDB connection diagnostic error during client initialization/verification: %s", exc, exc_info=True)
            logger.error("MongoDB Atlas connection failed — using Local DB fallback.")
            return LocalMongoDB(), "Local DB (Fallback)", exc

    return LocalMongoDB(), "Local DB", None


def test_active_mongodb(db):
    """
    Performs an active database write, read, and delete check.
    Returns (success_bool, message_str).
    """
    try:
        test_id = f"startup_test_{uuid.uuid4().hex[:8]}"
        col = db["startup_tests"]
        
        # 1. Write Check
        col.insert_one({
            "test_id": test_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": "Startup connection verify test"
        })
        
        # 2. Read Check
        found = col.find_one({"test_id": test_id})
        if not found or found.get("test_id") != test_id:
            return False, "Database read check failed: written test record not found."
            
        # 3. Delete Check
        if hasattr(col, "delete_one"):
            col.delete_one({"test_id": test_id})
            
        return True, "MongoDB active write, read, and delete test passed successfully."
    except Exception as exc:
        return False, f"MongoDB active test failed: {exc}"



# ═══════════════════════════════════════════════════════════════════════════════
# INDEXES
# ═══════════════════════════════════════════════════════════════════════════════

def create_indexes(db):
    """Create all indexes for fast retrieval. Safe to call repeatedly."""
    try:
        # user_sessions — unique per session_id
        db["user_sessions"].create_index(
            [("session_id", ASCENDING)], unique=True, name="idx_sessions_sid"
        )
        db["user_sessions"].create_index(
            [("last_active", DESCENDING)], name="idx_sessions_active"
        )

        # search_history
        db["search_history"].create_index(
            [("session_id", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_search_sid_ts"
        )
        db["search_history"].create_index(
            [("search_text", ASCENDING)], name="idx_search_text"
        )

        # dropdown_selections
        db["dropdown_selections"].create_index(
            [("session_id", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_dropdown_sid_ts"
        )
        db["dropdown_selections"].create_index(
            [("field_name", ASCENDING), ("value", ASCENDING)],
            name="idx_dropdown_field_val"
        )

        # text_inputs
        db["text_inputs"].create_index(
            [("session_id", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_textinput_sid_ts"
        )

        # button_clicks
        db["button_clicks"].create_index(
            [("session_id", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_btnclick_sid_ts"
        )
        db["button_clicks"].create_index(
            [("button_name", ASCENDING)], name="idx_btnclick_name"
        )

        # diet_plans
        db["diet_plans"].create_index(
            [("session_id", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_diet_sid_ts"
        )
        db["diet_plans"].create_index(
            [("goal", ASCENDING)], name="idx_diet_goal"
        )

        # health_queries
        db["health_queries"].create_index(
            [("session_id", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_hquery_sid_ts"
        )
        db["health_queries"].create_index(
            [("ai_type", ASCENDING)], name="idx_hquery_ai_type"
        )

        # user_feedback
        db["user_feedback"].create_index(
            [("session_id", ASCENDING), ("timestamp", DESCENDING)],
            name="idx_feedback_sid_ts"
        )
        db["user_feedback"].create_index(
            [("page_name", ASCENDING), ("rating", DESCENDING)],
            name="idx_feedback_page_rating"
        )

        # users (authentication)
        db["users"].create_index(
            [("email", ASCENDING)], unique=True, name="idx_users_email"
        )

        # user_email indexes on data collections for auth-scoped queries
        for col_name in ("chat_history", "fitness", "reminders", "goals", "medical_history"):
            db[col_name].create_index(
                [("user_email", ASCENDING)], name=f"idx_{col_name}_user_email"
            )

        logger.info("All MongoDB indexes verified/created.")
    except Exception as exc:
        logger.error("Error creating MongoDB indexes: %s", exc, exc_info=True)


# ═══════════════════════════════════════════════════════════════════════════════
# WRITE HELPERS  (all silently swallow errors so the UI never crashes)
# ═══════════════════════════════════════════════════════════════════════════════

def log_session_start(db, session_id):
    """Insert a new session doc if it doesn't already exist."""
    try:
        existing = None
        if hasattr(db["user_sessions"], "find_one"):
            existing = db["user_sessions"].find_one({"session_id": session_id})
        else:
            for s in db["user_sessions"].find():
                if s.get("session_id") == session_id:
                    existing = s
                    break

        if not existing:
            db["user_sessions"].insert_one({
                "session_id": session_id,
                "start_time": datetime.now(timezone.utc).isoformat(),
                "last_active": datetime.now(timezone.utc).isoformat(),
                "time_spent": {},       # page_name -> cumulative seconds
                "pages_visited": {}     # page_name -> visit count
            })
            logger.info("New session started: %s", session_id)
    except Exception as exc:
        logger.error("log_session_start error: %s", exc, exc_info=True)


def log_page_time(db, session_id, page_name, duration_seconds):
    """Increment time_spent and pages_visited for the given page."""
    try:
        if hasattr(db["user_sessions"], "update_one"):
            db["user_sessions"].update_one(
                {"session_id": session_id},
                {
                    "$inc": {
                        f"time_spent.{page_name}": duration_seconds,
                        f"pages_visited.{page_name}": 1,
                    },
                    "$set": {"last_active": datetime.now(timezone.utc).isoformat()},
                },
                upsert=True,
            )
        else:
            # Local JSON fallback path
            data = list(db["user_sessions"].find())
            target = next((s for s in data if s.get("session_id") == session_id), None)
            if not target:
                target = {
                    "session_id": session_id,
                    "start_time": datetime.now(timezone.utc).isoformat(),
                    "last_active": datetime.now(timezone.utc).isoformat(),
                    "time_spent": {},
                    "pages_visited": {},
                }
                data.append(target)

            target.setdefault("time_spent", {})[page_name] = (
                target["time_spent"].get(page_name, 0.0) + duration_seconds
            )
            target.setdefault("pages_visited", {})[page_name] = (
                target["pages_visited"].get(page_name, 0) + 1
            )
            target["last_active"] = datetime.now(timezone.utc).isoformat()
            db["user_sessions"]._write_data(data)

        logger.info("Page time logged: %s → %.1fs on %s", session_id, duration_seconds, page_name)
    except Exception as exc:
        logger.error("log_page_time error: %s", exc, exc_info=True)


def log_dropdown_selection(db, session_id, page_name, field_name, value):
    """Record a dropdown (selectbox) change."""
    try:
        db["dropdown_selections"].insert_one({
            "session_id": session_id,
            "page_name": page_name,
            "field_name": field_name,
            "value": str(value),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("Dropdown: %s → %s = %s", page_name, field_name, value)
    except Exception as exc:
        logger.error("log_dropdown_selection error: %s", exc, exc_info=True)


def log_text_input(db, session_id, page_name, field_name, value):
    """Record a non-empty text input or textarea value."""
    try:
        if not value or not str(value).strip():
            return
        # Never log credentials
        lower_field = field_name.lower()
        if any(kw in lower_field for kw in ("password", "key", "mongo", "secret", "token")):
            return
        db["text_inputs"].insert_one({
            "session_id": session_id,
            "page_name": page_name,
            "field_name": field_name,
            "value": str(value).strip(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("Text input: %s → %s", page_name, field_name)
    except Exception as exc:
        logger.error("log_text_input error: %s", exc, exc_info=True)


def log_button_click(db, session_id, page_name, button_name):
    """Record a button click event."""
    try:
        db["button_clicks"].insert_one({
            "session_id": session_id,
            "page_name": page_name,
            "button_name": button_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("Button click: %s → %s", page_name, button_name)
    except Exception as exc:
        logger.error("log_button_click error: %s", exc, exc_info=True)


def log_search_query(db, session_id, search_text):
    """Record a search / chat query."""
    try:
        if not search_text or not str(search_text).strip():
            return
        db["search_history"].insert_one({
            "session_id": session_id,
            "search_text": str(search_text).strip(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("Search query logged: %.60s", search_text)
    except Exception as exc:
        logger.error("log_search_query error: %s", exc, exc_info=True)


def log_diet_plan(db, session_id, goal, plan):
    """Record a diet plan view."""
    try:
        db["diet_plans"].insert_one({
            "session_id": session_id,
            "goal": goal,
            "plan_details": plan if isinstance(plan, str) else str(plan),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("Diet plan logged: goal=%s", goal)
    except Exception as exc:
        logger.error("log_diet_plan error: %s", exc, exc_info=True)


def log_health_query(db, session_id, query, response, ai_type):
    """Record a full AI healthcare Q&A pair."""
    try:
        db["health_queries"].insert_one({
            "session_id": session_id,
            "query_text": query,
            "response_text": response,
            "ai_type": ai_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("Health query logged (%s)", ai_type)
    except Exception as exc:
        logger.error("log_health_query error: %s", exc, exc_info=True)


def log_feedback(db, session_id, page_name, feedback_text, rating):
    """Record user feedback with star rating."""
    try:
        db["user_feedback"].insert_one({
            "session_id": session_id,
            "page_name": page_name,
            "feedback_text": str(feedback_text).strip(),
            "rating": int(rating),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("Feedback logged: %s — rating %s", page_name, rating)
    except Exception as exc:
        logger.error("log_feedback error: %s", exc, exc_info=True)


# ═══════════════════════════════════════════════════════════════════════════════
# READ / ANALYTICS HELPERS
# All functions return safe defaults (0 / [] / {}) on any error.
# ═══════════════════════════════════════════════════════════════════════════════

def get_total_users(db):
    """Total unique sessions ever started."""
    try:
        return len(list(db["user_sessions"].find()))
    except Exception:
        return 0


def get_total_visits(db):
    """Sum of all page visit counts across every session."""
    try:
        total = 0
        for s in db["user_sessions"].find():
            pv = s.get("pages_visited", {})
            if isinstance(pv, dict):
                total += sum(pv.values())
        return total
    except Exception:
        return 0


def get_total_searches(db):
    """Total search / chat query events."""
    try:
        return len(list(db["search_history"].find()))
    except Exception:
        return 0


def get_total_button_clicks(db):
    """Total button click events recorded."""
    try:
        return len(list(db["button_clicks"].find()))
    except Exception:
        return 0


def get_total_dropdown_selections(db):
    """Total dropdown selection events recorded."""
    try:
        return len(list(db["dropdown_selections"].find()))
    except Exception:
        return 0


def get_page_visit_analytics(db):
    """
    Returns list of:
      {"page": str, "visits": int, "total_time_seconds": float, "avg_time_seconds": float}
    Aggregated across all sessions.
    """
    try:
        page_visits = {}
        page_durations = {}

        for s in db["user_sessions"].find():
            for page, count in (s.get("pages_visited") or {}).items():
                page_visits[page] = page_visits.get(page, 0) + count
            for page, dur in (s.get("time_spent") or {}).items():
                page_durations[page] = page_durations.get(page, 0.0) + dur

        result = []
        for page in page_visits:
            visits = page_visits[page]
            total_time = page_durations.get(page, 0.0)
            result.append({
                "page": page,
                "visits": visits,
                "total_time_seconds": round(total_time, 1),
                "avg_time_seconds": round(total_time / visits, 1) if visits else 0.0,
            })
        return sorted(result, key=lambda x: x["visits"], reverse=True)
    except Exception as exc:
        logger.error("get_page_visit_analytics error: %s", exc)
        return []


def get_most_searched_terms(db, limit=10):
    """
    Returns list of {"term": str, "count": int} sorted by frequency descending.
    """
    try:
        counts = {}
        for s in db["search_history"].find():
            term = (s.get("search_text") or "").strip()
            if term:
                counts[term] = counts.get(term, 0) + 1
        sorted_terms = sorted(counts.items(), key=lambda x: x[1], reverse=True)
        return [{"term": t, "count": c} for t, c in sorted_terms[:limit]]
    except Exception as exc:
        logger.error("get_most_searched_terms error: %s", exc)
        return []


def get_most_selected_dropdown_values(db, limit=10):
    """
    Returns list of {"selection": "Field: Value", "count": int} sorted by frequency.
    """
    try:
        counts = {}
        for s in db["dropdown_selections"].find():
            key = f"{s.get('field_name', '')}: {s.get('value', '')}"
            counts[key] = counts.get(key, 0) + 1
        sorted_vals = sorted(counts.items(), key=lambda x: x[1], reverse=True)
        return [{"selection": k, "count": c} for k, c in sorted_vals[:limit]]
    except Exception as exc:
        logger.error("get_most_selected_dropdown_values error: %s", exc)
        return []


def get_dropdown_breakdown_by_field(db):
    """
    Returns dict: {field_name: [{"value": str, "count": int}, ...]}
    Useful for per-field dropdown analytics.
    """
    try:
        field_counts = {}
        for s in db["dropdown_selections"].find():
            field = s.get("field_name", "Unknown")
            val = s.get("value", "")
            field_counts.setdefault(field, {})
            field_counts[field][val] = field_counts[field].get(val, 0) + 1

        result = {}
        for field, val_counts in field_counts.items():
            sorted_vals = sorted(val_counts.items(), key=lambda x: x[1], reverse=True)
            result[field] = [{"value": v, "count": c} for v, c in sorted_vals]
        return result
    except Exception as exc:
        logger.error("get_dropdown_breakdown_by_field error: %s", exc)
        return {}


def get_button_click_breakdown(db, limit=15):
    """
    Returns list of {"button": str, "page": str, "count": int} sorted by frequency.
    """
    try:
        counts = {}
        for s in db["button_clicks"].find():
            key = (s.get("button_name", ""), s.get("page_name", ""))
            counts[key] = counts.get(key, 0) + 1
        sorted_btns = sorted(counts.items(), key=lambda x: x[1], reverse=True)
        return [
            {"button": k[0], "page": k[1], "count": c}
            for k, c in sorted_btns[:limit]
        ]
    except Exception as exc:
        logger.error("get_button_click_breakdown error: %s", exc)
        return []


def get_recent_sessions(db, limit=20):
    """
    Returns list of recent sessions with summary info.
    [{"session_id": str, "start_time": str, "last_active": str,
      "total_page_visits": int, "total_time_seconds": float}]
    """
    try:
        sessions = list(db["user_sessions"].find())
        result = []
        for s in sessions:
            pv = s.get("pages_visited") or {}
            ts = s.get("time_spent") or {}
            result.append({
                "session_id": s.get("session_id", "")[:12] + "...",
                "start_time": (s.get("start_time") or "")[:19].replace("T", " "),
                "last_active": (s.get("last_active") or "")[:19].replace("T", " "),
                "total_page_visits": sum(pv.values()) if isinstance(pv, dict) else 0,
                "total_time_seconds": round(sum(ts.values()), 1) if isinstance(ts, dict) else 0.0,
            })
        # Sort newest first
        result.sort(key=lambda x: x["last_active"], reverse=True)
        return result[:limit]
    except Exception as exc:
        logger.error("get_recent_sessions error: %s", exc)
        return []


def get_daily_activity(db, limit=7):
    """
    Returns list of {"date": "YYYY-MM-DD", "searches": int, "clicks": int, "total": int}
    for the last `limit` days with any activity.
    """
    try:
        daily: dict = {}

        def _add(item, key):
            ts = item.get("timestamp")
            if not ts:
                return
            date_str = str(ts)[:10]
            daily.setdefault(date_str, {"searches": 0, "clicks": 0, "dropdowns": 0})
            daily[date_str][key] += 1

        for item in db["search_history"].find():
            _add(item, "searches")
        for item in db["button_clicks"].find():
            _add(item, "clicks")
        for item in db["dropdown_selections"].find():
            _add(item, "dropdowns")

        sorted_dates = sorted(daily.keys(), reverse=True)[:limit]
        result = []
        for d in reversed(sorted_dates):
            row = daily[d]
            result.append({
                "date": d,
                "searches": row["searches"],
                "clicks": row["clicks"],
                "dropdowns": row["dropdowns"],
                "total": row["searches"] + row["clicks"] + row["dropdowns"],
            })
        return result
    except Exception as exc:
        logger.error("get_daily_activity error: %s", exc)
        return []


def get_avg_feedback_rating(db):
    """Returns the average star rating across all feedback, or 0.0."""
    try:
        ratings = [
            s.get("rating", 0)
            for s in db["user_feedback"].find()
            if isinstance(s.get("rating"), (int, float))
        ]
        return round(sum(ratings) / len(ratings), 2) if ratings else 0.0
    except Exception:
        return 0.0
