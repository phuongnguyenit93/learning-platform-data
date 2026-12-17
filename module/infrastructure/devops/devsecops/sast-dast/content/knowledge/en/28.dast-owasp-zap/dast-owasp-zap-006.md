# Configuring Users, Login, and Valid Session Detection

## Learning Objectives

After this lesson, you can:

- Distinguish **Authentication** (verifying identity), **Session Management** (maintaining/revoking sessions), and **Authorization** (permission to perform actions on resources).
- Build a **Context** in **OWASP ZAP**, accurately restricting hosts, paths, request types, and authorized endpoints; define allowed scan targets and endpoints that must be excluded.
- Configure **Users** representing roles, tenants, resource owners, and session states; manage test accounts/secrets safely.
- Select or design an appropriate **authentication method**: form login, JSON/API login, browser-based login, script-based, or mechanisms supported by your ZAP version.
- Identify the **session management method**, cookies, bearer tokens, CSRF tokens, redirects, and token refresh steps when needed.
- Set up and verify **logged-in / logged-out indicators**; avoid mistaking an HTTP 200 login page, a 302 redirect to login, or a 403 permission denial for "logged in and sufficiently tested."
- Execute authenticated checks per user in a test environment, confirm **the session remains valid throughout the scan**, and measure coverage across private routes.
- Distinguish SAST alerts (Semgrep, CodeQL) from DAST evidence (ZAP) on a running application, and know when separate integration tests are needed for **BOLA/BFLA**.
- Design CI/CD workflows backed by **positive/negative controls, scan health, identity, coverage, and BLOCKED/INCONCLUSIVE states** rather than assuming "0 alerts = secure."
- Handle MFA, SSO/OIDC, SPAs, session timeouts, CSRF, logout, and rate limiting without disabling protections or scanning out of scope.

## 1. The Problem: Scanning Private APIs with a Genuinely Valid Login Session

Module **DEVSECOPS_SAST_DAST** aims to distinguish **SAST** (static code analysis) from **DAST** (testing running application behavior), use appropriate tools such as **Semgrep, CodeQL, and ZAP**, and bring trustworthy results into CI/CD. For DAST, result quality depends not only on rules or request counts, but on **the right role, right session, and right resource**.

Suppose the test system **reports-api** has:

~~~text
Base URL: https://reports.staging.example.test
Allowed: synthetic accounts and data in isolated staging
MEMBER_A / tenant T1: owns report RPT-A
MEMBER_B / tenant T1: does not own, not shared RPT-A
MEMBER_C / tenant T2: may not view reports belonging to T1
ADMIN_TEST: limited administrative permissions in test environment
ANONYMOUS: unauthenticated
~~~

Proper testing must answer:

1. Did ZAP send **requests to authorized hosts, methods, and routes**?
2. Did requests genuinely carry **MEMBER_A**'s identity (or the selected actor) rather than expired cookies?
3. Could the account reach **private routes** that its role is supposed to access?
4. When attempting cross-object access, are responses analyzed against **owner/tenant rules**, not status codes alone?
5. When a session expires during a long scan, does ZAP detect auth loss and recover legitimately, or keep scanning the login page?
6. Does the report clearly record what **was tested** and what was **not run, blocked, or out of scope**?

**Key takeaway:** A ZAP scan with zero alerts that sent every request as **ANONYMOUS** cannot conclude that private APIs are secure.

### 1.1. Three Easily Confused Control Layers

| Layer | Question | Usable Signals | Insufficient to Conclude |
|---|---|---|---|
| **Authentication** | Which principal sent the request? | Server session/token, fixture identity endpoint, auth events | Having a cookie or getting 200 from a login page |
| **Session management** | Is the session still valid, maintained, and revoked properly? | Valid actor-specific private responses, renewal/logout tests | A single login success at the start of a job |
| **Authorization** | Is the principal allowed to perform this action on this object? | Actor–action–object–tenant matrix, fixtures, and outcome checks | Every 403 proves business policy is right |

For instance, **MEMBER_A** may be properly logged in yet still forbidden to **DELETE** a report; **MEMBER_B** may be properly logged in yet forbidden to **GET RPT-A**. Lacking permission **is not** losing login. Clearly define this boundary before writing indicators.

### 1.2. Why Neither SAST Nor ZAP Replaces the Other

| Static Analysis | Dynamic Testing |
|---|---|
| Semgrep/CodeQL find guard/sink calls, dataflows, suspicious auth configs | ZAP observes HTTP responses/cookies/redirects while the API runs |
| Reads code without running the app | Needs a running host, networking, and valid accounts |
| Sees code paths never invoked in tests | Has evidence only for requests/actors/fixtures actually executed |
| Rules can emit false positives lacking framework context | DAST can have false negatives when login fails or sessions expire |

For example, a controller missing an authorization annotation is not necessarily vulnerable if a service or gateway enforces the guard. Conversely, ZAP receiving **403** might merely mean a CSRF/WAF layer blocked the request before reaching the owner-check policy. Correlate evidence and avoid overclaiming beyond scope.

### 1.3. High-Level Workflow

~~~mermaid
flowchart TD
    A[Approved scope and test environment] --> B[ZAP Context: include/exclude URLs]
    B --> C[Authentication & Session Management]
    C --> D[Users / Roles / Fixtures]
    D --> E[Test login + verify identity]
    E --> F{Authenticated positive control PASS?}
    F -->|No| G[BLOCKED_AUTH, fix config, do not count private coverage]
    F -->|Yes| H[In-scope spider/HTTP/API tests as user]
    H --> I[Monitor logged-in/out and session expiry]
    I --> J[Negative permission/tenant tests with right actors]
    J --> K[Triage findings, compute coverage, retain evidence]
    K --> L[CI gate + policy-aligned report]
~~~

**Do not enable active scans on production or real write/delete operations** just to boost request counts. This lesson uses **hypothetical accounts, objects, and endpoints in an authorized staging environment**; it is not an intrusion guide against unauthorized systems.

## 2. Preparing Before Configuring ZAP

### 2.1. Establishing Scope in Writing

Before scanning, system owners and testers agree on:

| Property | Lab Example |
|---|---|
| Environment | Isolated staging/test ring |
| Base URL | `https://reports.staging.example.test` |
| Host/port | Only hostnames/ports explicitly listed in approval |
| API scope | GET and approved safe routes |
| Authentication | Test accounts using cookies or bearer tokens per app |
| Users | `MEMBER_A`, `MEMBER_B`, `MEMBER_C`, `ADMIN_TEST` |
| Data | `RPT-A`, `RPT-B` created solely for the lab |
| Prohibited | Production, real payments, real email/SMS, other users' logout, destructive endpoints |
| Speed | Rate/concurrency approved by owner |
| Schedule | Test window, on-call owner, and stop thresholds |
| Evidence | Metadata and secret-redacted HTTP samples only |

Hostnames using the **example.test** domain are illustrative only; they are not live targets. Never guess real hosts from repo names or use random Internet URLs as targets.

### 2.2. User and Test Permission Matrix

| Principal | Tenant | `RPT-A` | `RPT-B` | Admin Functions |
|---|---|---|---|---|
| `ANONYMOUS` | None | No | No | No |
| `MEMBER_A` | `T1` | Allowed GET (owner) | No, if `RPT-B` belongs solely to B | No |
| `MEMBER_B` | `T1` | No | Allowed GET if owned by B | No |
| `MEMBER_C` | `T2` | No | No | No |
| `ADMIN_TEST` | Per lab policy | Only permissions granted by test policy | Only granted permissions | Limited |

For BOLA, a single test **`MEMBER_A GET RPT-A = 200`** only confirms the allowed path. You also need **`MEMBER_B GET RPT-A`** and **`MEMBER_C GET RPT-A`** to check owner/tenant isolation; negative tests must use **valid active sessions** of B/C.

### 2.3. Preparing Identities and Fixtures

1. Each test account has a **synthetic principal ID, role, and tenant** confirmed by the owner.
2. Each account has a **lab-dedicated password/token**, stored in a secret store or the environment's secure mechanism.
3. Resources have defined **owner, tenant, and sharing state**; never use real user IDs.
4. A valid route exists to verify the active account, e.g., `GET /api/reports/my` or a **staging-dedicated identity endpoint**.
5. A fixture reset and credential revocation/rotation policy exists post-scan.
6. Positive and negative controls exist for every actor tested.

Never put plaintext passwords into lessons, repositories, shared ZAP session files, or CI logs. ZAP session/export files can contain sensitive request headers, cookies, or bodies; protect access permissions and retention.

### 2.4. Checking Network/TLS Conditions Before Touching Auth

Confirm:

- Target uses the authorized **HTTPS host/port** with a valid certificate for the test environment.
- ZAP proxy, DNS, container network, and browser can reach the target.
- Check whether reverse proxies/gateways rewrite paths or set distinct session cookie domains/paths.
- Check whether rate limits/WAF/CSRF policies may affect tests.
- Confirm any SSO/login redirects to other hosts fall within **approved scope**.

**Never disable TLS verification as a default way to "fix login."** Certificate errors must be investigated and test-environment trust configured properly; never bypass certificates to inflate coverage.

## 3. Context in ZAP: Boundary for Users and Sessions

### 3.1. What Is a Context?

In ZAP, a **Context** groups URLs/requests belonging to an application scope, attaching settings such as **authentication, session management, users**, and include/exclude rules. A Context tells ZAP **which requests belong to the app under test**; however, a Context with valid URLs **does not automatically grant the scanner authenticated access to private APIs**.

A sound architecture:

~~~text
Context "reports-staging"
  Included:
    https://reports.staging.example.test/api/...
    and login/identity routes within approved scope

  Excluded:
    logout, unapproved delete/export/admin actions
    out-of-scope hosts

  Authentication:
    method + login flow + verification

  Session management:
    cookie/token scheme matching the app

  Users:
    MEMBER_A / MEMBER_B / MEMBER_C ...
~~~

Do not configure overly broad includes like **all domains or all URLs**. If an app uses SSO on another domain, needing to redirect through an Identity Provider **does not** automatically authorize spidering/active-scanning that Identity Provider.

### 3.2. Workflow in the ZAP UI (Conceptual)

Interfaces and menu names vary by version/add-ons. Typical flow:

1. Open ZAP in an approved test machine/environment.
2. Create a new **Context** named accurately for its scope.
3. Add valid URLs to **Include in Context** using your version's expression/UI method.
4. Define **Exclude from Context / scanner scope** paths for unauthorized actions.
5. Choose **Authentication** matching the app, alongside **Session Management** for cookies/tokens.
6. Configure **Users** in the Context, each carrying distinct lab credentials.
7. Set **logged-in / logged-out indicators** or the **verification** mechanism supported by the active feature.
8. Run **Test Authentication** / small request verification if available—do not jump straight to a wide active scan.
9. Only after positive controls PASS should you run spider/scan as user within scope.

Never assume every ZAP version has the exact same **Test Authentication** button, authentication method types, or authenticated scan toggle. Check your **installed build's Help** and actual add-ons; if unavailable, use manual verification or approved integration scripts.

### 3.3. Sample Include/Exclude Regexes Keeping Tight Scope

Suppose only APIs on one host are authorized:

~~~text
Include (illustrative):
  ^https://reports\.staging\.example\.test/api/.*$

Exclude (illustrative):
  ^https://reports\.staging\.example\.test/api/admin/.*$
  ^https://reports\.staging\.example\.test/api/reports/.*/delete$
~~~

