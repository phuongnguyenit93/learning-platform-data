# Detecting When a Scanner Is Redirected to the Login Page While Still Reporting Success

A DAST report showing **“scan completed,” “HTTP 200,” or “0 alerts”** can create a false sense of security if the scanner actually only loaded the login page. When a test session expires, cookies are dropped, authentication fails, or the app redirects to an SSO provider, the scanner may follow redirects and receive the **login page with a final status of 200 OK**. From a networking standpoint, the request succeeded; from a security testing standpoint, **the target feature was never reached with the right identity and state**.

This is a **coverage and session-verification failure**, not proof that the application has no vulnerabilities. A crawler seeing only `/login` cannot assess **BOLA/IDOR**, role-based access control, XSS inside authenticated pages, or injection in auth-required APIs. The danger grows worse when CI inspects only the scanner's exit code: the pipeline turns green even though the protected surface went unscanned.

This lesson belongs to the **Authentication and Sessions** chapter of the **DEVSECOPS_SAST_DAST** module. We will cover HTTP and browser redirect mechanics, spot **“false success” scanner outcomes**, configure authentication and session verification in **OWASP ZAP**, build control checks with browser/Playwright and cURL, and enforce those controls in CI/CD. **Semgrep** and **CodeQL** help inspect authentication and authorization logic in source code, yet never replace verifying that DAST actually reached authorized pages/APIs.

> **Safety scope:** run tests only in authorized labs or staging environments using synthetic accounts, tenants, and data. Never use production accounts, live tokens, or expand scans to external SSO services/hosts outside approved scope. Collecting sessions, cookies, and logs must comply with project secret-handling policies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **302/303 → 200 login**, SPAs always returning HTML 200, or APIs returning 200 with “not logged in” messages fool status-only checks.
2. Distinguish **scanner finished**, **request succeeded**, **valid authenticated session**, **route discovered**, and **feature security-tested**.
3. Place **session verification checkpoints** (*authentication canaries*) with guest and authenticated controls checking final URL, Content-Type, returned identity, and protected content markers.
4. Diagnose causes of lost authentication in ZAP: cookies, session expiration, CSRF, SSO/OIDC, scope, proxies, redirects, shared sessions, or role setup.
5. Structure ZAP Contexts, users, session management, authentication verification, and History/Sites audits per role.
6. Design automated tests with cURL/Playwright and **fail-closed quality gates** when scanners fail to reach required areas.
7. Interpret findings with calibrated confidence; connect SAST and DAST to separate **false positives**, **false negatives**, and **analysis incomplete**.

## 2. “HTTP 200” Can Mean the Login Page Succeeded

### 2.1. Two similar-looking request sequences with opposite meanings

**Valid case:** scanner holds an active session and requests a protected resource.

```text
GET /orders                     Cookie: SESSION=<test-session>
    ↓
200 OK
Content-Type: text/html
Body: order list page for customer-a
    ↓
GET /api/orders                 Cookie: SESSION=<test-session>
    ↓
200 OK
Content-Type: application/json
Body: synthetic orders matching customer-a permissions
```

**Failure case easily mistaken for success:**

```text
GET /orders                     Missing cookie or expired session
    ↓
302 Found
Location: /login?next=/orders
    ↓  scanner auto-follows redirect
GET /login?next=/orders
    ↓
200 OK
Content-Type: text/html
Body: login form
    ↓
Scanner logs only "HTTP 200" or "scan completed"
```

In the second flow, **returning 200 on the login page is normal HTTP behavior**. The bug is in result evaluation: if the test harness mistakes that 200 response for the scanned `/orders` page, it reports test coverage that **never happened**.

### 2.2. Why do redirects often hide the root cause?

Many HTTP clients and browsers follow redirects automatically. Looking only at the **final status code** hides the initial 302/303 or hops through a login domain. With `Location: /login` or redirects to an OIDC provider, the final URL can be completely different from the intended target.

- **302/303:** commonly used to send users to login; clients may switch HTTP methods when following redirects per semantics/implementation.
- **307/308:** preserve HTTP method and request body across redirects; still require verification in tests, especially for state-changing actions.
- **200 HTML login:** can be the final response after several hops; status 200 says nothing about access to the original API.
- **200 SPA app shell:** backend returns `index.html` for the route, and JavaScript later renders the login view; **even the URL may stay unchanged**.
- **200 JSON business error:** systems may return `{"ok":false,"reason":"LOGIN_REQUIRED"}` with status 200; inspect payload schema/semantics, not just HTTP code.

A redirect is **not always an authentication failure**: post-login redirects or URL canonicalization can be valid. Conclusions must rest on **final destination, session, payload, and expected route rules**, not a blanket rule that “every 302 is a bug.”

### 2.3. Decision tree for a protected page

```mermaid
flowchart TD
    A[Scanner requests protected URL] --> B{Got response?}
    B -->|No| X1[Network/TLS/proxy failure]
    B -->|Yes| C{Redirect or SPA auth navigation?}
    C -->|Yes| D[Check final URL / UI state]
    C -->|No| E[Inspect content type and body/schema]
    D --> E
    E --> F{Server-verified session identity?}
    F -->|No| X2[Must NOT count as authenticated coverage]
    F -->|Yes| G{Right role and protected marker/data?}
    G -->|No| X3[Wrong role, login shell, missing fixture, or failed test]
    G -->|Yes| H[Reached route under right session within test scope]
    H --> I[Proceed with authorization/input/security checks]
```

**Reaching step H does not prove the app is secure.** It establishes only the **entry precondition for testing**: the scanner or test actually reached the route in the intended session. Only then can you evaluate business logic and flaws like BOLA, XSS, or injection.

## 3. Signs a Scanner Fell Back to Login

Never rely on a single indicator. Combine signals from **network, server, browser, and scanner outputs**.

