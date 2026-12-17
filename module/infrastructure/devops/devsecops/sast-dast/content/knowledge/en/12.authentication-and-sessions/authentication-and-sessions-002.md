# Configuring Session Cookies and Access Tokens for Scanners

A DAST run is only meaningful when test requests enter the application **under the planned identity, role, and session state**. If a scanner drops cookies, sends an expired bearer token, uses an admin account by mistake, or skips login altogether, the report may state **“0 findings”** while critical endpoints were never actually tested.

In the **Authentication and Sessions** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson explains how to configure **session cookies** and **access tokens** for scanners testing web apps and APIs. It focuses on **OWASP ZAP** and authenticated dynamic testing scenarios, while showing how Semgrep/CodeQL assist in reviewing source code for session lifecycle, authorization, and credential exposure.

The goal is not to force a scanner to “log in at all costs,” but to ensure every test request carries the **right identity, right resource, right lifetime, and right privilege boundaries**, with sufficient evidence to verify the outcome.

After this lesson, you will be able to:

1. Distinguish server-side cookie sessions, bearer access tokens, refresh tokens, and ID tokens.
2. Read `Set-Cookie` attributes including `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Expires`, and `Max-Age`.
3. Configure how a scanner logs in, maintains sessions, verifies authentication state, and detects session expiration.
4. Build multi-account scenarios to test role, tenant, and object permissions without mixing sessions.
5. Handle CSRF tokens, redirects, `Authorization` headers, expired tokens, and refresh flows in a controlled manner.
6. Protect secrets in CI, logs, proxy history, and DAST reports.
7. Separate “could not test due to auth error” from “tested and no vulnerability observed.”

## 1. Framing the Problem: What Identity Does the Scanner Need?

A DevSecOps pipeline may handle several credentials, and they **are not interchangeable**.

| Identity / Credential | Where Used | Purpose | Do Not Confuse With |
| --- | --- | --- | --- |
| **CI job identity** | Repository, cloud, or secret manager | Check out source, fetch test config, or write artifacts | Target application user account |
| **ZAP control/API credential** | ZAP control interface when enabled | Issue commands to the scanner itself, manage jobs/contexts | Login cookie for the target application |
| **Target user session cookie** | HTTP requests to the app under test | Represents login session for Alice/Bob/test admin | OAuth2 access token or ZAP control key |
| **Target API access token** | `Authorization: Bearer ...` or defined API scheme | Call APIs within the granted principal's scope | ID token, refresh token |
| **Refresh credential** | Identity provider token endpoint | Request a new access token per approved flow | Default credential sent to every API endpoint |
| **Registry/API integration token** | Downloading packages, reporting tools | Supports SAST/DAST pipeline | User identity needed for object authorization testing |

**Example:** A CI job uses workload identity to read a secret manager, retrieves test account `buyer-a-test`, and configures ZAP to log into `https://staging.example.test`. The three identities—**CI**, **ZAP**, and **buyer A**—have distinct scopes and lifecycles. Securing one layer does not automatically secure the other two.

### 1.1. Authentication and authorization are two different outcomes

- **Authentication:** “Is this request from Alice or Bob? Is the session/token still valid?”
- **Authorization:** “Does Alice have permission for `GET /api/orders/B2`?”
- **Session management:** “How is the right identity maintained across requests without mix-ups or silent expiration?”
- **Business state:** “Was order B2 created, owned by Bob, and in a testable state?”

A scanner that logs in solves only part of the problem. Testing BOLA/IDOR requires **at least two objects belonging to two different principals** and an oracle defining allowed vs. forbidden behavior.

## 2. Two Common Authentication Models

### 2.1. Server-managed cookie sessions

In traditional applications, after checking credentials, the server creates a session and returns a cookie holding a **session identifier** or authentication state by design. The browser/HTTP client stores the cookie and attaches it to matching subsequent requests.

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser / scanner client
    participant A as Staging application
    participant S as Session store
    C->>A: POST /login (test credentials)
    A->>S: Create session for buyer-a-test
    S-->>A: Random session ID
    A-->>C: Set-Cookie: SESSION=...; Secure; HttpOnly; SameSite=Lax
    C->>A: GET /api/me + Cookie: SESSION=...
    A->>S: Look up session and privileges
    S-->>A: Principal buyer-a-test
    A-->>C: 200 + filtered test identity info
```

In this model, the `SESSION` cookie may contain only **an unguessable identifier**, while roles and session state remain on the server. Some systems use signed/encrypted stateless authentication cookies; protection, rotation, and revocation requirements vary by architecture. Never assume all session cookies are JWTs or all JWTs travel in headers.

### 2.2. Bearer access tokens for APIs

APIs may require an access token:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Accept: application/json
Authorization: Bearer <redacted-test-access-token>
```

The server or API gateway validates the token according to its mechanism: signature or introspection status, expiration, issuer, audience, scope/authority, and related constraints.

A **bearer token** typically carries this property: anyone possessing a valid token value can exercise its permissions unless additional bindings exist. Therefore, scanners and pipelines must treat it as a **secret**, even when it is only for staging.

### 2.3. Do not assume an app uses only one model

Hybrid designs are common:

- Frontend uses a session cookie while backend calls downstream APIs with tokens.
- SPA uses an OIDC flow and then calls APIs using a bearer token.
- OAuth2 access tokens are stored inside cookies in custom architectures.
- A BFF (*Backend for Frontend*) keeps tokens server-side and issues a session cookie to the browser.
- One application serves both cookie-authenticated and bearer-token endpoints.

What dictates scanner configuration is **what an actual request must carry for the server to recognize the right principal**, not the framework name or the word “OAuth” in documentation.

## 3. Reading and Configuring Session Cookies

A hypothetical login response:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

This example follows the `__Host-` cookie prefix convention. Modern browsers enforce specific rules for this prefix: it requires `Secure`, `Path=/`, and **no** `Domain` attribute. Check how your actual client/scanner supports prefixes; do not assume adding a prefix to the name automatically enforces protection across all HTTP clients.

### 3.1. Meaning of cookie attributes

