# Token Refresh and Handling Expired Sessions During Long Scans

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **access tokens**, **refresh tokens**, **ID tokens**, and **session cookies**; explain the lifecycle, lifetime, revocation, and usage boundaries of each.
- Detect when a DAST run has lost authentication, even if the tool keeps running and the final HTTP responses return status 200.
- Design mechanisms to **verify sessions, refresh tokens, or re-authenticate** per test account, including preventing concurrent refresh calls and enforcing bounded error handling.
- Accurately evaluate HTTP 401, 403, 302, identity provider responses, token scopes, CSRF, and session state transitions.
- Integrate long-session testing into **OWASP ZAP/CI/CD**, store valid evidence, and avoid counting anonymous requests after logout as authenticated tests.
- Triage alerts and correlate source code using Semgrep/CodeQL with DAST runtime behavior without overstating claims beyond the evidence.

## 1. Context: Why Do Long Scans Drift Easily?

In the **DEVSECOPS_SAST_DAST** module, DAST sends or observes requests to a **running application**. Many APIs require a logged-in session or access token. A ZAP scan may span multiple rounds of spidering, API discovery, passive checks, active checks, and multi-role assessments. Meanwhile, tokens/cookies can expire, rotate, be revoked, or lose validity as server-side state changes.

For example, test account `MEMBER_A` logs in at 09:00 with an access token lifetime of roughly 15 minutes. The job runs 70 minutes. If the tool fails to detect expiration at 09:15, most subsequent requests may receive only:

- **401 Unauthorized** from the API;
- **302 Location: /login**, where the tool auto-follows the redirect and sees **200 OK** on the login page;
- **403 Forbidden** because the session lost its expected role/scope or a gateway/WAF blocked it;
- **200 OK** with an error body or SPA shell instead of expected API data.

The job may still finish with zero technical errors. That **does not prove the features were tested as `MEMBER_A`**. A “no vulnerabilities found” verdict built on such data carries high risk of missed flaws.

**Principle:** Every DAST result must be tied to the **identity, role, session state, timestamp, and deployed revision** of the actual requests. Scanner completion differs from login success and differs from test coverage.

### 1.1. How do SAST and DAST complement each other?

- **Semgrep/CodeQL (SAST):** locates token/session handling paths in code, such as JWT validation logic, middleware, refresh endpoints, cookie attributes, authorization guards, and token storage.
- **ZAP (DAST):** observes redirects, requests carrying cookies/bearer tokens, status codes, bodies, and endpoint behavior with valid vs. expired tokens.
- **Unit/integration tests:** precisely verify refresh mechanics, revocation, refresh-token rotation, concurrency, and business edge cases.

SAST can reveal where refresh is implemented without proving the gateway deployed the right config. DAST observes one environment and identity at runtime, yet cannot see every branch or internal flow inside the identity provider.

## 2. Credentials to Distinguish

### 2.1. Glossary table

| Component | Common Purpose | Where Used | Security Notes |
|---|---|---|---|
| Access token | Authorizes resource server calls within granted scope | `Authorization: Bearer` header to APIs | Usually short-lived; may be JWT or opaque token |
| Refresh token | Requests a new access token from the authorization server | Token endpoint, not business APIs | Sensitive, revocable/rotatable; not issued to all clients |
| ID token (OIDC) | Delivers authentication outcome claims to an OIDC client | Validated by client per OIDC | Never substitute for access tokens on APIs just because it is a JWT |
| Session cookie | Identifies/maintains app session via cookie mechanism | Auto-sent by browser per Domain/Path/Secure/SameSite | Often holds session ID; needs HttpOnly/Secure and CSRF controls |
| CSRF token | Binds state-changing requests to an authorized session/origin per design | Form/header/body depending on app | Do not equate with access/refresh tokens |
| API key | Identifies client or integration privileges per API design | Header or approved delivery channel | May not represent a specific user/role |

**Bearer tokens:** anyone holding a valid token can generally use it within its granted scope. Never expose tokens in URLs, logs, screenshots, reports, commits, or unprotected environments.

**Access tokens are not always JWTs.** Scanners cannot inspect payloads of opaque tokens to guess expiration. Even with JWTs, `exp` is only one signal; the server can revoke tokens, change permissions, enforce audience/issuer/scope, or reject tokens by policy.

### 2.2. Two common session models

**Model A — Web application session cookies:**

~~~text
Browser -> POST /login -> App
App -> Set-Cookie: __Host-session=...; Secure; HttpOnly; Path=/; SameSite=Lax
Browser -> GET /api/me (auto-sends Cookie per policy) -> App
App -> looks up server session and permissions -> response
~~~

A session can expire server-side while the cookie remains in the browser. Client-side cookie `Max-Age`/`Expires` does not necessarily match server session lifetime.

