# Credentialed Requests and `Access-Control-Allow-Credentials`

A page at `https://app.example.test` wants to call the API `https://api.example.test/account/me` using a login session cookie. The developer writes:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
console.log(await response.json());
```

The server returns JSON normally, yet the browser reports a CORS error if the response says:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

**Why?** For Fetch with **credentials mode `include`**, ACAO **cannot be wildcard `*`**. The server must grant CORS permission to a **specific origin**, while returning **`Access-Control-Allow-Credentials: true`** when allowing JavaScript to read the credentialed response. Valid CORS **does not replace** authentication, authorization, and cookie policies.

This lesson belongs to the **Origins and CORS** chapter in the **HTTP request–response fundamentals** module. We will trace the complete journey from URL, method, request headers, body, preflight, status, and response headers through cookie policies, caching, redirects, HTTP/2/3, gateways, and transport errors.

> **Core point:** `credentials: 'include'` is a browser-side request for **credentials mode**. `Access-Control-Allow-Credentials: true` (**ACAC**) is a response header telling the browser **the server permits sharing a credentialed CORS response**, when ACAO and other conditions match. They **do not prove the user is logged in**, nor do they grant access permissions on resources.

## 1. Four questions that must not be merged into one

For a request carrying credentials, always separate:

| Question | Mechanism answering it | Who enforces? |
|---|---|---|
| Does the browser **send cookies/credentials** to the API? | Fetch credentials mode, cookie attributes, browser policies | Browser |
| Does the browser **let JavaScript read the cross-origin response**? | ACAO, ACAC, and CORS check | Browser |
| Is that credential **valid**? | Session/token verification, authentication | Server |
| Is the caller **permitted to act on the resource**? | Authorization, CSRF protection, validation, business rules | Server |

**ACAC relates only to the second question.** It does not make an expired cookie valid, does not grant an admin role, does not guarantee the browser sent a cookie, and has no browser-CORS effect on a server-side HTTP client like Java `HttpClient`.

### Simplified flow diagram

```mermaid
flowchart TD
    A["Frontend calls Fetch to API"] --> B{"Same origin?"}
    B -->|"Yes"| C["Same-origin credentials mode and auth/cookie policy"]
    B -->|"No"| D["Cross-origin: apply mode/CORS and cookie policy"]
    D --> E{"Request requires preflight?"}
    E -->|"Yes"| F["Standard OPTIONS without credentials"]
    F --> G["Server allows Origin/Method/Headers; ACAC if needed"]
    G --> H["If preflight passes: main request"]
    E -->|"No"| H
    H --> I["Server checks auth, permissions, CSRF, validation"]
    I --> J["Actual response with appropriate ACAO/ACAC"]
    J --> K{"Browser CORS check passes?"}
    K -->|"Yes"| L["JS can read Response"]
    K -->|"No"| M["JS receives no readable Response"]
    C --> I
```

This diagram is a **conceptual model**, not the exact middleware order of every network stack or framework. A request may have caused side effects before JavaScript learns the CORS response failed.

## 2. Origin is scheme + host + port, not site

`Origin` of an HTTP(S) URL is defined by:

> **(scheme, hostname, effective port)**.

| Page | API | Same-origin? | Consequence |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/api` | **Yes** | CORS not needed for normal same-origin Fetch |
| `https://app.example.test` | `https://app.example.test:443/api` | **Yes** | 443 is the HTTPS default port |
| `https://app.example.test` | `https://api.example.test` | **No** | Different hostname |
| `https://app.example.test` | `http://app.example.test` | **No** | Different scheme |
| `https://app.example.test` | `https://app.example.test:8443` | **No** | Different port |
| `http://localhost:5173` | `http://localhost:8080` | **No** | Dev frontend and API on different ports |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **No** | Different host |

**Same-site does not mean same-origin.** `https://app.example.test` and `https://api.example.test` can belong to the same *schemeful site*, yet remain **cross-origin**. This is especially important: **`SameSite=Lax`/`Strict` cookies can be valid in a same-site request to another subdomain**, while Fetch by default **does not send cookies cross-origin** unless credentials mode is changed.

### Origin contains no path or query

```text
Page: https://app.example.test/dashboard?tab=billing#main
Origin: https://app.example.test

API: https://api.example.test/account/me
API origin: https://api.example.test
```

Therefore, the exact ACAO for a request initiated from the page above is:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Not `https://app.example.test/dashboard` or `https://example.test`.

## 3. What do "credentials" in Fetch include?

In the Fetch context, relevant **credentials** can include:

- **HTTP cookies**, such as a `sid` cookie for a session.
- **HTTP authentication entries**, e.g. browser-managed HTTP authentication credentials.
- **TLS client certificates** in systems using mutual authentication.

These credentials can be handled by browsers depending on policy and environment. **Do not confuse credentials mode with a single HTTP header.**

### `Authorization` explicitly set by JavaScript is a separate case

```js
await fetch('https://api.example.test/private', {
  headers: {
    Authorization: 'Bearer <access-token>'
  }
});
```

This snippet has an **application-supplied `Authorization` request header**. It usually triggers **CORS preflight** because the header name is not safelisted. However, **do not assume every request with `Authorization` uses `credentials: 'include'`**, nor treat ACAC as proof that the bearer token is valid.

*Technical note:* Fetch credentials mode governs browser-managed credentials and `Set-Cookie` handling; an application **explicitly attaching `Authorization`** follows separate header/request rules. Therefore inspect **both the credentials mode and the actual request headers**, rather than looking merely at the word "token".

## 4. Three `credentials` values in JavaScript Fetch

For `fetch()`, the three main values are:

| Value | Basic meaning | When commonly used? |
|---|---|---|
| **`omit`** | Do not send browser-managed credentials; do not use response to accept credentials under this mode | Public APIs, requests intentionally avoiding cookies/sessions |
| **`same-origin`** | Send/accept credentials under this mode when the request is same-origin; **Fetch default** | Frontend and API share the same origin |
| **`include`** | Permits credentials even on cross-origin requests when other rules permit | Cross-origin API using session cookies/eligible credentials |

### Example with the same API URL, three modes

```js
const url = 'https://api.example.test/account/me';

await fetch(url, { credentials: 'omit' });
await fetch(url, { credentials: 'same-origin' }); // fetch default
await fetch(url, { credentials: 'include' });
```

If the page is at `https://app.example.test`, API `https://api.example.test` is **cross-origin**. Only the third call **explicitly allows the browser to send cross-origin cookies** when cookie policies permit. That **does not guarantee a cookie actually exists or is sent**.

### There is no `same-site` value

```js
// NOT a credentials mode value supported by Fetch:
fetch(url, { credentials: 'same-site' });
```

`same-site` is a cookie/Fetch Metadata concept; **`same-origin`** is the `Request.credentials` value. This is easy to confuse when frontend and API use two subdomains on the same site.

## 5. Same-origin requests: usually no ACAO/ACAC needed

Page and API on the same origin:

```text
Page: https://app.example.test/dashboard
API:  https://app.example.test/api/account/me
```

```js
const response = await fetch('/api/account/me');
console.log(response.status);
```

`fetch()` defaults to `credentials: 'same-origin'`, so valid cookies for the target origin can be sent on same-origin requests. **No ACAO or ACAC configuration is needed solely for same-origin scripts to read the response.**

This **does not eliminate** authentication, authorization, CSRF protection, cookie policy, or rate limiting. Nor should a server treat "same-origin" as "the user is authorized".

## 6. Cross-origin: cookies do not tag along on default Fetch

Frontend:

```text
Page: https://app.example.test
API:  https://api.example.test
Session cookie set by API for api.example.test
```

```js
// Cross-origin request: does not include browser credentials by default.
const response = await fetch('https://api.example.test/account/me');
```

Although `app.example.test` and `api.example.test` may be **same-site**, the Fetch request remains **cross-origin**. With the default `same-origin` mode, the browser does not send cookies/session belonging to the API as included credentials.

To use session cookies in an application designed for cross-origin Fetch:

