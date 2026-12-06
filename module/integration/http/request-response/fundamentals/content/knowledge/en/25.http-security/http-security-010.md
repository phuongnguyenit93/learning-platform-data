# CSRF and Its Relationship with Browser Auto-Sent Cookies

## 1. When a Request Carries Valid Cookies Yet Lacks User Intent

**Cross-Site Request Forgery (CSRF)** occurs when an untrusted page or source tricks a logged-in user's browser into sending a request to another application. If that application relies solely on credentials automatically attached by the browser without verifying **the origin and intent to perform the action**, the forged request can mutate data with the user's privileges.

Suppose a user holds an active session on `https://portal.example.test`. Another page open in the same browser causes the browser to send a `POST` to `/account/preferences` on the portal. If the browser attaches the session cookie and the server lacks CSRF protection, the server may treat it as a legitimate user action.

CSRF ties directly into the **HTTP request-response** journey:

1. The server authenticates the user and returns a response with `Set-Cookie`.
2. The browser stores the cookie according to its scope and attributes.
3. On subsequent requests to a matching address, the browser may automatically add `Cookie` to headers.
4. The server inspects the cookie to associate the request with the logged-in session.
5. If a state-changing request is accepted without checking origin/CSRF tokens, **a valid cookie is mistaken for user consent**.

Within `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, this lesson connects URLs, methods, status codes, headers, bodies, protocol versions, and connections to cookie security: an HTTP request can be syntactically valid and session-authenticated, yet **invalid regarding action intent**.

After this lesson, you will be able to:

- Explain why browser auto-sent cookies create conditions for CSRF.
- Analyze the effects of `SameSite`, `Secure`, `HttpOnly`, `Domain`, and `Path`.
- Distinguish **same-origin**, **same-site**, and **cross-site**; understand why CORS is not a complete CSRF defense.
- Design protections using CSRF tokens, `Origin`/`Referer` validation, Fetch Metadata, and method-accurate API contracts.
- Inspect requests/responses, spot risks, and test in isolated environments.

## 2. Cookies Are Credentials Automatically Attached by Browsers

HTTP at the protocol level does not natively retain login sessions. Applications commonly maintain sessions with cookies. A post-login response may contain:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0
```

The browser stores the cookie. When accessing a resource matching cookie rules, the browser automatically adds:

```http
GET /dashboard HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
Accept: text/html
```

The application uses the session ID to look up the active session, user, and permissions. **The `Cookie` header shows the browser sent credentials**, yet by itself it never proves who caused the browser to trigger the action.

The difference between the two checks:

- **Authentication:** which session or identity does the request belong to?
- **CSRF defense:** did the request originate from an interactive flow permitted by application policy?

An endpoint can pass authentication and business authorization and still suffer CSRF if it lacks controls on auto-credentialed requests.

### Cookie Attributes and Practical Effects

| Attribute | Main Meaning | Relation to CSRF |
| --- | --- | --- |
| `Secure` | Sends cookie only over secure connections per browser rules, usually HTTPS. | Protects cookie in transit; does not prove user intent. |
| `HttpOnly` | Prevents client JavaScript from reading cookie via `document.cookie`. | Limits certain ways of stealing cookies; browser still auto-sends cookies, so **does not stop CSRF**. |
| `SameSite=Strict` | Sends cookie only in same-site contexts per browser rules. | Strongly reduces attaching cookies on cross-site requests; may disrupt legitimate navigation flows. |
| `SameSite=Lax` | Sends in same-site contexts and certain top-level cross-site safe-method navigations. | Mitigates cross-site form POST CSRF, yet **insufficient** if GET mutates state. |
| `SameSite=None` | Permits cookies in cross-site contexts when allowed by browser; requires `Secure` in modern browsers. | Requires explicit CSRF protection if used for auth cookies. |
| `Domain` | Domain scope receiving the cookie; omitting `Domain` yields host-only cookies. | Broad subdomain cookies expand trust scope and risk exposure from untrusted subdomains. |
| `Path` | Restricts target paths receiving the cookie. | Narrows sending scope, **not a reliable security boundary between apps**. |
| `Max-Age` / `Expires` | Lifetime duration. | Limits validity window, does not verify intent per action. |

