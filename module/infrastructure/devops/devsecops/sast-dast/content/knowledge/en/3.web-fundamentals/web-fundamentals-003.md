# Cookies, Login Sessions, and Credential Lifecycle

## 1. Why Understand Cookies and Sessions Before Using SAST/DAST?

HTTP by nature does not automatically remember who sent the previous request. When a user logs into a web application, the system needs a mechanism to associate subsequent requests with an **authenticated identity**, while checking whether that user has permission to perform each action. Cookies, sessions, and tokens often participate in this process, but they are **not three names for the same thing**.

In the `DEVSECOPS_SAST_DAST` module, this web fundamentals knowledge helps learners choose the right vulnerability detection techniques: **SAST** (Semgrep, CodeQL) inspects the source code that creates and consumes cookies, sessions, and tokens; **DAST** (such as OWASP ZAP) tests the actual behavior of the running application across login, resource access, session renewal, and logout flows. Both approaches must be cross-checked to verify findings, handle false positives, and integrate meaningful checks into CI/CD.

After this lesson, you will be able to:

- Explain the difference between HTTP cookies, server-side login sessions, and authentication tokens.
- Understand cookie attributes (`Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`) along with the protection boundaries of each attribute.
- Describe the lifecycle from login, session issuance/rotation, usage, expiration, and revocation through logout.
- Identify risks such as session hijacking, session fixation, CSRF, XSS, privilege escalation, and improper token management.
- Design SAST/DAST checks for these risks and evaluate evidence before drawing conclusions.

## 2. Three Concepts to Separate

| Concept | Nature | Where Does It Live? | Role |
| --- | --- | --- | --- |
| **Cookie** | A name-value pair and attributes that the server instructs the browser to store, which the browser sends back according to cookie rules | Browser; transmitted via HTTP headers | Transports a session identifier or another value |
| **Server-side session** | A state record linking a session ID to a user, expiration time, permissions, and validity conditions | Application-side memory/cache/database | Determines whether the session is still valid and who is using it |
| **Token** | An authentication/authorization credential string verified according to a defined convention | Cookie, `Authorization` header, or another designed channel | Proves access rights when sent with a request |

**A cookie does not automatically mean "logged in".** A cookie might simply store a UI language preference. Conversely, an application using a bearer token in the `Authorization` header might not use cookies at all for API authentication. A session ID is an **access-bearing secret** if merely possessing it allows using the session; it must not be treated as a harmless display identifier.

### 2.1. Minimal HTTP Example

The user sends login credentials over HTTPS:

```http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"username":"student01","password":"<test-password>"}
```

After successful authentication, the server creates a session and returns a cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Content-Type: application/json

{"message":"login success"}
```

On the next request, the browser automatically attaches the cookie if the URL and cookie policy match:

```http
GET /api/me HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=<opaque-random-session-id>
```

The server looks up the session, checks validity and access permissions, and then returns the data. **The cookie name and ID in this example are illustrative only; never put real passwords or session IDs into documentation, logs, screenshots, or test reports.**

## 3. Cookie Attributes and Protection Boundaries

| Attribute | Primary Effect | Key Testing Considerations |
| --- | --- | --- |
| `Secure` | Only allows sending the cookie over a secure connection, typically HTTPS | Essential for authentication cookies; does not replace enforcing HTTPS across the entire app |
| `HttpOnly` | Prevents page JavaScript from reading the cookie via `document.cookie` | Reduces the risk of cookie theft via XSS; **does not prevent XSS from sending requests using the user's session** |
| `SameSite=Strict` | Strictly restricts sending the cookie on requests from other sites | Can affect navigation flows arriving from external sites; sensitive operations still need protection |
| `SameSite=Lax` | Allows certain top-level cross-site navigations, typically safe GET requests | Suitable for many web apps; not the sole layer of CSRF defense |
| `SameSite=None` | Allows cookies in cross-site contexts when supported by the browser | **Must include `Secure`**; subject to browser third-party cookie blocking policies |
| `Domain` | Defines the domain scope that may receive the cookie | If omitted, scoped to the issuing host; setting too broad a domain increases the attack surface |
| `Path` | Defines the URL path prefix for which the cookie is sent | Helps restrict cookie transmission, but **is not a reliable security boundary** between apps on the same host |
| `Max-Age` / `Expires` | Defines when the browser stops using the cookie | `Max-Age` takes precedence when both are present; does not replace server-side session expiration |

In modern browsers, an **origin** is the triple *scheme + host + port*, whereas a **site** is typically based on the scheme and registrable domain. For example, `https://app.example.test` and `https://api.example.test` have different origins but may belong to the same site. Therefore, `SameSite` is not synonymous with the *same-origin policy*, and a compromised subdomain can become a significant attack source.