| Attribute | Effect | What to Remember in DAST Setup |
| --- | --- | --- |
| **Secure** | Browser sends cookie only over secure connections per its rules | Target should use HTTPS; do not disable TLS verification to “fix” login |
| **HttpOnly** | Browser JavaScript cannot read the cookie via `document.cookie` | Do not require scanners to read session cookies via JS; proxies/HTTP clients can still observe headers |
| **SameSite=Strict** | Tighter restriction on sending cookies in cross-site contexts | Some SSO/cross-site flows may require appropriate design |
| **SameSite=Lax** | Restricts cross-site cookies while allowing certain top-level navigations per browser rules | Do not treat Lax as a replacement for all CSRF controls |
| **SameSite=None** | Allows use in many cross-site contexts subject to browser policy | Modern browsers also require `Secure`; assess CSRF and third-party cookie policies |
| **Path** | Defines path prefix where the browser applies the cookie | Cookie with `Path=/app` is not sent to `/api` by default; Path is not a security boundary between same-origin apps |
| **Domain** | Expands host/domain scope per cookie rules | Avoid overly broad domains; host-only cookies minimize scope |
| **Max-Age** | Cookie lifetime in seconds | Cookie may still exist on client after the server session expired |
| **Expires** | Timestamp expiration for the cookie | Sensitive to client/machine clocks; combine with server-side checks |
| **SameSite omitted** | Browser may apply a version-dependent default | Do not rely implicitly on defaults when designing security |

**Note:** `Max-Age` usually takes precedence when both `Max-Age` and `Expires` are present. However, **client-side cookie expiration does not equal server-side session lifetime**. The server can terminate a session early, force re-authentication, or rotate the session ID after login.

### 3.2. Domain, Path, and hosts easily make scanners drop cookies

Suppose login happens at `auth.staging.example.test` while the API lives at `api.staging.example.test`.

- A **host-only** cookie issued by `auth.staging.example.test` will not be sent automatically to `api.staging.example.test`.
- Broadening `Domain` exposes the cookie to more subdomains, widening the surface that must be protected.
- A cookie with `Path=/portal` may not be attached to requests targeting `/api/orders`.
- Redirects to another domain can alter cookie scope or leak data if clients are misconfigured.

The solution is not habitually setting `Domain=.example.test` on every cookie. Identify the **actual SSO/BFF/API architecture**, assign the narrowest cookie scope required, and configure the scanner for the intended hosts, paths, and auth flows.

### 3.3. Cookies are not isolated by port

Under the browser cookie model, **port is not a cookie scoping attribute**. Two services on the same hostname running on different ports can experience unintended cookie interactions when other attributes match. In multi-service localhost labs, choose cookie names, paths, and environments carefully; do not treat port numbers as a security isolation boundary.

### 3.4. Session lifecycle and rotation

States worth testing:

- **Unauthenticated:** no session accepted.
- **Post-login:** session represents the right principal/role.
- **After privilege escalation or sensitive context change:** session fixation protection and proper identity transitions exist.
- **Idle timeout:** session expires after configured inactivity.
- **Absolute timeout:** session cannot be extended indefinitely despite continuous requests.
- **Logout/revocation:** session is invalidated server-side.
- **Session renewal:** scanner may need to re-authenticate via an approved flow if still within the test window.

A scanner **should not hold onto one static cookie for weeks** just to avoid configuring authentication. Limit blast radius with dedicated test sessions, clear TTLs, logout/revocation, and post-scan cleanup.

## 4. Access Tokens, Refresh Tokens, and ID Tokens

In OAuth 2.0 / OpenID Connect (OIDC) systems, multiple tokens coexist with distinct purposes.

| Token Type | Purpose | Send to Resource API? | Principle |
| --- | --- | --- | --- |
| **Access token** | Presents authorization to access resources | **Yes**, when matching API audience/authorization scheme | Least privilege, finite TTL, keep secret |
| **Refresh token** | Requests a new access token at the token endpoint | **No**, never send to APIs as a regular bearer token | Protect strictly; enforce rotation/revocation policy |
| **ID token (OIDC)** | Conveys authentication event/identity claims to the client per protocol | **Never substitutes for an access token** on resource APIs | Do not confuse ID tokens with API authorization proof |
| **Session cookie** | Represents app session in cookie-based architectures | Sent in `Cookie` per scope | Manage SameSite/CSRF, TTL, session binding |

An access token can be a **JWT** or an **opaque token**. A JWT is not inherently secure just because it has three Base64URL-encoded segments; the API must validate signature/allowed algorithms, `iss`, `aud`, `exp`, `nbf`, scopes, and relevant constraints. Opaque tokens may require introspection or server-side lookup.

### 4.1. Token scope does not equal object permission

For example, a token carries scope `orders:read`. That scope permits the **order-reading operation**, but does not prove the token holder may read **every order**.

```text
Alice's access token:
  subject: alice-test
  scope: orders:read
  audience: orders-api
  expires: finite timestamp

GET /api/orders/A1 → allowed under ownership policy
GET /api/orders/B2 → must be denied if B2 belongs to Bob and is not shared
```

This is why the scanner needs **two accounts and two objects**. A broad admin token renders BOLA tests meaningless because an admin is allowed by policy to read both A1 and B2.

### 4.2. Choosing the right token issuance flow

- **User-delegated access:** use the application's supported login flow, such as Authorization Code + PKCE, or a test-account token broker in a controlled environment.
- **Machine-to-machine:** `client_credentials` is suitable when testing **service identity**, not for impersonating buyer A/B.
- **Refresh:** use only flows supported by the identity provider and approved by security; never write refresh tokens to logs/reports.
- **MFA/SSO:** requires approved test accounts and test workflows; do not disable production MFA or add secret bypasses for scanner convenience.
- **Resource Owner Password Credentials:** do not pick this as the default for automating modern OAuth login; it carries limitations and risks around direct password handling.

**Key takeaway:** A CI workload identity lets the job pull secrets from a secret manager, but **does not turn the job into Alice** inside the API. To test BOLA, you still need application identities provisioned with test roles.

## 5. Authentication Steps a Scanner Must Execute

An authenticated scanner should follow an **authentication verification contract** rather than just taking a raw cookie or token file.

```mermaid
flowchart TD
    A["Start job within approved window"] --> B["Fetch test credentials from secret store"]
    B --> C["Log in or acquire access token properly"]
    C --> D["Call safe identity endpoint: /api/me"]
    D --> E{"Correct user, role, tenant, and unexpired?"}
    E -- "No" --> F["Stop authenticated checks; report coverage gap"]
    E -- "Yes" --> G["Execute approved operations"]
    G --> H{"Session / token still valid?"}
    H -- "Yes" --> G
    H -- "No" --> I{"Within window and refresh permitted?"}
    I -- "Yes" --> C
    I -- "No" --> F
    F --> J["Redact report, revoke / cleanup"]
    G --> J
```

Cap retry counts to prevent lockouts or excessive load. If the scanner cannot detect when a session expires, it may crawl the login page and report “0 vulnerabilities” for private areas—a **false negative in coverage**.

### 5.1. Session healthcheck via a dedicated endpoint