The `__Host-` prefix enforces `Secure`, `Path=/`, and **no `Domain`** in supporting browsers, reducing scope misconfigurations. Prefixes do not add CSRF checks automatically. Note that `HttpOnly` is independent of `SameSite`: a cookie unreadable by JavaScript is still attached by browsers whenever sending conditions match.

## 3. CSRF Flow via an HTML Form

Suppose test app `portal.example.test` exposes a preference-update endpoint:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: __Host-session=opaque-session-id

theme=dark
```

The endpoint updates preferences based on the session cookie. Another site `other.example.test` could host an **illustrative form in a test environment**:

```html
<form action="https://portal.example.test/account/preferences" method="post">
  <input type="hidden" name="theme" value="dark">
  <button type="submit">View form submit example</button>
</form>
```

When the user triggers the form, the browser can dispatch a request to the portal. The external page does not need to know the cookie value; the browser decides whether to attach cookies per `Domain`/`Path`/`Secure`/`SameSite` and privacy policies.

If the session cookie has `SameSite=None; Secure` and the browser allows cookies in that context, the request reaches the server with a valid session cookie. Lacking CSRF tokens or origin validation, the user's preferences get changed.

```text
User logged into portal.example.test
    │
    │ browser holds session cookie
    ▼
User opens page on another site
    │
    │ external page submits form POST to portal.example.test
    ▼
Browser decides whether to attach Cookie per cookie policy
    │
    │ POST /account/preferences
    │ Cookie: __Host-session=...
    ▼
Portal: validates session is valid
    │
    ├─ Has CSRF defense → rejects invalid origin/token
    │
    └─ No CSRF defense → may mutate data despite lacking user intent
```

**Important caveat:** not every cross-site request sends cookies. `SameSite`, `fetch` options, cookie jars, and third-party cookie blocks may prevent attachment. The example describes **a scenario where the cookie is actually sent**, not mandatory behavior in every browser.

### Why Doesn't the External Page Need to Read the Response?

The Same-Origin Policy (SOP) restricts JavaScript on one origin from reading responses from another origin. Yet HTML forms or certain web elements can still **initiate requests** to another origin. If the request mutates server state, the side effect happens **before** reading the response even matters.

A successful CSRF might simply return `303 See Other` or `403` without the external page ever reading the body. CORS/SOP and CSRF protect different boundaries.

## 4. Distinguishing Origin, Site, and Where Cookies Are Sent

### How Is Origin Defined?

A URL's origin is typically the tuple:

```text
scheme + hostname + port
```

Examples:

| URL A | URL B | Same-Origin? | Notes |
| --- | --- | --- | --- |
| `https://app.example.test/a` | `https://app.example.test/b` | Yes | Same scheme, host, and default port. |
| `https://app.example.test` | `http://app.example.test` | No | Different scheme. |
| `https://app.example.test` | `https://api.example.test` | No | Different hostname. |
| `https://app.example.test:443` | `https://app.example.test:8443` | No | Different port. |

### Same-Site Is a Different Concept

Cookie `SameSite` evaluates **site**, which in modern browsers typically relies on **scheme plus registrable domain** (schemeful same-site), not identical host and port. For instance, `https://app.example.test` and `https://api.example.test` can be **same-site yet cross-origin** under registrable domain `example.test`.

This creates a vital limit: a compromised or untrusted subdomain can still issue **same-site** requests to another application. Hence setting `SameSite=Lax`/`Strict` alone is insufficient when an organization hosts untrusted subdomains.

Mental model:

```text
Same-origin:
  same scheme + hostname + port

Same-site:
  same scheme + registrable domain
  (may differ in subdomain or port)

Cross-site:
  different site as evaluated by the browser
```

### Do Not Confuse with Cookie `Domain`

A host-only cookie for `portal.example.test` is not sent to `other.example.test`. Yet the external page **does not need to receive the cookie** to trigger a request to `portal.example.test`; the browser sends the cookie to **target portal**. That is why CSRF differs from cookie theft.

## 5. How Does `SameSite` Help Defend Against CSRF?

### `SameSite=Strict`

Restricts attaching cookies on cross-site initiated requests, even when users click links from external sites to the app. May cause friction for flows arriving from emails, search engines, partner portals, or cross-site auth if the app expects cookies on that very first request.

### `SameSite=Lax`