**Model B — OAuth 2.0 access-token APIs:**

~~~text
Test client -> Authorization Server: request token via approved flow
Authorization Server -> Test client: access token (possibly with refresh token)
Test client -> Resource API: Authorization: Bearer <ACCESS_TOKEN>
Resource API -> Test client: data or 401/403
~~~

OAuth 2.0 is an authorization framework; OIDC adds a user identity layer. The authorization server/IdP and resource server may be separate systems with **distinct URLs and test permissions**. Never let ZAP automatically scan a third-party IdP simply because the app redirects there.

## 3. How Do Access Token Expiration and Refresh Tokens Work?

### 3.1. Conceptual lifecycle

~~~mermaid
flowchart TD
    A[Log in or obtain test token] --> B[Valid access token]
    B --> C[Send authenticated request]
    C --> D{Token still usable?}
    D -->|Yes| E[Inspect response and verify role]
    D -->|Near expiry| F[Refresh or re-login via approved flow]
    D -->|Rejected| G[Classify cause and check session]
    F --> H{New credential obtained?}
    H -->|Yes| B
    H -->|No| I[Stop authenticated checks; mark blocked]
    G --> I
    E --> C
~~~

Tokens expire over time, and can also lose validity early due to logout, password changes, revocation, role/scope updates, session invalidation, or server reconfiguration. Both **proactive time-based refresh** and **actual response checking** are required.

### 3.2. HTTP refresh token example (illustrative)

Some authorization servers exchange refresh tokens at a token endpoint:

~~~http
POST /oauth/token HTTP/1.1
Host: auth-staging.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REDACTED_TEST_REFRESH_TOKEN>
~~~

A success response may look like:

~~~json
{
  "access_token": "<REDACTED_NEW_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<REDACTED_NEW_REFRESH_TOKEN>",
  "scope": "reports:read"
}
~~~

Simplified example: **real token endpoints may require client authentication** as configured; not all systems return a new refresh token or use `/oauth/token`. Some apps withhold refresh tokens from scanners and require re-login through the backend/browser. Your environment's OAuth/OIDC documentation and IdP configuration define the valid flow.

Key points:

1. Refresh tokens go to the **approved authorization server**, never to business APIs.
2. When the server issues a **rotated refresh token**, the client must replace the old one and never reuse the invalidated token.
3. If a refresh token is revoked or expired, repeated retries can lock the session or trigger reuse detection; halt per policy.
4. Verify the new token carries the **expected account/tenant, issuer, audience, and scope**. Successful refresh does not guarantee test privileges stayed intact.
5. Never store old or new tokens in logs or CI artifacts; record only non-sensitive metadata such as refresh time, test account ID, and outcome.

### 3.3. Rotation and concurrency requirements

With **refresh token rotation**, once a refresh succeeds, the previous token becomes invalid. If multiple requests detect impending expiration and **concurrently refresh using the old token**, one may succeed while others fail; some servers interpret reuse of an old token as theft and revoke the entire token family.

**DAST consequence:** Manage each user's session via a **single refresh coordinator**. While one task refreshes, other requests needing tokens should await that single refresh outcome rather than firing parallel refresh calls. Never share one refresh token across independent workers/roles unless the system explicitly supports it.

## 4. Deciding When to Refresh

### 4.1. Proactive pre-expiry refresh

If the authorization server returns `expires_in`, the runner can record the **token receipt timestamp** and schedule a refresh before expiry—when remaining time drops below a safety margin. Tune the margin to network latency, clock skew, and request durations; no single fixed number fits all systems.

Illustrative timeline:

~~~text
10:00:00  receive access token, expires_in = 900 seconds
10:13:00  trigger refresh with 120-second safety margin
10:13:01  receive new access token
10:13:02  verify GET /api/me with new token
10:13:03  resume scanning with new credential
~~~

Note that `expires_in` usually measures duration from issuance/receipt per API contract; use a monotonic clock immune to wall-clock jumps when computing intervals within the same process. If the runner restarts, derive expiration cleanly from persisted issuance metadata rather than trusting stale in-memory state.

### 4.2. Reacting when the server rejects requests

Do not assume every failure is an expired token:

| Observation | Possibilities | Appropriate Decision |
|---|---|---|
| 401 from resource API | Missing, expired, wrong-audience, revoked, or malformed token | Check identity endpoint/token state; refresh/re-login only per policy |
| 403 from resource API | Authenticated but lacks permission, WAF block, or other policy | Inspect role/scope and response source; **do not loop refreshes** |
| 302 `/login` | Lost web session or normal redirect flow | Inspect `Location`, redirect chain, logged-out indicators |
| 200 `text/html` on JSON endpoint | SPA shell, login HTML, or error page | Compare Content-Type, body, and account indicators |
| 400 `invalid_grant` at token endpoint | Refresh token expired, revoked, already used, or invalid | Stop refreshing; re-authenticate cleanly if permitted |
| 429 at token endpoint | Rate limited | Honor `Retry-After`/backoff policy; do not increase load |
| 5xx from IdP/API | System or intermediary error | Classify transient, bounded retry; do not infer bad credentials |
| 401 on `/api/me` while other resources return 200 | Per-API policies differ or cached responses | Investigate actual mechanism; do not assume whole session is fine |

**401 does not always mean “refresh immediately.”** A valid token might have the wrong audience; refreshing repeatedly will not fix that. **403 does not mean refreshing will grant extra privileges.** Base reactions on the auth contract and application policies.

## 5. Session State Machine for Scanners

A long-running scan runner should treat identity as a verifiable state machine, not a static token string set at startup.

| State | Meaning | Action |
|---|---|---|
| `UNAUTHENTICATED` | No valid session to scan protected content | Log in / acquire test token via permitted flow |
| `AUTHENTICATED` | Session verified for right user/role | Send in-scope requests |
| `REFRESH_NEEDED` | Token nearing expiry or session suspect | Pause issuing new requests with old credential |
| `REFRESHING` | Single active refresh underway for that identity | Only one thread refreshes; others wait for result |
| `REVERIFYING` | New credential received, identity unverified | Call verification endpoint like `/api/me` |
| `REAUTH_REQUIRED` | Refresh unsupported/expired but re-login allowed | Perform controlled re-login |
| `BLOCKED` | Unable to verify session with intended role | Stop authenticated checks; record cause and gap |

~~~mermaid
stateDiagram-v2
    [*] --> UNAUTHENTICATED
    UNAUTHENTICATED --> AUTHENTICATED: Login + identity check OK
    AUTHENTICATED --> REFRESH_NEEDED: Near expiry / suspect session loss
    REFRESH_NEEDED --> REFRESHING: Refresh allowed
    REFRESHING --> REVERIFYING: New credential received
    REVERIFYING --> AUTHENTICATED: Identity and scopes OK
    REFRESHING --> REAUTH_REQUIRED: Refresh unavailable/invalid
    REAUTH_REQUIRED --> REVERIFYING: Re-login succeeded
    REFRESHING --> BLOCKED: No recovery path
    REVERIFYING --> BLOCKED: Identity mismatch
    REAUTH_REQUIRED --> BLOCKED: Re-login failed
    BLOCKED --> [*]
~~~

**Beware of in-flight requests:** If an old token expires while the scanner already dispatched parallel requests, some responses may fail. Mark those requests **ineligible for evaluating authenticated behavior**, or retry where method and side-effect safety allow—never silently count them as covered.

### 5.1. Controlled token-management pseudocode

~~~text
function getCredentialFor(role):
    state = sessions[role]
    lock(state)
    if state.invalid_or_identity_unverified:
        markRoleBlocked(role)
        unlock(state)
        return NONE

    if state.expiresSoon:
        if state.refreshInProgress:
            waitForRefreshResult(state)
        else:
            state.refreshInProgress = true
            result = refreshOnceUsingAllowedFlow(state)
            if result.success:
                replaceAccessAndRotatedRefreshTokenAtomically(state, result)
                state.verified = verifyIdentityAndScopes(state)
            else:
                state.verified = false
            state.refreshInProgress = false

    credential = state.accessToken if state.verified else NONE
    unlock(state)
    return credential

function executeAuthorizedTest(role, testCase):
    credential = getCredentialFor(role)
    if credential is NONE:
        return BLOCKED_AUTH

    response = sendAllowedRequest(testCase, credential)
    if looksLoggedOut(response):
        markSessionSuspect(role)
        return INCONCLUSIVE_AUTH

    return evaluateAgainstExpectedBehavior(response, testCase)
~~~

This is an **illustrative algorithm**, not tested code or a ZAP API. In real implementations, avoid holding a blocking lock across network I/O if lock contention stalls workers; use single-flight/future/atomic update patterns. Callers acquiring tokens should re-check validity right before sending, and the runner must track which requests used the old token.

Never auto-retry requests with **side effects** after suspecting session loss: a POST/PATCH may already have executed before the error surfaced. For state-mutating operations, retry only when the API supports idempotency keys and policy allows, or use dedicated controlled tests.

## 6. Special Cases with Session Cookies

### 6.1. Unexpired cookie does not mean valid session

~~~http
Set-Cookie: __Host-session=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A cookie may remain in the cookie jar while the server deleted the session upon logout, password change, idle timeout, or key rotation. Conversely, a new `Set-Cookie` after renewal requires the client to update its stored value. The scanner needs **per-identity cookie jar/session management** and logged-in indicator checks.

