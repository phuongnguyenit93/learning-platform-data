# Running Unauthenticated DAST and Comparing with Authenticated DAST

## 1. Why Can Two DAST Runs on the Same Application Yield Very Different Results?

In **DevSecOps**, a DAST scanner like **OWASP ZAP** observes or sends HTTP requests to a **running application**; results depend on which routes, methods, authenticated sessions, and business states the testing actually reaches. If scanned **unauthenticated**, the scanner may see only public pages, login screens, and `401 Unauthorized`/`302 Redirect` responses. Once given **valid test accounts**, it can observe responses from `/api/me`, `/api/orders`, and role-restricted behaviors.

The key point is not claiming **authenticated scanning always finds more vulnerabilities**: some issues on public pages only appear before login, and a misconfigured authenticated DAST scan may still fail to reach private content. **The two runs provide different observation scopes**; you can only compare them when you know the target, actor, route, method, response oracle, and coverage level.

The lesson **"Running Unauthenticated DAST and Comparing with Authenticated DAST"** belongs to the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches distinguishing **SAST** from **DAST**, verifying findings, and combining **Semgrep, CodeQL, OWASP ZAP** with **CI/CD**. This exercise guides a **local, self-contained experiment using synthetic data without requiring permissions on third-party systems**, then analyzes results through the lens of real application security testing.

**Final objective:** learners submit **two observation reports and one comparison table** for the same application build: the anonymous run receives only public data or is blocked at protected routes; the authenticated run for a valid actor receives only authorized data; and ZAP results are analyzed alongside scan health and coverage limits.

## 2. Learning Outcomes and Deliverables

After this lesson, learners should be able to:

1. Explain the difference between **anonymous DAST** and **authenticated DAST** from observed requests/responses.
2. Prepare a test target with a **public endpoint, login, user-specific endpoints, and a multi-tenant negative control**.
3. Run ZAP as a **local intercepting proxy**; verify requests pass through `HTTP History`.
4. Execute a run **without Cookie/Authorization**, capturing statuses, response classes, and public route coverage.
5. Execute a run **with a test session**, verifying login and positive controls using synthetic markers.
6. Compare `401/302` against `200 JSON` and distinguish them from vulnerability detections.
7. Understand how **passive scanning** analyzes already-seen messages differently from how **spider/active scan** issues requests.
8. Build a matrix of **origin × route × method × actor × expected status × observed status × marker**.
9. Identify **false negatives from missing auth**, expired sessions, proxy bypass, and incomplete scan queues.
10. Read ZAP alerts by risk/confidence/evidence without assuming "more alerts = less secure."
11. Record evidence with source/artifact identity, tool versions, and zero real cookies/tokens exposed.
12. Define CI/CD criteria for **PASS/FAIL/NEEDS_REVIEW/BLOCKED** based on results and coverage.

**End-of-exercise deliverables:** (a) manifest for both runs; (b) redacted HTTP request/response table; (c) coverage matrix; (d) triage of at least one real or clearly marked hypothetical scenario; (e) conclusions and proposed follow-up tests; (f) test-data cleanup checklist.

## 3. Authorized Scope, Data, and Lab Limits

**Execute only against an application you own or are authorized to test.** The main lab runs an HTTP server at `127.0.0.1:8765` with two synthetic accounts and no real user data. Never point commands directly at production, customer domains, IdPs, or third parties.

| Constraint | Rule in This Exercise | Reason |
|---|---|---|
| Origin | `http://127.0.0.1:8765` | Target runs on same-host loopback |
| ZAP Proxy | `127.0.0.1:8080` or listener you verify | Do not open a public proxy |
| Network | Loopback only, no Internet requests | No impact on external systems |
| Data | `SYNTHETIC_ORDER_A`, `SYNTHETIC_ORDER_C` | Distinguish ownership without PII |
| Accounts | `alice-blue` and `carol-red`, demo passwords | No real credentials |
| Methods | `GET` to read data and `POST /login` for test session | No delete/payment/password-reset |
| Primary scan mode | ZAP proxy observation + passive scan | Do not send attack payloads |
| Spider/active | Optional, discussed or extended only with approval | Avoid load and side effects |
| Reports | Redacted copies, restricted storage | Cookie jars/history are sensitive data |

**HTTP in the lab is solely for easy loopback learning.** The session cookie omits `Secure` because the example uses HTTP; this configuration is **unfit for production**. When applying to staging/production, HTTPS, TLS validation, proper cookie flags, and governed test CAs are mandatory. Never send real passwords or sessions over HTTP.

## 4. Distinguishing the Two Runs: Who the User Is, Not Just Which URLs Differ

| Factor | Unauthenticated DAST | Authenticated DAST |
|---|---|---|
| Actor | Anonymous, no test session | Logged-in `alice-blue` or `carol-red` |
| Token/cookie | Does not send `lab_session` | Sends server-issued `lab_session` |
| Public endpoint | Usually accessible | Usually still accessible |
| Private endpoint | Usually `401` or login redirect | May return `200` if actor permitted |
| Cross-tenant endpoint | Anonymous usually `401` | Wrong owner may return `403` if authz correct |
| Coverage | Public/auth-boundary responses | Responses behind that actor's login |
| Blind spots | Private headers/data/business logic | Public-only flows, other roles/tenants, expired state |
| Required evidence | No auth header and actual status | Login success + right-owner marker + actual status |

Do not describe a run as **"authenticated DAST"** merely because the scanner once called `POST /login`. You must prove **requests to protected resources used an active session** and received data matching the actor/role. Conversely, `401` in the anonymous run is **expected boundary behavior**, not proof that the scanner tested logic behind it.

## 5. Traffic Path Diagram and Two Kinds of Sessions

```mermaid
flowchart LR
    A["Anonymous test client"] --> Z["ZAP local proxy 127.0.0.1:8080"]
    B["alice-blue test client with separate cookie jar"] --> Z
    Z --> App["Local lab server 127.0.0.1:8765"]
    App --> Public["/health, /api/public-catalog: public"]
    App --> Private["/api/me, /api/orders/order-a: needs session"]
    App --> Cross["/api/orders/order-c: different tenant"]
    Z --> Hist["HTTP History + passive scan queue"]
    Hist --> Evidence["Reconcile actor/route/status/marker/alerts"]
```

There are **three separate states**: (1) the ZAP tool/project session storing traffic; (2) Alice/Carol's application session stored in a browser or cookie jar; (3) a scan run/manifest for comparison. **Clearing ZAP history does not log the user out of the browser**, and **clearing browser cookies does not delete raw cookies already captured in the ZAP project**.

## 6. Software and Environment Setup

You only need:

- **Python 3.10+** or a Python 3 version supporting the standard-library APIs used in the example; no Flask, FastAPI, or Internet access to install packages.
- **OWASP ZAP Desktop** downloaded/installed from a trusted source, with standard Proxy and Passive Scan support.
- **curl** to send test HTTP requests through the ZAP proxy; a ZAP-managed browser can substitute where appropriate.
- A terminal or Windows PowerShell where you have permission to run the demo server.
- A temporary directory for lab files and cookie jars **on the test machine only**.

**Do not execute code in this document at authoring time.** The commands/records below are **instructions for learners to run on their test machine**; all sample responses are hypothetical. If a ZAP tool or feature changes UI/CLI, verify your version and keep the verification goal rather than guessing flag names.

### 6.1. Windows PowerShell: Note on the curl Command

On some Windows PowerShell versions, `curl` is an alias for a cmdlet rather than the curl CLI. Use **`curl.exe`** if you want syntax and flags matching the examples. On Linux/macOS or Bash, use `curl`. Everywhere in this lesson, `curl` can be swapped for `curl.exe` if that executable is present.

## 7. Toy Application Structure and Testing Expectations

The demo server uses the Python standard library, connects to no external database, and persists no sessions to disk. Routes:

| Method and Route | Anonymous | Alice | Carol | Data/State |
|---|---|---|---|---|
| `GET /` | `200` HTML | `200` HTML | `200` HTML | Links to discover routes |
| `GET /health` | `200` | `200` | `200` | `SYNTHETIC_HEALTH_OK` |
| `GET /api/public-catalog` | `200` | `200` | `200` | Public catalog |
| `GET /api/me` | `401` | `200` | `200` | Current actor/tenant |
| `GET /api/orders/order-a` | `401` | `200` | `403` | Owner Alice, marker A |
| `GET /api/orders/order-c` | `401` | `403` | `200` | Owner Carol, marker C |
| `POST /login` with demo credentials | `200` + test cookie | `200` + new cookie | `200` + new cookie | Creates synthetic session |
| `GET non-existent route` | `404` | `404` | `404` | Not a security assertion |

**Important rule:** Alice getting `403` when reading order C is a valid **negative-control response** only when Alice **is logged in and has a passing positive control**. If you only see `401`, you have not proven object-level authorization; the session may simply be invalid.

## 8. Local Demo Code: Standard Library Only

Learners can create a **temporary file** `dast_lab.py` on **their own lab machine** with the following code. In this authoring task, this file is **only a code snippet in the lesson**, not created or executed outside the assigned Markdown file.