**These regexes are examples, not a complete filter.** Login might live at `/auth/login`, outside `/api/`; you still must ensure ZAP can issue valid auth requests **without accidentally widening active-scan scope**. A logout endpoint using POST might not be safely excluded by path regex alone if the same route handles multiple methods; apply **method/policy constraints** in tools and test harnesses.

URL-based include/exclude rules **cannot always distinguish methods, bodies, or business impacts**. Combine them with test plans, controlled invocations, and test-environment guards against dangerous actions.

### 3.4. Context Scope Differs from Every Individual Tool's Scope

ZAP supports multiple activities: browser/proxy, spider, AJAX/Client Spider (per add-on), passive scan, active scan, Automation Framework, and scripts. Not every activity automatically obeys the same in-scope mode unless configured properly.

Before running, confirm:

- The right Context/target is selected.
- Crawlers/scanners are restricted to **in-scope URLs** per version mechanisms.
- No redirects to out-of-scope hosts receive unapproved automatic requests.
- Users stay bound to the right Context without mixing sessions.
- Generated tool files/artifacts do not leak credentials into public logs.

**Never treat "Context created" as an absolute guarantee that every ZAP request is safe.** Inspect History and enforce scope at infrastructure layers where possible.

## 4. Choosing a Login Method Matching the Application

### 4.1. First, Observe a Real Login Flow

Watch **one legitimate login with an authorized test account** in a browser or API client:

~~~text
GET /login                    -> HTML/form or SPA shell
GET /api/csrf                 -> anti-CSRF token (if any)
POST /auth/session            -> credentials + CSRF/nonce
Set-Cookie: sid=<redacted>    -> session cookie (example)
GET /api/me                   -> principal identity
GET /api/reports/my           -> authorized private data
~~~

This is a **hypothetical flow**, not a mandatory ZAP or universal app design. A JWT system may emit no `Set-Cookie`; an SPA may use OIDC authorization code + PKCE, redirect multiple times, and call APIs with bearer tokens. Determine **what mechanism the app actually uses** before configuring.

### 4.2. Authentication Method Decision Table

| Application Style | Characteristics | Configuration Direction |
|---|---|---|
| Simple HTML form login | POST username/password, session cookie | **Form-based authentication** if supported by version and flow is simple |
| API returning JSON token | POST JSON, bearer token for APIs | **JSON-based auth or script/token mechanism** per ZAP/add-on, with renewal checks |
| Basic/Digest/NTLM or proxy auth | Challenge/response or network mechanism | Pick method supported by ZAP version; never embed passwords in URLs |
| SPA login with JS/redirects | Dynamic form, browser storage, nonce, CSRF | **Browser-based authentication** or supported scripts |
| OIDC/OAuth/SSO | Multiple redirects, PKCE, callbacks, refresh | Browser/test-identity integration within approved flow and scope |
| MFA/passkeys/CAPTCHA | Requires real human factor or challenge | Owner-approved test account/harness; never bypass production MFA |
| SAML/custom cookie app | Federated login, session binding | Map flow and supported adapter, possibly via custom script |

**Which authentication types ZAP supports depends on installation and add-ons.** When upgrading from older methods to **Authentication Helper** or browser-based flows, verify features, UI options, and how the scanner actually refreshes sessions.

### 4.3. Why Username/Password Alone Is Not Enough

Some systems require:

- A CSRF token fetched via GET prior to POST login.
- An initial gateway-issued cookie.
- Hidden inputs changing on every load.
- Test-appropriate challenges/nonces or anti-bot checks.
- Redirects across an authorized authentication host.
- Bearer access tokens in `Authorization` headers or `HttpOnly` cookies.
- Refresh tokens and post-login session rotation.
- Client JS attaching tenant headers, fetching metadata, or reading browser storage.

If you only POST username/password, the endpoint might return HTTP 200 containing a JSON **error** field or a failed HTML login page. ZAP needs a **verification indicator** on a private route and/or session verification mechanism, never relying on status 200 from the login request alone.

### 4.4. Never Put Real Credentials in Learning Materials

~~~yaml
# ILLUSTRATIVE MANIFEST, not a runnable ZAP configuration.
test_users:
  - name: MEMBER_A
    role: member
    tenant: T1
    username_ref: "secret-store://reports-test/member-a/username"
    password_ref: "secret-store://reports-test/member-a/password"
  - name: MEMBER_B
    role: member
    tenant: T1
    username_ref: "secret-store://reports-test/member-b/username"
    password_ref: "secret-store://reports-test/member-b/password"
  - name: MEMBER_C
    role: member
    tenant: T2
    credential_ref: "secret-store://reports-test/member-c/session"
~~~

`secret-store://` paths are **logical placeholders**, not real URIs. ZAP must receive secrets through mechanisms supported by the tool/runner, and secrets must never print in reports or PR attachments.

## 5. Session Management: Keeping the Right User's Session Intact

### 5.1. A Session Is More Than a Cookie Being Present

Applications maintain login state using:

- Server-managed **session cookies**, such as `sid` or `JSESSIONID`.
- **Bearer access tokens** in the `Authorization` header.
- **Token-bearing cookies** (possibly `HttpOnly`) paired with CSRF defenses.
- Multiple cookies for gateways, affinity, anti-CSRF, and refresh.
- **Browser storage** and SPA client-side logic, depending on architecture.

ZAP must know **how to acquire, retain, and inject the right session info into requests**. A cookie string pasted from History only works until expiration or rotation; it does not make a durable authenticated scan plan.

~~~text
Login success
    ↓
Server creates session/token bound to principal
    ↓
Browser/API client sends cookie or bearer on subsequent requests
    ↓
Server validates session is still active
    ↓
Server enforces permissions for action + object
~~~

**Getting 200 from `/api/me` is insufficient** if the response returned cached identity or the wrong user. Check principal/tenant in fixture data and headers/cache if needed.

### 5.2. Cookie Sessions: What to Observe

Redacted response example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"login":"ok"}
~~~

Followed by a separate request:

~~~http
GET /api/reports/my HTTP/1.1
Host: reports.staging.example.test
Cookie: sid=<REDACTED>
Accept: application/json
~~~

Attributes to examine in context:

| Attribute | Diagnostic Meaning | Common Failure |
|---|---|---|
| `Domain` | Hosts/domains allowed to receive the cookie | Logging in on another host prevents cookie from reaching API |
| `Path` | Path prefix covered by cookie | Cookie scoped only to `/auth` is not sent to `/api` |
| `Secure` | Sent only over appropriate secure connections | Plain HTTP test prevents `Secure` cookies from being sent |
| `HttpOnly` | JS cannot read this cookie in browser | Thinking ZAP must extract via JS; browser still sends it automatically |
| `SameSite` | Cross-site cookie sending policy | Cross-site redirects fail to establish expected session |
| `Expiration` | Lifetime or session-only cookie | Long scans keep reusing an expired cookie |
| `Rotation` | Cookie/token changes after login/refresh | Reusing stale value causes authenticated requests to fail |

**Never** drop `Secure`/`HttpOnly`/`SameSite` in a live product just to make ZAP run. Replicate the **authorized client flow** or fix test harness setup without weakening product protections.

### 5.3. Session Management Methods in ZAP

ZAP supports **cookie-based** and other session management mechanisms depending on version/add-ons/scripts. Choose based on real traffic:

1. If the app uses HTTP session cookies, verify cookies are captured and replayed when scanning **as user**.
2. If the app uses bearer tokens, verify tokens attach to in-scope requests and rotate upon expiry via supported mechanisms.
3. If multiple users share a Context, verify **cookie jars/token state are isolated per user**; never let `MEMBER_B` requests accidentally send `MEMBER_A` cookies.
4. If a test harness launches browsers, verify whether profiles/storage are reused across user sessions.
5. If logout/session invalidation occurs, the scanner must recognize the old session is dead.

Note: **ZAP Session Management** and **Authentication** are separate configuration groups. Authentication obtains a valid session; session management ensures subsequent requests **carry session data properly**. Verification checks whether the session is still logged in or logged out.

### 5.4. Bearer Tokens and Refresh

An API may return:

~~~json
{
  "access_token": "<REDACTED>",
  "token_type": "Bearer",
  "expires_in": 600
}
~~~

Follow-up request needs:

~~~http
GET /api/reports/my HTTP/1.1
Host: reports.staging.example.test
Authorization: Bearer <REDACTED>
~~~

Key questions:

- Which login/refresh response issued the token, and for **which user**?
- Is it an access token or refresh token, with right audience/scopes?
- When the access token expires, does the setup refresh via an authorized mechanism?
- If refresh fails or the token is revoked, how does the scanner flag **BLOCKED_AUTH**?
- Are mechanisms in place to avoid **printing tokens** in scan logs, HTTP reports, or code reviews?
- Have you verified requests carrying `MEMBER_A`'s token cannot view `MEMBER_B`'s data unless policy allows?

**Never forge tokens by editing JWT payloads/signatures, and never use real users' refresh tokens** to get tests working. Use test identities and flows permitted by the app/IdP.

### 5.5. Why Session Fixation and Logout Need Dedicated Tests

Authenticated scanning only needs to **maintain a valid session** to test private routes; session security itself is broader:

- Does the cookie rotate after login?
- Does logout revoke the server session/refresh token per policy?
- Are expired sessions rejected server-side, rather than merely cleared in the UI?
- When a user's role or tenant changes, are permissions updated accurately?
- Do concurrent sessions enforce device constraints if required?

These questions require **purpose-built integration/DAST test cases**, not merely watching ZAP crawl post-login pages.

## 6. Detecting Valid Sessions: Logged-In and Logged-Out Indicators

### 6.1. Authentication Verification Is an Independent Check

A login flow can succeed at HTTP yet **fail authentication**:

~~~text
POST /auth/login          -> HTTP 200
Response body             -> {"status":"invalid_credentials"}
Cookie                    -> anti-CSRF cookie only, no session yet
GET /api/reports/my       -> HTTP 302 /login
~~~

If ZAP checks only **HTTP 200** from POST login, it may send hundreds of unauthenticated requests. **Verification** must check a response capable of separating **logged in** from **logged out**—ideally a **dedicated stable page or API**—verified with positive/negative tests.

### 6.2. A Sample Response Pair

**Logged in as `MEMBER_A`, calling an authorized private route:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"principal":"MEMBER_A","tenant":"T1","authenticated":true}
~~~

**Not logged in or session expired, same route:**

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"errorCode":"AUTH_REQUIRED","authenticated":false}
~~~

This is an **illustrative test fixture API**, not a built-in ZAP or live-app endpoint. **Never** add debug endpoints exposing sensitive info to production just for scanning. When staging needs a dedicated identity route, return only **minimal synthetic principal/role**, enforce strict access controls, and manage its lifecycle.

### 6.3. Properties of Good Indicators

A good **logged-in indicator** generally:

- Appears **reliably** in responses from an endpoint reachable only when authenticated.
- Is absent from login pages, generic errors, anonymous responses, or SPA shells.
- If using a role-specific marker, identifies the right account rather than merely "someone logged in."
- Contains no literal secrets, tokens, real emails, or per-request random values.
- Is tested alongside its endpoint using negative controls.

A good **logged-out indicator** generally:

- Appears when authentication is missing/expired **on a private endpoint**.
- Does not collide with **403 permission denials** on an otherwise authenticated account.
- Does not match common strings in shared headers/footers, like "Login" in a navbar.
- Is not confused with 200 on public homepages or valid 302 redirects in other workflows.