Suppose an API exposes `GET /api/me`:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted>
Accept: application/json
```

Simulated response:

```json
{
  "userId": "buyer-a-test",
  "role": "buyer",
  "tenantId": "tenant-a-test",
  "authenticated": true
}
```

Before testing, the wrapper/scanner should verify:
- `200` and expected Content-Type.
- `userId` matches the **intended account**, not just “some user.”
- Role/tenant match the scenario.
- No redirect to the login page occurred.
- Session/token has enough remaining lifetime or a controlled refresh plan.

Some apps lack `/api/me`; in that case, use an app-appropriate authenticated indicator such as a safe test route or reliable response marker. **Never enable logging of real bearer tokens or cookies** just to verify identity.

### 5.2. Distinguishing auth errors from security check outcomes

| Observation | Possible Cause | Action |
| --- | --- | --- |
| Every private route returns `401` | Missing token, expired token, cookie not sent | Suspend object-permission conclusions; check login/session |
| Route returns `302` to login | Form auth/cookie scope/redirect mismatch | Inspect redirect and logged-out indicators |
| `403` on POST | Missing role, missing CSRF, or another policy | Isolate cause; do not automatically count 403 as a passing BOLA check |
| Only buyer A logs in | Buyer B account wrong/missing fixture | Preconditions for cross-access testing not met |
| Role differs after refresh | New token issued with wrong scope/context | Stop scenario; inspect token issuance |
| Both A1 and B2 return 404 | Test data unseeded, wrong URL, or policy blocks all | Needs a **positive control** to prove the endpoint works |
| Admin role reads every object | Expected by policy | Cannot serve as proof that buyers are properly restricted |
| Scanner reports “0 alerts” after logout | Scenario lost session | Mark incomplete; do not declare the app secure |

## 6. Configuring ZAP: Context, Authentication, Session Management, and Users

OWASP ZAP provides mechanisms to define scope and maintain identity during scans. UI labels, authentication methods, and automation support vary by version and add-ons. Rely on the documentation and configuration of the **ZAP version you actually run** rather than copying a sample and assuming all targets behave identically.

### 6.1. Context: defining what to test

A **Context** should include only the approved staging target:

- Included URLs/hosts and paths.
- Excluded routes or domains, especially real payments, bulk deletions, and external webhooks.
- Auth/login/logout endpoints needed to maintain sessions.
- Relevant technologies or API schemas if supported.
- Scan policy, time limits, rate limits, and allowed operations.

Never share a Context between production and staging. If login redirects to an identity provider or external service, the redirect/authentication scope must be designed intentionally; **do not allow the scanner to active-scan third-party infrastructure** merely because login redirects through it.

### 6.2. Authentication method: describing how to log in

Depending on the application, you may need:

- **Form-based authentication:** fetch login form/CSRF and submit credentials to the endpoint.
- **JSON/API authentication:** send a JSON body/token flow per API contract.
- **Script-based authentication:** custom scripts to handle specialized steps when built-in methods fall short.
- **Browser-based authentication:** use a browser for complex login flows when supported by your ZAP version and add-ons.
- **Manual session bootstrap:** log in cleanly via proxy/browser and hand the scoped session to a specific test.

Not all labels above are verbatim ZAP mode names across versions; what matters is checking whether **ZAP can reliably sustain the appropriate authenticated state** for the app. Never script cookie theft from a real account and commit that cookie to source.

### 6.3. Session Management: preserving the right session across requests

Select how sessions are carried per application design:

- Cookie sessions via cookie jar, matching host/path and attributes.
- Bearer tokens attached to the **right host/routes** via supported request/header configuration.
- Token refresh/re-authentication when needed, checking expiration.
- Preventing user A's session from leaking onto user B or admin requests.
- Clearing sessions between scenarios with different principals.

**Never place a bearer token in a “global replace header” rule for all traffic passing through the proxy** if ZAP also talks to other domains. `Authorization` headers must go only to the intended resource server. Overly broad header rules leak tokens across redirects or out-of-scope requests.

### 6.4. User: separate context per account

For an orders app, you might configure:

| Test User | Role | Goal |
| --- | --- | --- |
| `buyer-a-test` | buyer in tenant A | Read order A1, verify denial on order B2 |
| `buyer-b-test` | buyer in tenant B | Read order B2, verify denial on order A1 |
| `support-a-test` | support in tenant A | Test support access in tenant A, verify denial in tenant B |
| `admin-staging-test` | test admin role | Check admin routes in isolated staging |
| Anonymous | no session | Verify public routes and denial on private routes |

Each user gets **isolated credentials/sessions**; never reuse an admin token for buyer scenarios. Accounts should hold only privileges needed for tests and synthetic data.

### 6.5. Logged-in and logged-out indicators

A critical setting is how the scanner **recognizes** whether a request is authenticated:

- Logged-in indicators can be response codes, `/api/me`, principal-identifying content, or a stable pattern.
- Logged-out indicators can be login redirects, login pages, `401`, or distinct error text.
- Avoid overly broad regexes like “page contains Welcome” if public pages also display it.
- For SPAs/JSON APIs, inspect JSON responses and session state; the UI may update only after JavaScript executes.

If indicators are wrong, ZAP may think a session is valid while receiving login pages, or keep re-logging in unnecessarily when the session is fine.

### 6.6. Anti-CSRF tokens and login steps

Form/session-based auth may require CSRF tokens:

1. GET the login page or token-issuing endpoint first.
2. Capture the cookie and anti-CSRF hidden field/header.
3. POST login with credentials **and the valid CSRF token**.
4. Server rotates session ID or CSRF token as required.
5. Subsequent write requests must send tokens/cookies per application policy.

**Do not disable CSRF on the server just to make ZAP log in.** Configure the scanner or test client to follow the real flow, or use an approved API test harness if token handling isn't supported by the scanner mode in use.

### 6.7. Sequential ZAP configuration checklist

1. Define a Context covering only permitted hosts/operations.
2. Identify whether the app uses cookies, bearer tokens, or both, and form/API/SSO.
3. Create test users with runtime-supplied credentials, never committed.
4. Configure authentication, session management, and logged-in/logged-out indicators.
5. Run `/api/me` healthchecks for **each user** and verify role/tenant.
6. Discover/crawl or import API contracts within the appropriate context.
7. Execute **one valid operation** to confirm reaching target business logic.
8. Run multi-user negative tests per policy.
9. Enable only approved active checks with capped scope/rate/duration.
10. Review redacted requests/responses, session logs, and coverage; revoke credentials post-job.

## 7. Cookie Jars and Session Isolation: Why Accounts Get Mixed Up

When using a browser, proxy, or HTTP client, remember that a **cookie jar** stores cookies by domain/path and sending rules. One shared jar can be silently overwritten when logging in as another user.

Suppose you log in as Alice and then Bob in the same browser window:

- Bob's session cookie overwrites Alice's cookie for the same name/host/path.
- A subsequent request labeled “Alice checks B2” actually runs with Bob's session.
- The `200` response is Bob's legitimate access, **not** proof of BOLA.
- The scanner keeps using the last jar and misreports role results.

**Fix:** Use a separate context/client/session per principal, or explicitly log out, clear cookies, and re-authenticate with a healthcheck before **each test**. For critical tests, use a harness that binds identity per request and verifies it server-side.

### 7.1. Cookie scope and sessions in proxy history

ZAP may record requests/responses containing headers:

```http
Cookie: __Host-session=<redacted>
Authorization: Bearer <redacted>
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly
```

Exporting **full HTTP history** as an artifact can accidentally store active credentials. `HttpOnly` blocks JavaScript from reading cookies, **not proxies** inspecting headers over TLS decrypted cleanly in a test setup.

Required practices:
- Restrict who can view session/proxy history.
- Filter/strip sensitive headers at the source where possible.
- Ensure session files/outputs stay out of repositories and public artifacts.
- Use short TTLs, revoke test sessions, and delete temp data post-scan.

### 7.2. Do not confuse request headers with cookie attributes

Attributes like `HttpOnly`, `SameSite`, and `Path` are **sent by the server in `Set-Cookie`**. When a client sends cookies in the `Cookie` header, it normally sends only **`name=value`**, not those attributes.

Example:

```http
Set-Cookie: SESSION=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

