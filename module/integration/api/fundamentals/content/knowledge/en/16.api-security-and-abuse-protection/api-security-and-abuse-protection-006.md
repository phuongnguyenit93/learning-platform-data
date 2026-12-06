# Distinguishing CORS from Authentication and Authorization Mechanisms

A web application running at `https://app.example.test` calls an API at `https://api.example.test`. The browser reports a CORS error even though the API returns `200 OK` when tested with cURL. The development team hastily adds `Access-Control-Allow-Origin: *`, yet the app still fails to send cookies, while someone holding Customer A's token attempts to access Customer B's order.

These three situations involve **three distinct mechanisms**:

- **CORS (Cross-Origin Resource Sharing):** a coordinated policy between browser and server governing when **JavaScript on one origin** may access response content from **another origin**.
- **Authentication:** determining who the caller is and whether their credentials are valid and intended for the API.
- **Authorization:** determining whether an authenticated caller **is allowed to perform a specific action on a specific resource**.

**CORS does not replace authentication, authorization, or CSRF protection.** Properly configured CORS lets browser applications integrate with APIs and restricts certain cross-origin data reads. It cannot block arbitrary requests from the Internet, grant user permissions, or protect APIs from non-browser clients.

This lesson belongs to the chapter **Protecting APIs Against Untrusted Input and Traffic** of the `INTEGRATION_API_FUNDAMENTALS` module. The module's goal is designing APIs as communication contracts between systems—from HTTP/request-response through schemas, security, reliability, and performance. Here we focus on **CORS's boundary of responsibility**, implementing preflight and credentials accurately, distinguishing CORS errors from `401`/`403`, controlling CSRF, and testing in both browsers and servers.

The domains, tokens, paths, roles, and policies below are **instructional examples**, not real services or credentials.

## 1. Three Distinct Security Questions

Suppose a client calls:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

At least three separate decisions must be distinguished:

| Question | Deciding Entity | Data Typically Evaluated | Outcome |
|---|---|---|---|
| May JavaScript at `https://app.example.test` read the response from `https://api.example.test`? | **Browser**, based on server CORS response headers | `Origin`, `Access-Control-Allow-Origin`, credentials mode, and other CORS headers | Allow/block **JS access to response** |
| Is the request authenticated? | **API / auth infrastructure** | Bearer token, session cookie, signature, issuer/audience, expiry | Valid actor/session or auth error |
| Is this actor allowed to read `ord_2048`? | **API / domain authorization** | Subject, action, resource ID, tenant, ownership, role, scope, and state | Allow/deny **reading specific resource** |

High-level flow:

```mermaid
flowchart TD
    A["JavaScript on app.example.test"] --> B["Browser sends request to API"]
    B --> C{"CORS preflight needed?"}
    C -->|Yes| D["Browser checks OPTIONS response"]
    D -->|Disallowed| E["Browser does not send actual request"]
    D -->|Allowed| F["Send actual request"]
    C -->|No| F
    F --> G["API authenticates credential"]
    G --> H["API authorizes action + resource"]
    H --> I["API returns HTTP response"]
    I --> J{"Browser accepts CORS response?"}
    J -->|Yes| K["JavaScript reads status/body/exposed headers"]
    J -->|No| L["JavaScript cannot read response"]
```

**Note:** for requests that do not require preflight, the API **may have already executed the operation and returned a response** before the browser enforces CORS checks on that response. Never treat a frontend CORS error message as proof that the backend never processed the request.

## 2. What Are Origins and the Same-Origin Policy?

An **origin** in the web security model is generally defined by the triple:

```text
scheme + host + port
```

For `https://app.example.test`:

| Target Address | Same Origin? | Why |
|---|---|---|
| `https://app.example.test/home` | Yes | Same scheme, host, and default port |
| `https://api.example.test/orders` | **No** | Different host |
| `http://app.example.test/home` | **No** | Different scheme |
| `https://app.example.test:8443/home` | **No** | Different port |
| `https://app.example.test:443/home` | Yes | 443 is the default HTTPS port |
| `https://sub.app.example.test/home` | **No** | Different host |

The browser's **Same-Origin Policy (SOP)** restricts many cross-origin interactions, particularly scripts reading content from another origin. CORS lets a server **selectively relax cross-origin restrictions** according to Fetch/browser rules.

Two subdomains such as `app.example.test` and `api.example.test` may belong to the same **site** under `SameSite` cookie rules while remaining **two distinct origins**. **Same-site does not mean same-origin**; this is a frequent source of confusion when configuring cookies and CORS.

### CORS Does Not Apply Uniformly to All Traffic

- Browsers enforce CORS on cross-origin `fetch`/`XMLHttpRequest` calls and specific Fetch-governed resource types.
- Normal navigation, HTML forms, and many embedded elements follow separate rules; **not every cross-origin request is blocked before being sent**.
- cURL, Postman, backend services, scheduled jobs, and native mobile clients **are not constrained by browser CORS policies in the same way**.
- CORS is neither a firewall nor a caller-identity check.

Consequently, an API that is only "safe" when "browsers from unknown origins cannot read the response" is missing essential server-side controls.

## 3. What CORS Protects—and What It Does Not

CORS is a **conditional cross-origin sharing** mechanism within browsers. A server can say, "Pages at origin A may read my responses," via response headers like `Access-Control-Allow-Origin`.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"id":"ord_2048","status":"confirmed"}
```

For requests carrying `Origin: https://app.example.test`, the browser lets JavaScript read the body if all applicable CORS conditions pass. For disallowed origins, the browser prevents scripts from reading the body even though the server sent the bytes over the network.

**CORS does NOT automatically:**

1. Verify JWTs, API keys, session cookies, or request signatures.
2. Check whether `user_17` is authorized to read `ord_2048`.
3. Stop cURL or a backend from spoofing an `Origin` header.
4. Guarantee that requests from foreign websites never reach the server.
5. Prevent CSRF on cookie-authenticated endpoints lacking proper anti-CSRF defenses.
6. Prevent SQL injection, SSRF, mass assignment, abuse, brute force, or DDoS.
7. Make a public API private simply by leaving CORS disabled.
8. Replace TLS, input validation, rate limiting, or secure secret storage.

In short: **CORS governs response readability for cross-origin JavaScript in a browser; authorization governs resource access on the server.**

## 4. Simple Cross-Origin Requests: When No Preflight Occurs

Certain CORS-**safelisted** requests can be sent directly by browsers without sending an `OPTIONS` preflight first. This depends on **method, headers, `Content-Type`, and Fetch constraints**, not merely header count.

Example GET from JavaScript:

```javascript
const response = await fetch(
  "https://api.example.test/v1/catalog/products",
  { method: "GET" }
);

const products = await response.json();
```

