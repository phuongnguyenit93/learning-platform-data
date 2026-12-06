# CSRF in Cookie-Based APIs and Browser Assumptions

> **Chapter:** Protecting APIs Against Untrusted Input and Traffic  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A user is logged into an order-management portal at `https://app.shop.example`. Their browser holds a session cookie for `https://api.shop.example`. The user opens an untrusted website in another tab. That website can cause the browser to send an HTTP request to the Shipping API. **If the browser automatically attaches the session cookie and the API authenticates solely by cookie, the operation can execute with the user's privileges even though the user never intentionally triggered it.**

That is the essence of **Cross-Site Request Forgery (CSRF)**: exploiting a browser's automatic attachment of authentication proof (*ambient credentials*) to a service to force unintended actions on behalf of the account holder. In integration APIs, this flaw commonly surfaces when applications use **session cookies**, token-carrying cookies, or the **Backend for Frontend (BFF)** pattern while assuming "the API returns JSON" or "CORS is configured" is enough to stop CSRF.

This lesson belongs to `INTEGRATION_API_FUNDAMENTALS`: designing APIs as **communication contracts between systems**, spanning request–response, HTTP, data exchange, errors, versioning, reliability, security, and performance. For CSRF, the contract must clarify **which credentials travel automatically with requests, which origins may initiate actions, how legitimate client intent is proven, and how requests lacking proper proof are rejected**.

After this lesson, you will be able to:

1. Explain the CSRF attack model and the conditions under which **browsers automatically attach credentials**.
2. Distinguish **origin**, **site**, **same-origin**, **same-site**, and **cross-site**; understand why CORS and `SameSite` solve different problems.
3. Analyze the effects of `SameSite=Strict/Lax/None`, `Secure`, `HttpOnly`, `Domain`, `Path`, and the `__Host-` prefix.
4. Design layered CSRF defenses: **CSRF tokens**, `Origin`/`Referer` verification, **Fetch Metadata**, content-type restrictions, and accurate CORS configuration.
5. Distinguish APIs using **session cookies** from APIs using **Bearer tokens in `Authorization`**, **login/OAuth** flows, and **refresh/logout** endpoints.
6. Specify safe behavior for `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, HTML form requests, and preflighted JSON requests.
7. Design error contracts, logging, monitoring, and tests without leaking tokens or causing side effects before CSRF verification.

## 1. CSRF Is a **Request-Origin** Flaw, Not a Password Flaw

Suppose an API exposes a shipping-address update action:

```http
POST /v1/orders/ord_8245/shipping-address HTTP/1.1
Host: api.shop.example
Cookie: session=SESSION_SECRET_REDACTED
Content-Type: application/x-www-form-urlencoded

addressId=addr_new
```

In the legitimate flow, the user clicks update in their own app. Yet an attacker-controlled page can submit an **HTML form** targeting that endpoint. If the browser sends the session cookie under active policy and the server fails to verify initiation origin, the forged request executes under the user's identity.

In the classic scenario, the attacker **does not need to read the cookie** and **does not need to see the response**. They only need a state-changing request to reach the API alongside browser-attached credentials.

**Core point:** verifying "the cookie is valid and the user is logged in" answers **whose session it is**, not **whether the user intentionally initiated this change through a trusted UI**.

### 1.1. Conditions to Examine

| Condition | Question to Ask |
|---|---|
| Can another page send the request? | Which request types can an HTML form, navigation, image, or script initiate against this endpoint? |
| Does the browser auto-attach credentials? | Is the cookie sent under `Domain`/`Path`/`Secure`/`SameSite`? Are there other ambient credentials? |
| Does the endpoint have side effects? | Does the request create, edit, delete, charge, send email, or alter session state? |
| Does the server verify source/intent? | Are CSRF tokens, `Origin` checks, or equivalent defenses properly enforced? |
| Are there bypass paths? | Does the endpoint accept form content types, side-effecting `GET`, broad CORS, or same-site subdomains? |
| Does success require reading the response? | Many damaging actions complete before the attacking page learns the outcome. |

An arbitrary request is not automatically CSRF: it requires crossing a trust boundary and exploiting an action. Still, **never rule out CSRF merely because an API is RESTful or returns JSON**.

### 1.2. Example of a Browser Submitting a Form Request

This illustrates the **risk mechanism**, not a feature guide:

```html
<!-- Untrusted page: browsers can submit a cross-origin form. -->
<form action="https://api.shop.example/v1/orders/ord_8245/shipping-address"
      method="POST">
  <input type="hidden" name="addressId" value="addr_new">
</form>
```

The fact that a form **can be submitted** does not guarantee the cookie is **always** sent: that depends on `SameSite`, cookie scope, browser policy, and navigation context. If the cookie is withheld or the server validates CSRF properly, the operation fails.

## 2. What "Automatic Privileges" Do Browsers Have?

An API may be accessed simultaneously by:
- Browsers using session cookies;
- Mobile apps sending access tokens in headers;
- Backend service-to-service callers using OAuth client credentials;
- Tools authenticating with secrets or mutual TLS.

Each client type creates a **different threat model**.

### 2.1. Ambient Credentials

An *ambient credential* is authentication material that the environment automatically attaches to requests based on destination/session, rather than trusted app code explicitly setting it per call. Examples include **cookies**, browser-managed HTTP authentication, or certain client-certificate flows depending on setup.

With session cookies:

```http
GET /v1/account HTTP/1.1
Host: api.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
```

The browser decides whether to attach the cookie from the target URL and cookie policy. The JavaScript making a request **need not know the cookie's value**. Therefore, `HttpOnly`—which blocks JavaScript from reading cookies—**does not stop cookies from participating in CSRF**.

### 2.2. Bearer Tokens Explicitly Placed in `Authorization`

Conversely, an API accepting only:

```http
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

and using no cookies or ambient credentials on that endpoint typically **does not share the classic cookie-CSRF vector**, because external pages cannot compel browsers to pull an access token out of a trusted app's memory and attach it to headers.

Yet this **does not mean the API is immune to every attack**:
- Tokens can be stolen via XSS or leaked in logs;
- Misconfigured CORS can allow external origins to interact with the API;
- Refresh/session/login endpoints that still use cookies require CSRF review;
- If browsers or proxies auto-attach any other credentials, CSRF modeling still applies.

**Assess each endpoint by its actual authentication mechanism**, not broad labels like "the app uses OAuth" or "it's an SPA."

## 3. Origin and Site Are Two Different Concepts

### 3.1. Origin

In browsers, an **origin** is primarily defined by the triple:

\[
\text{Origin} = (\text{scheme},\text{host},\text{port})
\]

Examples:
- `https://app.example.com` and `https://api.example.com` are **different origins** (different hosts).
- `https://app.example.com` and `http://app.example.com` are **different origins** (different schemes).
- `https://app.example.com:443` and `https://app.example.com` share an origin via the default HTTPS port.
- `https://app.example.com:8443` is a **different origin** (different port).

The **Same-Origin Policy (SOP)** limits a page's ability to read or interact with resources on other origins per browser rules. Yet SOP **does not forbid sending all cross-origin requests**: pages can still navigate, submit forms, or load certain resources from other origins.

### 3.2. Site

In modern cookie policies, **site** generally uses *schemeful site*: scheme plus registrable domain per the Public Suffix List (with special rules for localhost/IPs). Two subdomains sharing a registrable domain and scheme are normally **same-site**, even though they are **cross-origin**.

Illustrative table assuming HTTPS everywhere and `example.com` as the registrable domain:

| Source → Target | Same-origin? | Same-site? | Notes |
|---|---|---|---|
| `https://app.example.com` → `https://app.example.com` | Yes | Yes | Same scheme, host, default port. |
| `https://app.example.com` → `https://api.example.com` | No | Yes | Different subdomains so cross-origin, still same-site. |
| `https://evil.example.com` → `https://api.example.com` | No | Yes | An untrusted subdomain can be a **same-site attacker**. |
| `https://attacker.test` → `https://api.example.com` | No | No | Cross-site. |
| `http://app.example.com` → `https://api.example.com` | No | No in schemeful-site | Different scheme. |

**Consequence:** `SameSite=Strict` or `Lax` cookies are not a complete defense against a malicious page on a **same-site subdomain**. Separating origins by subdomain does not equate to separating sites or trust levels.

### 3.3. Cookie `Domain` Differs from the Definition of Site

A cookie without a `Domain` attribute is **host-only**: sent solely to the exact host that set it (subject to `Path` and other rules). A cookie with `Domain=example.com` generally scopes across qualifying subdomains.

A host-only cookie for `api.example.com` **cannot be read directly by `evil.example.com`** merely for being same-site; however, when that page triggers a request to `api.example.com`, the browser **may attach the target's cookie** under `SameSite` rules. Thus host-only reduces cross-subdomain sharing/overwriting yet **does not replace CSRF protection**.

## 4. SOP and CORS Do Not Automatically Prevent CSRF

A common misunderstanding: "My backend doesn't enable CORS for unknown sites, so they can't call my API."

In reality there are two separate questions:

1. **Can the browser emit the request?**
2. **Can external JavaScript read the response or send requests requiring preflight?**

CORS primarily governs browser permission to read cross-origin responses and send non-simple cross-origin requests. **CORS is not a user-intent verification tool.**

### 4.1. Simple Requests Can Still Be Sent

An HTML form using `POST` with an accepted content type such as `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` can submit cross-origin **without triggering the CORS preflight that a custom-header JS request triggers**.

Not returning `Access-Control-Allow-Origin` blocks external scripts from reading the body, yet **side effects may already have occurred** if the request carried cookies.

### 4.2. JSON and Preflight Help Only When Designed Consistently

A cross-origin JS request with `Content-Type: application/json` generally requires preflight. If the server rejects preflight under CORS, the browser will not send **that specific actual request**. Still:
- The endpoint might also accept URL-encoded forms or `text/plain`;
- Frameworks might leniently parse JSON from disallowed content types;
- Attackers can use navigation/forms instead of JSON `fetch`;
- CORS might accidentally allow an untrusted origin;
- A same-site subdomain can launch attacks even if cookie policies stay intact.

**Requiring JSON-only + custom headers + a tight CORS allowlist** can be a valuable extra layer, yet never replaces auditing **every route into an endpoint** and enforcing proper intent verification.

## 5. Effects of `SameSite` Cookies

`SameSite` governs cookie transmission in cross-site contexts; it does not replace authentication or object authorization.

| Configuration | General Effect | CSRF Considerations |
|---|---|---|
| `SameSite=Strict` | Cookies generally withheld on cross-site requests, including top-level navigations from other sites. | Stronger cross-site protection, can impact UX and **does not block same-site subdomain attacks**. |
| `SameSite=Lax` | Cookies sent in many same-site contexts; on cross-site, typically sent on safe top-level navigations like `GET`. | Requires `GET` to be genuinely safe; never treat `Lax` as complete CSRF defense. |
| `SameSite=None; Secure` | Allows cookies in cross-site contexts where browser/privacy policies permit. | Higher CSRF risk for auto-submitted requests; requires active defenses. |
| `SameSite` omitted | Browsers vary; many modern browsers default to `Lax`. | **Never rely on implicit defaults**; some browsers have temporary grace windows for newly set cookies. |

### 5.1. `Lax` and `GET` Navigation

Suppose an API has a poorly designed endpoint:

```http
GET /v1/account/disable-notifications HTTP/1.1
Host: api.example.test
Cookie: session=SESSION_SECRET_REDACTED
```

If opening this URL **modifies settings**, users can be steered to it via a link. In top-level cross-site navigations, `SameSite=Lax` cookies may still be attached, turning any side-effecting `GET` into a CSRF vector.

**HTTP `GET`/`HEAD` must be safe by protocol semantics:** never design them to perform caller-intended mutations like charging payments, deleting data, or altering settings. Server-side logging, metrics, or caching do not turn `GET` into a business mutation.

### 5.2. `Lax` Does Not Mean "Blocks Every Cross-Site POST"

With explicit `SameSite=Lax`, cross-site form `POST`s generally do not receive the cookie under Lax rules. However, some browsers applying default-Lax behavior have historically allowed a **short grace window for newly created cookies** on certain top-level `POST`s, and browser policies evolve.

Never build security around "all browsers behave like the one I just tested." Set cookie attributes explicitly and add CSRF token/`Origin` checks commensurate with risk.

### 5.3. `SameSite=Strict` Does Not Block Same-Site Cross-Origin Requests

A page at `https://untrusted.example.com` has a different origin from `https://api.example.com` yet remains same-site. If a subdomain is untrusted or compromised, `SameSite` cookies can still be sent to the API. Thus **all subdomains within a site are not equally trustworthy**.

### 5.4. Third-Party Cookie Policies Are Not an API Security Contract

Browsers and user settings may block or partition cross-site cookies, breaking or altering integration flows. Never rely on "Browser X currently withholds that cookie" as your **sole CSRF defense**; equally, never promise `SameSite=None` cookies will work in every browser.

## 6. Other Cookie Attributes and Their Limits

Example server-side session cookie:

```http
Set-Cookie: __Host-session=SESSION_SECRET_REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
```

Attributes:

| Attribute | Solves | Does Not Solve |
|---|---|---|
| `Secure` | Restricts cookie transmission to secure connections per browser rules. | Does not prove request intent is legitimate. |
| `HttpOnly` | Prevents normal JavaScript from reading the cookie via `document.cookie`. | Does not stop browsers from attaching the cookie on forged requests. |
| `SameSite` | Reduces cookie attachment in certain cross-site contexts. | Does not comprehensively stop same-site subdomains or side-effecting `GET`. |
| `Path` | Scopes cookie by URL path. | Not a hard security boundary between apps sharing a host. |
| Omitting `Domain` | Creates a host-only cookie under normal conditions. | Does not stop another same-site origin from initiating requests to that host. |
| `__Host-` prefix | In compliant browsers, requires `Secure`, `Path=/`, no `Domain`, set from a secure origin. | Does not check CSRF tokens or `Origin`. |
| `Max-Age` / `Expires` | Sets browser cookie lifetime. | Does not immediately revoke server sessions; requires server-side session management. |

**Never use cookie scope in place of tenant authorization.** Holding a cookie for Tenant A never authorizes a request carrying `?tenantId=B` to read B; the API must verify permissions on objects and actions.

### 6.1. Cookies Holding JWTs Still Carry CSRF Risk

If a JWT is stored in a cookie and the server reads it from the `Cookie` header, from a CSRF perspective the credential **is still attached automatically by the browser**. Whether the token format is a JWT or an opaque session ID does not alter this principle.

### 6.2. Distinguish CSRF Goals from XSS Goals

- `HttpOnly` reduces JS reading of session cookies, yet CSRF can still occur.
- **CSRF tokens** block requests from origins lacking access to the valid token, yet **do not cure XSS**: malicious scripts running inside the trusted origin can generally read page-embedded tokens or invoke APIs with the user's authority.
- **CSP, output encoding, input controls, third-party script hygiene**, and anti-XSS measures must run in parallel.

## 7. Endpoint Categories to Audit for CSRF

Risk is not limited to `POST /transfer`. Classify endpoints by **side effects and authentication method**, not HTTP method alone.