| Signal | Example Observation | Possible Meaning | Additional Check |
| --- | --- | --- | --- |
| Redirect chain | `GET /orders → 302 /login → 200` | Session rejected by server | Record full redirect chain; check test session |
| Final URL | `https://idp.example.test/authorize?...` | SSO needed or session just expired | Check in-scope hosts, callbacks, final identity |
| Login HTML | Body has login form, `type="password"` | Scanner viewing login form | Compare against protected page marker; avoid naive regex for “login” |
| Client-side SPA route switch | URL or component renders `/login` | Client sees guest state | Inspect DOM, `/me` API, post-JS network traffic |
| API status | `401 Unauthorized` or `403 Forbidden` | Unauthenticated or insufficient privilege by design | Check role, endpoint, and policy |
| Unusual API 200 | Response is HTML or JSON `loginRequired` | App/proxy returned login or error inside 200 | Verify Content-Type and JSON schema |
| Missing/altered cookie | Request lacks lab session cookie | Browser/client dropped cookie or session rotated | Inspect domain/path/SameSite/Secure/expiry in DevTools |
| ZAP shows only login host | History/Sites mostly `/login` and assets | Discovery never reached post-login areas | Check requests to protected endpoints and canary |
| “0 alerts” with identical responses | Many URLs return same form HTML | Scanner likely looping on login page | Compare response fingerprints/titles/roles and final URLs |
| Fast scan, few requests | Scan finishes after a few public URLs | Protected coverage likely missing | Reconcile scope against route inventory; don't judge by duration alone |

**Searching for “login” in HTML can false-trigger** on shared nav bars containing a “Login” link on every page. UI/regex signals should be only one piece of **authentication verification**. Stronger proof comes from a **server-side canary endpoint returning the right identity**, paired with a protected business route and a guest negative control.

### 3.1. Distinguishing login pages, permission denials, and environment errors

A scanner might encounter:

- **401:** unauthenticated or invalid token for APIs; in some designs browsers receive redirects instead.
- **403:** authenticated without sufficient privileges, or blocked by a defense component per policy; inspect context.
- **404:** nonexistent route, or intentionally hiding unauthorized resources.
- **429:** rate limited, risking incomplete scan coverage.
- **5xx:** server/proxy error; never interpret as proof of login or exploitability without verification.
- **200 HTML login:** common surface failure missed by status-only assertions.

Record **what was observed** and the system's policy before labeling root cause. For example, `403` for a guest on an API is not a flaw itself, yet means an authenticated test **failed its preconditions** if it was supposed to run as a logged-in customer.

### 3.2. Caution: a “login form” does not always mean invalid session

An admin page might embed a help iframe or login link, or an SPA might load its shell before fetching profile data. To avoid false positives in **session-loss detectors**, check for data **only present post-authentication** and, ideally, a server endpoint confirming the **active identity**.

Conversely, seeing “Welcome” or an avatar does not prove a live session: it may be cached HTML, mock data, a stale SSR snapshot, or unverified `localStorage` data.

## 4. Designing an Authentication Canary and Control Tests

Here, an **authentication canary** is a **protected verification endpoint** a test/scanner calls to verify the server accepts the session with the intended role/tenant. It is an operational pattern, not an endpoint auto-created by ZAP.

### 4.1. Properties of a good canary

A reliable verification check should:

1. Share the **host, scheme, and auth mechanism** of the scanned API (not a detached mock/stub).
2. Require genuine server-side authentication.
3. Return **deterministic, structured output** for known test identities.
4. Distinguish **guest**, **customer-a**, **customer-b**, **admin**, or needed roles without exposing secrets.
5. Cause zero state mutations; send no emails, create no orders, and impose minimal load.
6. Run **before, during, and after** long scans since sessions can expire mid-run.
7. Include a negative control: calling the same endpoint **without a session** must never return an authenticated identity.

Example lab contract:

```http
GET /api/me
Cookie: SESSION=<test-cookie>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"authenticated":true,"subject":"customer-a","role":"CUSTOMER","tenant":"tenant-a"}
```

For unauthenticated callers, the test API might return:

```http
GET /api/me
Accept: application/json

HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"UNAUTHENTICATED"}
```

This is an **illustrative API contract**, not a claim every app or Spring Security setup uses these exact status codes or fields. If the app redirects to login, tests must handle that and still distinguish valid sessions from guests. Avoid putting secrets or excessive admin details into canary responses.

### 4.2. Why are both positive and negative checks required?

| Test | Expected Outcome | What It Proves |
| --- | --- | --- |
| **Guest negative check**: no cookie/token | No confirmed identity; e.g., HTTP 401 on JSON API | Does the canary actually enforce auth? |
| **Authenticated positive check**: `customer-a` | Returns `customer-a` identity, right role/tenant | Did the server accept the cookie/token? |
| **Wrong identity check**: `customer-b` | Returns `customer-b`, not `customer-a` | Any session mix-up or shared credential? |
| **Protected business check**: `GET /api/orders` as A | Returns JSON matching A's schema and fixtures | Does the session reach target business logic? |
| **Post-scan recheck** | A's session still valid, or loss timestamp recorded | Did scanning continue after session expiry? |

If a guest receives `{"authenticated":true}`, the canary is broken or misconfigured. If an authenticated check returns 200 with Bob's identity, that is **not** a valid scan for Alice.

### 4.3. Avoid relying solely on status and HTML markers

Assertions like “request returned 200” are too weak; “HTML contains logout” can break on shared templates or caches. Prefer multi-condition checks:

```text
authenticated_canary_ok :=
    final_origin in approved_origins
    AND response.status == expected_authenticated_status
    AND Content-Type == expected_type
    AND response.identity == expected_test_identity
    AND response.role/tenant satisfies expected_test_context
    AND protected_route_test passes its own assertion
```

This is an **illustrative boolean expression**; translate it into real app tests. Bearer-token APIs may not use cookies. With browser sessions, cookies and CSRF tokens aid diagnosis, yet **final proof must come from server confirmation**.