Login session cookies should have the narrowest possible scope. The `__Host-` prefix imposes requirements on supporting browsers: the cookie must have `Secure`, `Path=/`, **no `Domain`**, and be set from a secure origin. The `__Secure-` prefix requires `Secure` and being set from a secure origin, without imposing the `Domain` restriction of `__Host-`. Prefixes are an additional defense layer; the server must still handle sessions properly.

> Note: A cookie without `Expires`/`Max-Age` is commonly called a browser *session cookie*; that does not guarantee immediate deletion when closing a window because browsers may restore sessions. **Server-side session expiration** must be enforced independently.

### 3.1. What Must a Cookie Never Contain?

Do not store passwords, private keys, long-lived secrets, or sensitive personal data in plaintext inside cookies. Cookies are transmitted on every matching request, so large values add overhead and increase leakage risk through logs/proxies. If storing a JWT in a cookie, the JWT is only **encrypted if a dedicated encryption mechanism (JWE or equivalent) is used**; a standard *signed* JWT (JWS) still has a payload readable via Base64URL decoding. A signature prevents tampering, **it does not ensure confidentiality**.

## 4. Login Session Lifecycle

A good design handles the entire lifecycle, not just the `POST /login` handler.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant A as Web / API
    participant S as Server-Side Session Store
    U->>A: POST /login over HTTPS
    A->>A: Verify credentials and login policy
    A->>S: Create new session ID, store metadata and expiration
    A-->>U: Set-Cookie: __Host-sid=...; Secure; HttpOnly; ...
    U->>A: GET /api/me + Cookie
    A->>S: Look up session, expiration, revocation status
    S-->>A: user_id + valid status
    A->>A: Check resource permissions
    A-->>U: 200 OK or 403
    U->>A: POST /logout + Cookie
    A->>S: Revoke session
    A-->>U: Set-Cookie: __Host-sid=; Max-Age=0; ...
```

### 4.1. Before Login

- The browser may have a preferences cookie or an anonymous session. If after login the system reuses an anonymous session ID that someone else already knew, there is a **session fixation** risk.
- Login forms need an HTTPS channel; protect against password guessing with rate limiting, abuse detection, and MFA where appropriate. Avoid leaking account existence through overly distinct error messages.
- Login can also suffer from **login CSRF**, where a victim is logged into an account controlled by an attacker; verifying Origin and/or a CSRF token is an option to evaluate depending on architecture.

### 4.2. Successful Login and Session Issuance

The server verifies credentials and generates an **unpredictable session ID**, created using a cryptographically secure random number generator (CSPRNG) with sufficient entropy, such as 32 random bytes. Do not generate IDs from timestamps, user IDs, sequential strings, or `Math.random()`. A session ID is an opaque string; authorization must rely on server-side state, never trusting role data supplied by the client.

When transitioning from unauthenticated to authenticated, **rotate the session ID**. Also rotate or revoke appropriately upon privilege escalation, entering admin mode, or after sensitive events. When using session middleware, prefer the framework's session regeneration mechanism instead of manually manipulating cookies.

Illustrative server-side logic in *pseudocode* (not production code):

```text
POST /login:
  validate_request_and_origin()
  user = verify_credentials(username, password)
  if user is invalid:
      rate_limit_and_reject()

  invalidate_or_rotate_existing_session()
  sid = cryptographically_secure_random_bytes(32)
  persist_session(
      id_lookup = secure_hash(sid),
      user_id = user.id,
      created_at = now(),
      idle_expires_at = now() + idle_timeout,
      absolute_expires_at = now() + absolute_timeout,
      revoked = false
  )
  respond_with_cookie(
      name = "__Host-sid", value = encode(sid),
      secure = true, http_only = true,
      same_site = "Lax", path = "/"
  )