| Example Endpoint | Has Side Effects? | Needs CSRF Review When Using Cookies? |
|---|---|---|
| Read-only `GET /v1/orders` | No per contract | Still protect data with auth/CORS, though write-style anti-CSRF isn't needed if `GET` is genuinely safe. |
| `POST /v1/orders` create order | Yes | Yes. |
| `PATCH /v1/profile` edit profile | Yes | Yes. |
| `DELETE /v1/addresses/{id}` | Yes | Yes—even though plain HTML forms don't send `DELETE`, method overrides may exist. |
| `POST /v1/payments` | Yes, high risk | Yes, plus idempotency, anti-fraud, and appropriate confirmation. |
| `POST /logout` | Modifies session state | **Logout CSRF** possible; requires explicit policy. |
| `POST /login` | Creates/switches login session | **Login CSRF / session confusion** possible. |
| `POST /oauth/callback` or redirect callback | Changes authorization state | Use `state`/`nonce`/PKCE and flow session binding; never rely solely on `SameSite` cookies. |
| `POST /refresh` with refresh cookie | Issues/rotates tokens | Evaluate CSRF and refresh abuse even if API calls use `Authorization` headers. |
| Cookie-authenticated WebSocket handshake | Opens message-capable channel | Verify `Origin` and auth/authorization; CORS does not protect WebSockets like `fetch`. |

### 7.1. Method Overrides Create Bypass Paths

An app checking CSRF only on `DELETE` while accepting `POST` forms with `_method=DELETE` or `X-HTTP-Method-Override` (when supported by frameworks) can be bypassed if middleware inspects the method before resolution. Check the **effective resolved action after routing/overrides**, not the raw pre-override method string.

### 7.2. State-Changing `GET` Is a Protocol Design Flaw

Never implement "delete order," "mark approved," or "send email" on `GET` merely to make email links convenient. Browsers, crawlers, prefetchers, proxies, link previews, or external pages can trigger `GET`. If an email needs a link, have `GET` render a confirmation page while the actual action executes via a properly verified request.

## 8. CSRF Tokens: Proving Requests Come from an Authorized Flow

A CSRF token is an **unpredictable value** issued or securely derived by the application for trusted clients to present on side-effecting requests. The goal is ensuring attackers on other origins **cannot learn or forge the valid token** through cross-site capabilities alone.

### 8.1. Synchronizer Token Pattern

In a server-side session model:

1. The server generates a random CSRF token using a cryptographic PRNG.
2. Binds the token to the **session** or an equivalent protected context.
3. Delivers the token to the trusted app via HTML/form fields or an appropriately protected same-origin API.
4. The client submits the token in a hidden form field or header such as `X-CSRF-Token` on write operations.
5. The server verifies the token is valid, matches the session, and satisfies usage conditions **before mutating state**.

Example request from a trusted app:

```http
PATCH /v1/orders/ord_8245 HTTP/1.1
Host: api.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
Content-Type: application/json
Origin: https://app.shop.example
X-CSRF-Token: CSRF_TOKEN_REDACTED

{
  "deliveryNote": "Call before delivery"
}
```

**This is an example**, not a real token value. The server binds session and token in trusted storage. Checking the token **does not replace** session authentication, object authorization, or JSON validation.

### 8.2. Where to Issue Tokens?

Options include:
- Embedding in a hidden field of HTML rendered from a trusted origin.
- Returning in session metadata or a `GET /session/csrf` endpoint with proper auth, CORS, and caching policies.
- Attaching to controlled responses (never publicly cached or logged).

Example:

```http
GET /v1/session/csrf HTTP/1.1
Host: api.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "csrfToken": "CSRF_TOKEN_REDACTED"
}
```

If the frontend is cross-origin yet same-site, the token-issuing endpoint needs an **exact CORS allowlist** so only trusted origins can read the token. Never accidentally expose CSRF tokens to arbitrary origins via unvalidated `Origin` reflection.

### 8.3. Never Put Tokens in URLs

Avoid:

```text
POST /v1/orders?csrfToken=SECRET_VALUE
```

URLs end up in browser history, referrers, reverse-proxy logs, and monitoring tools. Send CSRF tokens in an **allowed request body** or **custom header** over TLS, and redact raw tokens from logs and tickets.

### 8.4. Per-Session vs. Per-Request Tokens

- **Per-session tokens:** easier to integrate and avoid breaking multi-tab workflows, though requiring rotation/invalidation on session changes.
- **Per-request tokens:** can limit replay in some models but complicate multiple tabs, retries, and async calls.
- **Expiring tokens:** define clear expirations and how clients refresh tokens while a session stays valid.

Do not treat **rotating the token after every response** as mandatory for every API; it easily breaks concurrent requests and UX. Choose based on threat model, session policy, and server verification capabilities.

## 9. Double-Submit Cookie: Naive vs. Secure Versions

Another pattern is **double-submit cookie**:
- A CSRF value lives in a cookie dedicated to the CSRF flow;
- Trusted client code reads/obtains it and echoes it in a header or form field;
- The server verifies the expected relationship between both copies and the session.

The pitfall is **naive double-submit**, which checks only `cookieValue === headerValue` without binding the value to a session or identity. If an attacker can perform **cookie injection** via a weak subdomain or another vector, they can plant a chosen cookie value and trigger a matching request pair.

### 9.1. Session-Bound Signed Double-Submit

A stronger design uses a **HMAC/signature keyed by a server secret and bound to a protected session identifier**. Conceptually:

```text
csrfNonce = random()
sessionBinding = server-side session identifier or protected session value
csrfMac = HMAC(serverSecret, encode(sessionBinding, csrfNonce))
csrfToken = encode(csrfNonce, csrfMac)

On receiving a request:
- Authenticate the session.
- Extract nonce + MAC from the token.
- Recompute MAC from the active session.
- Verify MAC using constant-time comparison.
- Verify token in header/form matches published cookie/token policy.
- Proceed only after all checks succeed.
```

This pseudocode is **not a complete implementation**. You must specify unambiguous encoding, key rotation, expiration, size limits, optional anti-reuse rules, cookie scoping, and error handling. Whenever your platform offers a battle-tested CSRF framework, **prefer it over rolling custom cryptography**.

### 9.2. Must the CSRF Cookie Be `HttpOnly`?

If JavaScript must read the **CSRF cookie** to place it in a custom header, that specific cookie may be **non-`HttpOnly`** by design while the **session cookie remains strictly protected**. That does not turn a CSRF token into an access token, nor make it harmless; protect against XSS, mis-scoping, and misconfigured CORS.

### 9.3. Do Not Equate Double-Submit with "Two Cookies"

Sending two cookies automatically in the same request **proves no user intent**: browsers can attach both under cookie rules. There must be an element that a cross-origin page cannot read or supply through trusted mechanisms, verified properly on the server.

## 10. Checking `Origin`: Request Initiation Context

Browsers routinely attach an `Origin` header on many requests, especially state-changing or CORS requests. The server can check whether the incoming `Origin` belongs to an allowlist authorized to initiate the action.

Example:

```http
POST /v1/orders/ord_8245/cancel HTTP/1.1
Host: api.shop.example
Origin: https://app.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
X-CSRF-Token: CSRF_TOKEN_REDACTED
Content-Type: application/json

{"reason": "USER_REQUESTED"}
```

Allow **exactly** `https://app.shop.example` (scheme, host, and port per configuration), never a substring match like `Origin.endsWith("example.com")`, which invites lookalike hosts and canonicalization flaws.

### 10.1. Defining an Origin Policy

A policy may:
- Require `Origin` to match a **configured allowlist** per environment/tenant for browser-initiated mutations.
- Avoid equating `same-site` with `trusted-origin`; third-party-operated subdomains may be untrusted.
- When `Origin` is absent or `null`, **never treat it as valid by default**; apply a published fallback (CSRF token, verifiable `Referer`, or reject).
- Never derive target origin from client-supplied `Host` or `X-Forwarded-Host` unless set by a trusted reverse proxy.