### 6.2. Session rotation and cookie scope

An application may issue a new session ID after login or step-up authentication to mitigate session fixation. If the runner keeps sending the old cookie, later requests revert to anonymous. Always:

- Observe and store new cookies in **each account's isolated session store**.
- Respect Domain, Path, Secure, SameSite, and browser policies when replaying in browsers.
- Never transfer cookies across hosts if attributes and permissions disallow it.
- Never copy cookies from `MEMBER_A` to `MEMBER_B` or across independent scan jobs.
- Never log raw `Cookie`/`Set-Cookie` headers.

**HttpOnly** restricts page JavaScript from reading cookies, yet does not stop browsers from sending them per policy. **SameSite** mitigates certain CSRF vectors, but does not replace CSRF tokens or Origin checks where required.

### 6.3. CSRF tokens may change alongside sessions

In form/session apps, state-changing requests may require a CSRF token fetched from a form, meta tag, or approved endpoint. Tokens can be bound to the session or rotated per design.

An automated request failing 403 due to a stale CSRF token **does not mean the account lost login**. The scanner must:

1. Confirm session validity via a read-only identity endpoint.
2. Check how the app issues and cycles CSRF tokens.
3. Fetch a fresh token via an approved flow prior to sensitive requests.
4. Never bypass or disable CSRF “to let the scanner run” if doing so invalidates test fidelity.

CSRF tokens, session cookies, and access tokens are separate artifacts. A login manager refreshing only access tokens will not automatically update CSRF tokens needed by POST requests.

## 7. OAuth/OIDC, SSO, MFA, and Automation Limits

An SSO website may involve IdP redirects, Authorization Code + PKCE, browser cookies, consent screens, MFA, and `state` parameters. A raw HTTP script posting username/password typically **cannot reproduce** this flow and may be rejected by the IdP.

Permitted approaches in test environments:

- Use a **test identity provider** or sandbox tenant with dedicated accounts.
- Use **browser-based authentication** or scripts compatible with your installed ZAP version/add-ons.
- Use an organization-approved test token issuance flow—never impersonate users with `client_credentials` when testing per-user authorization.
- Use an isolated integration harness issuing short-lived role tokens rather than storing passwords or long-lived refresh tokens in repos.
- If MFA or CAPTCHA cannot be safely automated within scope, mark login-dependent cases **BLOCKED** rather than attempting to bypass production controls.

**Do not abuse admin accounts:** Admin accounts expose more endpoints, yet scanning as admin widens privileges and blast radius. Authorization testing requires lower-privileged accounts and synthetic data to verify denial.

### 7.1. Client credentials differ from user sessions

Tokens issued to service accounts carry application privileges rather than a logged-in end-user identity. If the goal is checking “can `MEMBER_A` read `MEMBER_B`'s order,” `client_credentials` tokens are generally **not equivalent** to `MEMBER_A`'s token. Always log principal/role/audience/scope in results.

### 7.2. New token, wrong identity

A misconfiguration might let refresh succeed while issuing a token for a default service account or different tenant. Therefore, after every refresh or re-login, verify **expected user ID, role, and tenant**, not just that `access_token` is non-empty or the API returned 200.

## 8. OWASP ZAP: Maintaining State Across Long Scans

When running ZAP against authenticated apps, treat these configuration areas as **distinct responsibilities**:

| Component | Role | Verification Question |
|---|---|---|
| Context and include/exclude | Restricts permitted URLs and resources | Could the scan spill into IdP, external hosts, logout, or destructive endpoints? |
| Authentication method | How initial session or re-login occurs | Does form, browser, or script replay the valid flow? |
| Session management | How cookies/tokens persist across subsequent requests | Does it track `Set-Cookie`/token rotation? |
| User | Specific test account and credentials | Right role/tenant, isolated across jobs? |
| Logged-in/logged-out indicators | Detects valid vs. lost sessions | Relies on stronger proof than HTTP 200? |
| Reauthentication/refresh orchestration | Recovers sessions or fetches new tokens safely | Concurrency lock on refresh, bounded retries, re-verification? |
| Scan/reporting job | Records findings per executed request | Distinguishes requests before vs. after session loss? |

Menus, add-ons, and **ZAP Automation Framework** YAML syntax vary by version and auth mode. Do not assume a universal YAML key like `refreshToken` exists for every integration. Complex OAuth/OIDC setups may need browser-based auth, auth scripts, or an organization-controlled token issuer. Confirm what your installed ZAP version supports before running in CI.

### 8.1. Configuring reliable login indicators

**Weak indicators:**