followed by:

```http
Cookie: SESSION=<redacted>
```

This matters when reading proxy history: not seeing `Secure` in the request `Cookie` header **is not** evidence that the cookie lacks `Secure`; check the `Set-Cookie` response header.

## 8. CSRF, SameSite, and CORS: Three Concepts That Do Not Replace Each Other

### 8.1. CSRF specifically concerns auto-sent cookies

**Cross-Site Request Forgery (CSRF)** occurs when a browser automatically attaches credentials (like a session cookie) to a request initiated from another context and the server accepts the unintended action. Appropriate defenses include anti-CSRF tokens, Origin/Referer checks per policy, SameSite, and sound API design.

- `SameSite` is a browser mechanism affecting **whether cookies are sent in cross-site contexts**.
- **Anti-CSRF tokens** prove a state-changing request originated from an authorized context per application design.
- `HttpOnly` reduces JavaScript cookie access, but **does not prevent CSRF**.
- `Secure` enforces encrypted transport, but **does not prevent CSRF**.
- An HTTP-client scanner does not necessarily emulate every browser SameSite policy unless driven through a real browser.

### 8.2. CORS is not server-side authorization

**CORS** governs whether a browser lets JavaScript from another origin read cross-origin responses. CORS **does not replace authentication/authorization**. An API that returns data to an unauthorized caller is still vulnerable even if CORS blocks certain websites from reading the response in a browser.

For DAST scenarios:
- Testing CORS requires checking **Origin, Access-Control-Allow-Origin, Access-Control-Allow-Credentials**, and real browser behavior.
- Do not infer “CORS blocked” means “API blocks all unauthorized requests.”
- Cookies in cross-origin requests involve additional conditions such as cookie attributes and browser credentials flags.
- Distinguish **cross-origin** from **cross-site**; they are not identical.

### 8.3. Why a `403` on POST does not automatically prove good authorization

A POST on a cookie-authenticated app can be blocked **for missing a CSRF token**, even when identity and role are valid. If a scanner always gets `403` due to CSRF, it never reaches object-level authorization logic.

You need:
- A **positive control** with a valid POST, valid CSRF token, and owned object.
- A **negative control** with an unowned object, holding all other conditions equal.
- Observation of side effects/data to confirm unauthorized mutations did not occur.

Do not “fix” this by disabling CSRF in real environments; adapt the test harness to follow the real mechanism.

## 9. Example: Testing Session Cookies with a Python HTTP Client

This is **illustrative code** for a staging app with `POST /login` accepting JSON and `GET /api/me` returning principal details. It does not invoke ZAP directly; its purpose is to show how an HTTP client **maintains a cookie jar**, verifies identity, and runs controlled permission checks.

Requires the `requests` package, matching endpoints, and environment variables supplied by a CI secret manager. Run only against authorized staging; never use production accounts.

```python
# Educational example: authenticated-cookie-check.py
import os
from urllib.parse import urlparse
import requests

BASE = os.environ["DAST_BASE_URL"].rstrip("/")
USER = os.environ["DAST_TEST_USER"]
PASSWORD = os.environ["DAST_TEST_PASSWORD"]
EXPECTED_ID = os.environ["EXPECTED_TEST_USER_ID"]
OWN_ORDER_ID = os.environ["OWN_TEST_ORDER_ID"]
FOREIGN_ORDER_ID = os.environ["FOREIGN_TEST_ORDER_ID"]

host = urlparse(BASE)
if host.scheme != "https" or host.hostname != "staging.example.test":
    raise RuntimeError("Target does not match approved staging host")

with requests.Session() as session:
    # requests.Session manages cookies automatically according to cookie scope.
    login = session.post(
        BASE + "/login",
        json={"username": USER, "password": PASSWORD},
        timeout=10,
    )
    login.raise_for_status()

    identity = session.get(BASE + "/api/me", timeout=10)
    identity.raise_for_status()
    profile = identity.json()

    if profile.get("userId") != EXPECTED_ID:
        raise RuntimeError("Wrong test session identity")

    own = session.get(
        BASE + "/api/orders/" + OWN_ORDER_ID,
        timeout=10,
    )
    if own.status_code != 200:
        raise RuntimeError("Failed positive control for owned order")

    foreign = session.get(
        BASE + "/api/orders/" + FOREIGN_ORDER_ID,
        timeout=10,
    )
    if foreign.status_code not in (403, 404):
        raise RuntimeError("Object authorization requires triage with redacted evidence")

    # Never print tokens, cookies, passwords, or private response payloads.
    print("Cookie-session authorization checks completed")
```

**Important limitations of this example:**

- JSON login is **hypothetical**. Real form login may require CSRF, redirects, or SSO.
- `requests` can hold and scope cookies, but **does not fully emulate a browser** for SameSite/CORS/CSRF. Use browser-based testing when browser behavior is in question.
- `EXPECTED_ID` and order IDs must be properly seeded; `FOREIGN_ORDER_ID` must actually belong to another account, not be a random nonexistent ID.
- Receiving `403`/`404` does not prove “no data leaked” if error bodies still expose sensitive details. Real checks must inspect bodies per policy without writing raw payloads to logs.
- Never use `verify=False`, disable TLS verification, or forward secrets when redirects cross hosts. Enforce strict redirect checks in real implementations, especially around auth.
- Server-side logout/revocation may still be needed post-run; closing the client HTTP session only cleans up client resources and **does not necessarily revoke the server session**.

