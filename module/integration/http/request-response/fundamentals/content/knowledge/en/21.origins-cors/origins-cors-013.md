# CORS, CSRF, and Authentication: Three Different Protection Scopes

A user is logged into `https://bank.example.test` with a session cookie. In another tab, they open an untrusted website `https://attacker.example.org`. That website is not allowed to read the balance via CORS, yet can it trick the browser into sending a money-transfer request?

Conversely, if a backend configures:

```http
Access-Control-Allow-Origin: https://partner.example.org
Access-Control-Allow-Credentials: true
```

that means the partner website is allowed to **read a credentialed response** from the browser under suitable conditions. It **does not mean** the server verified the right user, the user has permission to transfer money, or the request just sent was not CSRF.

These are three boundaries to distinguish:

1. **CORS**: When JavaScript running at another *origin* calls an HTTP API, **does the browser allow it to read the response or send a request needing preflight?**
2. **CSRF protection**: Was a request carrying **credentials automatically attached by the browser**, such as a session cookie, actually initiated within a trusted action flow rather than abused by another site?
3. **Authentication/authorization**: **Who is calling?** Is the credential/session/token valid? And **does that caller have permission** to act on the specific resource?

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. We will walk through the full journey **URL → origin/site → method → request headers/body → CORS preflight → cookie/token → HTTP status → response headers/body → cache/redirect/transport**, with JavaScript, Spring Security, `curl`, Mermaid diagrams, and answered exercises.

> **Main idea:** **CORS is not authentication**, **CORS is not CSRF protection**, and **a CSRF token does not replace authorization**. All three mechanisms must typically work together in browser systems using cookie-based logins.

## 1. A table asking the right protection questions

| Mechanism | Core question | Primary asset/boundary | Example |
|---|---|---|---|
| **Same-Origin Policy (SOP)** | Can script at origin A access data from origin B? | Data boundary between origins in browsers | Script cannot read cross-origin response without permission |
| **CORS** | Does the server let the browser share a cross-origin response, and permit intended method/header names via preflight? | Browser response visibility and preflight policy | ACAO/ACAC/ACAM/ACAH |
| **CSRF protection** | Was a state-changing request using ambient credentials initiated from a trusted flow? | Intent/source of state-changing action | CSRF token, Origin checks, SameSite, Fetch Metadata |
| **Authentication** | Which identity or session does the credential prove? | Request/user identity | Verifying session cookie, bearer token, HTTP auth |
| **Authorization** | Can this identity act on this resource? | Per-object/per-feature access rights | User A cannot edit User B's order |
| **Input validation** | Are data, method, content type, and preconditions valid? | Processing correctness | 400/415/422/412 |
| **HTTP cache policy** | Can a response be stored/reused for another client? | Representation sharing | Cache-Control, Vary, ETag |

A common point of confusion is that **authentication alone is not enough against CSRF**: precisely because browsers can automatically attach auth cookies, a malicious page can attempt to exploit that active session. Conversely, **a valid CSRF token is not admin authorization**; the server must still enforce authorization checks.

### Choosing control layers by threat

| Threat | Crucial control layer |
|---|---|
| Another website wants to read account JSON via Fetch | SOP/CORS, auth, cookie policy |
| Another website tricks the browser into sending a side-effecting POST with session cookies | CSRF protection + auth/authorization |
| Calling a private API with no session/token | Authentication |
| Having User A's session yet accessing User B's data | Object-level authorization |
| An allowed-CORS website suffers XSS | XSS mitigation, CSP, auth/authorization; CORS does not stop compromised scripts in the same origin |
| User A's data is mistakenly served to User B by a CDN | HTTP cache isolation/Cache-Control and auth |

## 2. URL, origin, and site: three related yet distinct concepts

For HTTP(S) URLs, **origin** is:

> **(scheme, hostname, effective port)**.

Path, query, and fragment do **not** belong to origin. **Site** is generally determined from scheme and registrable domain according to browsers' schemeful same-site rules.

| Source page | Target API | Same-origin? | Typical same-site? |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | Yes | Yes |
| `https://app.example.test` | `https://app.example.test:443` | Yes | Yes |
| `https://app.example.test` | `https://api.example.test` | **No** | Possibly yes |
| `https://app.example.test` | `https://partner.example.org` | **No** | No |
| `https://app.example.test` | `http://app.example.test` | **No** | Can differ due to scheme |
| `http://localhost:5173` | `http://localhost:8080` | **No** | Typically treated as same-site under applicable rules |
| `https://app.example.test` | `https://app.example.test:8443` | **No** | Possibly yes |

**CORS evaluates origin; SameSite cookie policy evaluates site.** Two HTTPS subdomains can be **same-site yet cross-origin**, so browser Fetch still applies CORS when `app.example.test` calls `api.example.test`.

### Visualizing on a URL

```text
https://api.example.test:8443/v1/orders/42?expand=items#section
-----   ----------------   ----  ---------------- ----------------
scheme       hostname      port        path          query

Origin: https://api.example.test:8443
```

```js
const a = new URL('https://app.example.test/dashboard?tab=1');
const b = new URL('https://api.example.test/v1/orders');
console.log(a.origin); // https://app.example.test
console.log(b.origin); // https://api.example.test
console.log(a.origin === b.origin); // false
```

Do not treat "sharing a parent domain" as sufficient proof to set wildcard ACAO or trust every subdomain: sibling subdomains, tenant domains, and staging can carry different trust levels.

## 3. SOP is the default; CORS enables controlled sharing

Browsers enforce origin boundaries so script on website A cannot arbitrarily read HTTP data from website B. **CORS** is a server-assisted mechanism declaring when a browser may share a cross-origin response.

Example setup:

```text
Frontend: https://app.example.test
API:      https://api.example.test
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/profile');
console.log(response.status);
console.log(await response.json());
```

The browser sends the request with the appropriate `Origin`:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*

```

The server allows the browser to share the response with the frontend:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json
Cache-Control: private, no-store

{"displayName":"User"}
```

If all relevant CORS conditions pass, JavaScript can read the status/body. Yet **the server does not authenticate the user via ACAO**: if the endpoint must be private, authentication/authorization still need independent enforcement.

### Two stages to keep separate

- **Can the request be sent?**: some cross-origin requests are sent directly; others require preflight.
- **Can the response be read?**: the browser performs the applicable CORS checks on the actual response.

Thus an HTTP request **can already have been sent and processed**, while the browser blocks JavaScript from reading the response. This is why **CORS is not the sole defense against CSRF**.

## 4. Threat model 1: another website wants to read account responses

Suppose a user signs into `https://bank.example.test` with a session cookie. Malicious site:

```js
// Script on https://attacker.example.org
const response = await fetch('https://bank.example.test/account/balance', {
  credentials: 'include'
});
const data = await response.json();
console.log(data);
```

The server **does not grant credentialed CORS permission** to the attacker origin. When the actual response lacks a matching ACAO, the browser **refuses to let the script read the balance response**.

**However:** whether the browser sends cookies depends on credentials mode, `SameSite`, cookie scope, expiry, and privacy policy. A request can still reach the backend; whether JavaScript can read the response is a separate question from whether the server receives the request.

### Misconfigured CORS can expose data

A dangerous configuration is **reflecting any arbitrary Origin** while allowing credentials:

```http
Access-Control-Allow-Origin: https://attacker.example.org
Access-Control-Allow-Credentials: true
```

If an attacker script can issue a credentialed request with a valid cookie under browser policy and the server returns private content, the browser may let that script **read user data**. Thus exact-origin allowlists must follow a trust model rather than unconditionally mirroring every Origin.

### Wildcard ACAO case

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

does not let the browser read responses under Fetch **credentials mode `include`**: wildcard ACAO is invalid for that mode. Do not rely on this behavior alone to protect APIs; other client/request types and risks still exist.

## 5. Threat model 2: another website only wants to trigger side effects

An attacking site **does not need to read the response** when its goal is changing a setting or submitting a transaction.

Illustrative example of a cross-origin HTML page:

```html
<!-- Illustrated to understand CSRF; never use to attack real systems. -->
<form method="post" action="https://bank.example.test/account/preferences">
  <input name="emailNotifications" value="off">
  <button type="submit">Submit</button>
</form>
```

If the backend:

1. Accepts a form POST at that route,
2. Browser sends the session cookie per cookie policy,
3. Backend only checks "valid cookie" without verifying the request came from a trusted action,

then **the side effect can happen**. The attacking website still **cannot necessarily read the response** due to SOP/CORS.

### Key point

**CORS does not forbid browsers from sending all cross-origin requests.** HTML forms, navigations, images, and several other request types follow their own rules; many requests **never trigger a CORS preflight**. Therefore:

> "An external site lacks ACAO" **does not mean** "the server will never receive side-effecting requests".

That is why **CSRF protection** exists independently: verifying evidence that the request originated from a legitimate user workflow, and never placing state changes on trivially triggerable endpoints.

### Do not assume the example always succeeds

`SameSite=Lax/Strict` cookies commonly restrict cookies across many cross-site contexts; `SameSite=None`, navigation types, browser policies, and other attributes determine whether cookies are sent. The example only shows that **CORS alone is not a CSRF barrier**, not that every cross-site POST always carries cookies.

## 6. Thought experiment: CORS fails yet the backend already wrote data

```mermaid
sequenceDiagram
    participant A as External page
    participant B as Browser
    participant S as API Server
    A->>B: Trigger form POST
    B->>S: POST + session cookie if cookie policy permits
    S->>S: Verify session, missing CSRF check
    S->>S: May write change to DB
    S-->>B: HTTP 200, no ACAO for attacker
    Note over B,A: Browser does not share response with attacker script
    Note over S: Side effect may already have occurred
```

**Two independent questions:**

- **What did the server do with the HTTP request?** That is auth/authorization/CSRF/business semantics.
- **Did the browser let JavaScript read the response?** That is SOP/CORS.

With `fetch()` in CORS mode, missing ACAO rejects the Promise even if the server already executed the request. With HTML form navigation, the browser may navigate and render the response per navigation rules; **do not treat form navigation like the Fetch response-read API**. CSRF's target is the **side effect**, not reading the response.

