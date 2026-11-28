# DNSC e-Clearance Hub

Track A, individual scope. This file is the compiled project note: Chapters 1–5 and Appendices A–I. Print it to PDF when the rater sheets and photos exist. Do not type ratings, signatures, or photo captions for people who have not actually rated the system.

## Abstract

The Hub replaces the paper clearance form for Library and Accounting. The Registrar stays a JSON API, the Library stays an XML drop file, and Accounting stays a CSV drop file. A Flask application maps those sources onto one clearance record, shows a student their status, and lets one office sign off or place a hold. A signed QR slip can be checked by anyone without opening the student account. Passwords are hashed, queries are parameterized, import files are HMAC-signed, and public reports mask student numbers.

## Chapter 1. Introduction

A student used to carry one paper form to each office. Each office checked a different system, so a lost form meant starting over, and the offices could not share one status.

The people affected are the student, Library staff, and Accounting staff. The Registrar remains the source of the student list and does not sign in to the Hub. Student Affairs and an admin role are outside this individual scope.

The objective is one phone-friendly page where a student sees Library and Accounting together, and a staff member of one office can hold or sign off only that office. The Hub does not replace the Registrar, the Library system, or the cashier system.

Limitations: there is no scheduled daily hold summary, no XML report, and no admin account. Those items belong to the group column of the brief. The database is Supabase Postgres rather than the suggested SQLite.

## Chapter 2. Solution design

The browser talks only to Flask. Flask owns the session, the role check, and every database query. The browser never receives the database URL or the signing keys.

```text
Browser  ->  Flask pages and /api  ->  Supabase Postgres
                |        |
                |        +-> Registrar mock (identity)
                +-> drop folder XML and CSV (Library and Accounting)
                +-> Nager.Date (Philippine public holidays)
```

Data flow:

1. Registrar sync copies the student number, name, and program. The student number is the join key.
2. The drop-folder script reads Library XML and Accounting CSV. A bad row is logged and skipped. An Accounting manifest is checked before any row is read.
3. An office is PENDING until a sign-off, HOLD when a blocking record or a staff hold is current, and CLEARED when staff sign off and nothing blocking remains.
4. Overall status is HOLD if either office is HOLD, CLEARED only when both are CLEARED, and PENDING otherwise.
5. The student page reads `GET /api/me/clearance`. The deadline is a working-day count from `CLEARANCE_ANCHOR_DATE`. It skips weekends and Philippine holidays. It does not change office status.

The emerging-technology piece is the signed QR clearance slip. It is issued only when both offices are CLEARED. The QR encodes a signed token, not the student's name or balance. A later hold revokes the slip. A full installable app was not chosen.

The longer design note is [solution-design.md](solution-design.md). The built layout is [architecture.md](architecture.md).

## Chapter 3. Implementation

Automation. `python -m scripts.process_drop_folder` reads `drop/incoming`, writes a timestamped log in `drop/logs`, and moves a file to `drop/archive` or `drop/rejected`. A replayed file is rejected. A daily scheduled hold summary was not built.

External APIs. The Registrar client retries a 503, and it rejects a bad key, invalid JSON, and a timeout. The holiday client reads Nager.Date for the Philippines. If that list cannot be loaded and no saved year exists, the deadline is reported as unavailable instead of inventing a date.

Hub API. The client pages call the Hub API. They do not open Postgres. The endpoint table is Appendix E.

Mapping. Library XML and Accounting CSV both become office clearance rows. Rejected rows are stored with a reason. The field tables are Appendix F.

Security. Passwords use PBKDF2-HMAC-SHA256 with a random salt and 600,000 rounds. Sessions are cookies. Student and staff are the two roles, and each role is blocked from the other role's pages. Queries use parameters. Secrets are read from `.env`, and `.env` is gitignored. Import manifests are HMAC-signed. A tampered or replayed file is rejected before its rows are applied. The slip token is signed. Staff report downloads mask student numbers. Holds and sign-offs are written to `audit_logs`.

On Vercel, the platform sets `VERCEL=1`. The app then marks the session cookie Secure and trusts the proxy's HTTPS headers. Set the same secrets in the Vercel project. Do not upload `.env`.

## Chapter 4. Testing and evaluation