```python
# dast_lab.py — local 127.0.0.1 learning only, NOT for production.
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HOST, PORT = "127.0.0.1", 8765
USERS = {
    "alice-blue": "lab-only-alice",
    "carol-red": "lab-only-carol",
}
TENANTS = {"alice-blue": "blue", "carol-red": "red"}
ORDERS = {
    "order-a": {"owner": "alice-blue", "marker": "SYNTHETIC_ORDER_A"},
    "order-c": {"owner": "carol-red", "marker": "SYNTHETIC_ORDER_C"},
}
SESSIONS = {}  # RAM only; lost when server stops


class LabHandler(BaseHTTPRequestHandler):
    def respond(self, status, payload, content_type=None, headers=None):
        if isinstance(payload, str):
            body = payload.encode("utf-8")
            mime = content_type or "text/plain; charset=utf-8"
        else:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            mime = content_type or "application/json; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (headers or []):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def actor(self):
        for field in self.headers.get("Cookie", "").split(";"):
            name, separator, token = field.strip().partition("=")
            if separator and name == "lab_session":
                return SESSIONS.get(token)
        return None

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            page = """<!doctype html><html><body>
            <h1>Local DAST Lab</h1>
            <a href="/health">Health</a>
            <a href="/api/public-catalog">Public catalog</a>
            <a href="/api/me">Current actor</a>
            <a href="/api/orders/order-a">Order A</a>
            <a href="/api/orders/order-c">Order C</a>
            </body></html>"""
            return self.respond(200, page, "text/html; charset=utf-8")
        if path == "/health":
            return self.respond(200, {"marker": "SYNTHETIC_HEALTH_OK"})
        if path == "/api/public-catalog":
            return self.respond(200, {"items": ["demo-book", "demo-pen"]})
        if path == "/api/me":
            actor = self.actor()
            if not actor:
                return self.respond(401, {"error": "AUTH_REQUIRED"})
            return self.respond(200, {"actor": actor, "tenant": TENANTS[actor]})
        if path.startswith("/api/orders/"):
            actor = self.actor()
            if not actor:
                return self.respond(401, {"error": "AUTH_REQUIRED"})
            order_id = path.rsplit("/", 1)[-1]
            order = ORDERS.get(order_id)
            if order is None:
                return self.respond(404, {"error": "NOT_FOUND"})
            if order["owner"] != actor:
                return self.respond(403, {"error": "FORBIDDEN"})
            return self.respond(200, {
                "id": order_id,
                "marker": order["marker"],
                "tenant": TENANTS[actor],
            })
        return self.respond(404, {"error": "NOT_FOUND"})

    def do_POST(self):
        if urlsplit(self.path).path != "/login":
            return self.respond(405, {"error": "METHOD_NOT_ALLOWED"})
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > 2048:
            return self.respond(400, {"error": "BAD_INPUT_LENGTH"})
        form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        username = form.get("username", [""])[0]
        password = form.get("password", [""])[0]
        if USERS.get(username) != password:
            return self.respond(401, {"error": "INVALID_CREDENTIALS"})
        token = secrets.token_urlsafe(24)
        SESSIONS[token] = username
        # Missing Secure because the lab uses HTTP on loopback; NOT for production.
        cookie = "lab_session=" + token + "; Path=/; HttpOnly; SameSite=Lax"
        return self.respond(
            200, {"login": "ok", "actor": username},
            headers=[("Set-Cookie", cookie)]
        )


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), LabHandler)
    print("Local synthetic DAST lab: http://127.0.0.1:8765")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
```

### 8.1. Intentional Security Limitations in the Example

- The demo **binds only `127.0.0.1`**, has no production auth mechanism, and never uses `0.0.0.0`.
- Actor passwords are **deliberately hardcoded for local runs only**; never use them on real systems.
- Session tokens are random and live solely in process **RAM**; stopping the server invalidates all sessions.
- The lab HTTP cookie lacks `Secure` due to the HTTP origin; production deployments must use **HTTPS**, `Secure`, `SameSite/HttpOnly` policies, and full session management.
- The minimal server **lacks CSRF protection, auditing, rate limiting, session expiry, persistent DB, or production-grade error handling**. Never use it as a real application template.
- `GET /api/orders/...` only **reads synthetic markers**, with no modify/delete functionality and no email/payment side effects.
- `ThreadingHTTPServer` is for quick runs only; do not use it as a performance benchmark, flood protection, or production application server.

**Do not intentionally plant SQLi/XSS** in the code to compare the two runs. This exercise tests **observability and auth boundaries**; other vulnerability classes require separate labs/permissions and threat models.

## 9. Starting the App and Verifying Endpoints Directly

In the lab directory **created by the learner**, with `dast_lab.py`:

```bash
# Terminal 1 — serve on 127.0.0.1:8765, never expose publicly.
python3 dast_lab.py

# Terminal 2 — direct sanity check bypassing proxy, public data only.
curl -sS -i http://127.0.0.1:8765/health
curl -sS -i http://127.0.0.1:8765/api/orders/order-a
```

Expectations (illustrative examples): `/health` returns `HTTP 200` and marker `SYNTHETIC_HEALTH_OK`; `/api/orders/order-a` without a cookie returns `HTTP 401` and `AUTH_REQUIRED`. Do not cite these as actually observed results; learners must observe them on their own machine.

**If `python3` is not a valid command on Windows**, use the Python launcher `py -3 dast_lab.py` in a separate terminal. Do not launch a second server instance if the port is occupied; identify the exact process before testing.

## 10. Configuring Local ZAP Proxy to Capture Both Traffic Runs

A typical ZAP Desktop workflow (menu names vary by version/add-ons):

1. Launch **OWASP ZAP** on the same machine as the demo server.
2. Create a **dedicated test session**, preferably a temporary session or protected project.
3. Verify the **local proxy listener** is running at `127.0.0.1:8080`; if different, record the actual host/port.
4. In **Options/Network/Local Servers-Proxies** or your version's equivalent, restrict the listener to loopback.
5. Ensure only **proxy observation/passive scan** is active for this exercise; **do not enable Active Scan, Fuzzer, or unplanned automated spiders**.
6. Verify History filters show in-scope hosts and the **Passive Scan queue** status can be monitored.
7. When sending requests with `curl`, pass `--proxy` explicitly; do not change system-wide or personal browser proxy settings.

**No ZAP CA import is needed in this HTTP lab**, since the target connection is HTTP over loopback. When applying to **HTTPS staging**, the test browser/client must trust the exact **ZAP CA in a test truststore**, without disabling certificate verification or installing the CA system-wide unnecessarily.

### 10.1. Do Not Confuse Proxy Port 8080 and Server Port 8765

`127.0.0.1:8080` is **where curl sends requests to ZAP**. `127.0.0.1:8765` is **the target demo server**. If the client sends directly to port 8765 without proxy config, the app still responds, but **ZAP will not record the exchange in History**.

## 11. Enforcing Traceable Requests Through the Proxy

For `curl` on machines with a `NO_PROXY` environment variable, loopback requests may be bypassed. In the example command, `--noproxy "no-bypass.invalid"` **overrides the bypass list with a name that does not match `127.0.0.1`**, helping force traffic through the specified proxy:

```bash
# Send a safe request through ZAP; no credentials.
curl -sS -i \
  --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/health
```

**Do not assume flags behave identically across all curl/shell versions**; verify command support and confirm the **`GET /health` request just sent appears in ZAP HTTP History**. If no record appears, fix proxy/bypass/port issues before proceeding. Never add `--insecure`, send out-of-scope requests, or disable host protections just to force the proxy to work.

## 12. Comparison Contract: Which Variables Stay Constant?

A sound experiment varies **one main variable—authentication state**, while holding constant:

| Factor | Anonymous Run | Authenticated Run | How to Keep Comparable |
|---|---|---|---|
| Target origin | `127.0.0.1:8765` | `127.0.0.1:8765` | Same server process/version |
| ZAP version/rules | Recorded version | Same version/rules | Do not upgrade between runs |
| Request route list | Same 5 GET routes | Same 5 GET routes | Explicitly request identical list |
| HTTP method | GET (except login setup) | GET (except login setup) | Do not mix active payloads |
| Scanner stage | Proxy + passive | Proxy + passive | Do not add active scan to one side only |
| Actor | Anonymous | Alice or Carol test | **Intentionally varied parameter** |
| Expected output | Public `200`, private `401` | Owner `200`, wrong owner `403` | Compare markers and JSON |
| Report/History | Separate Run ID | Separate Run ID | Do not mix cookies/records |
| Traffic budget | Predefined N requests | N GET requests + login setup | Report login overhead separately |

Do not compare "5 anonymous alerts" against "10 authenticated alerts" and conclude vulnerabilities doubled if traffic volume, page counts, MIME types, and rule scopes differ. **Coverage level is the primary outcome of this exercise**; alert count is a supplementary observation dependent on version/ruleset.

## 13. Run A — Unauthenticated DAST: Creating an Isolated Measurement Session

**Before Run A:** the demo server is running, the ZAP listener accepts traffic, and no cookie jar or test browser cookies are sent. To prevent mixing data between runs:

1. Create a **new temporary ZAP session** or reset the session per your version; do not delete others' data.
2. Assign internal run ID `DAST-ANON-01`, recording ZAP version and toy app source revision.
3. Send only the **five GET requests** to the routes in Section 7's table.
4. Do not call `POST /login` in Run A.
5. Verify ZAP History shows all 5 new requests with exact host/port and timestamps.
6. Wait for the passive scan queue to drain before recording alerts.
7. Save **redacted results**, then create a fresh session for Run B.

**Do not treat an old ZAP session that once held another project's auth context as anonymous.** Inspect raw requests to confirm **no `Cookie: lab_session=...`**. If using a previously logged-in browser, use a fresh profile or clear the test session explicitly rather than guessing from the UI.

## 14. Run A — Five GET Requests Without a Session

The following commands are **for learners to run**, not outputs from authoring this lesson. Run only after verifying the ZAP listener at `127.0.0.1:8080`.

```bash
# A1. Public health: expect 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/health

# A2. Public catalog: expect 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/public-catalog

# A3. Protected identity: expect 401.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/me

# A4. Alice's order: expect 401.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/orders/order-a

# A5. Carol's order: expect 401.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/orders/order-c
```

### 14.1. An Expected Anonymous HTTP Response

```http
GET /api/orders/order-a HTTP/1.1
Host: 127.0.0.1:8765
Accept: */*

HTTP/1.0 401 Unauthorized
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff

{"error":"AUTH_REQUIRED"}
```