The browser sends:

```http
GET /v1/catalog/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*
```

If the server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"items":[{"id":"SKU-51","name":"Notebook"}]}
```

JavaScript can read the response. If `Access-Control-Allow-Origin` is **missing** or violates policy, the browser blocks JavaScript from reading the response even though the wire HTTP status was `200`.

### "Simple" Does Not Mean Safe

An HTML form `POST` with `Content-Type: application/x-www-form-urlencoded` or `text/plain` can execute without preflight in qualifying cases. **Never infer "no preflight = no CSRF risk."** Conversely, a preflight check does not prove the user is authenticated.

In practice, requests **reach the server before JavaScript learns whether it can read the response**. Side-effecting APIs must independently enforce authentication, authorization, anti-CSRF where applicable, idempotency, and invariants.

## 5. `OPTIONS` Preflight: The Browser Asks Before Sending the Actual Request

For non-safelisted requests—such as `PATCH`, an `Authorization` header, or `POST` with `Content-Type: application/json`—browsers normally send a **CORS preflight** first.

Suppose the app updates an order's shipping address using a bearer token:

```javascript
const response = await fetch(
  "https://api.example.test/v1/orders/ord_2048",
  {
    method: "PATCH",
    headers: {
      "Authorization": "Bearer <access-token>",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      shippingAddress: { city: "Đà Nẵng" }
    })
  }
);
```

`PATCH` and the custom headers cause the browser to send a preflight (when no matching cached preflight exists):

```http
OPTIONS /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type
```

The server allows it:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PATCH, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

After validating the preflight CORS policy, the browser sends the **actual `PATCH`**:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"shippingAddress":{"city":"Đà Nẵng"}}
```

The API validates the bearer token and checks permissions on `ord_2048`, then returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: private, no-store

{"id":"ord_2048","shippingAddress":{"city":"Đà Nẵng"}}
```

**Appropriate CORS headers must also appear on the actual response** if the frontend needs to read it; a passing preflight **does not automatically grant JS read access** to the actual response.

### Preflight Is Not a Business Request

- An `OPTIONS` preflight is **sent by the browser to probe CORS policy**, not to edit an order.
- It normally carries neither the JavaScript bearer token nor the same credential expectations as the actual request; servers must not require `orders.update` authorization on preflight.
- Preflight must never create orders, cancel orders, or mutate business state.
- A server may allow a method/header in CORS while **still rejecting the actual request** when unauthenticated or unauthorized.
- Browsers can cache preflight responses up to the allowed max age, so not every request triggers a fresh `OPTIONS`.

**Distinguish** generic `OPTIONS` used to inspect resource HTTP capabilities from **CORS preflight**, typically recognized by `Origin` paired with `Access-Control-Request-Method`.

## 6. CORS Headers and Their Exact Roles

| Header | Direction | Role |
|---|---|---|
| `Origin` | Request | Origin of the browser context initiating the request |
| `Access-Control-Request-Method` | Preflight request | Method the browser intends to use for the actual request |
| `Access-Control-Request-Headers` | Preflight request | Non-safelisted request header names the browser intends to send |
| `Access-Control-Allow-Origin` | Response | Origin allowed to read the response, or `*` where appropriate |
| `Access-Control-Allow-Methods` | Preflight response | Methods permitted cross-origin per policy |
| `Access-Control-Allow-Headers` | Preflight response | Request headers permitted cross-origin |
| `Access-Control-Allow-Credentials` | Response | Permits credentialed CORS responses under applicable rules |
| `Access-Control-Expose-Headers` | Actual response | Additional response headers JavaScript is allowed to read |
| `Access-Control-Max-Age` | Preflight response | Advises how long browsers may cache preflight permissions |
| `Vary` | Response | Indicates which request headers affect representation/CORS selection for proper caching |

### Commonly Confused Pairs

- `Access-Control-Allow-Headers` **does not expose extra response headers** for JavaScript to read; that is `Access-Control-Expose-Headers`.
- `Access-Control-Allow-Methods` **does not grant a user permission to invoke a method**; it is a CORS directive for the browser.
- `Access-Control-Allow-Origin` **does not grant database access**; the server must still evaluate credentials and resources.
- `Access-Control-Max-Age` **does not extend sessions or tokens**; it governs preflight caching only.
- `Origin` is neither a trusted token nor proof of which organization a user belongs to.
- `Access-Control-Allow-Origin` is normally **a single specific origin or `*`**, not a comma-separated list of origins.

Wrong example:

```http
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

Browsers do not treat that as a valid allowlist format for this header. To allow two origins, the server matches `Origin` against an allowlist, echoes **only the matching origin** in the response, and sets `Vary: Origin` whenever the response varies by `Origin`.

## 7. Credentials: CORS and Cookies Must Align on Both Sides

An SPA may use **session cookies** instead of manually attaching bearer tokens. For cross-origin requests that must send cookies, frontend code specifies:

```javascript
const response = await fetch(
  "https://api.example.test/v1/me",
  { credentials: "include" }
);
```

When browser/cookie rules are met, the actual request carries:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: session=<session-value>
```

For JavaScript to read a credentialed response, the server must return the **exact origin** and allow credentials:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store

{"id":"u17","displayName":"Lan"}
```

**Never combine**:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

for a CORS response requiring `credentials: "include"`; wildcard `*` fails browser credentialed-CORS checks.

### Crucial Additional Requirements

1. The browser must be configured to send credentials (`credentials: "include"` when needed).
2. Cookies must actually qualify under **domain/path, `Secure`, `SameSite`, browser privacy policies**, and site context.
3. Responses must carry a matching `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true` when using `credentials: "include"`.
4. The server must **authenticate the session** from the cookie and authorize resource access. CORS never validates cookies.
5. When cookies authenticate state-changing actions, evaluate dedicated **CSRF protection** per your threat model.

**Never** add `Cookie` to `Access-Control-Allow-Headers` as if JavaScript could set `Cookie` manually: it is a forbidden browser-managed header. Likewise, adding `Set-Cookie` to `Access-Control-Expose-Headers` does not make `Set-Cookie` readable by JavaScript.

### How Do Bearer Tokens Differ?

An application using:

```javascript
fetch("https://api.example.test/v1/orders", {
  headers: { Authorization: "Bearer <access-token>" }
});
```

normally triggers preflight because `Authorization` is not a CORS-safelisted request header. The server must allow that header in preflight. Yet **verifying the token and checking scopes/resources** remains the API's job on the actual request.

Never treat a bearer token as safe just because browsers send it; protect against XSS, store tokens securely, bound scopes and expiry, and validate tokens server-side.