```

This is a conceptual structure. Production systems also require CSRF protection, a secure session store, handling race conditions during session rotation, limiting concurrent sessions if policy dictates, managing cookies across domains, and security monitoring. Use a well-maintained session library rather than building the entire authentication mechanism from scratch.

### 4.3. During Session Use

For **every** request requiring authentication, the server checks: the session ID is valid, not expired, not revoked, the user is still active, and the user is authorized for both the action and the **data object**. Having `session.user_id` alone is not enough to allow user A to read user B's information.

Two timeout types are commonly used:

| Session Timeout | Calculation | Meaning |
| --- | --- | --- |
| **Idle timeout** | Session expires after a period of inactivity; may be extended upon valid activity | Limits the window for exploiting an unattended session |
| **Absolute timeout** | Session forcibly expires after a fixed duration from issuance, regardless of continuous activity | Prevents a session from surviving indefinitely via renewals |

Set durations based on business sensitivity; actions such as changing passwords, modifying MFA, or exporting sensitive data may require **re-authentication** even if the current session has not expired. Changing only the cookie's `Max-Age` without enforcing expiration in the session store is insufficient.

### 4.4. Logout, Revocation, and Account Recovery

Proper logout must **revoke the session on the server** and return an expired cookie with the same name and matching `Path`/`Domain` scope so the browser deletes its copy. Deleting the cookie in the browser without revoking it server-side leaves a copied ID reusable.

Events such as password changes, password resets, lost devices, suspected session compromise, or role changes need explicit session revocation policies. Password reset links must use an independent, random, short-lived, single-use token dedicated solely to that purpose; do not conflate reset tokens with session cookies.

## 5. Server-Side Sessions and Token Mechanisms

| Design | Data Sent on Each Request | Advantages | What Needs Protection |
| --- | --- | --- | --- |
| **Session ID in cookie + session store** | Opaque session ID | Individual sessions can be revoked directly; metadata stays server-side | Cookie, session store, timeouts, CSRF when using auto-sent cookies |
| **Bearer access token in header** | `Authorization: Bearer <token>` | Common in APIs/mobile; not auto-attached by browsers like cookies | Anyone holding the token can use it; secure storage and transmission |
| **Access token/JWT in cookie** | Cookie containing token | Can use `HttpOnly` to limit JS reading | CSRF, token lifecycle, cookie scope, revocation, and expiration |
| **Short-lived access token + refresh token** | Two tokens with distinct roles | Limits access token exposure window | Refresh token is high-value; needs secure storage, rotation, and reuse detection |

**JWTs are not inherently more or less secure than session IDs.** Security depends on verified algorithms and keys, audience (`aud`), issuer (`iss`), expiration (`exp`), storage location, revocation strategy, and authorization checks. Issued JWTs are often hard to revoke immediately if the system only checks signatures and expiration without appropriate revocation state or keys.

For apps using OAuth 2.0/OIDC, distinguish **ID tokens** (identity assertions for the appropriate client) from **access tokens** (presented to APIs/resource servers per audience/scopes). Never arbitrarily use an ID token as an access token. Authorization Code Flow with PKCE is commonly recommended for public clients; implementation should rely on standard libraries and configurations rather than custom protocols.

For refresh tokens, a common strategy is token rotation with reuse detection when architecture supports it; upon suspected leakage, revoke the associated token family and require re-authentication. Never log access/refresh token values in logs, source code, ZAP reports, or CI artifacts.

## 6. Core Attack Types and Controls

### 6.1. Session Fixation: Fixing a Session ID Before Login

**Condition:** an attacker causes a victim to use a session ID known to the attacker; after the victim logs in, the server elevates privileges on that same ID. **Defense:** issue a new session / rotate the session ID at login and privilege transitions; never accept session IDs from URLs or untrusted sources.

**Testing evidence:** using a test account, compare the ID before and after login; check whether the old ID still grants access after the state transition. Having a new value is not enough if the old ID still works with elevated privileges.

### 6.2. Session Hijacking: Taking Over an Active Session

A session ID leaked over insecure HTTP, XSS, logs, URLs, client malware, or cookie misconfiguration can be replayed. **Defense:** HTTPS, `Secure`, `HttpOnly`, narrow cookie scope, session timeouts and revocation, log protection, XSS prevention, and anomaly monitoring. Strictly binding sessions to IP addresses can break mobile/proxy users and should not be treated as the sole control.

**Testing evidence:** only on staging with test accounts/data, verify that requests with revoked or expired sessions receive `401` / login redirects; never use another person's real cookie.

### 6.3. CSRF: Unintended State-Changing Requests

When authentication relies on cookies automatically attached by the browser, a malicious page may induce the victim's browser to send a state-changing request. For example, a form could submit a `POST` request to an email-change endpoint if the server fails to validate request legitimacy.

**Defenses** combine: server-verified CSRF tokens (synchronizer token or signed/session-bound double-submit), appropriate `Origin`/`Referer` checks, `SameSite`, and disallowing state changes via `GET`. For APIs, clarify whether credentials are sent automatically by browsers; CORS controls alone do not constitute comprehensive CSRF protection.

Example valid action:

```http
POST /api/profile/email HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=<session-id>
Origin: https://app.example.test
X-CSRF-Token: <session-bound-csrf-token>
Content-Type: application/json