## 5. Diagnosing Causes of Lost Authentication

Detecting failure should lead to fixing the **right layer**. Redirects back to login can stem from the scanner, browser, proxy, application, or identity provider.

### 5.1. Cookies and session attributes

Inspect cookie attributes in browser DevTools, ZAP History, or server configs:

| Attribute / Issue | Potential Consequence | How to Inspect |
| --- | --- | --- |
| `Domain` | Cookie not sent to intended API subdomain | Compare request host with cookie scope |
| `Path` | Cookie sent only under matching path prefix | Compare login path with API path |
| `Secure` | Cookie sent only over secure connections | Use valid HTTPS staging and proxy TLS |
| `SameSite` | Cross-site/SSO flows drop cookies unexpectedly | Trace top-level navigations, callbacks, fetches, browser rules |
| `HttpOnly` | JS cannot read cookie, though browser still sends it | Don't assume cookie is missing just because `document.cookie` hides it |
| `Expires/Max-Age` | Session/cookie expires before or during scan | Log timestamps; check re-auth/refresh |
| Session store/rotation | Server invalidates or rotates ID post-login | Re-check canary after redirects/callbacks; use fresh session |
| CSRF token | State-changing requests rejected despite login | Separate 403 CSRF from 403 authorization |

Some apps use **server sessions** with cookies; others use **Bearer tokens** or hybrids. Never debug scanners assuming “there must always be a `JSESSIONID`.” Spring Boot, Node.js, OAuth/OIDC, and gateways manage state differently.

### 5.2. Login succeeds in browser, yet scanner stays guest

When manual Chrome login works while ZAP requests redirect to `/login`, ask:

- Does the scanner share the **same cookie jar/session context** as the browser?
- Did the cookie stay in the browser profile while the scanner uses a separate HTTP client?
- Is ZAP configured with the Context's **User**, or running an anonymous spider?
- Are scanned URLs on a host/subdomain/path outside cookie scope?
- Did the scanner fire requests after logout or token refresh expiration?
- Do Bearer-token APIs receive tokens via the proper flow?
- Does the app require CSRF tokens for POST/PUT/DELETE?
- Did a proxy or network redirect change origin/host/port?

Never solve this by pasting a live production cookie into shared config. Use **lab-designed test logins and session management**, storing secrets in authorized vaults with revocation.

### 5.3. SSO/OIDC, MFA, and callback loops

With SSO, requests traverse steps such as:

```text
GET /orders
  → 302 to IdP /authorize
  → browser logs in / completes MFA per test flow
  → redirect back to app /callback
  → new cookie/session established
  → GET /orders with authenticated session
```

If a scanner merely follows redirects without **completing the authorization code flow**, it stalls at a 200 IdP page or loops callbacks. With MFA/CAPTCHA, use **approved test accounts and test flows** (such as a staging test IdP or dedicated auth method). Never try to disable production MFA/anti-bot controls just for a crawler.

Classify login failures accurately:

- **Login never ran:** browser/test stuck at IdP;
- **Login submitted yet rejected:** bad credentials, bad token, rate limit, incomplete MFA;
- **Callback ran yet session ineffective:** cookie/path/SameSite/store or proxy issue;
- **Logged in as wrong identity/role:** canary returns unexpected identity/role;
- **Session dropped mid-scan:** refresh/expiration or invalidated by another client/logout.

### 5.4. Parallel tests sharing one session

If two CI workers share **one account and cookie** and one worker logs out, switches roles, rotates tokens, or refreshes exclusively, the other worker suddenly redirects to login.

Mitigation: provision **per-worker test accounts** where needed, isolate cookie jars/browser contexts, avoid shared mutable session state, and track `test-run → user → tenant → session lifecycle`. Upon expiration, **mark the affected interval/requests invalid** rather than re-logging in and pretending prior unauthenticated requests had coverage.

## 6. Checking Redirects and Final URLs with cURL

Before configuring large scans, use cURL to **verify HTTP behavior on lab endpoints**. Both commands below issue GETs to a hypothetical staging URL with no cookies or secrets.

### 6.1. Without following redirects: inspect the raw response

```bash
curl --silent --show-error --output /dev/null \
  --max-redirs 0 \
  --write-out 'status=%{http_code} redirect=%{redirect_url}\n' \
  https://staging.example.test/orders
```

Example output on an app **requiring login**:

```text
status=302 redirect=https://staging.example.test/login?next=%2Forders
```

`--max-redirs 0` prevents following redirects; cURL also skips redirects by default without `--location`. This prints **status and redirect URL** without sending credentials. Note that real redirect URLs can carry sensitive tokens in other systems; never print raw `redirect_url` to public CI logs if tokens/`state` could appear.

### 6.2. Following redirects: inspect final status and destination

```bash
curl --silent --show-error --location --output /dev/null \
  --write-out 'final_status=%{http_code} final_url=%{url_effective}\n' \
  https://staging.example.test/orders
```

Example:

```text
final_status=200 final_url=https://staging.example.test/login?next=%2Forders
```

These two outputs differ in format yet **both prove a guest landed on login**. Do not call that a passing `/orders` test, nor flag a vulnerability when route protection is working as designed.

**Safe session verification practice:** keep **test-account** cookie jars/Authorization headers in restricted locations rather than pasting tokens on CLI flags or reports. These examples run as guest to avoid exposing secrets; verifying **authenticated paths** requires your lab canary/API assertions.

### 6.3. When SPAs keep the URL unchanged

An SPA may always return `200 index.html` on `/orders`, while JS checks session state and renders a login component. Neither cURL check proves what rendered. Supplement with:

- Playwright/real browser executing JavaScript;
- Network requests to `/api/me` or business APIs;
- DOM markers unique to protected content;
- Server-verified identity/role;
- API HTTP status and payload schema, not just the HTML document.

## 7. Setting Up ZAP Context and Authentication Verification