```js
const response = await fetch('https://api.example.test/account/me', {
  method: 'GET',
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Sending cookies must also clear **Cookie Domain/Path, Secure, SameSite, expiry, cookie partitioning, and privacy controls**.

### Cookies do not automatically force preflight

The `GET` above **usually does not need preflight** just because of `credentials: 'include'` or because the browser sends `Cookie`. Browser-controlled cookies are not like the application arbitrarily adding a non-safelisted author request header.

## 7. What response header is ACAC?

The server may return:

```http
Access-Control-Allow-Credentials: true
```

**`Access-Control-Allow-Credentials`** tells the browser **the server permits the browser to expose a credentialed CORS response** when requested from an eligible origin. With credentials mode `include`, the browser checks:

1. Does `Access-Control-Allow-Origin` have **one specific serialized origin** matching the initiating `Origin`?
2. Does `Access-Control-Allow-Credentials` have the exact value **`true`**?
3. Are other CORS conditions, including preflight if any, satisfied?

### The valid value is `true`

```http
Access-Control-Allow-Credentials: true
```

Do not use:

```http
Access-Control-Allow-Credentials: false
```

expecting the browser to treat it as "deny credentials" as a standard syntax flag. Under CORS, **`true` is the meaningful allowance token**; if not permitting credentialed CORS, servers generally **omit the header** or withhold CORS permission. `True`, `TRUE`, `1`, and other variants do not substitute for this exact value.

### ACAC is not a request header

```http
# WRONG DIRECTION: Client does not request permission by setting this header.
Access-Control-Allow-Credentials: true
```

ACAC is a **server response header**. The client selects credentials mode via Fetch options, while the browser evaluates the server response.

## 8. GET flow with cookies: no preflight yet ACAC still required

JavaScript:

```js
const response = await fetch('https://api.example.test/account/me', {
  method: 'GET',
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
const account = await response.json();
```

The browser can send directly:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
Accept: application/json

```

*The Cookie appears here only if the browser actually holds an eligible cookie and policy permits sending it.*

The server verifies session/permissions and returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"User"}
```

If the browser CORS check passes, JavaScript reads status/body. **No `OPTIONS` is required for this standard safelisted `GET`**; ACAC is still needed on the **actual response** because credentials mode is `include`.

### What if the session is invalid?

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

**CORS can succeed even when authentication fails.** The frontend can read `401` yet cannot access the resource. Design `WWW-Authenticate` appropriate to the real authentication mechanism; the `Bearer` example above illustrates one specific scheme and is not mandatory for cookie-based sessions.

## 9. Why is wildcard ACAO forbidden with credentials mode include?

A misconfigured response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"id":7,"displayName":"User"}
```

When a request uses `credentials: 'include'`, the browser **does not allow scripts to read the response** under CORS with ACAO `*`, even if ACAC is `true`.

The response must be:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

where `https://app.example.test` is an origin **verified and allowed** by the server.

### Even if no cookie was actually sent?

**Still do not use wildcard ACAO for Fetch with credentials mode `include`.** The Fetch CORS check inspects the **credentials mode**, without waiting to observe whether any cookie appeared on the wire.

### What if the request is non-include?

For a public API, a request with `credentials: 'omit'` can receive:

```http
Access-Control-Allow-Origin: *
```

and JavaScript can read the response if other rules pass. **ACAC is unnecessary for a non-include CORS request reading public data.** Do not enable ACAC on every endpoint by reflex.

## 10. Table of ACAO + ACAC configurations

Assume the request originates from `https://app.example.test` and has no other CORS errors:

| Credentials mode | ACAO | ACAC | Readable by JS? |
|---|---|---|---|
| `omit` | `*` | Absent | **Possibly** |
| `same-origin` with cross-origin request | `*` | Absent | **Possibly** |
| `include` | `*` | `true` | **No** |
| `include` | `*` | Absent | **No** |
| `include` | `https://app.example.test` | `true` | **Possibly** |
| `include` | `https://app.example.test` | Absent | **No** |
| `include` | `https://app.example.test` | `false` | **No** |
| `include` | `https://app.example.test` | `True` | **No** |
| `include` | `https://api.example.test` | `true` | **No**, wrong source origin |
| `include` | `https://example.test` | `true` | **No**, different hostname |
| `include` | `http://app.example.test` | `true` | **No**, different scheme |
| `include` | `https://app.example.test:8443` | `true` | **No**, different port |
| `include` | Two comma-separated origins | `true` | **No**; ACAO does not accept such a list |

**"Possibly"** means **only the ACAO/ACAC conditions align**; the request must still clear CORS preflight when needed, redirect rules, network security, and backend authentication/authorization.

## 11. Why not reflect every `Origin` with ACAC?

Dangerous pseudo-code:

```js
// DO NOT USE: lets any website read credentialed responses.
res.setHeader('Access-Control-Allow-Origin', req.headers.origin);
res.setHeader('Access-Control-Allow-Credentials', 'true');
```

If a server echoes arbitrary `Origin` values and returns ACAC `true`, an untrusted website can be allowed by the browser to **read responses carrying cookies/sessions** under matching cookie and request conditions.

### Exact-origin allowlist

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function applyCorsForTrustedOrigin(req, res) {
  const origin = req.headers.origin;
  if (typeof origin !== 'string' || !allowedOrigins.has(origin)) return;

  res.setHeader('Access-Control-Allow-Origin', origin);
  res.setHeader('Access-Control-Allow-Credentials', 'true');
  res.setHeader('Vary', 'Origin');
}
```

This is **illustrative pseudo-code**, not production middleware: you must also preserve existing `Vary` values, parse/canonicalize `Origin`, handle preflight, error paths, caching, multiple headers, ports, and reverse proxies.

Do not use:

```js
// WRONG: substring containing domain does not verify ownership/trust.
origin.includes('example.test')

// WRONG: can accept unfamiliar hostnames or ignore scheme/port.
origin.endsWith('example.test')
```

**Sharing a parent domain does not imply equal trust levels.** Compromised subdomains, staging environments, or tenant-controlled domains can turn a suffix allowlist into an overly permissive hole.

## 12. Cookie Domain, Path, Secure, SameSite, and HttpOnly

An API response may send:

```http
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Key attributes:

| Attribute | Role | Relation to credentials/CORS |
|---|---|---|
| **`Domain`** | Hostname/domain scope where cookie is sent | Not an origin, contains no port |
| **`Path`** | Path scope for sending cookie | Does not replace auth security boundaries |
| **`Secure`** | Sends cookie over secure connections per browser rules | Important for HTTPS and `SameSite=None` |
| **`HttpOnly`** | Prevents `document.cookie` from reading this cookie | Does not stop the browser from sending the cookie on requests |
| **`SameSite=Strict`** | Restricts cookie to same-site contexts | Does not turn cross-origin into same-origin |
| **`SameSite=Lax`** | Same-site policy plus certain eligible top-level navigations | Cross-site subresource Fetch generally gets no cookie from Lax |
| **`SameSite=None`** | Permits cookie in certain cross-site contexts when other conditions hold | Typically requires `Secure`; still subject to third-party policies |
| **`Max-Age`/`Expires`** | Determines lifetime | An expired cookie cannot be "revived" by ACAC |
| **`Partitioned`** | Partitioned cookie mechanism when browser supports it | Does not guarantee identical compatibility/behavior across all browsers |

### Host-only cookies and Domain cookies

A cookie set by `api.example.test` **without `Domain`** is a host-only cookie. The browser can send it to `api.example.test` under matching conditions, even when the initiating page is `app.example.test`.

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

If set with:

```http
Set-Cookie: sid=abc; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

the cookie has a broader domain scope and **can reach eligible subdomains**. Do not broaden `Domain` unless necessary; consider sibling-subdomain risks and cookie tossing.

### Cookies do not partition by port like SOP

`http://localhost:5173` and `http://localhost:8080` are **different origins** due to ports, yet cookie scoping does not use ports the way SOP does. When debugging localhost, inspect full `Domain`, `Path`, and cookie store rather than concluding "different ports mean cookies cannot be shared".

## 13. SameSite: cross-origin can still be same-site

Example:

```text
Page: https://app.example.test
API:  https://api.example.test

Cross-origin: yes, different hostnames.
Schemeful same-site: potentially yes, same https and registrable domain.
```

For a cookie scoped to `api.example.test`, `SameSite=Lax` or `SameSite=Strict` **can still be sent in a same-site Fetch** if other conditions match, even though the page and API are different origins. **Fetch still requires `credentials: 'include'`** to explicitly send browser-managed cookies cross-origin.

Conversely:

```text
Page: https://partner.example.org
API:  https://api.example.test

Cross-origin: yes.
Cross-site: typically yes.
```

A `SameSite=Lax`/`Strict` cookie generally **is not sent in a cross-site subresource Fetch**. `SameSite=None; Secure` can be designed for cross-site cases when browsers permit, yet **third-party-cookie restrictions** can still block it.

### Comparison table

| Page → API relationship | `SameSite=Strict/Lax` cookie | Is CORS needed for cross-origin Fetch? |
|---|---|---|
| Same-origin HTTPS | Can be sent if scope matches | Usually no |
| Same-site HTTPS, different subdomain | Can be sent when `credentials: 'include'` and scope matches | **Yes** |
| Cross-site HTTPS | Usually not in subresource Fetch | **Yes** |
| Different scheme HTTP ↔ HTTPS | Schemeful site may differ | CORS by origin, plus mixed-content/TLS constraints |

**SameSite is not an exact origin check**, and **ACAC cannot force browsers to ignore SameSite**.

## 14. Cross-site cookies and browser restrictions

Suppose a partner frontend at `https://partner.example.org` calls `https://api.example.test`:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Even if the API returns:

```http
Access-Control-Allow-Origin: https://partner.example.org
Access-Control-Allow-Credentials: true
```

cookies **still might not be attached** because:

- Cookie `SameSite` disallows cross-site subresource contexts.
- Cookie lacks `Secure` when policy requires HTTPS.
- Browser blocks or partitions third-party cookies.
- Cookie expired, was cleared, or mismatched Domain/Path.
- Request did not actually go to the expected host/protocol, e.g. after a redirect.

**ACAC is a condition for CORS response visibility, not a way to bypass privacy controls.**

### Do not treat cookie partitioning as CORS permission

Partitioned cookies/CHIPS address certain state scenarios in third-party contexts; they **do not open cross-origin response reading**. CORS ACAO/ACAC still must be evaluated separately.

## 15. `Set-Cookie`: receiving cookies differs from JS reading cookies

A login response might return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"message":"Signed in"}
```

Frontend:

```js
const response = await fetch('https://api.example.test/login', {
  method: 'POST',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'learner', password: '<password>' })
});

