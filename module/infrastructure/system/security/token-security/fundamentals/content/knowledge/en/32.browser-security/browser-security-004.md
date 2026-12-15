# CORS Preflight: Browser Cross-Origin Permission Check Before Sending Requests

An SPA at `https://app.example.test` wants to call an API at `https://api.example.test`. The developer writes:

```javascript
await fetch("https://api.example.test/orders", {
  method: "POST",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ productId: "p-42", quantity: 1 })
});
```

In DevTools, the browser sends **`OPTIONS /orders` before `POST /orders`**. If the server returns `401` because the OPTIONS request has no access token, the browser reports a CORS error and **never sends the intended POST**. Developers easily assume the OAuth token is broken, when the real issue may lie in **CORS preflight**.

A **CORS preflight** is a pre-check request made by the browser before certain cross-origin requests. It typically uses HTTP `OPTIONS`, declaring **Origin**, the **intended method**, and the **names of non-safelisted request headers**. The server replies with **Access-Control-Allow-\*** headers so the browser decides whether JavaScript may proceed with the actual request.

This material belongs to the **Browser security** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**: trust models and lifecycles of JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, issuers, scopes, audiences, storage, validation, revocation, and preventing stolen or replayed tokens. This lesson emphasizes the difference between **browser security controls** and **API authentication/authorization**.

> **Key principle:** CORS preflight **does not prove a user is logged in**, **does not verify a bearer token**, **does not replace scope/audience checks**, and **is not complete CSRF protection**. It is a mechanism for the **browser** to decide whether scripts from origin A may read responses or issue cross-origin requests under origin B's CORS policy.

## 1. Why Do Browsers Need CORS?

### 1.1. Same-Origin Policy (SOP)

The **Same-Origin Policy** restricts JavaScript in one origin from arbitrarily reading data from another origin. An **origin** consists of three components:

```text
origin = (scheme, host, port)

https://app.example.test         -> (https, app.example.test, 443)
https://api.example.test         -> (https, api.example.test, 443)
http://app.example.test          -> (http, app.example.test, 80)
https://app.example.test:8443    -> (https, app.example.test, 8443)
```

These examples are **different origins** whenever any component differs. Paths like `/orders` and query strings **do not** participate in defining an origin.

**Same-origin vs. same-site**:

- `https://app.example.test` and `https://api.example.test` may share a *site* by registrable domain, yet have **different origins**.
- Cookie `SameSite` uses the site concept; CORS uses origin. CORS and SameSite serve different purposes.
- Same host with different ports is still cross-origin.
- Upgrading HTTP to HTTPS changes the scheme, and therefore changes the origin.

### 1.2. CORS Lets Servers Declare Sharing Policies

CORS (*Cross-Origin Resource Sharing*) lets servers declare which origins may access responses from browser JavaScript and, when preflighted, which methods/headers CORS permits.

For example, an API may allow JavaScript only from:

```text
https://app.example.test
https://admin.example.test
```

This **does not** mean everyone accessing from those two origins can view orders. The API still requires an access token with valid `iss`, `aud`, `exp`, `scope`, and owner/tenant authorization.

### 1.3. SOP/CORS Does Not Mean Browsers Never Send Cross-Origin Requests

Browsers have long permitted various cross-origin interactions, such as:

- `<img>` loading images.
- HTML forms submitting requests in allowed contexts.
- Top-level navigations/redirects to another origin.
- Certain cross-origin `fetch()`/XHR calls where scripts simply cannot read responses unless the server permits CORS.

**CORS primarily limits script access over cross-origin response/request flows**, not a firewall dropping every HTTP packet. A **simple/safelisted request** may **already reach the server and cause side effects** even when CORS subsequently blocks JavaScript from reading the response.

## 2. What Is a CORS Preflight?

A preflight is a **browser-generated HTTP OPTIONS request** sent to the target URL **before the actual request** whenever preflight is required. The browser asks:

> "A page at this origin wants to send method M with request headers H to this URL; does the server permit this under CORS?"

The server responds with CORS response headers. If the policy is not met, the browser blocks the actual request and JavaScript receives a network/CORS error. If met, the browser sends the **actual request**; the actual response must still pass the **CORS response check**.

```mermaid
sequenceDiagram
    participant JS as SPA JavaScript
    participant BR as Browser CORS engine
    participant GW as API Gateway
    participant API as orders-api

    JS->>BR: fetch POST /orders with Authorization, JSON
    BR->>GW: OPTIONS /orders + Origin + ACRM + ACRH
    GW-->>BR: 204 + ACAO + ACAM + ACAH + Max-Age
    alt Preflight accepted
        BR->>GW: POST /orders + Bearer token + JSON
        GW->>API: Verify access token and order permissions
        API-->>BR: 201 + CORS response headers
        BR-->>JS: Response readable when CORS check passes
    else Preflight rejected
        BR-->>JS: CORS/network error
        Note over GW,API: Actual POST is not sent by browser
    end
```

**Note:** `ACRM`, `ACRH`, `ACAO`, `ACAM`, and `ACAH` are abbreviations used in this lesson for the full header names below; **never use them as literal header names**.

### 2.1. Signals Identifying a CORS Preflight

Typical request:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Here:

- `OPTIONS` is the **preflight HTTP method**.
- `Origin` is the origin of the page initiating the fetch.
- `Access-Control-Request-Method: POST` is the **intended actual request method**, not the preflight's method.
- `Access-Control-Request-Headers` lists header names needing CORS approval; it **never transmits the bearer token value**.
- The request carries neither the JSON body nor `Authorization: Bearer ...` from the actual POST.

**Not every OPTIONS request is a CORS preflight.** To identify one accurately, inspect the presence and semantics of `Origin` and `Access-Control-Request-Method`; regular application OPTIONS requests may follow a different contract.

### 2.2. Successful Preflight Response

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PUT, DELETE
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

This is an **illustrative configuration**. Preflight passes when the browser finds origin, method, and requested header names permitted by the response. `204` is not the sole valid code; compliant 2xx statuses may be used per specification.

**HTTP 204 alone is insufficient.** If the server sends `204` without `Access-Control-Allow-Origin`, the browser will still reject it.

### 2.3. Actual Request After Preflight Passes

```http
POST /orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"productId":"p-42","quantity":1}
```

Actual response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: no-store