### 6.4. Regex Examples and Limitations

Suppose the fixture response above has stable fields:

~~~text
Logged-in regex (illustrative):
  "authenticated"\s*:\s*true

Logged-out regex (illustrative):
  "errorCode"\s*:\s*"AUTH_REQUIRED"
~~~

**Illustrative regexes only.** If nested objects or public messages contain these strings, regexes can misfire. Where ZAP supports other verification strategies (response checks, auth request checks, polling endpoints, scripts), prefer mechanisms supported by your tool/version that reduce false matches. Verify **which exact responses** ZAP evaluates indicators against.

A logged-in regex looking for **Welcome** can match unauthenticated HTML pages; checking **200 OK** lacks specificity. Test **both positive and negative cases** before trusting an indicator.

### 6.5. Truth Table Verification

| Request | Expected Identity | Illustrative Response | Logged-In Indicator | Logged-Out Indicator | Conclusion |
|---|---|---|---|---|---|
| `GET /api/me` with valid `MEMBER_A` | `MEMBER_A` | 200 + `authenticated: true` | Match | No match | Auth valid per fixture |
| `GET /api/me` with expired cookie | Anonymous | 401 + `AUTH_REQUIRED` | No match | Match | Logged out |
| `GET /api/me` without cookie | Anonymous | 401 + `AUTH_REQUIRED` | No match | Match | Logged out |
| `GET /login` without cookie | Anonymous | 200 + login form | No match | May not match | Do not use this route as positive control |
| `GET /api/admin` as `MEMBER_A` | `MEMBER_A` | 403 + `ACCESS_DENIED` | May not match | **No** match | Authenticated, lacks permission |
| `GET /api/me` during upstream 503 | Unknown | 503 + generic error | No match | No match | INCONCLUSIVE; do not assume logged out |
| `GET /api/me` with `MEMBER_B` token labeled A | `MEMBER_B` | 200 + identity B | Matches generic regex | No match | Identity mismatch, **FAIL** for run A |

**Important:** A regex matching `"authenticated": true` proves **some principal** is logged in, not **the exact selected principal**. For multi-user tests, require an **independent identity assertion** checking synthetic principal ID/tenant (masking sensitive values).

### 6.6. Principle of Never Confusing 401 and 403

- **401 Unauthorized** usually hints at missing/invalid credentials, though apps/gateways can vary; inspect body and request context.
- **403 Forbidden** usually hints at a recognized request lacking permission, yet may come from **CSRF, WAF, gateway policies, or IP allowlists** blocking early; never equate it automatically with working business authorization.
- **302/303** may redirect to login, SSO, or legitimate business flows; inspect **Location, chain, cookies, and final route**.
- **200** may return login HTML/SPA shells or JSON errors; never equate it automatically with authentication success.
- **429/503** are rate-limit/service-health signals; never use them as default logged-out indicators.

For object-permission test endpoints, confirm the request actually reached the **authorization layer under evaluation**; a WAF block before the service only proves the WAF blocked that case.

### 6.7. Preventing "Green Reports" When Sessions Die

~~~text
10:00 Scan starts, MEMBER_A valid
10:05 Token expires
10:06 Spider hits /login and some public pages
10:20 ZAP report: 0 new alerts

Wrong: all private routes are secure
Right: private coverage after 10:05 is UNKNOWN/BLOCKED_AUTH
~~~

Operational fix: verify **periodically and whenever response patterns shift**, stop or reauthenticate via valid flows, rebind the right user, and track coverage up to **last-known-valid-auth** instead of scan start time alone.

## 7. Configuring Users in a Context and Verifying Exact Identity

### 7.1. A User Is a Configuration Entity, Not a Username in a URL

A **User** configured in a ZAP Context binds **credentials** and info needed to apply authentication/session management. The ZAP user name is a **test label**; it grants no server privileges.

~~~text
Context: reports-staging
  User "member-a"
    Authentication credentials: from lab secret store
    Expected principal: MEMBER_A
    Expected tenant: T1
    Positive fixture: RPT-A

  User "member-b"
    Authentication credentials: distinct from user A
    Expected principal: MEMBER_B
    Expected tenant: T1
    Positive fixture: RPT-B

  User "member-c"
    Authentication credentials: distinct from users A/B
    Expected principal: MEMBER_C
    Expected tenant: T2
    Positive fixture: RPT-C
~~~

**Never reuse the same login session across multiple users** by changing display labels in ZAP. If user B's requests still carry A's cookie, a BOLA test can return 200 under A's privileges and report false findings.

### 7.2. Steps to Add Users in the ZAP UI (Version-Dependent)

1. Create/select the **Context** for the application.
2. Configure the Context's **authentication method** and **session management** first.
3. Under the Context's **Users** section, create each test user with a clear label.
4. Fill in credential fields matching the auth method; never copy secrets into documentation.
5. Mark tested users **enabled** where supported by the UI.
6. Test logging in each user separately; confirm cookies/tokens do not mix.
7. Send a principal-identifying request to an authorized test route.
8. Record identity and tenant in reports **as test codes**, storing no secrets.
9. Confirm the user's own positive route returns the right test object.
10. Only then use **spider/scan as user** if supported by version/add-on and permitted by scope.

Each scan run should record **user label, expected identity, actual identity, request sample, verification timestamp, and scan scope**. If actual identity mismatches or is unobserved, mark **IDENTITY_MISMATCH/INCONCLUSIVE**.

### 7.3. Login Success Differs from Identity Assertion

~~~text
ZAP user label: member-b
HTTP response to login: 200
GET /api/me body: {"principal":"MEMBER_A","tenant":"T1"}
Expected identity: MEMBER_B

Result: IDENTITY_MISMATCH
~~~

This is a configuration or session-isolation bug that must be fixed **before** permission scanning. Never call a 200 login successful if follow-up private requests carry a different identity.

### 7.4. Structuring Sessions Across the Test Lifecycle

A reliable lab pattern:

~~~text
Provision fixtures
  -> Reset cookies/storage per user
  -> Login user A
  -> Verify A identity + A positive route
  -> Run safe A-scoped requests
  -> Verify A identity at end of pass
  -> Clear/revoke A session per approved method

  -> Login user B in separate session
  -> Verify B identity + B positive route
  -> Run safe B-scoped requests
  -> Verify B identity at end of pass
  -> Cleanup and save secret-redacted evidence
~~~

When running users in parallel, know whether your ZAP/HTTP client **isolates cookie/token contexts**. If the harness cannot guarantee isolation, **run sequentially or separate session environments** to avoid corrupted results.

### 7.5. Never Substitute a High-Privilege Account for Other Users

Admin may read many reports under lab policy; if all requests scan as **ADMIN_TEST**, the scanner will miss endpoints that should have been blocked for members. Conversely, scanning solely as a member leaves valid admin routes untested.

You need a **role and test-scope matrix**: run the right principal on authorized routes, verify both allowed and denied behaviors, and never conclude from a "superuser scan" that application permissions are sound.

## 8. Complex Logins: CSRF, MFA, OIDC/SSO, and SPAs

### 8.1. Form Login with Dynamic CSRF Tokens

Illustrative flow:

~~~text
GET /login
  -> Set-Cookie initial_session=<REDACTED>
  -> hidden field csrf=<ONE_TIME_TOKEN>

POST /auth/login
  -> test account username/password
  -> valid csrf matching initial session

GET /api/me
  -> test principal / valid session
~~~

If ZAP replays an expired CSRF token, login may fail with **403** or bounce back to login. Never fix this by **disabling CSRF on the real app**. Configure anti-CSRF token handling, browser-based auth, or an appropriate script to fetch fresh tokens along the real flow.

**Goal:** replicate legitimate client behavior, not invent ways to bypass security controls.

### 8.2. API Returning Access Tokens via JSON

An API may do:

~~~http
POST /auth/session HTTP/1.1
Host: reports.staging.example.test
Content-Type: application/json

{"username":"<LAB_USER>","password":"<REDACTED>"}
~~~

Illustrative response:

~~~json
{
  "access_token": "<REDACTED>",
  "refresh_token": "<REDACTED>",
  "expires_in": 600
}
~~~

You must extract **`access_token`**, attach it to headers on follow-up requests, refresh for the right user on expiry, and verify the identity response. A built-in JSON auth method (if supported in your ZAP build) may work; for unsupported flows, use a reviewed script/harness instead of pasting a static token and calling it an authenticated scan.

### 8.3. SPAs and Browser Storage

SPAs may store tokens in browser memory/session storage, `HttpOnly` cookies, or manage them via an OIDC SDK. An HTTP-only spider may **not execute JavaScript** to perform those steps.

Version/add-on-dependent options:

- Use **browser-based authentication** when JS/redirects are required and ZAP supports it.
- Specify the exact **login URL** and how completion is detected.
- Verify post-login via a private request **issued by that browser/session**.
- Monitor if browser contexts reset, cookies drop, or navigation shifts domains.
- Distinguish frontend `/app` routes always returning 200 HTML from real private APIs.
- For dynamic routes, use an appropriate spider/browser within scope/permission limits.

Never assume AJAX Spider/Client Spider handles every OAuth/OIDC flow and cookie identically to a human browser; measure actual coverage.

### 8.4. OIDC/OAuth with Redirects and PKCE

Example:

~~~text
App -> IdP authorization endpoint (test tenant)
    -> test account login/consent
    -> callback redirect with authorization code
    -> app/backend exchanges code and creates valid session
    -> /api/me returns selected principal
~~~

Questions to verify:

- Are the IdP **test tenant** and redirect URI authorized?
- Are requests to the IdP bounded so it is never spidered/active-scanned?
- Are state/nonce/PKCE handled properly by the client flow?
- Are `SameSite`/third-party cookie restrictions causing redirect loops?
- Is test consent required, and is the grant process approved by the owner?
- Once callback finishes, do private requests use the selected account's session?

**Never** suggest stripping state/PKCE or weakening IdP protections to scan. If a test tenant lacks automated login, use a **manual authenticated session** in the lab with an explicit validity window or an **approved test harness**—never treating manually seeded tokens as sustainable CI automation if they expire.

### 8.5. MFA, Passkeys, and CAPTCHA

These steps intentionally protect accounts from unauthorized automated login. For DAST:

- Use **authorized accounts and environments**, never reusing real people's factors.
- Check whether the org provides a **test identity/IdP sandbox** or controlled automation hook.
- An authorized person may need to log in manually for a **short session**, documenting exact expiration.
- If a valid session cannot be maintained, mark **BLOCKED_AUTH** rather than bypassing MFA by altering production config.
- Never run brute-force, password spraying, or OTP floods to get past login.

**Automation must respect the system's security requirements**; if no single ZAP button solves MFA cleanly, account for that in the test plan.

### 8.6. Token, Cookie, and System Clocks

A token may be rejected even with right client logic due to:

- Clock skew between runner and server/IdP.
- Wrong token audience/scope.
- Cookie domain/path incompatible with host or reverse proxy.
- Refresh token rotation revoking the prior token.
- Session timeout shorter than scan runtime.
- `SameSite` or cross-site login flows.
- Test account locked out from repeated failed logins.

Diagnose using **secret-redacted metadata and logs**, never dumping raw bearers/JWTs into tickets. If lockouts or rate limits happen, stop/throttle down and coordinate with the owner instead of sending requests faster.

## 9. Verification Workflow Before Authenticated Scanning

### 9.1. A Valid Login Must Be Proven