### 9.1. Why is a positive control needed?

If `OWN_ORDER_ID` returns `401`, `403`, or `404`, a `404` on the foreign object proves nothing about authorization. Possible causes:
- Login failed.
- Cookie was restricted by domain/path.
- Account lacks permissions.
- Test data was not seeded.
- API/route is wrong or a feature flag is disabled.

**Only when the authorized path works** does blocking the unauthorized path serve as meaningful evidence for the policy under test.

## 10. Example: Testing an API with a Bearer Access Token

For token-based APIs, the same principle holds: ensure the token has the **right audience, scope, lifetime, principal, and host**. Simple example using a short-lived token **issued by a test identity provider**:

```python
# Educational example: bearer-token-check.py
import os
from urllib.parse import urlparse
import requests

BASE = os.environ["DAST_BASE_URL"].rstrip("/")
TOKEN = os.environ["DAST_ACCESS_TOKEN"]
EXPECTED_USER = os.environ["EXPECTED_TEST_USER_ID"]

parsed = urlparse(BASE)
if parsed.scheme != "https" or parsed.hostname != "staging.example.test":
    raise RuntimeError("Invalid API target")

headers = {
    "Authorization": "Bearer " + TOKEN,
    "Accept": "application/json",
}

# Avoid auto-following redirects that could cross hosts while sending credentials.
response = requests.get(
    BASE + "/api/me",
    headers=headers,
    timeout=10,
    allow_redirects=False,
)

if response.status_code != 200:
    raise RuntimeError("Bearer token rejected by API")
if response.json().get("userId") != EXPECTED_USER:
    raise RuntimeError("Access token belongs to wrong identity")

print("Bearer test principal verified")
```

This is **not token-acquisition code**, and tokens must never be hardcoded into files. Tokens are provisioned at runtime from trusted mechanisms. In real systems, constrain **which paths/operations** receive bearer headers and check redirects on every request, not just the healthcheck; the snippet disables redirect following on the initial check to prevent unintended credential forwarding.

### 10.1. Access tokens can expire mid-scan

Suppose:
- Access token TTL is 15 minutes.
- The scan takes 35 minutes.
- After minute 15, the API returns 401.

Only operations reached before expiration have valid evidence for the intended principal. Requests after that are a **coverage gap**, unless the scanner performs a successful refresh/re-login and re-verifies identity.

Never issue excessively long-lived tokens just to get through a scan. Instead:
1. Split the scan into shorter operation batches.
2. Use auth/session handling or a token broker with refresh within the permitted window.
3. Issue short-lived per-job access tokens under clear policy.
4. Check `/api/me` and expiration before each scenario group.
5. Halt/re-authenticate if the session becomes invalid; never continue scanning anonymously and mark pass.

### 10.2. Do not confuse token refresh with principal switching

After refresh, the principal's permissions/tenant state might change if policies, roles, or memberships updated. The scanner must verify **identity and permissions still match the scenario**, not merely that the new token is syntactically valid.

With self-contained JWTs, a token may remain valid until `exp` after logout if the server lacks an appropriate revocation mechanism. When testing logout/revocation policies, understand the architecture and document conditions rather than assuming logout always invalidates every access token immediately.

## 11. Managing Multiple Accounts in One Test Run

Object authorization testing needs an **identity matrix**. Example:

| Principal | Tenant | Owned Resource | What Gets Tested? |
| --- | --- | --- | --- |
| Anonymous | None | None | Private access denied; public allowed |
| `buyer-a-test` | A | Order A1 | A1 allowed; B2 denied |
| `buyer-b-test` | B | Order B2 | B2 allowed; A1 denied |
| `support-a-test` | A | Per support policy | Tenant A orders within scope; tenant B denied |
| `admin-test` | Test only | Per staging admin policy | Test administrative functions separately |

### 11.1. A/B scenarios must test both directions

```mermaid
sequenceDiagram
    autonumber
    participant T as Test harness / scanner
    participant API as Staging API
    T->>API: Login buyer-a-test
    API-->>T: Cookie A or token A
    T->>API: GET /api/me (A)
    API-->>T: A, tenant A
    T->>API: GET /api/orders/A1 (A)
    API-->>T: 200, A1 data
    T->>API: GET /api/orders/B2 (A)
    API-->>T: 403/404, B2 not leaked
    T->>API: Login buyer-b-test in separate session
    API-->>T: Cookie B or token B
    T->>API: GET /api/me (B)
    API-->>T: B, tenant B
    T->>API: GET /api/orders/B2 (B)
    API-->>T: 200, B2 data
    T->>API: GET /api/orders/A1 (B)
    API-->>T: 403/404, A1 not leaked
```

A `200` for buyer B is not automatically a bug; you must know **which object and which principal made the call**. When storing evidence, use synthetic IDs and avoid putting full responses containing personal data into reports.

### 11.2. Isolate cookie jars, tokens, and results per user

- Each user gets an isolated cookie jar/client context.
- Bearer tokens are stored in runtime scopes dedicated to each user.
- Run a healthcheck after every login/refresh.
- Never reuse buyer A's authorization header when switching to buyer B.
- In reports, record `principal_alias`, role, and tenant—**never raw sessions/tokens**.
- Verify seeded data and reset capabilities after test runs.

### 11.3. Admin accounts cannot stand in for buyers

A test admin account may legitimately view many objects. Scanning only as admin might return 200 for every ID and falsely conclude object authorization is fine, or conversely flag legitimate behavior as a flaw. Distinguish **role scenarios** and permissions against the defined policy.

## 12. How Should Sessions and Coverage Be Reported?

A DAST report needs more than an alert count. For authenticated scans, measure:

- How many operations are in the intended scope?
- How many operations received requests?
- How many operations **actually reached the handler** under the right principal?
- How many operations maintained valid login/role/tenant throughout testing?
- How many requests hit 401/302 login or auth timeout?
- How many A/B/role scenarios had oracles and were verified?
- How many operations went untested due to missing data/credentials/CSRF?
- Which active checks were enabled and completed?

### 12.1. Example of an honest report

Numbers below are **illustrative only**, not from a real scan:

```text
Expected private operations:               24
Discovered/imported private operations:    22
Reached with valid buyer A:                18
Reached with valid buyer B:                16
Authorization test cases executed:         12
Authorization cases validated:             10
Inconclusive (CSRF/auth/data):              2
Confirmed authorization vulnerabilities:   1
Excluded operations:                       2 (documented)
```

Do not write “24/24 operations secure” or “95% secure” from these numbers. Instead state:

> “Executed 12 authorization scenarios on staging; 10 scenarios produced sufficient evidence for verification, 2 were inconclusive due to CSRF/data conditions. One finding was confirmed. Operations without valid scenarios are excluded from the conclusion.”

### 12.2. Minimum metadata for a scan run

```yaml
# Illustrative report model, not a ZAP schema.
scan_run:
  target: "https://staging.example.test"
  deployment_revision: "record-actual-commit-or-image"
  scanner: "OWASP ZAP"
  scanner_version: "record-installed-version"
  scan_policy: "approved-policy-id"
  authentication:
    mechanisms:
      - "session-cookie"
      - "bearer-access-token"
    tested_identities:
      - "buyer-a-test"
      - "buyer-b-test"
    credentials_logged: false
    auth_healthchecks_passed: true
  execution:
    expected_operations: 24
    reached_as_intended: 18
    auth_failures: 2
    untested_operations: 6
  artifacts:
    reports_redacted: true
    credentials_revoked: true
```

Do not copy the template verbatim as a “tested” report: replace values with real run data. **Cookies/tokens do not belong in metadata**; record only the auth type, identity alias, validity state, and gaps.

## 13. Triaging Authentication and Session Errors in ZAP

When scans fail to reach the API, inspect layer by layer from the outside in.

| Symptom | What to Investigate | Remediation |
| --- | --- | --- |
| Login 200 but next request is anonymous | Cookie not saved/sent, wrong host/path scope, auth flow returns different state | Check sanitized `Set-Cookie` and `Cookie`; run user healthcheck |
| Infinite redirect to login | Wrong CSRF/SSO/redirect URI, session not persisted | Trace flow in test browser, context/hosts, and logged-in indicators |
| Login works on auth domain only, API 401 | Host-only cookie, API expects bearer, gateway config differs | Identify the API's actual auth mechanism; do not broaden `Domain` recklessly |
| 401 after some time | Access token/session expired | Check TTL/refresh within approved window; record coverage gap |
| All POSTs return 403 | Missing CSRF, method permission, or request policy | Test valid POST with CSRF/role; isolate cause |
| ZAP runs but captures no private URLs | Insufficient crawler/context/API schema or auth | Import API contract, use browser workflow, and verify coverage |
| Buyer A request shows B's data while healthcheck shows B | Cookies/tokens mixed | Separate sessions and verify identity before each test |
| Client sends bearer to another host | Header scope too wide or unsafe redirect handling | Stop, revoke token if exposure risked; restrict target scope |
| ZAP reports “0 alerts” despite many 401s | Scanner never reached private logic | Mark scan incomplete; never interpret as secure |
| Token still accepted by API after logout | Access token unexpired or no revocation | Check policy, TTL, and actual revocation mechanism |

### 13.1. Why distinguish 401, 403, and 404?

- **401** typically signals missing or invalid authentication per HTTP semantics.
- **403** typically signals policy denial, though in many apps it can also stem from CSRF.
- **404** can mean nonexistent route, nonexistent object, or an intentional policy hiding object existence.
- **302/303** may redirect to login in web apps and does not prove private routes were tested.

Therefore, **positive controls and identity verification** must succeed before declaring a negative authorization test passed.

### 13.2. Do not auto-retry indefinitely

A poor setup might re-login whenever it sees 403. Yet 403 may be a legitimate authorization denial rather than an expired token. Unlimited retries cause account lockouts, noisy logs, or side effects. Refresh/re-login only on **reliable auth indicators**, within strict attempt and time caps, and re-verify the principal afterward.

## 14. Protecting Credentials, Cookies, and Tokens in CI/CD

In a pipeline, secrets can leak in many places beyond source code:

| Location | Risk | Mitigation |
| --- | --- | --- |
| Repository and Git history | Cookies/tokens/passwords remain in old commits | Use secret manager, never commit, rotate/revoke if exposed |
| Shell commands or debug traces | Tokens exposed in logs or process arguments | Avoid passing secrets as CLI args; disable tracing when needed |
| Environment variables | Other processes in the same runner scope may read them | Isolated runners, scope secrets to needed steps, clean up runtime |
| ZAP proxy history/session files | Contain full `Cookie`, `Authorization`, responses | Restrict access, filter/redact, enforce retention |
| SARIF/JSON/HTML reports | Evidence may contain credentials, PII, or sensitive URLs | Redact at source, inspect artifacts before upload |
| Cross-domain redirects | Cookies/headers may be sent wrongly if client config is lax | Validate hosts/redirects, avoid global bearer headers |
| Caches/temporary files | Credentials persist after job | Never cache auth files; clean up on both success and failure |
| Tickets/chat/DevTools screenshots | Tokens copied outside approved environments | Use redacted IDs/cookies; reference secure audit stores |

**Environment variables are a secret-passing mechanism**, not absolute protection. In CI workflows, expose secrets only to required steps and never run untrusted PR code with access to read them.

### 14.1. Credential lifecycle should be per-job

```mermaid
flowchart LR
    A["Approved job starts"] --> B["Fetch short-lived test credentials"]
    B --> C["Log in / obtain token"]
    C --> D["Verify principal"]
    D --> E["Run scoped tests"]
    E --> F["Generate redacted evidence"]
    F --> G["Revoke / logout if supported"]
    G --> H["Clean sessions, temp artifacts, and test data"]
```

If a job fails mid-run, cleanup must still execute via appropriate hooks. For self-contained access tokens lacking immediate revocation, short TTLs and scoped privileges limit residual risk.

### 14.2. Illustrative CI workflow

This is **pseudocode**; translate it into the actual syntax of GitHub Actions/GitLab/Jenkins and your ZAP version:

```yaml
security_dast_job:
  trigger: approved_staging_scan
  runner: isolated_ephemeral
  timeout_minutes: 35

  target:
    base_url: "https://staging.example.test"
    host_allowlist: ["staging.example.test"]
    allowed_operations: "read-only-checks-plus-approved-cases"

  credentials:
    source: "secret-manager"
    issue_per_job: true
    users: ["buyer-a-test", "buyer-b-test"]
    token_ttl: "shorter_than_approved_scan_window_with_refresh_policy"
    never_upload_raw_auth_artifacts: true

  authentication:
    verify_identity_endpoint: "/api/me"
    require_expected_role_and_tenant: true
    stop_on_auth_failure: true
    allow_refresh_within_approved_window: true

  scan:
    start_with_passive_checks: true
    active_checks_require_approval: true
    separate_user_sessions: true
    rate_and_side_effect_limits: true

  cleanup:
    revoke_credentials_if_supported: true
    invalidate_test_sessions_if_supported: true
    delete_temporary_auth_files: true
    scrub_reports: true

  report:
    record_auth_failures_as_coverage_gaps: true
    record_tested_role_object_cases: true
```