~~~text
HTTP status == 200
Page contains "Welcome"
Cookie present in request
~~~

**Stronger indicators:**

~~~text
GET /api/me returns well-formed JSON
response.userId == test-member-a
response.role == MEMBER
response.tenantId == T1
Request actually reached API, not login/gateway page
~~~

The verification endpoint must be **read-only**, low-impact, stable, in-scope, and run with the account's real credential. Add cache-busting headers or verify backend logs if caching could produce stale indicators. When apps return 200 with JSON error payloads, inspect body fields rather than status alone.

### 8.2. Where should checkpoints be placed?

- **Before starting the scan:** log in and verify identity.
- **After refresh or re-login:** verify identity, role, tenant, and scope.
- **Between phases:** e.g., post-spider, pre-active scan, and after endpoint batches.
- **On suspected session loss:** 401, login 302, unexpected HTML, or app-defined error codes.
- **Before finalizing coverage:** confirm requests executed in the intended logged-in state.

Checkpoints can trigger by **elapsed time, request count, or job phase**, tuned to token TTL and app volatility. On a 2-hour job with a 10-minute TTL, checking only at start and end is insufficient.

### 8.3. Avoid drifting into the IdP or logout endpoints

Redirecting to an IdP is part of the **login flow**, not permission to spider or active-scan IdP infrastructure. Separate permitted auth traffic from security-scan targets. Exclude logout, revocation, password-reset, email-sending, payment, and deletion endpoints from uncontrolled active scanning.

### 8.4. Passive scanning vs. active scanning

**Passive scanning** inspects already captured traffic without injecting attack payloads. However, **spiders and traffic-generating clients still send real requests**, and active scans add load and state mutations. If a token expires, the passive scanner may report login-page findings against API routes—a mismatch of **observed target**.

Set request, duration, rate, and forbidden-operation caps even in staging. Never blindly replay POST requests just to “regain coverage” after session loss.

## 9. Example: 90-Minute Scan with a 20-Minute Token Lifetime

Suppose staging issues an access token for `MEMBER_A` at 10:00 with a 20-minute lifetime. The planned scan runs 90 minutes across 120 approved route/method/role cases.

### 9.1. Without refresh management

~~~text
10:00  MEMBER_A login succeeds
10:01  GET /api/me -> 200 userId=member-a
10:10  Spider -> 200 JSON from authorized APIs
10:21  GET /api/orders -> 302 /login
10:21  GET /login -> 200 HTML
10:40  Scan keeps hitting login responses
11:30  Job finishes: 0 alerts; many 200s recorded
~~~

**Invalid conclusion:** “90-minute authenticated scan, zero vulnerabilities found.”

Accurate conclusion: account verified at 10:01; evidence of session loss at 10:21. Any cases requiring `MEMBER_A` after that point are **unverified** and must be marked blocked/inconclusive unless separate evidence shows the session recovered with the right role. Do not guess the exact minute of expiration from one response: if checkpoints were sparse, investigate the interval between checks.

### 9.2. With refresh and re-verification

~~~text
10:00  Login -> token A, /api/me OK
10:17  Refresh A once -> token B
10:17  /api/me with token B -> MEMBER_A right tenant
10:35  Refresh B -> token C
10:35  /api/me -> MEMBER_A right tenant
10:54  Refresh C -> token D
10:54  /api/me -> MEMBER_A right tenant
11:12  Refresh D -> token E
11:12  /api/me -> MEMBER_A right tenant
11:30  Analyze results, correlate requests and coverage
~~~

This timeline is **illustrative**, not a fixed schedule for every environment. If any refresh fails or `/api/me` reports the wrong account, the job must log the timestamp and stop counting affected requests as authenticated.

### 9.3. Counting valid test cases instead of raw requests

An endpoint can receive hundreds of requests while still remaining untested for the right role or object ID. Example:

| Outcome | Matrix Cases |
|---|---:|
| PASS: ran with right account and matched expectation | 76 |
| FAIL: behavior diverged from expectation, needs triage | 8 |
| BLOCKED_AUTH: lost session or failed to acquire token | 21 |
| NOT_RUN: missing test data / out of time window | 15 |
| **Total** | **120** |

The valid-evidence execution rate is **(76 + 8) / 120 = 70%**, not 100%. PASS/FAIL reflect security outcomes of executed cases; `BLOCKED_AUTH` and `NOT_RUN` must never be counted as PASS. Record detected security discrepancies as well, not just percentages.

## 10. Separating Application Defects from Scan Environment Errors

### 10.1. Triage matrix