Fits many web sessions by typically permitting cookies on **top-level navigations using safe methods**, notably GET, while restricting cross-site form POSTs. However:

- If the app allows **GET to mutate state**, a top-level link from an external site can still trigger the mutation with cookies.
- Some browsers apply specific defaults for cookies **without explicit SameSite**, including a grace window for certain newly created top-level POSTs. Always declare `SameSite` explicitly and test target browsers.
- Same-site **does not mean same-origin**; sibling subdomains can pose distinct risks.

### `SameSite=None`

Intended for scenarios genuinely needing cookies cross-site, such as embedded components or integrations. Requires `Secure` in modern browsers. Browser third-party cookie restrictions may still block sending them. For state-changing endpoints, use **CSRF tokens and origin checks**—never rely on a browser's current third-party cookie blocking as primary defense.

### Illustrative Decision Table

| Request Context | Strict | Explicit Lax | None + Secure |
| --- | --- | --- | --- |
| Same-site navigation/request | Usually sent if other cookie rules match | Usually sent | Usually sent |
| Cross-site top-level link click to GET | Not sent on initial cross-site request | Usually sent | May be sent |
| Cross-site top-level form POST | Not sent | Usually not sent | May be sent |
| Cross-site request in iframe/subresource | Not sent | Not sent | May be sent, subject to browser cookie restrictions |

Simplified table for mental modeling. Browsers, cookie policies, redirect chains, navigation contexts, and implementation versions vary. Base security conclusions on **actual requests sent by browsers** and application configuration.

## 6. HTTP Methods, Bodies, and Confusion Over Safe Operations

Per HTTP semantics, methods like `GET` and `HEAD` are **safe**: callers do not request intentional state mutations on the server. `POST`, `PUT`, `PATCH`, and `DELETE` normally carry data mutations and require origin/CSRF controls when authenticated via auto-sent credentials.

### Anti-Pattern: State-Changing GET

```http
GET /account/notifications/disable HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
```

If this GET disables notifications, an external page can trigger it via navigation or embedded resources; `SameSite=Lax` cookies may accompany top-level navigations. Beyond CSRF, side-effecting GETs break crawlers, prefetching, caching, and retries.

**Right approach:** use a method reflecting the operation, e.g., `POST /account/notifications/disable`, and verify CSRF tokens or origin policies before mutating data.

### Anti-Pattern: Checking Only Content-Type to Assume "AJAX Safety"

An HTML form can submit `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`. Browsers can send these without CORS preflight checks required for custom headers. If the server accepts overly broad content types or parses bodies inconsistently, claiming "the endpoint mostly takes JSON" does not prove safety.

For cookie-authenticated JSON APIs, enforce strict `Content-Type` per API contract and still apply CSRF defenses. Never treat preflight/CORS alone as proof of user intent.

### Redirect After POST

A valid response can be:

```http
HTTP/1.1 303 See Other
Location: /account/preferences
Cache-Control: no-store
Content-Length: 0
```

`303` implements Post/Redirect/Get. However, **the redirect happens after the POST request**, so it never replaces CSRF verification **prior to writing changes**.

## 7. Why Aren't CORS and Same-Origin Policy Enough Against CSRF?

CORS governs whether JavaScript on one origin can **read responses** or issue certain complex cross-origin requests per server policy. Traditional cross-origin HTML forms can still send requests with permitted methods and content types without CORS preflights.

Comparison:

| Mechanism | Question Solved | Limits Regarding CSRF |
| --- | --- | --- |
| Same-Origin Policy | Can origin A scripts access origin B data/DOM? | Does not block all ways browsers initiate requests to origin B. |
| CORS | Does server B let origin A scripts read responses and send certain requests? | Does not stop simple requests from being sent; does not verify user intent. |
| SameSite cookies | Are cookies sent in same-site/cross-site contexts? | Shrinks surface, yet doesn't protect all flows—especially same-site cross-origin or GET side effects. |
| CSRF tokens | Does the mutating request carry proof of a server-authorized flow? | Requires proper generation, storage, and anti-replay/injection per threat model. |
| Origin/Referer validation | Did the request arrive from a policy-allowed source? | Headers may be absent in some clients/contexts; need explicit missing-header policy. |
| Fetch Metadata | Does the browser report same-origin/same-site/cross-site initiation? | Helps block untrusted requests, yet depends on browser support and doesn't guard against same-site subdomains. |