console.log(response.status);
console.log(response.headers.get('Set-Cookie')); // null in browser Fetch
```

**`Set-Cookie` is a forbidden response-header name** in browser Fetch. JavaScript **cannot read `Set-Cookie` from `Response.headers`**, even if the API adds:

```http
Access-Control-Expose-Headers: Set-Cookie
```

Whether the browser **accepts/stores the cookie** is a separate process governed by credentials mode, CORS, and cookie policies. Do not conclude "the cookie wasn't saved" merely because `response.headers.get('Set-Cookie') === null`.

### Where to inspect cookies?

In DevTools, check **Network → Cookies** or **Application/Storage → Cookies** (section names vary by browser). Inspect **blocked/excluded reasons**, Domain, Path, SameSite, Secure, HttpOnly, and actual cookie storage state.

Never advise **removing `HttpOnly`** so JavaScript can read session IDs; `HttpOnly` is an important defense and does not solve CORS.

## 16. Does preflight send cookies?

**Standard CORS preflight `OPTIONS` does not send credentials**, even when the main request uses `credentials: 'include'`. The browser asks for **policy on the intended method and request headers**, rather than sending bodies or session cookies to request business authorization.

Example main request:

```js
await fetch('https://api.example.test/account/settings', {
  method: 'PUT',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': '<csrf-token>'
  },
  body: JSON.stringify({ theme: 'dark' })
});
```

Browser may first send:

```http
OPTIONS /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

There is no `Cookie: sid=...` and **no CSRF token value** in `Access-Control-Request-Headers`, since that header lists only **intended field names**.

### Implementation exceptions

Some browsers historically had inconsistent behavior regarding **TLS client certificates** during preflight. Do not design systems assuming preflight definitely carries cookies/tokens/client certificates; the standard Fetch/CORS model remains a **policy pre-check** before the actual request.

## 17. Preflight response for a credentialed request

The server evaluates:

- Is `Origin: https://app.example.test` in the allowlist?
- Is `PUT` permitted by CORS policy on this route?
- Are `content-type` and `x-csrf-token` permitted as request header names?
- Does the API support **credentialed CORS** for that origin?

If yes:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**The preflight response also needs ACAO/ACAC policies matching the credentialed actual request.** `204 No Content` is common, yet insufficient if ACAO, ACAM, ACAH, or ACAC is invalid.

### Main request after preflight

```http
PUT /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
X-CSRF-Token: <csrf-token>
Content-Type: application/json

{"theme":"dark"}
```

The server validates session, CSRF token, permissions, and data before processing:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"theme":"dark"}
```

**ACAC must also be evaluated on the actual response.** Preflight passing **does not replace the CORS check on the business response**, nor does it guarantee `PUT` will succeed.

## 18. Why shouldn't auth middleware block preflight improperly?

A common anti-pattern:

```text
OPTIONS /account/settings
  -> Authentication filter requires Cookie: sid=...
  -> No cookie
  -> 401 Unauthorized
  -> Browser never sends main PUT
```

Preflight typically carries no credentials; therefore, security filters/gateways must **handle OPTIONS preflight per CORS policy** before enforcing business session checks.

That **does not mean "allow every OPTIONS from every origin"**:

- Return CORS permission only for **configured allowed origins/methods/header names**.
- Do not run data-mutating controllers on preflight.
- Do not leak account data in `OPTIONS` responses.
- The actual request must still pass **authentication, authorization, CSRF, and validation**.

**Never turn off authentication, CSRF, or open the whole API just to resolve a CORS error.** Fix middleware ordering and policy instead.

## 19. `Authorization` bearer token is not a cookie session

A frontend might use a bearer token instead of cookies:

```js
const response = await fetch('https://api.example.test/private/report', {
  method: 'GET',
  headers: {
    Authorization: 'Bearer <access-token>',
    Accept: 'application/json'
  }
});
```

Things to distinguish:

| Aspect | Cookie session | Bearer token in `Authorization` sent by JS |
|---|---|---|
| Where does the credential live? | Browser cookie store | Variable/app state or application token source |
| How sent on cross-origin Fetch | Usually needs `credentials: 'include'` and matching cookie policy | Application explicitly sets `Authorization` |
| Triggers CORS preflight on its own? | **Not from cookie alone** | **Usually yes** because `Authorization` is not safelisted |
| What must the server do? | Verify session and permissions | Verify token, scopes, audience, and permissions |
| Typical risk | CSRF with ambient cookie; session theft | Token exfiltration/XSS; wrong scope/audience |
| Does ACAC always have to be enabled? | If cross-origin Fetch uses mode include and needs to read response: **yes** | **Not automatically**; check actual credentials mode |

### Preflight flow for a bearer token

```http
OPTIONS /private/report HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Permitting the `Authorization` header name in preflight does not mean the token has been verified.** The browser only sends the token **on the actual request** after preflight passes.

### Do not infer CORS credentials mode from the presence of Bearer

A request carrying `Authorization` **does not mean** `credentials: 'include'` is enabled. Do not turn on ACAC automatically just because the token is called a "credential". The CORS check for wildcard/ACAC uses the **Fetch credentials mode**, whereas backend authentication handles the **token in the HTTP request** via a separate mechanism.

If the request uses credentialed mode `include`, exact ACAO + ACAC `true` must hold regardless of the auth mechanism.

## 20. Auth tokens differ from credentialed browser responses

Suppose an API serves data using a bearer token, and the server emits:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json

{"report":"..."}
```

A Fetch request in a **non-include credentials mode** can read the response with a matching ACAO without needing ACAC to satisfy the **CORS credentials condition**. Yet if the frontend intentionally uses:

```js
await fetch('https://api.example.test/private/report', {
  credentials: 'include',
  headers: {
    Authorization: 'Bearer <access-token>'
  }
});
```

then the browser requires **ACAC `true`**, regardless of whether backend auth relies on a bearer token rather than a session cookie.

### Why shouldn't wildcards be used for private data?

A bearer-protected API should not carelessly return wildcard ACAO just because browser Fetch in non-include mode accepts wildcards. Opening ACAO to all origins allows **any JavaScript origin holding a valid credential** to be permitted by the browser to read the response. Depending on the threat model, this can exceed intended trust; evaluate origin policy separately alongside token verification.

**CORS is not auth**: someone with a valid token in a non-browser HTTP client can also call the API directly if the network allows, regardless of ACAO.

## 21. Logging in and receiving a cross-origin session cookie

Suppose frontend and backend are designed for session cookies:

```text
Frontend: https://app.example.test
Login:    https://api.example.test/login
```

Frontend:

```js
async function login(username, password) {
  const response = await fetch('https://api.example.test/login', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password })
  });
  if (!response.ok) throw new Error('Login HTTP ' + response.status);
  return response.json();
}
```

`Content-Type: application/json` usually causes the cross-origin POST to require preflight:

```http
OPTIONS /login HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type

```

Server returns preflight:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Then the browser sends the JSON POST; the API verifies the password, applies rate limits, and creates a session if valid:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"signedIn":true}
```