| Symptom | Possibilities | Check Before Concluding |
|---|---|---|
| 401 after some time | Access token expired or revoked | Timestamp, scope/audience, `/api/me`, token endpoint |
| 403 on POST while GET `/api/me` still passes | CSRF, function permission, WAF, or policy | CSRF token, role, headers, response origin |
| 302 login then 200 HTML | Cookie session lost, scanner followed redirect | Response chain, cookie jar, logged-out indicators |
| 200 JSON with different `userId` | Mixed sessions or refresh switched principal | Account isolation, secrets, user/tenant configs |
| 400 `invalid_grant` on refresh | Refresh token bad/expired/already used | Rotation, race condition, revocation, IdP policy |
| New token cannot reach API | Different scope/audience, changed permissions | Claims or introspection if allowed, API policy |
| Consecutive 429s | IdP/API rate limiting | `Retry-After`, scan speed, recovery caps |
| 500/502/503 on login | IdP/backend outage or overload | Logs and staging health; do not guess bad password |
| Slow requests and timeouts | Server overload, proxy timeout, network | Check whether request mutated state before retrying |

### 10.2. Four common sources of false alarms

1. **Scanner treats login responses as API responses.** A “missing CSP/cookie” alert may attach to an API route when the response was actually the login page.
2. **Scanner treats 403 as sound authorization.** The 403 may come from a stale CSRF token, WAF, or IdP rather than business permission checks.
3. **Scanner assumes every endpoint was scanned.** After logout, protected routes were never executed.
4. **Scanner loops refresh/token requests concurrently.** This triggers rate limiting or token-reuse revocation, causing further request failures.

A defect that **could not be reproduced because the token expired** is not a false positive. Re-test with a valid session and context, or mark unresolved/blocked if verification isn't possible.

### 10.3. When can a true vulnerability be confirmed?

Suppose `MEMBER_B` reads `MEMBER_A`'s order via `GET /api/orders/ORD-A`:

- Prove the token belonged to **`MEMBER_B`**, was valid, and targeted the right tenant.
- Have synthetic data proving `ORD-A` belongs to `MEMBER_A` without sharing access to B.
- Verify the response came from the real API, not a cache or login HTML.
- Confirm intended access policy from business requirements.

When all hold, this can confirm BOLA/IDOR. Refreshing tokens mid-scan must never obscure which identity and object owner belonged to the test case.

## 11. Integrating Semgrep/CodeQL and Spring Security

When DAST exposes session loss or broken authorization, inspect source code in areas such as:

| Java/Spring Component | Review Question | What DAST Observes |
|---|---|---|
| Spring `SecurityFilterChain` | Which routes require auth/roles, which are `permitAll`? | Anonymous vs. authenticated responses |
| JWT verifier / resource server | Are issuer, audience, signature, lifetime, and scopes validated properly? | 401/403 with valid vs. invalid test tokens |
| Session store and timeouts | Do idle/absolute TTLs and rotation match policy? | Login persistence over time |
| Token refresh service | Are refresh tokens, rotation, revocation, and reuse checked? | Permitted refresh outcomes in staging |
| `AuthenticationEntryPoint`/`AccessDeniedHandler` | Are 401/403/redirects clear for browser vs. API callers? | Responses and redirect chains |
| CSRF and cookie config | Are CSRF tokens bound to sessions and cookie flags appropriate? | Rejected POSTs, `Set-Cookie`, request headers |
| Object-level authorization | Does service/repository check owner/tenant before returning data? | A/B and cross-tenant comparisons |

Semgrep finds suspicious config patterns and call sites; CodeQL traces data/control flows where queries support them. **The absence of an annotation does not prove missing auth**, because enforcement may live in filter chains, gateways, or services. Likewise, `@PreAuthorize` alone does not prove every object is protected properly.

### 11.1. Sample identity endpoint for checkpoints

~~~java
@RestController
class IdentityController {
    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("userId", authentication.getName());
    }
}
~~~

This sample merely illustrates reading identity from the security context. In production:

- Protect the endpoint with proper authentication config.
- Return **verified** role/tenant metadata when needed; never trust client-supplied headers.
- Avoid leaking secrets or tokens in responses.
- Prevent shared caching from skewing identity checks.
- Never assume `authentication` is non-null on every route; declare access rules explicitly.

`/api/me` does not prove an account is authorized on every resource. It serves solely as a **checkpoint** for session state and identity at request time.

## 12. Logging Evidence and Securing Secrets in CI/CD

### 12.1. Illustrative scan record

~~~yaml
scan_id: dast-session-staging-001
application: example-checkout
environment: staging
deployment_revision: "<COMMIT_SHA>"
allowed_hosts:
  - "app-staging.example.test"
  - "auth-staging.example.test" # only approved authentication traffic
identity:
  id: MEMBER_A
  expected_role: MEMBER
  expected_tenant: T1