Before running Spider as User or Active Scan as User (when supported by product/add-on), run an **approved read-only** sequence:

~~~text
Step 1: GET /api/me without credentials
  -> response confirms missing auth per lab policy

Step 2: Login MEMBER_A with test credentials
  -> auth flow completes, cookie/token recorded

Step 3: GET /api/me with session A
  -> identity MEMBER_A / tenant T1, not login HTML

Step 4: GET /api/reports/RPT-A with session A
  -> valid RPT-A and fixture A content

Step 5: GET /api/me again with session A
  -> identity still A; session not expired

Step 6: Record status, timestamp, request fingerprint,
  storing no raw secrets in shared reports
~~~

If Step 3 or 4 fails, **do not continue** an authenticated scan and treat findings as valid. The bug may sit in cookies, redirects, account permissions, fixtures, or context config.

### 9.2. Positive Controls Differ from Negative Controls

A **positive control** proves the scanner/test harness can reach **authorized** data. A **negative control** proves it cannot access **unauthorized** data under the same valid session conditions.

| Control | Actor | Action | Object | Expected Outcome |
|---|---|---|---|---|
| Positive | `MEMBER_A` | GET | `RPT-A` (owned by A) | Returns fixture A data |
| Positive | `MEMBER_B` | GET | `RPT-B` (owned by B) | Returns fixture B data |
| Negative auth | `ANONYMOUS` | GET | Private `RPT-A` | Leaks no data |
| Negative owner | `MEMBER_B` | GET | `RPT-A` | Leaks no A data |
| Negative tenant | `MEMBER_C` (`T2`) | GET | `RPT-A` (`T1`) | Leaks no `T1` data |
| Negative role | `MEMBER_A` | GET | Admin-only resource | Returns no admin resource |

For **negative owner**, before testing `RPT-A` as user B, confirm **B is authenticated** via B's own positive control. If user B is logged out, a 401 only proves login failed—not that the object-level guard works.

### 9.3. Passive and Active DAST Must Be Distinguished

| ZAP Activity Type | Typical Impact | Operational Conditions |
|---|---|---|
| Manual proxy/browse | Forwards browser/client requests | Visit only authorized routes; protect credentials |
| Passive scan | Analyzes responses passing through ZAP; passive rules do not inject extra payloads | Source requests can still cause side effects, so test clients must be safe |
| Spider/crawler | Issues requests to discover paths, may follow links/actions | Must bound scope, rate, and routes |
| AJAX/Client Spider | Uses browser mechanisms to discover dynamic content per add-on | JS/actions can cause side effects; control strictly |
| Active scan | Actively sends probe requests, may alter parameters/payloads | Only with approval, isolated test ring, rate limits, rollback |
| Scripted API/integration test | Sends programmed requests and assertions | Explicit control of method/actor/object and expected outcomes |

**Never equate "passive scan" with "zero network effects"**: passive rules do not send extra probes, yet browsers/crawlers generate traffic and apps may have non-standard GETs with side effects. Confirm authorized paths first.

### 9.4. Spider as User / Scan as User Features

In ZAP versions providing **Spider as User**, **AJAX Spider as User**, or **Active Scan as User**, conceptual workflow:

1. Select the **right Context** and configured test user.
2. Verify logged-in/out indicators and identity assertions first.
3. Choose a **start point** within authorized private APIs/pages without expanding into the IdP.
4. Bound context/host, speed, node count/depth/time, and HTTP methods per policy.
5. Run low-impact tools first, monitoring **History, authentication status, and responses**.
6. Stop if requests hit login pages, switch principals, trigger lockouts/429s, or touch forbidden routes.
7. Post-scan, rerun identity/positive controls to check whether the session stayed valid.
8. Count coverage only for requests carrying a verified identity.

If **Force User Mode** exists in your version, it can help enforce one user on requests within supported scope. However, it is **not proof** that ZAP actually logged in and used the right principal; verification is still mandatory. Avoid leaving Force User Mode enabled blindly when comparing anonymous vs multi-user responses.

### 9.5. Splitting Long Scans into Session-Checked Batches

~~~text
T0: Login A + verify identity=A
T1: Scan read-only /api/reports/my, /api/reports/{id} group
T2: Verify identity=A, check session expiry
T3: Scan read-only /api/preferences group (if authorized)
T4: Verify identity=A, collect coverage
T5: Logout/cleanup test account
~~~

If verification at T2 fails:

- Traffic before **T2** must be evaluated against **last-known-valid-session** and confidence limits.
- Subsequent requests **must not automatically count** as authenticated.
- Reauthenticate via the valid flow and rerun **only missed cases**, avoiding replaying side-effect operations.
- Reports must record the **auth gap**, not merely sent request counts.

### 9.6. When Sessions Break, How Do DAST Results Change?

| Symptom | Possibility | Action |
|---|---|---|
| Private API returns 302 to `/login` | Session expired or missing cookies | Check redirect chain and login verification |
| All APIs return 401 | Missing/wrong-audience/expired token | Reauth in sandbox, check headers and clock |
| Private API returns 200 HTML like SPA shell | Routed to frontend fallback instead of API | Inspect Content-Type/schema and endpoint |
| User A request returns identity B | Mixed cookies/browser storage/runner | Stop, isolate state, discard coverage |
| 403 for valid user on `/api/admin` | Potentially valid permission denial | Do not automatically mark logged out |
| Many 429s after a few minutes | Rate limit/app protection | Stop or backoff per owner; do not bypass |
| Gateway returns 503 | Infra failure/overload | INCONCLUSIVE; do not mark BOLA/false positive |

Evaluate **response status, body content type/schema, identity, and expected policy together**. Never check a single "Logout" word across every HTML response to decide scan success.

## 10. From Valid Auth to Grounded Authorization Testing (BOLA/BFLA)

### 10.1. BOLA Is an Actor–Action–Object Question

In a multi-tenant app, authenticated testing has security value only if you know **who** is calling, **what action** they invoke, on **which object**, and whether policy **allows or denies**.

~~~text
Actor: MEMBER_B (T1, verified session)
Action: GET
Object: RPT-A (owner MEMBER_A)
Policy: B cannot read RPT-A
Expected: No RPT-A data exposed
~~~

This differs from automated "logged in and spidered 100 URLs." A crawler does not inherently know **RPT-A belongs to user A** or complex sharing rules.

### 10.2. BFLA Concerns Functions and Roles

A BFLA candidate is a member user calling an admin-only function. A proper test needs:

- Member account still **authenticated**.
- Route/method/admin function **authorized for lab testing**, mutating no real data.
- Expected policy confirmed by owner.
- Response showing whether the action actually ran or was blocked at the right layer.
- Positive control with **ADMIN_TEST** if needed to prove the route works—without handing admin tokens to member tests.

Never test a **DELETE all users** or production reset endpoint as a negative control. Use a read-only status test route or fixture-backed service integration tests.

### 10.3. Negative Responses Are Not Always Successes

| Observed Response | What Can Be Concluded | Must Verify Further |
|---|---|---|
| 403 from authz service as authenticated user B | Evidence of policy denial in this case | Right object/tenant, and did request reach the guard? |
| 401 from expired token | No valid session | BOLA not yet tested |
| 403 from CSRF check failure | CSRF blocked | Business action/owner guard not verified |
| 404 by anti-enumeration design | Potentially safe denial | Right route, fixture, identity, and absence of data? |
| 200 with A's body returned to B | Candidate or strong evidence of data leak | Check fixture/response cache, sharing policy, user identity |
| 200 HTML login instead of JSON | Login redirect/fallback | Do not count as API data access |
| 503/429 | Infrastructure/rate limit | Policy undetermined |

To confirm BOLA, look beyond **status 200**; verify policy-violating data/effects tied to the test object and session. If uncertain, keep **NEEDS_REVIEW** instead of "exploited" or "safe."

### 10.4. Verification Loop for a Negative Case

~~~mermaid
flowchart TD
    A[Prepare RPT-A owned by A] --> B[Verify B identity + B positive route]
    B --> C{B properly authenticated?}
    C -->|No| D[BLOCKED_AUTH, do not check BOLA]
    C -->|Yes| E[GET RPT-A as B in scope]
    E --> F[Observe status, body, schema, redirects, cache]
    F --> G{Policy-violating data A leaked?}
    G -->|Yes| H[Suspected/confirmed BOLA per evidence]
    G -->|No| I[Check guard/fixture/route, record test scope]
    H --> J[Triage with SAST code and owner]
    I --> J
~~~

**Never send write/delete requests or destructive payloads** without an isolated fixture/test ring and approved test authorization. For side-effect operations, use integration tests inside isolated transactions with verified data cleanup.

### 10.5. SAST Helps Explain DAST Outcomes

Suppose Semgrep or CodeQL flags a controller passing a request ID to a repository call potentially missing an owner check. DAST as **verified `MEMBER_B`** observes **report A returned**. When correlating:

~~~text
SAST:
  Source = ID from request path
  Potential sink = repository load by ID
  Suspected missing owner/tenant guard

DAST / test:
  Actor = MEMBER_B verified
  Object = RPT-A owner MEMBER_A
  Expected = deny
  Observed = content of RPT-A

Triage:
  inspect filter/service, cache, sharing policy, deployment SHA
  if matched -> confirmed issue + regression test
~~~

Keep **both evidence sources distinct**, never turning SAST output into "runtime payload confirmed" or vice versa. A ZAP result on build **c120** does not automatically confirm a flaw in PR commit **c125** if deployments differ.

## 11. Authenticated Automation in CI/CD

### 11.1. From Manual Steps to Repeatable Tests

In CI, the goal is not merely "start ZAP and run until a report appears." A trustworthy pipeline reproduces:

~~~text
1. Deploy exact application artifact to staging/test ring
2. Provision test-harness-owned users/fixtures
3. Load approved ZAP Context and test scope
4. Set up auth/session with test secrets from secure store
5. Verify login, identity, and positive controls
6. Run allowed passive/crawl or API tests
7. Verify identity during and after scanning
8. Run owner/tenant/role negative controls where appropriate
9. Export secret-redacted report + coverage + auth-health + evidence refs
10. Evaluate policy gate, cleanup/revoke fixtures
~~~

Never let a stage with only **ZAP process exited zero** approve a release. Processes can succeed while every authenticated route returned a login page.

### 11.2. Automation Framework: Principles Over a Generic YAML

ZAP offers the **Automation Framework** to describe environments, contexts, and jobs depending on version/add-on. Real configs have exact schemas, field names, and authentication method types; never run a conceptual manifest directly.

~~~yaml
# LAB REQUIREMENT MODEL, NOT EXECUTABLE ZAP YAML.
plan: authenticated-reports-staging
target:
  base_url: "https://reports.staging.example.test"
  context_name: "reports-staging"
  allowed_methods: [GET]
  approved_paths:
    - "/api/me"
    - "/api/reports/my"
    - "/api/reports/RPT-A"
  excluded_actions: [logout, delete, payment, admin_mutation]
identity:
  users: [MEMBER_A, MEMBER_B, MEMBER_C]
  credential_source: "approved CI secret store"
authentication:
  method: "<CHOOSE_SUPPORTED_ZAP_METHOD>"
  login_flow: "<APPROVED_TEST_LOGIN>"
  logged_in_indicator: "authenticated true on verified identity response"
  logged_out_indicator: "AUTH_REQUIRED on identity response"
session:
  mode: "<COOKIE_OR_TOKEN_AS_SUPPORTED>"
  reauth_on_expiry: true