## 8. CORS and `SameSite` Cookies: "Site" Differs from "Origin"

Cookie attributes serve distinct purposes:

- `Secure`: cookie transmitted only over secure connections per browser policy.
- `HttpOnly`: JavaScript cannot read the cookie via `document.cookie`; does not prevent CSRF on its own.
- `SameSite`: controls whether cookies are sent in cross-site contexts.
- `Domain` and `Path`: constrain which hosts/paths receive the cookie.

Example cookie:

```http
Set-Cookie: session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

When `https://app.example.test` calls `https://api.example.test`, they are **cross-origin** yet normally **same-site** under browser site definitions when scheme and registrable domain align. Thus `SameSite=Lax` does not remove the need for CORS between two subdomains, and `fetch` still enforces its own credentials mode.

If app and API are genuinely **cross-site**, `SameSite=None; Secure` is typically required for cross-site cookie transmission, though **browsers may still restrict third-party cookies**. Tweaking `SameSite` and turning on CORS cannot solve every integration constraint.

| Concern | Primary Mechanism |
|---|---|
| Script on origin A reads response from origin B | CORS / SOP |
| Will the browser attach the cookie in this site context? | Cookie attributes, `SameSite`, and browser policy |
| Which session does the cookie belong to? | Session authentication |
| May this session modify a specific order? | Object/action authorization |
| Another website abuses cookies to trigger unwanted requests? | CSRF defense |
| Cookie read by injected JavaScript on the same origin? | `HttpOnly` mitigates direct reads; requires XSS defenses and other controls |

**Never equate "cookie was sent" with "JavaScript may read the response" or "caller is authorized on the resource."**

## 9. CORS Is Not CSRF Protection

**CSRF (Cross-Site Request Forgery)** occurs when an untrusted page/source causes a browser to send requests to another application, exploiting credentials automatically attached by the browser—typically session cookies.

Suppose an API exposes state-changing endpoints authenticated by session cookies. An external site may initiate a browser request. If the request qualifies to be sent **without preflight**, the browser may **send the real request** even though it blocks the foreign script from reading the response.

```mermaid
sequenceDiagram
    participant X as Foreign website
    participant B as Browser holding API session
    participant A as API
    X->>B: Trigger request to API
    Note over B: Request may be sent per<br/>cookie and Fetch rules
    B->>A: Actual request if permitted to send
    A->>A: Must authenticate + authorize + check CSRF
    A-->>B: Response
    Note over B: CORS may block script from<br/>reading response, yet API received request
```

**Enabling or disabling CORS does not automatically protect cookie-authenticated operations from CSRF.** An anti-CSRF policy may combine:

1. **CSRF tokens** bound to the session and verified server-side, suited to the client model.
2. `Origin` checks (or `Referer` where needed with explicit handling for missing headers) as an **additional defense layer**.
3. Appropriate `SameSite` cookies, recognizing cross-site vs. same-site limits.
4. Never performing state-changing actions via `GET`.
5. Checking content type, method, and custom headers per contract as **supplementary defense**, never treating preflight as absolute proof.
6. Authentication, authorization, and blast-radius limits directly inside business operations.

Origin checks help against CSRF yet **do not replace** per-resource authorization: if an authenticated user requests cancelling someone else's order, being same-origin still does not allow it.

### CORS Restricts Reading, Not Guaranteed Prevention of Side Effects

A common misconception:

> "Other websites aren't in the CORS allowlist, so they cannot send POSTs that trigger payments."

That assumption is **not guaranteed**. For certain requests, browsers send the actual request before checking response-read permission; non-browser clients ignore browser CORS policies altogether. APIs must independently reject invalid requests, enforce CSRF checks when using ambient credentials, and use idempotency/reconciliation for side-effecting transactions.

## 10. Authentication: Server Verifies Credentials, Not CORS

Authentication establishes who the caller is. Common API mechanisms:

| Mechanism | Trusted Material to Verify | What Role Does CORS Play? |
|---|---|---|
| Bearer access token | Signature/issuer/audience/expiry/scope or introspection per token type | Browser must be allowed to send `Authorization`; API still verifies token |
| Session cookie | Session ID, session state, expiry, and security policy | Browser needs credentials mode/cookie policy; CORS does not validate cookies |
| mTLS | Verified client certificate and connection, identity mapping | CORS does not replace handshake; mostly server-to-server |
| HMAC / signed request | Key, signature, payload, timestamp/nonce, replay policy | CORS does not verify signatures |
| API key | Valid key, permissions/quotas, storage hygiene | CORS does not keep an API key secret inside public JS |

Example with a bearer token:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <invalid-token>
```

Even when the origin is permitted, the API must fail authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/authentication-required",
  "title":"Authentication required",
  "status":401,
  "code":"AUTHENTICATION_REQUIRED"
}
```

`Access-Control-Allow-Origin` here **lets the legitimate frontend read the `401` error**; it does not determine whether authentication passed or failed.

## 11. Authorization: Same Token Does Not Grant Access to Every Resource

A valid token carrying scope `orders:read` still does not authorize reading every order.

Suppose:

- User `u17` holds a valid token and owns `ord_2048` in tenant A.
- `ord_9999` belongs to someone else in tenant B.

The client requests:

```http
GET /v1/orders/ord_9999 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <valid-u17-token>
```

A request with both a valid origin and a valid token **must still be blocked** when `u17` lacks permission to view `ord_9999`.

The API may return `403 Forbidden`, or `404 Not Found` per a resource-concealment policy:

```http
HTTP/1.1 404 Not Found
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/resource-unavailable",
  "title":"Resource unavailable",
  "status":404,
  "code":"RESOURCE_UNAVAILABLE"
}
```

**BOLA/IDOR** is not prevented by strict CORS configuration. A user can call the API from **the allowlisted app itself** while swapping IDs in the URL. Authorization must evaluate **subject + action + resource + tenant/ownership + context** on the server.

### Example Check at the Service/Data Layer

```typescript
async function readOrder(actor: Actor, orderId: string) {
  requireScope(actor, "orders:read");

  const order = await db.orders.findOne({
    id: orderId,
    tenantId: actor.activeTenantId
  });

  if (!order) throw resourceUnavailable();

  authorize(actor, "orders.read", order);
  return serializeOnlyAllowedFields(actor, order);
}
```

This is pseudocode. The tenant filter in the query must come from **verified context**, never from a client-supplied `tenantId`. Where users may view only assigned orders within the same tenant, the server must also verify that object-level relationship.

## 12. Distinguishing CORS Errors, `401`, `403`, and `404` in the Browser

This is critical when debugging integrations.

