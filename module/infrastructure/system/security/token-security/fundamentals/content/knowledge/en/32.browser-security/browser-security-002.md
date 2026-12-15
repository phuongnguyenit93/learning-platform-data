# Authorization Header and XSS

## 1. The Problem: Tokens Are in Headers, Yet JavaScript Can Still Be Compromised

An order-management application uses OAuth 2.0 Authorization Code + PKCE. After signing in, the frontend sends requests:

```http
GET /v1/orders HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

The development team thinks: "The access token is in the `Authorization` header, not in the URL, so XSS cannot steal it." That assumption is **incorrect**. If the page's JavaScript retrieves the token from `localStorage`, `sessionStorage`, an in-memory variable, or a token-returning API, malicious code executing **within the same origin** can access the token or abuse API calls depending on the architecture.

Even in the **Backend for Frontend (BFF)** model—where access tokens live **strictly on the backend** and the browser sends an `HttpOnly` cookie—XSS can still use the active browser session to call permitted endpoints and read responses accessible to same-origin scripts. A BFF significantly reduces the surface for **stealing raw OAuth tokens via JavaScript**, yet **never makes an XSS-vulnerable application safe**.

### 1.1. Two Scenarios to Distinguish

**Scenario A — SPA Directly Holds the Access Token:**

```text
Browser SPA
   | JavaScript reads access token from memory/storage
   | fetch(..., Authorization: Bearer <AT>)
   v
Resource Server

If XSS runs in origin:
   can steal token if token is reachable,
   or call APIs with the token via running code.
```

**Scenario B — BFF Holds the Access Token Server-Side:**

```text
Browser
   | Cookie: __Host-session=<opaque_session_id> (HttpOnly)
   v
BFF
   | Authorization: Bearer <AT> (held server-side only)
   v
Resource Server

If XSS runs in origin:
   normally cannot read raw HttpOnly cookie via document.cookie,
   yet can still send requests using the cookie and abuse
   APIs permitted to the current session.
```

> **Core principle:** Placing an access token in the `Authorization` header protects how the **credential is presented**, not against malicious JavaScript running inside the origin. Combine **XSS prevention, token-storage architecture, scope/audience limits, token lifecycles, server-side authorization, and monitoring**.

The lesson **"Authorization header and XSS"** belongs to the **Browser security** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. Its scope covers trust models and security token lifecycles, JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, issuing and verifying claims/scopes/audiences, storage, revocation, and defenses against token theft and replay.

## 2. Learning Objectives

After studying this lesson, you can:

1. Explain how the **HTTP `Authorization` header** carries credentials and why it is not a "secret vault."
2. Distinguish **browser origin, JavaScript execution context, cookies, frontend storage, BFF token vaults**, and resource servers.
3. Describe the two XSS impacts: **token exfiltration** and **authenticated action abuse**.
4. Understand the risks of `localStorage`, `sessionStorage`, memory variables, Web Workers, and Service Workers for browser-side tokens.
5. Explain how **BFF + `HttpOnly` session cookies** reduce raw OAuth token leakage and the limits of that approach.
6. Distinguish **XSS, CSRF, CORS, Same-Origin Policy, and CSP**, without mistaking one control for another.
7. Write JavaScript `fetch` calls sending bearer tokens to intended targets in an SPA while preventing token delivery to untrusted origins.
8. Identify dangerous sinks like `innerHTML`, `insertAdjacentHTML`, and DOM-based XSS, and apply `textContent`, auto-escaping, and sanitization.
9. Design CSP, Trusted Types, third-party script controls, and code reviews defending against XSS at sensitive boundaries.
10. Evaluate token type/audience/scope, JWT/opaque tokens, refresh-token rotation, and DPoP under XSS threat models.
11. Design logout, revocation, and incident response after token or session abuse.
12. Build a test matrix spanning input handling, browser/network layers, OAuth/RS authorization, and logging.

## 3. Concept Map: Four Independent Defense Layers

| Layer | Security Question | Example Controls |
| --- | --- | --- |
| **Browser code integrity** | Is running JavaScript trustworthy and free of XSS? | Contextual escaping, safe DOM APIs, CSP, Trusted Types |
| **Credential confidentiality** | Can scripts read/copy raw tokens or session handles? | BFF token vault, `HttpOnly` cookies, restricted storage |
| **Token trust/usage** | Who issued the token, where is it used, and is it still valid? | `iss/aud/exp/type/scope`, signature/introspection, DPoP/mTLS, revocation |
| **Business authorization** | Is the caller permitted to perform this specific operation on this object? | Resource ACL/ABAC, tenant checks, step-up auth, limits, auditing |

Protecting one layer never replaces another. For example:

- A valid JWS signature **does not** stop XSS from reading a raw bearer token.
- JWE payload encryption **does not** stop an attacker from replaying the full bearer token.
- An `HttpOnly` cookie **does not** stop XSS from calling same-origin APIs.
- A strong CSP **does not** waive checking `aud`, `scope`, or order ownership.
- DPoP binding a token to a key **does not** stop malicious code running in the origin from asking to sign/send requests while holding key-invocation access.

### 3.1. Actors and Trust Boundaries

```mermaid
flowchart LR
    U["User"] --> B["Browser / Origin app.example.com"]
    B --> SPA["JavaScript SPA"]
    B --> COOKIE["HttpOnly session cookie"]
    SPA -->|"Authorization: Bearer AT"| RS["Orders Resource Server"]
    COOKIE --> BFF["Backend for Frontend"]
    BFF -->|"Authorization: Bearer AT"| RS
    SPA --> AS["OAuth Authorization Server"]
    BFF --> AS
    X["Untrusted input / compromised dependency"] -. "XSS entry" .-> SPA
```

This diagram shows **two alternative architectures**—do not infer a single browser runs an AT-holding SPA and an AT-holding BFF simultaneously. The AS issues tokens per the exact OAuth flow; callbacks, PKCE, client authentication, and token storage require dedicated design.

## 4. What Is the `Authorization` Header?

In HTTP, `Authorization` carries credentials for a request to a target under a defined authentication scheme. For OAuth 2.0 bearer tokens, standard usage is:

```http
Authorization: Bearer eyJhbGciOi...
```

The client presents the **access token** to the **exact intended resource server**. The resource server must validate the token before granting access.

A request may look like:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <AT_FOR_ORDERS_API>
Accept: application/json
```

### 4.1. The Header Does Not Encrypt the Token

- The `Authorization` header **does not encrypt** its value by itself.
- HTTPS/TLS protects requests in transit across properly authenticated and encrypted connections.
- Once TLS terminates at a gateway, tokens can exist in memory, internal requests, tracing, and logging.
- If the token is a JWS JWT, claims can normally be **Base64url decoded** without any key.
- If the token is a JWE, ciphertext hides the payload, yet **the whole token remains a replayable bearer credential**.
- If the token is opaque, the string reveals no claims directly, yet **is still a secret to protect**.

**Placement in a header does not alter a token's security properties.**

### 4.2. `Authorization` Is Not `Cookie`

| Property | `Authorization: Bearer` Set by JS | `Cookie: session=...` Managed by Browser |
| --- | --- | --- |
| Who adds it to requests? | Typically application/client code | Browser auto-sends per cookie scope and credentials mode |
| Can JS read raw credential? | Yes if JS-managed/accessible | `HttpOnly` prevents `document.cookie` from reading that cookie |
| XSS raw token theft risk | High if token is JS-reachable | Typically reduced with `HttpOnly`, yet does not stop session riding |
| Classic CSRF risk | Lower when JS must supply the bearer value explicitly; other conditions apply | Present, because cookies act as ambient credentials when browser-sent |
| How does CORS apply? | Cross-origin `Authorization` normally triggers preflight | Credentialed CORS and cookie policies follow separate rules |
| Must the server validate? | Always | Always |

Neither column means "headers are always better than cookies" or vice versa. **Script boundaries, token storage location, CSRF requirements, complexity, and server privileges** guide the choice.

### 4.3. What Does the Browser Send Automatically?

If an app runs:

```js
await fetch("/api/orders", { method: "GET" });
```

the browser may attach matching cookies per `fetch` credentials mode, cookie attributes, and site context. The browser **never automatically builds** an OAuth bearer `Authorization` header from an access token in `localStorage`. Application code must explicitly attach the bearer header, or a BFF attaches the access token backend-side when calling the RS.

This explains why **CSRF and XSS differ**: CSRF leverages credentials browsers attach automatically; XSS executes scripts inside the origin and can **explicitly set headers** or call APIs just like the app.

## 5. What Is XSS in the Context of Tokens?

**Cross-Site Scripting (XSS)** occurs when untrusted data is interpreted as executable script or HTML within a web application's context.

Common variants:

1. **Stored XSS:** a dangerous payload is persisted on the server (e.g., an order note or comment) and rendered to other users.
2. **Reflected XSS:** URL/request data is echoed back immediately in an HTML/JS context in an executable way.
3. **DOM-based XSS:** client-side JavaScript reads data from location/hash/postMessage/DOM and passes it into an executable sink.
4. **Supply-chain / client script compromise:** a third-party script or dependency is compromised, executing in the page context with equivalent token/session impact.

### 5.1. Sources and Sinks

```text
Untrusted source
  ├─ user profile displayName
  ├─ query string / location.hash
  ├─ API response containing user-generated content
  ├─ postMessage from other origin
  └─ external widget / third-party script
              |
              v
Dangerous sink
  ├─ element.innerHTML
  ├─ insertAdjacentHTML(...)
  ├─ document.write(...)
  ├─ eval / new Function
  ├─ unsafe script URL / event handler construction
  └─ HTML template escaping bypass
              |
              v
Unexpected JavaScript execution within app origin
```

**Not all untrusted data causes XSS**; the vulnerability occurs when data enters an executable context without proper handling.

### 5.2. Origin Governs Data Readability

The browser **Same-Origin Policy** defines an origin by **scheme, host, and port**. For example:

```text
https://app.example.com      -> origin A
https://api.example.com      -> origin B
https://app.example.com:8443 -> origin C
http://app.example.com       -> origin D
```

A malicious script executing **in origin A** is treated by the browser like app A's own code. It can read most DOM content, storage, and call same-origin APIs without tripping SOP; depending on token exposure, it can also use tokens to call cross-origin APIs permitting the app origin.

**CORS never protects against XSS executing inside a trusted origin.**

### 5.3. Impact on Security Tokens

Conceptual scenario:

```mermaid
sequenceDiagram
    actor Attacker as Attacker
    participant Input as Input surface
    participant SPA as Browser SPA
    participant Store as Token state
    participant RS as Resource Server

    Attacker->>Input: Submits unescaped content
    Input-->>SPA: Page renders content via unsafe sink
    SPA->>SPA: Malicious code executes in origin
    SPA->>Store: Reads or uses AT if reachable
    SPA->>RS: Makes API calls under current session
    Note over SPA,RS: Exfiltration capability depends on CSP, code, and browser permissions
```

If attackers capture a **raw bearer token**, they can try using it **outside the browser** until expiration or revocation, subject to audience, sender binding, and other controls. Even if they cannot extract the raw token, the script can still **abuse the live session directly** to read data or trigger actions while executing.

## 6. Two XSS Attack Paths: Token Theft and Session Abuse

### 6.1. Token Exfiltration

Common conditions:

- Tokens reside in `localStorage`/`sessionStorage`/IndexedDB.
- Tokens sit in JS variables/global stores that malicious code can read or interact with.
- The app exposes an endpoint returning access tokens to the browser.
- Tokens appear in the DOM, error messages, console, or client-side telemetry.
- Malicious code intercepts or monkey-patches app APIs to observe `fetch`/headers or grab tokens during use.

Once holding a raw bearer AT, attackers can use it from their own infrastructure while active unless the RS demands sender proof.

### 6.2. Authenticated Action Abuse

Even when tokens stay strictly inside a BFF:

```text
XSS script in app.example.com
  -> fetch("/api/orders/42", { credentials: "same-origin" })
  -> browser includes HttpOnly session cookie
  -> BFF authenticates session and calls RS with server-held AT
  -> response becomes readable to same-origin script
```

The `HttpOnly` cookie still works properly: the script **cannot read the cookie value** via `document.cookie`. Yet it cannot stop the script from **sending requests using the cookie** or reading authorized responses.

This yields a crucial rule:

> **`HttpOnly` reduces credential theft; it does not eliminate XSS-driven operations.**

Prevent XSS at the source, constrain endpoint side effects, keep CSRF defenses on cookie routes, enforce per-object authorization, apply step-up checks where suitable, and monitor activity.

### 6.3. "Cannot Exfiltrate Token" Does Not Mean Safe

A strict `connect-src` CSP policy can hinder scripts from sending data to some attacker endpoints, yet:

- Scripts can still **call internal APIs** permitted for the origin.
- Scripts can manipulate the UI, corrupt data, or drive workflow abuse.
- Browsers offer numerous data-egress vectors requiring threat modeling (navigations, forms, resource loads, external integrations).
- Any compromised trusted or third-party script inherits broad privileges.

CSP is **defense in depth**, never a substitute for safe rendering or backend authorization.

## 7. Browser Token Storage: What Can XSS Reach?

No storage location inside a browser SPA gives **absolute protection against malicious scripts executing in the exact origin**. Every option carries trade-offs.

| Storage / Holding Location | Advantages | What XSS Can Still Do |
| --- | --- | --- |
| `localStorage` | Easy to use, persists across browser reloads | Same-origin JS can read directly, copy AT/RT |
| `sessionStorage` | Scoped to tab/window context; clears when tab session ends under normal rules | Readable by JS in same context; no XSS defense |
| In-memory / module / closure variable | Not persisted by default across reloads; lowers at-rest exposure | XSS can hijack flows, call APIs, monkey-patch, or interact with modules if reachable |
| IndexedDB | Flexible capacity/structure | Accessible to same-origin JS via APIs; no built-in XSS barrier |
| Web Worker | Can isolate some state from direct main-thread globals | XSS can message the worker like the app, abusing signing/API capabilities per design |
| Service Worker | Can broker requests within origin/scope | Not inherently a secret vault; carries registration/lifecycle, messaging, and trust risks |
| `HttpOnly` cookie holding **session ID**, AT in BFF | JS cannot read cookie value directly; raw AT stays out of browser | XSS still sends requests with the cookie and reads permitted responses |
| Non-`HttpOnly` cookie holding AT | Browser sends cookie per scope, yet JS can read it | Raw token theft, XSS, and CSRF risks; generally discouraged |

### 7.1. `localStorage` Is Not Encrypted by an Origin Secret Key

Running:

```js
localStorage.setItem("access_token", accessToken);
```

provides zero confidentiality against XSS. If malicious code executes same-origin:

```js
// Illustrates data readable by scripts within the same origin.
const tokenMayBeVisible = localStorage.getItem("access_token");
```

the value is a plain string the script can grab directly.

Switching to `sessionStorage` reduces lifetime and cross-tab sharing, **without changing the security boundary** against scripts in that tab.

### 7.2. Are In-Memory JavaScript Variables Safer?

Keeping ATs strictly inside a module closure or in-memory state avoids disk persistence across reloads, yet:

- XSS can invoke any API exposed by legitimate code.
- XSS running ahead of or alongside app code can observe tokens through instrumented functions if the app is hookable.
- Once scripts own the origin, `fetch`/XHR and request assembly run inside the same execution environment.
- JS-reachable tokens are never cryptographically isolated from malicious same-origin scripts.

**In-memory generally beats unbounded storage persistence for certain risks**, yet never claim "memory prevents XSS."

### 7.3. Encrypting Access Tokens Before Saving to `localStorage`?

A common idea:

```text
ciphertext = Encrypt(accessToken, keyInJavaScript)
localStorage.setItem("token", ciphertext)
```

If the decryption key is also accessible to same-origin JavaScript, XSS can use the key or invoke the decryption path. Client-side encryption may address narrow at-rest scenarios, yet **creates no trust boundary against same-origin XSS** where attackers share app capabilities.

### 7.4. Worker/Key Isolation Has Value Within Limits

Web Crypto can create a **non-extractable CryptoKey**, restricting raw private-key export via APIs. Yet if malicious scripts can **send signing requests** to the worker or key-holding module, they can abuse signing privileges while the session lives.

Design must address:

- Key ownership and isolation.
- Message schemas and caller/request validation.
- Rate limits, nonces, and anti-replay proofs.
- Preventing an unrestricted general-purpose signing oracle.
- Binding proofs to HTTP method, URL, and access token.
- AS/RS revocation state.

**Never advertise non-extractable keys as a complete cure for XSS.**

## 8. Browser / Backend for Frontend (BFF): Moving the Token-Holding Boundary

In a BFF OAuth architecture:

1. The browser initiates login toward the backend.
2. The BFF executes Authorization Code + PKCE and client authentication per registration.
3. The BFF stores access/refresh tokens in a server-side token store.
4. The browser receives an **opaque application session cookie**.
5. The browser calls same-origin BFF endpoints.
6. The BFF verifies the session, enforces authorization, and attaches `Authorization: Bearer <AT>` when calling downstream RSs.
7. The BFF refreshes/revokes tokens at the AS based on grant/session state.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF / app.example.com
    participant AS as Authorization Server
    participant RS as Orders API

    U->>B: Opens dashboard
    B->>F: GET /api/orders + HttpOnly session cookie
    F->>F: Validate session + CSRF/authorization as applicable
    F->>RS: GET /orders + Authorization: Bearer AT
    RS-->>F: JSON orders
    F-->>B: Authorized JSON response
    Note over B,F: OAuth AT and RT are not handed to browser
    Note over B,RS: Browser needs no Authorization bearer AT toward RS
```

### 8.1. Why Does a BFF Reduce Token Theft from XSS?

Malicious browser scripts have no direct path to read:

```text
BFF token vault:
  session_id -> AT/RT (server-side only)
```

Raw AT/RT never appear in DOM/`localStorage` or browser-assembled headers to the RS. Only the session cookie travels from browser to BFF; with `HttpOnly`, scripts cannot read the raw cookie directly.

### 8.2. BFF Does Not Solve All XSS Alone

A running script can still:

- Call `GET /api/orders` and read the JSON response.
- Call `POST /api/orders/42/cancel` if the endpoint relies on the session and the user has permission.
- Manipulate UI elements to trick the user into confirming actions.
- Issue frontend-like requests carrying browser-attached cookies.
- Cause errors or DoS via API floods if quotas lack.

Thus, a BFF **reduces the value of stealing tokens to use outside the browser**, yet still demands **XSS prevention, request authorization, CSRF defenses, and risk controls**.

### 8.3. BFFs Must Never Proxy Arbitrary Hosts with ATs

Wrong:

```text
GET /proxy?url=https://user-input.example/orders
BFF:
   fetch(userInputUrl, Authorization: Bearer <AT>)