In **OWASP ZAP**, scanning authenticated content requires configuring authentication components instead of just feeding URLs. Exact menu names vary by version/add-on; the core pattern is **Context defines scope**, **authentication/session handling obtains/keeps sessions**, and **verification confirms the session remains valid**.

### 7.1. Components to keep separate

| Component | Role | Common Error |
| --- | --- | --- |
| **Context** | Defines in-scope URLs/hosts; excludes auth/third-party when needed | Protected URLs out of scope; only login page included |
| **Authentication method** | How ZAP logs in or sustains auth flow | Form/script/browser auth mismatches SSO or API |
| **Session management** | How sessions/cookies/tokens persist on requests | Scanner drops cookies, misses refresh, mixes sessions |
| **Users** | Configured test identities with credentials | Scanning anonymously or with wrong account |
| **Authentication verification** | How ZAP knows it is logged in vs. logged out | Regex matching `200` or generic word present everywhere |
| **Spider/AJAX/browser/API tests** | How reachable requests are discovered | Discovers only login and static assets |
| **Passive/active scanners** | Analyze traffic and, when approved, send active probes | Scanner finishes despite never reaching protected data |

Never assume enabling “scan as user” or forced user mode **guarantees** sessions stay valid. Check **History, canary, and actual responses** at every stage. If the tool cannot faithfully execute the auth flow, record **partial coverage** rather than claiming authenticated coverage.

### 7.2. Choosing the right login method

- **Form-based:** fits traditional login forms when ZAP can submit fields and handle CSRF/sessions accurately.
- **JSON/API authentication:** fits endpoints issuing tokens or sessions via JSON; verify how tokens attach afterward.
- **Browser-based authentication:** helpful for JS-heavy logins or complex redirects; still requires valid test MFA/SSO handling.
- **Script/custom authentication:** useful for bespoke protocols when the team can safely maintain the script.
- **Manual authenticated browsing:** captures valid authenticated traffic for passive analysis, yet does not automatically handle re-login/refresh during long active scans.

Choose methods per app and ZAP version; base cookie, CSRF, and token-expiry settings on the **actual authentication contract**, not guessed header names.

### 7.3. Designing logged-in and logged-out indicators

Suppose the lab app's `/api/me` returns authenticated JSON:

```json
{"authenticated":true,"subject":"customer-a","role":"CUSTOMER"}
```

When configuring session checks in ZAP, one strategy uses this **verification URL** with a **logged-in** match on verified JSON identity fields and a **logged-out** match on guest status/redirects. Exact UI fields and regex/rule support depend on ZAP version and add-ons.

Logical rule illustration (not copy-paste ZAP syntax):

```text
Verification request:
  GET /api/me  (using the ZAP user's session)

Logged-in condition:
  HTTP 200
  AND JSON Content-Type
  AND authenticated == true
  AND subject == expected_test_user

Logged-out condition:
  HTTP 401/403 per API contract
  OR redirect to login/IdP
  OR JSON authenticated == false
```

If your ZAP version supports only simpler expressions, add an **independent verification step** in your test runner or custom verification. Never trust `200 OK` or `"Welcome"` regexes alone. For multi-field JSON, prefer **structural JSON parsing** in external checks; brittle regexes break on formatting or whitespace shifts.

### 7.4. Pre-scan ZAP verification sequence

1. Confirm Context includes approved hosts, paths, and APIs.
2. Use a test account with clear privileges; verify identity in browser/tests.
3. Run the auth flow and hit the canary **using the exact session the scanner will use**.
4. Confirm ZAP History shows canary and protected calls, not just `/login`.
5. Run a **guest negative** check proving verification distinguishes both states.
6. Check cookie/token/CSRF lifecycles and login lifetime against scan duration.
7. Start **passive analysis or separately approved active steps** only after preflight passes.
8. During and after scanning, re-check canary/identity and inspect suspicious responses.
9. If the session drops, record **timestamp, actually scanned URLs, and rerun scope** rather than assuming full coverage.

One ZAP Context can hold **multiple users/roles** to test privilege tiers. Keep sessions isolated with an explicit expected matrix—never scan as admin and claim regular user routes were checked.

## 8. Reading ZAP History, Sites, and Scan Outputs

After scanning, verify **which protected requests were actually dispatched and answered**. A zero-alert report backed only by login traffic must be treated as a **coverage gap**.

### 8.1. Tracing redirect chains in History

Illustrative trace:

```text
Timestamp   Method  Host                    Path            Status
10:00:00    GET     staging.example.test    /orders         302
10:00:00    GET     staging.example.test    /login          200
10:00:01    GET     staging.example.test    /static/app.js   200
10:00:02    GET     staging.example.test    /orders/123     302
10:00:02    GET     staging.example.test    /login          200
```

This proves **requests bounced back to login**, not that `/orders` or `/orders/123` ran under a valid session. Receiving 200 for `app.js` does not verify API permissions either.

If a scanner logs dozens of URLs all returning the **same login page**, do not count each URL as security-tested. Group by **method+route, role, session, and verification outcome**, not raw request or 200 counts.

### 8.2. Sites tree can create an illusion of “discovery”

Seeing `/orders` in Sites can mean only that ZAP **observed the link/path**, not that it ever received real HTML/JSON content for that route. Even gateway-blocked URLs appear in Sites.

Track at minimum:

| Field | Example | Purpose |
| --- | --- | --- |
| Target method + route | `GET /api/orders/{id}` | Distinguishes endpoints |
| Expected role/tenant | `customer-a / tenant-a` | Verifies privilege context |
| Session verification | Canary `/api/me` returns identity A | Proves live session |
| Response status/content-type | `200 application/json` | Avoids mistaking login HTML |
| Payload assertion | Contains A's test order ID | Avoids status-only checks |
| Redirect/final URL | Did not hit `/login`/IdP | Key diagnostic indicator |
| Scanner/test provenance | ZAP authenticated user, API test J05 | Reproducibility |
| Confidence/coverage | Confirmed in scope / not observed / incomplete | Accurate boundary reporting |