Why `SameSite=Lax` in this example? **These two HTTPS subdomains can be same-site.** For a genuinely **cross-site** frontend, the cookie may need `SameSite=None; Secure` and remains subject to third-party-cookie restrictions. Never copy cookie attributes without verifying site relationship and trust model.

**Login is a sensitive operation and can involve login CSRF.** Depending on architecture, source validation, CSRF/rate limiting/captcha, or other measures are required. CORS headers do not solve those risks on their own.

## 22. Handling `401 Unauthorized` and `403 Forbidden` with ACAC

Suppose the session expired:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

A frontend with `credentials: 'include'` can read `response.status === 401` when the CORS check passes. **ACAC does not certify the session is valid**; it only lets the browser expose the response to JS.

If the user is authenticated yet lacks permission:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Access denied","status":403}
```

`401` typically relates to **authentication**; `403` relates to **denial by permission/policy**. Neither status is a "CORS failure" code.

### If the error response lacks ACAO/ACAC

The browser may **provide no readable `Response`** to JavaScript; `fetch()` can reject while Network or gateway logs show the real `401`/`403`. **Do not change `401` to `200` or remove auth to fix a CORS error.**

### `WWW-Authenticate`

With an appropriate HTTP authentication scheme, a `401` response may include:

```http
WWW-Authenticate: Bearer realm="api"
Access-Control-Expose-Headers: WWW-Authenticate
```

`WWW-Authenticate` is not among CORS-safelisted response headers, so it **may need to be exposed** if the frontend needs to read challenge details. Never put tokens/secrets in error messages.

## 23. `Access-Control-Expose-Headers` with credentials

An API response may contain:

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: req-429
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit reached","status":429}
```

Frontend:

```js
const response = await fetch('https://api.example.test/account/activity', {
  credentials: 'include'
});
console.log(response.status);
console.log(response.headers.get('Retry-After')); // "30" if exposed
```

`Access-Control-Expose-Headers` lets JavaScript read non-safelisted **response header names** such as `Retry-After`, `ETag`, `Location`, `Content-Disposition`, or `X-Request-ID` when needed.

### Wildcard `*` does not expose all headers with include

```http
Access-Control-Expose-Headers: *
```

Under Fetch, with **credentials mode `include`**, `*` in Expose-Headers **does not have wildcard meaning**; it is treated as a literal header name. To read `Retry-After` or `ETag`, **list them explicitly**.

**`Set-Cookie` remains unreadable**, even when listed in Expose-Headers or wildcard. Do not confuse exposing response fields with permitting sending request fields.

## 24. ACAM, ACAH, and wildcards with credentials

For a preflight of a PUT carrying a CSRF token:

```http
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token
```

The server should return explicit lists:

```http
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
```

When **credentials mode is `include`**, `*` characters in `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` **do not act as wildcards for all methods/headers**. Therefore do not rely on:

```http
Access-Control-Allow-Methods: *
Access-Control-Allow-Headers: *
```

expecting the browser to let credentialed requests through. Declare **explicit methods/header names** matching the route. `Authorization` is also a header name that must be **explicitly allowed** in critical cases; do not rely on wildcards.

### Distinguishing `Access-Control`-prefixed headers

| Header | Request/response | Purpose |
|---|---|---|
| `Origin` | Request | Initiating origin |
| `Access-Control-Request-Method` | Preflight request | Intended method |
| `Access-Control-Request-Headers` | Preflight request | Intended header names |
| `Access-Control-Allow-Origin` | Response | Origin permitted by CORS |
| `Access-Control-Allow-Credentials` | Response | Permits credentialed CORS response when other conditions pass |
| `Access-Control-Allow-Methods` | Preflight response | Methods for CORS |
| `Access-Control-Allow-Headers` | Preflight response | Request header names for CORS |
| `Access-Control-Max-Age` | Preflight response | Cache preflight result |
| `Access-Control-Expose-Headers` | Actual response | Response header names JS may read |

**ACAM/ACAH are not needed on every actual GET response** solely for JavaScript to read JSON, yet **ACAO/ACAC must match the credentials mode**.

## 25. `Origin: null`, missing Origin, and spoofed Origin

Three cases must not be treated identically:

```http
Origin: https://app.example.test
```

```http
Origin: null
```

and requests **without `Origin`**.

| Case | Meaning / warning |
|---|---|
| Specific origin | Browser/client states initiating origin |
| `Origin: null` | Can be an opaque origin such as a sandboxed document; **not trusted by default** |
| Missing `Origin` | Can be due to request type or non-browser client; **do not infer same-origin** |

### `Access-Control-Allow-Origin: null` with ACAC is dangerous

If the API returns:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

distinct opaque contexts serializing to `null` can fall within the readable response scope when credentials conditions match. This is usually far too broad for account data. **Do not allow `null` by default.**

### Non-browser clients can spoof Origin

`curl`, Java `HttpClient`, or another backend system can set `Origin: https://app.example.test` itself. Therefore, an **Origin allowlist is a browser CORS policy**, not a request-origin signature or substitute for session/token verification.

## 26. CORS and CSRF: credentialed requests need a separate defense layer

CSRF happens when an untrusted website can cause a browser to send a request carrying **ambient credentials** such as session cookies, causing unintended data changes.

### HTML forms can send POST without preflight

```html
<form action="https://account.example.test/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Submit</button>
</form>
```

A browser can submit a form POST under eligible conditions **without a CORS preflight like Fetch PUT/JSON**. The server may process the side effect before the browser stops the external page from reading the response. **Omitting ACAO/ACAC does not protect all write operations.**

### CSRF policies to consider

| Layer | Role |
|---|---|
| **CSRF token** | Binds write operations to a valid session/flow |
| **`Origin`/`Referer` verification** | Rejects untrusted initiating sources, handling missing/null explicitly |
| **`SameSite` cookie** | Restricts certain cookie cases in cross-site contexts |
| **`Sec-Fetch-Site`** and Fetch Metadata | Supporting signal of same-origin/same-site/cross-site context |
| **Authentication** | Validates session/token |
| **Authorization** | Checks user permissions on the resource |
| **CORS** | Controls browser cross-origin response reads and preflight when needed |

**Same-site does not mean equal trust.** A compromised sibling subdomain can still initiate **same-site yet cross-origin** requests; `SameSite=Strict` does not necessarily stop all same-site sources.

### CSRF token in a custom request header

```js
await fetch('https://api.example.test/account/settings', {
  method: 'POST',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': '<csrf-token>'
  },
  body: JSON.stringify({ theme: 'dark' })
});
```

Browsers typically preflight due to JSON and `X-CSRF-Token`, yet **the server must verify the token value on the actual request**. `Access-Control-Allow-Headers` permitting the name `X-CSRF-Token` **does not validate the value**.

## 27. Caching: `Vary: Origin` and personal data

Suppose an API allows only two frontends, and ACAO depends on request Origin:

```text
Origin: https://app.example.test
  -> ACAO: https://app.example.test

Origin: https://admin.example.test
  -> ACAO: https://admin.example.test
```

When there are per-Origin response variants, the server should consider:

```http
Vary: Origin
```

so HTTP caches distinguish the variants. Yet **`Vary: Origin` does not partition responses by user/session**. Accounts A and B can share the same origin, so personal data still needs authentication, authorization, and **appropriate `Cache-Control`**.

### Example account response

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":7,"balance":"redacted-example"}
```

Depending on security policy, `private` or `no-store` may be appropriate; the example combines them to emphasize **not storing sensitive account responses**. Never treat ACAO/ACAC as a guarantee that shared caches cannot leak data.

### Preflight cache differs from HTTP cache

| Header | Effect |
|---|---|
| `Access-Control-Max-Age: 600` | Browser may cache the **CORS preflight result** |
| `Cache-Control: max-age=600` | HTTP response freshness per caching semantics |
| `Vary: Origin` | Cache checks `Origin` when selecting a response variant |
| `ETag` and `If-None-Match` | HTTP conditional requests/revalidation |

**`Access-Control-Max-Age` does not extend session/token validity, does not cache JSON, and does not guarantee the resource remains writable for 600 seconds.**

## 28. Retries, timeouts, and credentialed side effects

Suppose the frontend sends:

```http
POST /orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
Content-Type: application/json

{"productId":42,"quantity":1}
```

The backend finishes creating the order, yet the gateway returns a response **lacking ACAO/ACAC**, or the connection closes before the browser reads the status.

```text
Browser POST /orders → Gateway → Order Service
                                 |
                                 +→ Order #481 saved successfully