### 10.2. `Origin` Can Be Absent in Legitimate Contexts

Not every HTTP client sends `Origin`. Server-to-server callers have no browser origin concept; some browsers or privacy settings omit it or send `Origin: null` in special cases.

Therefore, **"missing Origin = Permit"** is too dangerous for cookie-authenticated writes, while **"missing Origin = Deny everything"** breaks non-browser clients sharing an endpoint. Separate **authentication mechanisms and policies by client class**, or rely on independent CSRF tokens and verification rules.

## 11. `Referer` Is a Supplementary Signal, Not Trusted by Default

The `Referer` header (historically misspelled in HTTP) can reveal the source page URL when `Origin` is absent. However:
- It may be stripped by `Referrer-Policy`, privacy settings, or intermediaries;
- It may contain paths/queries with sensitive data and should not be logged verbatim;
- Origin extraction must use **standard URL parsing**, not substring searches;
- Non-browser HTTP clients can forge headers freely;
- A missing or invalid `Referer` must never default to allowing the request.

If using `Referer` as a fallback, define strict rules: accept only secure schemes and exact allowed origins, reject prefix tricks like `https://app.example.com.attacker.test`, and when unverifiable, **do not execute the operation** without other proof.

**`Origin`/`Referer` checks do not replace authentication.** They provide browser request context within a defined threat model, not general credentials for backend clients.

## 12. Fetch Metadata: Browser Signals for Defense in Depth

Modern browsers send **Fetch Metadata request headers** such as:
- `Sec-Fetch-Site`: `same-origin`, `same-site`, `cross-site`, or `none`;
- `Sec-Fetch-Mode`: e.g., `navigate`, `cors`, `no-cors`;
- `Sec-Fetch-Dest`: usage destination such as `document`, `image`, or `empty`;
- `Sec-Fetch-User`: indicates certain user-activated navigations.

Browsers attach these headers so servers can assess **request initiation context** in supporting environments.

### 12.1. Conceptual Policy Example

```text
If endpoint has side effects and uses session cookies:
  - If Sec-Fetch-Site = cross-site:
      Reject unless endpoint has an explicitly reviewed exception.
  - If Sec-Fetch-Site = same-site:
      Do not assume trusted: verify subdomain and Origin/CSRF token.
  - If Sec-Fetch-Site = same-origin:
      May proceed through remaining checks.
  - If header is missing:
      Do not auto-allow; enforce token/Origin/fallback policy.
  - Whichever branch proceeds:
      Still check session, CSRF intent proof, resource permissions, and input.
```

This is **guidance**, not a one-size-fits-all policy. Endpoints like specialized login flows, payment-provider callbacks, or non-browser webhooks have distinct needs and should separate channels and authentication.

### 12.2. Same-Site Does Not Mean Same-Origin

`Sec-Fetch-Site: same-site` can arrive from `https://untrusted.example.com` targeting `https://api.example.com`. If subdomains carry different trust levels, a policy permitting all `same-site` traffic is overly broad. Pair an **Origin allowlist** with session-bound tokens to distinguish origins cleanly.

### 12.3. Fetch Metadata Headers Are Not Always Present

Non-browser HTTP clients, older browsers, or specific contexts may omit them. Policies relying solely on Fetch Metadata need explicit fallbacks and client-scope boundaries. Never treat arbitrary client-sent headers as identity authentication.

## 13. Proper CORS When Frontend and API Differ in Origin

Suppose frontend `https://app.example.com` calls API `https://api.example.com` with session cookies. Both hosts are **same-site** when sharing scheme and registrable domain, yet remain **cross-origin**, requiring proper CORS for frontend JS to read responses.