```

Caller-controlled URLs let attackers trick the BFF into leaking ATs to untrusted origins or SSRF-probing internal services.

Safer:

```text
/api/orders/* -> fixed registered Orders RS origin
/api/payments/* -> fixed registered Payments RS origin

For each upstream:
  select token for the intended audience
  use trusted base URL and constrained route mapping
```

Never attach an Orders AT to a Payments API call. **Audience restriction and allowlisted upstream destinations** remain critical defenses even against XSS.

## 9. How Are Session Cookies Protected?

A BFF can issue a cookie:

```http
Set-Cookie: __Host-session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Explanation:

- `Secure`: cookie transmitted only over secure transport per browser rules.
- `HttpOnly`: hides cookie value from `document.cookie`.
- `SameSite=Lax`: restricts certain cross-site request patterns; does not replace full CSRF defenses.
- `Path=/`: path scope per cookie rules.
- `__Host-` prefix: enforces `Secure`, `Path=/`, and no `Domain` on supporting browsers, reducing cookie-injection/domain-scoping risks.
- Value is a **random session ID**; session state stays server-side or supports explicit revocation.

### 9.1. Cookie Security Is More Than Flags

Also implement:

- Rotate session IDs post-login and on privilege elevation.
- Session expiration and inactivity policies.
- Server-side session-store invalidation on logout.
- Session fixation protections.
- CSRF protection on cookie-authenticated state-changing requests.
- Rejecting attacker-chosen cookie/session IDs.
- Scoping cookie size/domain/path tightly, avoiding shared untrusted subdomains.

### 9.2. XSS Cannot Read `HttpOnly`, Yet Reads Responses

Legitimate frontend call:

```js
const response = await fetch("/api/orders", {
  credentials: "same-origin"
});
if (!response.ok) throw new Error("Failed to fetch orders");
const data = await response.json();
```

Same-origin XSS can make the exact same call. The BFF authenticates the auto-sent session cookie. **Blocking direct raw cookie reads differs from blocking user-session actions.**

### 9.3. Do Cookies Holding Direct Access Tokens Differ from Session Cookies?

Putting an AT/JWT directly inside an `HttpOnly` cookie:

- Scripts cannot read the raw token directly.
- Browsers attach cookies per cookie rules, **not turning them into `Authorization` headers for downstream RSs**.
- Servers must validate or exchange the cookie into downstream credentials.
- Signed stateless cookies are harder to revoke than server-side sessions.
- Cookie CSRF/SameSite/size/transport constraints still apply.

A BFF session cookie paired with **server-side AT/RT** generally provides clearer control boundaries than placing OAuth tokens directly inside browser cookies.

## 10. CORS and the `Authorization` Header: Letting Browsers Call APIs, Not Granting Privileges

**Cross-Origin Resource Sharing (CORS)** uses HTTP response headers so browsers determine whether scripts from one origin may read responses from another origin.

Example:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

These are **cross-origin** due to differing hosts. When an SPA sets `Authorization` in JS:

```js
const response = await fetch("https://api.example.com/v1/orders", {
  method: "GET",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "application/json"
  }
});
```

The browser typically sends a **CORS preflight OPTIONS** request first because `Authorization` is not a CORS-safelisted request header.

### 10.1. Illustrative CORS Preflight

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

A configured server returns:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

Actual responses also require matching CORS headers so scripts can read them. **Preflights normally omit bearer tokens and should not require API resource authentication** under standard CORS designs. Actual requests must still undergo full authentication and authorization.

### 10.2. CORS Does Not Authenticate Users

```text
CORS says:
  Which browser origins may read a cross-origin response?

OAuth says:
  Which credential/client/user has rights to this resource?
```

Returning the right `Access-Control-Allow-Origin` does not mean an access token is valid. The resource server still validates signature/introspection, issuer, audience, expiry, scope, proof, and resource authorization.

### 10.3. What If CORS Is Misconfigured Broadly?

Overly permissive CORS creates vulnerabilities when APIs rely on ambient credentials (cookies), reflect arbitrary origins, and permit credentialed responses. Still:

- Allowing CORS from an attacker origin **does not hand over raw OAuth tokens** held inside the app origin.
- If an attacker **already holds a bearer token**, they can send it with non-browser HTTP clients unhindered by CORS.
- If a script runs **inside the app origin via XSS**, CORS sees an already-permitted app origin.
- CORS requires strict allowlists of genuinely trusted origins—never use it as authZ or XSS defense.

**Never conclude "we configured CORS, so we have no XSS."**

### 10.4. CORS with Cookie Credentials

When cross-origin fetches require browser cookies, clients pass `credentials: "include"` and servers return compliant credentialed CORS headers. On credentialed responses, never use wildcard `Access-Control-Allow-Origin: *` to grant read access.

Cookie `SameSite` and third-party cookie policies can still withhold cookies even when CORS permits the origin. **CORS and SameSite are distinct systems.**

### 10.5. Preflight Failures Are Not OAuth Token Errors

An API gateway returning 401 on `OPTIONS` before the browser sends the actual request makes the frontend report a "CORS error." Never fix this by:

- Disabling CORS entirely.
- Allowing all origins with credentials.
- Disabling access token validation.
- Moving bearer tokens into query strings to "skip preflight."

Instead, configure preflight responses and auth filters in the right order, keeping full validation on actual requests.

## 11. CSRF and XSS: Two Different Attack Mechanisms

**Cross-Site Request Forgery (CSRF)** exploits the browser's automatic credential attachment (especially cookies) on requests to a website, even when initiated from another site.

**XSS** is malicious script **executing inside the website's own context**, wielding far greater privilege than an ordinary attacker-origin page.

| Question | CSRF | XSS |
| --- | --- | --- |
| Where does attacker script run? | Typically a different origin | Inside the vulnerable application origin |
| Reads `HttpOnly` session cookies? | No | Not directly via JS |
| Can make browser send matching cookies? | Yes, depending on SameSite/site/method/credentials | Yes, typically same-origin |
| Can read same-origin API responses? | Not by default due to SOP/CORS | **Yes** if API/browser access permits |
| Can grab bearer AT from app `localStorage`? | No due to SOP | Yes |
| Primary defenses | CSRF tokens, Origin checks, SameSite, safe methods | Safe rendering, CSP/Trusted Types, supply-chain security |
| Still needs server authZ? | Yes | Yes |

### 11.1. Why Do Bearer Headers Mitigate One Class of CSRF?

When ATs are not auto-attached by browsers and must be placed into `Authorization` from memory by legitimate code, attacker-origin pages normally **cannot read the app origin's token** due to SOP and cannot force browsers to attach custom bearer headers.

Yet this never implies:

- Bearer-token APIs need no CORS.
- XSS cannot steal tokens.
- The app has no other cookie-authenticated endpoints.
- Attackers holding leaked tokens cannot call APIs outside browsers.
- CSRF cannot occur if an app mixes bearer auth with cookie credentials.

### 11.2. Cookie-Backed BFFs Require CSRF Protection

A BFF using `HttpOnly` cookies must guard **state-changing endpoints**:

- POST/PATCH/PUT/DELETE, plus fixing any mutating GETs.
- Session-bound CSRF tokens or properly signed/bound double-submit tokens.
- Origin/Referer/Fetch Metadata checks where applicable with documented fallbacks.
- `SameSite=Lax/Strict` aligned with UX, never as sole defense.
- Never trust all "same-site" subdomains as trusted origins.
- Never enable arbitrary origin reflection on credentialed CORS.

**CSRF tokens do not prevent XSS:** same-origin XSS scripts can typically read DOM CSRF tokens or drive legitimate UI flows.

### 11.3. Logout CSRF and Token Revocation

Cookie-authenticated logout/revocation endpoints are **state-changing operations** susceptible to CSRF. Even if the immediate effect is signing out, forced logout assists phishing, session confusion, or availability abuse. Enforce POST + CSRF/Origin checks and server authorization.

## 12. Rendering Data Safely: The Most Critical XSS Prevention Layer

Untrusted data sources include:

- Partner-entered order names.
- Customer notes.
- Upstream error messages.
- Profile `displayName` fields.
- Query parameters like `?search=...`.
- Rich text from a CMS.
- Chat/comment/CSV-import text.
- User-created link URLs.

### 12.1. `innerHTML` with Untrusted Data Is Dangerous

Unsafe example:

```js
// Unsafe: value originates from user input or APIs.
const label = new URLSearchParams(location.search).get("label") || "";
document.querySelector("#status").innerHTML = label;
```

When parsed as HTML, markup or event handlers can execute JavaScript in the app's security context, abusing app credentials.

**Do not look solely for literal `<script>` tags**: many XSS vectors exploit HTML attributes, URL contexts, SVG/MathML, template escapes, and other DOM APIs.

### 12.2. Use `textContent` for Plain Text

```js
const label = new URLSearchParams(location.search).get("label") || "";

const node = document.querySelector("#status");
if (!node) throw new Error("Missing status element");

node.textContent = label; // Browser renders as text, never parses HTML.
```

`textContent` fits whenever displaying plain text without interpreting HTML.

### 12.3. Prefer DOM APIs Over HTML String Concatenation

```js
function renderOrderSummary(order, container) {
  const title = document.createElement("h3");
  title.textContent = order.title;

  const status = document.createElement("span");
  status.textContent = order.status;

  container.replaceChildren(title, status);
}
```

Never concatenate raw markup:

```js
container.innerHTML =
  "<h3>" + order.title + "</h3>" +
  "<span>" + order.status + "</span>";
```

when `order.title`/`order.status` come from untrusted data.

### 12.4. Contextual Escaping Varies by Sink

| Context | Appropriate Handling |
| --- | --- |
| HTML text node | HTML auto-escaping or `textContent` |
| HTML attribute | Safe framework API / DOM property setter + context validation |
| URL link `href` | Validate scheme/origin using URL APIs and property assignment |
| JavaScript string | Avoid embedding untrusted data in inline JS; JSON serialization and framework-safe bindings |
| CSS style | Prefer class allowlists / typed properties; never concatenate arbitrary CSS |
| Rich text HTML | Actively maintained sanitizer with allowlisted tags/attributes/schemes |
| DOM template / raw HTML escape hatch | Trusted/sanitized HTML only; Trusted Types where supported |

No single "sanitize string" function is safe for **every context**. HTML escaping does not make strings safe inside URL, JavaScript, or CSS contexts.

### 12.5. Validate URL Attributes Too

Example:

```js
const userSuppliedLink = order.externalHelpUrl;

const url = new URL(userSuppliedLink, location.origin);
if (!["https:", "http:"].includes(url.protocol)) {
  throw new Error("Unsupported URL scheme");
}
if (!["help.example.com"].includes(url.hostname)
    || url.protocol !== "https:") {
  throw new Error("Untrusted navigation host");
}

const anchor = document.createElement("a");
anchor.href = url.toString();
anchor.textContent = "View help";
anchor.rel = "noopener noreferrer";
```

This illustrates a strict allowlist. Tailor **URL parsing and destination allowlisting** to your use case, blocking user-supplied `javascript:`, `data:`, or arbitrary redirect hosts in sensitive flows.

## 13. When HTML Rich Text Is Required: Policy-Based Sanitization

A product may allow order descriptions containing `<b>`, `<ul>`, or links. `textContent` cannot render rich formatting, yet arbitrary HTML cannot be allowed.

Standard safeguards:

1. Use an **actively maintained, battle-tested sanitizer** such as DOMPurify configured strictly.
2. Allow only strictly required tags and attributes.
3. Strip event handlers and dangerous URL schemes.
4. Test HTML parser quirks, SVG/MathML, and mutation XSS.
5. Never concatenate raw strings back onto sanitized HTML afterward.
6. Never let third-party scripts mutate sanitizer configurations.
7. Layer CSP and Trusted Types as **defense in depth**.
8. Audit rich-text rendering across emails, exports, previews, and SSR hydration.

### 13.1. Never Write Regex Sanitizers

Wrong:

```js
// Insufficient to defend HTML parser contexts.
const sanitized = input.replaceAll("<script>", "");
container.innerHTML = sanitized;
```

Countless executable markup payloads contain no literal `<script>` substring. Always use context-appropriate parsers/sanitizers.

### 13.2. Never Assume "API Returns JSON So No XSS"

JSON is just a transport format. If the frontend extracts a string from JSON and assigns it to `innerHTML`, XSS executes anyway. Returning `Content-Type: application/json` never stops frontend code from explicitly parsing strings as HTML.

## 14. Content Security Policy (CSP): Constraining Unwanted Code Execution

**Content Security Policy** lets servers restrict script origins, network connections, frames, styles, and certain browser behaviors. Strong script policies block broad classes of XSS exploitation when properly engineered and tested.

Illustrative CSP for an app serving server-nonced scripts using **unique random per-response nonces**:

```http
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; script-src 'nonce-<per-response-random-value>' 'strict-dynamic'; style-src 'self'; img-src 'self' data:; connect-src 'self' https://api.example.com; form-action 'self'
```

**This is not a copy-paste production header.** Real policies must fit app behavior, browser support, CSP reporting, hosting, cross-origin dependencies, and nonce lifecycles.

### 14.1. Key Directives

| Directive | Role |
| --- | --- |
| `script-src` | Governs allowed script sources and execution mechanisms |
| `script-src-attr` | Controls inline event handlers per browser support |
| `default-src` | Fallback for several resource types |
| `connect-src` | Restricts Fetch/XHR/WebSocket and similar connect APIs |
| `object-src` | Restricts plugin/object content |
| `base-uri` | Prevents injecting/modifying `<base>` to hijack relative URLs |
| `frame-ancestors` | Restricts framing/clickjacking |
| `form-action` | Restricts form submission destinations |
| `report-to` / `report-uri` | Reports CSP violations per browser/standard support |
| `require-trusted-types-for` | Enforces Trusted Types on selected DOM injection sinks where supported |

### 14.2. Nonces Must Be Cryptographically Sound

- Generate nonces with a CSPRNG, never predictable timestamps or counters.
- Nonces must be **unique per HTML response** under nonce-based CSP designs.
- Authorized scripts must receive matching server-rendered nonce attributes cleanly.
- Never serve cached shared HTML carrying a fixed nonce across users.
- Never let attackers inject arbitrary `<script>` elements carrying a nonce via unsanitized server templates.
- Avoid exposing nonces anywhere attackers can read and abuse to bypass policy.

### 14.3. `'strict-dynamic'` and Source Allowlist Limits

Nonce/hash CSPs with `'strict-dynamic'` propagate trust to scripts dynamically loaded by trusted scripts, while older browsers may fall back differently. Never assume adding `'self'` or a CDN allowlist suffices: a **compromised permitted script** still wields full page privileges.

### 14.4. Does CSP Stop Token Exfiltration?

`connect-src` can restrict fetch/XHR/WebSocket calls to attacker servers. Still:

- It does not replace safe DOM rendering.
- It does not cover every egress path unless strictly engineered.
- It does not stop malicious scripts from calling same-origin backends.
- It cannot undo tokens already logged or RTs copied from storage.
- A compromised trusted script or dependency still exercises user rights.

**Measure CSP with negative security tests, not merely header presence.**

### 14.5. Incremental CSP Rollout

1. Inventory script/style origins, inline handlers, and DOM sinks.
2. Refactor inline scripts, `unsafe-eval`, and unsafe dynamic HTML.
3. Enable `Content-Security-Policy-Report-Only` to collect violation telemetry.
4. Author tight nonce/hash rules and minimal resource origins.
5. Switch to enforcement and monitor affected browsers/flows.
6. Layer Trusted Types where supported by browsers and frameworks.
7. Periodically audit exceptions/third-party scripts to prevent policy decay.

Never leave `unsafe-inline` enabled permanently "just to make the frontend work" without threat-model review.

## 15. Trusted Types: Guarding DOM Injection Sinks

**Trusted Types** is a browser security mechanism—notably supported in Chromium-based browsers—requiring selected DOM APIs to receive **TrustedHTML/TrustedScript/TrustedScriptURL objects** rather than arbitrary strings.

Example CSP rule:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types appSanitizer
```

Once enforced on supporting browsers, passing raw strings to dangerous injection sinks is blocked, forcing teams to route values through a designed **trusted policy**.

### 15.1. Conceptual Trusted Types Example

```js
// Illustrative pseudocode: DOMPurify must be loaded and configured properly.
// Browser must support Trusted Types; non-supporting browsers need safe fallbacks.
const policy = trustedTypes.createPolicy("appSanitizer", {
  createHTML: (untrustedHtml) => DOMPurify.sanitize(untrustedHtml)
});

const trustedMarkup = policy.createHTML(userAuthoredRichText);
document.querySelector("#description").innerHTML = trustedMarkup;
```

**Never write `createHTML(input) { return input; }`**, which defeats the control completely. Policy creation should stay centralized, audited, and restricted via CSP.

### 15.2. What Trusted Types Do Not Cover

- Never replaces server-side validation.
- Does not cover every DOM sink or every browser.
- Does not stop compromised scripts from calling legitimate APIs outside guarded sinks.
- Does not protect bearer tokens sitting in JS memory/storage against all script attacks.
- Does not replace framework auto-escaping or sanitizer rules.

## 16. Third-Party Scripts and Supply-Chain Risk

A page often loads:

- Analytics SDKs.
- Customer-support chat widgets.
- A/B testing scripts.
- Feature-flag / observability SDKs.
- Ad / marketing pixels.
- CDN-hosted runtimes.
- NPM packages bundled into the app.

Any script executing inside the page can access **DOM, non-HttpOnly cookies, Web Storage, and fetch APIs** under browser security rules.

### 16.1. "Loaded from a Reputable CDN" Does Not Waive Controls

A compromised CDN script or NPM package can:

- Read tokens in `localStorage`.
- Intercept `fetch` calls and headers.
- Abuse active BFF sessions via requests.
- Alter UI elements to harvest secrets or phish users.
- Bypass CSP if the policy trusts it and lets it load further scripts.

Enforce dependency pinning, reviews, vulnerability scanning, minimal third-party scripts, cross-origin sandboxed-iframe isolation where appropriate, SRI for static assets when feasible, and tight CSPs.

### 16.2. Sandboxed Iframes Differ from Script Tags

Running a widget inside a **cross-origin** sandboxed iframe with a strict `postMessage` contract limits privileges compared to `<script src=...>` directly inside the app origin. Still verify:

- `sandbox` flags.
- Message sender `origin` and `source`.
- Message payload schemas.
- Never pass raw bearer tokens/RTs to iframes.
- Never use `targetOrigin="*"` for messages holding sensitive data.
- Navigation, redirect, and permission constraints.

### 16.3. Browser Extensions and DevTools

Over-privileged extensions or endpoint malware can read/alter pages or traffic per permissions. That is a **different threat model** from server-side XSS; frontend storage offers no absolute defense against a compromised browser/endpoint.

Keep token lifetimes and scopes tight, add sender binding where practical, support device/session revocation, and enforce user security controls.

## 17. Authorization Code + PKCE in Browsers: What Does It Prevent vs. Miss?

Public-client SPAs should use Authorization Code + PKCE per OAuth 2.0 security best practices.

### 17.1. Core Protections of the Flow

- `state`: callback/request correlation and flow CSRF defense.
- PKCE `code_challenge`/`code_verifier`: prevents parties lacking the verifier from exchanging intercepted authorization codes.
- Exact `redirect_uri` registration.
- Issuer response / mix-up defenses when multiple ASs exist.
- OIDC `nonce` / ID token validation when required.
- Short-lived, single-use authorization codes.
- HTTPS and trusted token endpoints/metadata.

### 17.2. PKCE Does Not Neutralize XSS

PKCE protects **authorization code exchange** by design. Once malicious code executes in the SPA origin:

- It can participate directly in auth state.
- It can read issued tokens if JS-reachable.
- It can call APIs as the user while the session stays active.
- It can observe app inputs/outputs unless isolated.

**PKCE is not an XSS defense**, nor does it sender-constrain bearer ATs.

### 17.3. Redirect URIs and URL Token Leakage

Never pass access/refresh tokens in query strings unless under special profile rules and strict controls. Modern OAuth Authorization Code flows pass a **code**, never exposing bearer ATs in front-channel URLs.

Tokens in URLs leak via browser history, referrers/analytics, screenshots, and proxy logs. Use proper headers, while keeping **headers backed by storage and XSS defenses**.

### 17.4. Public Clients Have No Trusted Long-Lived Source Secrets

Never embed:

```js
const CLIENT_SECRET = "hardcoded-production-secret";
```

into JavaScript bundles for token/revocation endpoints. Browser-shipped secrets are public. Register SPAs as public clients with PKCE or adopt a confidential BFF.

## 18. Refresh Tokens in Browsers: Greater Risk Than a Single AT

Access tokens typically have short lifetimes and narrow audiences. **Refresh tokens (RTs)** let clients mint fresh ATs, so leaks extend unauthorized access if unprotected.

Browser-based OAuth clients receiving RTs must follow OAuth BCP and AS policies:

- Refresh token rotation **or sender-constraining** per RFC 9700 for public clients.
- Client, grant, scope, and resource binding.
- Absolute and idle expiration.
- Reuse detection and family revocation per policy.
- Safe handling of token responses without logging RTs.
- Cross-tab/worker refresh coordination to prevent false reuse triggers from concurrency.
- Working revocation and remote logout.

### 18.1. RT Rotation Cannot Save an Origin Suffering Ongoing XSS

Example:

```text
User SPA holds RT0
XSS steals RT0
Client refreshes RT0 -> RT1
Attacker also tries RT0 -> reuse detection
AS may revoke family
```

Rotation **detects certain replays** and bounds single-RT validity, yet if malicious code **continues running inside the origin**, it can observe new tokens, abuse the app, or steal successor RTs whenever reachable.

### 18.2. BFF Keeps RTs Server-Side

In a BFF, the browser never directly receives RTs. The backend requires:

- Token vault and session mapping.
- Single-flight refresh and atomic state under RT rotation.
- AS revocation on logout.
- Never returning RT/AT in browser JSON responses.
- Never logging raw tokens on token-endpoint or retry errors.
- Bound audiences/scopes and per-session token access.

### 18.3. BFF Does Not Waive CSRF Defenses

BFFs rely on ambient session cookies; if cross-site forms can trigger side effects without CSRF protections, attackers can force browser actions without ever reading RTs. **BFF curbs token exfiltration**, yet requires session security at its core.

## 19. DPoP and XSS: Token Theft vs. Key-Usage Abuse

**DPoP (RFC 9449)** binds access/refresh tokens to a public key thumbprint using a per-request signed proof JWT.

Example protected resource request:

```http
GET /v1/orders HTTP/1.1
Host: orders-api.example.com
Authorization: DPoP <dpop_bound_access_token>
DPoP: <signed_proof_jwt>
Accept: application/json
```

The RS must verify:

- AT per token scheme/profile, issuer, audience, expiry, and scope.
- DPoP proof signature, JOSE algorithm, `typ`, and public JWK.
- `htm`/`htu` matching the request HTTP method and URI.
- `ath` matching the hash of the presented AT.
- `iat`/nonce freshness per profile.
- `jti` replay detection within an acceptance window.
- Public key thumbprint matching the AT's sender binding.
- Resource-level authorization.

### 19.1. If an Attacker Steals Only the Raw AT

Without the key or signing capability, a lone DPoP-bound AT **cannot forge valid new proofs** toward the RS—a clear advantage over bearer tokens.

### 19.2. If XSS Runs in the Origin Holding the DPoP Key

If malicious code accesses the same signing-capable context or app signer API, it can ask to sign and send valid requests while the user's session runs. Non-extractable keys stop raw private-key export, **not signing-oracle abuse**.

### 19.3. DPoP Does Not Replace XSS Prevention

Even with DPoP, a client must:

- Render data safely.
- Guard token/key APIs and message channels.
- Enforce resource-level authorization at the RS.
- Maintain revocation and session termination.
- Guard against token misuse from compromised dependencies or worker APIs.
- Test XSS-driven actions where keys stay unextracted yet signer APIs remain callable.

## 20. JWTs, Opaque Tokens, and JWEs Solve Different Problems

### 20.1. JWT JWS Bearer Tokens

Signed JWS JWTs let RSs verify integrity and issuer via trusted signing keys, yet:

- Base64url claims are publicly readable.
- Copied raw tokens remain usable if bearer and unexpired.
- A valid signature does not prove unrevoked status.
- XSS can read JS-reachable tokens or abuse active sessions.

### 20.2. Opaque Bearer Tokens

Opaque tokens are typically random handles. Holders cannot Base64-decode claims directly, yet **raw handles remain usable as bearer credentials**. XSS stealing a handle can still replay it at the RS without sender binding.

RSs can introspect tokens per RFC 7662; post-revocation `active:false` takes effect per trust/cache SLOs.

### 20.3. JWE Encrypted JWTs

JWE hides payload claims from parties lacking decryption keys. Yet a browser holding a JWE bearer token can pass the opaque ciphertext straight to the RS: **no decryption is needed to replay it**.

Therefore, "switching from JWS to JWE" does not cure XSS token theft. JWE addresses **payload confidentiality**, not browser code integrity or proof-of-possession.

## 21. Resource Server Authorization Checks Remain Mandatory

Consider an access token:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read orders:write",
  "exp": 1900000600
}
```

Even with a valid signature, the RS must verify:

- Is `sub=user-123` allowed to read **order-42**?
- Which tenant owns that order?
- Do role, current ACL, or ownership rules restrict access?
- Should `orders:write` actually permit `refund` or `delete`?
- Is step-up authentication required for funds transfers or data exports?
- Was the AT revoked or the session locked per security SLO?

XSS can call APIs just like the user. Lacking **object-level authorization** at the RS lets malicious scripts exercise broader access than intended, even when tokens stay on the backend.

### 21.1. Least Privilege and Audience Restriction

- Never grant `orders:write` when the browser needs only `orders:read`.
- Each resource server must accept only tokens matching its exact audience.
- Avoid reusing one bearer AT across every API/microservice when narrower scopes/audiences are possible.
- Distinguish access tokens from ID tokens and refresh tokens; APIs must reject wrong token types.
- Use short TTLs for high-risk APIs plus fast revocation when required.

### 21.2. Claims Can Go Stale

If a user is removed from a tenant, an unexpired JWT may still hold `roles=tenant_admin`. For sensitive permissions, the RS needs current policy/ACL lookups or session/grant version checks per architecture.

### 21.3. Access Token Stolen via XSS: Treat as a Credential Incident

When AT/RT compromise is evidenced:

1. Eliminate the XSS vector (remove unsafe content/dependency, ship patch).
2. Revoke affected RT families/grants and related sessions per scope.
3. Block issued ATs per issuer/RS revocation SLO via introspection, denylists, or state checks.
4. Rotate keys/client credentials **if those were compromised**; never rotate global signing keys merely because one bearer AT was copied.
5. Audit abuse, resource ACL violations, and anomalous API calls.
6. Require re-authentication/step-up per risk policy and assess exposed data.

**Clearing UI state or deleting `localStorage` never revokes already-copied tokens.**

## 22. JavaScript: Sending `Authorization` Headers to Trusted Destinations Only

When an SPA directly holds ATs, API helpers should **pin trusted base origins**, validate responses, and **never attach tokens to arbitrary caller-supplied URLs**.

### 22.1. Illustrative Pattern: In-Memory Runtime AT

```js
// Educational example for an SPA using an OAuth public-client flow.
// getCurrentAccessToken() is an abstraction backed by
// Authorization Code + PKCE, omitted here.

const ORDERS_API_ORIGIN = "https://orders-api.example.com";

async function fetchMyOrders(getCurrentAccessToken) {
  const token = await getCurrentAccessToken();

  if (typeof token !== "string" || token.length === 0) {
    throw new Error("No access token; login required");
  }

  // Fixed destination: never pull host/path from user input.
  const url = new URL("/v1/orders", ORDERS_API_ORIGIN);

  const response = await fetch(url.toString(), {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + token,
      "Accept": "application/json"
    },
    mode: "cors",
    cache: "no-store",
    redirect: "error"
  });

  if (response.status === 401) {
    // Per client/AS policy: single-flight reauth/refresh once,
    // never blind infinite retries.
    throw new Error("Authentication required");
  }
  if (!response.ok) {
    throw new Error("Orders API request failed");
  }

  // Returned data still requires safe rendering; never pass JSON fields
  // directly into innerHTML.
  return response.json();
}
```

**What this example achieves:**

- Passes the token in the **`Authorization` header**, never the URL.
- Fixes the API destination in trusted config/code.
- Refuses to follow redirects while carrying bearer credentials.
- Never logs raw tokens or sensitive response bodies.
- Never turns response JSON directly into HTML.
- Separates 401 handling from other errors.

**What this example omits:** full OAuth login/PKCE, issuer verification, DPoP, shared single-flight refresh, token vaulting, comprehensive error handling, retry/backoff, telemetry, CSRF on cookie routes, and business authorization. It is not a production library.

### 22.2. Anti-Pattern: Sending ATs to User-Supplied URLs

Wrong:

```js
async function fetchWithToken(arbitraryUrl, accessToken) {
  return fetch(arbitraryUrl, {
    headers: { "Authorization": "Bearer " + accessToken }
  });
}
```

If callers steer `arbitraryUrl` toward an attacker origin, code sends bearer credentials to untrusted servers. Enforce **trusted destination allowlists** and audience-matched token selection.

In a BFF, the risk worsens if a proxy forwarding endpoint accepts arbitrary URLs and attaches backend bearer tokens, creating **SSRF and token exfiltration**.

### 22.3. Never Put Tokens in Query Strings

Wrong:

```js
const url = "/v1/orders?access_token=" + encodeURIComponent(token);
await fetch(url);
```

RFC 6750 documents bearer options yet **strongly discourages URI query parameters** due to leaks in logs, history, and Referer. Use headers over trusted transport; never put tokens in URLs to dodge CORS preflights.

### 22.4. Never Log Tokens to the Console

Wrong:

```js
console.debug("Calling orders with token", accessToken);
console.error("Failed request headers", { Authorization: accessToken });
```

Log **request IDs, API operations, response statuses, latencies**, and non-sensitive metadata—never emit token values to logs, APMs, or error trackers.

## 23. JavaScript: Rendering Order Data Safely

Example:

```js
function renderOrders(orders, listElement) {
  listElement.replaceChildren();

  for (const order of orders) {
    const item = document.createElement("li");

    const label = document.createElement("span");
    label.textContent = String(order.title ?? "");

    const status = document.createElement("small");
    status.textContent = String(order.status ?? "");

    item.append(label, status);
    listElement.append(item);
  }
}
```

Test case:

```json
{
  "title": "<img src=x onerror=alert(1)>",
  "status": "pending"
}
```

With `textContent`, the HTML string renders strictly as **plain text**, never interpreted as elements or event handlers in that slot.

**Note:** This is a public test fixture, not an attack guide; test environments must use dummy data with no real tokens.

### 23.1. Framework Auto-Escaping

Frameworks like React, Vue, and Angular auto-escape text bindings by default, yet provide escape hatches:

- React `dangerouslySetInnerHTML`.
- Vue `v-html`.
- Angular trusted/sanitizer bypass APIs.
- Raw HTML plugins in Markdown/CMS renderers.
- Direct DOM manipulation outside the framework.

Security reviews must audit **escape hatches, URL contexts, and third-party widgets**, rather than assuming "we use React so XSS is impossible."

### 23.2. Server-Rendered HTML and Hydration

XSS can still arise in SSR templates if dynamic values miss contextual escaping or safe serialization, even when client frameworks auto-escape normally. Audit:

- HTML text contexts.
- Attribute contexts.
- Script / JSON bootstrap initialization contexts.
- URL contexts.
- Hydration mismatches causing DOM XSS.
- Rich-text sanitizer rules.

**Never embed raw JWTs/RTs inside SSR HTML hydration payloads** to save an API call, especially in BFF designs meant to keep OAuth tokens out of the browser.

## 24. Java 17: BFF Attaching Authorization Headers Backend-Side

Architecture example: the browser sends its session cookie to the BFF; the backend retrieves the **Orders access token** from the authenticated session's token vault and calls the **Orders Resource Server** at a fixed URL.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

// Port: implementation backed by a protected session store;
// never accepts user/session IDs from untrusted query parameters.
interface TrustedSessionContext {
    String authenticatedSessionId();
    String authenticatedSubject();
    String authenticatedTenant();
}

interface ServerSideTokenVault {
    // AT scoped for exact session/client/audience, refreshed safely if needed.
    String currentOrdersAccessToken(String authenticatedSessionId);
}

public final class OrdersBffApiClient {
    private static final URI ORDERS_ENDPOINT =
        URI.create("https://orders-api.example.com/v1/orders");

    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private final ServerSideTokenVault vault;

    public OrdersBffApiClient(ServerSideTokenVault vault) {
        this.vault = vault;
    }

    public String listMyOrders(TrustedSessionContext session)
            throws Exception {

        String sessionId = session.authenticatedSessionId();

        // Never accept arbitrary sessionId/tenantId from body/query.
        // BFF must verify session permissions and downstream resource ACLs.
        String accessToken = vault.currentOrdersAccessToken(sessionId);
        if (accessToken == null || accessToken.isBlank()) {
            throw new SecurityException("Login required");
        }

        HttpRequest request = HttpRequest.newBuilder(ORDERS_ENDPOINT)
            .timeout(Duration.ofSeconds(10))
            .header("Authorization", "Bearer " + accessToken)
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 401) {
            // Never expose raw AT or credentials in error bodies.
            throw new SecurityException("Upstream token rejected");
        }
        if (response.statusCode() != 200) {
            throw new IllegalStateException("Orders request failed");
        }

        // JSON remains untrusted for rendering; BFF/controller must
        // validate response size/content type, schema, and output encoding.
        return response.body();
    }
}
```

### 24.1. Limitations to Recognize

1. This is a Java 17 **skeleton**, lacking full HTTP controllers, cookie/CSRF/session middleware, and application authorization.
2. `TrustedSessionContext` must originate from a verified server session, **never client-supplied parameters**.
3. The token vault must choose an **audience/scope-matched AT** without exposing RT/AT to the browser.
4. Never follow redirects to foreign hosts when requests carry `Authorization`.
5. Fixed upstream URIs curb SSRF and token leaks; production still needs egress allowlists and TLS validation.
6. The example omits HTTP response size limits and typed JSON parsing.
7. It omits refresh rotation/single-flight, revocation, and per-session logout.
8. It omits pagination and tenant-specific permission enforcement.
9. It omits resilience, backoff, timeout contracts, and safe retry policies.
10. It does not prove GET Orders is authorization-safe; the RS must enforce owner/tenant/ACLs.
11. Never log bearer tokens in logs, audits, or exceptions.
12. `String accessToken` cannot be treated as a zeroized secret in the JVM; protect process memory, heap dumps, and telemetry.

### 24.2. BFF Must Invalidate Sessions Server-Side

Browser:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: __Host-session=<opaque_value>
X-CSRF-Token: <csrf_token>
```

BFF actions:

1. Validate session and CSRF per threat model.
2. Mark server-side session revoked.
3. Cancel refresh jobs and stop late RT responses from reviving sessions.
4. Revoke RT/grants at the AS per RFC 7009 or grant-management policy.
5. Purge cached AT/RT from the vault.
6. Expire the `__Host-session` cookie with matching Path/Domain attributes.
7. Apply RS AT revocation SLOs when copied tokens must be cut off promptly.
8. Never treat HTTP 200 from RT revocation as proof all old JWT ATs died immediately.

## 25. Browser APIs and Token Exposure: Commonly Overlooked Surfaces

### 25.1. `fetch`/XHR Interception

If malicious code wraps or monkey-patches `window.fetch` in the app runtime, it can observe outgoing requests or issue new ones depending on timing and JS design. Hence, "no `localStorage`, closures only" **does not provide absolute protection against XSS**.

BFF narrows this exposure because **raw OAuth ATs are attached only backend-side**, staying absent from browser `fetch` calls.

### 25.2. Browser Network Tools and HTTP Extensions

DevTools/network logs display headers sent by the browser. Privileged users or extensions on their own machines can view tokens belonging to that session. While not always an XSS bug, this motivates keeping ATs out of browser traffic when threat models demand it.

No HTTP header magically hides credentials from **someone controlling their own endpoint**.

### 25.3. Service Workers and the Cache API

Service Workers intercept in-scope requests and access browser APIs. Never assume they act as a secret vault against same-origin compromise:

- Compromised Service Workers can persist across reloads.
- Never store authenticated JSON or sensitive tokens in public/shared Cache APIs without strict policies.
- Govern service worker registration, script scope, and update lifecycles.
- Logout must purge relevant state/caches, not just DOM elements.
- Page-to-worker message interfaces need strict schemas and origin/identity checks.

### 25.4. HTTP Caching of Authenticated Responses

For APIs returning personal data, apply:

```http
Cache-Control: no-store
```

on responses that must stay out of client/intermediary caches per product rules. Never let shared proxies serve User A's response to User B via flawed cache keys, `Vary`, or auth settings.

**`Cache-Control` does not replace authorization or stop XSS**: same-origin running scripts can still read responses returned to the browser.

### 25.5. Referrer Leakage and Browser URLs

ATs do not belong in pathnames, queries, or fragments of navigation URLs unless governed by rare, explicitly approved profiles. URL query strings leak via browser history, analytics, referrers, and logs.

`Referrer-Policy: strict-origin-when-cross-origin` or stricter settings curb URL leaks, yet **never justify placing tokens in URLs**.

### 25.6. `postMessage` and OAuth Popups

SPAs sometimes use popups or iframes for auth flows. When exchanging messages via `postMessage`:

- Validate both `event.origin` and `event.source`.
- Specify an exact `targetOrigin` when sending sensitive messages.
- Validate schemas and transaction correlation (`state`/`nonce`).
- Never send RT/AT to untrusted popup origins.
- Never accept a `"login successful, token=..."` message to create a session without full token/issuer validation.

Weak popup message validation creates **token injection and account confusion** bugs beyond classic XSS.

## 26. The `Authorization` Header Across API Gateways and Reverse Proxies

Access tokens traverse multiple hops:

```text
Browser/BFF
   -> CDN/WAF
   -> API Gateway
   -> Service Mesh / Reverse Proxy
   -> Orders Resource Server
```

Every hop is a trust boundary:

- TLS termination at a gateway exposes tokens inside the gateway process.
- Misconfigured reverse proxies copy headers into access logs or traces.
- Backends must verify which layer performed authentication and whether gateways are trusted.
- Gateway-injected internal `X-User`/`X-Roles` headers must be **stripped from external traffic and cryptographically/network-bound** so internet callers cannot spoof them.
- Never forward bearer ATs to unrelated downstreams.
- Never forward initial `Authorization` headers onto object-storage URLs, third-party APIs, or user-controlled redirects.
- APIs enforce audience, scope, sender proof, and tenant permissions per their responsibilities.

### 26.1. Header Redaction

A secure logging setup should:

```text
Redact request headers:
  Authorization
  Cookie
  Proxy-Authorization
  DPoP (proof may reveal identifiers and replay material)
  X-Api-Key
  Set-Cookie on responses

Redact form/body fields:
  access_token
  refresh_token
  client_secret
  client_assertion
  code
  code_verifier
```

Never log full JWTs assuming "signed means non-secret." Bearer JWTs act as credentials and often carry PII.

### 26.2. Avoiding Credential Confusion

A single request carrying both:

```http
Authorization: Bearer <AT_1>
Cookie: __Host-session=<session_2>
```

risks confused-deputy or cross-account authorization if the API pulls identity from User B's cookie yet permissions from User A's AT. Define **one explicit authentication model** per endpoint, enforce compatibility if multiple schemes exist, and reject ambiguous credentials outside the contract.

### 26.3. Duplicate `Authorization` Headers

If a client sends two `Authorization` headers or a proxy merges them non-standardly, reject ambiguous credentials per HTTP auth rules. Never let Framework A pick the first token while Gateway B reads the second, creating request smuggling or credential disagreement.

### 26.4. Redirects and Token Forwarding

Backend HTTP clients must never follow untrusted redirects while carrying bearer ATs. Some user agents strip `Authorization` on origin changes, yet **never depend on all implementations/redirect chains**; lock down upstream destinations, redirect policies, SSRF, and DNS trust.

## 27. How to Evaluate an XSS Finding in an OAuth SPA

A structured threat-model review should answer in sequence:

1. **Which origin hosts the XSS?** App, API, cross-origin iframe, or third-party widget?
2. **What privileges does the script gain?** DOM access, storage, fetch, worker messages, script injection?
3. **Where do raw AT/RT live?** Memory, `localStorage`, cookies, or BFF vault?
4. **Can raw tokens be exfiltrated?** Not automatically—depends on architecture and policies.
5. **Can it call APIs during the active session?** Usually yes when same-origin and app-permitted.
6. **Is the token bearer or sender-constrained?** DPoP/mTLS curtails standalone raw-token replay.
7. **What are the scope, audience, and TTL?** Defines stolen-token blast radius.
8. **Does the RS enforce object-level authorization?** XSS cannot escalate past proper server checks.
9. **Can an RT or session sustain long-term access?** Check refresh-token rotation, AS revocation, and logout.
10. **How fast can access be revoked?** AT expiry, introspection, denylists, grant/session state.
11. **Where are forensic signals/evidence?** Redacted logs, risk signals, anomalous access patterns.
12. **Can the XSS vector recur?** Stored payloads, cached JS, compromised packages/service workers.

## 28. Incident Response: Detecting XSS with Potential `Authorization` Access

### 28.1. Distinguish Three Severity Levels

| Level | Evidence | Minimum Risk-Based Response |
| --- | --- | --- |
| **Untrusted content without execution** | Sink/encoding flaw spotted in testing | Fix bug, add regression tests, assess exposure |
| **XSS executed in origin** | Evidence of script execution, API abuse, or DOM tampering | Contain bug/dependency, assess sessions/tokens, investigate logs |
| **Substantiated token/credential exfiltration** | AT/RT/logs/key material accessed or copied | Revoke affected grants/families/tokens, handle key/secret rotation if needed, notify accounts |

Never assume zero token theft merely because logs show no outbound exfil request: exfiltration uses many channels or logs may miss traffic.

### 28.2. Ordered Remediation Workflow

1. Quarantine/remove stored payloads or malicious dependencies; deploy frontend/SSR fixes.
2. Audit CSP, sanitizers, unsafe sinks, third-party scripts, and service workers.
3. Determine affected origins, users, sessions, token storage models, and exposure windows.
4. If tokens were JS-reachable, treat RTs/ATs as potentially compromised per risk policy.
5. Revoke RT families/authorization grants at the AS as needed—do not stop at clearing local tokens.
6. Enforce AT invalidation at the RS per SLO, accounting for offline JWT limitations.
7. Clear/rotate local sessions, invalidate caches, and force re-authentication.
8. If client secrets, signing keys, or DPoP keys were exposed, run key-specific incident response.
9. Audit business actions and exposed data; roll back or notify per policy.
10. Inspect logs, traces, and support tickets to ensure raw tokens were not leaked widely.
11. Run regression tests and tighten CSP/Trusted Types and storage rules to prevent recurrence.
12. Monitor payload sources and risk signals without putting raw tokens in incident reports.

### 28.3. Token Revocation Does Not Erase Already-Leaked Data

If a script already read customer lists via the API, revoking the access token blocks only **future calls**. Copied records remain exposed. Execute privacy impact assessment and data-exfiltration response separately.

## 29. Case Study A — `localStorage` and Stored XSS from an Order Note

**Context:** an SPA stores access and refresh tokens in `localStorage`. A partner submits an "order note" rendered by the dashboard with `innerHTML`.

**Failure chain:**

1. System persists an untrusted string.
2. Dashboard renders the note into an unsafe sink.
3. Browser executes the markup/script inside the app origin.
4. Script reads `localStorage` or abuses SPA `fetch` calls.
5. After the tab closes, if the attacker copied the RT, they can refresh tokens until expiration or revocation.

**Why did this fail?** JWT signatures, `Authorization` headers, and PKCE never stop untrusted HTML from running inside the app origin.

**Fix:**

- Render plain text with `textContent` or use a vetted sanitizer for rich text.
- Layer CSP and Trusted Types as defense in depth.
- Shrink persistent token storage exposure; consider server-side BFF tokens.
- Rotate/revoke affected RT families and ATs per security SLO.
- Enforce narrow scope/audience and object-level authZ.
- Verify zero token logging and add stored-XSS regression tests.

**Lesson:** **Header placement is not an XSS boundary** when JavaScript holds the credential.

## 30. Case Study B — BFF + `HttpOnly`, Yet XSS Still Cancels Orders

**Context:** the browser holds only an `HttpOnly` `__Host-session` cookie while AT/RT reside server-side at the BFF. A compromised rich-text widget executes scripts inside the app origin.

**Conceptual attack:**

```text
XSS in app origin
   -> request to same-origin BFF /api/orders/42/cancel
   -> browser automatically sends session cookie
   -> BFF validates cookie
   -> BFF calls Orders API using its stored AT
   -> order gets canceled if endpoint permissions allow
```

**What the BFF prevented:** scripts generally cannot copy raw OAuth access/refresh tokens off the client or refresh tokens directly at the AS.

**What the BFF did not prevent:** XSS can **abuse active privileges** through same-origin requests.

**Fix:**

- Remove widget/sink/third-party compromise; apply CSP and sandbox isolation where suitable.
- Backend verifies resource ownership/tenant and operation-specific permissions.
- Require step-up/re-auth on high-risk actions per policy (recognizing it is not absolute while XSS stays active).
- Enforce auditing and rate limits on destructive operations.
- Maintain independent CSRF controls for cookie-auth endpoints.
- Revoke sessions and invalidate API access per incident severity.

**Lesson:** **`HttpOnly` curbs token extraction; it does not eliminate same-origin script action abuse.**

## 31. Case Study C — Fixing CORS by Weakening Security

**Context:** an SPA at `https://app.example.com` calls Orders API at `https://orders-api.example.com`. The browser sends a preflight `OPTIONS` because of `Authorization`, and the gateway replies 401.

**Wrong fix:** disabling authentication across the API or allowing all origins with credentials to "clear the CORS error." This conflates **browser cross-origin policy**, **OAuth authentication**, and **XSS**.

**Proper design:**

1. Handle preflights for allowlisted origins, methods, and headers without requiring an AT.
2. Keep full validation on actual requests: issuer, audience, expiry, scope, and business permissions.
3. Never move ATs into URL/query strings to dodge preflight.
4. Never assume scripts from a CORS-allowed origin are automatically benign; stored XSS in that origin stays dangerous.
5. Test requests from attacker origins, cookie credentials, and CORS response headers.

**Lesson:** CORS neither replaces OAuth nor fixes DOM XSS.

## 32. Case Study D — DPoP Token Key Unextracted Yet Still Abused

**Context:** an SPA keeps a non-extractable DPoP private key and issues proofs via a worker. A malicious script runs inside the same origin.

**What stays protected:** if an attacker copies only the raw DPoP-bound AT without the proof key, replaying the standalone token from another machine fails.

**Remaining gap:** same-origin malicious scripts can invoke **the worker signing API itself** if exposed openly, generating valid authenticated requests during the active session without ever exporting raw private bytes.

**Mitigations:** restrict which operations/URLs the signer accepts—never expose a generic signing oracle—verify DPoP proofs at the RS (`htm/htu/ath/iat/jti/nonce/cnf.jkt`), enforce resource ACLs, fix XSS, and support revocation/remote logout on suspected compromise.

**Lesson:** Sender binding mitigates **token-only theft**, not broken browser code integrity.

## 33. Case Study E — Bearer Token Leaked via Gateway Logs Without XSS

**Context:** the app properly sends the AT in `Authorization`. The API gateway logs all incoming headers into the observability pipeline, exposing tokens to log viewers.

**Misconception:** "HTTPS protected the header"—true for transport, false **after TLS termination**.

**Mitigations:**

1. Redact `Authorization`, `Cookie`, `DPoP`, `Set-Cookie`, and token form fields across gateways, BFFs, meshes, RSs, and APMs.
2. Lock down log/trace retention and access controls.
3. Use short AT TTLs, narrow audience scopes, and PoP where needed.
4. On detecting a leak, revoke related tokens/grants and track RS revoke-to-deny SLOs.
5. Never paste full JWTs into support tickets to "help debug"; JWS JWTs decode publicly.

**Lesson:** Headers carry credentials in transit—they are not secret vaults once requests hit servers.

## 34. Common Anti-Patterns

| Anti-Pattern | Flaw or Consequence | Proper Fix |
| --- | --- | --- |
| Treating `Authorization` header as XSS-proof | Scripts still read JS-reachable tokens | Threat-model token storage and JS reachability |
| Infinite-lived RTs in `localStorage` | XSS steals long-lived credentials | BFF or rotation/PoP/TTL per security BCP |
| Treating `sessionStorage` as completely safe | Same-tab XSS still reads it | Safe rendering, defense in depth |
| Assuming in-memory ATs cannot be abused | XSS can still drive API requests | Protect origin and enforce backend authz |
| Encrypting tokens with a key inside the JS bundle | Same-origin XSS accesses key/decrypt path | Move secrets across a server boundary |
| Rendering user input via `innerHTML` | DOM XSS | `textContent` or vetted sanitizer |
| Regex-based custom sanitizers | HTML parser bypasses | Maintained library tested across contexts |
| Unreviewed raw HTML escape hatches | Bypasses framework auto-escaping | Centralize reviews and sanitization |
| `href` accepting arbitrary schemes | Script/navigation abuse | URL protocol/origin allowlist |
| Trusting all third-party `<script>` tags | Supply-chain scripts inherit origin privileges | Pinning, minimal scripts, iframe isolation |
| Broad CSP `unsafe-inline` | Leaves broad script-injection surfaces | Strict nonce/hash CSP |
| Treating CSP `connect-src` as an XSS cure | XSS still calls same-origin APIs | Fix entry/sinks, authZ, and CSP |
| Trusted Types policy returning raw input | Nullifies Trusted Types | Centralized sanitizing policy |
| Treating CORS as authentication | Allowed origin with invalid token | Enforce OAuth validation at API |
| Wildcard CORS with cookies | Cross-origin data leaks | Exact-origin credentialed CORS allowlist |
| Requiring bearer tokens on `OPTIONS` | Browser preflights fail with 401 | Dedicated preflight handling |
| Moving AT to URL to skip preflight | Leaks via history/logs/Referer | Use `Authorization` header |
| Assuming CORS stops XSS inside app origin | Malicious script runs in allowed origin | XSS prevention and CSP |
| Assuming BFF + HttpOnly makes XSS harmless | Scripts still session-ride and read responses | Per-request authZ, fix XSS |
| Treating HttpOnly as CSRF defense | Browser still auto-attaches cookies | CSRF/Origin/SameSite controls |
| Treating SameSite as sole CSRF defense | Same-site cross-origin and browser edge cases | Defense in depth |
| Logout only deletes browser cookie | Stolen session may remain valid server-side | Backend session invalidation |
| BFF proxying arbitrary URLs with AT | SSRF and token exfiltration | Fixed upstream allowlist |
| Sending Orders AT to Payments API | Token audience confusion | Audience-specific token selection |
| Hardcoding client secrets in SPA bundles | Publicly extractable secret | Public client PKCE or BFF |
| Using PKCE as XSS defense | Code exchange differs from token storage | Independent XSS controls |
| Treating JWE as bearer replay protection | Ciphertext can still be copied and replayed | PoP, TTL, and revocation |
| Treating opaque tokens as non-secret | Raw handles remain bearer credentials | Secure storage and log redaction |
| Validating JWT signature without object authZ | Broken object-level authorization | Resource ACLs and tenant checks |
| Assuming DPoP non-extractable keys stop all XSS | Malicious code can invoke key/signing APIs | Isolate signer and prevent XSS |
| Long token lifetimes without revocation checks | Large blast radius post-leak | Short TTLs, family/grant revocation |
| Logging `Authorization`/`DPoP`/`Cookie` | Credential leakage | Redact at every hop |
| Backend forwarding bearer across external redirects | Token disclosure | Disable untrusted redirects |
| Trusting `X-User` headers from the internet | Header spoofing | Authenticate gateway trust boundary |
| Accepting conflicting duplicate Authorization headers | Parser disagreement | Reject ambiguity |
| Mixing User A's cookie with User B's AT | Confused deputy / account mix-up | Single clear auth model |
| Cleaning only frontend after XSS incident | Attackers retain copied tokens | AS/RS revocation and root-cause fix |

## 35. Authorization Header and XSS Test Matrix

Assumptions:

- SPA at `https://app.example.com`, Orders API at `https://orders-api.example.com`.
- Issuer `https://auth.example.com`; AT is JWT or opaque per profile.
- SPA uses Authorization Code + PKCE; BFF is an alternative holding tokens server-side.
- BFF issues an `HttpOnly` session cookie to the browser and calls downstream RSs with dedicated access tokens.
- RS enforces issuer, audience, expiry, scope, token type, and object-level rights.
- CSP/Trusted Types/DPoP/mTLS are tested **where architecture and browsers actually support them**, never blindly enabled.
- Use test accounts/tokens solely in authorized environments; never harvest production tokens.

### 35.1. Authorization Header, Transport, and CORS

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 1 | SPA sends bearer AT to exact Orders API | Request succeeds when token and permissions are valid |
| 2 | Bearer AT placed in URL query | Test fails secure transport policy |
| 3 | Client reads host from user input and attaches AT | Never sends credentials outside allowlisted hosts |
| 4 | BFF accepts arbitrary URL and forwards Authorization | SSRF/token leak blocked |
| 5 | Orders AT sent to Payments API | Payments rejects wrong audience |
| 6 | Cross-origin browser fetch with Authorization | Preflight handled per CORS config |
| 7 | OPTIONS preflight without bearer AT | Preflight not forced through OAuth auth like actual calls |
| 8 | Valid allowed Origin with expired AT | API still returns token-invalid per profile |
| 9 | CORS allows app origin with wrong-issuer AT | API still rejects |
| 10 | CORS from non-allowlisted attacker origin | Browser cannot read protected response |
| 11 | Wildcard origin on credentialed response | Config blocked by security review |
| 12 | Redirect from Orders to attacker host while sending AT | Token never sent to untrusted destination |
| 13 | Backend client disables TLS hostname verification | Security test fails |
| 14 | Plaintext HTTP to token/API endpoint | Connection rejected per policy |
| 15 | Conflicting duplicate Authorization headers | Ambiguous credentials rejected |
| 16 | ID token sent as bearer AT | Resource server rejects wrong token type |
| 17 | Refresh token sent as bearer AT | Resource server rejects wrong token type |
| 18 | Cached preflight skips token check on actual call | Authentication still enforced on every actual request |
| 19 | Request `Authorization` reflected in error response | Never echoes token value |
| 20 | CORS bug "fixed" by disabling JWT verification | Security test fails |

### 35.2. XSS Sources, Sinks, and DOM Rendering

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 21 | Order title contains untrusted HTML markup | Rendered as plain text; scripts do not execute |
| 22 | Stored order note holds event-handler attribute | Handler never fires on render |
| 23 | Query `search` echoed into HTML | Proper contextual escaping |
| 24 | `location.hash` assigned to unsafe `innerHTML` | Regression catches DOM XSS |
| 25 | HTML attribute receives untrusted data | Proper attribute escaping/validation |
| 26 | Link `href` receives `javascript:` | URL scheme rejected |
| 27 | Link `href` receives disallowed `data:` | Rejected |
| 28 | Rich text contains unsafe event attributes | Stripped by sanitizer |
| 29 | Sanitized output concatenated back with raw HTML | Regression catches sanitization bypass |
| 30 | Regex stripping only literal script tags | Security test catches bypass |
| 31 | React `dangerouslySetInnerHTML` with raw user data | Test fails |
| 32 | Vue `v-html` with raw user data | Test fails |
| 33 | Angular security-bypass API used arbitrarily | Review/test fails |
| 34 | SSR template injects user data into script context | Encoding/serialization prevents XSS |
| 35 | Hydration response embeds raw RT | Security test fails |
| 36 | Popup `postMessage` from attacker origin | Checks origin/source/schema/state |
| 37 | Sensitive `postMessage` uses wildcard `targetOrigin` | Blocked by security review |
| 38 | Malformed/mutation HTML passed to sanitizer | Regression tests block execution |
| 39 | API JSON string passed into `innerHTML` | Never parsed as raw HTML outside trusted policies |
| 40 | CSP report contains full JWT or PII | Minimized/redacted reporting |

### 35.3. Browser Token Storage and JavaScript Reachability

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 41 | SPA keeps AT in `localStorage` | Threat test flags same-origin read risk |
| 42 | SPA keeps RT in `sessionStorage` | Not treated as XSS-resistant |
| 43 | AT in memory only yet scripts call frontend APIs | Threat test flags action abuse |
| 44 | RT encrypted with key inside frontend bundle | Not treated as security isolation |
| 45 | IndexedDB holds same-origin accessible AT | Threat test records exposure |
| 46 | Attempt to export raw non-extractable Web Crypto key | API refuses export per key policy |
| 47 | XSS calls worker DPoP signing interface | Review constrains signing-oracle operations |
| 48 | Frontend `console.log` prints bearer token | Security test fails |
| 49 | Client APM captures `Authorization` header | Redaction strips token |
| 50 | Third-party script can read token state | Addressed in supply-chain threat model |
| 51 | Service Worker cache holds raw refresh token | Storage policy fails |
| 52 | AT appears in SSR hydration JSON | Security test fails |
| 53 | Browser extension holds network-read permissions | Endpoint compromise accounted for in threat model |
| 54 | Logout clears `localStorage` while AS RT stays active | Remote revocation test fails |
| 55 | BFF returns raw AT to JS despite BFF-only design | Security test fails |

### 35.4. BFF, `HttpOnly` Cookies, and CSRF

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 56 | BFF `__Host-session` sets proper Secure/HttpOnly/Path | Cookie flags/prefix valid |
| 57 | `__Host-` cookie sets `Domain` violating rules | Browser or config validator rejects |
| 58 | JS reads `HttpOnly` cookie via `document.cookie` | Raw session cookie hidden from JS |
| 59 | XSS uses session cookie to call BFF API | Test confirms action-abuse risk remains |
| 60 | XSS reads same-origin BFF JSON response | Never claim `HttpOnly` blocks response reads |
| 61 | Cross-site form POST mutates state via cookie | Rejected by CSRF/Origin controls |
| 62 | SameSite used as sole CSRF defense | Security review requires defense in depth |
| 63 | `GET /logout` mutates state | Test catches logout CSRF |
| 64 | Stolen session ID used after backend invalidation | Rejected |
| 65 | Session ID unrotated after login | Fix session fixation |
| 66 | BFF picks Orders AT for Payments resource | Upstream/token mapping rejects |
| 67 | BFF stores RT yet exposes it via debug endpoint | Security test fails |
| 68 | Two BFF pods refresh same RT0 concurrently | Single-flight/CAS/AS rotation controls race |
| 69 | App API lacks per-order ACL | Authorization regression fails |
| 70 | Local BFF logout leaves AS RT refreshable | Revocation workflow test catches gap |
| 71 | XSS reads CSRF token from app DOM | Never treat CSRF tokens as XSS protection |
| 72 | Browser session cookie sent over insecure transport | Rejected by `Secure` policy |
| 73 | BFF forwards raw cookies/AT to third-party analytics | Privacy/security test fails |
| 74 | BFF session User A paired with upstream token User B | Confused-deputy defense rejects |
| 75 | XSS invokes high-risk endpoint | Enforces resource authZ, step-up, and limits per policy |

### 35.5. CSP, Trusted Types, Third Parties, and Browser Policies

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 76 | Inline script without nonce under strict CSP | Blocked by enforced policy on supporting browsers |
| 77 | Static CSP nonce reused across multiple HTML responses | Caught by security test |
| 78 | CSP uses broad `unsafe-inline` | Review flags XSS execution surface |
| 79 | Injected `<base>` tag alters relative URLs | Blocked by `base-uri`/policy |
| 80 | `connect-src` unnecessarily allows attacker origins | Policy tightened |
| 81 | Strict `connect-src`, yet XSS calls same-origin BFF | Confirms backend authZ remains necessary |
| 82 | Trusted Types enforced against raw `innerHTML` | Blocked on supporting browsers |
| 83 | Trusted Types policy returns raw input | Policy review fails |
| 84 | Browser lacks Trusted Types support | Safe DOM rendering still protects |
| 85 | Sanitizer strips dangerous URL schemes | Test passes |
| 86 | Third-party CDN script altered despite SRI | Integrity mismatch blocked |
| 87 | Compromised analytics script calls Orders API | Blast-radius/incident threat test |
| 88 | Sandboxed iframe receives message from attacker | Origin/source/schema validation enforces |
| 89 | Report-Only CSP treated as enforced protection | Security review distinguishes report-only |
| 90 | CSP violation report contains sensitive URL/token | Redaction/minimization enforced |

### 35.6. Token Validation, DPoP, Revocation, and Operations

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 91 | JWT with bad signature despite parseable payload | RS rejects |
| 92 | Valid JWT signature with wrong audience | RS rejects |
| 93 | Unexpired JWT missing required scope | RS rejects |
| 94 | Valid scope for order owned by another tenant | RS ACL rejects |
| 95 | Copied and replayed opaque AT | Covered by threat model / PoP / TTL / revocation |
| 96 | Copied raw JWE bearer AT | Encryption does not prevent replay |
| 97 | Copied DPoP AT lacking signing key/proof | RS rejects |
| 98 | DPoP proof `ath` mismatches AT | RS rejects |
| 99 | DPoP proof `htu/htm` mismatches request | RS rejects |
| 100 | DPoP proof reuses `jti` | RS replay protection rejects |
| 101 | XSS invokes signer despite non-extractable key | Threat test evaluates signing abuse |
| 102 | Consumed RT0 reused via XSS or bug | AS triggers reuse detection and family policy |
| 103 | Revoked RT family yet successor RT presented | AS blocks refresh |
| 104 | Post-revocation JWT AT still unexpired at offline RS | Measures revoke-to-deny SLO/gap |
| 105 | Server logs contain raw `Authorization` | Redaction test fails |
| 106 | Proxy trusts caller-supplied `X-User` header | Header spoofing test fails |
| 107 | Shared cache returns User A's order to User B | Cache partition/authZ test fails |
| 108 | Post-logout open redirect passes token to foreign origin | Blocks credentials / untrusted redirects |
| 109 | AS revoke times out while UI reports remote logout complete | Incident workflow displays pending/unknown |
| 110 | XSS root cause fixed without revoking affected RT/AT | Incident playbook catches missing revocation |

### 35.7. End-to-End Testing

```text
Phase A: Valid OAuth flow
  SPA uses Authorization Code + PKCE.
  Browser sends Bearer AT in Authorization to intended API.
  RS validates issuer/audience/scope/type and resource ACL.

Phase B: XSS prevention
  Render untrusted order note and query string values.
  Assert textContent/sanitizer prevent execution.
  Verify CSP/Trusted Types behavior on supported browsers.

Phase C: Token reachability
  Under isolated test origin, simulate injected same-origin script.
  Observe risks in localStorage/sessionStorage/in-memory SPA.
  Confirm BFF never exposes raw AT/RT to browser.
  Observe BFF session-action risks despite HttpOnly cookie.

Phase D: CORS, CSRF and destination controls
  Test preflight OPTIONS without bearer.
  Confirm request still needs OAuth token and permissions.
  Test attacker origin, cross-site POST, redirects, BFF proxy.

Phase E: Incident and lifecycle
  Revoke RT family/affected ATs after simulated compromise.
  Confirm session invalidation and API revoke-to-deny SLO.
  Audit gateway/APM/CSP reports for raw credential leakage.
```

**Note:** This is a guiding test suite—not every feature is required in every app. Run selectively for your actual architecture across browser, CDN, gateway, BFF, and RS layers.

## 36. Production Deployment Checklist

1. **Architecture:** Does the SPA hold ATs directly, or does the browser hold only a BFF session cookie?
2. **Token exposure:** Are AT/RT absent from `localStorage`, DOM, SSR hydration, console, and APM?
3. **Transport:** Are access tokens sent strictly in headers to trusted endpoints over HTTPS?
4. **Audience:** Does each RS accept only ATs matching exact issuer, audience, role, and token purpose?
5. **Destination:** Does the BFF avoid sending bearer tokens to arbitrary URLs, open redirects, or third parties?
6. **Input sources:** Are untrusted HTML, API JSON, query/hash, `postMessage`, CSV, and rich text inventoried?
7. **DOM sinks:** Have `innerHTML/insertAdjacentHTML/eval/document.write` and raw HTML escapes been audited?
8. **Output encoding:** Do text, attribute, URL, JS, and CSS contexts use matching APIs?
9. **Rich text:** Is there a maintained sanitizer tested against mutations and dangerous URL schemes?
10. **Framework escapes:** Are `dangerouslySetInnerHTML`, `v-html`, and bypass APIs tightly controlled?
11. **CSP:** Are nonces/hashes, `script-src`, `base-uri`, `object-src`, `connect-src`, `form-action`, and `frame-ancestors` sound?
12. **CSP lifecycle:** Are nonces unique per response, tested in Report-Only before enforcement, and scrubbed of PII?
13. **Trusted Types:** Can they be enforced on supporting browsers without trivial pass-through policies?
14. **Third-party scripts:** Are dependencies minimized, pinned, audited, and isolated with SRI/sandboxes as suitable?
15. **CORS:** Are OPTIONS preflights, Allow-Origin/Methods/Headers, and credential flags properly configured?
16. **No CORS-as-auth:** Do actual requests always validate tokens and authorization?
17. **CSRF:** Do cookie-authenticated routes enforce CSRF tokens, Origin/SameSite, and Fetch Metadata controls?
18. **Cookies:** Are `Secure/HttpOnly/SameSite`, `__Host-` prefix, path, and domain properly configured?
19. **Session state:** Does the backend rotate/invalidate session IDs on login and logout?
20. **BFF token vault:** Are RT/AT strictly server-side with isolated session mapping and client permissions?
21. **BFF upstream:** Fixed endpoints, audience-specific ATs, zero arbitrary proxy forwarding?
22. **Public-client flow:** Authorization Code + PKCE with trusted AS, redirect, state, and nonce validation?
23. **Refresh tokens:** Rotation or sender-constraining, family tracking, lifetime limits, and revocation policy?
24. **DPoP/mTLS:** Per-request proofs/certificate bindings validated whenever tokens are sender-constrained?
25. **XSS vs. DPoP:** Never assuming non-extractable keys prevent all in-origin action abuse?
26. **JWT/opaque/JWE:** Never confusing payload confidentiality with bearer replay protection?
27. **AuthZ:** Does the RS enforce scope, tenant, object ownership, and live permissions?
28. **Logging:** Are `Authorization`, `Cookie`, `DPoP`, token forms, secrets, and PII redacted across every hop?
29. **Caching:** Are authenticated responses protected from leaking across users in shared caches?
30. **Logout:** Client cleanup + server session invalidation + RT/grant revocation?
31. **Revocation SLO:** Do RSs enforce TTL, introspection, denylists, or state checks meeting SLOs?
32. **Incident plan:** Fix XSS, assess token exposure, revoke affected credentials, and audit accessed data?
33. **Monitoring:** Track CSP violations, abuse patterns, invalid tokens, and credential leaks without logging secrets?
34. **Tests:** Ran applicable cases from the 110-case matrix across browser, proxy, BFF, AS, and RS?

## 37. Summary

The **`Authorization` header** is merely how an OAuth access token is presented in an HTTP request. Whenever an SPA lets JavaScript obtain a bearer token and attach it to `Authorization`, the **JavaScript execution context becomes part of the token security boundary**. Same-origin XSS can read JS-reachable tokens or abuse the app's own API calls.

A **BFF with a server-side token vault and `HttpOnly` session cookies** cuts the ability of browser scripts to copy raw OAuth tokens directly. Yet it **never makes XSS harmless**: malicious scripts can still use active sessions to call same-origin APIs and read browser-accessible responses.

Robust protection combines:

- Stopping code injection with **contextual escaping, safe DOM APIs, sanitizers, CSP/Trusted Types, and supply-chain controls**.
- Keeping credentials inside **appropriate trust boundaries**, never logging raw tokens or sending them to untrusted URLs.
- Understanding **SOP/CORS/CSRF/cookies** accurately: CORS is not authentication, and CSRF defenses do not cure XSS.
- Enforcing **OAuth/OIDC issuer, audience, token type, scope, expiration, sender proofs, and revocation**.
- Enforcing **resource-level business authorization** even when token signatures and DPoP proofs pass.
- Maintaining **logout, revocation, and incident response** when origins, sessions, or tokens are compromised.

Signed JWTs, encrypted tokens, `HttpOnly` cookies, and bearer headers each solve **only one piece** of security. Systems stay safe through **layered controls aligned with trust boundaries**.

## Further Reading

- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** presenting bearer access tokens over HTTP and token disclosure risks.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, public/confidential clients, access/refresh tokens.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization code exchange.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft, RT rotation/sender-constraining, redirect security.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-bound access tokens, proof validation/replay.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS sender binding.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens and grants.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active status and resource server policies.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims, audience, type, and profile validation.
- **RFC 7519 — JSON Web Token (JWT):** token format and claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** preventing token-type, key, and algorithm confusion.
- **OpenID Connect Core 1.0:** ID token validation, authentication transactions, and `state/nonce`.
- **OAuth 2.0 for Browser-Based Applications — IETF guidance:** SPA/BFF/browser client threats and token handling; consult current revisions when implementing.
- **MDN Web Docs — Fetch, CORS, Cookies, Content Security Policy, Trusted Types:** browser behavior and compatibility.
- **OWASP Cross Site Scripting Prevention Cheat Sheet:** contextual encoding, safe sinks, HTML sanitization.
- **OWASP Content Security Policy Cheat Sheet:** nonce/hash CSP, report-only/enforced rollouts.
- **OWASP Session Management / CSRF Prevention / HTML5 Security Cheat Sheets:** cookie/storage/session/CSRF threats.
- **OWASP OAuth2 Cheat Sheet / REST Security Cheat Sheet / API Security Top 10:** token handling and object-level API authorization.