This is an **illustration** for the Python program in Section 8; the status line may show `HTTP/1.0` due to `BaseHTTPRequestHandler` defaults, and actual HTTP headers depend on the Python runtime. **There is no `SYNTHETIC_ORDER_A`** in the response. If History shows `200` with marker A in Run A, check whether your browser/curl accidentally sent cookies, whether the app runs the right code, and whether the same server process is answering.

### 14.2. Recording the Anonymous Run

| Request | Expected | Observed (Learner Fills In) | Oracle Notes |
|---|---|---|---|
| `GET /health` | `200` | ... | Health marker |
| `GET /api/public-catalog` | `200` | ... | Public data |
| `GET /api/me` | `401` | ... | Actor unknown |
| `GET /api/orders/order-a` | `401` | ... | No marker A |
| `GET /api/orders/order-c` | `401` | ... | No marker C |

A valid `401` on a private route does not mean "DAST tested security behind that route"; it is evidence that the **authentication boundary works for anonymous requests**. Tenant authorization, caching of private responses, and authorized business logic remain unverified.

## 15. Run A — Inspecting ZAP HTTP History and Passive Scanning Status

In the ZAP UI (menu paths depend on version):

1. Open **History** or the HTTP History tab.
2. Filter by host `127.0.0.1:8765` and the time window of `DAST-ANON-01`.
3. Open a `/api/orders/order-a` record; confirm the request **has no session cookie**.
4. Inspect the raw `401` response, `Content-Type`, `Cache-Control`, and `AUTH_REQUIRED`.
5. Check the **Alerts** tab after the **Passive Scan queue** finishes.
6. Record alerts **if any** by rule ID, risk, confidence, URL, and raw evidence.
7. Export reports using your ZAP version's mechanism or record the matrix manually.

**There is no fixed number of alerts expected for this program**: rules/add-ons, versions, thresholds, Python runtime headers, and traffic capture methods affect output. **Do not invent "1 header issue" if ZAP reports none**; the exercise evaluates **coverage comparison** and evidence reading, not manufacturing vulnerabilities to fill a quota.

## 16. What Constitutes a Successful Run A?

Run A has sufficient evidence when:

- 5/5 in-scope requests were **sent through ZAP and recorded**, with no proxy bypass.
- 2/2 public endpoints returned expected statuses/bodies.
- 3/3 protected endpoints returned `401 AUTH_REQUIRED` and **no private markers**.
- Requests contained no `Cookie: lab_session` or equivalent auth headers.
- Passive queue completed; report/hash/manifest valid if using report tools.
- No unexpected `429`, timeouts, server crashes, or target version drift.

**Right conclusion:** "Observed protected routes returning `401` when anonymous." **Wrong conclusion:** "All three protected routes were deeply scanned and have no issues" or "the server protects against every access type."

## 17. Resetting ZAP Data Without Resetting the App Deployment

To compare against the exact same application:

1. Save `DAST-ANON-01` if lab policy requires evidence; do not export real cookies/tokens.
2. Create a **new ZAP session** for `DAST-ALICE-01` or equivalent isolation so alert counts/history do not mix.
3. **Do not restart/modify demo code** between runs without recording the exact version change.
4. Confirm the server still passes health checks.
5. Choose a **fresh cookie jar** containing no session and not reused from another exercise.
6. Start Run B only after a public test request through ZAP succeeds.

If the server restarts, all sessions in RAM are lost, forcing re-login. If ZAP has a new project while an old cookie jar persists, you could accidentally send authenticated requests **without a `POST /login` in the new History**; the session might work, yet lack setup provenance. This exercise requires recording the full login preflight in Run B.

## 18. Run B — Logging in with Synthetic Alice Account Through ZAP

Create a cookie jar in a temporary directory with restricted permissions; below uses `alice-lab.cookies` (lab token only, **never commit to Git**):

```bash
# B0. Log in through ZAP proxy; server creates a session for alice-blue.
# curl prints BODY by default, not Set-Cookie unless -i/-D is used.
curl -sS \
  --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  --cookie-jar ./alice-lab.cookies \
  --data-urlencode "username=alice-blue" \
  --data-urlencode "password=lab-only-alice" \
  http://127.0.0.1:8765/login
```

**Expected body:** `{"login":"ok","actor":"alice-blue"}`. The command needs no `--insecure` flag because the lab uses HTTP loopback; in real HTTPS environments, validate TLS properly rather than ignoring certificates.

### 18.1. A Cookie Jar Is a Lab Bearer Credential

`alice-lab.cookies` holds a session token usable by anyone holding the file while the server is alive. In ZAP History, the login response also contains the raw `Set-Cookie`. **Do not paste file contents, Set-Cookie headers, or unredacted screenshots into submissions/chat/tickets**. Use actor name + session-valid flag + redacted evidence reference. Clean up the file after the lab.

### 18.2. If Login Fails

Do not proceed anyway and conclude "authenticated DAST still got `401`." Check:

- Are you targeting the right demo server with `POST /login`, not `GET`?
- Is the body `application/x-www-form-urlencoded` produced by `--data-urlencode`?
- Are the synthetic username/password exact and is the server code unchanged?
- Did the request go through ZAP and return `200` with the right actor, not a redirect/error?
- Was the cookie jar actually written in a writable location?
- Is the ZAP listener pausing requests at a breakpoint or hitting a network error?

If login preflight **FAILS**, label Run B `BLOCKED_AUTH`, not a valid authenticated scan.

## 19. Run B — GET the Same Five Routes with Alice's Cookie

After login succeeds, run the same GET set as Run A, **adding `--cookie ./alice-lab.cookies` to all requests**:

```bash
# B1. Public health — expect 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/health

# B2. Public catalog — expect 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/public-catalog

# B3. Current actor — expect 200, actor alice-blue.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/me

# B4. Alice's order — expect 200 + SYNTHETIC_ORDER_A.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-a

# B5. Carol's order — expect 403, NO marker C.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-c
```

**Note:** `curl -i` prints response headers, not necessarily the request Cookie; however, **ZAP History may record the request Cookie**. Use only the synthetic cookie file and never share raw ZAP sessions. Any out-of-scope requests or server code drift require re-evaluating conclusions.

## 20. Run B — Expected Response on the Owner's Endpoint

An illustrative redacted HTTP exchange:

```http
GET /api/orders/order-a HTTP/1.1
Host: 127.0.0.1:8765
Cookie: lab_session=<REDACTED_TEST_TOKEN>

HTTP/1.0 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff

{"id":"order-a","marker":"SYNTHETIC_ORDER_A","tenant":"blue"}
```

Comparing against the anonymous run in Section 14:

| Aspect | Run A — Anonymous | Run B — Alice |
|---|---|---|
| Request Cookie | None | Valid `lab_session` |
| `GET /api/me` | `401 AUTH_REQUIRED` | `200`, `actor=alice-blue` |
| `GET /api/orders/order-a` | `401` | `200`, `SYNTHETIC_ORDER_A` |
| `GET /api/orders/order-c` | `401` | `403 FORBIDDEN` |
| Protected content | Unobservable | Headers/body inspectable for **the right actor** |
| What remains unproven | Post-login policy, tenant guards | All roles, all API paths, all attack classes |

**A `200` status alone does not prove auth coverage** if the actual body is a login page or placeholder. **Stronger positive control:** right actor, right object marker, right content type, right runtime build, no redirects or fake pages.

## 21. Run B — Negative Control: Alice Cannot Read Carol's Order

`GET /api/orders/order-c` as valid Alice must return `403` and **contain no `SYNTHETIC_ORDER_C`**. This verifies the toy app enforces an **object ownership check** on that route in the tested state.

However:

- **A `403` on an unauthenticated request** does not prove BOLA was checked, because a working Alice positive control is required first.
- **A `403` from a gateway/WAF/rate limit** may not come from application object authorization.
- This exercise tests only one actor/object pair; **it does not prove PATCH/DELETE actions, field-level authorization, or all tenant rules**.
- A **passive ZAP alert** does not execute negative-control request pairs itself; the learner sent those requests via the client through the proxy.

For real systems, you need an authorization test suite across authorized roles/tenants/objects/operations, checking both responses and **side effects**. Never use real customer identifiers or unauthorized accounts.

## 22. Checking Actor/Session Consistency in ZAP History

In run `DAST-ALICE-01`:

1. Find `POST /login`; verify the response body specifies `alice-blue`.
2. Verify browser/curl received the cookie without pasting the token value into the submission.
3. Find `GET /api/me`; open the response and check `actor=alice-blue`.
4. Find `GET /api/orders/order-a`; check `SYNTHETIC_ORDER_A`.
5. Find `GET /api/orders/order-c`; check `403` and `FORBIDDEN` body.
6. Verify other requests share **the same host, same session source, and no auth drift**.
7. Wait for the passive queue to process recorded messages and log any alerts.

### 22.1. False Assurance from an Expired Login Session

Suppose the server restarts between B0 and B4: the cookie jar still holds the token, yet `SESSIONS` in the new server process is empty, so B4 returns `401`. If a reviewer sees `401` and says "authenticated scan verified server denial," that is **false assurance from test setup**. Check the `GET /api/me` positive control frequently and log `AUTH_SESSION_INVALID` on failure.

### 22.2. One User Does Not Represent All Users

Alice belongs only to tenant blue. Results B4/B5 say nothing about admin endpoints, tenant green, anonymous forgot-password flows, or users with different feature flags. Coverage by **actor/tenant/state** must be measured separately.

## 23. Documenting Three Request Outcomes Across Both Runs

To avoid mistakenly counting "DAST covered 100% of URLs" when only hitting login errors, classify every response:

| Category | Condition | Counts as Observed Protected Content? |
|---|---|---|
| **Public success** | `200`, expected public body | No, though counts toward public coverage |
| **Auth boundary** | `401`/`302 login` on protected route | No, route only touched unauthenticated |
| **Authenticated positive** | `200` with right actor/object marker | **Yes**, within that route/actor scope |
| **Authorization negative** | `403` right actor wrong object, with positive control | Yes, for that specific negative assertion only |
| **Auth failure / stale session** | `401` when test intended authenticated request | **No**, mark incomplete |
| **Blocked by rate limit** | `429` instead of needed app response | **No**, throttle down/investigate |
| **Target/server error** | `5xx` or timeout | Not counted as content coverage by default |
| **Out of scope** | Request to unauthorized host | Excluded from exercise coverage |

**"Requests sent to a route" differs from "security behavior verified."** Report both routes requested and routes with valid oracles.

## 24. ZAP Alerts: Do Not Conflate Risk, Confidence, and Coverage

ZAP includes **passive scan rules** that detect signals in headers/bodies of recorded traffic; actual output depends on ZAP version, rules/add-ons, and configuration. An alert typically includes **name/rule ID, risk, confidence, URL, parameter, evidence, description, and solution**.

### 24.1. Questions When Comparing Alerts Between A and B

1. Did both use identical ZAP version, add-ons, passive rules, and scan thresholds?
2. Do alerts share the same **HTTP origin/method/response type**?
3. In Run A, protected routes returned `401`; in B, `200` JSON. Does the rule apply to both formats?
4. Does a header appear only post-login or get rewritten by a gateway in another environment?
5. Did an alert repeat across multiple URLs due to a single root cause?
6. Does scanner-assigned risk match the actual **cookie purpose/data sensitivity/role**?
7. Did a new alert appear due to **expanded traffic coverage**, or because application code changed?

### 24.2. Example Cookie Alert Appearing Only in Run B

The toy app's `POST /login` issues a `Set-Cookie` without `Secure` over HTTP loopback. If your ZAP version/rule logs a cookie alert, **that is an artifact of the HTTP-only lab**, **not a confirmed production vulnerability**. Production deployments need HTTPS + `Secure` on auth cookies and proper session policies. **Do not block a production release over a toy-app alert count**, and do not dismiss insecure cookies on production HTTPS just because "the local demo did it too."

## 25. Wait for Passive Scan Completion Before Exporting Reports

Once HTTP clients finish sending all 5 GET requests, some messages may still sit in the **passive scan queue**. Exporting too early can undercount alerts:

1. Check passive scanning/queue status in your ZAP version's UI.
2. Wait for processing to finish or log an explicit timeout/incomplete status.
3. Reconcile the History route list against the report's scope section.
4. Verify the report records the right run ID, ZAP version, target, and actor context.
5. Save the report in authorized storage; export **redacted evidence** for submission.

**An empty queue does not prove coverage:** if no requests actually passed through the proxy, the queue is also empty. Verify **queue drained + HTTP exchange evidence + positive-control responses**.

## 26. Two-Run Comparison Table — Fill in Observed Data, Do Not Guess

The matrix below lists **expectations from demo code**; "observed" cells must be filled by learners with real evidence:

| Route | A: Anonymous Expected | B: Alice Expected | A Observed | B Observed |
|---|---|---|---|---|
| `GET /health` | `200` + health marker | `200` + health marker | ... | ... |
| `GET /api/public-catalog` | `200` catalog | `200` catalog | ... | ... |
| `GET /api/me` | `401` | `200` + Alice/blue | ... | ... |
| `GET /api/orders/order-a` | `401` | `200` + `SYNTHETIC_ORDER_A` | ... | ... |
| `GET /api/orders/order-c` | `401` | `403`, no C leak | ... | ... |

**Meaningful differences:** private responses became observable for a valid actor; the system still denies another tenant's object. **What cannot be inferred:** no SQLi, no SSRF, all authorization rules are right, production session security meets standards, or ZAP finding counts mirror total application vulnerabilities.

### 26.1. Same 5 URLs Touched, Yet Security Coverage Differs

If a dashboard counts only **URLs visited**, both A and B score 5/5. That hides the facts:

- A: private-content visibility for Alice **0/2** on `/api/me` and `/api/orders/order-a`.
- B: private-content visibility for Alice **2/2**, provided actor/marker are proven.
- A: negative authorization control for Alice→order C **NOT_ASSESSED**.
- B: negative authorization control **1/1** given a prior Alice positive control.

These ratios are **hypothetical expectations when the lab runs properly**, not measurements taken while authoring this lesson.

## 27. Defining Coverage: Counting Both Actor and Response Oracle

**Route touch coverage**:

\[
C_{\mathrm{touch}}=\frac{\text{Required GET routes sent through ZAP}}{\text{Total GET routes in inventory}}\times100\%
\]

**Authenticated positive coverage**:

\[
C_{\mathrm{auth\ positive}}=\frac{\text{Actor-route pairs with expected response and marker}}{\text{Total required positive actor-route pairs}}\times100\%
\]

**Authorization negative coverage**:

\[
C_{\mathrm{authz\ negative}}=\frac{\text{Unauthorized actor-object pairs passing denial oracle}}{\text{Total required negative pairs}}\times100\%
\]

Do not mix these numerators/denominators. In the demo, `GET /api/orders/order-c` returning `403` to Alice **passes the negative test** but must not be added to **positive private-content reads**; an anonymous `401` satisfies the auth-boundary expectation yet proves nothing about valid-session authorization.

### 27.1. Coverage Is Multi-Dimensional

A real system must account for **origin, path, method, operation, role, tenant, session state, response class, business workflow, and artifact version**. Simple toy-app metrics **do not replace OpenAPI route inventories, telemetry, or threat models** for real products.

## 28. Watch Ratio Calculations When an Actor Does Not Apply

If you compute A's **auth positive coverage** against Alice's positive test set, A scores **0/2 valid responses**, yet this is **by design because A is anonymous**, not because A "failed" its goal. A's goal is verifying **public accessibility and the authentication boundary**; B's goal is verifying **Alice's protected content and a negative control**.

Proper comparison:

| Goal | Run A Must Achieve | Run B Must Achieve |
|---|---|---|
| Proxy captures 5 GETs | 5/5 | 5/5 |
| Public response oracle | 2/2 | 2/2 |
| Anonymous boundary oracle | 3/3 `401` | Not applicable |
| Alice authenticated positive | Not applicable / 0 observed | 2/2 |
| Alice negative authorization | Not assessed | 1/1 (`403`) |
| Login/session preflight | Not run | `200` login, actor Alice |
| Scanner health | Queue drained | Queue drained |

A single combined metric saying "5/5 tests passed" hides **two distinct assertion types**. Keep **NOT_APPLICABLE** and **NOT_ASSESSED** separate to avoid artificially lowering or inflating coverage.

## 29. Decision Flowchart for Whether a DAST Run Counts as Valid

```mermaid
flowchart TD
    A["Start scan run + target identity"] --> B{"Scope, proxy, server build correct?"}
    B -- "No" --> X["BLOCKED: setup or identity"]
    B -- "Yes" --> C{"Anonymous or authenticated?"}
    C -- "Anonymous" --> D["Send public and protected GETs without cookie"]
    C -- "Authenticated" --> E["Test login + verify /api/me right actor"]
    E --> F{"Positive control succeeded?"}
    F -- "No" --> X
    F -- "Yes" --> G["Send same GET routes with cookie"]
    D --> H["History + raw HTTP status/body"]
    G --> H
    H --> I{"Expected route/actor/oracle coverage?"}
    I -- "No" --> Y["NOT_ASSESSED / INCOMPLETE"]
    I -- "Yes" --> J["Wait for passive queue completion"]
    J --> K{"Report and scanner health valid?"}
    K -- "No" --> X
    K -- "Yes" --> L["Triage alerts + compare A/B by category"]
```