credential_source: "CI secret manager"
session_policy:
  refresh_strategy: "approved OAuth token flow"
  early_refresh_margin_seconds: 120
  max_refresh_attempts_per_event: 1
  identity_check: "GET /api/me"
scan_scope:
  include:
    - "GET /api/me"
    - "GET /api/orders/**"
  exclude:
    - "POST /logout"
    - "production transaction endpoints"
results:
  pass: 76
  fail: 8
  blocked_auth: 21
  not_run: 15
status: INCOMPLETE_AUTH_COVERAGE
~~~

This is a **conceptual test/reporting schema**, **not a directly executable ZAP Automation Framework config**. Real pipelines must match your ZAP version's schema and auth methods. Separate IdP hosts approved solely for **permitted login/refresh** from hosts approved for **active security scanning**.

### 12.2. Secrets and logs must be protected

- Use a **secret manager or masked CI secrets**; never commit passwords, access tokens, or refresh tokens to repos.
- Separate secrets per role and tenant with least privilege; prefer revocable test accounts.
- If HTTP traces must be saved, **redact `Authorization`, `Cookie`, `Set-Cookie`, CSRF tokens, refresh tokens, PII, and real data** before exporting.
- Never put tokens in URLs/queries where history, proxies, referers, and logs capture them.
- Restrict artifact access, retention, and deletion; avoid sharing unsanitized HAR files.
- Ensure IdP or runner error outputs never dump raw request bodies containing refresh tokens.
- If a refresh token may have leaked, follow incident revocation/response procedures immediately rather than continuing to scan with it.

## 13. Pipeline Strategy: Fail Closed on Session Loss

### 13.1. Separated phases

~~~mermaid
flowchart TD
    A[Deploy staging and fixtures] --> B[Verify scope and test data]
    B --> C[Log in / issue tokens per role]
    C --> D[Verify identity/scope/tenant]
    D --> E[DAST phase with checkpoints]
    E --> F{Session still valid?}
    F -->|Yes| G[Proceed to next phase]
    F -->|No| H[Bounded refresh or re-login]
    H --> I{Recovery and verification OK?}
    I -->|Yes| G
    I -->|No| J[BLOCKED_AUTH and stop affected cases]
    G --> K[Reconcile coverage and findings]
    J --> K
    K --> L[Policy gate and report]
~~~

A security pipeline must separate:

1. **Tool success:** ZAP/API client executed and wrote a report cleanly.
2. **Authentication success:** checkpoints verified the session carried the right user/role.
3. **Coverage success:** endpoint + method + role + data cases ran with valid evidence.
4. **Security result:** cases passed/failed policy or findings were triaged.

A job returning exit code 0 that failed authentication **must never pass as an authenticated scan**. Unexecuted cases remain `BLOCKED_AUTH`/`NOT_RUN` and feed into agreed release gates.

### 13.2. Choosing a recovery policy

| Failure Type | Automated Recovery | Notes |
|---|---|---|
| Access token nearing expiry per trusted metadata | Single refresh with per-user lock | Re-verify identity/scope/tenant |
| Cookie session logged out | Re-login via approved test flow | Avoid infinite loops or bypassing MFA/protections |
| Refresh returns `invalid_grant` | Do not retry old refresh token | Re-login if allowed; otherwise `BLOCKED` |
| Token endpoint 429 | Back off per policy, honor `Retry-After` | Do not storm with requests |
| API returns 403 due to privileges | Do not switch roles to bypass denial | Evaluate against test case expectation |
| POST request times out after dispatch | Do not auto-retry | Verify side effects/idempotency first |
| SSO redirects to host outside scan allowlist | Halt out-of-scope scanning | Use only explicitly approved auth flows |

### 13.3. Recording uncertainty intervals

If a checkpoint at 10:05 passed, yet by 10:25 the session was lost, you cannot assume a request at 10:18 was authenticated. Use logs/request-level evidence to narrow the exact state; if evidence is missing, mark the uncertain window **INCONCLUSIVE** and re-run only safe cases under a verified session.

Shorter checkpoint intervals, per-request timestamps, and separating gateway/login responses from API data improve result confidence far more than simply increasing total request counts.

## 14. Lab Exercise: Managing Tokens in a 75-Minute Scan

**Scenario:** A staging API has three test roles: `MEMBER_A`, `MEMBER_B`, and `ADMIN_T1`. The API uses bearer access tokens with a 15-minute lifetime and refresh token rotation. The team is approved to test GET on synthetic orders and POST synthetic order creation via separate integration tests. The identity provider permits only approved login/refresh requests—no active scanning of the IdP.

### Task A — Design the lifecycle

Diagram the flow from login, `/api/me` verification, per-role scanning, proactive refresh, identity re-verification, and halting when refresh fails. Explain why a single coordinator should serialize refreshes per role under concurrent requests.