{"id":"order-123","status":"CREATED"}
```

The server must also return appropriate CORS policy headers on the **actual response**. If OPTIONS returns ACAO while the 201 POST omits ACAO, the browser already sent the request and the server created the order, yet scripts **cannot read the response**. This breaks UX and can trigger duplicate-order retries if idempotency is absent.

## 3. Which Requests Trigger Preflight?

Common teaching refers to non-preflighted requests as **simple requests**. Under modern Fetch/CORS specifications, the more accurate framing is **CORS-safelisted methods/headers and associated rules**. The criteria below reflect common practical rules; the standard includes byte/length limits and additional details.

### 3.1. Methods That Do Not Trigger Preflight by Themselves

**CORS-safelisted** methods:

- `GET`
- `HEAD`
- `POST`

Methods like **`PUT`, `PATCH`, and `DELETE`** typically trigger preflight on cross-origin fetches.

**POST does not guarantee no preflight.** Adding `Content-Type: application/json`, `Authorization`, or custom headers still triggers preflight.

### 3.2. Conditionally CORS-Safelisted Request Headers

Common examples include `Accept`, `Accept-Language`, `Content-Language`, and `Content-Type` **only when values meet safelist rules**. `Content-Type` is typically safelisted only for three MIME essences:

- `application/x-www-form-urlencoded`
- `multipart/form-data`
- `text/plain`

`application/json`, `application/xml`, or custom `X-Requested-With` **are not among those safelisted Content-Types/headers** and generally trigger preflight.

This is not an exhaustive list of the Fetch Standard; headers like `Range` have specialized safelist rules, and length/byte/special-case limits apply. Never hand-roll a CORS engine from a few if/else checks.

### 3.3. The `Authorization` Header Triggers Preflight

Example:

```javascript
fetch("https://api.example.test/me", {
  method: "GET",
  headers: { Authorization: "Bearer " + accessToken }
});
```

Even with GET, JavaScript setting `Authorization` makes the request **non-CORS-safelisted** and triggers preflight, unless a **valid cached preflight entry** applies.

Keep in mind:

```http
Access-Control-Request-Headers: authorization
```

asks **permission for the header name**, not the bearer token itself. OPTIONS **is not where the RS verifies user token `exp`/`scope`**.

### 3.4. Comparison Examples

| Browser Cross-Origin Request | Typical Preflight? | Reason |
| --- | --- | --- |
| `GET /public`, no custom headers | No | Safelisted method/headers |
| `GET /me` with JS `Authorization` | **Yes** | `Authorization` is not safelisted |
| `POST` with `application/x-www-form-urlencoded`, no custom headers | No | Method and Content-Type may be safelisted |
| `POST` with `application/json` | **Yes** | Content-Type not safelisted |
| `POST` with `text/plain`, no custom headers | Usually no | Safelist conditions may hold |
| `PUT /profile` | **Yes** | Non-safelisted method |
| `DELETE /orders/42` | **Yes** | Non-safelisted method |
| `GET` with `X-Tenant-ID` | **Yes** | Non-safelisted custom header |
| `POST` with `X-CSRF-Token` | **Yes** | Non-safelisted custom header |
| `GET` with browser-attached cookies, no JS headers | **Not solely due to cookies** | Auto-sent cookies do not trigger preflight |
| `POST` with `Authorization` and `application/json` | **Yes** | Header and Content-Type |

**Important:** "No preflight" **does not mean CORS is bypassed**. Actual cross-origin responses in `cors` mode still need matching CORS headers for JavaScript to read them.

### 3.5. Preflight Caching Can Make You "Miss Seeing OPTIONS"

Browsers maintain a dedicated CORS-preflight cache. A second `POST` may **skip sending a new OPTIONS** while a matching cache entry remains valid. That does not turn the API same-origin or remove the preflight policy.

### 3.6. Requests with Special Conditions

Streaming uploads, XHR upload event listeners, custom request headers, or browser implementation specifics can influence preflight behavior under Fetch/XHR. Rely on the **Network panel and specification**, never promising method + Content-Type rules alone hold identically across every client/browser.

## 4. Exact Meaning of CORS Headers

| Header | Sender | Meaning |
| --- | --- | --- |
| `Origin` | Browser request | Origin that initiated the cross-origin request |
| `Access-Control-Request-Method` | Browser preflight | Intended actual HTTP method |
| `Access-Control-Request-Headers` | Browser preflight | Request header names requiring CORS approval |
| `Access-Control-Allow-Origin` | Server response | Origin permitted for JS CORS access, or `*` where appropriate |
| `Access-Control-Allow-Methods` | Server preflight response | Methods permitted by CORS policy |
| `Access-Control-Allow-Headers` | Server preflight response | Permitted request header names |
| `Access-Control-Allow-Credentials` | Server response | Permits credentialed CORS when credentials mode is `include`; valid value `true` |
| `Access-Control-Max-Age` | Server preflight response | Duration browser may cache the preflight result |
| `Access-Control-Expose-Headers` | Server actual response | Non-safelisted response headers readable by JS |
| `Vary` | Server/cache metadata | Prevents caches from serving CORS responses meant for another origin/method/header |

### 4.1. `Access-Control-Allow-Origin` (ACAO)

Specific origin example:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Or wildcard for an **appropriate public resource**:

```http
Access-Control-Allow-Origin: *
```

**A response must not list multiple origins as a comma-separated string**:

```http
Access-Control-Allow-Origin: https://a.example.test, https://b.example.test
```

This is **not a valid ACAO configuration for allowing two origins**. When multiple origins are approved, the server must **match `Origin` against an exact allowlist and return the single matching origin**, adding `Vary: Origin` whenever the response varies by `Origin`.

### 4.2. `Access-Control-Allow-Methods` (ACAM)

```http
Access-Control-Allow-Methods: GET, POST, PUT
```

This lists methods allowed by **CORS preflight**. It **does not replace** backend route authorization or per-endpoint HTTP method constraints.

For instance, a GET-only business endpoint must never allow writes via PUT simply because a gateway preflight lists PUT globally.

### 4.3. `Access-Control-Allow-Headers` (ACAH)

```http
Access-Control-Allow-Headers: Authorization, Content-Type, X-CSRF-Token
```

The server must permit the request header names actually requested in preflight. HTTP header names are case-insensitive. Use a **minimal allowlist** and explicitly include `Authorization`; avoid relying on wildcard `*` everywhere, especially because `Authorization` has non-wildcard rules and wildcards carry different semantics with credentialed requests.

**ACAH only authorizes the client to send the header *name***—it does not verify the **bearer Authorization value** or **CSRF token validity**.

### 4.4. `Access-Control-Allow-Credentials` (ACAC)

```http
Access-Control-Allow-Credentials: true
```

When JS uses credentials mode `include`, the browser requires a credentialed CORS response where **ACAO is a specific origin, never `*`**. `Access-Control-Allow-Credentials` has no `false` value recognized as "allow non-credentialed"; when credentialed CORS is unneeded, **omit the header**.

Never assume "because we send bearer `Authorization`, we must set `credentials: include`." Fetch credentials mode governs cookies, HTTP auth, and browser credentials; a JS-supplied bearer header is a request header needing CORS approval, not necessarily browser cookies. **Bearer-only APIs can use `credentials: omit` and omit ACAC** when browser cookies are unused.

### 4.5. `Access-Control-Max-Age` (ACMA)

```http
Access-Control-Max-Age: 600
```

Value is in **seconds**. Browsers may cache the **CORS preflight result**, subject to browser-imposed upper caps; exact retention for 600 seconds across all browsers/versions is not guaranteed.

**This is not an access token TTL**, not a refresh token expiry, not a login session duration, and not an introspection cache TTL. A cached preflight **never bypasses token/CSRF/authorization checks** on actual requests.

### 4.6. `Access-Control-Expose-Headers`

If the actual response includes:

```http
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
```

scripts can read those response headers once CORS passes. **Do not confuse with ACAH**: ACAH approves **outbound request headers**, whereas Expose-Headers exposes **inbound response headers**.

`Set-Cookie` is a forbidden response-header name in Fetch; **adding it to Expose-Headers does not allow JavaScript to read raw `Set-Cookie`**. Browsers process cookies via their own rules.

### 4.7. `Vary` and Shared Caches

For APIs varying ACAO by `Origin`:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

prevents caches from serving Origin A's response to Origin B. When preflight responses vary by requested method/headers, use:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The browser preflight cache is distinct from HTTP response caches; `Vary` is critical when CDNs/proxies/shared caches sit in front of dynamic CORS responses. **Never let a CDN cache user-specific private responses publicly just because ACAO/Vary exist.** Private data requires proper `Cache-Control` and identity-aware cache keys/authorization.

## 5. Credentials, Cookies, and Bearer Tokens: Three Distinct Scenarios

### 5.1. Scenario A — SPA Using a Bearer Token in the Authorization Header

```javascript
const response = await fetch("https://api.example.test/orders", {
  method: "POST",
  mode: "cors",
  credentials: "omit",
  headers: {
    Authorization: "Bearer " + accessToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ productId: "p-42", quantity: 1 })
});
```

The browser requires preflight due to `Authorization`/JSON. The API can enable CORS for the exact origin and headers:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
```

When the actual POST arrives at the backend, the RS must verify the **access token itself**: JWT signature/`iss`/`aud`/`exp`/`scope`/`typ` or opaque introspection, sender binding if applicable, and owner/tenant/transaction policies. Browser permission to send `Authorization` never makes a token valid.

**Client-side risk:** if the token lives in `localStorage` or anywhere JavaScript can read, XSS can extract it. In-memory bearer tokens reduce persistence without eliminating XSS. A CORS allowlist likewise cannot prevent XSS inside the allowed origin.

### 5.2. Scenario B — BFF / HttpOnly Session Cookie

A **Backend for Frontend (BFF)** keeps OAuth access/refresh tokens server-side while the browser holds only an `HttpOnly` session cookie:

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

If frontend and BFF are **cross-origin yet same-site**, browsers still enforce CORS on fetches, and cookies attach per `SameSite`/cookie rules. If frontend and BFF are **cross-site**, cookies may need `SameSite=None; Secure` depending on design and can still face third-party cookie restrictions.

Example JS fetch:

```javascript
await fetch("https://bff.example.test/api/profile", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ displayName: "An" })
});
```

Preflight triggers due to JSON and `X-CSRF-Token`. Preflights **normally omit cookies/session credentials**, even when the actual request uses `credentials: include`. Thus, **never require an authenticated user session on preflight OPTIONS**, and **never drop CSRF protection on the actual POST**.

BFF preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Credentials: true
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The actual response also needs:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

**`credentials: include` does not bypass `SameSite`, third-party cookie blocking, or other cookie rules.** If the browser withholds the session cookie due to privacy policy, adding ACAO/ACAC will not send it.

### 5.3. Scenario C — Public Endpoint Without Cookies

A genuinely public resource can return:

```http
Access-Control-Allow-Origin: *
```

If actual requests do not use `credentials: include` and data is truly public, a wildcard is appropriate. **Never apply wildcard CORS to private cookie-backed endpoints** just to "make CORS errors go away."

### 5.4. Cookies Do Not Automatically Trigger Preflight

A cross-origin `GET` carrying only browser-managed cookies **does not trigger preflight merely because of `Cookie`**. The browser still decides whether to attach cookies based on credentials mode, domain/path, Secure, SameSite, and privacy rules.

Key distinction:

```text
Cookies auto-attached by the browser:
    Not an arbitrary request header set by JS;
    by itself does not make a request non-safelisted.

Authorization header set by JS:
    Not CORS-safelisted -> typically triggers preflight.
```