## 7. Preflight does not mean CSRF verification

A cross-origin JSON `PUT` request:

```js
await fetch('https://api.example.test/account/preferences', {
  method: 'PUT',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': '<csrf-token>'
  },
  body: JSON.stringify({ emailNotifications: false })
});
```

The browser normally sends an **OPTIONS preflight** because of `PUT` and non-safelisted request headers:

```http
OPTIONS /account/preferences HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

The server may permit the CORS policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### What does preflight prove?

Only that **the browser is permitted by CORS policy to send the intended request** under matching conditions. Preflight:

- **Does not send the business JSON body**.
- **Does not prove who the user is**.
- Normally **does not carry session cookies or bearer token values**.
- `Access-Control-Request-Headers` lists only **the intended header names**, not the CSRF token value.
- `Access-Control-Allow-Headers: X-CSRF-Token` **only permits the header name**, not validating the token value.
- May be cached by browsers via `Access-Control-Max-Age` while auth/CSRF checks on the actual request must still run every time.

### Actual PUT is where the CSRF token gets verified

```http
PUT /account/preferences HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
X-CSRF-Token: <csrf-token>
Content-Type: application/json

{"emailNotifications":false}
```

The backend must **validate the CSRF token against session/secret/design**, enforce auth/authorization, and validate input on the actual request; a `204 OPTIONS` response cannot serve as permission to mutate data.

## 8. Authentication verifies identity; authorization verifies permission

Authentication answers **"which identity is bound to this request?"**; authorization answers **"what can that identity do on this resource?"**.

Example:

```http
GET /v1/orders/481 HTTP/1.1
Host: api.example.test
Cookie: sid=<session-for-user-A>

```

The backend authenticates **User A**. Yet order `481` may belong to **User B**. If the backend checks only for a valid session and returns the order, that is **broken object-level authorization**; neither CORS nor CSRF tokens fix that.

### Common responses

| Condition | Suitable HTTP status | Notes |
|---|---|---|
| Missing/invalid authentication credentials | `401 Unauthorized` | With HTTP authentication, `WWW-Authenticate` per semantics/scheme |
| Authenticated user lacks permission | `403 Forbidden` | Authn passes, authz fails |
| Want to hide unauthorized resource existence | `404 Not Found` may be chosen | Avoid leaking resource existence |
| Valid session yet missing/invalid CSRF token | Usually `403 Forbidden` | Determined by framework/API contract |
| Unsupported method | `405 Method Not Allowed` | `Allow` is HTTP semantics, not ACAM |
| Unsupported Content-Type | `415 Unsupported Media Type` | Not a CORS error |
| ETag precondition mismatch | `412 Precondition Failed` | Distinct from CSRF |

**There is no fixed "CORS HTTP status".** Browsers typically turn CORS failures into rejections where JavaScript receives no readable `Response`. `401`, `403`, and `412` are **real response statuses** returned by the server; for cross-origin frontends to read them, actual error responses also need appropriate CORS headers.

## 9. Full path of a request with cookie and CSRF token

```mermaid
flowchart TD
    J["JS calls PUT JSON with credentials include"] --> B["Browser resolves target origin and cookie policy"]
    B --> P["OPTIONS preflight if required"]
    P --> PC{"Valid CORS preflight policy?"}
    PC -->|"No"| PX["Do not send actual PUT"]
    PC -->|"Yes"| R["Browser sends actual PUT + Cookie if permitted"]
    R --> AU{"Valid authentication?"}
    AU -->|"No"| E401["401 or auth error per API"]
    AU -->|"Yes"| CS{"Valid CSRF check?"}
    CS -->|"No"| E403["403 / CSRF error"]
    CS -->|"Yes"| AZ{"Authorized for resource?"}
    AZ -->|"No"| E403
    AZ -->|"Yes"| VA{"Validation, state, precondition?"}
    VA -->|"No"| ER["400 / 409 / 412 / 422 ..."]
    VA -->|"Yes"| OK["Execute business logic; suitable 2xx/3xx/4xx/5xx"]
    E401 --> F["Actual response: ACAO/ACAC for trusted origin"]
    E403 --> F
    ER --> F
    OK --> F
    F --> CC{"Browser actual CORS check passes?"}
    CC -->|"Yes"| RESP["JS receives Response: status/headers/body"]
    CC -->|"No"| FAIL["JS cannot read response"]
```

**This illustrative sequence** can vary by framework: CORS filters, authentication middleware, CSRF checks, and authorization can execute in their own order. However, **all necessary business and security checks must run**, never skipped merely because preflight cache is valid.

### Two different responses for the same URL

When the user is not signed in:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Authentication required","status":401}
```

When signed in yet missing CSRF token:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"CSRF validation failed","status":403}
```

Both can **pass CORS** so JS reads the status, yet the operation was **rejected by the server for different reasons**. Never loosen CORS to "fix" these two errors.

> **Note on HTTP `401`:** The condensed `401` example above focuses on CORS and authentication. Per RFC 9110, a server emitting `401 Unauthorized` must include at least one applicable `WWW-Authenticate` challenge for the target resource when HTTP authentication is used (such as `WWW-Authenticate: Bearer realm="api"` if the endpoint truly supports Bearer). For session/form-login apps, backends may opt for login redirects or an appropriate HTTP authentication/error contract; do not copy a challenge-less `401` response as a complete template.

## 10. Session cookies: why does CSRF risk arise?

A server can establish a login session:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"signedIn":true}
```

On subsequent requests, **the browser can attach cookies automatically** when target URL and cookie policies permit. The app does not need to set the `Cookie` header manually; in fact, browser JavaScript is forbidden from arbitrarily setting the `Cookie` request header.

### Attributes to remember

| Cookie attribute | Primary effect | Limitation |
|---|---|---|
| **`Secure`** | Restricts sending cookie over secure channels per browser rules | Does not replace TLS validation/HTTPS enforcement |
| **`HttpOnly`** | Prevents JS from reading cookie via `document.cookie` | Does not stop the browser from attaching the cookie automatically |
| **`SameSite=Strict`** | Restricts cookies in cross-site contexts | Does not block requests from sibling origins on the same site |
| **`SameSite=Lax`** | Restricts cross-site subresource requests; allows certain top-level navigations | Not a sole CSRF defense |
| **`SameSite=None`** | Permits cookies in certain cross-site contexts | Typically requires `Secure`, also subject to third-party cookie policies |
| **`Domain`** | Expands or narrows hostname scope | Does not isolate by port like SOP |
| **`Path`** | Path prefix scope for sending cookie | Not a comprehensive security boundary |
| **`Max-Age`/`Expires`** | Cookie lifetime | Not preflight `Access-Control-Max-Age` |
| **`Partitioned`** | Partitioned cookie when browser supports it | Does not replace CORS or CSRF validation |

**None of the attributes in this table independently replace complete authentication, authorization, and CSRF defense.**

### Host-only vs Domain cookies

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

When issued by `api.example.test` **without `Domain`**, the cookie is normally **host-only**. If using:

```http
Set-Cookie: sid=abc; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

the cookie gets broader scope across matching subdomains. Broaden `Domain` only when truly required: untrusted sibling subdomains can introduce cookie injection/tossing risks or other interactions. Cookie scope is not defined by full origin like CORS.

## 11. SameSite and CORS protect different dimensions

Two URL pairs:

```text
Page: https://app.example.test
API:  https://api.example.test

Cross-origin: yes
Same-site: typically yes (schemeful site)
```

and:

```text
Page: https://attacker.example.org
API:  https://api.example.test

Cross-origin: yes
Cross-site: typically yes
```

In the first pair, a cookie belonging to `api.example.test` with `SameSite=Lax`/`Strict` **can still be sent** if the request is same-site and meets scope, credentials mode, and browser policy. In the second pair, Lax/Strict cookies normally **do not accompany cross-site Fetch subrequests**.

### Default Fetch is not equivalent to SameSite

```js
// Page running at https://app.example.test
await fetch('https://api.example.test/account/me');
```

Fetch defaults to `credentials: 'same-origin'`: although the request is **same-site**, it is **cross-origin**, so browser-managed cookies normally are not attached by default. If the API supports cross-origin session cookies:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Only then is the browser allowed to consider sending cookies per policy. **`credentials: 'include'` does not force browsers to bypass `SameSite` or third-party cookie blocking.**

### A same-site site is not guaranteed trusted

Suppose `https://user-content.example.test` lets users host custom HTML/JavaScript. It may be **same-site** with the API yet **different origin**. SameSite cookies might not block some requests to the API from that site. Hence **CSRF/Origin allowlist policies** must distinguish trusted origins rather than treating every same-site subdomain as trusted.

### Do not oversimplify Lax

Some browsers have default behaviors and compatibility exceptions when `SameSite` is omitted, such as brief grace windows for certain top-level POST navigations. Never rely on a slogan like "all Lax cookies stop all POSTs" to skip CSRF tokens.

## 12. Bearer tokens: do they always need a CSRF token?

An app may use bearer tokens explicitly attached by JavaScript:

```js
const response = await fetch('https://api.example.test/orders', {
  method: 'POST',
  credentials: 'omit',
  headers: {
    Authorization: 'Bearer <access-token>',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
```

If an endpoint **only** accepts a bearer token **explicitly attached by application code**, with no ambient cookies or similar HTTP auth, an attacking cross-origin page **cannot make the browser attach a token it does not know**. In that setup **traditional CSRF risk drops significantly**; the API can adopt another security strategy without necessarily requiring synchronizer CSRF tokens on every stateless bearer endpoint.

Yet **never conclude "JWT = zero CSRF"**:

- If the token is stored in a **cookie automatically sent by browsers**, the request remains exposed to CSRF threats.
- If the app accepts **both session cookies and bearer tokens**, check which credentials the endpoint actually honors.
- If the browser attaches HTTP Basic/Digest auth or client certificates automatically, assess ambient credentials too.
- If an attacker exploits **XSS** and steals the token from JS-accessible storage, that is another threat class that CORS/CSRF tokens may fail to block.
- Tokens still require backend validation of signature, expiry, audience, issuer, scope, and resource permissions.

### `Authorization` usually triggers preflight, yet is not "CSRF protection"