Browser sees CORS/network error or HTTP gateway timeout
```

**Do not assume "the request failed in business logic" just because the Fetch Promise rejected.** Blindly retrying `POST` can create duplicate orders. For writes, design **idempotency keys**, outcome-lookup endpoints, transaction semantics, and safe retry policies.

If the server returns `429 Too Many Requests` or `503 Service Unavailable` with `Retry-After`, the frontend can read that header only if the CORS response is valid and the header name is exposed:

```http
Access-Control-Expose-Headers: Retry-After
Retry-After: 30
```

`30` is **30 seconds**, not 30 ms. Retries must consider idempotency/backoff/jitter and server load; CORS headers do not make retries safer.

## 29. Redirects can change the origin and credential handling

Example request to:

```text
https://api.example.test/account/me
    ↓ HTTP redirect
https://api-v2.example.test/account/me
```

The origins of `api.example.test` and `api-v2.example.test` differ. Fetch redirect rules, CORS, cookie scope, and rules for sensitive request headers affect the outcome. Never assume cookies for `api.example.test` are always sent to `api-v2.example.test`, or that the `Authorization` header is preserved across every cross-origin redirect.

### `307`/`308` with sensitive bodies

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/orders
Content-Length: 0

```

When a client follows automatically, `307`/`308` require **preserving the method**; a `POST` with a sensitive body may be re-sent to the new URL per client rules. Redirect only to trusted destinations, and consider `redirect: 'error'` when the app wants to reject redirects upfront.

### Do not assume ACAC on the initial URL is sufficient

Responses along the redirect chain are subject to relevant Fetch/CORS checks; **the destination origin and final actual response** still need proper configuration. DevTools can show multiple hops while JavaScript receives only the final filtered response or an error.

## 30. Reverse proxies, gateways, and HTTP/1.1–HTTP/3

### Dev proxies can make the browser hop same-origin

```mermaid
sequenceDiagram
    participant B as Browser localhost:5173
    participant P as Dev proxy localhost:5173
    participant A as Java API localhost:8080
    B->>P: GET /api/account/me
    Note over B,P: Same-origin to the browser
    P->>A: Proxy GET to API
    A-->>P: HTTP response
    P-->>B: HTTP response
```

If the browser calls `/api/account/me` directly on the frontend origin and a server-side proxy forwards the request to the API, the browser sees **same-origin**; no ACAO/ACAC is needed solely to read that hop. Yet **proxies must handle cookies, forwarding, and security carefully**; never blindly forward credentials to untrusted backends.

If the frontend receives HTTP `302` and **the browser redirects to `localhost:8080`**, that is a **new cross-origin request**, subject to CORS.

### Gateways can emit errors before the Java controller

```text
Browser
  → CDN/WAF
  → API Gateway
  → Spring Security
  → Controller
  → Database/Upstream
```

A gateway can emit `401`, `429`, `502`, or `504` itself; a security filter can emit `403` before the controller. If the frontend should be allowed to read the status/body of those responses, **the layer emitting the response must have appropriate ACAO/ACAC**. A controller CORS annotation does not guarantee every gateway error path carries the right headers.

### HTTP versions do not change CORS rules

HTTP/1.1 request:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>

```

In HTTP/2 and HTTP/3, logical structure uses pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /account/me
origin: https://app.example.test
cookie: sid=<session-cookie>
```

This is a **logical representation**, not a raw frame dump. `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials` preserve the same meaning across HTTP versions. DNS/TCP/TLS/QUIC or stream resets can cause failures with **no HTTP response** for JS to read; never call that a CORS HTTP status.

## 31. Java Spring Web MVC: explicit credentialed CORS configuration

Suppose production:

```text
Frontend: https://app.example.test
API:      https://api.example.test
Auth:     session cookie for API
```

An illustrative Spring Web MVC configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class BrowserCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins(
                "https://app.example.test",
                "https://admin.example.test"
            )
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders(
                "Content-Type", "Authorization",
                "If-Match", "X-CSRF-Token"
            )
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

### Mapping configuration to response headers

| Spring API | HTTP CORS header | Meaning |
|---|---|---|
| `allowedOrigins(...)` | `Access-Control-Allow-Origin` | Allowlisted origins only |
| `allowCredentials(true)` | `Access-Control-Allow-Credentials: true` | Permits credentialed CORS response |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` | Permitted preflight methods |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` | Permitted request header names |
| `exposedHeaders(...)` | `Access-Control-Expose-Headers` | Response header names JS may read |
| `maxAge(600)` | `Access-Control-Max-Age: 600` | Suggested preflight cache duration |

**Do not use `allowedOrigins("*").allowCredentials(true)` as a credentialed CORS configuration.** Specify concrete origins; dynamic origin pattern cases require explicit design and verification of scheme, hostname, port, tenant ownership, and trust.

### CORS does not create sessions or authorize users

The configuration above does not:

- Create session cookies.
- Validate passwords, session expiration, or bearer tokens.
- Set cookie `Secure`/`HttpOnly`/`SameSite` attributes.
- Provide default CSRF protection for all endpoints.
- Decide whether the user may edit `/api/orders/42`.
- Prevent shared caches from storing private data.

Those functions must be enforced independently by the application and security layers.

## 32. Spring Security: handling CORS before authentication properly

With Spring Security, CORS should be integrated into the security filter chain so `OPTIONS` preflights are not wrongly blocked by authentication middleware.

One way to declare `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SecurityCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        policy.setAllowedHeaders(List.of(
            "Content-Type", "Authorization",
            "If-Match", "X-CSRF-Token"
        ));
        policy.setExposedHeaders(List.of(
            "ETag", "Retry-After", "X-Request-ID"
        ));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

With Spring Security 6, integrate CORS in `SecurityFilterChain` per project setup:

```java
// Illustrative excerpt in HttpSecurity configuration:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization, and CSRF protection
// must still be configured per the API's cookie/session, permission, and data-protection model.
// Never disable them just to make OPTIONS work.
```

**The Spring MVC and Spring Security examples are different approaches for different contexts**, not an instruction to copy both into production and emit duplicate headers. Verify filter ordering, gateway, and controller, and keep **one authoritative source of CORS policy**.

### Tracing a security filter flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway
    participant S as Spring Security/CORS
    participant C as Controller
    B->>G: OPTIONS /api/settings + Origin + ACR*
    G->>S: OPTIONS preflight
    S-->>G: 204 ACAO + ACAC + ACAM + ACAH
    G-->>B: Preflight response
    B->>G: PUT + Cookie + CSRF token + JSON
    G->>S: PUT actual request
    S->>S: Validate session/CSRF/roles
    alt Authorized
        S->>C: Dispatch PUT
        C-->>G: 200 + ACAO/ACAC
        G-->>B: Actual response
    else Rejected
        S-->>G: 401/403 + ACAO/ACAC
        G-->>B: Actual error response
    end
```

The diagram simplifies the layers for clarity. In real applications, CORS headers can be added by the filter/gateway itself after the controller returns a status, rather than necessarily by the controller itself.

## 33. JavaScript Fetch: a client handling HTTP, CORS, and sessions

The frontend cannot definitively tell on its own whether every Fetch rejection is CORS or a network error. The illustrative function below separates **a readable HTTP response** from **having no response readable by JS**:

```js
async function credentialedJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      credentials: 'include',
      headers: {
        Accept: 'application/json',
        ...options.headers
      }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      possibleCauses: ['CORS', 'TLS/DNS', 'CSP', 'mixed content', 'abort', 'network']
    };
  }

  const metadata = {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    retryAfter: response.headers.get('Retry-After'),
    requestId: response.headers.get('X-Request-ID')
  };

  if (response.status === 204) {
    return { kind: 'no_content', metadata };
  }

  if (response.status === 401) {
    return { kind: 'authentication_required', metadata };
  }

  if (response.status === 403) {
    return { kind: 'access_denied', metadata };
  }

  if (!response.ok) {
    return { kind: 'http_error', metadata };
  }

  const type = metadata.contentType || '';
  if (!type.includes('application/json')) {
    return { kind: 'unexpected_content_type', metadata };
  }

  try {
    return {
      kind: 'success',
      metadata,
      data: await response.json()
    };
  } catch {
    return { kind: 'invalid_json_response', metadata };
  }
}
```

Usage:

```js
const result = await credentialedJson(
  'https://api.example.test/account/me'
);

if (result.kind === 'authentication_required') {
  console.log('Valid login flow required');
} else if (result.kind === 'no_readable_response') {
  console.log('Check Network/Console/gateway logs');
} else if (result.kind === 'success') {
  console.log(result.data);
}
```