Browsers **forbid JavaScript from manually setting the `Cookie` header** via standard fetch. Use browser cookie mechanisms/`credentials` properly rather than `headers: {Cookie: "..."}`.

## 6. CORS Is Not Authentication, Authorization, or Full CSRF Protection

### 6.1. CORS Is Enforced by Browsers, Not an API Firewall

An attacker can invoke any HTTP client directly:

```bash
curl -i https://api.example.test/orders \
  -H 'Origin: https://app.example.test' \
  -H 'Authorization: Bearer <some-token>'
```

`curl` is not bound by browser CORS rules. Callers can forge `Origin` at will; therefore **Origin is not client authentication** and does not prove a caller belongs to `app.example.test`. APIs must verify tokens/senders/permissions **regardless of whether Origin is present**.

**Never write:**

```java
// WRONG: trusting Origin as proof of authentication.
if ("https://app.example.test".equals(request.getHeader("Origin"))) {
    return readPrivateAccountData();
}
```

Origin helps **CORS, CSRF, and defense in depth**, yet never replaces access token validation, server-side sessions, object/tenant authorization, or caller proof.

### 6.2. Why Does CORS Not Prevent CSRF?

**Cross-Site Request Forgery (CSRF)** happens when an attacker makes a logged-in user's browser send a state-changing request to a target site, exploiting ambient credentials like auto-attached cookies. This succeeds **even when the attacker's page cannot read the response**.

Form example:

```html
<form method="POST" action="https://bank.example.test/change-email">
  <input type="hidden" name="email" value="attacker@example.test">
</form>
```

A cross-origin HTML form can submit a request **without JS preflight** as a safelisted request. If browser policy sends cookies and the server lacks CSRF defenses, the side effect occurs. Blocking the attacker from reading the response afterward does not undo the action.

**CSRF defense** for cookie-based auth should combine:

- **Session- and context-bound CSRF tokens** verified by the server.
- Policy-based `Origin`/`Referer` checks, `Sec-Fetch-Site`, and Fetch Metadata where suitable.
- `SameSite=Lax` or `Strict` where compatible with UX/flows, minding cross-site logins/redirects.
- No state changes via GET; validate Content-Type and HTTP method.
- Business authorization and idempotency.
- Never reflecting arbitrary Origins in credentialed CORS responses.

**A custom `X-CSRF-Token` header forcing cross-origin JS into preflight** adds defense in depth when attacker origins lack CORS access; yet a header's mere presence **does not prove a valid CSRF token**, and being "non-safelisted" never replaces server-side CSRF token/Origin validation.

### 6.3. Passing Preflight Does Not Mean the User Is Authorized

Flow:

```text
1. Browser sends OPTIONS with ACRH=authorization,content-type.
2. API returns CORS headers permitting Origin and those headers.
3. Browser sends actual POST with bearer token.
4. API checks JWT/opaque token:
     iss / signature or introspection
     aud, exp, nbf, typ/profile, scope
     DPoP/mTLS sender binding if token is bound
     subject/tenant/object authorization
5. If invalid token -> 401.
   If missing scope -> 403.
   If authorized -> execute business logic.
```

**A CORS allowlist is not an OAuth client allowlist.** `client_id` in an OAuth token, browser `Origin`, and RP redirect URI are **distinct identity/registration concepts**. Never treat a valid origin as a substitute for `client_id` or `aud`.

### 6.4. XSS in an Allowed Origin: CORS Cannot Protect

Suppose `https://app.example.test` is allowlisted and suffers XSS. Malicious scripts run **inside the allowed origin**, inheriting permission to call cross-origin APIs just like legitimate scripts using cookies or accessible tokens.

Additional required layers:

- Output encoding, input validation, and CSP to mitigate XSS.
- Storing tokens in a BFF/server-side instead of exposing raw refresh tokens to JavaScript when viable.
- `HttpOnly`/`Secure`/`SameSite` cookies and CSRF protections.
- Short-lived, narrowly scoped, audience-restricted access tokens and sender binding.
- Runtime authorization, anomaly detection, revocation, and auditing.

**CORS cannot distinguish a benign script from a malicious script running in the same allowed origin.**

### 6.5. Never Use CORS to Hide Secret APIs

Hiding `/admin` from disallowed browser origins does not secure it against `curl`, native apps, server-side HTTP clients, or attacker infrastructure. Protected endpoints always require **server-side authentication, role/scope checks, and object authorization**.

### 6.6. Risk: "Simple Request Causes Side Effects Before CORS Fails"

```mermaid
sequenceDiagram
    participant Evil as attacker.example.test
    participant B as Browser
    participant API as bank.example.test

    Evil->>B: Submit safelisted POST form
    B->>API: POST /change-email (may attach cookies per browser policy)
    API->>API: Missing CSRF check -> updates email
    API-->>B: Response denies attacker Origin
    B-->>Evil: Blocks reading response
    Note over API: Side effect already occurred; CORS does not roll back
```

Thus, "without `Access-Control-Allow-Origin` the browser won't send the request" is **false** for certain requests; preflight blocks the actual request **only when preflight is required and fails**.

## 7. Configuring a Safe CORS Allowlist

### 7.1. Classifying Origins

| Origin | Allow? | Reason |
| --- | --- | --- |
| `https://app.example.test` | Yes, if registered frontend | Exact scheme, host, port |
| `https://admin.example.test` | Yes specifically for admin API if policy permits | Still requires admin authz |
| `http://app.example.test` | No by default | HTTP is not equivalent to HTTPS |
| `https://app.example.test:8443` | No automatically | Different port means different origin |
| `https://app.example.test.attacker.test` | No | Suffix-spoofed hostname |
| `https://evilapp.example.test` | Not merely because same parent site | Sibling subdomain may be untrusted |
| `null` | No by default | Opaque origins (sandbox/file) can be attacker-created |
| Absent Origin | Not a standard browser CORS request | Enforce normal authn/authz; grant no special privileges |

**Never implement allowlists via naive `Origin.endsWith("example.test")`.** A hostname like `https://app.example.test.evil.invalid` defeats poorly written suffix checks, and taken-over subdomains also share the suffix.

If a multi-tenant product requires dynamic origins, enforce **verified registration and per-tenant/client exact-origin allowlists**, validating scheme/port, domain ownership, and lifecycle. Broad subdomain wildcards on credentialed APIs are dangerous whenever blogs, uploads, custom domains, or subdomain takeovers exist.

### 7.2. Never Reflect Origin Unconditionally

**Wrong:**

```javascript
// Anti-pattern pseudo-code:
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
```

Any attacker-controlled web origin can read credentialed responses whenever the browser sends credentials and no other control blocks them.

**Sound principle:**

```text
origin = parse Origin
if origin belongs to exact, trusted allowlist for route/client:
    Access-Control-Allow-Origin = origin
    Vary: Origin
    Access-Control-Allow-Credentials = true ONLY if route actually needs it
else:
    do not grant CORS headers
```

Never let clients supply `X-Allowed-Origin` and treat it as policy. Policies must originate from trusted server configuration, registration, or authorization state.

### 7.3. Handling `Origin: null`

Browsers can send `Origin: null` from an **opaque origin** (e.g., sandboxed documents, `file:` in certain contexts, data/blob URLs). **Do not add `Access-Control-Allow-Origin: null` to "fix local file testing"** for private APIs: attackers can intentionally create opaque origins and read responses.

If such an environment must truly be supported, adopt an explicit threat model and alternative auth design rather than assuming "`null` means our internal app."

### 7.4. Wildcards and Credentialed Requests

The response below is **invalid for fetch `credentials: include`**:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browsers reject wildcard ACAO on credentialed CORS responses. Return a specific **allowlisted** origin instead. Likewise, wildcard `Access-Control-Allow-Methods`/`Access-Control-Allow-Headers` have limits with credentialed requests and `Authorization`; enumerate methods and headers explicitly.

**Do not "turn off credentials on the client" as a default quick fix** if the API requires cookies/sessions; doing so breaks user authentication. Decide the **auth model** first, then align CORS accordingly.

## 8. Java/Spring Security: Running Preflight Before Authentication

In a Spring Boot web API with Spring Security, a frequent bug is the security filter chain treating OPTIONS like a private API call and returning **401** before the CORS layer adds headers. Because browsers omit bearer tokens on preflights, OPTIONS gets rejected.

### 8.1. Integrating CORS in Spring Security in the Right Order

Example configuration for a cookie/session-based API **with CSRF protection**:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
public class WebCorsSecurityConfig {