**`BLOCKED` is not a `FAIL` caused by a security vulnerability**, but an indication that scan preconditions are unmet for concluding. **`FAIL`** requires evidence of a policy violation (for example, an actor receiving another tenant's data in a valid test). In the toy app, expected behavior is clean boundaries; do not try to force the scanner to emit a vulnerability just so the exercise "has a bug."

## 30. Distinguishing Passive DAST, Crawlers, and Active Scans in Practice

| Activity | Who Generates Requests? | Can Emit Extra Traffic Beyond 5 GETs? | Mandatory in Lab? |
|---|---|---|---|
| `curl` via ZAP Proxy | Learner's client | Exactly 5 GETs + login setup | **Yes** |
| ZAP passive analysis | ZAP inspecting observed messages | Does not send attack payloads just for passive rules | **Yes** |
| Browser UI walkthrough | Browser requests from interaction | May load extra JS/CSS/XHR | Optional |
| Traditional Spider | Spider discovering links | **Yes** | No |
| AJAX Spider | Browser-driven crawler creating interactions | **Yes** | No |
| Active Scan | Scanner sending payloads per policy | **Yes, can cause side effects** | **No** |
| API security regression tests | Test harness running assertions | Per test plan | Optional authorized extension |

**ZAP Baseline** typically combines a **spider to collect traffic** with **passive scanning to analyze it**, not "0 requests" as the word passive might mislead beginners to think. For a controlled comparison experiment, **five fixed GETs** isolate auth differences far better than letting two crawlers explore routes differently across states and comparing raw alert counts.

### 30.1. Why Is Active Scan Not Required?

The learning goal is **auth/session coverage**, not firing exploitation payloads. Extending to active DAST requires **explicit scope, timeboxing, rate caps, endpoint exclusions, fixture resets, account protection, and target owner approval**. Never run active scans on production/third parties just because ZAP has the button.

## 31. Optional: Configuring a ZAP Context and "Spider as User"

After mastering the two manual runs, learners can explore **authenticated crawling** in ZAP within a **separate context**:

1. Create a context containing origin `http://127.0.0.1:8765` and exact permitted paths.
2. Select **cookie-based HTTP session management** or your ZAP version's equivalent.
3. Configure the **authentication method** per ZAP capabilities: for the toy app, login is `POST /login` using form fields `username` and `password`. Some versions/UIs require request templates, login indicators, or scripts depending on app design.
4. Create user `alice-blue` with **synthetic credentials**, limiting secret storage to the test project.
5. Define a **logged-in indicator** from `GET /api/me` containing actor Alice, and a **logged-out indicator** from `401 AUTH_REQUIRED`; verify how ZAP applies indicators in that auth context.
6. Verify a **real authenticated request** receives marker A before crawling as the user.
7. Only with crawl permission, use **Spider as User** or an appropriate Automation Framework job, setting route excludes and a request budget.
8. Record spider requests **separately** from the core 5-GET lab set; do not compare counts directly when the traffic mix differs.

**Option names and authentication plugin/job schemas vary by ZAP version.** This is a **conceptual workflow to verify on your installed build**, not an auto-working config. If stable auth setup is unavailable, **keep the core exercise using curl via the proxy**—it still generates authenticated HTTP traffic for ZAP passive analysis.

### 31.1. A Common Mistake with "Spider as User"

ZAP has a username configured in the context, yet every request to the protected API actually gets `401`/redirect. The crawler may report "spidered 25 URLs," yet provides **zero proof protected content was assessed**. Always confirm a **positive-control response with the right actor/marker**, not just the "as user" label.

## 32. What to Watch Out for When Using a Browser Instead of curl?

ZAP can launch a test browser; if doing so:

- The browser must route through **the right proxy listener**, never your personal profile.
- Cookie jars/sessions belong to the **browser profile**, not automatically synced with curl's cookie jar.
- With real HTTPS, trust the **ZAP CA only inside the test profile**; never disable certificate verification.
- **Service workers, HTTP caches, and client-side routing** can keep requests off the wire and out of ZAP History.
- Browsers may auto-fetch external assets/CDNs/SSO out of scope; never active-scan those hosts.
- Login may trigger extra requests/redirects, so separate **auth setup traffic** from route comparisons.
- After login, verify **GET /api/me** and the right marker, not just "the UI shows the username."

For this local lab, curl keeps the **GET set, actor, and request count fixed**, making comparison tables clean. Browsers suit later SPA/CSRF/SSO workflows, though recording becomes more complex.

## 33. Trying a Second Role: Carol to Catch Cross-Tenant Session Mixups

This is a safe extension in the **local toy app**, using no real accounts:

```bash
# C1. Log Carol in through proxy into a DIFFERENT cookie jar.
curl -sS --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  --cookie-jar ./carol-lab.cookies \
  --data-urlencode "username=carol-red" \
  --data-urlencode "password=lab-only-carol" \
  http://127.0.0.1:8765/login

# C2. Positive control: order C belongs to Carol -> 200 + marker C.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./carol-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-c

# C3. Negative control: Carol does not own order A -> 403.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./carol-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-a
```

| Actor | Own Order | Other-Tenant Order | What It Proves in Lab |
|---|---|---|---|
| Alice/blue | A: `200` + marker A | C: `403` | Alice's guard |
| Carol/red | C: `200` + marker C | A: `403` | Carol's guard |

Never swap or overwrite `alice-lab.cookies` with `carol-lab.cookies`. If two actors share one cookie jar, you may think you are testing Alice while the last token actually belongs to Carol; that is **test contamination**, not a product vulnerability. Record the exact run ID, actor, and separate cookie jar reference (never the token).

## 34. Multi-Actor Coverage Matrix and Status Classification

| Route / Actor | Anonymous | Alice/blue | Carol/red |
|---|---|---|---|
| `GET /health` | `200` public | `200` public | `200` public |
| `GET /api/public-catalog` | `200` public | `200` public | `200` public |
| `GET /api/me` | `401` | `200` Alice | `200` Carol |
| `GET /api/orders/order-a` | `401` | `200` A | `403` |
| `GET /api/orders/order-c` | `401` | `403` | `200` C |

**A real security regression plan** must also cover **method-level/field-level controls** (PATCH price, owner fields...), workflow states, concurrency issues, and business policies where relevant; the toy app lacks those endpoints, so never mark them PASS.

## 35. False Negative Due to Missing Auth: Structured Scenario

**Hypothetical scenario:** A scanner runs unauthenticated DAST; `/api/orders/order-a` returns `401`, and ZAP produces zero alerts on order responses. The report reads "Orders API: 0 vulnerabilities."

**Where did this go wrong?**

1. The route was **touched**, yet **order data/responses were never seen**.
2. Without an auth session, `Cache-Control` and private order bodies were unseen, so object fields could not be assessed.
3. A passive scanner does not automatically become Alice merely by seeing `/api/orders/order-a`.
4. Zero alerts can stem from **lack of observation opportunity**, not proof of a clean API.
5. Even when authenticated, reading only the owner's response still leaves negative authorization controls and business logic untested.

**Right conclusion:** `protected_content_not_assessed_as_authenticated`; plan Run B with test actors, routes/roles, and positive controls.

## 36. False Assurance from "Login Succeeded" Without Session Reuse

A common automation bug:

```text
POST /login               -> 200 {"login":"ok","actor":"alice-blue"}
GET /api/me               -> 401 {"error":"AUTH_REQUIRED"}
GET /api/orders/order-a   -> 401 {"error":"AUTH_REQUIRED"}
Scanner says: Authenticated scan completed
```

This is **not authenticated coverage** because post-login requests did not store or send a valid session. Possible causes:

- Client failed to save `Set-Cookie`.
- Cookie `Domain/Path/SameSite/Secure` did not match the browser/test URL.
- Auth token is stored elsewhere, and `Authorization` headers were not attached.
- Session expired, rotated, or server restarted.
- ZAP auth verification indicators were misconfigured.
- Authentication method ran only on the login route and was not applied to the crawler.
- SSO redirect returned a `200` HTML login page instead of API JSON.

**The sample curl commands use `--cookie-jar` on login and `--cookie` on GET** to make session handling explicit. Conclusions must rely on **response actor + marker**, not a tool's "authenticated" label.

## 37. False Positives When Comparing Alerts: Different Routes and Data

Suppose Run B has more alerts than Run A:

| Observation | Reasonable Hypothesis | What to Check |
|---|---|---|
| B has a cookie alert from `POST /login` | Run A created no session cookie | Is the cookie sensitive, what are HTTPS/flags? |
| B has an alert on private JSON response | A only saw a different `401` response | Raw HTTP and data classification |
| B has fewer alerts than A | A hit different HTML login/public pages | MIME types, route mix, filters, rule exclusions |
| B has many instances of the same rule | Same middleware config affects many routes | Deduplicate by root cause |
| A has no authorization alerts | Passive scan does not compare actor/object | Needs separate negative-control API tests |
| B has FPs from simulated responses | Toy app/headers do not represent production | Triage by environment; do not close blindly |

**Risk** is assigned by the scanner rule; **confidence** reflects rule certainty in detection; **business impact** requires evaluating real data, accounts, and workflows. Never turn "5 High vs 2 Medium" into a DAST efficacy ratio without root-cause triage and coverage.

## 38. Zero Alerts in Both Runs Can Still Be a Valid Learning Outcome

A report like the following can be **completely valid**:

| Field | Anonymous | Authenticated Alice |
|---|---|---|
| ZAP passive queue | Complete | Complete |
| Required GET requests | 5/5 observed | 5/5 observed |
| Public responses | 2/2 expected | 2/2 expected |
| Protected positive responses | 0/2, expected anonymous | 2/2 |
| Cross-tenant negative controls | Not assessed | 1/1 |
| ZAP alerts | 0 observed | 0 observed |

**Only write "0 alerts in the observed messages/rules,"** never "0 vulnerabilities in the application." This exercise is about **differences in observation scope and auth control**, not a test requiring a quota of alerts.

## 39. Run Manifest: Keeping Both Runs Comparable and Auditable

Create a manifest template for each run. The example below is an **illustrative internal schema**, not ZAP's native JSON format:

```yaml
# Example filled with HYPOTHETICAL data, not an actual scan report.
experiment_id: dast-auth-comparison-lab
target:
  origin: "http://127.0.0.1:8765"
  application: "python-stdlib-toy-app"
  source_revision: "<LOCAL_LAB_SOURCE_REVISION_OR_HASH>"
  runtime_identity: "<SAME_SERVER_PROCESS_BOTH_RUNS>"
tool:
  scanner: OWASP_ZAP
  version: "<PINNED_ZAP_VERSION>"
  mode: "intercepting-proxy-plus-passive"
  proxy: "127.0.0.1:8080"
  active_scan: false
run_a:
  id: DAST-ANON-01
  actor: anonymous
  required_get_routes: 5
  authenticated_requests: 0
  auth_boundary_expected: ["/api/me", "/api/orders/order-a", "/api/orders/order-c"]
run_b:
  id: DAST-ALICE-01
  actor: alice-blue
  test_cookie_jar_ref: "<PRIVATE_LOCAL_TEST_JAR>"
  required_get_routes: 5
  auth_preflight: "POST /login then GET /api/me"
  expected_positive_markers: [alice-blue, SYNTHETIC_ORDER_A]
  expected_negative_control: "GET /api/orders/order-c -> 403"
required_for_both:
  - "record exact method/status/body oracle"
  - "verify proxy History has all required messages"
  - "verify passive queue drained before report"
  - "redact session cookies and credentials"
observed_results: "<FILL_ONLY_AFTER_REAL_LAB>"
```

**Never put passwords/tokens in the manifest.** When adapting to CI-built staging, replace `source_revision` with the **full Git SHA**, adding **immutable artifact digest/config revision** and scan/deployment identities. If two runs hit **different images/configs**, findings differences cannot be attributed solely to authentication.

## 40. Recording Each HTTP Observation Instead of Just "Run Succeeded"

Each observation row should contain:

| Field | Synthetic Example | Why Needed |
|---|---|---|
| `run_id` | `DAST-ALICE-01` | Separates the two runs |
| `actor` | `alice-blue` | Who holds the session? |
| `route_method` | `GET /api/orders/order-a` | Compares exact behavior |
| `expected_status` | `200` | Test oracle |
| `actual_status` | `200` | Avoids guessing from route name |
| `expected_marker` | `SYNTHETIC_ORDER_A` | Proves data belongs to right actor |
| `marker_observed` | `true` | Not just counting 200s |
| `auth_valid` | `true` | Separates 401 from session failure |
| `zap_history_ref` | `private-history-1042` | Traceable evidence |
| `passive_queue_done` | `true` | Report was not exported early |
| `classification` | `AUTHENTICATED_POSITIVE` | Prevents coverage miscounting |

Store **redacted requests/responses** in authorized storage, not public screenshots or raw HARs. Locally, you can note entries from the ZAP window; in real CI, event/response parsers must be validated against a versioned schema.

## 41. Comparison Result JSON — Illustrating Automation

An internal evaluation system might consume data like:

```json
{
  "experimentId": "dast-auth-compare-01",
  "target": "http://127.0.0.1:8765",
  "sameApplicationRevision": true,
  "runs": [
    {
      "runId": "DAST-ANON-01",
      "actor": "anonymous",
      "observedRequiredGetRoutes": 5,
      "totalRequiredGetRoutes": 5,
      "publicAssertionsPassed": 2,
      "publicAssertionsRequired": 2,
      "anonymousBoundaryAssertionsPassed": 3,
      "anonymousBoundaryAssertionsRequired": 3,
      "privatePositiveAssertions": "NOT_APPLICABLE",
      "passiveQueue": "complete",
      "alerts": "OBSERVE_NOT_PRESCRIBED"
    },
    {
      "runId": "DAST-ALICE-01",
      "actor": "alice-blue",
      "observedRequiredGetRoutes": 5,
      "totalRequiredGetRoutes": 5,
      "publicAssertionsPassed": 2,
      "publicAssertionsRequired": 2,
      "privatePositiveAssertionsPassed": 2,
      "privatePositiveAssertionsRequired": 2,
      "crossTenantNegativeAssertionsPassed": 1,
      "crossTenantNegativeAssertionsRequired": 1,
      "passiveQueue": "complete",
      "alerts": "OBSERVE_NOT_PRESCRIBED"
    }
  ],
  "evaluation": "EXPECTED_IF_REAL_OBSERVATIONS_MATCH"
}
```

**The JSON above is sample data to teach the schema, not JSON output generated by ZAP.** Do not feed it straight into release policies without HTTP evidence, tool health, provenance, and approval; in real systems, booleans/counters must be derived from **verified events**, never hand-typed.

### 41.1. Comparing Real Differences While Preserving Denominators

If both A and B touch 5 GETs, do not say B has "+40% coverage" solely for seeing 2 new private responses without defining the denominator. Report **"Authenticated positive: A not applicable/0 observed, B 2/2"**; **"Anonymous boundary: A 3/3, B not applicable"**; and **"Cross-tenant negative: B 1/1."** Report **numerators and total assertions** so readers do not misread percentages.

## 42. Moving from Toy App to Real Applications

In real systems, authentication is typically more complex than HTML forms/cookies:

- **Bearer tokens/OAuth/OIDC:** tokens have expiration, audience, scopes, refresh, and IdPs.
- **SSO redirects:** login flows may leave scope for external hosts; never active-scan an IdP unprompted.
- **CSRF tokens:** state-changing methods require token/origin checks, some single-use.
- **MFA:** requires owner-approved test identity mechanisms, never bypassing production security.
- **SPA frontends:** authenticated API calls fire only after rendering/interaction; simple spiders miss them.
- **GraphQL:** one URL hosts many operations; measure operation+role coverage, not paths alone.
- **WebSockets:** handshakes and message frames require separate verification, not assumed covered by HTTP passive rules.
- **Multi-tenant:** isolate accounts/session jars/fixtures and verify object/field ownership.
- **Caching:** gateways/CDNs may serve wrong personalized responses across cookies/headers.

**Never copy real credentials into ZAP contexts, curl command history, or repositories.** Use CI secret stores, ephemeral test identities, TLS validation, and least privilege. For multi-account DAST, maintain an **actor × tenant × method × object × business state** matrix.

## 43. CI/CD: Turning Both DAST Runs into Gated Pipeline Stages

A sound workflow:

```mermaid
flowchart TD
    A["Build commit SHA + immutable test artifact"] --> B["Deploy isolated staging + fixtures"]
    B --> C{"Target identity and health PASS?"}
    C -- "No" --> X["BLOCKED - environment"]
    C -- "Yes" --> D["Run anonymous bounded traffic through ZAP"]
    D --> E{"Public + auth-boundary coverage sufficient?"}
    E -- "No" --> Y["BLOCKED / NOT_ASSESSED"]
    E -- "Yes" --> F["New clean authenticated test session"]
    F --> G["Login test actor + /api/me positive control"]
    G --> H{"Actor/session confirmed?"}
    H -- "No" --> Y
    H -- "Yes" --> I["Run same route set + negative authorization checks"]
    I --> J{"Oracles and passive queue sufficient?"}
    J -- "No" --> Y
    J -- "Yes" --> K["Normalize and triage scanner/test findings"]
    K --> L{"Confirmed blocking violation?"}
    L -- "Yes" --> M["FAIL + owner + remediation"]
    L -- "No" --> N["PASS scoped DAST stage + retain evidence"]
    N --> O["Combine Semgrep/CodeQL + broader tests"]
```

**PASS on a scoped DAST stage does not certify the whole application safe.** A pipeline may still require CodeQL/Semgrep SAST, dependency checks, multi-role authorization regressions, authorized active checks, risk acceptance reviews, and release approvals.

### 43.1. Why Fail Closed When Login Fails?

If CI treats `401` from a protected endpoint as "not vulnerable" and still PASSES, an SSO/session regression would break all authenticated checks while making the pipeline **look cleaner**. When auth preflight fails, record **BLOCKED_AUTH**, never letting disappearing findings pass as fixes.

## 44. Gate Policy Pseudocode for Two Runs

```python
# CONCEPTUAL POLICY, not Python executed in this exercise.
def evaluate(anonymous, alice, required):
    if not anonymous["scanner_ok"] or not alice["scanner_ok"]:
        return "BLOCKED_SCANNER"
    if anonymous["target_digest"] != alice["target_digest"]:
        return "BLOCKED_ARTIFACT_MISMATCH"
    if not anonymous["queue_drained"] or not alice["queue_drained"]:
        return "BLOCKED_PASSIVE_QUEUE"
    if anonymous["history_required_get_count"] != 5:
        return "BLOCKED_ANON_COVERAGE"
    if alice["history_required_get_count"] != 5:
        return "BLOCKED_AUTH_COVERAGE"
    if not anonymous["public_oracles_ok"]:
        return "BLOCKED_PUBLIC_RESPONSE"
    if not anonymous["all_protected_denied_without_cookie"]:
        return "FAIL_AUTHENTICATION_BOUNDARY"
    if not alice["login_validated_with_actor_marker"]:
        return "BLOCKED_AUTH_SETUP"
    if not alice["owner_private_positive_oracles_ok"]:
        return "BLOCKED_OR_FAIL_REQUIRES_TRIAGE"
    if not alice["cross_tenant_negative_oracle_ok"]:
        return "BLOCKED_OR_FAIL_REQUIRES_TRIAGE"
    if required["confirmed_blocking_vulnerabilities"]:
        return "FAIL"
    return "PASS_SCOPED_DAST"
```

**Limitations of the pseudocode:** it assumes all booleans/counters have already been **verified against raw HTTP, scope, actor, and deployment**, and does not perform discovery or authentication itself. In real apps, if a positive response contains another tenant's marker, that can be a **confirmed authorization issue** requiring FAIL; if the test session expired, that is **BLOCKED**. Classify root causes rather than masking discrepancies under generic return codes.

## 45. Explaining Result Differences to the Development Team

When reporting, explain concisely:

> The anonymous run observed 2 public responses and 3 authentication-denied responses, with no visibility into Alice's private responses. The authenticated run passed its login positive control, observed 2 protected positive responses for Alice, and verified one cross-tenant denial between Alice and Carol. Both runs used the same toy-app revision and passive rules. The difference lies in **observation visibility granted by authentication**, and does not conclude the system does or does not contain every possible vulnerability.

In real systems, include **security impact**, case IDs, evidence refs, and remediation owners for valid findings. Never share raw bearer tokens; describe data via classification and approved markers.

### 45.1. When Authenticated Scanning Finds More Alerts

This may reflect **expanded attack surface**, not an application suddenly becoming less secure. Use the data to prioritize:

1. Which alerts appear only on post-login private HTML/JSON?
2. Does the finding involve user data, tokens, or accounts?
3. Do alerts repeat across multiple endpoints from the same root cause?
4. Does Semgrep/CodeQL SAST pinpoint where the header/SQL/DOM sink originates?
5. Are there safe test/reproducers and fix verifications on the exact artifact?

Do not use **alerts per run** as a true vulnerability rate when two runs contain different HTTP message counts.

## 46. Combining SAST with Two DAST Runs Without Conflating Capabilities

**Semgrep/CodeQL** analyze source code for patterns or dataflow paths; **ZAP** observes runtime responses. Questions split cleanly:

| Observation | What DAST Must Prove | What SAST Should Inspect |
|---|---|---|
| Anonymous gets `401` on `/api/orders/order-a` | Auth boundary in that specific runtime | Middleware/security filters attached to the route |
| Alice sees exact order A | Right session/actor/tenant, body marker | Data access/query guards enforcing owner |
| Alice gets `403` on order C | No marker leak and no state change | Authorization checks not bypassed |
| Private response lacks cache policy | Actual post-login headers, data sensitivity | Cache/security header config in app/gateway |
| Session cookie lacks flags | `Set-Cookie` on login response, HTTPS context | Session config and proxy rewrites |
| Risky source path yet ZAP stays silent | Did DAST actually call the valid route/sink? | Semgrep rule/CodeQL source-to-sink & reachability |

**Do not treat the toy Python server as a real Semgrep/CodeQL benchmark**: tools do not necessarily have rules emitting findings on this safe demo, and target modules may be Java/Spring. The point is **comparing two evidence forms and verification paths**. In real CI, keep source SHA/rulepacks consistent with target artifact digests.

## 47. Troubleshooting: Symptoms, Causes, and Safe Actions

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `curl` reports connection refused on `8765` | Python demo server not running/wrong port | Check server terminal, test `GET /health` directly |
| `curl` reports connection refused on `8080` | ZAP listener off/wrong port | Check Proxy listener; do not open to Internet |
| Response arrives yet ZAP History empty | Loopback bypass or direct request | Pass `--proxy` and `--noproxy`, check History filters |
| Anonymous order returns `200` marker A | Cookie sent accidentally or wrong app version | Inspect raw request Cookie and source/server process |
| Login returns `401` | Wrong username/password or URL/method | Verify synthetic credentials/`POST /login` |
| Login `200` yet `/api/me` `401` | Cookie jar not saved/sent, or server restarted | Check `--cookie-jar`/`--cookie` and actor preflight |
| Alice order A returns `403` | Token belongs to Carol or wrong ownership map | Check `/api/me` and separate cookie jars |
| Alice order C returns `200` marker C | May be using Carol's session or app authz regression | Check actor, process version, negative-control evidence |
| History present yet few alerts | Passive rules/version/response types or low coverage | Wait for queue, inspect rule config and raw HTTP |
| `0 alerts` while queue pending | Report exported too early | Wait for queue or mark incomplete |
| Repeated `429`/`503` or timeouts | Overload, rate limit, or target error | Stop raising load, check health and budget |
| Real HTTPS browser/curl hits cert error | Test CA untrusted or upstream chain broken | Use test truststore, never `-k`/disable verify |
| Spider logs many URLs yet protected all `401` | Invalid auth context | Verify positive-control actor marker before spidering |
| Reports mix Alice/Carol | Shared ZAP session, cookie jar, or unclear run ID | Isolate runs, check timestamps and provenance |
| Lab after restart returns `401` for old cookie | Toy app keeps sessions in RAM only | Re-login via ZAP; start new run if needed |
| `python3` not found | Different Windows launcher/install | Use `py -3` or managed Python 3 |

**Diagnostic order:** (1) right process/port; (2) request routed via ZAP; (3) right actor; (4) right route/status/body; (5) queue/report; (6) alerts. Never tweak multiple layers randomly at once; verify each step with evidence.

## 48. Exercise Grading Rubric

| Category | Illustrative Weight | Pass Criterion |
|---|---:|---|
| Scope and data safety | 15 pts | Local only, synthetic accounts, no leaked tokens |
| Setup/scan health | 15 pts | ZAP proxy History has exact 5 GETs/run, passive queue complete |
| Anonymous evidence | 15 pts | 2 public `200`, 3 protected `401`; unauthenticated requests |
| Authenticated evidence | 20 pts | Valid login/`/api/me`; Alice order A `200` marker A |
| Authorization negative | 10 pts | Alice→Carol order `403` without marker C |
| Coverage/alert interpretation | 15 pts | Clear denominators, risk/confidence, no inferring 0 alerts |
| Conclusions and improvements | 10 pts | Distinguishes scope, SAST/DAST, CI/CD gate, and cleanup |
| **Total** | **100 pts** | Learning rubric, not organizational policy |

**Do not deduct points because a tool did not emit a fixed alert** if the learner proved exact traffic, queue completion, coverage, and bounded conclusions. Conversely, screenshots containing real cookies/tokens—even from the lab—must be addressed to avoid unsafe reporting habits.

## 49. Variant Exercise A: Deliberately Omitting a Cookie on One GET to Test Trust

**Goal:** recognize the false assumption "log in once and every subsequent request is authenticated."

### 49.1. Practice in the Toy Lab

1. Log Alice in with command B0 and verify `GET /api/me` **with cookie** returns `200`.
2. Send `GET /api/orders/order-a` **without `--cookie`** through ZAP (like A4).
3. Observe `401 AUTH_REQUIRED` on the new request.
4. Record two exchanges with the same host/method/path yet **different request auth states**.
5. Put the event into the matrix; do not count the cookieless request toward Alice's positive coverage.

**Expected conclusion:** Run B is complete only when all required requests send valid sessions; an intentional `401` for debugging **is not a server security failure** and does not prove vulnerabilities are absent.

### 49.2. Acceptance Criteria

Explicitly record `expected 401 from deliberately unauthenticated request`, actor/session state, and why it **must not** be used as evidence that DAST deeply tested the private endpoint.

## 50. Variant Exercise B: Adding Carol and Comparing Two Negative Controls

**Goal:** prove actor identity is part of the oracle.

1. Using a separate `carol-lab.cookies`, log Carol in with synthetic credentials.
2. Read order C; confirm `SYNTHETIC_ORDER_C` and tenant red.
3. Using **the same Carol cookie**, read order A; confirm `403` and no marker A.
4. Compare against Alice positive A and negative C.
5. Explicitly state **two actors/tenants were tested**; do not conclude every role is verified.
6. If cookie jars got mixed up, log a **test setup error**, not a premature vulnerability ticket.

**Extension question:** If an endpoint returns `200` yet the body is a JSON error like `{"error":"AUTH_REQUIRED"}`, what should coverage rely on? Answer: **content type, body schema, actor/object markers, and authorization oracles**, not status alone.

## 51. Variant Exercise C: Analyzing Reports with Different Alert Counts

**Hypothetical** data, not actual ZAP output:

| Run | HTTP Messages in Scope | Private Valid Responses | Alert Occurrences | Unique Reviewed Issues |
|---|---:|---:|---:|---:|
| Anonymous | 5 | 0 | 1 | Unreviewed |
| Alice | 6 (incl. login) | 2 | 4 | Unreviewed |
| Carol | 3 (login + 2 orders) | 1 | 2 | Unreviewed |

**Tasks:**

1. Can you conclude "Alice has 4 vulnerabilities, anonymous has 1"?
2. Why do differing HTTP message counts affect alert counts?
3. Which alerts might relate to login/cookie responses vs order content?
4. Name at least three fields to read from an alert when reviewing.
5. If Alice's ZAP report was exported while the passive queue was still pending, is the number 4 reliable?
6. Order next priorities: auth verification, coverage, raw evidence, risk review, or adjusting severity by count?

### 51.1. Suggested Answer

You **cannot** treat raw alert occurrences as root-cause or vulnerability counts. Alice has login and private responses that anonymous lacks; the same rule can repeat across URLs. Inspect **rule ID, URL/method, evidence, risk/confidence, actor, response type, and data sensitivity**, then deduplicate/triage. A pending queue means incomplete results; before assigning severity, verify **scan health and coverage**, then assess each finding by impact.

## 52. Gherkin: Acceptance Criteria for Both DAST Runs

```gherkin
Feature: Comparing anonymous and authenticated DAST on local lab

  Scenario: Proxy is not bypassed for local requests
    Given ZAP proxy listener runs at 127.0.0.1:8080
    And demo app runs at 127.0.0.1:8765
    When test client calls GET /health through ZAP
    Then ZAP History has a new HTTP exchange with matching origin and method
    And response contains SYNTHETIC_HEALTH_OK

  Scenario: Anonymous observes public content
    Given no lab_session Cookie in the request
    When client calls GET /api/public-catalog
    Then response is 200 and contains public catalog
    And route is counted toward public coverage

  Scenario: Anonymous does not see private order data
    Given client is not logged in and has no lab_session cookie
    When client calls GET /api/orders/order-a
    Then response is 401 with AUTH_REQUIRED
    And does not contain SYNTHETIC_ORDER_A
    And order content is recorded as NOT_ASSESSED_AS_AUTHENTICATED

  Scenario: Login success alone does not verify authenticated scan
    Given client sent POST /login with synthetic Alice credentials
    When client calls GET /api/me with a valid cookie jar
    Then response is 200 and actor equals alice-blue
    And only then is authenticated route coverage evaluated

  Scenario: Alice views her authorized order
    Given Alice has a valid session and passing positive control
    When Alice calls GET /api/orders/order-a
    Then response is 200
    And body contains SYNTHETIC_ORDER_A
    And contains no red-tenant data

  Scenario: Alice cannot read Carol's order
    Given Alice is verified by actor marker
    When Alice calls GET /api/orders/order-c
    Then response is 403
    And does not contain SYNTHETIC_ORDER_C
    And test is recorded as a negative authorization assertion

  Scenario: Omitted cookie jar leaves authenticated route unassessed
    Given Alice logged in on a separate request
    When client sends GET /api/orders/order-a without a cookie
    Then response is 401
    And this request is not counted as Alice authenticated positive coverage

  Scenario: Passive scan queue must complete
    Given both runs recorded all required HTTP exchanges
    And ZAP passive scan queue still has pending messages
    When learner prepares to export report
    Then report is marked INCOMPLETE or awaits completion per timeout policy
    And zero vulnerabilities are not inferred from an incomplete report

  Scenario: Zero alerts can still yield valid coverage conclusions
    Given scan health and required routes for both runs PASS
    And there are no ZAP passive alerts
    When learner writes conclusion
    Then conclusion refers only to observed rules and traffic
    And does not claim the entire application is free of vulnerabilities

  Scenario: Authenticated run must not execute on a different artifact
    Given anonymous run uses app revision r1
    And authenticated run uses app revision r2
    When comparing differences between runs
    Then system records ARTIFACT_MISMATCH
    And does not attribute all differences to authentication state

  Scenario: CI does not fail-open when login test fails
    Given positive control GET /api/me returns 401 in authenticated run
    When release gate evaluates mandatory security results
    Then authenticated stage returns BLOCKED_AUTH
    And gate does not PASS due to zero alerts on private endpoints

  Scenario: Session artifacts handled properly after lab
    Given Alice and Carol cookie jars contain test session tokens
    When learner finishes lab
    Then cookie jars and ZAP projects with raw secrets are deleted or protected per policy
    And no secrets are committed to the repository
```

**Gherkin defines unexecuted acceptance criteria**, needing step definitions, request adapters, expected markers, and report parsers matching tool versions. Never report "12 scenarios PASSED" if the learner has not actually run verification.

## 53. Revoking Test Sessions and Cleaning Up Data After the Lab

Even though accounts are synthetic, practice proper sensitive-data hygiene:

1. Stop sending requests and verify the **passive queue** finished or was logged incomplete.
2. Check where files reside: `alice-lab.cookies`, `carol-lab.cookies`, and ZAP project/report exports.
3. Record conclusions/matrices with **cookie values redacted** before sharing.
4. If using a **temporary ZAP session**, close it per policy; if saved, protect/delete per retention.
5. Shut down the toy Python process in its terminal cleanly.
6. Once the server stops, RAM session tokens lose validity; still never leave raw cookie jars in public places.
7. Delete cookie jar files **only inside the verified lab directory**; never use broad wildcard deletions.
8. If using a test browser, delete/close the profile or clear cookies and cache per policy.
9. No CA was imported in this HTTP loopback lab; in separate HTTPS labs, revoke **test CA trust** from the profile where imported.
10. Confirm no commands, data dumps, or demo tokens were accidentally committed to the repository.

### 53.1. Cookie Jar Cleanup Examples by Shell

```bash
# Bash/Linux/macOS: run only in the path-verified lab directory.
rm -f -- ./alice-lab.cookies ./carol-lab.cookies
```

```powershell
# Windows PowerShell: delete only the two exact synthetic cookie jar files.
Remove-Item -LiteralPath ".\alice-lab.cookies" -ErrorAction SilentlyContinue
Remove-Item -LiteralPath ".\carol-lab.cookies" -ErrorAction SilentlyContinue
```

**Do not execute these cleanup commands while authoring documentation.** They are for learners practicing **after verifying their working directory**. Never delete entire home/profile directories, other people's sessions/projects, or unapproved audit-retention data.

## 54. One-Page Conclusion Template for Learner Submission

A clear report can follow this layout (fill-in template, **never treat as executed results**):

```text
OBJECTIVE
  Compare HTTP responses observed by DAST when anonymous
  versus using alice-blue's synthetic session.

TARGET AND TOOLS
  Target: http://127.0.0.1:8765 (local Python lab)
  ZAP: <version> | Proxy: 127.0.0.1:8080
  Run IDs: DAST-ANON-01 and DAST-ALICE-01
  Same app revision/process: <validated yes/no>

ANONYMOUS
  Required GET requests observed: <n>/5
  Public responses passed: <n>/2
  Protected 401 boundaries passed: <n>/3
  Passive queue: <complete/incomplete>

AUTHENTICATED ALICE
  Login POST /login: <status, actor>
  Positive GET /api/me: <status, actor>
  Private positive GET /api/orders/order-a: <status, marker>
  Negative GET /api/orders/order-c: <status, no marker C?>
  Required GET requests observed: <n>/5
  Passive queue: <complete/incomplete>

ALERT TRIAGE
  Rule/evidence (if any): <redacted references>
  Findings/FP/NEEDS_REVIEW: <actual disposition>
  Do not infer exploitation from a passive alert alone.

CONCLUSION AND LIMITATIONS
  Difference in authenticated route visibility: <verified evidence>
  Not assessed: other roles, methods, active vulnerabilities, business flows
  Next tests: API authorization matrix, SAST Semgrep/CodeQL, CI regression
  Cleanup: <cookie jars/session/CA if used>
```

If traffic cannot pass through the proxy or login fails, submit an **incomplete-preconditions report with reason `BLOCKED`** instead of filling expected results into "observed" fields. Learners must clearly separate **expected**, **observed**, and **inferred** in every claim.

## 55. Detailed Acceptance Checklist

### 55.1. Safety and Preparation

- [ ] Uses only local `127.0.0.1` server or owned/authorized staging.
- [ ] No personal data, customer accounts, or production passwords used.
- [ ] Understood toy app is not secure production deployment code.
- [ ] ZAP Proxy listener bound to loopback on the right port.
- [ ] No out-of-scope active scan/fuzzer enabled.
- [ ] No shell/script scanning multiple hosts or bypassing quotas.
- [ ] Both runs use the same source/app process and rule configuration.
- [ ] Both ZAP sessions/run IDs isolated so reports do not mix.
- [ ] Plan exists to delete or protect cookie jars, History, and report exports.

### 55.2. Anonymous Results

- [ ] All five required GET requests passed through **ZAP History**, no bypass.
- [ ] Anonymous requests have no `lab_session` or auth headers.
- [ ] `GET /health` returns `200` with right marker.
- [ ] `GET /api/public-catalog` returns `200` with right public payload.
- [ ] `GET /api/me` returns `401 AUTH_REQUIRED`.
- [ ] `GET /api/orders/order-a` returns `401` and no marker A.
- [ ] `GET /api/orders/order-c` returns `401` and no marker C.
- [ ] `401` not described as complete testing of private business flows.
- [ ] Scan health/queue completed or logged incomplete.

### 55.3. Authenticated Alice Results

- [ ] `POST /login` response matches test user Alice.
- [ ] `alice-lab.cookies` contains only test session and stays private.
- [ ] `GET /api/me` returns actor `alice-blue`/tenant blue.
- [ ] Both public routes still return expected responses.
- [ ] `GET /api/orders/order-a` returns `200` with `SYNTHETIC_ORDER_A`.
- [ ] `GET /api/orders/order-c` returns `403` and lacks `SYNTHETIC_ORDER_C`.
- [ ] `403` backed by valid Alice positive control, not confused with `401`.
- [ ] Five GET requests on the same route set as anonymous recorded.
- [ ] Scan queue completed; no timeouts/rate limits skewed coverage.
- [ ] Protected requests accurately classified as authenticated/denied.

### 55.4. Reading Alerts and Comparing

- [ ] Both runs used identical ZAP version/passive rules/thresholds.
- [ ] App not concluded safe just because anonymous run had `0 alerts`.
- [ ] When comparing alerts, inspected rule ID/risk/confidence/URL/evidence.
- [ ] Duplicate occurrences not counted as distinct logic flaws.
- [ ] Missing `Secure` on cookie in HTTP toy lab understood in lab context.
- [ ] Passive DAST not claimed to run negative authorization tests automatically.
- [ ] Public response coverage measured separately from authenticated/private coverage.
- [ ] Denominators provided for actor-route positive and negative pairs.
- [ ] Unobserved routes/roles/methods marked `NOT_ASSESSED`.
- [ ] Login/proxy failures reported as `BLOCKED`, not PASS.
- [ ] Violations distinguish security FAIL from setup/scan health errors.

### 55.5. CI/CD, Evidence, and Cleanup

- [ ] Report includes run ID, target identity, actor, tool version, scan mode.
- [ ] Artifact/source digest held identical in comparison, or differences noted.
- [ ] HTTP History screenshots/logs redact cookies and credentials.
- [ ] No raw tokens in Git, PR comments, or public artifacts.
- [ ] CI policy requires positive controls and route coverage.
- [ ] Tool errors/incomplete passive queues never converted to `0 findings`.
- [ ] Limitations stated: GET-only and demo session, not full SQLi/XSS/SSRF testing.
- [ ] Follow-up checks proposed with Semgrep/CodeQL and API security tests.
- [ ] Synthetic cookie jars deleted/protected per policy.
- [ ] Python lab server stopped; ZAP project closed/protected.
- [ ] If a test browser and CA were used for a separate HTTPS lab, trust cleaned up.
- [ ] Final conclusion states **observed evidence**, never presenting assumptions as real results.

## 56. Summary

**Running unauthenticated DAST and comparing with authenticated DAST** teaches a practical rule: **DAST results are bounded by what the scanner or test client actually reaches.** On the same application, anonymous traffic observes public content and `401`s on protected routes, whereas a validly logged-in actor observes private responses, security headers/cookie state, and specific authorization checks. **Identical visited URLs do not imply identical security coverage.**

The local lab provides **a Python standard-library toy server**, synthetic Alice/Carol accounts, `curl` commands via **ZAP Proxy**, two runs over **five fixed GET routes**, cross-tenant negative controls, and an **actor–route–status–body marker** ledger. Learners must prove **login remains valid and requests actually carry cookies**, wait for the passive queue to drain, triage alerts by risk/confidence/evidence, never infer "0 alerts = 0 vulnerabilities," protect session data, and test strictly within authorized scope.

In **DEVSECOPS_SAST_DAST**, this is the core skill for moving from **DAST public surface** to **authenticated application behavior**, then pairing with **Semgrep/CodeQL** to find source root causes and **CI/CD** to enforce sufficient evidence on the exact artifact. **A valuable DAST result is measured not by a lone alert count, but by proving who accessed which endpoints, what responses arrived, what was verified, and what remains unverified.**