### 13.1. Illustrative Credentialed CORS Configuration

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: X-Request-Id
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"status":"OK"}
```

When browsers send credentials and CORS must let a trusted frontend read responses, return the **specific allowed origin**; never use `Access-Control-Allow-Origin: *` with credentialed CORS. Never reflect arbitrary `Origin` headers without checking an allowlist.

For requests carrying custom header `X-CSRF-Token`, preflight sends:

```http
OPTIONS /v1/orders/ord_8245 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
```

The response allows **only the matching origin, headers, and methods** per policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

This illustrates **CORS preflight**, not the full security config. `OPTIONS` preflights omit session credentials like actual requests per browser behavior; define preflight rules carefully without exposing update endpoints.

### 13.2. Allowing JS via CORS Does Not Grant Business Permissions

Even for an allowed origin:
- Requests still need valid sessions/tokens;
- CSRF tokens must pass when required;
- Scope/tenant/resource authorization must run;
- Missing `Access-Control-Allow-Origin` does not prove a `POST` never reached the server;
- When same-site yet cross-origin, `SameSite` may transmit cookies, yet CORS is still needed for JS to read responses.

### 13.3. Why Wildcard Subdomain Configs Are Risky

Allowing all `*.example.com` can inadvertently trust:
- Third-party hosted services;
- Weakly secured staging/test subdomains;
- Subdomains vulnerable to takeover;
- Legacy applications containing XSS.

Once those origins can read responses carrying CSRF tokens or session metadata, defensive boundaries break down. **Evaluate every origin's trust level**, not domain suffixes alone.

## 14. JSON-Only, Custom Headers, and Preflight: A Conditional Defense Layer

Some systems accept only `Content-Type: application/json` for writes and require `X-CSRF-Token`. An external site cannot easily make a cross-origin `fetch` with a custom header if preflight rejects it. This adds meaningful defense when:
- Endpoints **strictly reject** `application/x-www-form-urlencoded`, `multipart/form-data`, and `text/plain` unless equivalent CSRF controls apply;
- No side-effecting `GET` or method-override paths exist;
- The CORS allowlist is tightly controlled;
- API gateway and application agree on content-type and method parsing;
- CSRF tokens are verified against the active session, not merely checked for header presence.

### 14.1. Checking Header Presence Alone Is Insufficient

An endpoint checking only:

```text
if request.headers.contains("X-CSRF-Token") then allow
```

proves neither token validity nor session binding. Attackers might supply custom headers via misconfigured CORS, mobile wrappers, or non-browser HTTP clients. Whenever an API accepts non-browser clients, **headers are untrusted input**, not standalone proof of authorization.

### 14.2. Treat Content-Type as a Contract Term

If a body requires JSON, verify `Content-Type` and parse only that format. Never accept `text/plain` containing JSON and parse it as `application/json` for convenience. When HTML forms must be accepted, apply a **form-compatible anti-CSRF mechanism** such as session-bound hidden fields.

### 14.3. Avoid Parser Discrepancies Across Layers

Gateways and services can disagree on `Content-Type`, duplicate headers, method overrides, URL decoding, and body structure. If the gateway treats a request as safe while the service executes a write, CSRF checks can be bypassed. Test end-to-end and enforce controls where side effects are truly understood.

## 15. How Cookie APIs Differ from Header-Bearer APIs

| Characteristic | Session Cookie / BFF | Bearer Access Token Explicitly Set by JS/Backend in `Authorization` |
|---|---|---|
| Can browsers auto-attach credentials? | Yes, depending on cookie policies. | No automatic access token held by trusted app for cross-site forms. |
| Must evaluate classic CSRF? | **Yes**, especially on writes. | Rarely applies to pure Bearer-header endpoints lacking ambient auth; still audit cookie endpoints. |
| Is XSS still dangerous? | Yes; same-origin scripts can act through the session. | Yes; scripts can steal/use tokens depending on storage and architecture. |
| Does `SameSite` help? | Yes, as a cookie layer. | Does not apply directly to tokens sent solely in `Authorization`. |
| Does CORS matter? | Yes, if browser frontend is cross-origin. | Yes, if browser makes cross-origin requests. |
| Is per-resource authorization needed? | Always. | Always. |
| Do login/refresh/logout need separate design? | Yes. | Yes if cookies appear in those steps. |

### 15.1. BFFs Are Not "CSRF-Immune" Just Because Tokens Stay on the Server

A BFF architecture keeps OAuth access tokens server-side and gives the browser a session cookie. That **keeps tokens out of JavaScript**, yet the browser still auto-sends the **BFF session cookie**. If the BFF exposes `POST /payments`, `PATCH /profile`, or `POST /connect-service`, CSRF controls remain mandatory.

### 15.2. OAuth and OIDC Do Not Replace Anti-CSRF on Cookie APIs

OAuth 2.0 is an authorization framework; OIDC adds an identity layer. Neither guarantees session-based API endpoints are CSRF-safe. `state` in OAuth callbacks binds authorization responses to the right transaction/session, yet does not protect a cookie-authenticated `POST /v1/orders`.

## 16. Login CSRF, Logout CSRF, and OAuth Redirects

### 16.1. Login CSRF

An attacker can trick a victim into signing into **an attacker-controlled account** unknowingly. The victim then submits sensitive data into a session bound to the wrong account. This is **login CSRF / session swapping**—different from draining the victim's account, yet still damaging to privacy and identity integrity.

Protect login flows with transaction/session context, cookie policies, origin checks, and anti-CSRF where needed—never assume login endpoints "have no session yet so need no protection."

### 16.2. Logout CSRF

An external site can force browsers to request a logout endpoint, disrupting work or causing confusion. Though lower risk than fund transfers, logout is still a **session state mutation**. Never trigger logout solely on unconfirmed `GET` if policy requires preventing forced logouts; balance UX, security goals, and browser behavior.

### 16.3. OAuth/OIDC Callbacks Need `state`, PKCE, and Redirect Validation

In the authorization code flow:
- Client generates random `state` and **binds it to the initiating authorization/session**;
- Authorization server redirects to a pre-registered URI;
- Client verifies `state` before accepting the code/result;
- PKCE binds the code to `code_verifier` at token exchange;
- For OIDC, verify `nonce` and ID token claims per applicable profile.

Never replace `state` with a bare `SameSite` cookie. Equally, never slap a generic `X-CSRF-Token` header requirement onto a top-level navigation callback and break legitimate flows: callbacks must be **protected with protocol-appropriate mechanisms**.

## 17. Token Refresh, Session Rotation, and Multi-Step Flows

An SPA may send access tokens on main API calls while keeping the refresh token inside an **`HttpOnly` cookie** so the backend can issue fresh tokens. Consequently, `POST /auth/refresh` faces risks from unintended requests:
- Triggering unexpected refresh-token rotation;
- Generating heavy load or breaking sessions during concurrent calls;
- Triggering session/state changes even when the response is unreadable;
- Leaking tokens in responses if CORS is misconfigured.

Defenses combine CSRF tokens, `Origin`/Fetch Metadata, suitable `SameSite`, refresh-token rotation, session binding, and tight origin controls for response reads.

### 17.1. Never Reuse Refresh Tokens as CSRF Tokens

A refresh token is a **sensitive credential** for minting new tokens. A CSRF token is **anti-forgery proof** tied to session policy. Reusing a sensitive credential as an anti-CSRF token adds exposure paths and blurs privilege boundaries.

### 17.2. Establish Sessions Cleanly After Login

Upon successful login/authorization, apply appropriate session rotation / fixation defenses. Old CSRF tokens bound to pre-login sessions may need rotation per policy. Clients must handle expired anti-CSRF tokens and fetch fresh ones without forcing users to repeat side effects.

## 18. WebSockets and Contexts Where Fetch CORS Does Not Apply

Browsers can open WebSockets to different origins. A WebSocket handshake can carry cookies under cookie policies, yet **CORS does not apply in the same preflight/`Access-Control-Allow-Origin` model as `fetch`**. Relying solely on cookies without checking `Origin` and connection permissions risks **Cross-Site WebSocket Hijacking**.

When using WebSockets:
1. Authenticate sessions or tokens via supported mechanisms;
2. Validate `Origin` against an allowlist for browser clients;
3. Enforce authorization per channel/room and per message/action;
4. Limit message size, message rate, and session lifetime;
5. Never treat an open socket as permanent permission after user revocation;
6. Avoid placing sensitive tokens in URLs unnecessarily.

Never equate WebSockets with HTML form `POST`s; design protections specifically for the protocol.

## 19. Multi-Layer Defense Architecture for Cookie-Authenticated APIs

A practical model:

```mermaid
flowchart TD
    B[Browser frontend] --> G[API Gateway]
    G --> T{HTTPS + valid session?}
    T -- No --> X[401 / reject]
    T -- Yes --> M{Method / action has side effects?}
    M -- No --> A[Object + data authorization]
    M -- Yes --> O{Origin / Fetch Metadata valid?}
    O -- No --> F[403 / reject]
    O -- Yes --> C{CSRF token / intent proof valid?}
    C -- No --> F
    C -- Yes --> P[Parse + validate + authorize]
    P --> S[Execute business logic]
    A --> R[Safe response]
    S --> R
```

This is a **conceptual model**: real deployments may reorder parsing, identity lookup, and CSRF checks to avoid reading large bodies before rejection or accommodate flow-specific exceptions. The essential invariant is **zero side effects before all mandatory safeguards pass**.

### 19.1. Gateways Do Not Automatically Know Every Side-Effecting Route

A gateway can check `Origin`/Fetch Metadata by HTTP method, yet only the service understands business actions: accidental side-effecting `GET`s, method overrides, uploads, webhooks, and batches. If edge rules check only method lists, ensure services have no bypass paths. Enforce defenses via **trusted middleware/frameworks** and test every side-effecting route end-to-end.

### 19.2. Do Not Apply One CSRF Middleware Blindly to All Clients

An external partner webhook authenticated with its own signature/credential **carries no browser cookies** and does not need browser CSRF tokens. However, if a shared endpoint accidentally accepts both session cookies and webhook signatures, cleanly separate authentication and authorization paths to prevent falling back to the weaker path. Separate browser-session endpoints from machine-to-machine endpoints whenever possible.

## 20. Server-Side CSRF Check Pseudocode

TypeScript/Express-like **pseudocode** illustrating check order and rejection cases; do not copy verbatim as a production CSRF library:

```ts
type AuthContext = {
  kind: "browser-session" | "service-bearer";
  sessionId?: string;
  principalId: string;
};