`python -m pytest -q` is the test run. The last recorded full run is 44 passed, listed in [phase-15-tests.md](phase-15-tests.md). The cases cover sign-in, the wrong role, SQL injection on the login and on a student number, a tampered manifest, an expired slip, a revoked slip, and masked office reports. Appendix G names each test function.

Rater evaluation has not been collected. Appendix A stays blank until 30 people outside the team each sign a sheet and appear in a photo. Do not fill those sheets on their behalf.

## Chapter 5. Conclusion

The individual Hub connects the three office formats, computes one clearance, and gives the student a slip an office can check. The next changes, if a group scope is required, are a scheduled hold summary, an XML report, an admin role, and a second emerging technology. Rater comments should be added here after the real evaluation, not before it.

## References

- Project brief: IT312 Final Project, DNSC e-Clearance Hub.
- Nager.Date public holidays: `https://date.nager.at/api/v3/PublicHolidays/2026/PH`
- Setup and environment names: [installation.md](installation.md) and `.env.example`

## Appendix A. Summary of ratings

Leave this table empty until the signed sheets exist. Do not invent means.

| Item | Other IT312 sets | Instructors | Other year levels | Overall |
| --- | --- | --- | --- | --- |
| | | | | |

Overall weighted mean:

Verbal interpretation:

## Appendix B. Accomplished rating sheets

Scan the official IT312 rating sheet after each rater signs it. File the scans in masterlist order: B-1 the 15 students from other sets, B-2 the 3 instructors, B-3 the 12 students from other year levels and institutes. No scans are stored in this repository yet.

## Appendix C. Photo documentation

Each caption should read "Photo C-n. Rater name, rater group, date, venue." No rater photos are stored here. A photo needs the rater's consent. A declined photo means choosing another rater.

## Appendix D. Rater masterlist

Copy one row per rater into [evaluation/rater-masterlist.md](evaluation/rater-masterlist.md). The blank table is the working copy. It has no names yet.

## Appendix E. API specification

Base URL on this computer: `http://127.0.0.1:5000`. A missing session returns 401. The wrong role returns 403. POST requests need `csrf_token` or the `X-CSRF-Token` header.

| Method and path | Who | Result |
| --- | --- | --- |
| `POST /api/auth/login` | Public | Session. Fields: `email`, `password`, `csrf_token`. Wrong password is 401. |
| `POST /api/auth/logout` | Signed in | Ends the session. |
| `GET /api/auth/me` | Signed in | Email, role, and office. |
| `GET /api/me/clearance` | Student | Linked student only. Includes `deadline` or `deadline_error`. |
| `POST /api/me/slip` | Student | Slip when overall status is CLEARED. Returns `verify_path`, `expires_at`, and `qr_svg`. |
| `GET /api/verify/<token>` | Public | Signature, expiry, current clearance, masked student number. |
| `GET /verify/<token>` | Public | The same check as a page. |
| `GET /api/staff/clearance` | Staff | That office only. |
| `POST /api/staff/clearance/<student_number>/hold` | Staff | Body `reason`, 1 to 500 characters. |
| `POST /api/staff/clearance/<student_number>/signoff` | Staff | 409 when a blocking record remains. |
| `GET /api/office/reports.json` | Staff | Masked student numbers. |
| `GET /api/office/reports.csv` | Staff | The same rows as CSV. |
| `GET /health` | Public | `{"status": "ok"}`. |

`<student_number>` must look like `2023-24935`. Anything else is 404. The full note is [api.md](api.md).

## Appendix F. Data mapping specification

Registrar JSON, from the mock API:

| Source field | Target | Rule | Reject when |
| --- | --- | --- | --- |
| Student id | `students.student_number` | Keep `0000-00000` | The id is not that shape, or the payload is not JSON |
| Name fields | `students.display_name` | Build the display name from the starter fields | The record cannot be read |
| Program | `registrar_payload` | Store the payload | A 401, 404, 400, or exhausted 503 |

Library XML, each `<borrower>`:

| Source field | Target | Rule | Reject when |
| --- | --- | --- | --- |
| `studentNo` | `library_records` by student | Must already exist in the Registrar list | Not five trailing digits, or not in the masterlist |
| `unreturnedBooks`, `unpaidFines` | title and centavos | A count above zero or a fine above zero blocks Library | Negative fine, impossible date, or a duplicate row |
| Clean borrower | no blocking title | Does not hold the office | |