verification:
  positive_controls_required: true
  identity_must_match_selected_user: true
  negative_owner_tenant_tests_required: true
  verify_after_each_scan_phase: true
scan_policy:
  passive_first: true
  active_scan_enabled: false
  rate_limit: "as approved by environment owner"
results:
  redact_headers: [Cookie, Authorization, Set-Cookie]
  report_auth_health: true
  report_coverage_by_user: true
~~~

**Keys like `plan`, `target`, `identity`, `verification`, and `scan_policy` above are internal business models, not ZAP's schema.** To run Automation Framework for real, generate a **plan template from your installed ZAP version**, configure supported job/context/user/indicator fields, validate before running, and enable only approved job types.

### 11.3. Conditions to Verify in a Real Plan

| Group | Technical Question |
|---|---|
| Context | Do include/exclude URLs match exact allowed targets/redirects? |
| Authentication | Are method/credentials/verifier supported by the version's schema? |
| Session | Does ZAP handle and refresh cookies/bearers accurately per user? |
| Users | Are any users disabled, misnamed, or sharing credentials? |
| Jobs | Could spider/activeScan/script jobs run out of scope? |
| Timing | Are test windows, timeouts, retries, rate, and stop rules clear? |
| Output | Does JSON/HTML reporting omit scan-health/coverage metrics? |
| Secrets | Could tokens leak into YAML, logs, session files, or CI artifacts? |
| Release gate | Do auth failures force required checks to **HOLD**? |

Never assume **Authentication Helper** automatically guarantees right sessions across every flow. Configuring indicators and re-testing private routes remains mandatory.

### 11.4. Illustrative Automation Framework CLI Invocation

Once a **real schema-compliant plan** is tested, a typical invocation in Automation-Framework-capable ZAP builds is:

~~~bash
# Invocation example; DO NOT run without an approved plan.
# zap.sh or zap.bat depending on environment; plan path is a placeholder.
zap.sh -cmd -autorun ./approved-zap-plan.yaml
~~~

**Note:** Binary names, flags, exit codes, and automation job behavior depend on ZAP/add-on version, runner, and plan file. The command alone does not guarantee **the plan is passive-only**, supply credentials, or enforce scope. Never use this sample directly as a production job without verification.

### 11.5. Platform-Neutral Pipeline Pattern

~~~mermaid
flowchart TD
    A[Build + SAST Semgrep/CodeQL] --> B[Deploy commit SHA to isolated staging]
    B --> C[Provision test principals/objects]
    C --> D[Start ZAP with approved context]
    D --> E[Authenticate each user + identity assertion]
    E --> F{Positive controls all pass?}
    F -->|No| G[BLOCKED_AUTH; required gate HOLD]
    F -->|Yes| H[Approved passive/crawl/API authz tests]
    H --> I[Monitor session validity and route coverage]
    I --> J{Required coverage achieved?}
    J -->|No| K[PARTIAL/INCONCLUSIVE; gate policy]
    J -->|Yes| L[Triage vulnerabilities and evidence]
    L --> M[CI decision on exact artifact]
    G --> N[Fix configuration or test identity]
    K --> N
~~~

The workflow spans **test environments, trust boundaries, and artifact-specific decisions**, not just the scanner. When production runs an older build than staging, staging ZAP results **cannot be cited as evidence for that different production build**.

### 11.6. Separating Scan Health from Security Findings

| Result Type | Meaning | Gate If Required Control |
|---|---|---|
| **SCAN_COMPLETE_AUTH_VALID** | Measured coverage and valid sessions achieved | Proceed to finding evaluation |
| **FAIL_SCAN** | Tool crash, invalid plan parse, broken report | HOLD, fix scanner/retry |
| **BLOCKED_AUTH** | Login/identity verification failed | HOLD, never count private coverage complete |
| **PARTIAL_AUTH_COVERAGE** | Session expired mid-scan or routes missing | HOLD or approved policy exception |
| **BLOCKED_SCOPE** | Route/method unauthorized for testing | Do not test; seek alternative evidence/approval |
| **NEEDS_REVIEW** | Alert/response does not yet prove vulnerability | Triage; do not auto-label confirmed |
| **CONFIRMED_POLICY_VIOLATION** | Valid test proved unauthorized data exposure | Enforce risk gate and require fix/regression |
| **PASS_IN_SCOPE** | Required assertions and coverage met | Passes only within verified scope |

Even **0 alerts** in a ZAP report with auth status = `BLOCKED_AUTH` is **insufficient to pass**. Conversely, a scanner `HIGH` alert does not prove exploitability; triage with evidence and policy.

### 11.7. Keeping Credentials Safe in CI

- Use **test accounts** with narrow permissions and short-lived secrets.
- Supply secrets from CI secret managers; never commit to repos or PR comments.
- For forked PRs, never execute untrusted scripts/builds inside jobs holding broad ZAP credentials.
- Never echo environment variables or raw HTTP headers for debugging.
- Mask **Authorization, Cookie, Set-Cookie**, request/response token bodies, and session IDs.
- If a privileged publisher job is needed, pass only validated/provenance outputs rather than running arbitrary code from artifacts.
- Isolate scan/IdP environments from production infra; restrict network egress where possible.
- Rotate/revoke credentials post-test and upon suspected exposure.

A ZAP session file saved for reopening **can hold session state**; never treat it as harmless. Apply matching storage permissions and retention.

### 11.8. Forbid "Retry at All Costs" When Auth Is Blocked

If the system emits **429**, MFA challenges, or lockouts, **stop/throttle down and coordinate with the owner**. Never increase login attempts, try other passwords, or switch endpoints to bypass rate limits. Apply **bounded retries** only for defined transient errors on the same authorized environment and scope.

## 12. Troubleshooting: Common Errors During Authenticated ZAP Scans

### 12.1. Symptom-to-Root-Cause Diagnostic Table

| Symptom | Possible Cause | Evidence to Inspect | Safe Remediation |
|---|---|---|---|
| Login returns 200, private API returns 401 | JSON login returned error, cookie/token unsaved, wrong auth method | Secret-redacted body, `/api/me`, cookie/header metadata | Fix flow; do not count authenticated coverage |
| After a while, only `/login` in History | Session expiry, redirect, or verifier missed it | Expiry timestamp, 302 chain, identity checks | Stop, reauth validly, rerun missing portion |
| User B identified as A | Shared cookie jar, browser state, token | Identity fixture and session mapping | Isolate sessions, invalidate current run |
| Same route returns 200 HTML | SPA fallback or login page, not JSON API | Content-Type, schema, redirect history | Do not mark positive control pass |
| Private endpoints unreached | Missing routes in Context include, crawler missed links, unauthenticated | URL index, `/api/me`, site tree, scan config | Fix scope, import valid API spec if allowed |
| 403 on every POST request | Missing/expired CSRF token, not necessarily missing role | CSRF sequence, cookies, origin, response code | Use valid flow; never disable CSRF |
| 403 on admin endpoint | Member role denied or WAF | User identity and responding layer | Do not use as generic logged-out indicator |
| 429, account locked | Too many requests/logins or IdP throttling | Rate/timing, error responses, owner logs | Stop/backoff and coordinate plan adjustment |
| 503 after spider starts | Infra overload, dependency failure | Target health, request rate | Stop and notify owner; halt active scans |
| No alerts despite known issue | Broken auth, narrow scope, unsuitable rule/scan type | Positive controls, code/route inventory, rule coverage | Do not claim fixed; design matching test |
| Report contains token requests | ZAP session/HTTP History stored raw headers | Artifact permissions, content inspection | Redact, restrict sharing, rotate if needed |
| OAuth redirects out of scope | IdP on another hostname, wrong callback | Location chain, approved scope | Stop before unauthorized domain; get permission/test IdP |
| MFA challenge blocks bot | Flow requires user factor | Redacted auth logs, test tenant policy | Use approved test harness or `BLOCKED_AUTH` |

A "ZAP cannot log in" failure may stem from **configuration, credentials, account permissions, TLS/network, IdP/SSO, or an actual app bug**. Never blame either the tool or the app before gathering evidence.

### 12.2. Common Bug: Logged-In Regex Matches the Login Page Too

Suppose the app always renders a navbar containing:

~~~html
<nav>Home | Login | Logout help</nav>
~~~

If the logged-in indicator only looks for **Logout**, anonymous HTML also matches. ZAP thinks the user is still logged in and keeps scanning, never accessing private endpoints.

Fix:

1. Choose an **auth-only response that truly differs**.
2. Use an indicator based on stable **identity/authenticated fields** on the right endpoint.
3. Run a negative control with no-cookie/expired session.
4. Run a positive control with a logged-in test account.
5. Verify users A and B return distinct identities.
6. Record secret-redacted response samples as evidence.

### 12.3. Opposite Bug: Logged-Out Regex Mistakes Permission Denial for Logout

~~~json
{"errorCode":"ACCESS_DENIED","message":"Not allowed for this role"}
~~~

An authenticated `MEMBER_A` calling an admin route receives this response. If the indicator matches **denied** to detect logout, ZAP may reauthenticate repeatedly, locking the account or creating noise.

Solution: separate **AUTH_REQUIRED / SESSION_EXPIRED** from **ACCESS_DENIED / INSUFFICIENT_SCOPE** per app contract; verify against a dedicated identity endpoint. A 403 alone cannot diagnose authentication state.

### 12.4. Token Refreshes, Yet User Switches

Scenario:

~~~text
Run under MEMBER_B:
  B's access token expires
  refresh script accidentally uses A's credentials
  /api/me post-refresh: MEMBER_A
  scanner still tags "member-b"
~~~

From the bad refresh onward, data is invalid for BOLA checks as B. Required actions:

- Stop the run and discard evidence collected after identity mismatch.
- Fix user credential/token mapping in the test harness.
- Isolate storage; avoid shared global token caches/variables.
- Check identity before/after refresh via a read-only endpoint.
- Rerun affected cases, documenting deployment version and gap.

Never treat "a valid bearer token exists" as proof it belongs to the **right principal**.

### 12.5. API Lacks a Dedicated Identity Endpoint

Not every app exposes `/api/me`. You can use a private route **known to return only each user's fixture data**, such as `GET /api/reports/my`, as a positive identity proxy. However:

- An empty 200 response cannot identify the user.
- Caches or shared data can make responses look identical.
- The route might depend on feature flags, tenant config, or unseeded data.
- Without a solid identity assertion, mark **IDENTITY_UNVERIFIED** instead of claiming complete permission scanning.

With owner approval, a **test-only identity endpoint** returning non-sensitive values removes ambiguity. Never add production endpoints exposing identity info solely for scanners.

### 12.6. Auth Config Is Right, Yet Routes Aren't Spidered

Some APIs never appear in HTML navigation; crawlers miss links to them. Evaluate:

1. Does a valid, revision-matched **OpenAPI/API specification** exist and is import authorized?
2. Are dynamic routes and sample parameters in the test plan?
3. Do endpoints depend on JSON bodies, headers, tenants, or feature flags?
4. Were they accidentally excluded by include/exclude regexes?
5. Are routes returning 401/404 due to the wrong role rather than not existing?
6. Are sensitive methods barred from automated spidering/scanning?

When appropriate, use fixture-backed **API-driven integration assertions** instead of forcing crawlers to discover every route via active requests. Never pull dangerous endpoints into scope just to hit a 100% endpoint count.

### 12.7. Inspecting Redirect Chains, Not Just Final Status

~~~text
GET /api/reports/my
  -> 302 Location: /login