| Symptom | Where Is the Failure? | What Does JavaScript See? | What Needs Fixing? |
|---|---|---|---|
| Preflight `OPTIONS` rejected by CORS | CORS policy or proxy/gateway | Usually a network/CORS error; **actual request never sent** | Fix allow-origin/methods/headers/preflight routing |
| Actual response missing `Access-Control-Allow-Origin` | CORS on **actual response** | `fetch` rejects; cannot read body/status | Fix CORS middleware on every response clients must read |
| API returns `401` with valid CORS | Authentication | Reads `response.status === 401` | Inspect credentials/token/session |
| API returns `403` with valid CORS | Authorization or CSRF policy per contract | Reads `response.status === 403` | Inspect scope/resource/action or CSRF error code |
| API returns `404` with valid CORS | Resource missing or concealed | Reads `response.status === 404` | Verify ID/scope without inferring existence |
| API returns `429` with valid CORS | Rate limit / quota | Reads `429` and exposed headers per policy | Back off, throttle requests, honor `Retry-After` |
| TLS/DNS/timeout failure | Connectivity / transport | `fetch` rejects; may resemble CORS in JS | Debug network/TLS/logs rather than assuming CORS |

**Key takeaway:** when the browser blocks CORS, JavaScript **typically receives no readable response object with status/body**; thus you cannot reliably test `error.status === 403` to detect CORS errors. Conversely, an API returning `403` with valid CORS headers lets JavaScript **read the genuine authorization error**.

### Why Does DevTools Show `403` While Code Reports a CORS Error?

If the actual response returns `403` **without CORS headers**, the browser Network panel shows HTTP `403`, whereas JavaScript receives a `TypeError: Failed to fetch` or CORS error in Console. These two observations are consistent: **the server denied permission**, and the browser simultaneously **blocked script access to the response**.

Inspect **Network** (`OPTIONS` and actual request), **Response Headers**, and **server logs** to diagnose the root cause instead of reading a single Console line.

## 13. Preflights Usually Carry No Login Session: Do Not Block `OPTIONS` in the Wrong Place

A common implementation mistake is auth middleware demanding `Authorization` or a session cookie on every request, including CORS preflights. The browser sends an `OPTIONS` preflight without a JS bearer token, the server returns `401`, the frontend reports a CORS failure, and the actual request is never sent.

### Broken Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway / Auth middleware
    participant A as API
    B->>G: OPTIONS + Origin + Access-Control-Request-Method
    G-->>B: 401 (token required)
    Note over B: Preflight fails;<br/>actual request blocked
```

### Clean Separation of Responsibilities

1. Detect **structurally valid CORS preflight** requests.
2. Check whether the origin is allowlisted and requested method/headers are allowed by CORS policy.
3. Return the preflight response **without requiring an authenticated user**, scoped strictly to published CORS metadata.
4. When the browser sends the **actual request**, enforce full **authentication, authorization, validation, and rate limiting**.
5. Attach appropriate CORS headers to actual responses, including `401`/`403`/`404`/`429`/`5xx` responses the frontend needs to read.

**Not every `OPTIONS` request should bypass security**: non-preflight business `OPTIONS` or sensitive API metadata routes need dedicated policies. What must be separated is that preflight is not a call to mutate or read a resource.

In strict services, gateways can rate-limit preflight volume and avoid leaking sensitive metadata, while never demanding a token that browsers only send on the actual request.

## 14. Configuring Origin Allowlists Properly: Never Reflect Arbitrary `Origin`s

An illustrative allowlist:

```text
https://app.example.test
https://admin.example.test
http://localhost:3000       (only in explicitly configured dev environments)
```

Upon receiving `Origin: https://app.example.test`, the server returns:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

Upon receiving `Origin: https://unknown.example.test`, the server **must not automatically reflect** that origin merely to "make CORS errors go away."

### Dangerous or Incorrect Configurations

| Practice | Problem | Correct Approach |
|---|---|---|
| Reflect any `Origin` with `Allow-Credentials: true` | Allows arbitrary websites to conditionally read credentialed responses | Exact allowlist + auth/CSRF |
| `Access-Control-Allow-Origin: *` with `credentials: "include"` | Browser rejects credentialed response | Return a single allowed origin plus `ACAC` |
| Allow `Origin: null` by default | `null` can represent opaque origins (sandboxes, `file://`), widening exposure | Allow only if threat model genuinely requires it |
| Loose suffix matching like `endsWith("example.test")` | Matches lookalike hosts or parsing quirks | Parse and compare **exact origin** (scheme/host/port) |
| Allow all `*.example.test` without review | One subdomain with takeover or XSS can read responses per policy | Allowlist specific needed subdomains and govern lifecycle |
| Take origin from a client-supplied query parameter | Value does not prove browser origin | Use browser `Origin`, never treat it as auth |
| Leave dev origins open in production | Expands attack surface needlessly | Separate allowlists per environment |
| Treat `Origin` as user/tenant identity | Spoofable outside browsers; one origin serves many users | Tokens/sessions + resource authorization |

**A CORS allowlist specifies which web origins you permit scripts to read responses from—not a list of authorized users or integration partners.**

### Safe Pattern for Multiple Dynamic Origins

When multiple origins are permitted, the server returns the **single validated origin** instead of `*`. Whenever responses vary by `Origin`, include `Vary: Origin` so shared caches distinguish variants.

Never store allowlists in caller-controlled request fields. If policy allows per-tenant origins, the tenant ↔ origin mapping must be configured and verified server-side; **matching an origin alone does not identify which tenant a user is signed into**.

## 15. Backend Pseudocode: CORS First, Business Permissions Next

TypeScript/Express-style pseudocode illustrating separation of duties, not a complete production middleware:

```typescript
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

const allowedMethods = new Set(["GET", "POST", "PATCH"]);
const allowedRequestHeaders = new Set([
  "authorization", "content-type", "x-csrf-token"
]);

function corsMiddleware(req: Request, res: Response, next: NextFunction) {
  const origin = req.headers.origin;
  const allowed = typeof origin === "string" &&
                  allowedOrigins.has(origin);

  // In real apps, append Vary rather than overwriting existing Vary headers.
  res.vary("Origin");

  if (allowed) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
    res.setHeader(
      "Access-Control-Expose-Headers",
      "ETag, X-Request-ID, Retry-After"
    );
  }

  const isPreflight =
    req.method === "OPTIONS" &&
    typeof req.headers["access-control-request-method"] === "string";

  if (isPreflight) {
    const requestedMethod = String(
      req.headers["access-control-request-method"]
    ).toUpperCase();

    const requestedHeaders = String(
      req.headers["access-control-request-headers"] ?? ""
    ).split(",").map(x => x.trim().toLowerCase()).filter(Boolean);

    if (!allowed ||
        !allowedMethods.has(requestedMethod) ||
        !requestedHeaders.every(h => allowedRequestHeaders.has(h))) {
      return res.status(403).end();
    }

    res.vary("Access-Control-Request-Method");
    res.vary("Access-Control-Request-Headers");
    res.setHeader(
      "Access-Control-Allow-Methods", "GET, POST, PATCH"
    );
    res.setHeader(
      "Access-Control-Allow-Headers",
      "Authorization, Content-Type, X-CSRF-Token"
    );
    res.setHeader("Access-Control-Max-Age", "600");
    return res.status(204).end();
  }

  next(); // Actual request continues to auth + authorization.
}

// Subsequent middleware for matching actual requests:
app.use(corsMiddleware);
app.use(authenticateCredential);
app.use(enforceRateLimits);
app.patch("/v1/orders/:id", async (req, res) => {
  const order = await loadScopedOrder(req.actor, req.params.id);
  authorize(req.actor, "orders.update", order, req.body);
  validateUpdateAndCsrfIfApplicable(req, order);
  const saved = await updateAtomically(order, req.body);
  res.status(200).json(toAuthorizedView(req.actor, saved));
});
```

Important notes:

- This is a **structural illustration**. Production requires handling per-route methods, origin–credentials relationships, request size, header syntax, errors, reverse proxies, environments, and CDNs.
- `Access-Control-Allow-Credentials: true` is shown because the example assumes session cookies may be used; omit it when credentialed CORS is unneeded.
- Handlers must always check permissions on the **actual resource**; `allowOrigin` is never `authorize`.
- When an actual response is `401`/`403`, CORS headers are already set for valid origins so the frontend can read the error.
- For requests with missing or invalid `Origin`, the server still decides allow/deny **via its own auth and policies**; CORS is not a filter for non-browser callers.
- Error paths in proxies, gateways, and WAFs also need consistent CORS headers when apps must read those errors, not just controller responses.
- If using anti-CSRF tokens, verify them against the server session; a CORS allowlist does not issue tokens or prevent CSRF.

## 16. Proper Frontend Handling: Separate HTTP Errors from Network/CORS Failures

Sample `fetch` wrapper:

```javascript
async function loadOrder(orderId, accessToken) {
  let response;
  try {
    response = await fetch(
      "https://api.example.test/v1/orders/" +
        encodeURIComponent(orderId),
      {
        method: "GET",
        headers: {
          "Authorization": "Bearer " + accessToken,
          "Accept": "application/json"
        }
      }
    );
  } catch (error) {
    // Network/TLS/CORS failure; no HTTP Response available to read.
    throw new Error("Unable to read API response from browser.");
  }

  if (response.status === 401) {
    throw new Error("Re-authentication required per application flow.");
  }
  if (response.status === 403) {
    throw new Error("Not permitted to view this resource.");
  }
  if (response.status === 404) {
    throw new Error("Permitted resource not found.");
  }

  if (!response.ok) {
    const problem = await response.json();
    throw new Error(problem.code ?? "API_ERROR");
  }

  return response.json();
}
```

This snippet is illustrative and not complete error handling. When responses may be `204`, empty, or non-JSON, check before calling `response.json()`. When `fetch` rejects, **do not automatically conclude it was CORS**; DNS, TLS, timeouts, offline state, browser extensions, or other network errors also reject.

**CORS failures must not trigger blind retries.** If the API actually committed a `POST`/`PATCH` while the browser blocked reading the response, blind retrying creates duplicate actions. For side effects, use idempotency keys or state-lookup endpoints per contract.

### Credentials Mode by Auth Mechanism

| Client | Key Setting | Crucial Notes |
|---|---|---|
| SPA using bearer header | `Authorization: Bearer ...` | Preflight needed for `Authorization`; token still requires auth and authorization |
| SPA using cross-origin session cookie | `credentials: "include"` | Cookie policies, exact `ACAO`, `ACAC`, and CSRF defenses |
| Backend calling API | Server-to-server HTTP client | Does not rely on browser CORS; still needs auth, authorization, and network security |
| Public read-only API | `ACAO: *` may fit if intentionally open to web reads | Does not mean sensitive data may be exposed |

If web app and API share the exact same origin, CORS may not apply to those calls, yet authentication and authorization **remain mandatory** for non-public resources.

## 17. Response Headers Readable by JavaScript: `Expose-Headers`

Suppose the API returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID, Retry-After
ETag: "order-rev-8"
X-Request-ID: req_812
Cache-Control: private, no-store

{"id":"ord_2048","status":"confirmed"}
```

With a valid CORS response, JavaScript can read **exposed** response headers:

```javascript
const response = await fetch(
  "https://api.example.test/v1/orders/ord_2048",
  { headers: { Authorization: "Bearer <access-token>" } }
);

const etag = response.headers.get("ETag");
const requestId = response.headers.get("X-Request-ID");
```

Simple CORS-safelisted response headers are exposed by default, whereas **`ETag`, `X-Request-ID`, and `Retry-After` are not**, requiring `Access-Control-Expose-Headers` when the frontend needs them.

**Never** conflate:

- `Access-Control-Allow-Headers`: request headers the browser may **send**.
- `Access-Control-Expose-Headers`: response headers the browser lets JavaScript **read**.

For `Set-Cookie`, browsers enforce separate security rules: you cannot make it readable to JS via `Access-Control-Expose-Headers: Set-Cookie`.

## 18. CORS on Error Responses, Redirects, and Through Proxy Layers

CORS can be configured properly on `200 OK` while missing on alternate paths:

- Auth middleware returning `401` before CORS middleware runs.
- Authorization service returning `403` Problem Details without `ACAO`.
- Gateway returning `429` on rate limit.
- WAF or load balancer returning `503`/`502`.
- API redirecting to an HTML login page on another origin instead of returning an SPA-friendly `401`.
- Controller throwing an exception handled by an error middleware that omits CORS headers.

### Design Strategy

1. At the gateway/edge, pick one clear owner for CORS headers; avoid two layers emitting **conflicting or duplicate `ACAO` headers**.
2. Ensure responses meant for valid frontends—including errors—carry consistent CORS headers.
3. Never convert `401`/`403` into `200`, nor strip/misconfigure headers to mask permission errors.
4. For JS-consumed APIs, prefer structured HTTP error responses over redirecting to a cross-origin HTML login page when inappropriate.
5. Test both `OPTIONS` preflight **and** actual requests over the real production network path.

Placing CORS middleware before auth helps attach headers onto error responses, **not skip auth on requests**. Only preflight gets handled separately; actual operations remain protected.

### Redirects Can Complicate Debugging

Browsers apply Fetch/CORS rules to redirects; login redirects do not always behave like user navigation. If an API returns `302` to an HTML login page, the JS client may hit a CORS error at the redirect target and miss the auth signal. API contracts should specify **`401` + challenge or auth error codes** and let the frontend navigate the user intentionally.

## 19. Caching: `Vary: Origin` Does Not Replace Data Isolation

When an API reflects an **allowlisted** origin, `Access-Control-Allow-Origin` varies by request `Origin`.

Example:

```http
GET /v1/catalog/products HTTP/1.1
Origin: https://app.example.test
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"items":[{"id":"SKU-51"}]}
```

`Vary: Origin` tells caches to key variants by `Origin` when `Origin` affects the response. For **preflight responses** that vary by requested method/headers and are cached, include `Access-Control-Request-Method` and `Access-Control-Request-Headers` in `Vary`.

### What Must Never Be Inferred

- `Vary: Origin` **does not** prevent User A's private data from leaking to User B if cache keys or cache/auth policies are wrong.
- `Access-Control-Allow-Credentials: true` does not make a response safe for public caching.
- `Access-Control-Max-Age` applies to **preflight caching**, distinct from `Cache-Control` on business content.
- `Cache-Control: private, no-store` typically suits private order data in this lesson's examples.
- `ETag` and `304 Not Modified` must still respect authorization; a cache hit must never bypass access control.
- Browser privacy restrictions and cache behavior vary across environments, requiring end-to-end testing.

**CORS is not tenant isolation, user isolation, or content encryption.**

## 20. CORS Does Not Protect APIs from Bots or Non-Browser Clients

Someone using cURL can freely supply any `Origin` header:

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Authorization: Bearer INVALID' \
  'https://api.example.test/v1/orders/ord_2048'
```