async function protectStateChangingRequest(req: RequestLike) {
  const auth = await authenticateRequest(req);
  if (!auth) throw new HttpError(401, "AUTH_REQUIRED");

  const action = routePolicy.resolveEffectiveAction(req);
  if (!action.isStateChanging) {
    return auth;
  }

  // APIs accepting only Bearer with no ambient credentials
  // follow a different CSRF model; never skip authorization.
  if (auth.kind === "browser-session") {
    const origin = req.headers["origin"];
    const metadata = req.headers["sec-fetch-site"];

    // Origin and Fetch Metadata are supplementary signals.
    // Allowlist must compare scheme/host/port, never substrings.
    if (!originPolicy.isApproved(origin, req)) {
      throw new HttpError(403, "CSRF_ORIGIN_REJECTED");
    }
    if (metadata === "cross-site") {
      throw new HttpError(403, "CSRF_CROSS_SITE_REJECTED");
    }

    // Load token from header/body bound to the exact session.
    const provided = req.headers["x-csrf-token"];
    if (!csrfVerifier.isValidForSession(provided, auth.sessionId)) {
      throw new HttpError(403, "CSRF_TOKEN_INVALID");
    }
  }

  // Never omit resource-level authorization after CSRF checks.
  await authorizeBusinessAction(auth, action, req);
  return auth;
}
```

**Illustrative limitations:** this assumes `originPolicy` explicitly handles missing/`null` `Origin` and browser request variants. Real APIs may also need form tokens, OAuth callbacks, token rotation, CORS/preflight, SSRF/redirect rules, cookie flags, and body-size limits. Never hand-roll a CSRF framework when your platform provides a tested one.

### 20.1. Enforce Before Side Effects

Ensure you never:
- Write to the DB or emit events before CSRF validation;
- Issue access tokens or rotate refresh tokens before required origin checks;
- Return `403` after a payment has already executed;
- Spawn a background job and only afterward discover an invalid `Origin`;
- Treat an authenticated user as reason to skip CSRF checks.

CSRF validation is an entry gate. Afterward, validation, per-object authorization, idempotency, and concurrency controls still apply.

## 21. Designing the HTTP Contract for Rejected Requests

### 21.1. Example Request Missing a CSRF Token

```http
PATCH /v1/orders/ord_8245 HTTP/1.1
Host: api.shop.example
Origin: https://app.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
Content-Type: application/json

{"deliveryNote":"Deliver at counter"}
```

Illustrative response:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_csrf_8245

{
  "type": "https://api.shop.example/problems/csrf-validation",
  "title": "Request could not be accepted",
  "status": 403,
  "code": "CSRF_VALIDATION_FAILED",
  "requestId": "req_csrf_8245"
}
```

`403` is a common choice for CSRF failures, though APIs may choose `400` or another documented code per error taxonomy. Key rules:
- **Zero side effects executed**;
- Stable error code and correlation ID;
- Never reveal expected CSRF tokens, session IDs, secrets, or overly detailed internal reasons;
- Distinguish CSRF failures from `401` missing sessions, `403` missing object permissions, and `5xx` dependency failures;
- Clients know how to obtain a fresh token/session **when permitted by contract**, without infinite retry loops.

### 21.2. Never Hide Failures Behind `200` `"success=false"`

Returning HTTP `200 OK` on CSRF rejection confuses SDKs, especially during retries and reconciliation. Use appropriate error statuses with Problem Details or consistent error contracts. Never let catch-all middleware turn CSRF rejections into `500` or unparseable HTML on JSON APIs where avoidable.

### 21.3. Do Not Leak Tenant Differences Unnecessarily

Rejecting CSRF before loading resources can avoid revealing whether a resource exists. Still, never use CSRF checks as an excuse to skip authorization once a request passes; IDs belonging to other tenants must remain denied.

## 22. Observability, Integration Support, and Operations

A useful log entry for a CSRF failure:

```json
{
  "timestamp": "2026-11-27T03:00:00Z",
  "requestId": "req_csrf_8245",
  "route": "PATCH /v1/orders/{id}",
  "httpStatus": 403,
  "errorCode": "CSRF_VALIDATION_FAILED",
  "authMechanism": "browser-session",
  "originDecision": "NOT_ALLOWED",
  "fetchSite": "cross-site",
  "csrfDecision": "REJECTED",
  "sideEffectCommitted": false
}
```

**Hypothetical log**, not live system state. Only emit `sideEffectCommitted=false` when transactional ordering and check placement genuinely guarantee it—never infer it solely from returning `403`.

### 22.1. What to Measure

- Rate of state-changing requests rejected by **Origin**, **Fetch Metadata**, or **token**;
- Breakdown by route template, method, auth mechanism, and environment;
- CSRF failure spikes immediately following deployments, cookie policy updates, or frontend origin changes;
- Latency of CSRF middleware and token issuance, plus token rotation/expiry rates;
- CORS/preflight errors affecting legitimate users;
- Session/auth errors to distinguish them from CSRF failures.

Never log raw session cookies, access tokens, CSRF tokens, emails, or full `Referer` URLs containing sensitive query strings. Avoid putting request IDs or user IDs in metric labels due to high cardinality.

### 22.2. Rising CSRF Failures Do Not Always Mean an Attack

Possible benign causes include:
- Frontend deployed to a new origin missing from the allowlist;
- Session rotated while the client held a stale CSRF token;
- Load balancer mishandling or losing session state;
- Browser or cookie-policy changes;
- CDN mistakenly caching a page-embedded token;
- `SameSite=Strict` blocking external login redirects;
- Misconfigured CORS credentials or preflight.

Investigate via request ID, authorized user/session context, origin decision, timestamp, policy version, and business state. Never simply switch off CSRF protection to resolve an incident.

### 22.3. Performance and Availability

CSRF validation can be very cheap when bound cleanly to sessions in optimized middleware. Still, token issuance or session-store lookups can create load or failures:
- Limit payload and token lengths before parsing/verifying;
- Never run HMAC over unbounded input;
- Cache appropriately per scope and rotation policy;
- When the session/token store is unavailable, **never default to Permit** on state-changing requests;
- Prevent infinite retries on token endpoints from compounding outages.

## 23. Essential Test Matrix

| Case | Can Cookie Be Sent? | Expected Result |
|---|---|---|
| Same-origin browser, valid session, valid CSRF token | Yes per cookie policy | Proceeds **if** authorized and input is valid. |
| Untrusted cross-origin, cookie present, missing token | Depends on `SameSite`/context | Zero side effects. |
| Cross-site form `POST` to URL-encoded endpoint | Depends on `SameSite` | Blocked by required CSRF layers. |
| Cross-site top-level `GET` to read-only endpoint | `Lax` may attach cookie | No business mutation; data unreadable by external origin. |
| Cross-site `GET` to formerly side-effecting endpoint | `Lax` may attach cookie | Endpoint fixed so `GET` is safe; no mutation allowed. |
| Same-site cross-origin from untrusted subdomain | `SameSite` may allow cookie | Blocked by `Origin` allowlist / CSRF token. |
| Valid cross-origin frontend using cookie and custom CSRF header | Yes if credentials/cookie policy permits | Preflight + actual request succeed; token verified. |
| CORS arbitrarily allows all origins with credentials | Possible | Test flags **insecure configuration**. |
| Session cookie has `HttpOnly` without CSRF token | Cookie can still auto-send | `HttpOnly` must never count as sufficient protection. |
| Request omits `Origin` and Fetch Metadata | Depends on client/browser | Uses fallback policy or rejects; never auto-Permits. |
| Session A's CSRF token sent with Session B's cookie | Cookie B valid | Token mismatch → zero side effects. |
| Tampered, expired, or malformed token | Possible | Rejected with stable error; token never logged. |
| Cookie-based refresh endpoint called from external origin | Possible | No unauthorized rotation/issuance. |
| Login/OAuth callback missing or mismatched `state` | Flow-dependent cookie | Never binds wrong session/account. |
| WebSocket handshake from untrusted `Origin` | Possible | Privileged channel not opened solely on cookie. |
| Backend using Bearer token, no cookies | Outside browser cookie model | Does not arbitrarily require browser CSRF tokens; authn/authz still enforced. |

This matrix distinguishes **whether a browser sends the cookie** from **the server's enforcement decision**: browser behavior varies by version, `SameSite`, request context, cookie partitioning, domain, and third-party cookie rules. Run real automated browser tests across **two distinct origins and two distinct sites**; middleware unit tests alone do not prove real browser behavior.

## 24. Given–When–Then Acceptance Criteria

### AC-01 — Cross-Site Forms Cannot Alter Shipping Address

```gherkin
Given a user is logged into the Shipping API via a session cookie
And the address-update endpoint requires valid CSRF proof
When an untrusted page initiates a cross-site form POST to the endpoint
Then the API does not alter the address merely because the browser attached the cookie
And requests missing or failing CSRF tokens are rejected per contract
```