`Authorization` is not a CORS-safelisted request header name, so cross-origin Fetch usually triggers preflight. **Preflight is a helpful browser policy layer**, yet neither replaces backend validation/auth nor serves as the sole CSRF defense for all designs.

### One accurate conclusion

**Whether CSRF protection is needed depends on whether browsers can automatically attach credentials accepted by the server and how side effects can be triggered** — not merely the buzzword "JWT" or "cookie".

## 13. CORS request headers are not authentication headers

A preflight for a bearer API:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

```

Preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

This **permits the `Authorization` request header name**, not validating any bearer token.

Actual POST:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"productId":42,"quantity":1}
```

The backend verifies the token, order-creation permission, product existence, inventory, and business invariants. `Access-Control-Allow-Headers: Authorization` **does not replace token verification**.

### Distinguishing the three directions of CORS headers

| Header | Placed on request/response | Function |
|---|---|---|
| `Origin` | Browser request | Source origin |
| `Access-Control-Request-Method` | Preflight request | Intended method |
| `Access-Control-Request-Headers` | Preflight request | Intended header names |
| `Access-Control-Allow-Origin` | Response | Origin permitted to read response via CORS |
| `Access-Control-Allow-Credentials` | Response | Condition for credentialed CORS responses |
| `Access-Control-Allow-Methods` | Preflight response | Methods permitted by CORS policy |
| `Access-Control-Allow-Headers` | Preflight response | Request header names permitted by CORS policy |
| `Access-Control-Expose-Headers` | Actual response | Additional response header names JS may read |
| `Access-Control-Max-Age` | Preflight response | Preflight permission caching |

Do not manually add `Access-Control-Allow-Credentials` to a request as a way to "request authentication".

## 14. `Access-Control-Allow-Credentials` and wildcard ACAO

When Fetch uses `credentials: 'include'`:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

if the server wants a trusted frontend to read the response, it returns matching headers:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Do not use**:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

expecting the browser to expose credentialed responses: **wildcard ACAO is invalid under credentials mode `include`**. The check evaluates **mode**, not whether a cookie actually arrived on the wire.

### ACAC does not authenticate the user

`Access-Control-Allow-Credentials: true` governs **browser response sharing**, not `session.valid === true`. An API can return `401` with valid ACAO/ACAC so the frontend is allowed to detect session expiration.

### Do not reflect arbitrary `Origin`

```js
// Do not do this: echo any Origin and allow credentials.
res.setHeader('Access-Control-Allow-Origin', req.headers.origin);
res.setHeader('Access-Control-Allow-Credentials', 'true');
```

Allowlist trusted origins **by scheme, hostname, and port**. Do not rely on `includes("example.test")` or suffix globs that authorize unverified subdomains/tenants.

## 15. CSRF token: synchronizer token pattern

A classic strategy for server-managed sessions:

1. Server generates an unpredictable CSRF token, **bound to the session or server-managed state**.
2. The token is distributed to the trusted frontend via HTML or a protected API.
3. Client submits the token on **state-changing requests** in a dedicated field/header.
4. Server validates the token against the session/policy **before executing side effects**.
5. Requests with missing/invalid tokens are rejected, even when the session cookie is valid.

### Illustrative flow

```mermaid
sequenceDiagram
    participant B as Trusted Browser/Frontend
    participant S as Server
    B->>S: GET /form + session Cookie
    S-->>B: HTML or JSON containing CSRF token
    B->>S: POST /settings + Cookie + CSRF token
    S->>S: Check session + CSRF token + authorization
    alt Valid
        S-->>B: 200/204 success
    else Missing/invalid token
        S-->>B: 403 Forbidden or error contract
    end
```

### Why cross-origin attackers cannot easily steal the token

An external site cannot bypass SOP/CORS to read a protected form/JSON merely by sending a request. CSRF tokens must be **distributed over proper channels**, carry sufficient entropy, and be properly bound; leaking via URL logs, public caches, or CORS misconfiguration weakens protection.

**Never place CSRF tokens in URL query parameters**, where values can leak through Referer headers, browser history, access logs, or analytics. Avoid storing tokens in responses that shared caches could serve to other users.

## 16. Double-submit cookie and signed tokens

Another design uses a **double-submit cookie**:

1. Server sets a dedicated CSRF cookie/token.
2. The trusted frontend retrieves the token through the designed channel and sends that value back in a **request header** or form field.
3. Backend verifies **correlation between the cookie token and header/form field**; in the **signed double-submit** variant, the token is signed/bound to the session or an appropriate secret.

Conceptual example:

```http
POST /account/settings HTTP/1.1
Host: api.example.test
Cookie: sid=<session-cookie>; XSRF-TOKEN=<csrf-cookie-value>
X-XSRF-TOKEN: <csrf-header-value>
Content-Type: application/json

{"theme":"dark"}
```

### Why prefer bound/signed designs?

**Naive double-submit** merely comparing two unbound values can be attacked in threat models where an attacker can **inject/set cookies on a related domain**. Signed double-submit or session-bound synchronizer tokens mitigate this when properly implemented.

### JS reading a token does not mean reading the session cookie

Session cookies should be protected with `HttpOnly` when appropriate. A SPA-specific CSRF token can **intentionally be JS-readable**, yet never store a bearer-equivalent session secret inside a trivially JS-readable cookie.

If the frontend lives on `app.example.test` while the CSRF cookie is **host-only** on `api.example.test`, `document.cookie` on `app` **cannot read the API's cookie**. A real distribution strategy is required (such as a bootstrap endpoint with strict CORS and a JSON response, a same-origin BFF, or cookie scoping fitting the threat model); **do not merely flip `HttpOnly=false` and assume cross-origin JS can read every cookie**.

### Do not serve CSRF tokens to arbitrary origins

If an API exposes tokens via JSON with wildcard/reflected ACAO and ACAC true, untrusted sites could read the token whenever cookie policy allows—defeating CSRF protection. Establish **trusted origins** and security policy before issuing tokens.

## 17. `Origin` and `Referer` verification for unsafe methods

A defense layer can validate HTTP `Origin` (and `Referer` when suitable) on state-changing requests:

```http
POST /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: sid=<session-cookie>

theme=dark
```

The backend can accept only source origins allowed for that operation type. When a request omits `Origin` or sends `Origin: null`, establish **an explicit policy**, never treating it by default as "trusted same-origin".

### Safety considerations

- Browsers govern `Origin` under their rules, yet **non-browser clients can forge Origin**.
- Resolving target origin behind a reverse proxy must avoid trusting `X-Forwarded-Host`/`Forwarded` from untrusted hops.
- If using `Referer`, account for stripping/truncation caused by privacy/referrer policies.
- `Origin: null` can come from opaque/sandboxed origins; never trust it by default.
- Verify **scheme, hostname, and port**, not merely a host suffix.
- If an API allows multiple trusted origins, anti-CSRF criteria may **differ** from the CORS allowlist depending on business flows.

**Origin/Referer validation can be a strong CSRF defense layer in browser contexts**, yet does not replace authentication, authorization, or token validation across every model.

## 18. Fetch Metadata: `Sec-Fetch-Site` provides request context

Browsers may attach Fetch Metadata request headers such as:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
```

Or for same-origin calls:

```http
Sec-Fetch-Site: same-origin
```

This signals to the backend **the request's source context**. Servers can apply a **resource isolation policy** rejecting risky cross-site requests, especially unsafe methods.

| `Sec-Fetch-Site` | General meaning |
|---|---|
| `same-origin` | Request originated from the exact same origin |
| `same-site` | Same site, though possibly a different origin |
| `cross-site` | Cross-site origin |
| `none` | Certain user-initiated top-level requests |

### Do not oversimplify into "same-site is always trusted"

A site on a user-controlled sibling subdomain sends `Sec-Fetch-Site: same-site`. Therefore policies may need to separate **trusted same-origin** from **untrusted same-site**.

### Do not replace CSRF tokens with an uncovered header

- Older clients/browsers or non-browser tools omit Fetch Metadata.
- Contexts like navigation, cross-origin embedding, CORS/fetch, and service workers populate metadata differently.
- Browsers outside the web or customized clients might not behave as assumed.
- Backends must define a **fallback when headers are absent**.

Fetch Metadata is a **defense-in-depth layer**; apply it according to threat model and specific routes.

## 19. HTTP safe methods and idempotency are not CSRF tokens

HTTP defines **safe methods** such as `GET`, `HEAD`, `OPTIONS`, and `TRACE`, meaning users do not request application state modifications. `PUT` and `DELETE` have **idempotent** semantics, yet are **unsafe**: a PUT/DELETE request still modifies data.

| Method | Safe per HTTP semantics? | Idempotent per HTTP semantics? | CSRF concern |
|---|---|---|---|
| `GET` | Yes | Yes | Never design GET endpoints intended to trigger side effects |
| `HEAD` | Yes | Yes | Metadata only; never mutate data |
| `OPTIONS` | Yes | Yes | Preflight should not run business writes |
| `POST` | No | Not by default | Needs state-changing request protection |
| `PUT` | No | Yes | Still requires CSRF protection with ambient credentials |
| `PATCH` | No | Not by default | Still requires origin/intent and permission checks |
| `DELETE` | No | Yes | Still an unsafe method |

### Poor design example

```http
GET /account/delete?confirm=true HTTP/1.1
Host: api.example.test
Cookie: sid=<session-cookie>