The server may return a matching `ACAO` because the origin is allowlisted. That **does not prove the caller runs inside an allowed web page**. cURL enforces neither SOP nor CORS, and non-browser clients control `Origin` arbitrarily. The request must still be rejected because `INVALID` fails authentication.

Conversely, cURL can receive a response body even when browsers prevent cross-origin JS from reading it. Testing an API with cURL verifies **HTTP/server behavior**, not **browser CORS enforcement**.

### Independent API Protections

- Proper authentication with token/session expiry, signatures, and rotation.
- Authorization per action, resource, tenant, and field.
- Schema validation plus bounds on body size, query complexity, and pagination.
- Rate limiting, abuse detection, quotas, concurrency control, and backpressure.
- TLS, network policies, and WAF/DDoS defenses as needed.
- CSRF protection for cookie-authenticated state-changing requests.
- Input/output encoding, XSS defenses, and client-side secret hygiene.
- Auditing, monitoring, anomaly detection, and security regression tests.

CORS is **one piece** among these, strictly scoped to the browser web security model.

## 21. Decision Model: Need CORS, Authentication, or Authorization?

```mermaid
flowchart TD
    A["Designing an API request"] --> B{"Is caller JavaScript<br/>in a browser?"}
    B -->|No| C["Does not rely on CORS,<br/>still needs auth/authorization"]
    B -->|Yes| D{"Are frontend and API<br/>different origins?"}
    D -->|No| E["No CORS needed for this call"]
    D -->|Yes| F["Design CORS allowlist,<br/>preflight, and credentials"]
    C --> G{"Does endpoint hold non-public<br/>data or actions?"}
    E --> G
    F --> G
    G -->|Yes| H["Appropriate authentication"]
    H --> I["Action + resource authorization"]
    G -->|No| J["Explicit public access policy"]
    I --> K{"Uses ambient cookies for<br/>state-changing requests?"}
    J --> L["Validation + abuse protection"]
    K -->|Yes| M["Independent CSRF defense"]
    K -->|No| L
    M --> L
    L --> N["Browser + HTTP + security tests"]
```

One system may allow multiple origins to call an endpoint while granting read access only to public listings. Another serving only server-to-server traffic needs no CORS at all, yet relies on mTLS/OAuth/tokens and permission checks.

**Whether CORS is needed depends on client type and origin relationship; whether authorization is needed depends on resource permissions, never on origin.**

## 22. Design Scenarios: SPAs, Cookies, Mobile, and Partners

| Context | CORS Needed? | Authentication | Authorization | Key Warning |
|---|---|---|---|---|
| SPA `app.example.test` calls `api.example.test` with bearer | Allowlist frontend origin; preflight `Authorization` | Verify token | Per resource/action | Never treat `Origin` as the user |
| SPA using cross-origin session cookies | Exact `ACAO`, `ACAC`, credentials mode | Verify session cookie | Per resource/action | `SameSite`/cookie policy + CSRF |
| Mobile native app calling HTTPS API | Does not rely on browser CORS | Appropriate OAuth/token/device policy | Per resource/action | Apps can be reverse-engineered; embed no long-lived secrets |
| Partner backend calling API | Does not rely on browser CORS | OAuth client, mTLS, signed requests... | Tenant/scope/resource | CORS never restricts cURL |
| Public page reading catalog | `ACAO: *` can fit if no credentials needed | May be unnecessary | Public-read policy and resource limits | Still needs rate limits and validation |
| Internal admin portal | Exact allowlist is browser layer, not primary access control | Strong SSO/session/token | Scoped admin authorization | Origin allowlist does not replace RBAC/ABAC |
| Webhook from external system | Not a browser CORS request | Signatures/mTLS/appropriate secret | Subscription/tenant/event permissions | Verify signatures and prevent replay |

**Never treat an SPA's CORS policy as the access-control policy for a partner API.** Partners do not run inside browsers and require dedicated authentication and authorization mechanisms.

## 23. Reading `401`/`403` Errors Under the API Contract

Once CORS is right, the frontend can read clear HTTP error responses:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_6ab