### Key Note on `fetch`

A JavaScript `fetch` to **another origin** defaults to `credentials: "same-origin"`, omitting target-origin cookies; `credentials: "include"` requests credentials while still obeying SameSite and cookie policies. Navigational HTML forms follow cookie rules directly. Therefore **never lump all cross-origin requests together**.

Additionally, requests carrying custom headers like `X-CSRF-Token` typically trigger CORS preflights in cross-origin Fetch/XHR. This adds a barrier, yet helps only when the server actually **validates the token value**, CORS isn't overly permissive, and other endpoints don't bypass the policy.

## 8. Primary Defense Layer: CSRF Tokens

The idea is for the server to generate an unpredictable value bound to the session or security context; when performing mutating actions, the client must return the token in a place an external page cannot easily read/populate under same-origin rules. The server **verifies the token before mutating state**.

### 8.1. Synchronizer Token Pattern

When sessions live server-side:

1. Server generates a high-entropy random token bound to the session.
2. Server embeds the token in authorized HTML forms or same-origin bootstrap endpoints.
3. Subsequent form/request sends the token in the body or a custom header.
4. Server compares the token against the session and rejects if missing/wrong/expired.

Example rendering a form from the real app:

```html
<form action="/account/preferences" method="post">
  <input name="theme" value="dark">
  <input type="hidden" name="_csrf" value="random-token-bound-to-session">
  <button type="submit">Save changes</button>
</form>
```

Subsequent request:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://portal.example.test
Cookie: __Host-session=opaque-session-id
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=random-token-bound-to-session
```

In the application, the server looks up the expected token for the session in `Cookie`, compares securely, and **never** accepts any arbitrary non-empty value. Tokens above are placeholders; production must generate from a CSPRNG with sufficient length.

### 8.2. Double-Submit Cookie

In stateless architectures or when avoiding per-session server token storage, one approach sends a token via cookie and requires the client to submit **the same token** via body or custom header. Yet naive comparison can fail if another party can set/inject matching cookies.

The recommended variant is **signed double-submit cookie**: the token contains a nonce and an HMAC signature created with a server secret, **bound to the session or server-verified authentication context**. The server verifies signature, session binding, and validity before processing.

```text
server_secret + session_binding + random_nonce
       |
       v
HMAC → signed_csrf_token
       |
       +--> CSRF cookie / bootstrap data
       +--> field or header in state-changing request
       |
       v
Server verifies signature + matching session + value match
```

If JavaScript needs to read the CSRF cookie to send in a header, **that** cookie cannot be `HttpOnly`; the session cookie should remain `HttpOnly`. Guard CSRF cookies against subdomain injection using narrow scopes and cookie prefixes. Never expose the HMAC secret to clients. Never share one global token across all users.

### 8.3. Token Placement and Lifecycle

- Place tokens in **request bodies** or custom headers for state-changing actions; avoid URLs/queries since URLs leak via browser history, logs, links, or `Referer`.
- Never log tokens into access logs, analytics, or exception messages.
- Choose per-session vs. per-request tokens per security and UX needs; per-request tokens can break back buttons or multiple tabs unless designed carefully.
- Regenerate/rebind tokens when auth state changes per policy, e.g., on login/session rotation.
- On missing or invalid tokens, return an error and **execute zero side effects**.

CSRF tokens do not replace business authorization. A valid user with a valid token still must not access another user's resources.

## 9. Checking Origin, Referer, and Fetch Metadata

Tokens are usually the main layer for session-cookie web apps. Browser-supplied headers can strengthen the decision.

### `Origin`

For many state-changing requests, browsers send `Origin`:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://portal.example.test
Cookie: __Host-session=opaque-session-id
```

The server should compare origin by **scheme + host + port** against an approved origin list. Never accept checks like `origin.endsWith("example.test")`; substring suffixes do not prove the right origin.

Behind a reverse proxy, derive the target origin from **trusted config** or properly sanitized proxy headers, never external caller-set `Host`/`X-Forwarded-Host`. Some requests may omit `Origin` or send `null`, so define an explicit missing-header policy (generally rejecting sensitive actions when origin cannot be verified).

### `Referer`