This is not directly runnable ZAP YAML. The options describe **control objectives**; implementation requires reviewing ZAP Automation Framework capabilities, API scripts, authentication methods, and CI tooling. Do not invent a `stop_on_auth_failure` field and assume ZAP enforces it automatically.

## 15. Session Lifecycle Test Scenarios

An authenticated DAST run should not only test business APIs; it can use dedicated test cases to evaluate session/token management against approved policy.

| Case | Setup | Expectation | Evidence to Retain |
| --- | --- | --- | --- |
| Missing cookie/token | Anonymous calls private route | Blocked | Credential-free request + redacted response |
| Valid cookie | Alice calls `/api/me` | Matches Alice/tenant/role | Identity metadata; do not store cookie |
| Expired cookie | Session expired per policy | Cannot continue using | Response + server state |
| After logout | Logout completed | Session invalidated per design | API check with old session within test scope |
| Session fixation | Session before vs. after login | Protected against hijacking per design | Observe rotation/binding without raw tokens |
| Wrong audience token | Access token for another API | API rejects | Redacted issuer/audience metadata |
| Expired token | Test token with past `exp` | API rejects | Response and timing details |
| Missing scope token | Buyer without `orders:write` calls PATCH | Denied, no data written | Response + DB state |
| Different owner | Alice uses valid token to read B2 | Denied per policy | Positive/negative controls |
| Wrong tenant | Support A tries tenant B resource | Denied | Test data and permission matrix |
| Missing CSRF | Cookie-auth POST lacks token | Depends on defined CSRF policy, typically blocked | Positive control with valid token |
| Refresh token | New access token via approved flow | Role/tenant remain accurate, old token per policy | Lifecycle metadata; never log refresh token |
| Cookie flags | Inspect `Set-Cookie` on login/renewal | Secure/HttpOnly/SameSite/Path/Domain match policy | Header with secret value stripped |

When evaluating cookie flags, consider browser compatibility and cookie purpose: not every cookie carries credentials. A non-HttpOnly UI/theme cookie is not automatically a session vulnerability; evaluate **which cookies carry authentication capability**.

### 15.1. Consistency between SAST and DAST

SAST can detect:
- Tokens written to logs in code.
- Clearly misconfigured cookie flags.
- Auth/authorization functions with bypass branches.
- Hardcoded secrets or flawed JWT handling in framework patterns.
- HTTP calls attaching Authorization to out-of-scope URLs or headers.

DAST can verify:
- Actual `Set-Cookie` headers after traversing reverse proxies.
- Session timeouts and logout on the deployed build.
- Whether the API accepts invalid/wrong-audience/wrong-role tokens.
- Whether browser flows enforce CSRF or cross-origin behavior as designed.
- Whether user A can access B's data using valid sessions/tokens.

The two techniques do not replace each other. A source scanner may not see runtime proxy configs; DAST may miss unexercised code branches.

## 16. Controlled Exercise on a Hypothetical API

Suppose staging exposes:

- `POST /login`: issues session cookie.
- `GET /api/me`: returns test user alias, role, and tenant.
- `GET /api/orders/{id}`: returns order if authorized.
- `POST /logout`: revokes session per application mechanism.
- A separate bearer API at `/api/token-protected/me`, if supported by the real app.

Two users exist: Alice in tenant A and Bob in tenant B; two objects A1 and B2.

### 16.1. Cookie scenario

1. Obtain dedicated credentials for Alice from the secret manager.
2. Log in on staging; record **cookie names/attributes**, not values.
3. Call `/api/me`; verify identity is Alice.
4. Call A1: expect 200 and accurate payload.
5. Call B2: expect denial per contract; no leakage of Bob's data.
6. Log out and re-check the old session per policy.
7. Clear cookie jar, clean temporary data, and revoke credentials as needed.

### 16.2. Bearer scenario

1. Obtain an access token **for buyer B** via the test identity provider.
2. Verify the token is restricted to the staging API with the right audience.
3. Call `/api/me`, confirm Bob/tenant B.
4. Call B2: expect allowed.
5. Call A1: expect denied.
6. If the token expires, mark the batch untested or use the approved refresh flow; re-verify identity.
7. Clear token from runtime; never upload files containing tokens.

### 16.3. When to conclude a false positive?

Suppose the scanner reports “session cookie lacks Secure.” During triage:
- Identify **which exact cookie serves as the session**.
- Read the actual `Set-Cookie` over staging HTTPS through a properly configured proxy.
- Check the `Secure` attribute on session-issuing/rotating responses.
- Check if multiple cookies share the same name across different paths or subdomains.
- Cross-check proxy/TLS termination config.
- If the finding refers to another cookie, mark false positive only with clear evidence; do not disable the entire cookie rule.

Suppose the scanner flags “broken access control” because Alice's token got 403 calling B2. That is **not proof of a flaw**; if policy forbids Alice from reading B2, 403 can be the expected behavior. Check which rule triggered, what was expected, and whether any response leaked data.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Having a cookie means logged in.” | The cookie may be rejected, expired, or merely a UI cookie; verify the principal. |
| “HttpOnly hides sessions from proxies.” | HttpOnly restricts browser JavaScript, not proxies inspecting legitimately decrypted HTTP headers. |
| “SameSite=Lax solves all CSRF.” | SameSite mitigates certain cross-site contexts but does not replace proper CSRF controls. |
| “CORS blocks all unauthorized API access.” | CORS governs browser response reading, not authentication/authorization. |
| “Cookie Path is a security boundary between apps.” | Path controls cookie transmission scope and should not be treated as a trusted isolation boundary. |
| “JWT has `exp`, so logout revokes it immediately.” | Early revocation requires server/issuer support; TTL only expires at the scheduled time. |
| “ID tokens can substitute for access tokens.” | ID tokens are not credentials for accessing resource APIs. |
| “A client credentials token can test BOLA between Alice/Bob.” | Machine-to-machine tokens do not represent two distinct buyers. |
| “ZAP logged in once, so the whole scan is authenticated.” | Sessions/tokens can expire; verify healthchecks and coverage throughout the scan. |
| “Every 403 proves strong object authorization.” | It may stem from CSRF, scope, or other auth checks; require positive controls and the right principal. |
| “Zero alerts means the app is secure.” | Depends on rules, hosts, routes, states, roles, and which operations were actually reached. |
| “Putting tokens in env vars prevents leakage.” | Env vars still carry risks; use isolated runners, least privilege, runtime cleanup, and redaction. |
| “Put tokens in URLs for easier debugging.” | URLs leak via logs, history, redirects, and artifacts; use contract-approved channels. |