GET /login
  -> 200 text/html
~~~

If a tool reports only final status 200 without showing the redirect, a tester might think the private API succeeded. Inspect **final URL, Content-Type, body schema, cookies, and principal**. ZAP History/HTTP messages (when authorized) aid chain analysis, provided session IDs are masked when sharing.

### 12.8. Failures Caused by Overly Heavy Scans

Symptoms:

- Overloaded runner/ZAP, crashing browser sessions.
- Staging API latency spikes, 5xx errors.
- IdP rate limiting, account lockouts.
- Fixtures mutated by non-read-only requests.
- Frequent session expiry during oversized batches.

Priority actions:

1. **Stop** when exceeding owner-approved thresholds.
2. Check target and runner health instead of blindly retrying.
3. Lower concurrency/rate/depth, split into small batches, and verify between batches.
4. Move side-effect actions into isolated tests with rollback.
5. Check whether session lifetimes cover each batch.
6. Record untested cases as **PARTIAL_COVERAGE**, never rounding up to PASS.

## 13. Measuring Authenticated Coverage and Result Reliability

### 13.1. Good Metrics Require Clear Denominators

A run with **1,200 requests** is not automatically better than one with 120 role/route-accurate requests. Many requests might just be login retries, redirects, static assets, and 401s.

| Metric | Meaning | Limitation |
|---|---|---|
| Login success rate | Auth flows meeting criteria / valid attempts | Login success does not prove right role |
| Identity verification rate | Matching principal checks / valid identity checks | Blind spots remain without negative controls |
| Authenticated route coverage | Private routes tested as right user / expected private routes | Denominator must match API version and approved scope |
| Actor–route coverage | User/role–route pairs tested / expected pairs | Better suited for multi-role apps |
| Authorization matrix coverage | Actor–action–object–tenant tuples with assertions / expected tuples | Requires positive/negative tests, not request counts |
| Session-gap duration | Time spent with unverified or failed auth | Cannot count requests inside the gap as authenticated |
| Blocked auth cases | Cases blocked by login/expiry/IdP | Never counted as PASS |
| Scanner health completion | Runs meeting config/report/coverage policy / expected runs | Not a percentage of app security |
| Confirmed findings | Triaged issues with sufficient evidence | Never equate raw alerts with confirmed issues |

### 13.2. Role-Based Coverage Calculation Example

Suppose staging has **20 read-only private routes**, authorized for testing with users A and B:

~~~text
Expected actor-route pairs:
  20 routes × 2 users = 40

Verified while correctly authenticated:
  MEMBER_A: 17 pairs
  MEMBER_B: 11 pairs
  Total:    28 pairs

Missing or invalid:
  40 - 28 = 12 pairs
~~~

**Authenticated actor–route coverage = 28/40 = 70%.** Not 100% simply because requests hit those 20 routes under some user. If B logged out mid-scan, unverified-identity requests must be excluded from the numerator or flagged uncertain under the published methodology.

### 13.3. Coverage Calculation with Positive and Negative Controls

A BOLA test suite has:

~~~text
Expected positive controls: 3
Positive controls passing with valid identity: 3

Expected negative owner/tenant controls: 6
Negative controls executed with valid identity: 4
Negative controls hit BLOCKED_AUTH: 2
~~~

Conclusion:

- Positive control completion = **3/3 = 100%**.
- Negative control valid execution coverage = **4/6 ≈ 66.7%**.
- **2/6 untested** must not be counted as "no BOLA found."
- How many negative cases **PASS policy** must be evaluated separately, not inferred from execution rate.

### 13.4. Alert Statistics Differ from Testing Statistics

~~~text
ZAP alerts found: 0
Authenticated route coverage: 15%
Identity verification: FAILED after 3 minutes
Negative owner tests: 0 executed

Correct report:
  DAST runtime findings observed = 0 in limited subset
  Auth/session verification = FAILED
  Required authorization assurance = NOT ESTABLISHED
  Release status = HOLD if this check is required
~~~

Never interpret "0 alerts" as "0 vulnerabilities." Equally, never turn a scanner alert into a confirmed exploit without checking requests, responses, policy, and in-scope impact.

### 13.5. Scan Timelines and Session Events

A helpful event log (containing no tokens):

~~~text
10:00:00  AUTH_START     user=MEMBER_A
10:00:03  AUTH_OK        identity=MEMBER_A tenant=T1
10:00:05  POSITIVE_OK    route=/api/reports/my
10:04:20  SESSION_CHECK  identity=MEMBER_A
10:08:10  SESSION_LOST   reason=AUTH_REQUIRED
10:08:11  SCAN_PAUSED
10:08:45  REAUTH_OK      identity=MEMBER_A
10:08:50  SCAN_RESUMED   remaining-readonly-routes
10:12:00  FINAL_VERIFY   identity=MEMBER_A
~~~

This log does not prove every individual request was authenticated, yet it **tracks valid intervals and gaps**. For high-assurance tests, add per-request/session assertions or an appropriate test harness.

### 13.6. A Balanced Dashboard

| Field | Example Value | How to Read |
|---|---|---|
| Target build | `staging-c120` | Does not automatically apply to `production-c115` |
| Context scope | `/api` read-only routes | Does not cover write/delete actions |
| Users configured | A, B, C | Does not automatically mean all three logged in |
| Identity verified | A, B; C blocked | C still lacks coverage |
| Authenticated route pairs | 28/40 per plan | 70% within scope |
| BOLA fixture tests | 4/6 executed | Insufficient owner/tenant testing |
| ZAP alerts | 0 high | Does not encompass business policy flaws |
| Scanner health | `PARTIAL_AUTH_COVERAGE` | Do not mark quality PASS |
| Gate decision | `HOLD` | Fix auth/fixtures and retest |

**A good security dashboard captures what is unknown**, not just flattering numbers.

## 14. Realistic Scenarios for Making Accurate Decisions

### 14.1. Scenario A — Login Succeeds Yet Private APIs Remain Unreached

**Context:**

~~~text
App: Spring Boot + SPA
Login page: /login
Expected private endpoint: /api/reports/my
ZAP configured user: MEMBER_A
Login response: 200
Observed during spider: /login, /app, /favicon.ico
Private API /api/reports/my: never requested
~~~

**Analysis:** The scanner may be seeing only the SPA shell without running matching JS, using wrong context includes, or lacking an auth session. A "0 alerts" report **does not confirm** private APIs are issue-free.

**Actions:**

1. Inspect Context, auth method, and post-login request flow.
2. Verify `/api/me` or a positive fixture as identity A.
3. Use suitable API discovery, such as approved API specs/existing test requests.
4. Do not enable broad active scanning just to force routes to appear.
5. Mark private coverage **NOT_TESTED** until valid requests hit the target routes.

### 14.2. Scenario B — 20-Minute Scan with a 5-Minute Token

~~~text
User: MEMBER_B
Access token lifetime: 5 minutes
Refresh flow configured: no
Spider duration: 20 minutes
After minute 5: API returns AUTH_REQUIRED
Dashboard: 0 high alerts
~~~

**Analysis:** Only requests while identity B was genuinely valid count as authenticated coverage. Post-minute-5 responses represent **lost auth**, not passing permission tests or "no issues found."

**Actions:** Design refresh along the right flow, re-verify identity B post-refresh, split scans into appropriately sized batches, mark missed work **PARTIAL_AUTH_COVERAGE**, and rerun needed cases. Never raise production token TTLs just for the scanner.

### 14.3. Scenario C — Another User's GET Returns 403 Without Verifying Authorization

~~~text
Test: MEMBER_B GET /api/reports/RPT-A
Expected: deny because RPT-A belongs to MEMBER_A
Observed: 403
Extra evidence: CSRF filter reports missing token
~~~

**Analysis:** 403 shows the request was blocked, yet the **CSRF layer** may run before object authorization. If you only need to prove the specific request returned no data at test time, that is useful; **if verifying the BOLA guard**, evidence is incomplete.

**Actions:** Use a valid client flow carrying proper CSRF tokens in the test environment, confirm `MEMBER_B` remains authenticated, and inspect which layer returned 403; combine code review/integration tests with fixtures. Never disable CSRF or bypass protections outside approved procedures.

### 14.4. Scenario D — SSO Redirects to an Out-of-Scope Host

~~~text
Context approved: https://reports.staging.example.test/api/*
Login flow: browser redirect to login.identity.example.test
IdP host is not approved for ZAP crawling
Auth state: blocked before completion
~~~

**Analysis:** The app needs the IdP to log in, yet the scanner **lacks permission to spider/active-scan the IdP**. This is a scope and flow issue, not a reason to open include regexes to every host.

**Actions:** Coordinate with owners for a supported test tenant/flow and explicit network policy; restrict IdP interactions strictly to approved login without testing out-of-scope endpoints. If no compliant path exists, record **BLOCKED_SCOPE/BLOCKED_AUTH** and use approved alternative assurance.

### 14.5. Scenario E — Parallel Account Scans Mix Sessions

~~~text
Scan A: expected MEMBER_A
Scan B: expected MEMBER_B
Shared browser profile/cookie store: yes
GET /api/me from B job: principal MEMBER_A
Reported BOLA tests: 8/8 "passed"
~~~

**Analysis:** B's results are invalid for B's identity, even if 8/8 returned expected 200/403 codes. You must **INVALIDATE cases backed by the wrong session**, rather than keeping them to pad coverage.

**Actions:** Separate browser profiles/cookie stores, run sequentially unless isolation is guaranteed, verify principal before/after each batch, rerun B's cases, and keep an audit note that the earlier scan hit **IDENTITY_MISMATCH**.

### 14.6. Scenario F — ZAP Misses BOLA That Integration Tests Catch

~~~text
ZAP Spider as MEMBER_A: 120 requests, 0 relevant alerts
Custom test:
  MEMBER_B authenticated
  GET RPT-A (owner MEMBER_A)
  Observed: data of A in response
~~~

**Analysis:** ZAP spidering as user A does not test B's permissions on A's object; zero alerts do not refute the custom test. This is an **actor–object relation coverage gap**, not necessarily a scanner engine bug.

**Actions:** Open a canonical security issue preserving separate evidence from ZAP, integration tests, and code review/SAST. Fix owner/tenant controls, add positive/negative regression tests, rerun on the exact deployment revision, and triage before release.

### 14.7. Scenario G — CI Reports Green After Test Account Locks Out

~~~text
Build: staging-c140
ZAP process: exits normally after 10 minutes
Auth logs: test account locked after repeated login failures
Private route pairs verified: 0/36
Scan report: no high alerts
~~~

**Right conclusion:** **BLOCKED_AUTH / FAIL_SCAN_HEALTH** per policy; never conclude the API is secure. Stop retries, coordinate with owner to unlock legitimately, diagnose login failures/rate limits, and rerun required tests once the account is ready.

A CI job showing process **success** does not equal **security verification success**.

## 15. Hands-On Exercise: Configuring Users, Login, Sessions, and Verification

### 15.1. Shared Lab Parameters

Hypothetical lab exercise:

~~~text
Deployment: reports.staging.example.test, build c120
Scope: read-only API routes within approved test window
Auth method: cookie session for main section, bearer in extension
Users:
  A/T1 owns RPT-A
  B/T1 owns RPT-B
  C/T2 owns RPT-C

Endpoint sample (fixtures only):
  POST /auth/session
  GET /api/me
  GET /api/reports/my
  GET /api/reports/RPT-A
  GET /api/reports/RPT-B
  GET /api/reports/RPT-C