When `Origin` is absent, apps may consider checking `Referer` from trusted origins per policy. Yet `Referer` can be stripped by `Referrer-Policy`, privacy extensions, or browser contexts. When checking it, parse the URL and compare **exact origin**, never naive string checks. Do not force users to enable full-URL Referer emission just to pass CSRF checks.

### Fetch Metadata

Modern browsers can send fields:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
```

Servers can enforce: for mutating methods, reject `Sec-Fetch-Site: cross-site` unless covered by a designed business exception, and still verify CSRF tokens. For `same-site`, evaluate subdomain trust. For clients omitting Fetch Metadata, fall back to tokens and `Origin`/`Referer`; never allow by default merely because the header is missing.

**Crucial limit:** these headers are trustworthy in standard browser models, yet non-browser clients can forge them. They do not replace API authentication or authorization.

## 10. CSRF Scenarios Beyond Data-Mutating Forms

### Logout via GET

A `GET /logout` endpoint that alters session state (destroying sessions, toggling state) can be triggered by top-level navigation with `SameSite=Lax` cookies. Use an appropriate state-changing method and CSRF defense when warranted by the threat model.

### Login CSRF

A login request triggered from another source can establish a session for **an unintended account** in the user's browser, even without a prior logged-in session. This causes session confusion or binds activity to the wrong account. Protect login flows per framework and auth architecture; assuming "not logged in yet means no CSRF" is insufficient.

### OAuth/OIDC Callbacks

In flows bouncing through an authorization server, `state` binds the response to the client-initiated request, mitigating login CSRF and session mix-ups. For authorization code flows, `PKCE` protects code exchange under applicable conditions. Still, `state` does not replace CSRF tokens for the app's own business forms.

### SPAs or APIs Authenticated with Cookies

An SPA calling `fetch` with session cookies still needs protection on POST/PUT/PATCH/DELETE APIs. Lacking HTML forms does not eliminate CSRF: if endpoints accept simple requests or have loose CORS, external origins can impact state. Backends should enforce tokens and origin checks as part of the API contract.

### Bearer-Token-Only APIs

If an API **strictly** accepts `Authorization: Bearer ...` attached explicitly by app code and browsers never auto-attach it on cross-site requests, cookie-based CSRF is generally less applicable. However, if that same API also accepts session cookies, automatic HTTP auth, client certificates, or any auto-sent credential, re-evaluate. XSS and token theft are separate risks, never to be conflated with CSRF.

## 11. Defense Across Each Layer of HTTP Request-Response

| Layer | What to Control | Practical Example |
| --- | --- | --- |
| URL/route | Classify side-effecting endpoints clearly; never mutate data via GET | `GET /settings` reads only; `POST /settings` writes |
| Method/body | Validate method, Content-Type, schema, limits, and CSRF token | Reject forms or JSON violating contract |
| Cookie | Session cookies minimum `Secure`, `HttpOnly`, appropriate `SameSite`, narrow scope | `__Host-session` without `Domain` |
| Request source | Check token, Origin; leverage Fetch Metadata | Reject invalid tokens before writing |
| Authn/authz | Verify session and resource permissions | Valid token still cannot edit another's data |
| Response | Clear errors without leaking tokens; avoid caching sensitive pages | `403 Forbidden`, `Cache-Control: no-store` |
| Redirect | Never treat `303`/`302` as security proof | Redirect only after action is verified |
| Operations | Log protection decisions, proxy config, and error metrics | Trace ID, route, deny reason; never log secrets |

### Processing Order to Apply

```text
Receive request
    |
    v
Validate route + method + input
    |
    v
Restore session / authenticate user
    |
    v
Verify CSRF token and/or origin policy
    |
    v
Check business authorization
    |
    v
Apply data mutation
    |
    v
Return appropriate response (200/204/303...)
```

Frameworks may order middleware differently in practice. The inviolable rule is that **all required checks must finish before any side effect occurs**. Never mutate data first and check CSRF tokens or return errors afterward.

### Pseudocode for a Session-Cookie Endpoint

```text
handle_update_preferences(request):
    require_method(POST)
    require_supported_content_type(request)
    body = parse_and_validate_body(request)

    session = authenticate_cookie_session(request.cookies)
    if session is missing:
        reject(401, "authentication required")

    require_allowed_request_origin(request)
    require_valid_csrf_token(
        request.body["_csrf"] or request.header["X-CSRF-Token"],
        session
    )

    authorize(session.user, "update_preferences", session.user)
    save_preferences(session.user, body)

    return response(
        status=303,
        Location="/account/preferences",
        Cache-Control="no-store"
    )