## 18. Scenario Exercises and Self-Check Questions

### Scenario A — ZAP scans private routes but always gets 302

ZAP holds a cookie after login, yet every `/api/orders/*` request redirects to `/login`.

**Analysis:** The cookie may not match the domain/path, the session expired, or the backend rejected auth. Inspect `Set-Cookie`, redacted request `Cookie`, `/api/me`, and context/hosts. Do not conclude private routes were tested.

### Scenario B — BOLA result skewed by mixed cookies

A tester logs in as Alice, then Bob in the same cookie jar. A request labeled “Alice reads B2” returns 200.

**Analysis:** Verify the request's actual identity. If the active cookie belongs to Bob, 200 is a valid positive control, not BOLA. Separate cookie jars and check `/api/me` before each test.

### Scenario C — Token expires mid-scan

A scan runs 40 minutes, the access token expires after 12 minutes, yet the report claims “0 issues.”

**Analysis:** Operations after expiration may not have been tested under the intended principal. Record auth failure and coverage gap; split the scan or use controlled refresh, then re-verify.

### Scenario D — POST always returns 403

The API uses cookie sessions and CSRF tokens; the scanner sends only the session cookie.

**Analysis:** CSRF may be blocking requests before object policies run. Integrate CSRF into the test flow, establish a valid authorized POST positive control, and then test unauthorized actions.

### Scenario E — Token has `orders:read` yet Alice reads B2

The dev team claims the `orders:read` scope permits all orders.

**Analysis:** Scopes typically authorize operations, not universal object ownership. Enforce owner/tenant policies or explicit sharing; if contrary to policy, this is an authorization flaw.

### Scenario F — Cookie has `Secure` in app code, missing in browser

Spring source configures `Secure`, yet staging responses behind a reverse proxy lack the flag.

**Analysis:** Inspect runtime config, TLS termination, routing, and actual issued cookies. SAST and DAST can diverge due to deployment settings. Fix at the layer actually generating/modifying `Set-Cookie`.

### Scenario G — Logout does not immediately invalidate access tokens

Browser logs out, yet an old self-contained access token still calls the API successfully for several minutes.

**Analysis:** Review revocation/TTL policies and JWT architecture. Do not assume “logout always revokes all access tokens” if no revocation mechanism exists. Assess residual risk and clarify security policy requirements.

### Scenario H — Scanner uses a single admin account

Every operation returns 200, and the report claims “object authorization tested.”

**Analysis:** Admins may legitimately read broadly; without two principals and unowned objects, buyer BOLA controls were never verified. Add Alice/Bob and negative tests.

### Scenario I — Bearer token attached to third-party requests

A script configures a global `Authorization` header and follows a redirect from the staging API to an out-of-scope domain.

**Analysis:** Stop the job, assess exposure, revoke the token if leakage occurred, and restrict host/redirect rules. Never send tokens on every request just to avoid writing scoped auth config.

### Scenario J — Browser works while Python requests fails

An SSO app works in browsers, while a `requests` script hits redirects or lacks a session.

**Analysis:** Browsers handle multi-step SSO, cookie policies, CSRF, and JavaScript that raw HTTP clients do not emulate. Use appropriate browser-based authentication/test harnesses within approved SSO scope; never weaken security to accommodate a script.

## 19. Checklist Before, During, and After an Authenticated Scan

### Before the scan

- [ ] Confirm target, approved hosts/paths/operations, and exact deployment revision.
- [ ] Identify whether the API uses cookies, bearer tokens, or both; distinguish ID/refresh tokens.
- [ ] Provision separate test accounts per role/tenant and corresponding object fixtures.
- [ ] Obtain credentials from a managed secret store with finite TTL and least privilege.
- [ ] Configure ZAP Context, Authentication, Session Management, Users, and login indicators matching your version.
- [ ] Inspect cookie attributes in `Set-Cookie`; do not rely only on request `Cookie` headers.
- [ ] Handle CSRF and login/SSO steps as required by the application.
- [ ] Set up healthchecks verifying user/role/tenant, not just status 200.
- [ ] Define positive/negative controls and oracles for every permission scenario.
- [ ] Enforce rate, duration, side-effect limits, token refresh rules, and stop conditions.

### During the scan

- [ ] Requests carry the right cookies/tokens to the right hosts without leaking credentials cross-domain.
- [ ] Sessions for user A/B/admin never mix.
- [ ] Identity is re-verified upon token refresh, session change, or 401/302 responses.
- [ ] Do not treat every 403 as passing object authorization if CSRF/scope failed.
- [ ] Stay within approved routes, methods, and tenants.
- [ ] Never print credentials in shell traces, debug logs, proxy exports, or artifacts.
- [ ] Separate tested operations from operations merely discovered/imported.

### After the scan

- [ ] Revoke credentials/sessions where possible; accept remaining TTL only per approved policy.
- [ ] Clean up cookie jars, temporary tokens, context/session files, and test data.
- [ ] Redact reports before upload; restrict viewer access and retention.
- [ ] Record tool/rule versions, revision, principal aliases, and tested operation groups.
- [ ] Report auth failures, coverage gaps, inconclusive cases, and confirmed findings separately.
- [ ] Fix root causes and add regression tests for confirmed vulnerabilities.
- [ ] Correlate SAST/DAST results against the same code commit and deployment when needed.

### Key Takeaways

- **Session cookies** and **bearer access tokens** are two common ways scanners prove identity, but require distinct session-maintenance workflows.
- **`Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path`** govern cookie behavior. Browser cookie policies do not replace server-side authorization checks.
- **Access tokens** access APIs; **ID tokens** and **refresh tokens** must never be sent in their place as bearer credentials.
- **Successful login ≠ tested object authorization.** You need accounts A/B, objects A1/B2, and expected outcomes.
- **401, 403, and login redirects** must be analyzed in proper CSRF/session/role context; never treat them mechanically as “proof of security.”
- **ZAP** needs appropriate Context, Authentication, Session Management, Users, and logged-in/out indicators; **Semgrep/CodeQL** add source analysis of cookies/tokens/authorization.
- **A scan that lost its session is a coverage gap**, not a clean scan.
- **Protecting credentials** matters as much as the findings themselves: short TTLs, narrow scope, isolated runners, redaction, and cleanup.