### AC-02 — `HttpOnly` Cookies Do Not Replace CSRF Tokens

```gherkin
Given the session cookie sets Secure and HttpOnly
And the browser can transmit the cookie within scope
When a state-changing request lacks valid CSRF proof
Then the server rejects the operation
And does not treat HttpOnly as proof of legitimate intent
```

### AC-03 — `SameSite=Lax` Must Not Permit Side-Effecting `GET`

```gherkin
Given the app uses a SameSite=Lax session cookie
When a browser performs a cross-site top-level navigation to a GET endpoint
Then the GET endpoint never alters settings, charges payments, or deletes data
And mutations occur only via appropriate methods and protections
```

### AC-04 — Same-Site Subdomains Are Not Implicitly Trusted

```gherkin
Given https://untrusted.example.com and https://api.example.com are same-site yet cross-origin
And only https://app.example.com may perform cookie-authenticated actions
When the untrusted page sends a write request to the API
Then the server does not grant access merely because Sec-Fetch-Site is same-site
And policy-mandated Origin/CSRF proof is verified before side effects
```

### AC-05 — Tokens Must Bind to the Right Session

```gherkin
Given CSRF token T was issued for session A
And the browser holds a valid session cookie for session B
When a client sends a write with cookie B and token T
Then the API rejects the request because the token is invalid for session B
And commits zero side effects
```

### AC-06 — Missing `Origin` Must Never Auto-Permit

```gherkin
Given a browser-session endpoint requires origin checks or CSRF proof
When a write request arrives without Origin and without an accepted alternate proof
Then the API does not let the operation pass by default
And returns an error per published policy
```

### AC-07 — CORS Does Not Replace CSRF Validation

```gherkin
Given the API denies external origins from reading responses via CORS
When an external origin submits an HTML form capable of reaching a write endpoint
Then the server still checks CSRF before mutating data
And does not treat a browser's inability to read responses as proof of safety
```

### AC-08 — Legitimate Cross-Origin Frontends Still Work

```gherkin
Given a trusted frontend at https://app.example.com
And the API at https://api.example.com allows credentialed CORS for that exact origin
When the frontend sends PATCH with a valid session and valid X-CSRF-Token
Then the browser completes preflight and actual request per CORS
And the server verifies token, object permissions, and data before writing
```

### AC-09 — CORS Wildcard Must Not Be Used on Credentialed Responses

```gherkin
Given an API serves a session-authenticated frontend
When the deployment configures Access-Control-Allow-Credentials true
Then policy never sets Access-Control-Allow-Origin * for credentialed access
And only allowlisted trusted origins may read responses
```

### AC-10 — JSON-Only Endpoints Reject Unprotected Form Paths

```gherkin
Given a state-changing endpoint accepts only application/json
And clients require a CSRF token per contract
When a request arrives with Content-Type application/x-www-form-urlencoded and no token
Then the API does not parse it into an unauthorized write
And does not rely on the absence of CORS preflight to allow it
```

### AC-11 — Login Callbacks Prevent Session Confusion

```gherkin
Given a client creates an OAuth authorization request with session-bound state S
When the callback carries a state other than S
Then the client refuses to attach the authorization outcome to the current session
And does not treat SameSite cookies as a substitute for state validation
```

### AC-12 — Refresh Cookies Are Protected from External Abuse

```gherkin
Given a token-refresh endpoint receives refresh credentials via cookie
When an untrusted page triggers a refresh request outside policy
Then the endpoint neither rotates nor issues tokens without sufficient origin proof
And never exposes token responses to disallowed origins
```

### AC-13 — Backend Bearer Clients Are Not Forced to Mimic Browsers

```gherkin
Given a machine-to-machine endpoint accepts only Bearer access tokens in Authorization
And uses no ambient cookie credentials on that endpoint
When an authenticated backend calls the API without Origin or CSRF tokens
Then the API evaluates bearer authentication and authorization contracts
And does not reject unconditionally just for lacking browser CSRF headers
```

### AC-14 — Session Changes Invalidate Old Tokens Per Policy

```gherkin
Given CSRF token T is bound to a pre-login session
And the application rotates sessions upon login
When a client sends a write using old token T
Then the API handles it per published invalidation rules
And does not accept the old token under the new session when binding is required
```

### AC-15 — WebSockets Do Not Trust Origins Merely Because Cookies Arrive

```gherkin
Given a WebSocket endpoint authenticates using session cookies
When a browser from a disallowed Origin opens a connection
Then the server rejects privileged connections per Origin policy
And does not rely on fetch CORS to protect WebSockets
```

### AC-16 — CSRF Rejections Cause Zero Side Effects

```gherkin
Given a shipment-creation request lacks a valid CSRF token
When the API returns 403 with code CSRF_VALIDATION_FAILED
Then no shipment, event, or background job is created by that request
And logs contain no raw session or CSRF tokens
And requestId supports authorized investigation
```

## 25. Hands-On Exercise: Session-Authenticated Order Administration

**Context:** An e-commerce platform has the following architecture:
- Admin frontend at `https://admin.shop.example`.
- BFF/API at `https://api.shop.example`.
- Users sign in with session cookie `__Host-session`.
- A support subdomain `https://help.shop.example` managed by support hosts customer-submitted HTML and could suffer script injection.
- A machine-to-machine API for carriers at `https://api.shop.example/v1/integrations/*` uses dedicated Bearer tokens and zero browser session cookies.

Sample endpoints:

```text
GET   /v1/orders?limit=20
GET   /v1/orders/{id}
POST  /v1/orders
PATCH /v1/orders/{id}
POST  /v1/orders/{id}/refund
POST  /auth/login
POST  /auth/logout
POST  /auth/refresh
GET   /auth/csrf
POST  /v1/integrations/carrier-status
```

### 25.1. Exercise Tasks

1. Identify endpoints **with side effects** and those using browser session cookies.
2. Sketch a threat model for `https://attacker.test` and subdomain `https://help.shop.example`, explaining why `SameSite` treats them differently.
3. Propose session cookie settings (`Secure`, `HttpOnly`, `SameSite`, `Path`, and potential `__Host-` prefix); explain cross-site login trade-offs.
4. Choose an anti-CSRF strategy for the BFF: synchronizer token or session-bound signed double-submit; specify issuance, client transmission, and server checks.
5. Write an `Origin` allowlist for `https://admin.shop.example` without implicitly trusting all `*.shop.example`.
6. Define a Fetch Metadata policy for write endpoints, handling missing/`null` headers via fallbacks rather than auto-Permitting.
7. Write CORS preflight and actual responses for the credentialed cross-origin frontend, explaining when browsers withhold the actual request.
8. Identify the flaws if `GET /v1/orders/{id}/refund` triggered refunds or if the API accepted `text/plain` containing JSON.
9. Design dedicated protections for `/auth/login`, `/auth/logout`, and `/auth/refresh`, tying in OAuth `state` for federated logins.
10. Explain why Bearer-authenticated machine-to-machine endpoints **do not simulate browser CSRF tokens**, yet still need authentication, authorization, rate limits, and validation.
11. Write three browser-automation test cases covering same-origin, cross-site, and same-site cross-origin requests.
12. Design safe logs and Problem Details for CSRF errors without exposing credentials or other accounts' details.

### 25.2. Architectural Hints

```mermaid
sequenceDiagram
    autonumber
    participant F as Browser admin.shop.example
    participant B as BFF api.shop.example
    participant S as Session / CSRF store
    participant O as Order Service
    F->>B: GET /auth/csrf with session cookie
    B->>S: Verify session and issue session-bound CSRF token
    S-->>B: Protective token
    B-->>F: 200 + token, Cache-Control no-store, CORS allowlist
    F->>B: PATCH /v1/orders/{id} + cookie + Origin + X-CSRF-Token
    B->>B: Check Origin, Fetch Metadata, token, and session
    B->>O: Authenticated and authorized action
    O-->>B: Result
    B-->>F: 200/204 or contract error
```