### Task B — Analyze the trace

~~~text
08:00 MEMBER_A login OK; token A expires after 15 minutes
08:01 GET /api/me -> 200 userId=member-a
08:14 GET /api/orders/ORD-A -> 200 JSON
08:16 GET /api/orders/ORD-B -> 302 /login
08:16 GET /login -> 200 text/html
08:18 GET /api/me -> 401
08:30 ZAP finished: 0 alerts
~~~

**Question:** Can requests after 08:16 be reported as authenticated testing? What does `GET ORD-B` initially returning 302 prove? What is needed before assessing BOLA/IDOR on `ORD-B`?

### Task C — Concurrent refresh race

Two workers see token A nearing expiry and both refresh using refresh token R1. Worker 1 receives access token B + refresh token R2; Worker 2 receives `invalid_grant`. State the likely cause and how to fix token management. Should R1 be retried?

### Task D — Distinguishing status codes

A `POST` request by `MEMBER_A` returns 403, yet `GET /api/me` still returns the right `userId`. List at least three causes besides “token expired” and how to verify safely. Explain why infinite refreshes or disabling CSRF are wrong fixes.

### Task E — Measuring coverage

A matrix has 50 cases: 30 PASS, 4 FAIL, 10 `BLOCKED_AUTH`, and 6 `NOT_RUN`. Calculate the valid-evidence execution rate and explain why 0 scanner alerts cannot represent the 16 unexecuted cases.

### Answer Guide

1. **A:** Isolate sessions per user, serialize refresh, update tokens atomically, re-check `/api/me` post-refresh, accept results only when user/role/tenant match; halt/block on failed recovery.
2. **B:** Requests cannot count as authenticated after seeing 302 `/login` and 401 `/api/me` unless recovery is proven. Use a valid token for the intended role, synthetic ownership data, and inspect real responses before testing authorization.
3. **C:** Rotation invalidated R1 after the first refresh; parallel refreshes trigger failure and may trip reuse detection. Use a per-role single-flight/lock and store R2 for subsequent refreshes; never retry R1.
4. **D:** Missing functional permission, stale/wrong CSRF token, WAF/policy block, wrong scope or tenant. Verify via identity endpoint, logs, config, and approved tests without bypassing real defenses.
5. **E:** Valid-evidence cases = 30 + 4 = 34; rate = **34/50 = 68%**. The remaining 16 cases lacked valid execution conditions—they are not PASS and must be addressed.

**Completion criteria:** Solution includes a state diagram, bounded refresh/re-login policy, pre/post-refresh role checks, distinct handling of 401/403/302/429, classification of impacted requests, and accurate coverage reporting.

## 15. Checklist Before Finalizing a Long DAST Report

- [ ] App hosts and auth hosts approved for their respective roles; no out-of-scope IdP scanning.
- [ ] Separate test accounts per role/tenant; zero production tokens.
- [ ] Access tokens, refresh tokens, ID tokens, session cookies, and CSRF tokens handled distinctly.
- [ ] Lifetimes, rotation/revocation behavior, and valid refresh/re-login paths documented.
- [ ] No concurrent refreshes with the same refresh token; no infinite `invalid_grant` retries.
- [ ] Identity, role, tenant, and scope checkpoints run before scans, after refreshes, and between phases.
- [ ] Logged-out indicators rely on stronger proof than HTTP 200 or generic text.
- [ ] 401/403/302/429 and login/gateway responses separated from target API responses.
- [ ] Side-effecting POST/PATCH/DELETE never auto-retried blindly after network/session errors.
- [ ] ZAP session management and user contexts verified with real requests/responses.
- [ ] Affected cases on session loss marked `BLOCKED_AUTH`/`INCONCLUSIVE`, never silently PASS.
- [ ] Coverage reported by endpoint, method, role, object, and deployment revision.
- [ ] Tool execution, authentication success, coverage, and security findings separated.
- [ ] Tokens/cookies/secrets redacted; logs, HARs, and CI artifacts secured.
- [ ] Findings correlated against code/config and exact session state at time of observation.

## Summary

A long DAST scan is trustworthy only when the scanner **maintains or recovers the intended identity** across all requests requiring authentication. Access tokens, refresh tokens, and session cookies follow different lifecycles; refresh token rotation requires atomic updates and preventing concurrent refreshes with stale tokens. On 401, 403, 302, or anomalous responses, classify the cause, verify session state with identity evidence, and never count unauthenticated requests as valid coverage. OWASP ZAP provides runtime observation, while Semgrep/CodeQL and code review examine token, session, and authorization logic. In CI/CD, value comes from **evidence bound to role, timestamp, revision, and coverage**, not merely a clean exit code or zero alerts.