~~~

These endpoints and users **do not exist by default** in ZAP. Learners can complete the exercise on paper using simulated requests/responses without sending requests to any live system. If an authorized lab exists, perform only read requests within exact scope/credentials.

### 15.2. Task A — Build an Actor–Object Matrix

Build a table with **actor, tenant, action, object, expected decision, actual identity check** for:

- A GET `RPT-A`.
- B GET `RPT-B`.
- B GET `RPT-A`.
- C GET `RPT-A`.
- ANONYMOUS GET `RPT-A`.
- `MEMBER_A` GET an admin-only route.

Identify at least **two positive controls** and **three negative controls**, and explain why the negative case B GET `RPT-A` is invalid if B has not logged in successfully.

### 15.3. Task B — Choose Authentication Methods

Pick suitable ZAP or test-harness configurations for:

1. Web app using a POST form with session cookie and hidden CSRF field.
2. API login returning a JSON `access_token` with a 10-minute TTL.
3. SPA using OIDC redirects through a test IdP with PKCE.
4. App using real CAPTCHA/MFA with no approved automation path.
5. Gateway accepting only SSO federation and matching `SameSite` cookies.

For each case, state **which session state** must be maintained and **how to verify logged-in status**. Never answer "remove CSRF/MFA to simplify."

### 15.4. Task C — Select Logged-In/Logged-Out Indicators

Given four responses:

~~~text
R1: 200 JSON {"principal":"MEMBER_A","authenticated":true}
R2: 401 JSON {"errorCode":"AUTH_REQUIRED"}
R3: 200 HTML "<a href=/login>Login</a>"
R4: 403 JSON {"errorCode":"ACCESS_DENIED"}
~~~

Tasks:

- Propose a logged-in indicator and a logged-out indicator tied to **route/response**.
- Explain why R3 is not login success despite status 200.
- Explain why R4 is insufficient to mark logged out.
- If the ZAP user label is `MEMBER_B` while R1 says `MEMBER_A`, which status must be recorded?
- Design a negative control to catch false-matching regexes.

### 15.5. Task D — Configure a Restricted Context

Suppose the owner authorizes only **GET `/api/me`, `/api/reports/my`, `/api/reports/{fixture-id}`** under the staging host, withholding permission to scan the IdP or write/delete actions.

Outline:

- Context name and URL includes/excludes.
- How to ensure login routes can be called legitimately without indiscriminate active scanning.
- How to forbid **POST/PATCH/DELETE** when URL regexes alone cannot distinguish methods.
- Rate/concurrency limits and stop criteria.
- Rules for redirects to unapproved IdP hosts.
- How to verify in History that requests stayed inside scope.

### 15.6. Task E — Calculate Coverage When Sessions Die

A test plan has:

~~~text
Expected: 18 read-only routes x 2 users (A, B) = 36 pairs
User A: 16 pairs with verified identity
User B: 7 pairs with verified identity
User B: 8 pairs sent after session expired
Remaining pairs: not executed
~~~

Calculate **authenticated actor–route coverage**. Can the 8 post-expiry pairs be included in the numerator? For a scan requiring 90% coverage, is the result **PASS, PARTIAL_AUTH_COVERAGE, or BLOCKED_AUTH**?

### 15.7. Task F — Distinguish Auth Loss from Permission Errors

Given three test cases:

| Case | Actor/Route | Response |
|---|---|---|
| F1 | `MEMBER_B` GET `RPT-A` | 401 + `AUTH_REQUIRED` |
| F2 | `MEMBER_B` GET `RPT-A` | 403 + `ACCESS_DENIED` |
| F3 | `MEMBER_B` GET `RPT-A` | 200 + JSON containing `MEMBER_A`'s content |

State the mandatory prerequisites before calling F2 **properly enforced authorization** or F3 an **evidence-backed BOLA candidate**. Does F1 prove BOLA was fixed? If F2 came from a CSRF filter before service authorization, what should you do?

### 15.8. Task G — Design a Long Scan with Refresh

`MEMBER_A`'s access token lives 8 minutes, while the read-only batch takes about 25 minutes. Design the sequence:

1. Login.
2. Verify identity.
3. Run batch 1.
4. Re-check session.
5. Refresh/re-auth the right account when needed.
6. Continue batches 2/3.
7. Log gaps and compute coverage.
8. Final verify and cleanup.

Explain why **replaying all requests** is not always safe when side-effect requests exist, and how to handle identity mismatch after refresh.

### 15.9. Task H — Plan CI with Safe Tokens

The team wants to run authenticated ZAP against staging after building a PR from a fork. Map the trust boundary:

- Which job runs untrusted code?
- Which job is permitted to deploy test artifacts and fetch lab account secrets?
- Are approvals or separate trusted workflows required before granting secrets?
- How should ZAP reports containing raw `Cookie`/`Authorization` be stored and shared?
- What forces the gate to **HOLD** even when ZAP exit code is 0?
- Can a production admin account be used for convenience?

No runnable GitHub Actions YAML is required; focus on workflow logic and permission boundaries.

### 15.10. Task I — Analyze an SPA/OIDC Session

An SPA redirects users to a test IdP, login succeeds, yet upon returning to the app, `/api/me` returns 401:

~~~text
IdP login: successful
Redirect callback: 302 to /app
App shell: 200 text/html
Private API: 401 AUTH_REQUIRED
~~~

List at least **five possible causes** and a sensible diagnostic order. Can you conclude "SSO works, only the API is broken"? Should you disable SameSite/PKCE or add the whole IdP to active scan scope?

### 15.11. Task J — Put SAST and DAST Findings into One Issue

Suppose:

~~~text
CodeQL:
  Controller takes reportId from request,
  repository queries by ID,
  owner policy unclear in service.

ZAP/test:
  MEMBER_B authenticated per /api/me.
  GET RPT-A of MEMBER_A returns fixture A data.

Deployment:
  ZAP ran build c120.
  CodeQL scanned branch at commit c125.
~~~

Tasks:

- Identify what was **observed** vs what remains **suspected**.
- Explain why deployment/commit alignment must be checked before asserting the same root cause.
- Write a concise triage note keeping source evidence and runtime evidence separate.
- Propose post-fix regression tests including positive/negative cases and tenants.
- State when to report **CONFIRMED**, **NEEDS_REVIEW**, or **INCONCLUSIVE**.

### 15.12. Task K — Read a False-Green CI Result

A job outputs:

~~~text
ZAP process: exited normally
ZAP alerts: 0
Authenticated route coverage: 0/24
Login attempts: 12
Authentication result: test account locked
Quality check: SUCCESS
~~~

Point out the quality-check flaw, propose **scan-health decision**, **security decision**, **next actions**, and a negative test for the policy evaluator so this cannot recur.

### 15.13. Task L — Assess Report Security

A lab ZAP session/report contains:

~~~text
Authorization: Bearer <TOKEN_OF_TEST_ACCOUNT>
Cookie: sid=<SESSION_VALUE>
Response body: {"email":"example.user@internal.test"}
~~~

Propose CI evidence storage rules: which fields to redact, who can read originals, retention, revocation/rotation, and why wiping all source/identity details hinders triage. Never place this sample token into a real shared file.

## 16. Suggested Answers and Self-Check Criteria

### 16.1. Answer A — Permission Matrix

| Actor | Action/Object | Expected Policy | Conditions for Valid Test |
|---|---|---|---|
| `MEMBER_A` | GET `RPT-A` | Allow | Identity A verified, fixture A exists |
| `MEMBER_B` | GET `RPT-B` | Allow | Identity B verified, fixture B exists |
| `MEMBER_B` | GET `RPT-A` | Deny | B still authenticated, no sharing grant |
| `MEMBER_C` | GET `RPT-A` | Deny | C in `T2`, identity/tenant verified |
| `ANONYMOUS` | GET `RPT-A` | Deny | Confirmed no cookie/token sent |
| `MEMBER_A` | GET admin-only | Deny | Route and method authorized for check, A lacks admin privilege |

Two positive controls are **A GET A** and **B GET B**. Three negative controls can be **B GET A**, **C GET A**, and **ANONYMOUS GET A**. If B is logged out, B GET A cannot test owner policy; **401** then proves only missing session.

### 16.2. Answer B — Authentication Methods

1. **Form + CSRF:** form-based or browser/script per ZAP version; fetch fresh token matching session; verify `/api/me` post-login.
2. **JSON access token:** JSON-based or suitable script/token handler; inject bearer per user and refresh before/at expiry; verify identity post-refresh.
3. **OIDC SPA/PKCE:** approved browser-based auth/test IdP, accurate callback and cookies/storage; verify principal at API.
4. **MFA/CAPTCHA lacking harness:** authorized bounded manual test, or **BLOCKED_AUTH**; never bypass production protections.
5. **Gateway SSO:** verify redirects, cookie Domain/SameSite, allowed IdP scope; never auto-active-scan the IdP.

All require a **positive identity assertion** on a private route, not merely a successful login request status.

### 16.3. Answer C — Indicators

- R1 can prove **`authenticated = true`** for principal A when called on the exact endpoint returning a protected response.
- R2 exemplifies **`AUTH_REQUIRED`** for a logged-out indicator.
- R3 contains login HTML despite status 200; does not prove login.
- R4 says **`ACCESS_DENIED`**; the user may still be authenticated and merely lack permission.
- User label B + response principal A = **`IDENTITY_MISMATCH`**; stop run B and isolate sessions.

Negative control: call `/api/me` **without cookie/token** or with an expired session, confirming the logged-in indicator **does not match**; then log in A and B separately and compare principals. Never rely on a single word like **Logout** appearing across every page.

### 16.4. Answer D — Context

One approach:

~~~text
Context: reports-staging-readonly
Host: reports.staging.example.test
Allowed private routes:
  /api/me, /api/reports/my, /api/reports/RPT-{fixture}
Login:
  call only necessary URLs along the approved flow
Explicitly excluded:
  /api/admin, logout, delete/export/payment, third-party hosts
Methods:
  GET only for approved scan phase
Monitoring:
  session identity, 429/5xx, host boundary, rate/time limits
~~~

URL regexes are insufficient to block POST on the same route; configure jobs/HTTP test harnesses and infra policy to enforce methods. Keep crawlers from following out-of-scope redirects. Inspect History to confirm actual requests rather than trusting config files alone.

### 16.5. Answer E — Computing Coverage

Valid pairs = **16 + 7 = 23**. Total required pairs = **18 × 2 = 36**.

~~~text
Authenticated actor-route coverage = 23 / 36
                                   ≈ 63.9%
Invalid after expiry              = 8 (excluded from numerator)
Other untested/invalid            = 36 - 23 = 13
~~~

Against a 90% threshold, the outcome is **PARTIAL_AUTH_COVERAGE**. It cannot PASS simply because 31 pairs saw requests when eight lacked valid identities.

### 16.6. Answer F — 401, 403, and 200

- **F1:** 401 + `AUTH_REQUIRED` indicates lost auth. Must establish valid login for B first; F1 cannot prove the BOLA guard works.
- **F2:** Once B's identity is verified, fixture/policy are clear, the request hit the exact route, and the denying layer is identified, 403 can be strong evidence. If caused by a CSRF filter, use a valid flow in the test environment to check the business guard; **never disable production CSRF**.
- **F3:** If the response genuinely holds `RPT-A` data for verified account B, with no sharing exception or cache/fixture mix-up, this is strong evidence of an object-permission violation; file and triage to root cause.

