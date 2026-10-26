import logging
import os
import sys
from pathlib import Path

# Ensure project root is on sys.path so 'backend', 'intelligence', 'database', etc. can be resolved
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
_BACKEND_DIR = Path(__file__).resolve().parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

# Configure basic logging at import time so logs reach stdout.
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(name)s:%(message)s",
)

if sys.platform == "win32":
    import asyncio
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes import briefs, health, analyses, schedules

log = logging.getLogger(__name__)

app = FastAPI(
    title="StratOS AI API",
    description="Autonomous market intelligence — 5-agent LangGraph engine powered by Bright Data",
    version="0.1.0",
)

_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:8288",   # Inngest dev server
]
# Add an explicit production frontend URL from env (e.g. a custom domain).
if _prod := os.getenv("FRONTEND_URL"):
    _CORS_ORIGINS.append(_prod.strip().rstrip("/"))

# Allow localhost origins via regex.
# CORSMiddleware echoes the matched origin (never "*"), so allow_credentials works.
_CORS_REGEX = r"^http://localhost:(3000|8288)$"

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_origin_regex=_CORS_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(schedules.router)          # literal /analyses/schedules must come before /{analysis_id}
app.include_router(analyses.router, prefix="/analyses")
app.include_router(briefs.router)

# Inngest serve endpoint — handles webhook delivery from Inngest cloud/dev server.
# Dev: npx inngest-cli@latest dev -u http://localhost:8000/api/inngest
try:
    import inngest.fast_api
    from intelligence.workflows.scheduler.inngest_client import FUNCTIONS, client as inngest_client
    inngest.fast_api.serve(app, inngest_client, FUNCTIONS)
    log.warning("Inngest: endpoint mounted at /api/inngest (%d functions)", len(FUNCTIONS))
except Exception as exc:
    log.warning("Inngest: endpoint NOT mounted — %s: %s", type(exc).__name__, exc)