{
  "type":"https://api.example.test/problems/action-forbidden",
  "title":"Action not permitted",
  "status":403,
  "code":"ACTION_NOT_ALLOWED",
  "requestId":"req_6ab"
}
```

Meaning:

- `403` is the **server's decision denying the operation**, not a browser CORS block.
- `Access-Control-Allow-Origin` lets the **designated frontend read the error**; it does not turn the failure into success.
- `code` supports programmatic logic; `title` may be localized.
- `X-Request-ID` aids operational support and needs `Access-Control-Expose-Headers` if read by frontend code.
- `Cache-Control: no-store` prevents caching sensitive responses.
- Never return `detail` containing sensitive resource state to unauthorized callers.

If the actual response lacks CORS headers, the frontend cannot read Problem Details and shows only a generic transport error. Therefore **test both authorization accuracy and the browser's ability to read error responses**.

## 24. Layer-by-Layer Debugging Guide

When encountering a "CORS blocked" message, check step by step:

1. What is the **frontend's actual origin** (scheme, host, port)? Is the API URL on a different origin?
2. Did the browser send an **`OPTIONS` preflight** or go straight to the actual request?
3. If preflight ran, what `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` were sent?
4. Did the preflight response include matching `Access-Control-Allow-Origin`, Methods, Headers, and Credentials?
5. Did middleware/gateway reject `OPTIONS` with `401` due to missing tokens?
6. Did the browser send the **actual request**? If so, what was its real status?
7. Does the actual response include CORS headers on both `200` and `401`/`403`/`5xx` errors?
8. Does the frontend use `credentials: "include"`? Are cookies actually sent under `SameSite`/`Secure`/domain and browser privacy rules?
9. Is a CORS cache or CDN missing `Vary: Origin`, or are multiple layers emitting conflicting headers?
10. After fixing CORS, do **authentication and authorization** still reject unauthorized requests properly?

### cURL Simulates Preflight—But Is Insufficient Alone

```bash
curl -i -X OPTIONS \
  'https://api.example.test/v1/orders/ord_2048' \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

This command inspects **the response headers a server emits for a simulated preflight**. It **does not enforce browser CORS policies**, nor simulate cookies/credentials, redirects, preflight caches, or JS visibility. Always verify in a real browser and DevTools.

### Symptoms and Remedies

| Symptom | Likely Cause | Where to Check |
|---|---|---|
| `No 'Access-Control-Allow-Origin' header` | Header missing or wrong on response | Check proxies and error handlers |
| `Preflight response is not successful` | `OPTIONS` got 401/403/redirect/5xx or misconfigured response | Ensure preflight is handled cleanly |
| `Request header field authorization is not allowed` | `Access-Control-Allow-Headers` omits `Authorization` | Update allowed request-header list |
| `Credential is not supported if ACAO is '*'` | Wildcard `ACAO` paired with `credentials: include` | Exact origin + `ACAC` if credentials truly needed |
| Network shows `403`, JS sees `Failed to fetch` | `403` **plus** missing/wrong CORS headers | Add CORS headers on `403`; keep `403` if truly unauthorized |
| Browser omits cookie | Credentials mode or cookie attributes/privacy policy | Check `Cookie` header, `SameSite`/`Secure`/domain |
| cURL gets `200`, browser gets CORS error | Server handled request but browser blocked JS read | Fix CORS; do not disable auth |
| Browser gets `200` for another user's order | **Broken authorization**, not CORS | Fix BOLA/tenant/ownership checks |
| `POST` executed while frontend reports CORS error | Actual request likely reached the server | Reconcile/use idempotency before retrying |

## 25. Testing: Ensure CORS and Authorization Operate Independently

Do not test only "frontend calls API successfully." Build a matrix covering **origins, credentials, roles, resources, and methods**.

| Test | Expectation |
|---|---|
| Allowed origin, public GET | Browser reads response if CORS passes |
| Disallowed origin, public GET | Browser blocked from reading per CORS; server may still receive request |
| Allowed origin, missing/invalid token | API returns `401`; browser reads error if CORS is valid |
| Allowed origin, valid token lacking resource access | API returns `403/404` per policy; browser reads error |
| Allowed origin, valid token with permission | API returns field-filtered representation |
| `PATCH` preflight with `Authorization`/`Content-Type` | `OPTIONS` returns exact CORS metadata before actual auth |
| Preflight requesting disallowed method/header | Browser never sends actual request |
| Actual `403`, `429`, `500` | Proper CORS headers allow app to read error per policy |
| Request with `credentials: include` | Exact `ACAO` + `ACAC`; browser sends cookie only if policy allows |
| `ACAO: *` with `credentials: include` | Browser rejects credentialed response |
| Cookie-based `POST` missing CSRF token | Server rejects per CSRF policy even from allowlisted origin |
| cURL sends `Origin` matching valid frontend | Cannot bypass authentication or authorization |
| User A swaps ID to User B's resource | Denied even from allowlisted origin |
| Tenant A admin reads Tenant B resource | Denied; CORS does not alter decision |
| Content served via CDN across origins | `Vary`/cache policies never mix origins or users |
| `Origin: null`, untrusted subdomain, HTTP instead of HTTPS | Rejected unless explicitly permitted by policy |
| `SameSite`/third-party cookie restrictions | UI handles absent cookie cleanly without disabling auth |
| Request succeeded yet response hit CORS error | Client avoids duplicate side effects on retry |
| Script needs `ETag`/`X-Request-ID` | `Access-Control-Expose-Headers` configured properly |

### Browser Automation Testing

An end-to-end test plan can:

1. Open the real frontend at a permitted origin.
2. Issue `GET`/`PATCH` requests with supported auth flows.
3. Inspect Network: preflight if triggered, actual request, headers, and HTTP status.
4. Assert whether JavaScript can read body/status and exposed headers.
5. Repeat from a disallowed origin inside a **real browser context**.
6. Verify server-side that unauthorized requests **cause zero side effects**, even when the browser hides the response.
7. Test flaky networks, expired sessions, cookie policies, and gateway error responses.

**Never use cURL as sole proof that CORS works**, because cURL does not enforce browser SOP/CORS.

## 26. Scenario Exercises

Suppose a system has frontend `https://app.example.test`, API `https://api.example.test`, and uses bearer tokens or session cookies per endpoint. The CORS allowlist contains only `https://app.example.test`. The orders API enforces tenant and order-owner authorization.

**Q1.** The frontend calls `GET` on an order; the API returns `200` without `Access-Control-Allow-Origin`. Can the browser let JavaScript read the body? Did the request reach the server?

**Q2.** A user has a valid token and calls from an allowlisted origin, but `orderId` belongs to someone else. Does permitted CORS allow viewing the order?

**Q3.** An `OPTIONS` preflight for `PATCH` gets `401` from middleware because it lacks a bearer token. Why did the browser not send `PATCH`? Which layer needs fixing?

**Q4.** The API returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`, and the frontend uses `credentials: "include"`. Will the browser allow reading the response?

**Q5.** Frontend `app.example.test` and API `api.example.test` share a registrable domain. Are they same-origin? Do `SameSite` cookies work identically to CORS?

**Q6.** cURL calls the API with `Origin: https://app.example.test`. Can that `Origin` header serve as proof of authentication?

**Q7.** Another site crafts an HTML form `POST` that mutates state on a cookie-authenticated API. That site has no `Access-Control-Allow-Origin`. Can you conclude CSRF is prevented?