```

This is a mental model. In production, use your framework's standard CSRF mechanism or maintained libraries handling CSPRNG/HMAC tokens and safe session binding, supporting relevant client types per policy. Never write cookie, URL, or auth token parsers from pseudocode.

## 12. Complete Examples: Rejected vs. Valid Requests

### 12.1. Request Missing a CSRF Token

In the lab, the server receives:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://other.example.test
Cookie: __Host-session=opaque-session-id
Content-Type: application/x-www-form-urlencoded

theme=dark
```

The server authenticates the cookie, sees the token is missing and origin violates policy, and returns:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","detail":"Request rejected"}
```

Crucial: **do not update preferences** before responding. Returning `403` is common; frameworks may follow other conventions. Never expose expected tokens, session details, or private data in error bodies.

### 12.2. Valid Same-Origin Request with Token

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://portal.example.test
Cookie: __Host-session=opaque-session-id
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=valid-session-bound-token
```

After authenticating the user, validating the token, and checking permissions, the server returns:

```http
HTTP/1.1 303 See Other
Location: /account/preferences
Cache-Control: no-store
Content-Length: 0
```

The browser issues `GET /account/preferences` next. `303` here is a UX choice after a successful POST, not a CSRF control. If an API client expects JSON, the endpoint may return `200 OK` or `204 No Content` instead of redirecting.

## 13. Specifics When Working with Java Applications

In the Java ecosystem, CSRF protection typically lives in security filters or HTTP frameworks, since requests traverse controllers, servlet filters, reverse proxies, and auth middleware.

When reviewing a session-cookie Java app:

1. Identify **which component actually restores the session** from `Cookie` and binds the principal to the request.
2. Check whether the CSRF filter is enabled across all state-changing routes; audit `ignore`/exclude rules carefully.
3. Verify how tokens are generated, delivered, and validated across HTML forms or SPAs.
4. Verify API routes called by `fetch` share the policy rather than being exempted just for having `/api` paths.
5. Audit CORS and reverse proxies: is the trusted origin derived from configured scheme/host or spoofable via `X-Forwarded-*`?
6. Test login/logout, password/email changes, preference updates, financial operations, and admin endpoints.
7. Disable CSRF on an endpoint group only with clear proof that **that group never uses browser auto-sent credentials** and uses another auth mechanism instead.

### Example: Supplying Tokens to Same-Origin JavaScript

If an SPA uses session cookies and mutating requests, the server can expose a session-bound token via a **same-origin** HTML/bootstrap endpoint:

```html
<meta name="csrf-token" content="server-generated-session-bound-token">
```

Application JavaScript sends:

```js
const token = document.querySelector('meta[name="csrf-token"]').content;

await fetch('/api/preferences', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': token
  },
  body: JSON.stringify({ theme: 'dark' })
});
```

The backend must validate the token; JavaScript setting the header **does not make the token valid on its own**. Never put tokens in publicly cached pages, and prevent XSS because injected same-origin scripts can read the token. If an SPA calls cross-origin cookie-based APIs, design specifically for cookie/CORS/Origin rules; the snippet above targets **same-origin**.

## 14. CSRF Is Not XSS, CORS, or Clickjacking

| Issue | Core Mechanism | Central Defense |
| --- | --- | --- |
| **CSRF** | Browser emits auto-credentialed request unintentionally | Tokens, Origin/Fetch Metadata, SameSite, proper methods |
| **XSS** | Untrusted JavaScript runs in the app's origin | Output encoding/escaping, proper sanitizers, CSP, avoiding dangerous sinks |
| **CORS misconfig** | External origins gain permission to read data or issue disallowed requests | Precise CORS policy; never expose credentials to arbitrary origins |
| **Clickjacking** | External page overlays UI to trick users into unintended clicks | CSP `frame-ancestors`, `X-Frame-Options` where appropriate |
| **Session fixation/hijacking** | Controlling or stealing session identifiers | Session rotation, scoping, and credential protection |