Accounting CSV:

| Source field | Target | Rule | Reject when |
| --- | --- | --- | --- |
| `StudentNo` | `accounting_records` by student | Must already exist in the Registrar list | Unknown student |
| `Assessed`, `Paid`, `Balance` | centavos | Strip thousands separators. Balance must equal Assessed minus Paid | A non-numeric amount |
| `Term` | description | A balance above zero blocks Accounting | |
| Manifest | import log | HMAC, SHA-256, file name, count, and nonce | The signature, hash, or nonce was already used or does not match |

## Appendix G. Test report

Run `python -m pytest -q`. Expected result for each test is a pass. The last recorded full run passed 44 tests.

| Test | What it checks |
| --- | --- |
| `test_health_returns_ok` | `GET /health` returns ok |
| `test_home_page_names_the_hub` | The sign-in page renders |
| `test_dashboards_require_sign_in` | Student and staff pages redirect |
| `test_missing_secret_key_stops_startup` | Empty `SECRET_KEY` refuses to start |
| `test_vercel_forces_a_secure_session_cookie` | A Vercel process marks the session cookie Secure |
| `test_student_cannot_open_staff_pages` | Wrong role |
| `test_staff_cannot_open_student_pages` | Wrong role |
| `test_wrong_password_does_not_sign_in` | Bad password |
| `test_injected_email_does_not_sign_in` | SQL injection on login |
| `test_login_without_csrf_is_rejected` | Missing CSRF token |
| `test_logout_ends_the_session` | Logout |
| `test_hash_verifies_the_same_password` | PBKDF2 verify |
| `test_tampered_hash_is_rejected` | Changed hash |
| `test_sample_export_keeps_known_students_and_rejects_planted_rows` | Library mapping |
| `test_import_replaces_a_library_hold_when_the_next_file_is_clean` | Library replace |
| `test_sample_export_keeps_known_balances_and_rejects_planted_rows` | Accounting mapping |
| `test_manifest_sha256_must_match_the_csv_bytes` | Tampered file |
| `test_import_clears_an_accounting_hold_when_the_balance_is_paid` | Paid balance |
| `test_good_library_file_is_archived_and_a_replay_is_rejected` | Drop folder and replay |
| `test_broken_xml_and_a_bad_manifest_go_to_rejected` | Reject path |
| `test_client_reads_every_page_and_retries_503` | Registrar paging and 503 |
| `test_client_rejects_a_bad_key_invalid_json_and_a_timeout` | Registrar errors |
| `test_sync_stores_valid_students_and_rejects_bad_ids` | Registrar sync |
| `test_student_sees_only_the_linked_record_and_cannot_act_as_staff` | Student scope |
| `test_staff_signoff_stops_for_a_blocking_record_and_a_hold_clears_it` | Hold and sign-off |
| `test_clearance_api_requires_sign_in` | 401 |
| `test_slip_issue_requires_the_student` | Slip role |
| `test_cleared_student_gets_a_masked_slip_that_a_hold_revokes` | Slip and revoke |
| `test_student_number_is_masked_and_a_manifest_signature_must_be_hex` | Masking |
| `test_reports_mask_ids_and_ignore_a_requested_office` | Report masking |
| `test_working_days_skip_weekends_and_a_holiday` | Deadline |
| `test_schema_creates_the_approved_tables` | Schema |
| `test_connection_string_requires_ssl` | Postgres TLS |

The remaining schema, deadline, and database tests are in `tests/`. A failing name should be recorded here with the actual result before the demo.

## Appendix H. User guide

Open `http://127.0.0.1:5000`.

Student. Sign in with the student email in `.env`. Read the dashboard counts. Open My Clearance, then Library and Accounting. Documents shows history. Announcements shows the deadline. Help & Support shows the linked profile. Issue slip stays disabled until both offices are CLEARED. The QR page shows a masked student number.

Staff. Sign in with the staff email in `.env`. The account sees only its office. Search a student number. Place a hold with a reason, or sign off when nothing is blocking. Download CSV or JSON. Numbers in the file are masked.

The shorter guide is [user-manual.md](user-manual.md).

## Appendix I. Contributions

This is an individual project. One person owns the design, the API, the importers, the security controls, and the pages. Group role splits do not apply. Commit history is on `main`.