**Q8.** The actual response is `403 Forbidden` without CORS headers. Why does Network show `403` while JavaScript sees `Failed to fetch`? Should `403` be changed to `200`?

**Q9.** The client needs to read `ETag` to send `If-Match`. Do you need `Access-Control-Allow-Headers: ETag` or `Access-Control-Expose-Headers: ETag`?

**Q10.** A client sends `Authorization` on a cross-origin `GET`. Why might the browser send a preflight even though `GET` is normally simple?

**Q11.** A public API only returns product catalogs, uses no cookies, and is intentionally readable by all web origins. May it use `Access-Control-Allow-Origin: *`?

**Q12.** An API reflects any `Origin` and enables credentials. Why is that dangerous even though the API still enforces authentication?

**Q13.** A shared cache stores User A's response by URI and serves it to User B. Does `Vary: Origin` fix this leak?

**Q14.** An API has valid CORS, yet a user can change `/orders/ord_1` to `/orders/ord_2` and read the data. What vulnerability class is this?

**Q15.** A client sends `POST` to create an order, the response hits a CORS error, and client code assumes the request never ran and immediately retries. What is the risk?

**Q16.** An endpoint returns `429 Too Many Requests`. The frontend tries to read `Retry-After` but `response.headers.get("Retry-After")` returns `null` even though Network shows the header. What is likely missing?

**Q17.** The frontend runs on a valid origin, yet the browser blocks cookies under third-party policies. Will raising `Access-Control-Max-Age` fix authentication?

**Q18.** An internal worker calls the API directly with no `Origin`. Must it fake an `Origin` to pass CORS? How should the system protect that endpoint?

### Answers and Explanations

1. **No**—under CORS the response cannot be read by JS. The `GET` may **have reached and been processed by the server**; the failure occurs when the browser enforces response-read permissions.
2. **No.** CORS only states whether the frontend origin may read the response under browser rules; the server must enforce ownership/tenant/action checks.
3. The `OPTIONS` preflight must succeed before the actual `PATCH` is sent. Separate the **CORS preflight handler ahead of actual-request auth**; do not require bearer tokens on preflight.
4. **No.** Credentialed CORS responses disallow wildcard `*`. Return a matching specific origin plus `Access-Control-Allow-Credentials: true`, paired with proper cookie settings.
5. **No**—different hosts mean cross-origin. They may be same-site for cookie policies; **site and origin are distinct concepts**.
6. **No.** Non-browser callers set `Origin` freely; identity must come from tokens, sessions, mTLS, or signatures plus resource permissions.
7. **No.** Certain requests can still be sent and trigger side effects; implement CSRF defenses and server-side auth/authorization.
8. The browser prevents JavaScript from reading the HTTP error because CORS headers are missing. **Keep `403`** when unauthorized and add appropriate CORS headers for allowed origins.
9. **`Access-Control-Expose-Headers: ETag`** so JS can read the **response header**. `Access-Control-Allow-Headers` is for request headers.
10. Because `Authorization` is not a CORS-safelisted request header; the browser must preflight it even though `GET` is a safelisted method.
11. **Yes**, when public readability is intentional and credentialed CORS is unneeded. Rate limits and sensitive data protection are still required.
12. Any site may be allowed by the browser to read credentialed responses whenever cookies are sent, expanding exposure—especially with session auth. Use exact allowlists, auth, authz, and CSRF checks.
13. **No.** `Vary: Origin` does not isolate by user or tenant. Use safe cache policies, proper scope/keys, or disable shared caching on private data.
14. **BOLA/IDOR**, missing object-level authorization. Fix this in service/data authorization, not CORS.
15. **May create duplicate orders** because the actual `POST` may already have committed. Use idempotency keys or reconciliation lookups before retrying.
16. Likely missing **`Access-Control-Expose-Headers: Retry-After`** on the CORS response. The header appears in Network yet remains hidden from JS.
17. **No.** `Max-Age` caches preflights; it does not override `SameSite`/third-party cookie policies or session auth.
18. **No.** Internal workers are outside browser SOP/CORS; protect with machine identity authentication, scope/tenant/resource checks, TLS/network controls, and quotas.

## 27. End-of-Lesson Checklist

- [ ] Clearly distinguished **CORS**, **authentication**, **authorization**, and **CSRF protection** in documentation.
- [ ] Understand origin as scheme + host + port; **same-site** does not mean **same-origin**.
- [ ] Never use `Origin` or CORS allowlists as proof of identity or resource permission.
- [ ] Every sensitive endpoint verifies credentials, action, resource ID, tenant, and writable fields.
- [ ] CORS allowlists are explicit per environment; never reflect arbitrary origins.
- [ ] Never combine `Access-Control-Allow-Origin: *` with credentialed responses requiring `credentials: include`.
- [ ] `OPTIONS` CORS preflight is handled cleanly ahead of actual auth with zero business side effects.
- [ ] `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` reflect methods/headers browsers truly support.
- [ ] Actual responses carry valid CORS headers, including `401`/`403`/`404`/`429`/`5xx` errors frontends must read.
- [ ] `Access-Control-Expose-Headers` includes `ETag`, `X-Request-ID`, and `Retry-After` when needed by JS.
- [ ] Cookie-based APIs configure `credentials`, `SameSite`/`Secure`/`HttpOnly`, and appropriate CSRF defenses.
- [ ] Avoid permitting `Origin: null` or wildcard subdomains without threat-model review.
- [ ] Include `Vary: Origin` when CORS responses depend on `Origin`, appending rather than overwriting existing `Vary` values.
- [ ] Caches never leak data across users/tenants/permissions; preflight caches stay distinct from entity caches.
- [ ] Auth middleware, gateways, CDNs, and error handlers never emit missing or conflicting CORS headers.
- [ ] Never change `401`/`403` to `200` just to silence frontend "CORS errors."
- [ ] Never treat CORS errors as proof a `POST`/`PATCH` did not execute; retries use idempotency/reconciliation.
- [ ] Tested in real browsers across preflight, credentials, error responses, and multiple origins.
- [ ] Tested via cURL/partner/mobile clients to verify **spoofed `Origin` headers cannot bypass auth/authorization**.
- [ ] Independent abuse protections exist: input validation, rate limits, quotas, concurrency controls, monitoring, and TLS.

**Conclusion:** **CORS is not an authentication or authorization system.** CORS lets browsers decide which origin's JavaScript may read cross-origin responses, alongside preflight, credential, and exposed-header rules. **Authentication** confirms who the caller is; **authorization** governs what the caller may do to which resources; **CSRF protection** prevents abusing automatically sent browser credentials. A secure API enforces every one of these boundaries independently on the server and verifies them across both browsers and non-browser clients to safeguard data, business integrity, and integration reliability.