**XSS can defeat CSRF tokens**: scripts running inside the legitimate origin can read tokens from the DOM or call endpoints acting as the user. Both layers must be protected; you cannot conclude "having CSRF tokens makes XSS harmless."

Nor does CSRF require reading responses. An external page might never read `200 OK` from the portal, yet if the portal mutated data from the forged request, the incident still happened.

## 15. Regression Testing in an Authorized Environment

Set up two independent test origins, e.g., `https://portal.example.test` and `https://other.example.test`. Use real browser tests or browser automation alongside lab server logs to confirm **actual outgoing requests**, since `curl` with manually set `Cookie` headers does not fully simulate browser SameSite/third-party-cookie policies.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Valid same-origin POST with token | Valid session, right token, sufficient permissions | Mutation succeeds |
| POST with cookie but missing token | Browser holds session, form omits token | Rejected, zero side effects |
| POST with another session's token | Session A, token from Session B | Rejected |
| POST with wrong/fake token | Valid cookie, arbitrary token | Rejected |
| Cross-site POST via HTML form | Test page submits form to portal | Zero side effects; verify whether browser sent cookie |
| State-changing GET | Click top-level link from external site | No state-changing side effects exist via GET |
| Cookie SameSite Lax/Strict/None | Change cookie attribute in lab | Browser attaches cookie per expected policy |
| Credentialed cross-origin Fetch | `fetch` from another origin with credentials | CORS matches policy; API still checks CSRF |
| Same-site different subdomain | Same-site subdomain calls different app origin | Server still protects actions via token/Origin policy |
| Missing or `null` Origin/Referer | Test-supported client/context | Clear fallback policy; never allow by default |
| Cross-site Fetch Metadata | Browser sends `Sec-Fetch-Site: cross-site` | Blocks unsafe action per policy |
| Login CSRF | Login request initiated from another origin in lab | No unintended session created |
| Logout and password change | Sensitive endpoints | CSRF checks active, not accidentally excluded |
| Proxy configuration | Alter `Host`/`X-Forwarded-Host` in lab | Server never trusts spoofed origins |
| CSRF token in URL/logs | Check history, URLs, proxy logs | Never logged/passed in queries or logs |
| Redirect after POST | Server returns 303 on accepted POST | Redirects only after CSRF and authz pass |

### Analyzing Test Failures

If the browser didn't send the cookie on a cross-site POST, that may be `SameSite=Lax` working—yet **does not prove** the backend validates CSRF tokens; write a dedicated test where the browser sends cookies under permitted conditions or simulating the exact input path, verifying the server rejects bad tokens.

If the backend returns `403` yet already wrote to the DB prior to returning the error, the test still fails security. Verify both **before/after data state** and decision logs.

If a route was excluded from the CSRF filter because "the API has no forms," test whether it accepts session cookies. If it does, reconsider that exemption.

## 16. Incident Observability and What to Log

To investigate CSRF or audit policies, logs should capture **request-level** context without credential values:

```text
trace=req-1001 method=POST route=/account/preferences
auth=session user_ref=user-42
origin=https://portal.example.test fetch_site=same-origin
csrf=PASS authorization=PASS result=303 mutation=COMMITTED

trace=req-1002 method=POST route=/account/preferences
auth=session user_ref=user-42
origin=https://other.example.test fetch_site=cross-site
csrf=MISSING authorization=NOT_RUN result=403 mutation=NOT_APPLIED
```

Track: CSRF rejection rates by route, request origin, method, origin mismatches, token errors post-session-rotation, redirect/login/logout cases, and shifts after rolling out SameSite cookies. Never log session IDs, CSRF tokens, `Authorization`, sensitive request bodies, or full URLs containing secrets.

When seeing spikes in `403`, first distinguish:

- **CSRF rejection** from missing/wrong tokens or invalid request sources.
- **Authorization rejection** from missing user permissions.
- **Authentication rejection** from expired sessions or unsent cookies.
- **Transport/cookie policy issues** from HTTP/HTTPS, CORS, SameSite, or third-party-cookie blocks stopping cookies.
- **Cache issues** from HTML containing tokens mis-cached across users or sessions.

Return appropriate HTTP error codes and concise messages to clients, keeping sensitive details in internal logs only. For HTML/JSON carrying tokens, set cache headers preventing one session's token from being served to another.

## 17. Case Study Exercises