### 16.7. Answer G — Long Scan

Make batches shorter than TTL; log in and verify A; re-verify identity after each batch; refresh the exact user via an approved mechanism; verify A again; on mismatch, **stop and discard all evidence after the identity shift point**; finally verify session and clean up fixtures. Never unconditionally replay sent POST/DELETE calls: on response timeouts, the server may have executed the change even though the client missed the response.

### 16.8. Answer H — CI Trust

Untrusted PR builds require low-privilege runners holding no test secrets accessible to PR plugins/scripts. Credentialed staging tests must run in an **approved trusted workflow/commit** with least privilege on the right host. Raw reports holding sessions go to an access-restricted store; share redacted summaries. If ZAP login/identity fails or required coverage is missing, **HOLD** even if process exit is zero. Never use production admin accounts.

### 16.9. Answer I — SPA/OIDC

Five directions to inspect:

1. Are callback/redirect URIs accurate and registered in the test IdP?
2. Did the authorization code + state/PKCE exchange complete?
3. Did the app issue the right session cookie/bearer post-callback?
4. Do cookie Domain/Path/Secure/SameSite prevent the API from receiving the cookie?
5. Do token audience/scope/tenant match API expectations?
6. Are there SPA/backend CORS or cross-site credential handling issues?
7. Was browser storage/profile reset when ZAP switched contexts?
8. Are runner/browser clocks and networking affecting token validity?

Do not blame only the API, since **IdP login success ≠ app session established**. Never disable PKCE/SameSite or expand active scan scope to the IdP.

### 16.10. Answer J — Correlating SAST/DAST

CodeQL gives a **code-flow and missing-guard hypothesis** on c125; DAST/tests observed **A's data returned to B** on build c120. Check how closely c120 source matches c125, alongside release configs, caches, and sharing policies, before claiming identical root cause.

Triage example:

~~~text
Issue candidate: unauthorized report read
DAST evidence: MEMBER_B identity verified on build c120;
  GET RPT-A yields A's fixture content despite deny policy.
SAST evidence: CodeQL on c125 shows reportId path to repository,
  with guard placement requiring review.
Unknown: whether same root cause persists from c120 to c125.
Next: inspect AccessPolicy/service, fix if needed,
  test A GET A positive, B GET A negative, C/T2 GET A negative,
  then verify on the actual build to release.
~~~

**CONFIRMED** when identity, fixture, expected policy, and violating response are verified; **NEEDS_REVIEW** if source/root-cause or code mapping is missing; **INCONCLUSIVE** if session/build/fixture cannot be confirmed.

### 16.11. Answer K — False-Green Quality Gate

~~~text
scan_health = BLOCKED_AUTH
verified_private_route_coverage = 0/24
security_assurance = NOT_ESTABLISHED
gate = HOLD (if this is a required control)
~~~

Next actions: stop retries/lockouts, coordinate with owner to reset account properly, inspect auth method, credentials/CSRF/redirects, add a positive identity control, and rerun scoped tests. Policy negative test: simulate **scanner exit=0, alerts=0, auth=FAILED**—the evaluator **must HOLD**, and UI/branch protection must genuinely block promotion.

### 16.12. Answer L — Evidence and Secrets

- Redact **Authorization, Cookie, Set-Cookie**, access/refresh tokens, CSRF nonces, sensitive identifiers, and body credentials.
- Retain **non-sensitive metadata**: test user labels, synthetic tenants, routes/methods, statuses, content types, source revisions, timestamps, and expected/observed outcomes.
- Raw artifacts only for authorized security/test owners with retention and audit; never put raw ZAP sessions in public artifacts.
- When token exposure is suspected, revoke/rotate per procedure.
- Maintain a **secure evidence reference** so authorized reviewers can inspect originals rather than stripping so much detail that findings become unreproducible.

### 16.13. Completion Criteria

- Created a Context matching approved host/route/method scope.
- Understands auth methods and selection criteria per app/ZAP version.
- Separates **session cookies/bearers/token refresh** from authentication flows.
- Maintains **positive and negative controls** for logged-in/logged-out indicators.
- Verifies exact **principal and tenant** for each user, not merely `authenticated: true`.
- Recognizes contextual meanings of 401/403/200/302/429.
- Measures coverage by user–route and actor–action–object, not request count alone.
- Plans stop/re-auth on session expiry and impact boundaries.
- Never uses unauthenticated DAST to dismiss a SAST alert.
- Enforces CI policies of **HOLD/BLOCKED_AUTH/INCONCLUSIVE** when required tests lack evidence.
- Protects secrets, ZAP reports, fixture data, and test user permissions.

## 17. Checklist Before, During, and After Authenticated Scans

### Scope and Environment

- [ ] Explicit approval for **host, environment, routes, methods, principals, and test window**.
- [ ] Only **synthetic** accounts and resources in the test system used.
- [ ] Payments, exports, deletes, resets, real emails/SMS, and admin mutations out of scope unless permitted.
- [ ] ZAP Context includes/excludes verified against actual URLs, not regex text alone.
- [ ] Redirects to IdPs/third parties bounded per permission; out-of-scope hosts never auto-spidered/active-scanned.
- [ ] Rate, concurrency, depth, duration limits, and stop criteria set.
- [ ] System owner and test-data rollback/cleanup procedures exist.

### Users, Login, and Sessions

- [ ] Each ZAP User maps to a **dedicated test account** with verified role and tenant.
- [ ] Authentication method fits app (form, JSON, browser/script...) and version/add-on.
- [ ] GET/POST login flow, CSRF tokens, redirects, cookies/bearers, and refresh mapped out.
- [ ] Credentials pulled from controlled secret store; no plaintext in source/CI logs.
- [ ] Session management method matches actual cookies/tokens.
- [ ] Cookie Domain/Path/Secure/HttpOnly/SameSite inspected in context, never weakened.
- [ ] Session A never reused while labeled as user B.
- [ ] Refresh/re-auth plan exists when scans outlast TTL.
- [ ] Logout/revocation tested separately when required, never confused with routine scan steps.
- [ ] MFA/SSO handled via approved test identities/harnesses without bypassing production protections.

### Logged-In / Logged-Out Verification

- [ ] Logged-in indicator appears only on **responses truly distinguishing auth success**.
- [ ] Logged-out indicator separates **AUTH_REQUIRED** from **ACCESS_DENIED**.
- [ ] Tested **no-cookie, expired session, and valid session**.
- [ ] **Identity assertion** verifies response principal/tenant matches expected user.
- [ ] HTTP 200 on login pages/SPA shells never counted as auth success.
- [ ] HTTP 403 from permission/CSRF/WAF never assumed to mean logged out.
- [ ] 302/401/403/429/5xx responses interpreted via body/headers/redirects in context.
- [ ] On dropped session or identity mismatch, tool/harness detects it and stops counting coverage.
- [ ] Final results include positive controls for every valid actor.

### Authenticated Scanning and Business Permissions

- [ ] Exact Context and User selected for spider/scan-as-user when supported.
- [ ] Authorized read-only requests run before considering active scans.
- [ ] History checked for stray hosts, methods, or routes.
- [ ] Functions capable of mutating/deleting real data never auto-active-scanned.
- [ ] Coverage tracked per **actor–route** and, when needed, **actor–action–object–tenant**.
- [ ] Positive cases exist for **legitimate owners/roles**, not negative cases alone.
- [ ] Negative cases use **valid active identities**, never mistaking expired-auth 401 for a BOLA pass.
- [ ] Admin testing has separate policy and fixtures; admin never replaces member roles.
- [ ] Tenant-isolated test data used; never real customer IDs.
- [ ] Unusual responses checked across origin/gateway/cache/CSRF before assigning root cause.

### CI, Reporting, and Quality Gates

- [ ] ZAP/Automation Framework plans use **installed-version-supported schemas**, not conceptual lesson YAML.
- [ ] Build/deployment SHA and ZAP/add-on versions recorded in reports.
- [ ] Jobs holding secrets never run code/scripts from untrusted PRs.
- [ ] **Cookie/Authorization/Set-Cookie**, passwords, tokens, or PII never printed to public PR logs.
- [ ] Raw reports/session files stored only in access-restricted stores with clear retention/audit.
- [ ] Reports record expected vs actual users/routes, verification timestamps, and uninspected scope.
- [ ] Scanner crashes/invalid plans separated from security findings; scan-health status stays independent.
- [ ] `BLOCKED_AUTH`/`IDENTITY_MISMATCH`/`PARTIAL_COVERAGE` never converted to PASS because alerts = 0.
- [ ] Findings needing review carry owner, evidence, and policy decisions.
- [ ] On required-check failures, CI **HOLD**s or seeks authorized exceptions; never fails open.
- [ ] Regression checks verify auth/session and owner/tenant post-fix.
- [ ] Fixtures cleaned up, test tokens revoked, and logs/artifacts controlled after completion.

## 18. Quick-Reference Table for Rapid Scan Analysis

| Observed Signal | Question to Ask | Must Not Conclude |
|---|---|---|
| Login POST returns 200 | Are cookies/tokens and identity right? | Login succeeded |
| `Set-Cookie` appears | Which domain/path does it target; does the server accept it? | Session stays valid forever |
| `authenticated: true` | Is it the exact user/tenant under test? | All role/owner policies are sound |
| Private API returns 302 | Where does `Location` point—to login? | Route is well secured |
| Private API returns 200 HTML | Is body a login/SPA fallback? | API returned private data |
| 401 when B GET `RPT-A` | Is B logged in or expired? | BOLA is prevented |
| 403 when B GET `RPT-A` | Which layer emitted 403? | Owner guard is definitely right |
| A's data returned to B | Is B's identity verified; are fixtures/sharing accurate? | Confirmed bug without triage |
| ZAP 0 alerts | Which routes and users were actually tested? | Zero vulnerabilities |
| Scanner process exits 0 | Did verification and coverage pass? | CI security gate must be green |
| Token expires mid-scan | From which timestamp must coverage be excluded? | All requests stayed authenticated |
| Scanner cannot reach IdP | Is it in scope, test tenant, and authorized? | Expand scope to the IdP automatically |
| Staging build differs from PR | Does evidence apply to the exact revision? | Production build is also tested |

## Summary

**Configuring users, login, and valid session detection** is a prerequisite for DAST with **OWASP ZAP** to test application areas that appear only after authentication. Proper setup goes beyond entering a username/password: it requires an **accurately scoped Context, compatible authentication method, matching session management, isolated Users, and positive/negative-verified logged-in/logged-out verification**.

A login request can return **HTTP 200** without creating a session; a session can be **authenticated** yet belong to **another user**; a **403** can come from legitimate denial, CSRF, or WAF; and a batch of requests can run after token expiry. Thus you must verify **the right principal, right tenant, right route, and right timestamp**, rather than counting alerts or total requests. When evidence is missing, mark **BLOCKED_AUTH, PARTIAL_COVERAGE, or INCONCLUSIVE**—never claim security is verified.

Within **DEVSECOPS_SAST_DAST**, ZAP runtime results supplement **Semgrep/CodeQL** hypotheses around authentication, sessions, and authorization, without replacing code review and **actor–action–object–tenant** testing. Reliable workflows combine test accounts, synthetic fixtures, secret management, approved scope, active-scan impact controls, continuous session verification, triage, and deployment-matched quality gates. The ultimate goal is not generating a zero-alert report, but **knowing precisely what was tested under which identity, surfacing what remains missing, and acting on grounded evidence**.