### 8.3. When must “analysis incomplete” be recorded?

Examples:

- Scanner captured only login/IdP and static assets, with no protected canary.
- Login never demonstrably succeeded for the configured user.
- API returned 200 login HTML when tests expected order JSON.
- Session expired partway through without knowing which requests redirected.
- Only admin ran, yet the report claims “customer coverage.”
- Proxy bypass prevented ZAP from seeing browser traffic.
- Login required MFA/SSO that ZAP setup did not complete.
- Scanner errored on parser/network while CI treated an empty report as “no findings.”

**Never convert these into “false positives”** for a finding, nor report “no vulnerabilities found.” They are **verification/coverage failures** requiring dedicated remediation.

## 9. Testing with Playwright: Do Not Assert HTTP 200 Alone

Playwright verifies **browser navigation, DOM, APIs, and sessions** together. The sample below targets a **hypothetical lab app** with `/login`, `/orders`, and `/api/me`; adjust URLs, selectors, JSON fields, and contracts for real apps.

### 9.1. Positive test: session truly logs in and reaches protected routes

```typescript
// tests/authenticated-canary.spec.ts
import { test, expect } from '@playwright/test';

test('customer-a actually reaches protected area', async ({ page }) => {
  const email = process.env.LAB_TEST_EMAIL;
  const password = process.env.LAB_TEST_PASSWORD;
  if (!email || !password) {
    throw new Error('Missing isolated test identity');
  }

  // Configure baseURL to authorized staging in playwright.config.
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();

  // Confirm leaving login and rendering authorized content.
  await page.goto('/orders');
  await expect(page).toHaveURL(/\/orders(?:[?#]|$)/);
  await expect(page.getByTestId('orders-private-marker')).toBeVisible();

  // APIRequestContext tied to page shares this browser context's cookies.
  // maxRedirects: 0 prevents masking redirects back to login.
  const response = await page.request.get('/api/me', {
    maxRedirects: 0,
  });
  expect(response.status()).toBe(200);
  expect(response.headers()['content-type']).toContain('application/json');

  const identity = await response.json();
  expect(identity.authenticated).toBe(true);
  expect(identity.subject).toBe('customer-a');
  expect(identity.role).toBe('CUSTOMER');
});
```

These assertions reinforce one another:

- Browser URL stays on the expected route rather than bouncing to login;
- Protected DOM marker becomes visible;
- **Server** confirms active identity and role via API;
- Canary response is JSON, avoiding reading login HTML as success.

If an SPA keeps the URL unchanged while showing a login component, `toHaveURL` is insufficient; **marker + canary** provide stronger proof. Verify the marker appears only after live data loads, not from mocks or stale cache.

### 9.2. Negative test: guest must be rejected

```typescript
import { test, expect } from '@playwright/test';

test('guest does not receive authenticated canary', async ({ browser }) => {
  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  });
  try {
    const response = await context.request.get('/api/me', {
      maxRedirects: 0,
    });

    // Illustrative lab contract: JSON API must return 401 to guests.
    expect(response.status()).toBe(401);
  } finally {
    await context.close();
  }
});
```

This requires `baseURL` and the canary endpoint as shown; adjust expected status per verified design in real projects. If a guest gets `200 authenticated:true`, either the canary policy is flawed or the test leaked a shared session—investigate immediately.

**Handle with care:** `storageState` can store cookies/tokens and is a **sensitive artifact**. The guest case clears state to avoid carrying sessions; separate test users across contexts. When storing login states, protect files, permissions, and retention.

### 9.3. Functional API check after canary passes

Do not stop at identity. If the target is `GET /api/orders`, also check:

```typescript
// Assumes running inside the authenticated page context from above.
const ordersResponse = await page.request.get('/api/orders', {
  maxRedirects: 0,
});
expect(ordersResponse.status()).toBe(200);
expect(ordersResponse.headers()['content-type']).toContain('application/json');

const orders = await ordersResponse.json();
expect(Array.isArray(orders)).toBe(true);
// Assert fixture/order ownership per the application's real contract.
```

An empty JSON array **can be valid** if a user has no orders; to prove protected data loaded, seed a fixture owned by the test user and assert its presence. Never rely on real PII just for a recognition marker.

### 9.4. When tests proxy through ZAP

When Playwright proxies traffic through ZAP, verify **ZAP History** actually captured `/api/me` and `/api/orders` with matching timestamps, hosts, and sessions.

Passing browser tests do not guarantee ZAP captured traffic: proxy bypasses, caches, service workers, or network mocks can leave History empty. **Auth verification and traffic capture are two independent requirements** before claiming “authenticated DAST coverage.”

## 10. Session-Monitoring Strategy During Long Scans

For long scans, checking the canary **only once pre-scan** is not enough. Sessions expire, users get logged out, token refreshes fail, or cookie jars get swapped mid-run.

### 10.1. Recommended checkpoints

```text
T0: before scanning
    - authenticated canary valid?
    - right user/role/tenant?
    - guest negative check passing?

T1: after initial discovery
    - did protected-route requests appear?
    - right content-type/schema?

T2: mid-scan or after major request batches
    - is session canary still valid?
    - repeated login redirects or sudden 401 spike?

T3: post-scan
    - canary still valid, or exact session-loss time recorded?
    - how many protected routes were genuinely reached?

Decision:
    - if canary / protected assertions fail,
      mark affected coverage INCOMPLETE.
```

Tune check frequency to scan duration, token TTL, canary cost, and tool hooks. Keep canaries lightweight and side-effect-free. Where tokens are very short-lived, add controlled refresh/re-auth while still **logging unverified gaps** whenever drops occur.

### 10.2. Detecting abnormal login-redirect rates

Operational alerts can watch login-redirect counts, 401/403 spikes, or failed canaries. Avoid rigid single-metric thresholds like “fail if >20% of requests return 302” across all apps: OAuth flows and canonical URLs legitimately redirect.