### A. Does an HttpOnly Cookie Prevent CSRF?

The session cookie is marked `HttpOnly`; JavaScript on an external site cannot read it. A form on an external site still POSTs to the application.

**Answer:** `HttpOnly` does not stop browsers from automatically attaching cookies when sending rules match. If the state-changing request lacks tokens/origin checks, CSRF risk remains.

### B. SameSite=Lax Cookie Yet GET Deletes Data

API `GET /items/delete?id=42` deletes items and authenticates solely via session cookie. User clicks a link from an external site in the main tab.

**Answer:** Top-level cross-site GET navigations can carry `Lax` cookies. The API violates safe-method semantics and is vulnerable to CSRF. Move the operation to an appropriate method and require tokens and authorization.

### C. External Page Cannot Read Response Due to CORS

A tester sees a browser CORS error after a form/Fetch sends a cross-origin request and concludes the request could not mutate data.

**Answer:** A CORS error blocking response reads does not prove the request never reached the server. Check network logs, access logs, and data state. Servers must validate CSRF before side effects.

### D. SPA Sends Authorization Header, Uses No Cookies

An API accepts only bearer tokens explicitly added to headers by same-origin code. The server does not accept session cookies or auto-sent credentials.

**Answer:** Cookie-based CSRF is generally not the main risk on this route, though you must prove every auth path behaves this way; continue protecting tokens from XSS, CORS bugs, and credential leaks. Never disable CSRF globally for other cookie-authenticated routes.

### E. Calling One Subdomain from Another Same-Site Subdomain

`https://news.example.test` can send requests to `https://portal.example.test`. Portal's session cookie is `SameSite=Strict`.

**Answer:** Two URLs can be same-site even when cross-origin. `SameSite=Strict` will not necessarily block the request; enforce token and trusted-origin checks, especially when other subdomains carry lower trust.

### F. POST Has a Valid CSRF Token Yet User Lacks Permission

User is logged in and sends a valid token to update another account's info.

**Answer:** CSRF tokens verify legitimate request origin/flow, **not additional privileges**. Resource-level authorization must reject the unauthorized action.

## 18. System Implementation Checklist

Before shipping any session-cookie state-changing endpoint, verify:

1. Endpoints use proper methods; GET/HEAD never intentionally mutate state.
2. Session cookies set `Secure`, `HttpOnly`, appropriate `SameSite`, and minimal `Domain`/`Path` scope.
3. CSRF tokens have high entropy, bind to sessions or are safely signed; server enforces validation prior to writes.
4. `Origin`/`Referer` and Fetch Metadata serve as layered checks with clear missing-header policies.
5. CORS never grants read/credential access to untrusted origins; APIs never mistake CORS for CSRF checks.
6. Every web/SPA/API route using cookies falls under CSRF policy, including login/logout where required by threat model.
7. Authorization executes independently of CSRF tokens.
8. Redirects, caching, and bootstrap pages never leak tokens or issue cross-session tokens.
9. Tests run in real browsers to verify SameSite cookies and against backends to confirm rejection prior to side effects.
10. Logs distinguish CSRF rejects, unsent cookies, missing permissions, and expired sessions without recording secret values.

## 19. Takeaways and Normative References

**Cookies are browser-managed credentials that may be sent automatically on matching requests.** While useful for maintaining HTTP sessions, they create the CSRF boundary: **session authentication does not equal user intent to execute an action**.

For practical defense, combine **method-accurate semantics**, **session-bound CSRF tokens**, **`Origin`/Fetch Metadata checks**, **`SameSite` cookies**, **authorization**, and testing on target browsers. Never rely on one cookie attribute or a CORS error to claim an endpoint is safe.

Further reading:

- **RFC 9110 — HTTP Semantics:** safe methods, request/response semantics, and status codes.
- **RFC 6265 — HTTP State Management Mechanism** and **RFC6265bis drafts:** cookies, scoping, and `SameSite`.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** synchronizer token, signed double-submit, `Origin`/`Referer`, and Fetch Metadata patterns.
- **MDN — SameSite cookies, Fetch API, CORS, and Fetch Metadata:** browser behaviors, credential options, and same/cross-origin limits.
- **OWASP Session Management Cheat Sheet:** session lifecycles, cookie attributes, rotation, and credential protection.