**This function intentionally does not auto-retry** because a Fetch rejection on `POST`/`PUT` can occur after the backend has processed side effects. Production clients need appropriate idempotency/error telemetry strategies and must avoid logging sensitive details.

### Why not rely solely on `response.ok`?

`response.ok` is true for HTTP **2xx** and false for 4xx/5xx; it **does not indicate CORS**. If the browser rejects CORS, the Promise typically rejects before code ever receives a `response`.

### Reading extra metadata on a credentialed response

If the frontend needs `ETag` and `Retry-After`:

```http
Access-Control-Expose-Headers: ETag, Retry-After, X-Request-ID
```

With `credentials: 'include'`, do not use `Access-Control-Expose-Headers: *` expecting wildcard exposure.

## 34. XMLHttpRequest `withCredentials`

Some codebases use XHR instead of Fetch. When sending a cross-origin request with credentials under XHR:

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', 'https://api.example.test/account/me');
xhr.withCredentials = true;

xhr.onload = () => {
  console.log('HTTP status:', xhr.status);
  console.log('Content-Type:', xhr.getResponseHeader('Content-Type'));
};

xhr.onerror = () => {
  console.log('CORS or network error');
};

xhr.send();
```

**`xhr.withCredentials = true`** expresses the request to send/receive cross-origin credentials in XHR. The server still needs a specific ACAO origin and ACAC `true` for credentialed CORS responses; cookie policies still apply, and `Set-Cookie` still does not become readable by JS.

Do not set `xhr.withCredentials` after the request has already been sent expecting it to retroactively affect preflight/cookies.

### Quick comparison

| Fetch | XMLHttpRequest |
|---|---|
| `credentials: 'include'` | `xhr.withCredentials = true` |
| `response.headers.get('ETag')` | `xhr.getResponseHeader('ETag')` |
| Promise rejects when no readable response exists | `onerror` or relevant event on network/CORS failure |
| CORS-filtered response | Corresponding CORS header filtering |

XHR **cannot bypass** same-origin/CORS restrictions merely because it is an older API.

## 35. `curl`: simulating credentialed requests and preflight

The `example.test` URLs are **illustrative addresses**; substitute authorized test environments only, and never print real session tokens into shared terminal logs.

### Actual GET with Origin and test cookie

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Cookie: sid=demo-session-only' \
  https://api.example.test/account/me
```

If the API allows CORS from the frontend, check that the response contains:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Test user"}
```

**Curl does not enforce browser CORS.** It reads the response even if ACAO/ACAC are absent; manually setting `Origin` and `Cookie` also does not prove the request came from a browser or a valid cookie store.

### Testing invalid wildcard ACAO with credentials

If the API returns:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

`curl` can still print the body, **yet browser Fetch `credentials: 'include'` will not let JS read it**. This is why CORS testing must involve a browser, not only a terminal.

### Simulating preflight for JSON PUT with a CSRF token

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type, x-csrf-token' \
  https://api.example.test/account/settings
```

The response should match:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Do not manually add cookies to preflight just because the main request uses cookies.** The goal here is to check the server's CORS policy response.

### Origin not allowlisted

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://untrusted.example.org' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type' \
  https://api.example.test/account/settings
```

The server must not grant credentialed CORS permission to this origin if untrusted. It may return an HTTP error per policy or omit permitting CORS headers; **a CORS failure has no mandatory fixed `403` HTTP status code**.

## 36. Java `HttpClient`: no browser CORS enforcement

Java 11+ `java.net.http.HttpClient` can inspect HTTP responses:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/account/me"))
            .header("Origin", "https://app.example.test")
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("ACAO: " +
            response.headers().firstValue("Access-Control-Allow-Origin")
                .orElse("(missing)"));
        System.out.println("ACAC: " +
            response.headers().firstValue("Access-Control-Allow-Credentials")
                .orElse("(missing)"));
    }
}
```

This code **sends no cookies**, so if the endpoint requires authentication it may receive `401`. The key point is that **Java `HttpClient` does not enforce browser SOP/CORS** to block Java code from reading the response; it is subject to network, HTTP, TLS, and the server's auth policy.

**Do not use Java/curl results as proof that the browser will definitely send cookies, accept ACAC, or read JSON.** Browsers also enforce Fetch credentials mode and cookie policies.

## 37. DevTools: diagnosing why credentialed Fetch failed

Open **Network**, **Console**, and **Application/Storage → Cookies** in the browser. Follow in order:

| Step | What to inspect | Question |
|---|---|---|
| 1 | **Page origin** | Is the page truly `https://app.example.test` or localhost/another port? |
| 2 | **Request URL** | Which origin is the API? Any redirects? |
| 3 | **Fetch credentials mode** | `omit`, default `same-origin`, or `include`? |
| 4 | **Request Origin** | Did the browser send `Origin` matching the initiating page? |
| 5 | **Request Cookie** | Was the cookie sent? If not, is there a blocked reason? |
| 6 | **Cookie scope** | What are Domain/Path/expiry/Secure/SameSite/partitioning? |
| 7 | **Preflight OPTIONS** | Did it happen because of non-safelisted method/headers? |
| 8 | **Preflight response** | Specific ACAO, ACAC `true`, proper ACAM/ACAH? |
| 9 | **Actual response ACAO** | Exact source origin match, no wildcard? |
| 10 | **Actual response ACAC** | Exact `true`? |
| 11 | **HTTP status** | `200`, `401`, `403`, or gateway error? |
| 12 | **Set-Cookie** | Did the server send it? Did the browser accept or block it per policy? |
| 13 | **Cache controls** | Are `Vary: Origin`, `Cache-Control`/private/no-store right? |
| 14 | **Error path** | Was the response generated by controller, security filter, or gateway? |
| 15 | **Network/CSP** | DNS/TLS/mixed content/CSP/abort/timeout? |

### Symptom A — Login returns `200`, yet cookie is not stored

Check Fetch `credentials: 'include'`, cookie attributes, blocked reasons, ACAO/ACAC, and browser privacy controls. **Do not check `headers.get('Set-Cookie')` and conclude it wasn't saved**; Fetch always filters that name.

### Symptom B — Cookie is sent, yet CORS still fails

Check **wildcard ACAO**, missing ACAC `true`, or mismatched origin/port. A sent cookie **does not prove the CORS check passed**.

### Symptom C — ACAO/ACAC right, yet server still returns `401`

CORS may have succeeded; the session may be expired/invalid, lack permissions, or the wrong cookie was sent. Fix **authentication**, do not keep loosening CORS.

### Symptom D — Preflight gets `401`, PUT never appears

An auth filter may be demanding cookies on `OPTIONS`. Separate preflight handling per policy; never drop session validation on `PUT`.

### Symptom E — GET without OPTIONS, still failing CORS

A `GET` using `credentials: 'include'` may skip preflight. Yet the **actual response still needs exact ACAO + ACAC `true`**.

### Symptom F — First PUT has OPTIONS, next one does not

The browser may be using **preflight cache**. Do not conclude `PUT` became a safelisted method or the system stopped using CORS.

### Symptom G — Fetch rejects after login POST

The server may have created the session/side effect while the response was unreadable due to CORS/network. Before retrying, check the actual state and idempotency/login contract.

### Symptom H — `Set-Cookie` appears in Network, yet JS reads `null`

That is expected behavior: `Set-Cookie` is a **forbidden response-header name**. Inspect cookie store / blocked reasons rather than trying to expose it.

### Symptom I — Fails only in production while dev proxy worked

A dev proxy can make the browser see **same-origin**, bypassing credentialed CORS checks. A production API on another subdomain requires proper ACAO/ACAC, cookie scoping, and security filters.

## 38. 20-scenario decision table

Assume page at `https://app.example.test`, API at `https://api.example.test`, and all unmentioned conditions are normal:

| # | Scenario | Assessment |
|---|---|---|
| 1 | Default `same-origin` Fetch calling cross-origin API | Does not automatically send cross-origin cookies |
| 2 | `omit` Fetch calling public API | Can use ACAO `*` when eligible |
| 3 | `include` Fetch, ACAO `*` + ACAC `true` | **CORS fails** |
| 4 | `include` Fetch, exact ACAO + ACAC `true` | Readable if other CORS conditions pass |
| 5 | `include` Fetch, exact ACAO without ACAC | **CORS fails** |
| 6 | `include` Fetch, ACAC `True` | Not the exact `true` value |
| 7 | `include` Fetch, ACAO is parent domain | Does not match source origin |
| 8 | `include` Fetch, exact ACAO but expired cookie | CORS can pass; authentication still `401` |
| 9 | `include` Fetch, safelisted GET, valid cookie | Usually **no preflight** from cookie alone |
| 10 | `include` Fetch, JSON PUT | Usually requires preflight |
| 11 | Preflight OPTIONS without cookie | Usually **matches the standard model** |
| 12 | OPTIONS `401` due to missing session | Preflight fails; inspect filter |
| 13 | Preflight passes, actual PUT `403` | Passing CORS does not replace authorization |
| 14 | Exact ACAO + ACAC `true`, yet SameSite blocks cookie | CORS does not force sending cookies |
| 15 | Same HTTPS site, different subdomain, valid Lax cookie | Cookie may be sent in `include` mode; CORS still needed |
| 16 | Cross-site Fetch with `SameSite=Lax` | Cookie usually not sent in subresource |
| 17 | ACEH `*` with `include` | Does not expose wildcard; list names explicitly |
| 18 | ACEH `Set-Cookie` | JS still cannot read `Set-Cookie` |
| 19 | `curl` manually sets Origin + Cookie, reads body | Does not prove browser CORS passes |
| 20 | Gateway `500` response lacking ACAC | Browser may not expose status to JS |

## 39. Common misconceptions

| Incorrect claim | Accurate understanding |
|---|---|
| "ACAC `true` makes the browser automatically send cookies." | The browser also evaluates credentials mode and cookie policies. |
| "ACAC authenticates the user." | No; the server performs authentication. |
| "ACAC `true` grants the admin role." | No; authorization is completely separate. |
| "Same-site origins don't need CORS." | Same-site does not mean same-origin. |
| "Fetch has `credentials: 'same-site'`." | Fetch supports `omit`/`same-origin`/`include`, not `same-site`. |
| "Default Fetch sends cookies to all same-site subdomains." | Default `same-origin` does not send browser credentials cross-origin. |
| "`credentials: include` guarantees a cookie exists." | Cookies may be missing, expired, or blocked. |
| "`credentials: include` makes requests preflight automatically." | Credentials mode alone does not force `OPTIONS`. |
| "Credentialed GET always must preflight." | GET with safelisted headers usually needs no preflight. |
| "Preflight must carry the session cookie." | Standard `OPTIONS` preflight sends no credentials. |
| "If preflight lacks cookies, disable all auth." | Only handle `OPTIONS` per CORS policy; the main request still needs auth. |
| "ACAO `*` + ACAC `true` is the best configuration." | Invalid for credentials mode `include`. |
| "Exact-origin ACAO doesn't need ACAC." | With `include`, the browser needs exact ACAC `true`. |
| "`Access-Control-Allow-Credentials: false` is the standard deny value." | Only `true` has allowing meaning; omit the header instead. |
| "`True` and `true` are equivalent." | ACAC requires the exact value `true`. |
| "With the same parent domain, parent-domain ACAO can be used." | ACAO must match the serialized origin. |
| "You can send multiple comma-separated ACAOs." | No; one specific origin or valid wildcard. |
| "Origin in browsers can't be spoofed so the server treats it as a credential." | Non-browser clients can set the header manually. |
| "Allowing ACAO `null` by default is safe." | Distinct opaque origins can all serialize to `null`. |
| "Bearer `Authorization` automatically means Fetch `include`." | Token headers and credentials mode are two separate checks. |
| "ACAH `Authorization` means the token is valid." | Only permits the header name in preflight; backend verifies the token. |
| "`SameSite=Lax` means never sent cross-origin." | Can be cross-origin **yet same-site** with an eligible cookie. |
| "`SameSite=None` always forces browsers to send third-party cookies." | Privacy/partitioning rules can still block it. |
| "Cookies are separated by port like SOP." | Cookie scope does not use ports like origins do. |
| "`HttpOnly` prevents the browser from sending cookies." | `HttpOnly` prevents JS reading via `document.cookie`; the browser can still send them. |
| "Exposing `Set-Cookie` lets JS read session IDs." | `Set-Cookie` remains a forbidden response-header name. |
| "CORS stops all CSRF." | Requests can cause side effects even if the browser blocks reading the response. |
| "OPTIONS passing means PUT updated the DB." | Preflight only queries policy; the main `PUT` may not even have been sent. |
| "`401` after OPTIONS pass is a CORS error." | Likely an authentication failure on the actual request. |
| "`403` after OPTIONS pass is an ACAO error." | Likely authorization; status is readable if CORS is valid. |
| "`Vary: Origin` protects account data." | `Vary` only helps caches pick variants, not auth/permissions. |
| "`Access-Control-Max-Age` keeps the session alive for 10 minutes." | It caches preflight, not session TTL. |
| "`no-cors` fixes credentialed CORS." | Opaque responses do not let JS read real body/status. |
| "Curl succeeding proves the browser will have cookies." | Curl does not enforce Fetch credentials/cookie policies like browsers. |
| "HTTP/3 removes ACAC rules." | CORS semantics do not depend on HTTP version. |
| "Fetch rejecting means POST definitely didn't run." | Side effects may have occurred before the response error. |

## 40. Practice exercises and answers

**Scenario 1 — Default credentials mode.** Page `https://app.example.test` calls API `https://api.example.test` with `fetch(url)`. Are API cookies sent automatically?

**Answer:** **Not by default**; Fetch uses `same-origin` mode, while the API is on another origin. If the API uses cookies, choose `include` and satisfy cookie/CORS policies.

**Scenario 2 — Same-site cross-origin.** `https://app.example.test` and `https://api.example.test` can be same-site. Is CORS needed for cross-origin Fetch?

**Answer:** **Yes.** Same-site does not remove the origin boundary.

**Scenario 3 — Wildcard.** `credentials: 'include'` receives ACAO `*` and ACAC `true`. Can the body be read?

**Answer:** **No.** Wildcard ACAO is invalid for credentials mode `include`.

**Scenario 4 — Missing ACAC.** ACAO matches the exact origin, yet the server omits ACAC on a response where request mode is `include`. Result?

**Answer:** **The browser rejects the CORS response** if required ACAC `true` is missing.

**Scenario 5 — Capitalized ACAC.** Response has `Access-Control-Allow-Credentials: True`. Is it equivalent to `true`?

**Answer:** **No.** The permitted value is exact `true`.

**Scenario 6 — Bearer token.** JS attaches `Authorization: Bearer ...` to a request. Can you infer `credentials: 'include'`?

**Answer:** **No.** An application-attached `Authorization` header and credentials mode must be evaluated separately.

**Scenario 7 — GET with Authorization.** Why can a cross-origin GET trigger preflight?

**Answer:** `Authorization` is not a CORS-safelisted request header, even though `GET` is a safelisted method.

**Scenario 8 — Cookie GET.** Cross-origin `GET` with `credentials: 'include'`, normal headers, and valid cookie. Is the browser certain to send `OPTIONS`?

**Answer:** **No.** Cookie/credentials mode alone does not make preflight required.

**Scenario 9 — OPTIONS without cookie.** Preflight for `PUT` has ACAC yet no Cookie. Is that a bug?

**Answer:** **No** under the standard preflight model. `OPTIONS` queries CORS policy; the actual `PUT` carries the cookie when permitted.

**Scenario 10 — Auth filter 401.** `OPTIONS` gets 401 due to a missing session cookie, and `PUT` never appears. What should be done?

**Answer:** Configure CORS/security filters to handle preflight in the right order, **without removing auth on `PUT`**.

**Scenario 11 — Preflight pass, PUT 403.** Is this a broken preflight?

**Answer:** **Not necessarily.** Auth/authorization may have rejected the main request; check actual status and response.

**Scenario 12 — Wrong origin.** Browser sends `Origin: https://app.example.test`, yet ACAO is `https://example.test`. Valid?

**Answer:** **No.** Origin must match effective scheme/host/port.

**Scenario 13 — Port.** Frontend `localhost:5173` calls `localhost:8080`; does CORS need to be configured?

**Answer:** **Yes** when the browser calls cross-origin directly; different ports mean different origins.

**Scenario 14 — Cookies and ports.** Are cookies for localhost automatically separated by port like SOP?

**Answer:** **No.** Cookie scope is not port-based like origins; check Domain/Path/attributes.

**Scenario 15 — SameSite Lax.** Can HTTPS sibling subdomains using a `SameSite=Lax` cookie send the cookie cross-origin?

**Answer:** **Possibly**, if the request remains same-site and other scope/`credentials: 'include'` conditions match. CORS is still needed.

**Scenario 16 — Third-party cookies.** API has exact ACAO and valid ACAC, yet the browser blocks third-party cookies. Does ACAC force sending them?

**Answer:** **No.** Browser privacy/cookie policies are independent.