Combine:

- **Mandatory routes** that must be reached;
- Verified session/role counts;
- Content types/schemas on **protected endpoints**;
- Login-redirect rate **post-login** (excluding intentional guest traffic);
- Exact timestamp when the canary flipped from authenticated to guest;
- Alert/request counts occurring inside the valid session window.

### 10.3. Reporting true coverage

Suppose a test plan has 12 **protected method+route** pairs and the runner verified 9 ran under the intended role while 3 bounced to login or went unobserved. Report:

```text
Protected-route observation coverage = 9 / 12 = 75%
Session verification = passed at T0/T1, failed at T2
Effective security-test coverage = evaluate separately per test assertions
Overall status = INCOMPLETE; re-run affected scope
```

The 75% figure measures **known-scope route observation**, not “75% secure,” nor that those 9 routes were tested across every role, input, and state.

## 11. Correlating SAST and DAST When Sessions Fail

Semgrep and CodeQL trace code paths, while ZAP checks HTTP behavior **across the runtime surface it actually reached**. When ZAP drops back to login, interpret results carefully.

### 11.1. Code snippet with suspected authorization gap

```java
@RestController
public class OrdersController {

    @GetMapping("/api/orders/{id}")
    public OrderDto readOrder(@PathVariable String id) {
        return orderService.findById(id);
    }
}
```

SAST may suspect missing owner/tenant checks in the controller/service. Yet the snippet alone **is inconclusive**: enforcement could live in method security, services, repositories, or filters. Confirming BOLA requires reviewing policies and running real A/B resource tests.

If ZAP as Bob kept redirecting to login, it **never tested** “logged-in Bob cannot read Alice's order.” You cannot cite ZAP's “0 alerts” to dismiss the SAST suspicion.

### 11.2. Separating false positives from missing coverage

| Situation | Reasonable Classification | Why? |
| --- | --- | --- |
| Semgrep flags SQL injection, yet confirmed static SQL + bound parameters | **Possible false positive** for string-concatenation hypothesis | Code evidence refutes that specific risk |
| CodeQL flags XSS in post-login route; ZAP saw only `/login` | **Runtime unverified / analysis incomplete** | Zero proof the sink was reached with a valid session |
| ZAP flags missing headers on login page | **Finding on login page**, not automatically on admin pages | Scope strictly to what was observed |
| ZAP gets 200 login HTML on `/api/orders` where test expects JSON | **Authentication failure / invalid test** | 200 does not match functional payload |
| Guest blocked on `/api/orders`, yet logged-in Bob reads Alice's order | **Possible confirmed BOLA** given controls, policy, and payload | Authentication does not enforce object authorization |
| Tool reports 0 alerts due to wrong context or missing login script | **Coverage gap**, not “secure” | Insufficient observation to evaluate the app |

### 11.3. False positives in session-loss detectors

Not only DAST scanners emit false alarms; **auth detectors** can also misfire when:

- URLs pass through `/login` transiently during a valid redirect back to protected content;
- Protected pages display a generic “Login” header link;
- An API returns 403 **correctly per policy** on a forbidden action while the user stays authenticated;
- A page uses `/login` as a content slug while server identity remains valid;
- A public asset/callback request is misused to judge the entire session.

This is why canaries and negative tests evaluate **session state** independently of brittle surface cues.

## 12. Integrating Authentication Preflight into CI/CD

A DAST pipeline is valuable only when it states clearly: **which build was scanned, under which identity, and which protected paths were actually reached**. A scanner process exiting 0 proves only that the tool completed by its own criteria—not that it authenticated or covered the target.

### 12.1. Placing session checks in the pipeline

```mermaid
flowchart TD
    PR[Commit / pull request] --> SAST[Semgrep + CodeQL on source]
    PR --> BUILD[Build & deploy isolated staging]
    BUILD --> FIXTURE[Seed synthetic accounts / tenants / data]
    FIXTURE --> AUTH[Execute test login via approved flow]
    AUTH --> NEG[Guest negative check]
    NEG --> CANARY[Authenticated canary right user/role]
    CANARY --> READY{Canary + protected route OK?}
    READY -->|No| FAIL[Fail-closed: DAST NOT RUN / INCOMPLETE]
    READY -->|Yes| ZAP[ZAP browse / passive / approved scan]
    ZAP --> RECHECK[Verify canary during/after scan]
    RECHECK --> COVER[Coverage, redirect patterns, response schemas]
    COVER --> GATE{Authenticated coverage sufficient?}
    GATE -->|No| FAIL
    GATE -->|Yes| TRIAGE[Triage alerts with SAST & API tests]
    TRIAGE --> REPORT[Report & regression tests]
```

If preflight fails, **never proceed to active scanning** hoping it logs in on its own unless that is a configured, verified, and approved tool feature. Fix the auth flow first. If a session drops after 20 minutes, mark that interval untrusted and re-run impacted checks.

### 12.2. Architectural workflow template

Script names below are **hypothetical placeholders**, not existing files; teams must build them around their ZAP/Playwright setup and infrastructure.

```yaml
# CI Pseudocode - adapt to your runner syntax and project scripts.
steps:
  - name: Deploy approved staging artifact
    run: ./ci/deploy-staging.sh

  - name: Seed synthetic identities and protected resources
    run: ./ci/seed-auth-fixtures.sh

  - name: Start scoped ZAP and prepare test authentication
    run: ./ci/start-zap.sh

  - name: Verify guest and authenticated canaries
    run: npm run test:security:auth-preflight

  - name: Run approved authenticated discovery / passive checks
    run: ./ci/run-zap-authenticated.sh

  - name: Verify session and route coverage after scan
    run: npm run test:security:auth-postflight

  - name: Publish sanitized inventory and findings
    run: ./ci/publish-safe-reports.sh

  - name: Cleanup sessions and test data even after failure
    run: ./ci/cleanup-staging.sh
```