```

A GET endpoint that deletes an account **violates safe-method semantics** and is hazardous: images, links, prefetching, bots, or navigations can trigger GET. **Never rely on CORS or SameSite to "protect" such a flawed endpoint.**

### Idempotent does not mean safe

`DELETE /orders/42` may be idempotent in *intended effect*, yet still deletes the order the first time. If an attacker tricks the browser into sending it with credentials and the server lacks CSRF defense, idempotency **does not prevent the side effect**.

### HTTP method override

If a backend honors form POSTs carrying `_method=DELETE` or override headers like `X-HTTP-Method-Override`, evaluate CSRF protection by the **effective side-effecting method**, not just the initial wire HTTP method.

## 20. Why does "JSON-only" reduce some CSRF yet remain insufficient?

Standard HTML forms use encodings such as:

```http
Content-Type: application/x-www-form-urlencoded
```

or:

```http
Content-Type: multipart/form-data
```

An API that accepts only `application/json`, rejects other media types with `415 Unsupported Media Type`, and offers no fallback parser **can reduce exposure to simple HTML form POSTs**.

However:

- **Never treat Content-Type restrictions as the sole CSRF defense.**
- Requests can arrive from other browser contexts, endpoints configured for multiple body parsers, or method overrides.
- Some endpoints parse payloads despite mismatched Content-Types, opening vulnerabilities.
- APIs must still enforce **appropriate authorization and CSRF policy** whenever ambient credentials apply.
- Side-effecting `GET` requests remain dangerous even if other endpoints accept only JSON.

### Do not confuse "preflight slows attackers" with "a token proving intent"

When a backend requires a custom header `X-CSRF-Token` and **verifies the token value** properly, that is a CSRF defense. Requiring only a static custom header like `X-Requested-With: XMLHttpRequest` without verifying session-bound origin/value can offer some defensive value alongside tight CORS, yet **does not provide the same guarantee as properly bound tokens** across all architectures.

## 21. Login CSRF and logout CSRF must also be considered

CSRF is not solely "transferring money" or "deleting an account".

### Login CSRF

An attacker may trick a victim into logging into an **attacker-controlled account** on a site, after which the victim performs actions within that session. Even without entering the victim's password, consequences include mixed data, saving personal details into the attacker's account, or session confusion.

Therefore cookie-session login flows require evaluating:

- Origin checks and/or tokens in the login flow.
- Session fixation protections and session rotation after authentication.
- Cookie policies, rate limiting, and error disclosure.
- Ensuring post-login redirects point only to trusted URLs.

### Logout CSRF

Another site forcing the browser to hit a logout endpoint can sign the user out. Less severe than unauthorized transfers, yet still disruptive or useful as a step in chained attacks.

**Never design side-effecting `GET /logout` endpoints merely because "logout isn't sensitive".** Review framework CSRF defaults, HTTP methods, and UI flows; logout should usually be a properly protected state-changing operation.

### Do not protect login/logout with ACAO alone

Form navigation does not need to read the response to cause login/logout side effects. CORS "not sharing responses with attackers" **does not stop** the request itself.

## 22. A sound policy can pass CORS yet reject CSRF

Suppose the trusted frontend is `https://app.example.test` and API is `https://api.example.test`.

Valid preflight:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600

```

Actual request:

```http
POST /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
Content-Type: application/json
X-CSRF-Token: invalid-token

{"theme":"dark"}
```

Server returns:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"CSRF validation failed","status":403}
```

**Correct conclusion:** **CORS passed**, **the session may be valid**, yet **the CSRF check failed**, so the server performed no mutation. The `403` response is shared with the trusted frontend so it can report the failure.

### A sound policy can also reject CORS after the request reached the server

A non-preflighted cross-origin request can reach the backend from a disallowed origin; the backend must still **independently reject side effects via CSRF/auth policy**. Never rely on omitting ACAO from the response to determine whether writes ran.

## 23. A sound policy can pass CSRF yet deny authorization

Consider User A with a valid session and valid CSRF token:

```http
PUT /v1/orders/481 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<user-A-session>
X-CSRF-Token: <valid-token-for-A>
Content-Type: application/json

{"shippingAddress":"New address"}
```

Yet order `481` belongs to User B. The backend must return an appropriate permission error:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Access denied","status":403}
```

**Passing both CORS and CSRF does not grant User A permission to modify User B's resource.** That is object-level authorization, enforced at the API/database layer per contract.

### Three-check matrix

| CORS response access | CSRF check | Authn/Authz | Conceptual outcome |
|---|---|---|---|
| Pass | Pass | Pass | Business logic can run and JS reads response |
| Pass | Fail | Pass | Server rejects side effect, JS can read HTTP error |
| Pass | Pass | Fail | Server denies permission, JS can read HTTP error |
| Fail | Pass | Pass | Request may have run yet JS cannot read response |
| Fail | Fail | Pass | Server should reject side effect, JS cannot read response |
| Pass | N/A (read-only request) | Fail | Server returns 401/403 when auth fails |

The table assumes the actual request reached the server; if **preflight failed**, the browser never sends the actual request in that flow.

## 24. XSS changes the trust model

A trusted site suffering **Cross-Site Scripting (XSS)** lets an attacker execute JavaScript **directly inside the application's origin**. That script can:

- Send requests to the API with session cookies per browser policy.
- Read any CSRF tokens accessible to the legitimate frontend.
- Call endpoints allowed by CORS for that origin.
- Read responses containing data the app is authorized to access.
- Trigger side effects using the victim's privileges if the backend lacks extra safeguards.

Therefore **CSRF tokens do not block XSS**, and CORS allowlists cannot detect "malicious script running inside a trusted origin".

### Defense in depth

| Problem | Remediation direction |
|---|---|
| XSS from HTML injection | Context-aware output encoding/escaping, safe templating |
| DOM-based XSS | Avoid unsafe DOM sinks with untrusted input |
| External script sources | Proper CSP, supply-chain controls, Subresource Integrity where applicable |
| Session cookie theft via JS | `HttpOnly` helps, though it does not stop all authenticated actions |
| Token storage in localStorage | Assess accessibility to same-origin scripts |
| Excessive privileges | Least privilege, object-level authorization, step-up authentication for sensitive actions |

**Never promise that HttpOnly or CSRF tokens stop an attacker already running same-origin script.** That is a different threat model than cross-site CSRF.

## 25. CORS header exposure and error visibility

An API may want a trusted frontend to read:

- `ETag` to send `If-Match` for concurrent updates.
- `Retry-After` to handle `429`/`503`.
- `Location` after `201 Created`.
- `WWW-Authenticate` after `401` if the API uses a suitable HTTP authentication scheme.
- `X-Request-ID` for tracing support.

These response headers are **not automatically readable by JavaScript** on a CORS-filtered response. The server can emit:

```http
Access-Control-Expose-Headers: ETag, Retry-After, Location, X-Request-ID
```

### `Set-Cookie` remains unreadable via Fetch response headers

`Set-Cookie` is a **forbidden response-header name**, never exposed via `response.headers.get('Set-Cookie')` even if listed in ACEH. Browsers process cookies according to their own policy.

### Do not confuse ACAH with ACEH

| Header | Purpose |
|---|---|
| `Access-Control-Allow-Headers` | Permits **request header names** such as `X-CSRF-Token` during preflight |
| `Access-Control-Expose-Headers` | Lets JS read extra **response header names** such as `Retry-After` |

Exposing `X-CSRF-Token` on a response **does not prove a token valid**. Allowing `X-CSRF-Token` in preflight **does not replace backend verification**.

## 26. CORS, CSRF, and caching: a response can succeed at one layer and fail at another

Suppose an account response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":7,"balance":"example-only"}
```

Meaning:

1. **ACAO**: Browser may let script from `app.example.test` read the response if other CORS checks pass.
2. **ACAC**: Condition for credentialed CORS in `include` mode.
3. **Vary: Origin**: Helps HTTP caches pick the right variant when ACAO changes by request Origin.
4. **Cache-Control**: Restricts caching representations containing user data.
5. **Authentication/authorization**: Backend must still identify the user and return only authorized accounts.

### `Vary: Origin` does not isolate users

User A and User B share:

```http
Origin: https://app.example.test
```

If a CDN caches User A's JSON and serves it to B, `Vary: Origin` **does not prevent the leak**. Proper cache controls and identity isolation are required.

### `Access-Control-Max-Age` does not extend sessions

```http
Access-Control-Max-Age: 600
```

on preflight lets the browser cache CORS preflight permission briefly; it is **not session TTL, CSRF token TTL, authentication success, or 600-second PUT authorization**. The backend checks every actual request.

## 27. Redirects and origin hops: CORS does not guard secrets automatically

API example:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/orders
Content-Length: 0

```

Redirects can change the target origin. Fetch enforces rules for redirects, credentials, sensitive request headers, and CORS. **Never assume cookies scoped to `api.example.test` always forward to `api-v2.example.test`**, or that Authorization survives every cross-origin redirect.

### Post-login redirects

An endpoint redirecting to an arbitrary `returnUrl` can introduce an **open redirect**. If a frontend/site passes credentials or CSRF-related tokens through URLs, an unchecked redirect can leak data. Restrict redirect targets and never put tokens in query strings.

### `307`/`308` and side effects

`307`/`308` preserve the HTTP method when clients follow redirects, so POST/PUT with bodies can be resent to the new destination per client rules. Never assume redirecting verifies CSRF/auth at the target.

### API versions and gateways

A gateway can emit `401`, `403`, `429`, `502`, or `504` before reaching controllers. If trusted frontends must inspect statuses, the gateway must emit proper CORS headers too. Yet gateways **must not expose error payloads leaking internal details to untrusted origins**.

## 28. HTTP/1.1, HTTP/2, and HTTP/3 do not alter the three boundaries

An HTTP/1.1 request:

```http
POST /api/account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
X-CSRF-Token: <csrf-token>
Content-Type: application/json

{"theme":"dark"}
```

In HTTP/2/HTTP/3, request fields can be shown logically:

```text
:method: POST
:scheme: https
:authority: api.example.test
:path: /api/account/settings
origin: https://app.example.test
cookie: sid=<session-cookie>
x-csrf-token: <csrf-token>
content-type: application/json
```

This is a **logical representation, not a raw frame dump**. HTTP field names are case-insensitive; HTTP/2/3 transmits them lowercase. **SOP/CORS, CSRF threat models, cookie policies, and authentication/authorization are never bypassed** across protocol upgrades.

### Transport errors differ from HTTP statuses and CORS errors

DNS failures, TLS handshake failures, TCP resets, QUIC stream failures, CSP `connect-src`, mixed content, or request aborts can make browser Fetch **reject with no Response**. Never label every rejection `401`, `403`, or "server blocked CSRF"; inspect logs and Network.

## 29. Does a BFF/same-origin proxy eliminate CSRF?

A frontend may call APIs via a **Backend-for-Frontend (BFF)**:

```text
Browser: https://app.example.test
    GET/POST https://app.example.test/api/...
                 |
                 v
        Same-origin BFF server
                 |
                 v
        https://internal-api.example.test