**Scenario 17 — SameSite=None.** Does using `SameSite=None; Secure` guarantee cross-site cookies are always sent?

**Answer:** **No.** Browsers can still block or partition third-party cookies.

**Scenario 18 — HttpOnly.** A cookie has `HttpOnly`, yet a Fetch `include` request still carries `Cookie`. Contradiction?

**Answer:** **No.** `HttpOnly` stops JS from reading cookies via `document.cookie`; it does not stop the browser from sending eligible requests.

**Scenario 19 — Set-Cookie.** Login response has `Set-Cookie`; JS reads `response.headers.get('Set-Cookie')` as `null`. Was the cookie definitely not stored?

**Answer:** **Cannot be concluded.** `Set-Cookie` is a forbidden response-header; check cookie store and blocked reasons.

**Scenario 20 — ACEH wildcard.** Fetch `include` receives `Access-Control-Expose-Headers: *`. Can `Retry-After` be read via the wildcard?

**Answer:** **Not via wildcard semantics.** List `Retry-After` explicitly.

**Scenario 21 — ACAH wildcard.** Credentialed `PUT` preflight has `X-CSRF-Token`, yet ACAH is only `*`. Should you expect all header names to be permitted?

**Answer:** **No** with credentials mode `include`. Declare `Content-Type, X-CSRF-Token` explicitly.

**Scenario 22 — CSRF.** A cross-site form POST can be sent even when the server emits no ACAO. Has CORS prevented side effects?

**Answer:** **Not yet.** The backend must verify CSRF and permissions, coordinated with cookie policy.

**Scenario 23 — Compromised sibling subdomain.** Should you trust all `*.example.test` when using credentialed CORS?

**Answer:** **No.** You need an exact-origin allowlist or strict tenant verification model.

**Scenario 24 — Origin null.** Server wants to allow `Origin: null` with ACAC `true`. Risk?

**Answer:** Distinct opaque origins can serialize to `null`; read access may widen unintentionally.

**Scenario 25 — Missing Origin.** Server receives `GET` without `Origin`; can it infer a trusted same-origin request?

**Answer:** **No.** Could be due to request type or a non-browser client.

**Scenario 26 — Java client.** Java `HttpClient` reads the body even though the server lacks ACAO. Is this a browser CORS bug?

**Answer:** **No.** Non-browser Java clients do not enforce browser SOP/CORS.

**Scenario 27 — HTTP 401.** Fetch `include` reads status `401` thanks to valid ACAO/ACAC. Does that prove the session is valid?

**Answer:** **No.** CORS succeeded, yet authentication failed.

**Scenario 28 — Cache.** Account response has `Vary: Origin`, yet a shared cache caches by URL. Is that secure enough?

**Answer:** **No.** `Vary` only distinguishes origin; private data needs separate cache controls and authorization.

**Scenario 29 — Max-Age.** Does `Access-Control-Max-Age: 600` mean the cookie lives 600 seconds longer?

**Answer:** **No.** It only suggests caching the CORS preflight result.

**Scenario 30 — Redirect.** Cookie is sent to API A and then redirected to API B. Is B guaranteed to receive A's cookie?

**Answer:** **No.** Cookie scope, redirect rules, credentials, and browser policies decide.

**Scenario 31 — Fetch rejects after POST.** Is it certain the server did not create the order?

**Answer:** **No.** The backend may have executed the side effect; verify outcome/idempotency before retrying.

**Scenario 32 — HTTP/2.** What do `:authority: api.example.test` and `origin: https://app.example.test` mean?

**Answer:** `:authority` describes the target host; `Origin` describes the initiating source. HTTP/2 does not alter CORS semantics.

## 41. Checklist for deploying credentialed CORS safely

1. **Determine exact source origin:** scheme, host, effective port.
2. **Distinguish same-site and same-origin** when frontend/API sit on sibling subdomains.
3. **Choose credentials mode:** `omit`, default `same-origin`, or `include` based on real needs.
4. **Never use `credentials: 'same-site'`:** Fetch does not support that value.
5. **Enable `include` only when the app needs cross-origin browser-managed credentials**; do not make it the default for every public API.
6. **With `include`, ACAO must be a valid specific origin**, not `*`.
7. **With `include`, return ACAC with exact value `true`**, not `True`/`false`.
8. **Do not reflect `Origin` arbitrarily** with ACAC `true`; use an exact-origin allowlist.
9. **Do not treat `Origin: null` or missing `Origin`** as trusted by default.
10. **Do not confuse the `Authorization` header with Fetch credentials mode**; bearer tokens still need server verification.
11. **Check cookie Domain/Path/expiry/Secure/HttpOnly/SameSite**, especially on HTTPS subdomains.
12. **Check third-party-cookie blocking and partitioning** before assuming ACAO/ACAC are wrong.
13. **Remember cookie scope is not port-based like SOP**, important during localhost debugging.
14. **Do not use `Set-Cookie` in `Response.headers` to verify cookie storage**; inspect DevTools cookie store.
15. **If a request needs preflight**, read `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`.
16. **Return matching ACAO/ACAC and ACAM/ACAH on preflight responses**, without demanding session cookies on standard `OPTIONS`.
17. **Declare explicit methods/header names when credentials mode is `include`**, avoiding wildcards in ACAM/ACAH.
18. **Do not assume ACAH `*` allows `Authorization`**; declare it explicitly if needed.
19. **The main request must undergo auth, authorization, and CSRF validation**, even after preflight passes.
20. **The actual response must have appropriate ACAO/ACAC**, including `401`, `403`, `429`, and `5xx` when the frontend must read them.
21. **Distinguish `401`/`403` from CORS failures**; never loosen permissions to fix auth errors.
22. **Expose necessary response headers via ACEH**; do not rely on wildcard with `include`.
23. **Never expect to expose `Set-Cookie`**; it is a forbidden response-header name.
24. **Configure `Vary: Origin` when ACAO varies by `Origin`**, without using `Vary` instead of auth/cache privacy.
25. **Use `Cache-Control` to protect account data** from inappropriate shared caching.
26. **Distinguish preflight caching from HTTP response caching**, never equating `Max-Age` with session TTL.
27. **Inspect redirect chains and domain scopes** before assuming cookies/`Authorization` are preserved.
28. **Test gateways, security filters, and controllers**, including errors not emitted by controllers.
29. **Use browser DevTools to inspect Cookie blocked reasons and CORS**, not relying solely on curl/Java.
30. **Do not use `mode: 'no-cors'` to bypass CORS**; opaque responses do not expose body/status.
31. **Do not blindly retry POST/PUT after CORS/network errors**, as side effects may have happened.
32. **Maintain accurate API contracts and HTTP semantics** across URL, method, headers, body, status, cache, and HTTP versions.

**Conclusion:** **`Access-Control-Allow-Credentials: true` is the server's declaration allowing the browser to let JavaScript read a credentialed CORS response under eligible conditions**, not a switch forcing browsers to send cookies or certifying a valid session. With `credentials: 'include'`, **ACAO must match a specific origin and ACAC must be exact `true`**; wildcard ACAO is invalid. Cookies must still satisfy **Domain/Path/Secure/SameSite/privacy policies**, standard preflight **carries no credentials**, and the main request must still pass **authentication, authorization, and CSRF protection**. Mastering these layers keeps login flows, account APIs, caching, redirects, `401`/`403` handling, and CORS debugging secure across HTTP client–server systems.

### References

- [WHATWG Fetch Standard — Credentials mode](https://fetch.spec.whatwg.org/#concept-request-credentials-mode): definition of `omit`, `same-origin`, and `include`.
- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): ACAO/ACAC, wildcards, preflight, and browser CORS checks.
- [WHATWG Fetch Standard — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): OPTIONS, credentials, and method/header policy checks.
- [WHATWG Fetch Standard — CORS-exposed header-name list](https://fetch.spec.whatwg.org/#cors-exposed-header-name-list): wildcard ACEH by credentials mode.
- [WHATWG Fetch Standard — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): `Set-Cookie` unreadable by JavaScript.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): serialized origin scheme/host/port.
- [RFC 6265bis — HTTP State Management Mechanism](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html): cookie attributes and cookie-sending rules.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, request/response headers, and HTTP status codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Vary, Cache-Control, private, and no-store.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): Fetch credentials modes.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials): syntax and credentialed CORS responses.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, cookies/credentials, and troubleshooting guide.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Domain, Path, SameSite, Secure, HttpOnly, and Partitioned.
- [MDN — XMLHttpRequest.withCredentials](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/withCredentials): credentials in XHR.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): handling CORS in the Spring Security filter chain.