In real CI workflows, use platform **always-run** guarantees (e.g., `if: always()` in GitHub Actions, finalizers, or teardowns) so cleanup still executes if an earlier step fails.

### 12.3. Minimum gate criteria

| Condition | Pass Criteria | On Failure |
| --- | --- | --- |
| Right staging build | Artifact/commit matches version under test | **Infrastructure/preflight failure** |
| Auth test credentials | Valid test accounts; zero secret leaks in logs | **Auth setup failure** |
| Guest negative | Unauthenticated requests yield no authenticated identity | **Canary invalid / auth policy issue** |
| Authenticated canary | Server confirms right user/role/tenant | **DAST blocked: invalid session** |
| Protected route | Returns expected content type/schema and fixture | **Invalid coverage**, not just “status failed” |
| ZAP capture | History shows real requests hitting protected APIs | **Proxy/capture gap** |
| Session recheck | Zero unmonitored session drops during evidence window | **Partial/incomplete scan** |
| Security tests | Authorization and critical checks pass | **Security regression** |
| Report safety | Logs/HARs expose zero credentials or PII | **Artifact security failure** |

A confirmed high-severity SAST finding must still be fixed per policy even if DAST fails auth. Conversely, an authentication preflight failure does not automatically mean an app vulnerability—it is a **test pipeline defect** to fix.

### 12.4. CI permissions and secret notes

- Scan accounts must be **test accounts** with least privilege for the scenario—never default to admin just “to see more.”
- Store credentials/tokens in CI secret stores, never in code, URLs, or printed CLI args.
- Never expose production secrets to untrusted pull requests.
- If CI uploads HARs, ZAP sessions, or screenshots, enforce **redaction, ACLs, and retention limits**. HTTP 302 `Location` headers can hold codes/tokens.
- Post-run, close sessions, remove fixtures, and revoke test tokens per design.
- When running multiple roles, isolate contexts/sessions so Alice's evidence never mixes with Bob or admin.

## 13. What Should a “Scanner Redirected to Login” Verification Report Record?

Records must tell operators **why the scanner missed targets and where to fix it**, while preventing false claims of security.

### 13.1. Compact report template

```text
Finding / Run ID:
Target build, commit, environment:
Approved scope (hosts, protected method+routes):
Scanner/engine and version:
Authentication method / Context / test user role:
Test identity: <synthetic user label, no password/token>

Preflight:
  Guest canary: PASS | FAIL | NOT RUN
  Authenticated canary: PASS | FAIL | NOT RUN
  Expected vs actual subject/role:
  Protected business route assertion:

During scan:
  Requests to protected method+routes:
  Requests redirected to login/IdP:
  First observed session failure timestamp:
  Evidence: History IDs, sanitized redirect chain, content type/schema
  Scanner status / process exit code:

Postflight:
  Canary result:
  Protected route coverage and test assertions:
  Unobserved / partial methods, roles and states:

Disposition:
  AUTH_VALID | AUTH_FAILURE | PARTIAL_COVERAGE | ANALYSIS_INCOMPLETE
  Security findings confirmed separately:
  Confidence and remaining assumptions:
  Fix owner / action / re-run plan:
  Artifact access controls and data redaction:
```

Never label `AUTH_VALID` as “SECURE.” Valid auth is only the **precondition** to scan protected surfaces, not proof of zero vulnerabilities.

### 13.2. Example evidence-bounded conclusion

Suppose a run records:

```text
Scope: GET /api/orders, GET /api/orders/{id}, POST /api/orders/{id}/cancel
Expected user: customer-a (tenant-a)
Preflight /api/me: HTTP 200 JSON subject=customer-a
10:20:00 /api/orders: HTTP 200 JSON, correct fixture
10:35:10 /api/orders/ORDER-A: HTTP 302 -> /login -> 200 HTML
10:35:12 /api/me: HTTP 401
Scanner process: exited 0, report says 0 alerts
```

Accurate conclusion:

> “The scan authenticated cleanly at preflight but **lost its session mid-run**. After 10:35:10, protected-route requests bounced to the login page; the `0 alerts` report **cannot serve as proof that remaining endpoints are secure**. Classification: **PARTIAL_COVERAGE / AUTH_FAILURE**; fix session lifecycle and re-run affected scope.”

Avoid writing:

> “The application has no vulnerabilities because the scanner succeeded and received HTTP 200.”

### 13.3. Confidence and scope

With redirect chains, canary 401s, and login HTML, you have **high confidence the scan session failed** at a given timestamp, even if the exact cause (cookie expiry, timeout, SSO, or another worker logging out) isn't known yet. Therefore:

- **Verified fact:** scanner was unauthenticated during that window.
- **Unverified root cause:** session timeout, broken refresh, or proxy config.
- **Coverage impact:** affected requests/routes do not count as validly scanned.
- **Action:** inspect cookie lifecycle, fix, re-run, and verify.

Confidence in a **coverage gap** and severity of a **SAST/DAST vulnerability** are separate dimensions—never file a “Critical vulnerability” solely because a scanner got logged out.

## 14. Practical Exercises: Handling Four “False Success” Cases

### Exercise 1. 302 into 200

You observe:

```text
GET /admin/reports   → 302 Location: /login
GET /login           → 200 text/html
ZAP scan status      → completed; 0 alerts
```

**Question:** Can you report “admin reports passed security testing”? What must be proven before scanning?

**Answer:** No. The scanner only saw redirects back to login. You need an appropriately privileged test user, an auth canary proving identity/role, a request to `/admin/reports` returning real protected content, and then approved checks. `0 alerts` means only no alerts on what the scanner actually processed.

### Exercise 2. JSON API returns login HTML

A test expects `GET /api/orders` to return JSON:

```text
Actual status:       200
Actual Content-Type: text/html
Actual body:         <html><title>Sign in</title>...</html>
Test assertion:      status == 200  (PASS)
```

**Question:** What is the test missing?