```

The browser sees the hop to `/api` as **same-origin**; CORS is unnecessary on the browser→BFF hop purely for response reading. The BFF calls internal APIs with a server-side HTTP client unaffected by browser CORS.

**However, if the BFF authenticates the browser via session cookies**, external websites can still attempt triggering state-changing requests against the BFF. **CSRF protection remains necessary per threat model**, alongside authentication/authorization and cookie policy.

### Benefits and responsibilities

BFF benefit | Still must control |
|---|---|
Reduces credentialed cross-origin Fetch complexity | CSRF on cookie-authenticated BFF |
Keeps OAuth/access tokens server-side when so designed | BFF session security and token storage |
Centralizes HTTP caching/headers/logging | Preventing shared caches from mixing user data |
Can reduce direct browser API exposure | Authn/authz between BFF and backend |

Do not confuse **eliminating CORS** with "eliminating CSRF". The two address distinct boundaries.

## 30. Spring Security 6: CORS and CSRF in a session-cookie application

An illustrative Spring Security configuration for **Spring Security 6 / matching Spring Boot**:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SessionApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .cors(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository())
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "Authorization", "If-Match"
        ));
        cors.setExposedHeaders(List.of("ETag", "X-Request-ID"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

### What does this configuration express?

| Configuration line | Scope |
|---|---|
| `http.cors(...)` | Integrates CORS into the security filter chain |
| `setAllowedOrigins(...)` | Only origins granted response access via CORS |
| `setAllowCredentials(true)` | Allows credentialed CORS responses |
| `setAllowedMethods/Headers` | Permitted method/header names in preflight |
| `csrfTokenRepository(new HttpSessionCsrfTokenRepository())` | Stores CSRF tokens tied to server-side HTTP sessions |
| `authorizeHttpRequests(...)` | Route-level authentication/authorization |
| `formLogin(...)` | Sample Spring Security form login; does not create a JSON login API automatically |

**This is a pedagogical sample, not a copy-paste template for a complete SPA/login system.** Routes outside `/api/**`, especially `/login`, need appropriate CORS/CSRF/login flows for cross-origin SPAs; a BFF or same-origin login may simplify this. Spring Security 6 also has **deferred CSRF token** behavior, token rotation, and BREACH protection that must be verified in your real architecture.

### Never disable CSRF just to clear a `403`

A common mistake: enable Spring Security on a session-cookie app, frontend POST lacks a CSRF token, server returns `403`, and the developer **disables CSRF completely**. That removes a critical protection layer.

Instead:

1. Determine where the client obtains the token.
2. Verify the exact header or form field name the server expects.
3. Permit the CSRF request header name in **preflight CORS policy** when cross-origin.
4. Send the token value on **actual unsafe requests**.
5. Verify token rotation on login/logout and session renewal.
6. Ensure CSRF verification executes **before side effects**.

## 31. Spring: token bootstrap endpoint for trusted frontends

With Spring Security, a CSRF token can be issued via an explicit endpoint instead of having JS read an API host-only cookie:

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/api/csrf")
    public ResponseEntity<Map<String, String>> csrf(CsrfToken token) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken()
            ));
    }
}
```

Frontend on an **allowed origin**, using the appropriate credentials mode:

```js
async function getCsrfToken() {
  const response = await fetch('https://api.example.test/api/csrf', {
    credentials: 'include',
    headers: { Accept: 'application/json' }
  });
  if (!response.ok) throw new Error('CSRF bootstrap HTTP ' + response.status);
  return response.json();
}

async function changeTheme(theme) {
  const csrf = await getCsrfToken();
  const response = await fetch('https://api.example.test/api/account/settings', {
    method: 'PUT',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ theme })
  });
  return response;
}
```

### Important notes

- This is **an illustrative contract**; the frontend should refresh tokens per application policy, especially after login/logout or CSRF token rotation.
- With `include` mode, the API needs matching exact ACAO/ACAC on the **bootstrap response, preflight, and actual response**.
- `/api/csrf` returns the token in the **JSON body**; there is no need to expose an extra response header solely to read the body.
- **`Cache-Control: no-store`** avoids storing the token in HTTP caches; it does not replace other defense layers.
- A public `/api/csrf` in this example may create/maintain anonymous sessions and must be designed against abuse; never let untrusted origins read tokens.
- Verify **session fixation, deferred CSRF loading, token lifecycle**, and how UI/form login behaves in your specific Spring version.
- If not using session-cookie security, **do not copy this pattern as a mandatory default for pure bearer APIs**.

### Why not just read the `XSRF-TOKEN` cookie?

`document.cookie` at `https://app.example.test` cannot automatically read a **host-only cookie belonging to `api.example.test`**. `CookieCsrfTokenRepository.withHttpOnlyFalse()` serves certain SPA patterns, yet cross-origin frontends on another host still face **cookie scope**, and Spring Security may need an explicit request handler for tokens sent in headers. Flipping `HttpOnly=false` alone does not finish the setup.

## 32. Spring Security and stateless bearer APIs: separate evaluation

A service may strictly accept:

```http
Authorization: Bearer <access-token>
```

explicitly attached by the client, while **rejecting session cookies and ambient HTTP auth credentials** on state-changing endpoints. In a genuinely stateless architecture like that, developers can **evaluate** omitting synchronizer CSRF tokens on those routes while preserving:

- Token signature/issuer/audience/expiry validation.
- Scope/role/object-level authorization.
- HTTPS/TLS and token storage protections.
- Exact CORS policy matching the trust model.
- Rate limiting, input validation, auditing, and idempotency.

**Never disable CSRF globally just because some endpoints use JWT.** An application may still rely on cookie sessions for login, refresh tokens, admin panels, or a BFF; **any route accepting ambient credentials still requires CSRF evaluation/protection**.

### Multiple filter chains in Spring Security

In systems combining a session UI and a stateless API, define separate security filter chains with `securityMatcher`, each carrying its own auth/CSRF/CORS policy. Verify chain ordering and path matchers so no route is left unprotected.

### Do not equate stateless with "cookie-free"

A "stateless JWT" stored inside an automatically sent cookie still behaves as an ambient credential; **CSRF risk remains intact** even when the server keeps no session table in a database.

## 33. Spring MVC `@CrossOrigin` does not replace `@PreAuthorize`

A controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    @CrossOrigin(origins = "https://app.example.test")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    @GetMapping("/api/orders/{id}")
    public ResponseEntity<String> readOrder(@PathVariable long id) {
        // Example illustrates annotations only; production must
        // verify the user has rights to the specific order id.
        return ResponseEntity.ok("{\"id\":" + id + "}");
    }
}
```

**`@CrossOrigin` configures CORS only**, whereas `@PreAuthorize` declares authorization when Spring method security is enabled. **Even `hasAuthority('SCOPE_orders.read')` does not guarantee object-level authorization**; the backend must verify which tenant/user owns the order.

Never copy a controller returning arbitrary IDs into production without real ownership checks, authentication, and input validation.

## 34. JavaScript Fetch: distinguishing HTTP statuses from no readable Response

A client should handle three outcomes:

1. **Readable HTTP response**: `status` can be 200, 201, 401, 403, 409, 429, or 500; CORS permitted sharing if cross-origin.
2. **No readable Response due to CORS/network/security policy**: Fetch Promise rejects, making `response.status` unavailable.
3. **Response has status/body yet application data fails**: error JSON or business error, handled per API contract.

Example:

```js
async function apiJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      credentials: 'include',
      ...options,
      headers: {
        Accept: 'application/json',
        ...options.headers
      }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      note: 'CORS, DNS/TLS, CSP, mixed content, abort, or network errors can cause this'
    };
  }

  const metadata = {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    requestId: response.headers.get('X-Request-ID')
  };

  if (response.status === 204) {
    return { kind: 'no_content', metadata };
  }
  if (response.status === 401) {
    return { kind: 'authentication_required', metadata };
  }
  if (response.status === 403) {
    return {
      kind: 'forbidden',
      metadata,
      note: 'May be authorization/CSRF/business policy; check contract or logs'
    };
  }
  if (!response.ok) {
    return { kind: 'http_error', metadata };
  }
  if (!(metadata.contentType || '').includes('application/json')) {
    return { kind: 'unexpected_content_type', metadata };
  }

  try {
    return { kind: 'success', metadata, data: await response.json() };
  } catch {
    return { kind: 'invalid_json_response', metadata };
  }
}
```

**This code cannot determine "whether 403 came from CSRF or permissions" from the number 403 alone**; an error contract, server logs, or safe API details are needed. `X-Request-ID` must be listed in `Access-Control-Expose-Headers` for cross-origin frontends to read it.

### Never retry writes on Fetch rejection without verifying outcome

If a frontend sends `POST /orders`, the backend writes the order, yet a gateway lacks ACAO on the response, Fetch rejects. **Blindly retrying can create duplicate orders.** For critical side effects, use idempotency keys, status-lookup endpoints, and explicit retry contracts.

## 35. `curl`: HTTP testing tool that cannot replace browser CORS

`example.test` URLs are **illustrative**, representing no live service. Substitute only authorized test endpoints; never pass live sessions/tokens in shell commands that remain in shell history.

### A — Check CORS preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type, x-csrf-token' \
  https://api.example.test/api/account/settings
```

Expected CORS policy outcome for an authorized frontend:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Do not attach `Cookie` to OPTIONS just to simulate credentialed browser preflight; normal preflights omit credentials.

### B — Test a missing-CSRF-token request in an isolated environment

```bash
curl -i -X PUT \
  -H 'Origin: https://app.example.test' \
  -H 'Content-Type: application/json' \
  -H 'Cookie: sid=TEST_SESSION_ONLY' \
  --data '{"theme":"dark"}' \
  https://api.example.test/api/account/settings
```

With a valid test session and required CSRF protection, the server **must reject the side effect**. Status may be `403` or follow your error contract. **Avoid testing missing tokens against real data; sample tokens and routes here are invalid for production.**

### C — Test a disallowed source Origin

```bash
curl -i \
  -H 'Origin: https://untrusted.example.org' \
  https://api.example.test/api/account/me
```

The server must not grant credentialed ACAO permission to untrusted origins. Yet **curl can still display any returned HTTP body** even without ACAO, because curl **does not enforce browser CORS filtering**.

### D — Test authentication without credentials

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/api/account/me
```

If the route requires a session and receives no credentials, expect `401` or a login redirect per contract. `Origin` **does not prove the user is authenticated**.

### E — Test error response headers

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/api/rate-limited
```

If `Retry-After` is present, curl prints it, whereas browser Fetch exposes that header only when the CORS response passes and `Access-Control-Expose-Headers: Retry-After` is set appropriately.

## 36. Java `HttpClient` is not governed by browser SOP/CORS

Java 11+ ships an HTTP client for backends or test tooling:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsHttpDiagnostic {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/account/me"))
            .header("Origin", "https://app.example.test")
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("ACAO: " +
            response.headers()
                .firstValue("Access-Control-Allow-Origin")
                .orElse("(missing)"));
        System.out.println("ACAC: " +
            response.headers()
                .firstValue("Access-Control-Allow-Credentials")
                .orElse("(missing)"));
    }
}
```

The snippet **sends no session cookie**, so the server may return `401`; that is not a CORS error. Java HttpClient can read response headers and bodies that cross-origin browser scripts cannot access when ACAO is absent.

### Not a vulnerability because a Java client lacks CORS

CORS/SOP are browser-enforced rules, **not an API firewall**. Backends must still guard private resource access via TLS, authentication, authorization, validation, and network controls.

## 37. DevTools: debug layer by layer instead of opening all of CORS

When an API is called from a browser, open **Network**, **Console**, and **Application/Storage → Cookies**, and inspect:

| Step | Information to inspect | Corresponding issue |
|---|---|---|
| 1 | `window.location.origin` and request URL | Cross-origin/same-site confusion |
| 2 | Fetch `credentials` mode | Cookies omitted due to default same-origin |
| 3 | Cookie Domain/Path/Secure/SameSite/expiry | Cookie ineligible or blocked |
| 4 | Request Origin | CORS/CSRF source origin |
| 5 | Was there an OPTIONS preflight? | Non-safelisted method/header names |
| 6 | OPTIONS request ACRM/ACRH | Intended method/header names |
| 7 | Preflight response ACAO/ACAC/ACAM/ACAH | Mismatched CORS policy |
| 8 | Actual request `Cookie`/`Authorization` | Were auth credentials sent? |
| 9 | Actual request `X-CSRF-Token` | Was token sent under expected name? |
| 10 | Actual response HTTP status | 401/403/409/412/5xx |
| 11 | Actual response ACAO/ACAC | Can JS read the response? |
| 12 | `Set-Cookie` and blocked reasons | Was the cookie stored? |
| 13 | `Vary: Origin`/Cache-Control | Did CDN/cache return the wrong variant? |
| 14 | Gateway/security filter logs | Which layer returned 403/401/502? |
| 15 | CSP, TLS, mixed content, redirects | Other transport/browser policy failures |

### Case A — CORS error yet order created

Check whether the actual request ran and the backend executed the side effect. **Fix actual response CORS for the trusted origin**, and implement idempotency; do not merely raise Max-Age or retry blindly.

### Case B — OPTIONS 401 before POST

Preflight normally carries no cookie. Fix CORS ordering before the auth filter; **never remove authentication from actual POST**.

### Case C — POST returns 403 after OPTIONS 204

Preflight likely passed; **`403` can come from missing/wrong CSRF token or authorization**. Check which filter fired and your error contract instead of assuming "CORS blocked it".

### Case D — GET account returns 401 with valid CORS

Authentication failed. Check credentials mode, cookie scope, session expiration, and auth mechanism; **never switch ACAO to `*`**.

### Case E — Cookie was sent yet response cannot be read

Verify exact-origin ACAO and ACAC `true` for `credentials: 'include'`. Cookie presence does not prove CORS checks passed.

### Case F — `Set-Cookie` appears in Network yet JS reads `null`

Expected behavior: `Set-Cookie` is a forbidden response-header name in Fetch. Inspect cookie storage/blocked reasons rather than adding ACEH.

### Case G — Another user's data appears

Do not dismiss this as a "normal CORS mismatch". Check **object-level authorization, cache leaks, session mix-ups**; far more severe than unexposed headers.

### Case H — Works via localhost proxy, fails in production

Dev proxies can make frontend/API appear same-origin during development. Production deployments across origins require proper ACAO/ACAC/CORS policy, cookie scoping, and CSRF token bootstrap.

## 38. 32-scenario diagnostic table

| # | Observation | Layer to check first |
|---|---|---|
| 1 | Cross-origin Fetch GET blocked from reading JSON | ACAO/ACAC/CORS check |
| 2 | GET account returns 401 yet JS reads response | Authentication/session |
| 3 | PUT returns 403 after preflight passes | CSRF/authorization/business policy |
| 4 | PUT preflight OPTIONS returns 401 | CORS filter ordering |
| 5 | Browser sends Cookie, API still 401 | Session validity/cookie matching |
| 6 | Cookie missing under default Fetch | `credentials: 'same-origin'` vs target origin |
| 7 | Same-site subdomain still triggers CORS | Different origins |
| 8 | Cross-site POST form causes side effect | CSRF protection |
| 9 | External site cannot read response yet backend writes data | CORS vs CSRF scope |
| 10 | Wildcard ACAO with credentials include | Invalid CORS configuration |
| 11 | Partner has CORS permission yet cannot edit order | Authorization |
| 12 | User A reads User B's order | Object-level authorization |
| 13 | JWT inside HttpOnly cookie still has CSRF concern | Ambient credential |
| 14 | JS-attached Bearer in Authorization, no cookies | Separate CSRF threat model |
| 15 | Authorization preflight passes yet token is invalid | Authentication |
| 16 | Missing CSRF token value while ACAH allows X-CSRF-TOKEN | CSRF validation |
| 17 | CSRF token GET cached publicly | Token confidentiality/cache policy |
| 18 | Token in API host-only cookie unreadable by sibling app | Cookie scope/token bootstrap |
| 19 | `Origin: null` allowed alongside ACAC true | CORS/CSRF allowlist risk |
| 20 | Same-site user-content subdomain makes unsafe request | Origin trust/CSRF policy |
| 21 | GET route deletes account | HTTP safe-method semantics |
| 22 | DELETE is idempotent yet causes side effect | CSRF still relevant |
| 23 | App sends `Content-Type: application/json` yet server still accepts forms | Media type enforcement/CSRF |
| 24 | Login form attaches attacker's session | Login CSRF/session fixation |
| 25 | GET logout logs user out | Unsafe action/CSRF |
| 26 | DevTools shows 502, Fetch rejects | Gateway CORS and transport |
| 27 | CDN serves another user's profile | Cache isolation/auth |
| 28 | XSS in same trusted origin script | XSS mitigation |
| 29 | Curl reads response without ACAO | CORS is browser-enforced only |
| 30 | HTTP/2 request field names lowercase | HTTP field semantics, not CORS failure |
| 31 | POST creates order then Fetch rejects | Idempotency/outcome before retry |
| 32 | `Sec-Fetch-Site: same-site` from untrusted sibling | Fetch Metadata policy must evaluate trust |

## 39. Common misconceptions

| False claim | Accurate understanding |
|---|---|
| "CORS is user authentication." | CORS governs browser cross-origin response access; authentication happens on the server. |
| "If ACAO matches, the user is authorized." | Authorization still checks user/resource rights. |
| "CORS blocks all cross-origin HTTP requests." | Many requests are sent without preflight; reading responses is separate. |
| "Missing ACAO means the backend never received the request." | Side effects may already have run. |
| "CSRF requires attackers to read the response." | CSRF typically only needs to trigger a state-changing request. |
| "Having a valid session cookie removes the need for a CSRF token." | Automatically attached cookies are the very source of CSRF risk. |
| "A CSRF token replaces authorization." | A token does not grant User A access to User B's resource. |
| "Authn and authz are the same." | Authn verifies identity; authz verifies permissions. |
| "Every 403 is a CORS error." | It can be CSRF, authorization, or another policy. |
| "401 is a CORS error." | 401 is an HTTP authentication status when the response is readable. |
| "Passing preflight proves the bearer token is valid." | OPTIONS asks only about method/header-name policy. |
| "Preflight carries the CSRF token value." | ACRH lists header names only. |
| "Allowing X-CSRF-TOKEN in ACAH suffices against CSRF." | The actual token value must be validated by the backend. |
| "Side-effecting GET is safe because of CORS." | GET must stay safe; never delete data over GET. |
| "Idempotent DELETE needs no CSRF protection." | DELETE is still an unsafe, side-effecting method. |
| "POST JSON is always immune to CSRF." | Check accepted media types, ambient credentials, and other policies. |
| "No JWT API ever needs CSRF defense." | Automatically sent JWT cookies still raise CSRF concerns. |
| "App-attached bearer token means credentials include." | Explicit Authorization and browser credentials mode are separate concepts. |
| "Same-site means same-origin." | Two subdomains can be same-site yet cross-origin. |
| "SameSite=Strict/Lax protects against all sibling subdomains." | Same site does not guarantee shared trust; origin-level security is needed. |
| "HttpOnly stops browsers from sending cookies." | HttpOnly stops JS from reading cookies, not browsers from sending them. |
| "SameSite=None guarantees third-party cookies always travel." | Browser privacy and partitioning policies still apply. |
| "Cookies are partitioned by port like SOP." | Cookie scope does not use port like origins. |
| "Setting credentials include creates cookies." | The browser considers existing cookies; it does not mint them. |
| "ACAO `*` + ACAC true works when sending cookies." | Invalid under Fetch credentials mode `include`. |
| "ACAC true proves a user is logged in." | ACAC is solely a CORS response sharing permission. |
| "Reflecting any Origin is fine if sessions are checked." | Open CORS reflection leaks credentialed responses to untrusted origins. |
| "Clients cannot spoof Origin." | Non-browser clients can send any Origin; never treat it as a credential. |
| "`Origin: null` is trusted by default." | Opaque origins serialize as null; define explicit policy. |
| "Putting CSRF tokens in URLs is convenient and fine." | Leaks easily via history/Referer/logs. |
| "Matching cookie and header values in double-submit is always enough." | Naive tokens face cookie injection; use signed/session-bound designs as needed. |
| "Sibling apps can read an API's host-only cookie in JS." | `document.cookie` follows cookie host/domain scope, not CORS headers. |
| "Disabling CSRF globally in Spring Security cleanly fixes 403s." | Opens side-effect vulnerabilities; fix token flow/filter configuration instead. |
| "Enabling CSRF removes the need for authentication." | CSRF does not prove who the user is. |
| "CORS letting a partner read data means the partner can write." | Endpoints still need distinct authorization and CSRF policies. |
| "CSRF tokens prevent XSS." | Script running inside a trusted origin can read app-visible tokens. |
| "HttpOnly blocks all XSS actions." | XSS can issue requests using cookies right inside the browser. |
| "Vary: Origin separates User A and User B." | Origin is not identity; use cache controls and auth. |
| "Access-Control-Max-Age extends auth sessions." | It caches preflight permission, never extending sessions. |
| "A blocked cookie proves CORS is broken." | Could stem from SameSite/Secure/expiry/third-party blocking. |
| "Passing CORS means the request succeeded." | Server may still return 401/403/409/412/429/5xx. |
| "Curl or Java reading a response proves browsers can too." | Non-browser clients do not enforce browser SOP/CORS. |
| "Fetch rejecting proves POST never ran." | Server may have run side effects before response filtering. |
| "HTTP/3 removes CSRF/CORS." | HTTP version/framing leaves security semantics unchanged. |

## 40. Scenario exercises with answers

**Scenario 1 — Two scopes.** An external site successfully submits a form POST yet cannot read the response. Is that CORS succeeding or CSRF failing?

**Answer:** The browser may **block sharing the response under SOP/CORS**, while the POST reached the backend. If the backend executed the action without sufficient CSRF defense, that can be a **CSRF vulnerability**. Verify side effects on the server.

**Scenario 2 — ACAO and auth.** An API returns `Access-Control-Allow-Origin: https://app.example.test`. Can a user with no session read private data?

**Answer:** **Not permitted if backend auth works properly.** ACAO does not replace session/token verification.

**Scenario 3 — CSRF token and rights.** User A has a valid session and valid CSRF token, and calls PUT to edit User B's order. Permitted?

**Answer:** **No** if A lacks rights. The backend must check **object-level authorization**.

**Scenario 4 — Valid auth, wrong CSRF.** A POST has a valid session cookie yet omits the CSRF token; is HTTP 403 a CORS failure?

**Answer:** **Not necessarily**; the server may be actively rejecting CSRF. If the actual response includes matching ACAO/ACAC, JavaScript can read status 403.

**Scenario 5 — Preflight 204.** OPTIONS returns 204 with valid ACAO/ACAM/ACAH. Does that prove the user may create orders?

**Answer:** **No**. Auth, CSRF, authorization, and validation run on the actual POST.

**Scenario 6 — Token in ACRH.** Preflight contains `Access-Control-Request-Headers: x-csrf-token`. Did the server receive the CSRF token value?

**Answer:** **Not yet.** Preflight only names the header; the actual request carries the value.

**Scenario 7 — OPTIONS without cookie.** Preflight lacks session cookies and an auth filter returns 401. How do you fix it?

**Answer:** Configure CORS handling before/separately from actual-request auth; never remove authentication/CSRF from the API.

**Scenario 8 — Form POST.** An external page uses an HTML form submitting `application/x-www-form-urlencoded`. Will the browser always preflight?

**Answer:** **No**. Form submissions normally skip CORS preflight; the backend still needs CSRF protection.

**Scenario 9 — JSON-only.** An API accepts only JSON and returns 415 for form bodies. Can you delete all CSRF defenses?

**Answer:** **Do not assume so.** Verify strict content-type enforcement, other routes, ambient credentials, and all real request paths.

**Scenario 10 — GET deletes data.** `GET /delete-account` triggers a side effect. Does CORS keep it safe enough?

**Answer:** **No**. It violates safe-method semantics; move it to an unsafe method and protect with CSRF/auth/authorization.

**Scenario 11 — Idempotent DELETE.** Does DELETE need CSRF protection when using session cookies?

**Answer:** **Yes per threat model**; idempotent does not mean safe.

**Scenario 12 — HttpOnly cookie.** A cookie is `HttpOnly` so JS cannot read it. Does that stop CSRF?

**Answer:** **No**. The browser can still automatically attach the cookie on matching requests.

**Scenario 13 — Same-site cross-origin.** `app.example.test` calls `api.example.test`, and Lax cookies can travel. Is CORS required?

**Answer:** **Yes**, because origins differ; cookie SameSite and SOP/CORS use different boundaries.

**Scenario 14 — Untrusted sibling.** `user-content.example.test` hosts user-uploaded content. Should it be trusted simply for being SameSite?

**Answer:** **No**. Origin trust/ownership and CSRF policy require greater precision than site relation.

**Scenario 15 — Explicit Bearer.** An API accepts only Bearer in Authorization, never cookies. Is CSRF exposure identical to session cookies?

**Answer:** **Not quite.** An attacker who lacks the token cannot force browsers to attach it automatically. Still assess authz, token validation, XSS, and confirm no ambient credential paths exist.

**Scenario 16 — JWT in cookie.** A JWT is sent automatically by browsers via `Cookie`. Could CSRF still apply?

**Answer:** **Yes**. A stateless token format does not remove ambient credential behavior.

**Scenario 17 — Authorization preflight passes.** ACAH allows `Authorization`, yet the bearer token expired. Should the server serve the resource?

**Answer:** **No**. The backend returns an appropriate authentication error.

**Scenario 18 — Wildcard ACAO.** Fetch `credentials: 'include'` receives ACAO `*` + ACAC true. Can JS read the response?

**Answer:** **No**. Wildcard CORS ACAO is invalid under `include` mode.

**Scenario 19 — Cookie blocked.** Browser uses `credentials: 'include'` yet sends no Cookie due to SameSite. Does ACAO `*` become valid?

**Answer:** **No**. The CORS check evaluates credentials mode `include`.

**Scenario 20 — Set-Cookie.** Server exposes Set-Cookie in ACEH. Can JS read the session ID with `headers.get('Set-Cookie')`?

**Answer:** **No**. Set-Cookie is a forbidden response-header name.

**Scenario 21 — Host-only XSRF cookie.** API on `api.example.test` sets a host-only `XSRF-TOKEN` cookie; SPA on `app.example.test` calls `document.cookie`. Can it read it?

**Answer:** **Not automatically.** Cookie host scope prevents a sibling app from reading the API's host-only cookie. Design a proper token bootstrap.

**Scenario 22 — Signed double submit.** Why isn't comparing CSRF cookie and header equality always enough?

**Answer:** A naive variant can suffer cookie injection. Signed/session-bound tokens improve security depending on threat model.

**Scenario 23 — Origin null.** An API permits `Origin: null` alongside ACAC true for all logged-in users. Risky?

**Answer:** **Yes**. Distinct opaque origins all serialize to null; do not trust it by default.

**Scenario 24 — Spoofed Origin.** A Java client sends `Origin: https://app.example.test`. Can the server treat Origin as user proof?

**Answer:** **No**. Non-browser clients can set fields arbitrarily; authentication is required.

**Scenario 25 — Fetch Metadata.** A request has `Sec-Fetch-Site: same-site`. Does that prove the source origin is trusted?

**Answer:** **No**; a sibling origin may be controlled by untrusted parties.

**Scenario 26 — XSS.** An attacker executes script directly on the trusted app origin and steals app-readable CSRF tokens. Can CORS/CSRF block it completely?

**Answer:** **No**. That is an XSS threat model; prevent XSS and restrict privileges.

**Scenario 27 — GET logout.** A site uses `GET /logout` to mutate sessions. Should we do this?

**Answer:** **Avoid it**; logout is state-changing and needs appropriate method and CSRF protection.

**Scenario 28 — Login CSRF.** A victim is logged into an attacker's account and then saves personal data there. Is this a CSRF concern?

**Answer:** **Yes**, this is a login CSRF / session confusion risk.

**Scenario 29 — 401 vs 403.** How does an invalid session differ from an unauthorized user?

**Answer:** Authentication failures typically map to `401` or login flows; authorization denials typically map to `403`. Contracts/frameworks determine specifics.

**Scenario 30 — 412.** PUT with If-Match gets 412. Invalid CSRF token?

**Answer:** **No**. `412 Precondition Failed` normally reflects an HTTP precondition mismatch such as ETag.

**Scenario 31 — Vary Origin.** User A and B share an origin; CDN delivers A's response to B despite `Vary: Origin`. Why?

**Answer:** `Vary: Origin` does not distinguish user identities. Cache privacy and authorization are required.

**Scenario 32 — Access-Control-Max-Age.** Server returns Max-Age 600. User loses PUT permissions after one minute. Must the backend still deny?

**Answer:** **Yes**. Preflight cache holds no user permissions; authz runs on every actual request.

**Scenario 33 — Gateway.** Controller sets ACAO, yet gateway emits 502 lacking ACAO. JS sees only a Fetch rejection. Which layer should you inspect?

**Answer:** **Gateway/error-response path**, Network, and logs; never assume the controller ran.

**Scenario 34 — Curl.** Curl reads a profile response with a spoofed Origin while browser CORS blocks it. Does this prove a CORS vulnerability?

**Answer:** **Not on its own.** Curl does not enforce SOP/CORS like browsers; servers must rely on auth to protect data.

**Scenario 35 — POST and retry.** POST created an order yet the browser could not read the response due to wrong ACAO. Retry immediately?

**Answer:** **No**. Check outcome/idempotency keys first to avoid duplicate side effects.

**Scenario 36 — API via BFF.** Browser calls a same-origin BFF using session cookies. Is CSRF risk gone?

**Answer:** **No**. The browser hop might not require CORS, yet cookie-based CSRF risks still require evaluation.

**Scenario 37 — HTTP/3.** An API upgrades from HTTP/1.1 to HTTP/3. Does that alter ACAO rules or server CSRF token verification?

**Answer:** **No**. Transport/framing changes, while security semantics remain essential.

## 41. Comprehensive lab: three independent checks

**Execute only in test environments you own or are authorized to use.** Lab endpoints must be mock/staging only, never issuing real transfers, permission changes, deletions, or mutating live resources.

### Preparing the model

```text
Trusted frontend:  https://app.example.test
Untrusted origin:  https://untrusted.example.org
Mock API:          https://api.example.test

GET  /api/public/ping          → 200 JSON without auth
GET  /api/account/me           → Session cookie, returns 200/401
PUT  /api/account/preferences  → Session + CSRF token + authorization
GET  /api/csrf                 → Returns CSRF token tied to session/context
```

Every endpoint needs clean mock logic, logs, and zero real user records or secrets.

### Round A — CORS response visibility

From **trusted frontend**:

```js
const response = await fetch('https://api.example.test/api/public/ping', {
  credentials: 'omit'
});
console.log(response.status, await response.json());
```

The server emits ACAO for the trusted frontend or `*` if truly public. From an **untrusted origin**, observe behavior per configured policy. If no ACAO covers untrusted, JS **cannot read** the CORS response.

**Learning goal:** CORS controls **browser response access**, not whether the backend resource is public or whether the user is authorized.

### Round B — Authentication/authorization

From the trusted frontend, compare:

1. `GET /api/account/me` **without a session**.
2. Request with a **valid session**.
3. Request with **User A's session** for a mock order owned by User B.

Expected conceptual results:

| Request | How server should handle |
|---|---|
| No session | Authentication failure or login flow |
| Valid session matching user | Can return authenticated user data |
| User A accesses resource B | Authorization denial or appropriate resource hiding |

**Learning goal:** ACAO/ACAC can be identical across all three responses, while HTTP status/body differ due to authn/authz.

### Round C — CSRF protection

With a valid test session, send `PUT` to the mock endpoint:

```js
const url = 'https://api.example.test/api/account/preferences';

// 1) Missing CSRF token: expect server rejection.
const withoutToken = await fetch(url, {
  method: 'PUT',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ theme: 'dark' })
});
console.log('Without token:', withoutToken.status);

// 2) Valid CSRF token matching the mock backend contract.
const bootstrap = await fetch('https://api.example.test/api/csrf', {
  credentials: 'include'
});
if (!bootstrap.ok) throw new Error('CSRF bootstrap failed');
const csrf = await bootstrap.json();
const withToken = await fetch(url, {
  method: 'PUT',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ theme: 'dark' })
});
console.log('With token:', withToken.status);
```

**Learning goal:** The browser may preflight both PUTs, yet **the server executes side effects only when CSRF check, authentication, authorization, and validation all pass**. CORS permission never replaces token verification.

### Reading outcomes from the matrix

| Observation | Accurate assessment |
|---|---|
| Fetch rejects, no Response | Check CORS/network/transport/CSP; do not guess 403 |
| Readable 401 response | Auth/session failure; CORS may still be valid |
| Readable 403 when missing CSRF token | CSRF check likely blocked it |
| Readable 403 with valid token yet wrong rights | Authorization denial |
| 200 response yet unreadable by JS | CORS visibility may be wrong; **backend likely ran** |
| OPTIONS 204 followed by PUT 403 | Preflight pass does not authorize business execution |

**Never build real attack pages or send cross-site probes to unauthorized services.** Use mock/staging setups strictly to verify these behaviors.

## 42. Design and implementation checklist

1. **Identify source origin** accurately by scheme, hostname, effective port.
2. **Distinguish same-origin from same-site**; sharing a registrable domain does not imply shared trust.
3. **Classify endpoints**: public read, private read, state-changing, login, logout, CSRF bootstrap.
4. **Define CORS allowlist** strictly by trusted origins; never reflect arbitrary `Origin` with ACAC true.
5. **Never pair ACAO `*` with Fetch credentials mode `include`**.
6. **With `include`, ensure ACAO matches exact origin and ACAC is `true`** when permitted.
7. **Set preflight ACAM/ACAH accurately** for intended methods/header names, especially Authorization/custom CSRF headers.
8. **Never treat preflight as authentication or CSRF token verification**.
9. **Remember preflight OPTIONS normally carries no credentials**.
10. **Check Fetch credentials mode**: omit, same-origin, include.
11. **Inspect cookie Domain/Path/Secure/HttpOnly/SameSite/expiry/partitioning**.
12. **Do not expect `Set-Cookie` to be readable from Fetch Response.headers**.
13. **Do not assume HttpOnly cookies stop CSRF**, since browsers still attach them.
14. **Do not rely on SameSite as the sole CSRF defense** when the threat model demands more.
15. **Never treat same-site sibling subdomains as trusted by default**.
16. **Inventory all ambient credentials** the backend accepts: cookies, HTTP auth, TLS client certs, or others.
17. **Distinguish JWT in cookies from explicitly JS-attached Bearer tokens**.
18. **Never base CSRF policy solely on the name "JWT"**.
19. **Use CSRF tokens with high entropy and proper binding** in session-based models.
20. **Verify CSRF tokens on actual unsafe requests before executing side effects**.
21. **Keep CSRF tokens out of URLs, logs, and shared caches**.
22. **Prefer signed/session-bound double-submit** over naive equality checks when using that pattern.
23. **Design clear token bootstrap** for cross-origin SPAs; verify host-only cookie scope.
24. **Verify CSRF token lifecycle across login/logout/session rotation**.
25. **Never disable Spring Security CSRF globally to work around 403s**.
26. **Order/integrate Spring CORS properly with the security filter chain** so OPTIONS is handled.
27. **Enforce authentication on all private endpoints**, never relying on ACAO.
28. **Enforce authorization per resource/tenant/user**, preventing object-level access flaws.
29. **Keep HTTP safe methods genuinely safe**; never use GET/HEAD for intentional side effects.
30. **Never exempt idempotent PUT/DELETE from CSRF assessment**.
31. **Check form-encoded/multipart/text/plain routes**; never assume JSON-only eliminates CSRF.
32. **Use Origin/Referer checks when helpful**, with explicit handling for missing/null values.
33. **Consider Fetch Metadata resource isolation policies**, checking sibling subdomain trust.
34. **Mitigate XSS independently**; CORS/CSRF tokens cannot stop scripts running in trusted origins.
35. **Apply appropriate Cache-Control private/no-store on private data and token responses**.
36. **Use Vary: Origin when ACAO varies by Origin and HTTP caching applies**.
37. **Never use `Vary: Origin` to isolate users**, since two users share the same source origin.
38. **Interpret 401/403 per your error contract**, rather than assuming CORS failures.
39. **Emit ACAO/ACAC on gateway/security-filter error responses** when trusted frontends need to read them.
40. **Never blindly retry POST/PUT after Fetch rejection** without checking outcome and idempotency.
41. **Inspect redirect chains and cookie/Authorization forwarding** across origin transitions.
42. **Use browser DevTools to confirm browser CORS behavior**, and curl/Java for isolated HTTP checks.
43. **Test HTTP/1.1–HTTP/3 if needed**, never assuming protocol upgrades change CORS/CSRF.
44. **Log/audit with request IDs without leaking sessions, tokens, or CSRF secrets**.
45. **Periodically test all three layers independently**: CORS visibility, CSRF side-effect denial, authentication/authorization.

## 43. Quick summary by role

| Role | Questions to answer |
|---|---|
| **Frontend developer** | Is Fetch credentials mode right? Are CSRF tokens fetched/sent per contract? Are HTTP 401/403 distinguished from Fetch rejections? |
| **Backend developer** | Are authn/authz enforced on every resource? Do CSRF guards run before side effects? Are Origin/CORS allowlists exact? |
| **Security engineer** | Were trust boundaries, sibling subdomains, XSS, cookie attributes, login/logout CSRF, and token binding evaluated? |
| **Platform/gateway team** | Are OPTIONS preflight, actual errors, ACAO/ACAC, Vary/caching, and redirects consistent across every layer? |
| **QA engineer** | Were happy paths plus disallowed origins, missing/invalid tokens, expired sessions, wrong user/tenant, CDN bugs, and network failures tested? |

**Conclusion:** Along the HTTP request–response path of a browser application:

- **CORS/SOP** governs **cross-origin response sharing in browsers** and when preflight is needed.
- **CSRF protection** defends **state-changing intent**, especially where browsers auto-attach session cookies or ambient credentials.
- **Authentication** verifies identity; **authorization** verifies rights on **specific resources**.

A request can **pass CORS yet fail CSRF**, **pass CSRF yet fail authorization**, or **trigger side effects while JavaScript cannot read the response due to CORS**. There is no contradiction: each mechanism answers **a different question**. Sound engineering coordinates all three alongside HTTP method semantics, cookie policies, cache/redirect controls, and Java backend security—never attempting to "fix everything" with an ACAO header or by turning off CSRF.

### References

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, credentials mode, and preflight.
- [WHATWG Fetch Standard — Credentials mode](https://fetch.spec.whatwg.org/#concept-request-credentials-mode): `omit`, `same-origin`, `include`.
- [WHATWG Fetch Standard — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): preflight requests/responses and permissions.
- [WHATWG Fetch Standard — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): why `Set-Cookie` cannot be read via Fetch.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): determining/serializing origin.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): safe/idempotent methods, 401/403, redirects, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): private/no-store, `Vary`, and shared caches.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): data reading boundaries across origins.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): ACAO, preflight, and credentialed responses.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): credentials modes in Fetch.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): cookie attributes and SameSite.
- [MDN — Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site): Fetch Metadata request context.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer token, signed double-submit, Origin checks, Fetch Metadata, SameSite.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html): why XSS mitigation is needed alongside CSRF.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): resource/context-level authorization.
- [Spring Security — Cross Site Request Forgery](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF in Spring Security 6, token repositories, and SPA considerations.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): integrating CORS and SecurityFilterChain.
- [Spring Framework — Web MVC CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): configuring origins, headers, methods, and credentials.
