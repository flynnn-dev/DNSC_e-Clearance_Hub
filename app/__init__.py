"""DNSC e-Clearance Hub application factory."""

import os

from flask import Flask, jsonify, request
from psycopg import OperationalError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app.api.clearance import bp as clearance_api_bp
from app.api.reports import bp as reports_api_bp
from app.api.slips import bp as slips_api_bp
from app.auth.routes import bp as auth_bp
from app.auth.session import current_user
from app.config import Config
from app.db.users import connect
from app.security.csrf import csrf_token
from app.ui.routes import bp as ui_bp


def create_app() -> Flask:
    app = Flask(__name__)
    Config.apply(app)
    if os.environ.get("VERCEL", "").strip() == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.register_blueprint(ui_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(clearance_api_bp)
    app.register_blueprint(slips_api_bp)
    app.register_blueprint(reports_api_bp)

    @app.context_processor
    def inject_account():
        user = current_user()
        return {
            "current_user": user,
            "csrf_token": csrf_token(),
            "account_name": _account_name(user),
        }

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.errorhandler(Exception)
    def log_unhandled(error):
        if isinstance(error, HTTPException):
            return error.get_response()
        app.logger.exception("Unhandled %s on %s", type(error).__name__, request.path)
        return (
            "<!doctype html>\n<html lang=en>\n"
            "<title>500 Internal Server Error</title>\n"
            "<h1>Internal Server Error</h1>\n"
            "<p>The server encountered an internal error and was unable to complete your request. "
            "Either the server is overloaded or there is an error in the application.</p>\n",
            500,
        )

    return app


def _account_name(user) -> str:
    """Prefer the name on the linked student number over the email prefix."""
    if user is None:
        return ""
    fallback = str(user["email"]).split("@", 1)[0]
    if user["role"] != "student":
        return fallback
    try:
        with connect() as connection:
            row = connection.execute(
                "SELECT display_name FROM students WHERE user_id = %s",
                (user["id"],),
            ).fetchone()
    except (OperationalError, ValueError, OSError):
        return fallback
    if row is None:
        return fallback
    name = str(row[0] or "").strip()
    return name or fallback