{"email":"student@example.test"}
```

When the CSRF token is missing or invalid, the action must be rejected per the application contract, and data must remain unchanged. `SameSite=Lax` mitigates some cross-site scenarios, but does not replace server-side checks; for instance, risks from same-site subdomains still need evaluation.

### 6.4. XSS and the Nuance of `HttpOnly`

`HttpOnly` stops JavaScript from directly reading the session cookie value, but malicious JavaScript executing **on the application's origin** can still issue authenticated requests on the victim's behalf. Thus, prevent XSS using context-aware output encoding, safe framework templates/DOM APIs, input validation where needed, CSP as defense-in-depth, and reviewing dangerous DOM sinks.

Tokens stored in `localStorage`/client memory carry a different risk model from cookies: scripts running on the origin can read tokens in `localStorage`, whereas `HttpOnly` blocks direct cookie reads. Storage choice depends on architecture, but **must not** neglect XSS, CSRF, and lifecycle management.

### 6.5. Authorization Flaws Within a Valid Session

An application may authenticate properly yet still let user A access `/api/students/B/results`. This is an **object-level authorization flaw (BOLA/IDOR)**, not a cookie flaw. Every endpoint must verify the relationship between the session's identity/role/tenant and the requested object; never check only "is logged in".

### 6.6. Overly Broad Cookies and Credential Leakage

Setting `Domain=.example.test` when only `app.example.test` needs the cookie increases the number of hosts receiving it. `Path` does not safely isolate applications on the same host. Secrets in URL queries can appear in history, logs, or monitoring systems. `Set-Cookie` can also leak via captured HTTP responses and scan reports if not redacted.

## 7. Hands-On Exercise: Testing Sessions of a Learning Platform

Suppose staging application `https://app.example.test` exposes these endpoints:

| Endpoint | Action | Security Requirement |
| --- | --- | --- |
| `POST /login` | Log in | Abuse limiting, new session issuance, secure cookie |
| `GET /api/me` | Fetch current user info | Return data only while session is valid |
| `GET /api/students/{id}/results` | View grades | Authorize by student/instructor and record |
| `POST /api/profile/email` | Change email | Authentication, proper CSRF protection, sensitive-change verification |
| `POST /logout` | Log out | Revoke server session and clear cookie |

**Safety assumption:** this is a team-owned/authorized staging application and test accounts, with two students `studentA` and `studentB`, one instructor account, and sample data affecting no real users. The goal is verifying controls, not exploiting out-of-scope systems.

### 7.1. Building the Behavioral Test Suite

1. Log in as `studentA` and inspect the `Set-Cookie` header. Record cookie **name and attributes**; redact any session ID values when saving evidence.
2. Call `GET /api/me` unauthenticated, with a valid session, and with an expired/revoked session; verify responses and absence of data leaks.
3. Log in from an anonymous state, verifying the session ID rotates and the old ID is not elevated.
4. Call `GET /api/students/{id}/results` as `studentA` with A's and B's IDs; verify per-object authorization. Repeat with the instructor role scoped to its class.
5. Submit email-change requests with a valid, missing, and invalid CSRF token; compare responses **and actual data state**. Invalid cases must produce no changes.
6. Log out, then replay the previously issued ID in a team-controlled test request; verify the server rejects the old ID. Repeat for password change/account reset if revocation policies apply.

**Never test using real sessions taken from other users.** To verify revocation mechanisms, use sessions generated for team-owned test accounts; save evidence with sensitive values removed.

### 7.2. Expected Results Matrix