**Answer:** Assertions on **Content-Type**, JSON schema, authenticated identity, and role-appropriate fixture data. Disable auto-follow redirects in clients, check `/api/me` before/after, and assert final URL/render conditions. Status 200 here does not prove the orders API ran authenticated.

### Exercise 3. SPA keeps the URL unchanged

Playwright opens `/orders`; the URL does not change and the HTML document returns 200, yet the UI shows a login form. A URL-only detector reports “authenticated.”

**Question:** How do you raise reliability?

**Answer:** Verify a server-side canary with subject/role, a DOM marker unique to `/orders` after live data loads, network requests to the orders API, Content-Type/schema, and API statuses. URLs alone are weak signals under client-side routing.

### Exercise 4. Session A mixed with B

Two CI workers share one cookie jar. Worker A's preflight returns `customer-a`. Then Worker B logs in as `customer-b` while Worker A scans `/orders`; A's canary now returns `customer-b`, though requests still return 200.

**Question:** Can A's results stay labeled “scanned as customer-a”?

**Answer:** No. Status 200 does not confirm right identity; mark A's scan from the mix-up onward **invalid/partial**, isolate cookie jars/test accounts/browser contexts, pinpoint when identity flipped, and re-run. A/B authorization checks require isolated sessions.

### Exercise 5. Semgrep/CodeQL and ZAP disagree

CodeQL flags HTTP input flowing into SQL text on a post-login route. ZAP reports `0 alerts`, yet History contains only `/login` and assets.

**Question:** Is there enough evidence to close the CodeQL finding as a false positive?

**Answer:** No. ZAP never reached the route, so zero runtime evidence refutes the static flow. Review the code, drivers, and validation/parameterization, fix auth/capture setup, and verify within approved scope. Only if source inspection proves static SQL with bound parameters via a safe wrapper can you mark that **specific SQL injection hypothesis** false positive—never from a coverage-starved “0 alerts” scan.

## 15. Common Confusions

| Confusion | Accurate Understanding |
| --- | --- |
| “HTTP 200 means we reached the protected endpoint.” | May be a **200 login page**, SPA shell, or JSON error; check payload and session. |
| “ZAP completed means full coverage.” | Process exit does not prove **authenticated coverage**. |
| “`/orders` is in ZAP Sites, so it was tested.” | Sites can record redirected URLs; verify traffic + identity + assertions. |
| “All redirects are bugs.” | Many redirects are legitimate; inspect final destination and auth outcome. |
| “Browser has a cookie, so scanner can use it.” | Scanners may use separate cookie jars/clients or different domain/path/expiry rules. |
| “Just check for the word Login in HTML.” | Shared templates may contain that text; use canaries and negative controls. |
| “Running as admin covers regular users.” | Admins bypass controls normal users face; test A/B/roles/tenants individually. |
| “401/403 is always a vulnerability.” | May be proper policy; in authenticated scans, classify and correlate causes. |
| “0 alerts means SAST findings are wrong.” | DAST lacked coverage to refute source analysis. |
| “Just ignore TLS errors so ZAP gets through.” | Masks TLS flaws and weakens tests; trust the lab CA properly. |
| “Authenticated at T0 means valid all scan.” | Sessions expire or mix across workers; recheck periodically. |
| “Scan auth failed, so the app is definitely vulnerable.” | Usually a **test setup/scope issue**, not automatically an app flaw. |

## 16. Checklist for Detecting Scanners Redirected to Login

- [ ] Identified target **protected URLs, methods, roles, tenants, and fixtures**?
- [ ] Recorded target commit/build, environment, and approved scope?
- [ ] Authentication canary uses the app's **real auth mechanism**, not a mock?
- [ ] **Guest negative** test confirms canary never reports authenticated to everyone?
- [ ] **Authenticated positive** test confirms exact subject/role/tenant, not just status 200?
- [ ] Tracked **redirect chains**, final URLs/hosts, separating login/SSO from protected routes?
- [ ] Verified **Content-Type, JSON schema, protected markers, and test data** post-login?
- [ ] For SPAs, added browser/DOM and API network checks rather than HTML document 200 alone?
- [ ] ZAP Context includes protected routes; Users, Session Management, and Auth Verification configured/approved?
- [ ] Confirmed ZAP History captured protected traffic under the **right session**, not just browser loads?
- [ ] Checked cookie `Domain`/`Path`/`Secure`/`SameSite`/expiry, CSRF, and OIDC/SSO flows where applicable?
- [ ] Parallel runners/roles isolated into separate sessions to avoid mix-ups?
- [ ] Canary re-checked **during and after** long scans with session-loss timestamps?
- [ ] Marked 302→200 login or 200 HTML on JSON APIs as invalid coverage rather than PASS?
- [ ] Distinguished **request observed**, **authenticated reachability**, **security test executed**, and **no finding**?
- [ ] Reconciled route/spec/code inventories against authenticated traffic, listing untested gaps?
- [ ] ZAP/HAR/log artifacts scrubbed of tokens, cookies, PII with proper ACLs/TTL?
- [ ] CI **fails closed** on auth preflight/postflight failures instead of trusting exit code 0?
- [ ] Never dismissed Semgrep/CodeQL findings using coverage-starved “ZAP 0 alerts”?
- [ ] Report includes owner, evidence, confidence, limits, fixes, and re-run plan?

**Key Takeaway:** “Scanner returned HTTP 200” proves only that a request got a successful HTTP response; **it does not prove the request reached protected functionality under a valid session**. To catch false success, inspect redirect chains, final URLs/hosts, Content-Types, content markers, and above all **an authentication canary backed by guest negative and identity-verified positive checks**. With ZAP, align Context, users, sessions, verification, History/Sites, and browser/API checks. When a scanner bounces back to login, the true verdict is **authentication failure or incomplete coverage**, not a “clean app.” Recording this honestly makes combining DAST with Semgrep/CodeQL and CI/CD far more reliable.