    @Bean
    public CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-Token", "Authorization"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setAllowCredentials(true); // Cookie/session API
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    public SecurityFilterChain webSecurity(HttpSecurity http)
        throws Exception {
        return http
            .cors(Customizer.withDefaults())
            // Cookie/session routes must keep CSRF protection
            // per framework/session design.
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .build();
    }
}
```

**Key points**:

1. `CorsConfigurationSource` defines **CORS policy**, **not** who is authorized to call the API.
2. `http.cors(...)` integrates CORS handling ahead of security checks that would otherwise return 401 on preflight. Valid preflights are handled directly by the CORS filter.
3. `setAllowCredentials(true)` applies only when credentialed browser requests are actually used; do not enable blindly for public/bearer-only APIs.
4. For session cookies, **keep CSRF protection on actual state-changing requests**. CORS does not replace `CsrfTokenRepository`/`Origin` checks.
5. This example omits complete session auth, CSRF-token bootstrapping, OAuth2 login, error handlers, and gateway integration—all required in real deployments.
6. You do not need to expose business endpoints on `OPTIONS`; just let **CORS preflight OPTIONS** pass through the CORS filter. Regular OPTIONS requests lacking ACRM can still obey route/auth rules.

### 8.2. Bearer-Only APIs: Configuration Can Differ

When an SPA sends access tokens **exclusively** via `Authorization` and uses no browser cookies:

```java
@Bean
CorsConfigurationSource bearerCorsSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.test"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of(
        "Authorization", "Content-Type", "X-Request-Id"
    ));
    cors.setAllowCredentials(false); // Does not require credentials: include
    cors.setMaxAge(300L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

**This is an alternative**, not a second bean to copy alongside the previous security chain. To keep a bearer-only API secure:

- Use OAuth2 Resource Server JWT or opaque token introspection appropriately.
- Validate `iss`, signature/`active`, `aud`, `exp`, scope, sender binding, and resource ownership.
- If genuinely **stateless bearer-only with no cookie auth**, CSRF policy can differ; **never disable CSRF application-wide** when browser session endpoints exist.
- When adopting DPoP, `DPoP` must also be listed in ACAH, and the RS must verify proof, `jkt`, `jti`, `htm`, `htu`, `iat`, and `ath` rather than merely allowing the header.

### 8.3. Never Use Uncontrolled `@CrossOrigin("*")`

**Policy anti-pattern** on private endpoints:

```java
@CrossOrigin(origins = "*")
@RestController
class AccountController {
    @GetMapping("/api/accounts/me")
    public Account privateAccount() { /* ... */ return null; }
}
```

Even though browsers disallow wildcard ACAO with `credentials: include`, overly permissive CORS makes configurations hard to govern and adds unnecessary exposure. Prefer centralized/per-route policies, reviewed origin allowlists, and independent CSRF/authn/authz.

### 8.4. Avoid Two Layers Setting Conflicting CORS Headers

If NGINX/gateway adds ACAO and Spring also adds ACAO, the browser may receive **two values or duplicate headers**, failing CORS validation. Designate a single **CORS policy authority**:

```text
Browser
  |
  v
API Gateway (CORS policy owner?)
  |
  v
Spring Security CORS filter (disabled/consistent if gateway owns?)
  |
  v
Business API
```

Never adopt "gateway handles everything" and then skip issuer/audience/scope checks inside the service if the service can be reached directly. CORS ownership and OAuth identity enforcement are **two distinct architectural decisions**.

## 9. API Gateways, Load Balancers, and 401/302 Errors on Preflight

### 9.1. Why Do Preflights Typically Lack Session/Access Tokens?

Browser CORS preflights **normally omit credentials** (no cookies/HTTP auth as in the actual request), even when the actual request sets `credentials: include`. Some browser implementations have exceptions involving connection-level **TLS client certificates**; never treat those exceptions as a universal preflight auth contract.

If middleware requires `Authorization` on **every request**, OPTIONS receives 401/302:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
```

The browser rejects this as a failed CORS preflight for POST. **Proper fix:** handle valid CORS preflight OPTIONS **before** bearer/session authorization checks, while still requiring full authentication/authorization on the actual POST.

### 9.2. Never Redirect OPTIONS to Login Pages

**Wrong:**

```http
HTTP/1.1 302 Found
Location: https://login.example.test/authorize?...
```

Preflight is not an interactive login flow. Redirects can be blocked by browsers, triggering CORS errors or unintended navigations. API fetches need **401/403 with CORS headers on the actual request** when authn/authz fail; the frontend then initiates OIDC Authorization Code + PKCE as a separate workflow.

For preflights, reply directly per CORS policy; eliminate HTTP→HTTPS redirects by having the frontend **call the exact HTTPS URL directly**.

### 9.3. Do Not Omit CORS on API Error Responses

An actual request might return:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

If CORS policy permits that origin, the frontend should be allowed to **observe 401/403/429/5xx statuses per policy** instead of receiving an opaque generic CORS error masking the cause. Exposing the status grants no permissions; it lets JS handle legitimate errors.

If JS needs to read `WWW-Authenticate` or `X-Request-Id`, configure `Access-Control-Expose-Headers` appropriately. Never expose secrets or raw bearer tokens.

### 9.4. Gateways Must Check the Actual Method in ACRM

A gateway might return `204 OPTIONS` for all routes with:

```http
Access-Control-Allow-Methods: GET
```

When the browser requests `POST`, the response **disallows the actual method** and the browser blocks it. Gateways should evaluate `Access-Control-Request-Method` against the route's policy rather than returning a blind generic `204`.

### 9.5. WAFs, Proxies, and OPTIONS

A WAF may reject OPTIONS, strip `Origin`, strip `Access-Control-Request-Headers`, or alter casing/normalization. HTTP header names are case-insensitive, yet WAF/proxy policy parsers may misbehave. Debug hop by hop:

```text
Browser OPTIONS
 -> CDN/WAF
 -> API Gateway
 -> App load balancer
 -> Spring CORS filter
 -> API handler (if OPTIONS was not handled by the filter)
```

Identify **where 301/302/401/403/404/405/5xx originates** and **where ACAO/ACAH/ACAM disappears**. Never assume the bug is in Spring when a WAF blocked it upstream.

## 10. Caching, Redirects, and Browser Constraints

### 10.1. Browser CORS-Preflight Cache Differs from Standard HTTP Caches

`Access-Control-Max-Age` lets the browser **remember a successful preflight result** keyed by origin, URL, method, requested header names, credentials mode, and browser/Fetch partitioning/context. Never assume an entry cached for `/orders` applies unconditionally to `/admin` or another origin.

```text
Attempt 1:
    OPTIONS /orders -> CORS allowed, Max-Age=600
    POST /orders -> actual request

Attempt 2 (preflight cache still valid, compatible request):
    POST /orders -> actual request

Attempt 3 (different headers/method/origin/URL or cache expired):
    OPTIONS ... -> may be sent again
    actual request after approval
```

There is no guarantee browsers hold the cache for the full 600 seconds; entries can be evicted, partitioned, or capped per implementation. Browsers can also re-preflight under additional spec conditions.

### 10.2. Cached Preflight Is Not Cached Authentication

Preflight answers "Are this Origin, method, and these headers permitted by CORS policy?"; it does not validate user tokens. Therefore:

- **Never use `Access-Control-Max-Age` as an access token lifetime**.
- Never treat a cache hit as proof of ongoing consent, active session, or unchanged scopes.
- If a user logs out or revokes a token, actual requests must still be rejected by RS token/session checks.
- Never cache an `active=true` introspection response solely because the browser preflight cache has a long Max-Age.

### 10.3. CORS Policy Changes While Cache Is Active

Suppose `https://legacy.example.test` is removed from the allowlist at 10:00, after the browser cached a preflight at 09:59. While the cache entry stays valid, the browser might skip sending a new OPTIONS. Even so, the **actual response remains subject to the CORS check**, and the server uses the updated policy to omit ACAO for the removed origin.

**Never equate removing an origin from a CORS allowlist with revoking OAuth tokens or client sessions.** If an origin is compromised, also revoke credentials, invalidate sessions, and restrict relevant API privileges.

### 10.4. How Dangerous Is CDN/Proxy Caching?

Suppose a CDN caches an actual `/api/me` response bearing `Access-Control-Allow-Origin: https://app.example.test`. If the cache key omits identity/authorization and the private response is cached publicly, another user could receive someone else's data **even with a valid ACAO**.

Therefore:

- Private API responses generally need `Cache-Control: no-store` or strictly controlled private caching.
- Never use `Vary: Origin` as a substitute for identity/authorization-aware cache keys.
- Never log bearer tokens or session cookies in shared-cache logs.
- Dynamic CORS responses require `Vary: Origin` so Origin A's CORS headers are never served to Origin B.
- CDN/gateway OPTIONS preflight caching must account for route, method, and header allowlists before serving.

**CORS headers do not replace HTTP caching policies** and cannot protect private bodies served to the wrong user by a misconfigured reverse proxy or CDN.

### 10.5. Redirects and Preflights

Browser/historical redirect behavior on preflights varies; in practice, **respond to preflights directly** with 2xx and appropriate headers. Avoid:

- HTTP→HTTPS redirects on API URLs that the frontend should invoke over HTTPS from the start.
- Redirecting `OPTIONS` to `/login` or an OP authorization endpoint.
- Redirecting old API endpoints to new hosts without updating frontend/CORS configs.
- Redirecting to third-party hosts carrying data or tokens unintended by policy.

**Never put bearer/refresh tokens in URLs** to "work around" redirects. Browsers also continue evaluating CORS across redirect chains; guard against credential leaks and cross-origin forwarding.

### 10.6. `Origin: null` and Sandboxed Contexts

Requests from opaque origins can send `Origin: null`. This is not "absent Origin"; the literal string `null` can still be checked in CORS responses. Never assume every `null` origin is localhost or your app.

If a product genuinely needs `file://` or sandboxed iframes, design an appropriate auth model and trusted HTTPS origin hosting rather than enabling ACAO `null` with credentials on private APIs.

### 10.7. Private Network Access (PNA) and Browser Changes

Some browsers/versions apply extra checks when public sites access private/local network targets, such as `Access-Control-Request-Private-Network` and `Access-Control-Allow-Private-Network` during PNA rollout phases.

**Never treat PNA as OAuth, client authentication, or a CORS replacement.** Support and enforcement vary across browsers/versions; when debugging router, localhost, or internal admin API access, inspect current browser policies and network topology. Never return `Access-Control-Allow-Private-Network: true` broadly just to let public web pages read internal devices.

### 10.8. `mode: "no-cors"` Does Not "Turn Off CORS"

Developers sometimes try:

```javascript
const res = await fetch("https://api.example.test/orders", {
  mode: "no-cors"
});
console.log(res.type); // typically "opaque"
```

In `no-cors` mode, scripts face strict request/header limits and receive an **opaque response whose body and status cannot be read like normal CORS responses**. It cannot be used to call a JSON API with an `Authorization` header and read private responses.

This is **not** a preflight fix or a browser protection bypass.

## 11. Step-by-Step CORS Preflight Debugging

### 11.1. Network Tab: Inspecting OPTIONS and Actual Requests

When the browser reports:

```text
Access to fetch at 'https://api.example.test/orders'
from origin 'https://app.example.test' has been blocked by CORS policy...
```

check:

1. **Request initiator:** what exact origin, port, and scheme is the script running under?
2. **Is there an OPTIONS request?** If absent, the request may be safelisted or hitting the preflight cache.
3. If OPTIONS occurred, inspect **status**, redirect chains, and response headers.
4. Is `Origin` right? Does `Access-Control-Request-Method` match the actual method? What header names appear in `Access-Control-Request-Headers`?
5. Did the server return **ACAO** matching the exact origin or valid wildcard?
6. Did **ACAM** include the actual method?
7. Did **ACAH** include all needed request header names, especially `Authorization` and `Content-Type`?
8. If fetch uses `credentials: include`, did the response include **ACAC true + exact ACAO origin**?
9. Was the actual request sent? If so, does the actual response also carry valid ACAO/ACAC?
10. If the actual response returned 401/403, debug backend token/CSRF/authorization rather than blaming CORS for everything.

### 11.2. Curl Example Simulating Preflight

```bash
curl -i -X OPTIONS 'https://api.example.test/orders' \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Expected response if permitted by policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

**Important:** `curl` **is not a browser CORS engine**. It shows what headers and status the server returns, without enforcing CORS rules, preflight caching, SameSite cookies, third-party blocking, or Fetch modes like a browser. Always test in real browsers too.

### 11.3. Testing the Actual Response Independently

```bash
curl -i 'https://api.example.test/orders' \
  -H 'Origin: https://app.example.test' \
  -H 'Authorization: Bearer <valid-test-access-token>'
```

Never put production tokens into shell history, logs, or chats; use test credentials and authorized environments. If the actual response returns `401` with valid CORS headers, JavaScript can read `Response.status === 401`; the failure lies in **token or authorization**, not preflight.

### 11.4. Questions When OPTIONS Returns 401

```text
Browser OPTIONS request
 -> WAF/gateway auth?
 -> Spring Security CORS integration?
 -> CSRF filter?
 -> Routing / path rewrite?
 -> OAuth2 login entry point redirect?
```

**Do not fix by attempting to send a bearer token in OPTIONS from JavaScript.** The browser generates preflights; JS cannot inject auth via `Access-Control-Request-*` headers. Configure **CORS preflight handling independently of user tokens**, while keeping auth enforced on the actual request.

### 11.5. Questions When POST Succeeds Yet JS Reports CORS Failure

Check:

- Does the actual response carry `Access-Control-Allow-Origin`?
- Did the app return 201, only for a gateway or exception handler to drop the header?
- Did the actual response return wildcard ACAO alongside `credentials: include`?
- Did a redirect response or callback lack proper CORS headers?
- Did the server already execute business side effects before the browser blocked reading the response? Is there an idempotency key?

**A response blocked from browser JS reading does not mean the backend skipped processing the request.**

### 11.6. Checking Duplicate Headers

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Origin: https://app.example.test
```

Setting headers at both gateway and backend can emit duplicates or cause proxies to join them with commas, breaking browser validation. Designate a single CORS policy owner or keep headers consistent across layers.

### 11.7. Debugging Missing Cookies in the Browser

Check in order:

1. Is fetch `credentials` set to `include`?
2. Does the cookie match `Domain`, `Path`, `Secure`, expiration, and browser partitioning?
3. Are frontend and API **same-site or cross-site**, and does `SameSite` permit sending?
4. Is the browser blocking third-party cookies/tracking?
5. Are HTTPS/TLS working properly?
6. Does the response include exact-origin ACAO + ACAC `true`?
7. Was the CSRF token bootstrapped and sent properly?

**Passing CORS never forces the browser to attach cookies against SameSite or privacy rules.**

## 12. CORS Preflight in OAuth 2.0/OIDC

### 12.1. The Authorization Endpoint Uses Browser Navigation, Not Fetch JSON APIs

In **OIDC Authorization Code Flow + PKCE**, the user agent normally performs a **top-level redirect** to the OP's `/authorize` and returns to the RP redirect URI with authorization code/`state`. This is a **navigation flow**, not a cross-origin `fetch()` reading JSON from `/authorize`.

Flow:

```text
Browser -> OP /authorize?response_type=code&client_id=...
OP -> RP /callback?code=...&state=...
RP -> OP /token (backchannel if BFF/confidential client)
```

If a frontend tries `fetch("https://op.example.test/authorize")` and hits CORS, the fix **is not** enabling wildcard CORS on the OP authorization endpoint; use the **proper OIDC browser redirect flow** with registered redirect URIs, `state`, and PKCE/nonce per profile.

### 12.2. Token Endpoint and Public Browser Clients

An SPA public client implementing Authorization Code + PKCE may call the **token endpoint** via browser fetch from an OP-approved origin. In that case, the OP configures CORS on its token endpoint per client registration/policy.

**CORS is not public-client authentication**:

- `client_id` is an identifier, not a password.
- PKCE `code_verifier` binds the authorization code to the client flow.
- Redirect URI, `client_id`, and single-use authorization codes must still be validated by the AS.
- Never embed confidential client secrets in JavaScript and rely on CORS to "keep them secret."
- Never allow arbitrary origins to exchange arbitrary codes; the AS enforces OAuth grant/client policies.

With a BFF, token exchange runs **server-to-server**, outside browser CORS. The browser communicates with the BFF using cookies/sessions or its own API contract.

### 12.3. Introspection and Revocation Are Usually Backend Dependencies

**OAuth Token Introspection (RFC 7662)** is intended for RSs or authorized backends querying token state with client authentication/binding. **Never open introspection endpoints with wildcard ACAO to browsers** so frontends can check access tokens themselves—this leaks token metadata and expands the attack surface.

Similarly, token revocation (RFC 7009) must enforce AS/client authentication/profiles; **CORS never gives a caller authority to revoke another client's tokens**.

### 12.4. Refresh Tokens and CORS Are Different Concerns

Refresh tokens are redeemed at the AS token endpoint per grant/policy. Being able to send CORS POSTs from a browser **does not make storing refresh tokens in localStorage safe**. Ensure:

- Refresh token rotation or sender-constraining per BCP and client type.
- Safe storage (BFF server-side, OS keystore for native, browser threat model for SPAs).
- Lifetime limits, revocation, reuse detection, and zero token logging.
- CSRF protection when cookie/session auth triggers a BFF refresh endpoint.

**Never pass refresh tokens in diagnostic query strings/headers** just to test OPTIONS.

### 12.5. DPoP-Bound Tokens Need an Extra Request Header, Yet CORS Remains Only a Browser Step

When browsers use DPoP:

```http
Access-Control-Request-Headers: authorization,content-type,dpop
```

The API preflight policy must permit the `DPoP` header:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, DPoP
```

Yet the RS must still verify the **DPoP JWT signature, `typ`, `htm`, `htu`, `iat`, `jti`, `ath`, and key binding `cnf.jkt`** with an appropriate replay store. When an attacker holds only a token without the sender key, PoP blocks token-only replay; **ACAH neither verifies keys nor prevents replay**.

### 12.6. CORS Origin Differs from OAuth `aud`, `scope`, and `iss`

```text
Origin:
    Source web page executing the browser fetch.

Issuer (iss):
    Authorization Server / OP that issued the token.

Audience (aud):
    Intended Resource Server or client receiving the token,
    depending on token type/profile.

Scope:
    Permissions represented by the token.

Client ID:
    OAuth client registration.

Redirect URI:
    AS-registered callback for authorization responses.
```

A token with `aud=orders-api` never becomes valid at `payments-api` simply because both APIs allow CORS from `https://app.example.test`. Allowing `https://app.example.test` likewise **never grants `payments:refund` scope inside a token**.

### 12.7. Logout and Browser Sessions

Local logout must invalidate the server-side RP session, clear session cookies, and handle refresh tokens/token families per policy. A still-valid preflight cache entry does not keep tokens/sessions active; actual requests must receive 401/403 once sessions or tokens become invalid.

OIDC RP-Initiated, Front-Channel, and Back-Channel Logout are **separate logout protocols**; **CORS OPTIONS is not a session logout signal** and cannot replace OP/RP coordination.

## 13. Threat Model: What Does CORS Preflight Protect Against vs. Miss?

| Risk | How Does CORS/Preflight Help? | Additional Controls Needed |
| --- | --- | --- |
| Attacker website runs JS to read API responses from disallowed origin | Browser blocks cross-origin response reads if API denies CORS | Avoid leaks via cache/JSONP/postMessage/redirects; authz still required |
| Attacker website sends non-safelisted custom header/method | Preflight can block the actual request when origin/method/header is disallowed | Independent CSRF protection and API authorization |
| Attacker submits safelisted state-changing HTML form | **May skip preflight**; action can still execute | CSRF tokens/Origin checks/SameSite/Fetch Metadata |
| Attacker uses curl/Postman/server | **CORS does not block** | Authentication, rate limits, authorization, sender proof |
| XSS executes inside allowed frontend origin | **CORS treats scripts as coming from the allowed origin** | CSP, output encoding, BFF, token hygiene |
| Browser sends cookies unintentionally | CORS does not prevent sending cookies | SameSite/CSRF/session policies |
| Bearer access token stolen | ACAH allowing Authorization does not detect theft | TLS/storage, TTL, audience/scope, DPoP/mTLS, revocation |
| JWT has wrong issuer/audience | CORS does not inspect/verify JWTs | RS cryptographic/profile validation |
| Refresh token replayed | CORS does not detect refresh reuse | AS rotation/sender binding/revocation |
| API/OP redirect hijacked | CORS does not replace redirect URI registration | PKCE/state/nonce, AS allowlisted redirects |
| CDN caches private response wrongly | CORS headers do not bind caches to identity | Private cache policies/cache keys/authorization |
| Business POST submitted twice | OPTIONS does not stop duplication | Idempotency keys and transaction constraints |
| Gateway forces login on OPTIONS | Preflight fails without user bearer token | CORS layer handles preflight ahead of auth |

### 13.1. Three Layers Requiring Independent Checks

```mermaid
flowchart TD
    A["Browser JS wants to call API"] --> B{"Browser CORS policy check"}
    B -->|"Preflight required"| C["OPTIONS: Origin + requested method/headers"]
    C --> D{"Server's CORS policy accepts?"}
    D -->|No| X["Browser blocks actual request"]
    D -->|Yes| E["Actual HTTP request"]
    B -->|"No preflight required"| E
    E --> F{"Server authentication + token validation"}
    F -->|Invalid| U["401/403 according to policy"]
    F -->|Valid| G{"Scope + resource/tenant + CSRF if cookie"}
    G -->|Denied| U
    G -->|Allowed| H["Execute business operation"]
    H --> I["Actual response: browser checks CORS"]
    U --> I
    I --> J["JS may read response only if CORS passes"]
```

This diagram separates **browser CORS decisions**, **backend credential authorization**, and **response exposure**. For non-preflighted requests, the request still reaches the backend; a CORS failure on the response **does not undo side effects**.

### 13.2. Two Opposite Mistakes

- **"CORS is our API security layer, so we don't need JWT verification."** False: attackers call APIs with server-side clients unaffected by SOP/CORS.
- **"CORS is just a nuisance—disable it everywhere."** Also false: allowing untrusted websites to read cross-origin responses can leak session data/cookies whenever credentials and cookie policies allow; use a strict allowlist.

The right policy is **allowing only origins with a valid business purpose**, while maintaining separate token, session, CSRF, authorization, and data protections.

## 14. Case Study 1: SPA OAuth Bearer Token and Orders API

### 14.1. Architecture

```text
Frontend origin:  https://app.example.test
API origin:       https://api.example.test
AS/OP issuer:     https://login.example.test
Access token:     JWT (or opaque per AS)
Audience:         orders-api
Required scope:   orders:create
Browser cookies:  unused for bearer-only API
```

The user logged in via Authorization Code + PKCE. The SPA holds a suitable access token T and calls:

```javascript
const response = await fetch("https://api.example.test/orders", {
  method: "POST",
  mode: "cors",
  credentials: "omit",
  headers: {
    Authorization: "Bearer " + accessToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ productId: "p-42", quantity: 1 })
});
```

### 14.2. Preflight Request

```http
OPTIONS /orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

### 14.3. Actual Request Must Validate the Access Token

The API receives the POST carrying T and verifies:

1. Trusted issuer `https://login.example.test`.
2. Valid JWT signature and allowed algorithm/profile, or trusted opaque introspection.
3. `aud=orders-api`; valid `exp`/`nbf` and token type.
4. Scope includes `orders:create`, and the subject may create orders.
5. DPoP/mTLS sender binding if the access token belongs to a sender-constrained profile.
6. Product/tenant/quantity rules, rate limits, and idempotency when creating resources.

If scope is missing, the API returns 403 per policy even though preflight passed. If T was revoked, the API must reject per revocation strategy even while preflight Max-Age remains within 300 seconds.

### 14.4. Common Pitfalls

**OPTIONS returns 401:** Spring Security enabled `oauth2ResourceServer`, yet the CORS filter does not run ahead of authentication. Never attach T to OPTIONS; fix CORS filter ordering.

**OPTIONS 204 yet POST blocked:** the actual 201/403 response lacks ACAO or a proxy stripped it. Apply CORS headers consistently to actual responses and error handlers.

**Next GET skips OPTIONS:** preflight cache is active or GET has no custom headers; never assume auth was bypassed.

**Wildcard ACAO:** without cookies this works in certain public/bearer-only browser cases, yet private APIs should still enforce allowlists per threat model alongside authn/authz; never open wildcards assuming bearer tokens are "enough."

## 15. Case Study 2: BFF Using Session Cookies, CSRF, and CORS

### 15.1. Architecture

```text
SPA:                https://app.example.test
BFF/API:            https://bff.example.test
OP:                 https://login.example.test
Browser credential: __Host-session (HttpOnly/Secure/SameSite)
OAuth tokens:       stored server-side at BFF
CSRF token:         bound to browser/session, verified by backend
```

The SPA sends:

```javascript
await fetch("https://bff.example.test/api/settings", {
  method: "PATCH",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ notifications: false })
});
```

Preflight typically carries `Access-Control-Request-Method: PATCH` and `Access-Control-Request-Headers: content-type,x-csrf-token`, without the session cookie.

### 15.2. CORS Preflight for Cookie-Based BFF

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The actual PATCH must **still**:

- Carry a valid server session cookie when browser policies allow sending it.
- Carry a valid CSRF token, not merely the header name.
- Pass account/settings ownership authorization.
- Not use a session invalidated by logout/idle timeout.
- Return matching ACAO and ACAC so JS can read the response.

### 15.3. Confusing CORS with CSRF

A developer fixes a 403 error by writing:

```java
// Anti-pattern: disabling CSRF globally to "fix CORS".
http.csrf(csrf -> csrf.disable());
```

If the BFF uses cookies/sessions, this exposes state-changing requests to CSRF; it is **not a preflight fix**. Always verify **whether 403 occurred on OPTIONS or the actual PATCH**:

- If **OPTIONS 403**: inspect CORS policy, method/header allowlists, and security filter ordering.
- If **PATCH 403**: inspect CSRF token, session, and resource permissions.

### 15.4. BFF and OAuth Refresh Tokens

A refresh token in the BFF can remain valid after a browser session ends if logout is incomplete. Preflight never deactivates refresh tokens. Logout must invalidate the RP session server-side and revoke/clean refresh tokens/token families per policy; subsequent actual API calls must reject the old session.

### 15.5. Cookie SameSite and Cross-Origin Same-Site

`https://app.example.test` and `https://bff.example.test` are **cross-origin** yet potentially **same-site**, so `SameSite=Lax` does not necessarily block cookies between the two hosts when domain/path/credentials align. When the frontend lives on a completely different site, browsers can block `SameSite=Lax` cookies in subresource fetches; `SameSite=None; Secure` may be needed while still subject to privacy restrictions.

**Never try to "fix SameSite" with wildcard CORS.** They are independent mechanisms.

## 16. Case Study 3: API Gateway/CDN Blocking OPTIONS Before Spring

### 16.1. Symptoms

The browser shows:

```text
Response to preflight request doesn't pass access control check:
 It does not have HTTP ok status.
```

DevTools shows:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Response:

```http
HTTP/1.1 302 Found
Location: /login
```

Cause: the gateway applies a rule "any request lacking an authenticated user → redirect to login," **including OPTIONS**. Spring behind it never receives the request to apply CORS.

### 16.2. Proper Fix

1. Designate **one CORS policy owner**: gateway or Spring.
2. If the gateway handles preflight: validate exact `Origin`, route-specific ACRM/ACRH allowlists, and return 2xx + valid CORS headers.
3. If Spring handles preflight: have the gateway forward OPTIONS to Spring **without demanding a user bearer/session**, and without redirecting.
4. Actual POST requests must still enforce authn/authz at gateway/service per architecture.
5. When the gateway returns 401/403/5xx on actual requests, include appropriate CORS response headers for allowed origins **without leaking data or credentials**.
6. Prevent duplicate ACAO headers set by both gateway and Spring.
7. Regression-test across browsers, CDN caches, multiple origins, and multiple endpoints.

### 16.3. Why Avoid Blindly Using "permitAll OPTIONS"?

Exempting HTTP OPTIONS from authentication may be needed for CORS preflights to function, yet **does not mean** the server should accept **every Origin, every method, and every header**. A preflight response must reflect **CORS policy**, not merely status 200.

```text
OPTIONS request arrives
    -> Recognize CORS preflight
    -> Validate Origin + actual Method + requested Header names
    -> Return allowed CORS response / deny
    -> Do NOT use it as proof of user authentication

Actual request arrives
    -> Verify bearer/session, scope, resource/CSRF policy
    -> Execute only if authorized
```

## 17. CORS Preflight Test Matrix

| Case | Request / Context | Expected Outcome |
| --- | --- | --- |
| Same-origin fetch | SPA and API share origin | No CORS preflight needed under SOP |
| Cross-origin public GET | No custom headers | Usually no preflight; actual response still checked for CORS |
| Cross-origin bearer GET | JS sets `Authorization` | OPTIONS sent unless preflight cache hits |
| Cross-origin JSON POST | `Content-Type: application/json` | Preflight |
| Cross-origin form POST | Form-urlencoded, no custom headers | May skip preflight |
| Cross-origin PUT | Method PUT | Preflight |
| Cross-origin DELETE | Method DELETE | Preflight |
| Custom `X-Tenant-ID` | GET with custom header | Preflight |
| Custom `X-CSRF-Token` | Cookie-auth POST | Preflight; actual CSRF still checked |
| Cookie-only GET | No custom headers | Cookies alone do not trigger preflight |
| Exact allowed Origin | `https://app.example.test` | ACAO matches single exact origin |
| Disallowed Origin | `https://attacker.test` | Browser blocks reading response under CORS |
| Origin differing by port | `https://app.example.test:8443` | Never auto-allowed |
| HTTP Origin instead of HTTPS | `http://app.example.test` | Never auto-allowed |
| Spoofed suffix Origin | `app.example.test.attacker.test` | Rejected |
| Subdomain takeover | Broad wildcard origin hijacked | Test flags overly broad allowlist risk |
| Literal `Origin: null` | Opaque origin | Disallowed by default on private APIs |
| Multiple origins in ACAO | Comma-separated list | Browser CORS check fails |
| Duplicate ACAO from gateway+Spring | Repeated header | Test catches config conflict |
| Wildcard ACAO + credentials include | `credentials: include` | Browser rejects credentialed response |
| Exact ACAO + ACAC true | Credentialed request from allowed origin | Browser can read response if cookie/network policies pass |
| Missing ACAC with credentials include | Cookie-based SPA | Browser blocks response |
| Wrong-case ACAC `True` | Not lowercase `true` | Browser treats as invalid |
| No credentials sent | Bearer-only `credentials: omit` | ACAC unneeded, yet ACAH Authorization mandatory |
| Authorization missing from ACAH | ACRH includes authorization | Preflight fails |
| Content-Type missing from ACAH | ACRH includes content-type | Preflight fails |
| DPoP missing from ACAH | ACRH includes dpop | Preflight fails |
| Method omitted from ACAM | POST requested when only GET allowed | Preflight fails |
| OPTIONS 204 missing ACAO | Allowed route missing header | Preflight fails |
| OPTIONS 401 bearer challenge | Preflight lacks bearer token | Browser blocks; fix CORS ordering |
| OPTIONS 302 login | Gateway redirect | Do not treat as auth flow; fix gateway |
| OPTIONS 404/405 | Route unsupported | Preflight fails |
| WAF blocks OPTIONS | Gateway firewall | CORS preflight fails before app |
| Actual 201 missing ACAO | Preflight passed, POST executed | Browser blocks reading response; side effect may have occurred |
| Actual 401 with ACAO | Invalid token | Frontend reads 401 per policy |
| Actual 403 with ACAO | Missing scope or CSRF | Frontend reads 403 per policy |
| Actual 5xx with ACAO | Business failure | Frontend sees error instead of generic CORS |
| Unexposed `WWW-Authenticate` | JS needs to read header | Requires Expose-Headers if policy permits |
| `Set-Cookie` in Expose-Headers | JavaScript tries reading Set-Cookie | Still unreadable via fetch headers |
| Preflight Max-Age cache hit | Compatible second request | May omit new OPTIONS |
| Max-Age expired | Subsequent request | Browser may send new OPTIONS |
| Allowlist changed before Max-Age expires | Origin just removed | Actual response enforces updated CORS policy; auth remains separate |
| Cross-origin response mis-cached by CDN | User A's data served to User B | Cache policy/authorization must prevent |
| Missing `Vary: Origin` | Dynamic ACAO behind CDN | Regression test catches cache mixing |
| `mode: no-cors` | JS attempts to read private JSON | Not a workaround; opaque response |
| curl calls API without Origin | Server-to-server | CORS does not block; auth still mandatory |
| curl spoofs allowed Origin | Non-browser client | Origin is not proof of auth |
| XSS on allowed origin | Malicious script calls API | CORS does not stop; XSS/authorization protections required |
| Forged session cookie from attacker | Stolen cookie | Server session revocation/sender controls required |
| HTML form CSRF | Safelisted POST | Backend CSRF protection rejects |
| OAuth bearer token wrong `aud` | Preflight passes | Actual RS rejects |
| OAuth token missing scope | Preflight passes | Actual RS rejects |
| Expired access token | Preflight still cached | Actual RS rejects |
| Revoked opaque token | Preflight passes | Actual RS/introspection rejects |
| OP `/authorize` fetch | SPA attempts AJAX login | Switch to OIDC redirect flow; do not enable loose CORS |
| BFF server-to-AS `/token` | Backchannel server call | Outside browser CORS |
| Token endpoint CORS for public client | SPA uses code+PKCE | CORS policy + independent PKCE/client/grant checks |
| PNA/local network request | Browser applies private-network checks | Do not expose local-device APIs broadly |

### 17.1. Automated Testing by Layer

**Unit tests** for CORS policy:

- Exact allowed/disallowed origins, scheme/port mismatches, `Origin: null`.
- Per-route ACRM method allowlists.
- Correct ACRH parsing, covering `Authorization`, `Content-Type`, `DPoP`, and custom headers.
- Consistent ACAC/ACAO rules across bearer-only and cookie-based routes.

**Integration tests** for backend/gateway:

- OPTIONS is not intercepted by OAuth login redirects or blocked by SecurityFilterChain ahead of CORS.
- Actual 201/401/403/429/500 responses include valid CORS headers for allowed origins without leaking tokens.
- CORS headers are never duplicated across gateway/WAF/CDN hops.
- Cookie CSRF checks still run on actual state-changing requests.
- JWT/opaque tokens with wrong issuer/audience/scope are still rejected even when CORS permits the origin.

**Browser end-to-end tests**:

- Inspect Network tab, browser credentials mode, SameSite, and browser cookie privacy behavior.
- Test cross-origin GET, JSON POST, and DELETE both with and without preflight cache hits.
- Test frontend handling of preflight errors vs. actual 401/403 auth failures.
- Test responses blocked from reading after side effects occurred; verify client retry idempotency.
- Test across supported browsers/versions rather than relying solely on curl.

## 18. Common Anti-Patterns

| Anti-Pattern | Why Is It Wrong? | Fix |
| --- | --- | --- |
| "CORS is authorization" | Curl/server clients are unaffected by browser SOP | API verifies token/session/scope/owner |
| "Request Origin proves caller identity" | Non-browser clients can spoof Origin | Origin is only a CORS/CSRF signal, not identity |
| "No ACAO means browser won't send the request" | Safelisted requests still hit the server | Enforce CSRF/business authorization |
| "OPTIONS must carry the user's bearer token" | Browser preflight omits actual Authorization header | CORS layer runs ahead of auth |
| "OPTIONS 200 is enough" | Missing ACAO/ACAM/ACAH still fails CORS | Return proper CORS response headers |
| "Permitting all OPTIONS suffices" | Skips checking allowed Origin/method/headers | Route-specific CORS policy |
| "Enable `@CrossOrigin("*")` on all controllers" | Expands cross-origin read surface | Exact allowlist and route-specific policies |
| Unconditionally reflecting Origin and `ACAC: true` | Attacker websites can read credentialed responses | Allowlisted origins and strict credential policy |
| Comma-separated multiple origins in ACAO | Browsers do not accept multi-origin ACAO lists | Return single allowlisted matching origin |
| ACAO `*` + `credentials: include` | Browsers reject credentialed response | Specific origin, ACAC true when needed |
| `Access-Control-Allow-Credentials: false` | Not a valid value for "allow uncredentialed" | Omit the header when unnecessary |
| `Access-Control-Allow-Headers: *` for everything | Wildcard semantics are restricted; Authorization excluded | Enumerate specific allowed headers |
| Omitting `Authorization` from ACAH | Bearer preflight fails | Add Authorization on allowed routes |
| Omitting `DPoP` from ACAH | DPoP-bound preflight fails | Allow DPoP header and still verify proof |
| Adding ACAH Authorization then dropping JWT validation | Any bearer string gets accepted | Keep CORS and token validation independent |
| Enabling CORS by disabling CSRF | Cookie-backed POSTs become vulnerable to CSRF | Keep CSRF token/Origin checks |
| Relying solely on preflight for CSRF defense | HTML forms/safelisted POSTs skip preflight | SameSite/CSRF/Fetch Metadata |
| Confusing same-origin with same-site | Cookies and CORS use different semantics | Check scheme/host/port vs. cookie site |
| Naive `endsWith("example.test")` | Host spoofing and subdomain takeovers | Exact trusted origins/registrations |
| Allowing `Origin: null` on private APIs | Attackers can generate opaque origins | Disallow by default |
| Trusting custom origin header from browser JS | Browser controls real Origin/preflight headers | Enforce server-side CORS policy |
| Redirecting API OPTIONS to OP login | Preflight is not login navigation | Return 2xx CORS response; separate login flow |
| Actual 401 API response missing ACAO | JS sees generic CORS error only | Return proper CORS headers on errors for allowed origins |
| Adding ACAO only on OPTIONS | Actual response remains unreadable | Include matching ACAO on actual responses |
| Both gateway and app set CORS headers | Duplicate/conflicting headers | Single authority or consistent configuration |
| Using `mode: "no-cors"` for JSON APIs | Opaque response cannot yield private JSON | Fix API CORS policy properly |
| Using `Access-Control-Max-Age` as auth TTL | Preflight cache holds no user identity/token state | Validate tokens/sessions on every actual request |
| Publicly CDN-caching `/api/me` | Leaks private responses across users | `no-store`/private caching and auth-aware cache keys |
| Using `Vary: Origin` as user cache key | Origin does not identify individual users | Key caches by identity/authorization |
| Enabling CORS on `/authorize` for SPA AJAX login | OAuth login is a navigation flow | Authorization Code + PKCE redirect |
| Opening token endpoint CORS to all origins and skipping client checks | CORS does not issue OAuth grants | Enforce PKCE/client/redirect/grant checks |
| Treating passing preflight as active refresh token | Preflight does not introspect tokens | AS token lifecycle/reuse detection |
| Accepting stale access tokens post-logout due to cached CORS | Conflates cache policy with token state | Verify/revoke sessions/tokens on actual requests |
| Using curl 200 as proof browsers pass | Curl does not enforce CORS | Browser E2E validation |
| Debug-logging raw `Authorization` | Leaks tokens in logs | Redaction/short TTL/revocation |
| Conflating CORS failures with backend 401/403 | Hard to fix the right layer | Separate OPTIONS vs. actual request failures |

## 19. Production Deployment Checklist

1. **Scope:** enumerated browser frontend origins permitted per API, using exact scheme/host/port and verified tenant registration where dynamic?
2. **Endpoints:** distinguished public, cookie/session, bearer-only, and admin APIs so wildcards/ACAC are not enabled carelessly?
3. **Method/header allowlists:** listed exact allowed methods and header names including `Authorization`, `Content-Type`, `DPoP`, or `X-CSRF-Token` where required?
4. **Preflight response:** OPTIONS with `Origin` and `Access-Control-Request-Method` handled by CORS layer before auth, returning 2xx + valid ACAO/ACAM/ACAH?
5. **No credentials on preflight:** never requiring bearer tokens, session cookies, CSRF tokens, or login redirects **on preflights**?
6. **Actual request:** still validating OAuth bearer tokens or server sessions per auth model; never equating passing preflight with authenticated users?
7. **JWT/opaque tokens:** RS checks `iss`, signature or introspection `active`, `aud`, `exp`/`nbf`, token type, scope, and owner/tenant?
8. **Sender constraints:** when DPoP/mTLS is used, browser permitted to send required headers and backend verifies proof/`cnf`, not merely ACAH?
9. **Cookies:** when fetching with `credentials: include`, ACAO is an exact allowlisted origin, ACAC is `true`, and `SameSite`/`Secure`/Domain/Path/browser privacy are verified?
10. **CSRF:** cookie-auth state-changing endpoints enforce CSRF tokens and Origin/Fetch Metadata checks; never disabling CSRF to "fix CORS"?
11. **XSS/token storage:** never confusing a CORS allowlist with XSS defense on allowed frontends; choosing suitable BFF/session or storage models?
12. **Response path:** actual 200/201/204/401/403/429/500 responses from gateways/apps consistently return valid CORS headers for allowed origins?
13. **Headers:** no multi-origin ACAO lists or duplicates across gateway/CDN; `Vary: Origin` included whenever ACAO is dynamic?
14. **Redirects:** preflight never redirects to login; frontends call HTTPS directly, keeping OIDC authorization redirects separate?
15. **Caching:** recognized preflight cache is not auth cache and `Access-Control-Max-Age` is merely CORS TTL; private responses protected from shared CDN caching?
16. **Origin spoofing:** never treating Origin as proof of an OAuth client; disallowing `null`/subdomain wildcards without an explicit threat model?
17. **Fallbacks/errors:** when OPTIONS fails, actual request is withheld; when actual CORS fails, side effects may have occurred—client retries are idempotent?
18. **Gateway:** OPTIONS passes WAF/security middleware appropriately while actual requests remain subject to authentication/authorization?
19. **OAuth/OIDC:** SPA Authorization Code + PKCE uses proper redirects, token endpoint CORS matches public-client contract; introspection/revocation closed to browsers?
20. **Security testing:** tested form CSRF, XSS in allowed origins, wrong-audience tokens, replay/sender binding, logout/revocation, and browser cookie limits?
21. **Network testing:** ran cross-origin browser E2E and curl diagnostics, verifying preflight cache, duplicate headers, 401/302/403, and CDN behavior?
22. **Observability:** metrics track OPTIONS pass/deny, CORS origin denials, actual token 401/403, and preflight latency without logging raw tokens/cookies?

## Summary

A **CORS preflight** is an `OPTIONS` request sent by the browser ahead of certain cross-origin requests to ask whether the API permits the **origin**, **actual method**, and **request header names**. Requests carrying JavaScript-set `Authorization`, `Content-Type: application/json`, `PUT`/`DELETE`, or custom headers typically trigger preflight whenever no valid match sits in the browser preflight cache.

A passing preflight requires compliant CORS policy headers—typically `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`; requests using `credentials: include` further require **exact-origin ACAO and ACAC `true`**. **Actual responses must also pass CORS checks**; returning 204 on OPTIONS alone is never enough.

**CORS does not replace authentication, authorization, or CSRF protection.** Browsers can send simple requests without preflight; `curl`/server-side callers ignore SOP/CORS; XSS inside an allowed origin inherits that origin's privileges. APIs must validate JWT/opaque access tokens, issuer, audience, scope, lifetime, sender binding, user/tenant/owner, and CSRF for cookie auth. A cached preflight **never confirms a token remains active**, nor does it stop refresh-token reuse or token theft.

Secure design starts by **choosing the right auth model** (bearer-only vs. session/BFF), **a minimal origin allowlist**, **CORS filter ordering ahead of auth middleware for preflight**, **consistent CORS headers on actual responses**, and **intact server-side authorization**. When debugging, always ask: did it fail on **OPTIONS preflight**, on the **actual HTTP status**, or when the **browser read the response**? Those three failures require different fixes.

**References:** WHATWG Fetch Standard (CORS protocol, preflight request/response, and CORS-preflight cache); RFC 6454 (The Web Origin Concept); RFC 9110 (HTTP Semantics); MDN Web Docs (Cross-Origin Resource Sharing/CORS, Fetch API credentials, SameSite cookies); OWASP Cross-Site Request Forgery Prevention Cheat Sheet; OAuth 2.0 RFC 6749 and Bearer Token Usage RFC 6750; OAuth 2.0 Security Best Current Practice RFC 9700; PKCE RFC 7636; Token Introspection RFC 7662; Token Revocation RFC 7009; DPoP RFC 9449; OAuth mTLS RFC 8705; OpenID Connect Core 1.0.