| Case | Expected Result | Evaluation Notes |
| --- | --- | --- |
| No session cookie -> `GET /api/me` | `401` or redirect to login per app contract | Do not assume every API must use one exact status code |
| Valid session cookie -> `GET /api/me` | Returns data for the right account | No unnecessary metadata/tokens leaked |
| Expired/revoked session cookie | No longer grants access | Check server state too, not just browser cookie |
| Login after anonymous session | ID is regenerated; old ID lacks elevated rights | Must compare before and after states |
| `studentA` reads `studentB`'s grades | Denied, typically `403`/`404` | Never return `200` with B's data or leak private info |
| Sensitive `POST` missing/wrong CSRF token | No state change if design uses CSRF tokens | Evaluate equivalent CSRF controls in real architecture |
| Logout then replay old session | Session is no longer valid | Test actual response; do not stop at `Max-Age=0` |

## 8. Distinguishing Capabilities of SAST, DAST, and Business Testing

| Risk | SAST: Semgrep/CodeQL | DAST: ZAP or HTTP Testing | Conclusion to Verify |
| --- | --- | --- | --- |
| Missing `Secure`/`HttpOnly`/`SameSite` | Finds cookie config missing/disabling attributes; analyzes code branches | Observes `Set-Cookie` in running responses | Which cookie is the auth cookie? Are attributes altered by proxy/env? |
| Weak/predictable Session ID | Finds insecure ID generation sources, unsuitable random calls | Observes sample test IDs; DAST is rarely enough to prove entropy | Inspect library/config and actual randomness source |
| Session fixation | Audits session preservation/rotation logic after login or privilege change | Compares IDs before/after login and rights of old ID | Check server state too, do not infer solely from cookie name |
| CSRF | Finds state-changing routes lacking token or Origin middleware/checks | Uses requests with missing/wrong token/Origin on test accounts | Did the action actually happen? Are equivalent controls present? |
| XSS acting within a session | Traces untrusted data flows to HTML/DOM sinks | Checks reflected/stored points within approved scope | `HttpOnly` does not prove absence of XSS |
| IDOR/BOLA | Audits middleware, policies, and record access paths | Tests A/B authorization via API scenarios | Role/tenant tests are usually more effective than automated scans alone |
| Logout fails to revoke | Finds handlers clearing cookies without deleting/invalidating the session | Logs out then replays old session in tests | Must observe server rejection, not stop at logout HTTP response |
| Token leaked in logs, URLs, or code | Tracks sensitive data to logs, hard-coded tokens; pair with secret scanning | Observes responses/redirects/public configs | Remove/redact real values from artifacts and follow secret policy |

**Key limitation:** SAST may alert on a code branch not executed in deployment; DAST only sees behavior once it reaches the right endpoints, state, and role. The ZAP spider does not automatically understand multi-step login flows, OTP codes, WebSocket features, or all post-auth APIs. Object-level permission checks generally require tests with specific data and roles.

### 8.1. Read the Evidence, Not Just the Severity

When Semgrep or CodeQL flags `httpOnly: false`, inspect wider context: is that cookie used for authentication, sensitive values, or merely UI preferences? When ZAP reports missing `Secure`, check the actual response/host/scheme and whether reverse proxy config is involved; never treat every cookie identically.

A finding report can follow this template:

```yaml
finding_id: AUTH-COOKIE-01
asset: learning-api-staging
endpoint: POST /login
cookie_name: __Host-sid
category: missing-cookie-attribute
evidence:
  source: "DAST response header (redacted)"
  observed: "Set-Cookie missing HttpOnly"
expected: "Auth cookie has Secure, HttpOnly, and appropriate SameSite"
validation:
  status: confirmed
  checked_by: security-reviewer
  environment: staging
  session_value_saved: false
remediation: "Add HttpOnly to cookie issuance configuration"
retest: pending
```

Never store raw token/session values in reports. For false positives, document the evidence-based rationale (e.g., cookie stores only language preference or an equivalent verified control exists), tested version, and reviewer; avoid marking *false positive* merely because the app "still works".

## 9. Integrating Cookie and Session Checks into CI/CD

Each stage has its own scope and signal:

| Stage | Checks | Prerequisites | Evaluation Criteria |
| --- | --- | --- | --- |
| Pull request | Semgrep/CodeQL on cookie config, auth middleware, session management, data access, and dangerous sinks | Rules matching framework/language, specific repo/commit | No new changes introducing verified blocking auth/session flaws |
| Unit/integration tests | Session rotation after login, timeout, logout revocation, CSRF, per-object authorization | Test session store, mocked clock, multiple roles/sample accounts | Tests assert correct server state and business behavior |
| Post-staging deploy | ZAP baseline/DAST within scope, inspect cookies and headers, test authenticated routes | Staging HTTPS, sample accounts, context/login config, scan limits | Target routes actually reached; findings backed by evidence |
| Pre-release testing | Role-based API tests, test refresh/revoke/replay in authorized flows | Multi-session scenarios, sample data, test permissions | Expiration, role changes, and logout covered and traceable |
| Post-fix | Re-run SAST/DAST and regression tests | Same scenarios before/after fix; sanitized reports | Controls verified, no related regressions introduced |

Example SAST run on an in-scope repository:

```bash
semgrep scan --config auto --json --output semgrep-auth-results.json
```

`--config auto` only provides a baseline set of built-in rules; **it does not guarantee full detection of session and business authorization flaws**. For CodeQL, configure analysis for the right languages, branches, and actual build steps. Critical scenarios like "does logout revoke the session store?" usually require dedicated tests.

With ZAP, configure contexts for approved origins/hosts, verify session persistence, login/logout actions, CSRF tokens, and role-based accounts. Run **baseline/passive** scans at suitable points, and permit active scans only in approved environments, windows, and test datasets. Active scans can send state-changing requests, so restrict targets and traffic. After scanning, verify whether the session remained valid and the crawler reached protected pages; a scan that only sees the login page proves nothing about post-login security.

### 9.1. What Should Be Covered by Stable Automated Tests

- For auth cookies, test that login responses always set `Secure`, `HttpOnly`, and policy-compliant `SameSite`, along with expected `Path`/`Domain`.
- After login or privilege change, a new session ID is created; the previous session does not retain elevated rights.
- The session store rejects expired, revoked, or disabled-account sessions.
- State-changing endpoints reject requests missing expected CSRF controls per design.
- Account A cannot read or edit B's private records; test sensitive roles.
- Logout and other revocation events invalidate sessions/tokens properly, even if the client retains the old string.

In quality gates, tie results to **commit, release, environment, and scenario**. Do not use "0 alerts" as the sole metric if ZAP failed to authenticate or SAST rules do not cover the active framework. Triaged alerts should include justification, review deadlines, and re-test records.

## 10. Self-Practice Exercise

**Scenario:** after a student logs out, the app deletes the `sid` cookie from the browser, but the session store retains the record for 60 minutes. In staging, the team replays the `sid` value generated from **their own test account** and `/api/me` still returns `200`.

Answer:

1. Can you conclude logout revoked the session on the server? **No; evidence shows the old ID remains valid.**
2. Where should SAST focus? **The logout handler, session middleware, and session store deletion/revocation operations.**
3. What should DAST or API regression tests verify? **After logout, any request using the old ID is rejected and no data is returned.**
4. If you only set `Max-Age=0`, is the root cause fixed? **No, because a copied session ID can still be replayed if the server has not revoked it.**
5. What should the report contain? **Environment and version, reproduction steps using test accounts, token-redacted before/after responses, impact, fix location, and re-test results.**

### Checklist Before Evaluating Login Sessions

- [ ] Identify the auth type (server session, bearer access token, JWT/refresh token, OAuth/OIDC, etc.) and who issues/revokes credentials.
- [ ] Distinguish functional cookies from cookies carrying auth secrets; check attributes of each cookie.
- [ ] Verify HTTPS and appropriate cookie scope; never store secrets in logs, URLs, or artifacts.
- [ ] Verify session ID creation/rotation at login and privilege transitions.
- [ ] Test both authentication **and** object-level authorization across multiple test accounts.
- [ ] Ensure CSRF defenses exist for sensitive actions when auth relies on auto-sent cookies.
- [ ] Enforce idle timeout, absolute timeout, and revocation policies on logout/password change/risk events.
- [ ] Correlate SAST results with active code paths; correlate DAST results with traversed endpoints and roles.
- [ ] Every alert has sanitized evidence, triage conclusion, and a re-test plan.
- [ ] CI/CD has regression checks for critical behaviors; untested flows are explicitly documented.

**Remember:** Cookies are a browser state-transport mechanism; sessions/tokens determine how the system identifies a request; and authorization determines what that request is allowed to do. Security is complete only when **cookie configuration, credential lifecycle, and per-resource permission checks** are all enforced and verified. SAST lets you inspect source code; DAST lets you observe the running app; business-logic tests verify permission boundaries that automated scanners struggle to infer completely.