If the BFF cannot verify the CSRF token, **never dispatch the update to Order Service**. If the browser receives an expired-token error, the app can fetch a fresh token and prompt or retry per contract; for side-effecting commands, never replay blindly when prior outcomes are indeterminate. **CSRF protection does not replace idempotency or authoritative business state.**

### 25.3. Follow-Up Question

When the support team asks to embed the portal on a completely separate domain, should you flip the session cookie to `SameSite=None` so all iframes/requests work? Before deciding, evaluate:
- Third-party cookie restrictions and whether sessions will even function;
- Origin allowlists and CSRF token exposure risks;
- Independent connection/delegation flows instead of sharing a broad browser session;
- Clickjacking/`frame-ancestors` if embedding UI;
- CORS, CSRF, session fixation, and logout;
- Tenant scope and privacy;
- Compatibility across supported browsers.

Never change a cookie flag merely because "the browser blocked a request" without first pinpointing whether the cause is **CORS, `SameSite`, auth, or CSRF**.

## 26. Common Misconceptions

| Misconception | What Is Wrong | Accurate Understanding |
|---|---|---|
| "CSRF is stealing cookies." | Attackers can cause side effects without ever seeing the cookie. | CSRF exploits browsers auto-attaching credentials. |
| "`HttpOnly` cookies eliminate CSRF." | Browsers still attach the cookie automatically. | `HttpOnly` blocks JS reads, not forged request intent. |
| "CORS blocks all requests from outside origins." | Simple form requests can still be sent. | CORS does not replace anti-CSRF; reading responses differs from sending requests. |
| "The API only returns JSON, so no CSRF exists." | Endpoints might still parse forms or receive cross-origin requests. | Enforce content types, CSRF, `Origin`, and actual request paths. |
| "`SameSite=Lax` stops all CSRF." | Top-level `GET`, browser defaults, and same-site subdomains still pose risks. | Use layered defenses and keep `GET` safe. |
| "`SameSite=Strict` blocks malicious subdomains." | Subdomains on the same scheme/site are usually same-site. | Verify **trusted origins**, not site alone. |
| "Same-origin and same-site are identical." | Two subdomains differ in origin yet share a site. | Distinguish scheme/host/port from schemeful registrable domain. |
| "Having an `X-CSRF-Token` header is enough." | Header values can be wrong, static, or unbound to the session. | Verify real token validity and session binding. |
| "Comparing two equal strings in double-submit is always safe." | Cookie injection or lack of session binding can be abused. | Prefer signed/session-bound tokens or the synchronizer pattern. |
| "Putting CSRF tokens in URLs makes debugging easy." | URLs, logs, and referrers leak tokens. | Use bodies/headers and redact logs. |
| "If `Origin` is missing, let it pass." | Unverified requests get permitted blindly. | Enforce explicit fallback or deny on sensitive operations. |
| "`Referer` is always present and accurate." | Can be stripped/truncated and contain PII. | Use as supplementary signal with strict URL parsing/allowlists. |
| "`Sec-Fetch-Site: same-site` means trusted." | Untrusted subdomains are still same-site. | Pair with `Origin`/tokens and track trust domains. |
| "Bearer tokens inside cookies have no CSRF." | Credentials still travel automatically on browser requests. | Assess by storage location and transmission channel, not token name. |
| "OAuth `state` protects all cookie-based `PATCH` calls." | `state` protects the authorization callback, not arbitrary API calls. | Use dedicated CSRF protection on state-changing endpoints. |
| "A BFF hides access tokens so it's CSRF-immune." | Browsers still attach the BFF session cookie. | State-changing BFF endpoints require CSRF protection. |
| "Using `GET` for delete makes links convenient." | Browsers, navigations, and crawlers trigger `GET`. | Keep `GET` safe; mutate via proper methods and checks. |
| "Just return `500` on CSRF errors." | Misleads clients into thinking the server crashed. | Use appropriate `4xx` codes, Problem Details, and request IDs. |
| "Blocking CSRF means authorization isn't needed." | Users can still target another tenant's objects in valid requests. | CSRF and object-level authorization are independent layers. |
| "Seeing lots of `403`s? Disable CSRF middleware." | Destroys anti-forgery boundaries. | Diagnose cookies/`Origin`/rotation/CORS before altering policies. |

## 27. Pre-Release Checklist for Cookie-Authenticated APIs

- [ ] Classified endpoints accepting **ambient credentials** vs. those using explicit Bearer tokens.
- [ ] Identified every action **with side effects**, including login, logout, refresh, method overrides, and async jobs.
- [ ] `GET`/`HEAD` are semantically safe; no hidden mutations on navigation.
- [ ] Session cookies use proper host scope, `Path`, `Secure`, `HttpOnly`, `SameSite`, plus managed expiry/rotation.
- [ ] No reliance on browser `SameSite` defaults; `Lax`/`Strict`/`None` and third-party cookie limits are understood.
- [ ] Distinguished **same-origin** from **same-site** without implicitly trusting all subdomains.
- [ ] Browser cookie-authenticated writes enforce **anti-CSRF proof** before any side effects.
- [ ] CSRF tokens have sufficient entropy, are unpredictable, bind to sessions/contexts, and never appear in URLs or logs.
- [ ] Double-submit, if used, includes trusted session binding/MAC or equivalent; naive equality avoided.
- [ ] `Origin` allowlists compare exact scheme/host/port without flawed substring/suffix checks.
- [ ] Missing or `null` `Origin`/`Referer` have explicit policies and never auto-Permit sensitive writes.
- [ ] Fetch Metadata used as a supplementary signal, checking same-site subdomains and missing-header fallbacks.
- [ ] CORS allowlists match exact origins with credentials; no arbitrary reflection or credentialed wildcards.
- [ ] Preflight/custom headers treated as auxiliary defense only when endpoints block form/content-type bypasses.
- [ ] Gateway and services agree on effective methods, parsers, content types, and enforcement points.
- [ ] Cookie-authenticated BFFs enforce CSRF even though OAuth tokens reside server-side.
- [ ] Login, logout, refresh, and OAuth/OIDC callbacks have flow-appropriate protections.
- [ ] Cookie-authenticated WebSockets validate `Origin` and per-message/channel permissions.
- [ ] Session auth, CSRF, validation, tenant/object authorization, and idempotency operate independently.
- [ ] Every CSRF failure prevents side effects and returns a stable contract error without leaking tokens/secrets.
- [ ] Logs capture request ID, route template, and error category without raw cookies or access/refresh/CSRF tokens.
- [ ] Real browser tests cover same-origin, same-site cross-origin, and cross-site paths with live `SameSite` and CORS.
- [ ] Tested wrong-session tokens, empty/expired tokens, `Origin: null`, preflights, unsafe `GET`, login callbacks, and WebSockets.
- [ ] Evaluated latency, session-store availability, token rotation, and browser/cookie policy shifts.
- [ ] Changes to origins, cookie flags, CSRF headers, or login flows are governed as integration contract changes.

**Remember:** CSRF happens when an untrusted request **borrows credentials automatically sent by the browser** to trigger side effects. **`SameSite`**, **SOP**, **CORS**, **`Origin`/`Referer`**, **Fetch Metadata**, and **CSRF tokens** do not perform the same job; combine them per your threat model, especially when frontend and API are cross-origin yet same-site. A cookie-authenticated API must ensure **write requests execute only after proving a valid session, valid origin/intent, and valid resource authorization**—while handling differences across browsers, backends, logins, and async flows to maintain security, reliability, performance, and compatibility.
