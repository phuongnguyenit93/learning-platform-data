# Limits of `*` with Credentials and Choosing the Response Origin

A logged-in frontend at `https://app.example.test` calls an API at `https://api.example.test` with session cookies. Wanting to "enable CORS", the server returns:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

At first glance, `*` means "any origin", and `true` means "allow credentials": it looks complete. Yet when the request uses **Fetch credentials mode `include`**, **this is an invalid CORS configuration**. The browser refuses to let JavaScript read the response, even when the API actually processed the request.

A proper response for an origin trusted by the server:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

The issue is not just replacing `*` with a fixed hostname. The server must **accurately identify the request's origin, match an allowlist, echo only permitted origins, place CORS headers accurately on both preflight and actual responses, handle caching, and never replace authentication/authorization with CORS**.

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. We will trace a request from URL, method, headers, and body through CORS preflight, status/response headers, caching, redirects, HTTP versions, and connections to understand **what `*` means in each header, why credentials change the outcome, and how to choose the response origin safely**.

> **Key principle:** With `credentials: 'include'`, **`Access-Control-Allow-Origin: *` cannot allow JavaScript to read a credentialed CORS response**. The server must return **one specific serialized origin matching the initiating origin**, alongside `Access-Control-Allow-Credentials: true` when required. **Never reflect every `Origin` unconditionally.**

## 1. Distinguishing origin, site, and full URL

For HTTP(S) URLs, an **origin** is the tuple:

> **Origin = (scheme, host, effective port)**.

| Initiating page | Target API | Same-origin? | Explanation |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | Yes | Different paths do not create different origins |
| `https://app.example.test` | `https://app.example.test:443/api` | Yes | HTTPS default port is 443 |
| `http://app.example.test` | `http://app.example.test:80/api` | Yes | HTTP default port is 80 |
| `https://app.example.test` | `http://app.example.test/api` | **No** | Different scheme |
| `https://app.example.test` | `https://api.example.test/api` | **No** | Different host |
| `https://app.example.test` | `https://app.example.test:8443/api` | **No** | Different port |
| `http://localhost:5173` | `http://localhost:8080/api` | **No** | Two different development ports |
| `http://localhost:8080` | `http://127.0.0.1:8080/api` | **No** | Different hosts, despite being loopback |

**Same-site does not mean same-origin.** Two subdomains can belong to the same *schemeful site* yet remain two distinct origins. `SameSite` cookies and Fetch SOP/CORS use different boundaries.

### ACAO is not a URL containing a path

For frontend `https://app.example.test/dashboard?tab=1`, the serialized origin is `https://app.example.test`:

```http
# Correct: specific serialized origin.
Access-Control-Allow-Origin: https://app.example.test
```

```http
# Wrong: path does not belong to the origin.
Access-Control-Allow-Origin: https://app.example.test/dashboard
```

Query, fragment, and path do not appear in ACAO. A server can still define CORS **per API route**, yet the ACAO value for an allowed route must be the origin, not the full page URL.

## 2. A brief map of CORS response headers

| Header | Question it resolves | Can `*` be used? |
|---|---|---|
| **`Access-Control-Allow-Origin`** (ACAO) | Which origin may the browser allow to read the response? | Possible with non-include credentials modes; **invalid for include** |
| **`Access-Control-Allow-Credentials`** (ACAC) | Is a credentialed CORS response permitted? | **No**; the permitted value is `true` |
| **`Access-Control-Allow-Methods`** (ACAM) | Which intended methods are allowed by preflight? | `*` has wildcard meaning under Fetch rules, not with `include` |
| **`Access-Control-Allow-Headers`** (ACAH) | Which **request header names** are allowed by preflight? | `*` is restricted by credentials mode; `Authorization` needs separate care |
| **`Access-Control-Expose-Headers`** (ACEH) | Which extra **response header names** may JS read? | `*` does not act as a wildcard with `include` |
| **`Access-Control-Max-Age`** | How long is preflight result caching suggested? | No; takes a duration in seconds |

Therefore, saying "CORS supports wildcards" **is incomplete**. You must specify the **exact header and credentials mode**.

### Summary table by credentials mode

| Fetch scenario | ACAO `*` | ACAM `*` | ACAH `*` | ACEH `*` |
|---|---|---|---|---|
| `credentials: 'omit'` | Potentially valid | Potentially wildcard | Potentially wildcard, except exceptions like `Authorization` | Potentially wildcard, except forbidden headers |
| `credentials: 'same-origin'` with **cross-origin** URL | Potentially valid | Potentially wildcard | Potentially wildcard, except exceptions like `Authorization` | Potentially wildcard, except forbidden headers |
| `credentials: 'include'` | **Invalid** | **Not a wildcard** | **Not a wildcard** | **Not a wildcard** |

"Potentially valid" assumes all other Fetch/CORS conditions are met. **CORS policy does not prove the HTTP method is supported by the endpoint, the token is right, or the user has permission.**

## 3. Three Fetch credentials modes

`fetch()` supports:

| Mode | Typical meaning |
|---|---|
| **`omit`** | Do not send browser-managed credentials; do not handle credentials from the response under this mode |
| **`same-origin`** | Send/accept browser-managed credentials on same-origin requests; **default** |
| **`include`** | Permits credentials even on cross-origin requests when cookie/credential policies allow |

Example on page `https://app.example.test`:

```js
const url = 'https://api.example.test/account/me';

await fetch(url, { credentials: 'omit' });
await fetch(url); // default credentials is 'same-origin'
await fetch(url, { credentials: 'include' });
```

`app.example.test` and `api.example.test` have different origins. Thus the first two calls **do not automatically send browser-managed cross-origin session cookies**, while the third lets the browser consider sending eligible cookies.

### Credentials mode does not mean cookies are definitely sent

The browser also evaluates cookie `Domain`, `Path`, `Secure`, `SameSite`, expiry, partitioning, and third-party-cookie restrictions. A `credentials: 'include'` request **can still lack a `Cookie` header**.

**The ACAO/ACAM/ACAH/ACEH wildcard rules depend on the credentials mode**, not on whether you physically observe a cookie in Network.

### JS-supplied `Authorization` is a different matter

```js
await fetch('https://api.example.test/private', {
  headers: {
    Authorization: 'Bearer <access-token>'
  }
});
```

This is an **application-supplied request header**, which normally triggers preflight. Yet do not infer **`credentials: 'include'`** from having a bearer token; evaluate Fetch mode and header behavior separately. The backend must verify the token regardless of CORS policy.

## 4. Why does `Access-Control-Allow-Origin: *` fail with include?

Frontend:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"id":7,"displayName":"User"}
```

**HTTP status 200 does not guarantee JavaScript can read the response.** The browser's CORS check **rejects wildcard ACAO for credentials mode `include`**, because the response fails to specify the exact permitted origin.

Fix it to:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"User"}
```

The browser can supply the response to JavaScript if the **origin matches, ACAC matches, and other conditions pass**. The server must still validate session and permissions.

### Thought experiment: no Cookie on the wire

Suppose the cookie was blocked by `SameSite` or privacy policy. **`credentials: 'include'` is still `include`.** ACAO `*` **remains invalid** for this mode's CORS check, even though the `Cookie` header is absent on the wire.

### ACAC cannot fix wildcard ACAO

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

is not "two permissions complementing each other" to grant broader access. They form an **invalid combination** for a credentialed CORS response.

## 5. `Access-Control-Allow-Credentials` accepts only `true` to permit

The value recognized by the Fetch CORS check to grant permission is:

```http
Access-Control-Allow-Credentials: true
```

Do not write:

```http
Access-Control-Allow-Credentials: True
```

or:

```http
Access-Control-Allow-Credentials: false
```

expecting the browser to interpret it as `true` or a valid permission flag. If the server **does not** want to allow a credentialed CORS response, generally **omit the header** or withhold CORS permission.

### ACAC is not a request header

The client selects the mode in Fetch:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

The **server** emits `Access-Control-Allow-Credentials: true` on the response. JavaScript adding this header to the request **grants no permission**; browser-controlled CORS decisions rely on the server response.

## 6. One specific origin, not a list in ACAO

Suppose a company has two frontends:

```text
https://app.example.test
https://admin.example.test
```

Do not return:

```http
# Wrong: ACAO does not accept comma-separated origin lists.
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

Nor should you emit **two separate ACAO fields** hoping the browser picks one. Under CORS, a response for a single request should carry **one matching serialized origin** when the origin is approved.

| Request `Origin` | Policy | ACAO to return |
|---|---|---|
| `https://app.example.test` | Allow | `https://app.example.test` |
| `https://admin.example.test` | Allow | `https://admin.example.test` |
| `https://evil.example.org` | Disallow | **Do not emit ACAO for that origin** |
| `http://app.example.test` | Disallow | Do not grant permission if only HTTPS is accepted |
| `https://app.example.test:8443` | Disallow | Do not grant if this origin is not in the allowlist |

**Do not return origin A's ACAO to a request from origin B.** For responses with `credentials: 'include'`, the ACAO value must **exactly match** the source origin the browser is checking.

### ACAO has no `*.example.test` syntax

```http
# Wrong: not a valid serialized origin or wildcard token.
Access-Control-Allow-Origin: https://*.example.test
```

`*` is the **entire special token `*`** for ACAO, not a glob expression usable inside this field. Some frameworks support **origin patterns in server configuration**, yet they must **resolve to one matching concrete origin** in the HTTP response, never sending the literal pattern in ACAO.

## 7. Do not reflect every origin unconditionally

Anti-pattern:

```js
// Wrong: echoes any Origin and allows credentials.
res.setHeader('Access-Control-Allow-Origin', req.headers.origin);
res.setHeader('Access-Control-Allow-Credentials', 'true');
```

An untrusted page can send a request from its own origin. If the server reflects that origin and returns ACAC `true`, the browser may **let that website's JavaScript read credentialed responses** when cookie/credential conditions match.

### Picking an origin from an exact allowlist

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function corsOriginFor(requestOrigin) {
  if (typeof requestOrigin !== 'string') return null;
  return allowedOrigins.has(requestOrigin) ? requestOrigin : null;
}

// Illustrates one policy branch only.
const chosen = corsOriginFor(req.headers.origin);
if (chosen !== null) {
  res.setHeader('Access-Control-Allow-Origin', chosen);
  res.setHeader('Access-Control-Allow-Credentials', 'true');
}
```

This example assumes the server/runtime parsed the HTTP request into a reliable `Origin` header for browser policy decisions. Production also needs handling for unusual `Origin` values, canonicalization, caching, `Vary`, and preflight.

### Unsafe matching patterns

```js
// Wrong: attacker can craft a hostname triggering substring match.
origin.includes('example.test')

// Wrong: host suffix ignores dot boundary, scheme, port.
origin.endsWith('example.test')

// Wrong: treats all subdomains as trusted despite possible subdomain takeover.
/^https:\/\/.*\.example\.test$/.test(origin)
```

**Be especially cautious with staging, user-generated subdomains, tenant domains, wildcard DNS, subdomain takeovers, and test environments.** Not every hostname sharing a parent domain has the same trust level.

## 8. Exact origin comparison and canonicalization

If you want to allow `https://app.example.test`, the server must manage **scheme, hostname, and port** consistently:

| Source origin | ACAO reply from exact allowlist | Outcome |
|---|---|---|
| `https://app.example.test` | `https://app.example.test` | Matches |
| `https://app.example.test:443` | Serialized/canonical origin may be `https://app.example.test` | Equivalent default HTTPS port per URL rules |
| `https://app.example.test:8443` | `https://app.example.test` | Different port, no match |
| `http://app.example.test` | `https://app.example.test` | Different scheme, no match |
| `https://api.example.test` | `https://app.example.test` | Different host, no match |
| `https://app.example.test.evil.org` | `https://app.example.test` | Completely different host |
| `https://evil-example.test` | `https://app.example.test` | Must not allow merely due to substring |

**Avoid writing hand-rolled regex Origin parsers** when your framework provides standard origin handling. Declare a **vetted set of normalized origins**, and let the framework validate sources with URL semantics.

### Missing Origin or Origin serialized as `null`

```http
Origin: null
```

can come from an **opaque origin** such as sandboxed documents. Multiple distinct contexts can serialize to the same `null`; therefore:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

**can be overly broad for private data.** Do not add `null` by default to a credentialed API's allowlist.

When a **request lacks `Origin`**, also do not conclude it is definitely a trusted same-origin browser call. `curl`/Java clients can send or omit this field. Handle the request per auth, route, rate limit, and policy for such clients.

## 9. Server-side workflow for selecting ACAO

A safe policy can be modeled as:

```mermaid
flowchart TD
    A["HTTP request reaches API"] --> B{"Has Origin?"}
    B -->|"No"| C["Do not emit credentialed ACAO automatically; handle HTTP/auth per policy"]
    B -->|"Yes"| D{"Origin parses/serializes validly?"}
    D -->|"No"| X["Do not grant CORS permission"]
    D -->|"Yes"| E{"Exact origin in allowlist?"}
    E -->|"No"| X
    E -->|"Yes"| F["Select serialized origin matching request"]
    F --> G["ACAO: chosen origin; Vary: Origin"]
    G --> H{"API supports cross-origin credentials?"}
    H -->|"Yes"| I["ACAC: true + cookie/CSRF policy"]
    H -->|"No"| J["Do not add ACAC automatically"]
    I --> K["Proceed to preflight or actual response"]
    J --> K
    K --> L["Auth/authorization still enforced on main request"]
```

**Do not assume the server returns HTTP `403` when an origin is disallowed.** Depending on the API, the server may omit ACAO, return a policy error, or process the request while the browser denies script read access. What matters is **not granting CORS permission to origins outside the policy**.

### The server must emit headers on the right responses

If the frontend needs to read responses:

- **Preflight responses** must carry ACAO and required preflight fields, and ACAC `true` in credentialed cases.
- **Actual responses** must also carry specific ACAO, and ACAC `true` when in `include` mode.
- **Error responses** from authentication filters/gateways may need ACAO/ACAC for the frontend to read the status, without leaking sensitive data to untrusted origins.

## 10. Cases where wildcard ACAO remains a good choice

An API serving only **unpersonalized public data**:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Cache-Control: public, max-age=300
Content-Type: application/json

{"catalog":[{"id":42,"name":"Fountain pen"}]}
```

Frontend:

```js
const response = await fetch('https://api.example.test/public/catalog', {
  credentials: 'omit'
});
console.log(await response.json());
```

**`Access-Control-Allow-Origin: *` can be right** in this case. It does not grant `DELETE`, create accounts, or grant admin rights; the backend still controls data and HTTP methods.

### Categorizing by requirement

| Endpoint | Data type | Suggested ACAO/ACAC |
|---|---|---|
| `GET /public/catalog` | Public, non-user-specific | ACAO `*` may fit; no ACAC needed |
| `GET /account/me` | Session data | Exact trusted origin ACAO + ACAC `true` when `include` |
| `PUT /account/settings` | Write operation with cookie | Exact ACAO + ACAC `true`, preflight/auth/CSRF |
| `GET /private/report` bearer token | Private data | Check threat model/origin policy and credentials mode; do not open wildcard mechanically |
| `POST /public/feedback` | Side-effecting yet public | Dedicated CORS policy, validation/rate limit/anti-abuse |

**Public does not mean "no security needed".** Rate limiting, input validation, bot/abuse controls, and logging remain necessary depending on the API.

## 11. Decision table for ACAO/ACAC on actual responses

Suppose frontend `https://app.example.test` sends a CORS request, with no other blocking condition:

| Credentials mode | ACAO | ACAC | Does browser let JS read? |
|---|---|---|---|
| `omit` | `*` | Absent | Possibly |
| `same-origin` when cross-origin URL | `*` | Absent | Possibly |
| `omit` | Exact `https://app.example.test` | Absent | Possibly |
| `include` | `*` | `true` | **No** |
| `include` | `*` | Absent | **No** |
| `include` | Exact `https://app.example.test` | `true` | Possibly |
| `include` | Exact `https://app.example.test` | Absent | **No** |
| `include` | Exact `https://app.example.test` | `false` | **No** |
| `include` | Exact `https://app.example.test` | `True` | **No** |
| `include` | `https://api.example.test` | `true` | **No**, wrong origin |
| `include` | `https://example.test` | `true` | **No**, different host |
| `include` | `http://app.example.test` | `true` | **No**, different scheme |
| `include` | `https://app.example.test:8443` | `true` | **No**, different port |
| `include` | Two comma-separated origins | `true` | **No**; ACAO does not take lists |
| `include` | Two conflicting ACAO fields | `true` | **No** per CORS check |

**"Possibly"** refers only to ACAO/ACAC conditions; the request can still fail due to preflight, cookie restrictions, authentication/authorization, CSP, TLS, or network errors.

## 12. Do not guess credentials mode from the HTTP `Cookie` header

Two requests to the same endpoint can both carry no Cookie yet have **different credentials modes**:

```js
// A: Browser-managed credentials explicitly omitted.
await fetch('https://api.example.test/public/catalog', {
  credentials: 'omit'
});

// B: Browser allowed to send credentials, yet no cookie may exist.
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

In Case A, ACAO `*` can be valid. In Case B, **ACAO `*` remains invalid**, even though the API received a request with no `Cookie`.

A server cannot read the **Fetch credentials mode directly** from a preflight header. The server should know **whether the endpoint policy supports credentials** and return ACAO/ACAC consistently for trusted origins, rather than trying to deduce the browser's mode from the presence or absence of `Cookie`.

## 13. CORS preflight and actual response: two separate decisions

Suppose the frontend wants to `PUT` JSON using cookies:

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

`PUT` and non-safelisted request headers cause the browser to typically **send a preflight `OPTIONS`**:

```http
OPTIONS /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

A valid preflight response for the matching policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

After preflight passes, the browser sends `PUT` with the body and cookie if cookie policy allows:

```http
PUT /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
X-CSRF-Token: <csrf-token>
Content-Type: application/json

{"theme":"dark"}
```

The server performs authentication, CSRF, authorization, and validation before returning:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"theme":"dark"}
```

**ACAO and ACAC must be right on both preflight and actual response in this flow.** Preflight allows the main request **to be sent**, while the actual response CORS check decides whether JavaScript **may read the result**.

```mermaid
sequenceDiagram
    participant J as JavaScript
    participant B as Browser Fetch
    participant G as API
    J->>B: PUT JSON, credentials include
    B->>G: OPTIONS + Origin + ACRM + ACRH
    G-->>B: 204 + exact ACAO + ACAC true + ACAM + ACAH
    alt Valid preflight
        B->>G: PUT + Cookie if eligible + CSRF token + JSON
        G->>G: Auth, permission, CSRF, validation
        G-->>B: 200/401/403/409/500 + exact ACAO + ACAC true
        B-->>J: Response if actual CORS check passes
    else Preflight rejected
        B-->>J: CORS/network-like error
        Note over B,G: Main PUT is not sent in this flow
    end
```

### Two wildcard failure modes

**Wrong right at preflight:**

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token

```

The browser rejects the credentialed preflight under this policy, so **it never sends the main `PUT`** in this flow.

**Preflight right, actual response wrong:**

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"theme":"dark"}
```

Here **`PUT` may already have been processed by the server**, yet JavaScript **cannot read** the actual response. If the client auto-retries after Fetch rejection, duplicate side effects can occur.

## 14. `Access-Control-Allow-Methods: *` and credentials mode

`Access-Control-Allow-Methods` (ACAM) is used in preflight responses to state which **intended HTTP methods** are allowed by CORS policy.

Browser asks:

```http
Access-Control-Request-Method: DELETE
```

Server can return an explicit list:

```http
Access-Control-Allow-Methods: GET, POST, DELETE
```

Under Fetch, `*` in ACAM can have wildcard semantics when **credentials mode is not `include`**. When credentials mode is **`include`**, **do not treat `*` as a wildcard for all methods**:

```http
# Do not use as an "all methods" list for credentialed CORS.
Access-Control-Allow-Methods: *
```

**The policy should list the methods actually needed**, e.g.:

```http
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE
```

### `OPTIONS` is not mandatory in ACAM

In the request:

```http
OPTIONS /account/settings HTTP/1.1
Access-Control-Request-Method: PUT
```

The **current method** is `OPTIONS`; the **intended method** is `PUT`. ACAM must permit **PUT** per CORS policy, not necessarily list `OPTIONS`. Still, the server/gateway must **handle `OPTIONS` preflight properly**.

### ACAM differs from `Allow` in HTTP `405`

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD

```

`Allow` describes methods currently supported by the target resource per HTTP semantics; ACAM is **CORS policy**. A preflight may allow the browser to send `PUT` yet the actual endpoint still returns `405` or `403`. Never use ACAM as an authorization mechanism.

## 15. `Access-Control-Allow-Headers: *` and `Authorization`

`Access-Control-Allow-Headers` (ACAH) applies to **intended request header names** in preflight. The browser may ask:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

Server returns:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

### Key points

1. ACAH deals with **request header names**, not values such as bearer tokens or entity tags.
2. HTTP field names are **case-insensitive**: `authorization` and `Authorization` are the same name.
3. `*` in ACAH has wildcard semantics **only subject to credentials mode and Fetch rules**.
4. With **credentials mode `include`**, `*` does not mean "all request headers", so list required names explicitly.
5. **`Authorization` is a CORS non-wildcard request-header name**; when permitting it, **declare it explicitly even in non-include modes**.

Do not rely on:

```http
Access-Control-Allow-Headers: *
```

expecting bearer-token requests to always succeed.

### Example: GET with Authorization, yet Fetch mode is non-include

```js
await fetch('https://api.example.test/private/profile', {
  credentials: 'omit',
  headers: { Authorization: 'Bearer <access-token>' }
});
```

`GET` is a safelisted method yet `Authorization` is not a CORS-safelisted request header, so **preflight typically occurs**:

```http
OPTIONS /private/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization

```

**Mode `omit` does not make an app-attached `Authorization` header disappear**; in this example it remains a request header the API will verify. Yet bare wildcard ACAH **is not a safe/valid substitute for naming `Authorization` explicitly**.

## 16. `Access-Control-Expose-Headers: *` and response headers

`Access-Control-Expose-Headers` (ACEH) is for extra **response header names** JavaScript may read once the CORS response is valid.

Server returns:

```http
Access-Control-Expose-Headers: ETag, Retry-After, X-Request-ID
```

Frontend:

```js
const response = await fetch('https://api.example.test/account/activity', {
  credentials: 'include'
});

console.log(response.headers.get('ETag'));
console.log(response.headers.get('Retry-After'));
console.log(response.headers.get('X-Request-ID'));
```

### Wildcard ACEH depends on credentials mode

```http
Access-Control-Expose-Headers: *
```

When credentials mode **is not `include`**, `*` can expose **non-forbidden** response header names. With credentials mode **`include`**, `*` **has no wildcard semantics**, and is treated as a literal name per Fetch. Therefore list needed names explicitly.

### Seven response headers readable by default in CORS responses

| CORS-safelisted response header name | Example |
|---|---|
| `Cache-Control` | `private, no-store` |
| `Content-Language` | `vi` |
| `Content-Length` | `125` |
| `Content-Type` | `application/json` |
| `Expires` | `Wed, 02 Dec 2026 10:00:00 GMT` |
| `Last-Modified` | `Sun, 29 Nov 2026 09:00:00 GMT` |
| `Pragma` | `no-cache` |

Other headers such as `ETag`, `Location`, `Retry-After`, `Content-Range`, `Link`, or `Content-Disposition` **may need explicit ACEH**.

### `Set-Cookie` cannot be exposed

```http
Access-Control-Expose-Headers: Set-Cookie
```

does not make `response.headers.get('Set-Cookie')` read cookies. `Set-Cookie` is a **forbidden response-header name** per Fetch; browsers handle it under cookie policy. **Do not use ACEH to read session IDs.**

## 17. Cookie credentials and wildcards: an end-to-end login-to-API example

Suppose:

```text
Frontend:    https://app.example.test
Login API:   https://api.example.test/login
Account API: https://api.example.test/account/me
```

Cross-origin cookie-based login:

```js
const response = await fetch('https://api.example.test/login', {
  method: 'POST',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    username: 'learner',
    password: '<password>'
  })
});
console.log(response.status);
```

`Content-Type: application/json` is not among CORS-safelisted media types, so the cross-origin `POST` usually **requires preflight**. The server must return **exact ACAO, ACAC `true`, ACAM `POST`, and ACAH `content-type`**. Then the actual login response can contain:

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

**`Set-Cookie` remains hidden from JavaScript.** Whether the browser accepts the cookie is governed by credentials mode and cookie policy.

### Is `SameSite=Lax` always wrong for two subdomains?

No. `https://app.example.test` and `https://api.example.test` can be **same-site** under schemeful site even though **cross-origin**; a `Lax`/`Strict` cookie can still be sent on same-site requests when cookie scope and `include` mode align.

Conversely, if a frontend at `https://partner.example.org` calls the API cross-site, a `Lax`/`Strict` cookie generally **does not accompany subresource Fetch**. A `SameSite=None; Secure` design can support some cross-site cases yet remains subject to browser third-party-cookie/partitioning restrictions.

### Cookie scoping and access

| Cookie attribute | Primary impact |
|---|---|
| `Domain` | Host/domain scope; does not distinguish ports like SOP |
| `Path` | URL path scope when sending cookies |
| `Secure` | Sent only over secure connections per browser rules |
| `HttpOnly` | JS cannot read cookie via `document.cookie` |
| `SameSite` | Restricts cookies by site/request context |
| `Expires`/`Max-Age` | Cookie lifetime |
| `Partitioned` | Cookie partitioning in supporting browsers |

**Valid ACAO/ACAC does not force a cookie to exist, revive an expired cookie, or override browser restrictions.**

## 18. CORS is not authentication, authorization, or CSRF protection

A session cookie can be attached automatically by the browser when policy allows. This creates **cross-site request forgery (CSRF)** risk for operations with side effects.

HTML form example:

```html
<form action="https://api.example.test/account/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Submit</button>
</form>
```

A browser can submit a form POST under eligible conditions **without a CORS preflight**. CORS can block the form-submitting website from **reading the response**, yet the server **may already have modified the account** if CSRF defenses are missing.

### Independent defense layers are needed

| Layer | Question it solves |
|---|---|
| Authentication | Is the session/token valid, and who is the user? |
| Authorization | Does the user have permission to modify/delete this resource? |
| CSRF token | Was the request generated within a valid flow for the session? |
| `SameSite` cookies | Should cookies be sent in this request context? |
| `Origin`/`Referer` validation | Is the request source appropriate for the sensitive operation? |
| `Sec-Fetch-Site`/Fetch Metadata | Browser signal of same-origin/same-site/cross-site |
| CORS ACAO/ACAC | May scripts from another origin read the credentialed response? |

**Do not rely on "preflight will block attackers" as the sole CSRF defense.** Requests can be sent without preflight, and non-browser clients do not obey SOP/CORS.

### `Origin` is not a secret token

Browsers control `Origin` per Fetch, yet `curl`/Java clients can set that field manually. Checking `Origin`/`Referer` helps **CSRF defense in browser contexts**, yet **does not replace authentication or authorization** for any client.

## 19. Wildcard errors cannot be "hidden" with `no-cors`

A developer sees the ACAO `*` with credentials error and tries:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  mode: 'no-cors'
});
console.log(response.type);   // Usually 'opaque'
console.log(response.status); // 0, not real HTTP status
```

**`mode: 'no-cors'` does not let JavaScript read JSON, actual HTTP status, or response headers.** The browser usually returns an **opaque filtered response**; `status === 0` is not an HTTP status emitted by the server.

Switching mode also subjects the request to separate method/header restrictions. **The right approach** is designing the CORS policy and credentials mode properly, not trying to bypass SOP/CORS.

## 20. `Vary: Origin` when the server selects ACAO dynamically

If a server allows **two exact origins** and **returns different ACAO based on the request `Origin`**, the HTTP response has variants:

```text
Request:
Origin: https://app.example.test
Response:
Access-Control-Allow-Origin: https://app.example.test

Request:
Origin: https://admin.example.test
Response:
Access-Control-Allow-Origin: https://admin.example.test
```

If a CDN/shared HTTP cache keys **only by URL**, it can return origin A's ACAO response to origin B. The browser blocks it for mismatched ACAO, causing confusing failures; in a broken cache architecture there is also data-leakage risk if personalized content is mis-cached.

When responses vary by `Origin`, check:

```http
Vary: Origin
```

so caches treat `Origin` as a **request header selecting the representation variant**.

### Illustrative caching flow

```mermaid
sequenceDiagram
    participant A as Frontend app
    participant D as CDN
    participant S as API
    participant B as Frontend admin
    A->>D: GET /catalog, Origin app
    D->>S: GET /catalog, Origin app
    S-->>D: ACAO app + Vary Origin
    D-->>A: ACAO app
    B->>D: GET /catalog, Origin admin
    Note over D: Do not reuse app variant for wrong origin
    D->>S: GET /catalog, Origin admin
    S-->>D: ACAO admin + Vary Origin
    D-->>B: ACAO admin
```

**`Vary: Origin` is cache metadata, not a replacement for authentication, authorization, or per-user data separation.** Two accounts can share the same origin; personalized responses must carry appropriate `Cache-Control` and cache keys.

### A typical account response

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":7,"displayName":"User"}
```

`Cache-Control: private, no-store` expresses a policy restricting storage of sensitive personal data; exact choices depend on application needs. **Never let shared caches accidentally store account data just because `Vary: Origin` is present.**

## 21. `Vary` on preflight and caching OPTIONS results

A CORS preflight:

```http
OPTIONS /account/settings HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

May receive:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**`Access-Control-Max-Age: 600`** suggests the browser cache the **preflight** result for 600 seconds, subject to browser limits. **`Vary`** pertains to HTTP caching and response variants; the browser's **CORS-preflight cache** is a separate mechanism.

| Mechanism | What does it store or control? |
|---|---|
| `Access-Control-Max-Age` | Preflight result under Fetch rules |
| `Cache-Control: max-age=60` | HTTP response freshness |
| `Vary: Origin` | Variants by request `Origin` |
| `Vary: Access-Control-Request-Method, Access-Control-Request-Headers` | Preflight variants if policy response depends on requested method/headers |
| `ETag`/`If-None-Match` | Validators and conditional requests |

A `PUT` that preflighted earlier and shows no `OPTIONS` next time may be hitting **preflight cache**; **do not conclude `PUT` became preflight-exempt**.

### Permission caching is not authorization caching

Preflight cache **does not mean the user retains `PUT` permission for 600 seconds**. The backend verifies permissions, sessions/tokens, CSRF, and resource state on **every actual request**.

## 22. When an allowlist expands by tenant

A multi-tenant product may want to grant CORS to:

```text
https://tenant-a.example.test
https://tenant-b.example.test
https://custom-domain.customer.example
```

Do not use an unrestricted `*.example.test` regex. Design should include:

1. **Registering origins from tenants with verified ownership/trust.**
2. **Canonicalizing origins** by scheme/host/port and rejecting ambiguous input.
3. **Storing allowlists per tenant and endpoint/permission model**, not merely by hostname suffix.
4. **Emitting ACAO equal to the exact matched request `Origin`** in the allowlist.
5. **Defining which cases receive ACAC `true`**, as not every API needs credentials.
6. **Testing denied origins, removed tenants, subdomain takeovers, wildcard DNS, and staging origins.**
7. **Configuring `Vary`/caching** whenever ACAO varies by `Origin`.
8. **Never letting clients arbitrarily self-register origins** for credentialed CORS access without verifying ownership and trust model.

### Do not use `Host` to pick the source origin

`Host` (HTTP/1.1) or `:authority` (HTTP/2/3) describes the **request target**, not the source origin. `Origin` is what describes the initiating source in browser contexts. The two have distinct meanings, and non-browser clients can set HTTP fields arbitrarily; CORS does not replace trust systems.

### Avoid multiple ACAOs between gateway and backend

If Spring returns:

```http
Access-Control-Allow-Origin: https://app.example.test
```

while the gateway adds:

```http
Access-Control-Allow-Origin: *
```

the response can carry **two conflicting ACAO values** and be rejected by the browser. Designate **one place responsible for CORS** or an explicit coordination mechanism so duplicate conflicting fields are never emitted.

## 23. Error responses need accurate CORS policy when the frontend is allowed to read

A backend may reject a request because the user is unauthenticated, unauthorized, or rate-limited:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Authentication required","status":401}
```

A frontend on a permitted origin can receive **HTTP status `401`** and trigger a login flow, provided the actual CORS check passes. **CORS succeeding does not mean auth succeeded.**

### When `403` comes from authorization

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Access denied","status":403}
```

`403` can reflect an **authorization denial** for a logged-in user. Never fix a permission error by opening ACAO `*` or adding every method to ACAM.

### Gateway `502`/`504` errors lacking ACAO

If an API gateway generates a response:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json

{"title":"Upstream failure","status":502}
```

and **lacks ACAO/ACAC**, JavaScript using `credentials: 'include'` may **fail to read status `502`**, even though DevTools/traces record the HTTP error. Design gateway error handling to emit CORS headers **only for trusted origins**, without leaking internal data or stack traces.

| Response | Possible cause | Diagnosis |
|---|---|---|
| `OPTIONS 401` | Auth filter requires session cookie right on preflight | Separate CORS preflight handling from actual request auth |
| `OPTIONS 204` with ACAO `*` and ACAC `true` | Invalid wildcard credentials | Exact-origin ACAO |
| `PUT 401` after preflight pass | Authentication failed | Inspect session/token |
| `PUT 403` after preflight pass | Authorization denial | Inspect resource permissions |
| `PUT 409`/`412` | Conflict / state / HTTP preconditions | Inspect ETag/state, not CORS |
| `GET 200` + ACAO `*` with `include` | Actual CORS check failed | Return exact origin + ACAC |
| `GET 429` + Retry-After | Rate limiting | Read status/Retry-After if ACAO/ACAC/ACEH valid |
| `GET 503`/`504` from proxy | Service overloaded / upstream timeout | Inspect gateway logs and CORS on error paths |

**There is no HTTP status called a "CORS status".** The browser runs the CORS check on the response, which can make Fetch reject with a network-like error rather than exposing a status to JS.

## 24. Redirects: final origin and credentials may differ

Suppose the frontend calls:

```text
https://api.example.test/account/me
    ↓ 307 Temporary Redirect
https://api-v2.example.test/account/me
```

The origins of `api.example.test` and `api-v2.example.test` differ. Fetch redirect rules, CORS, cookie scope, and rules for sensitive request headers affect the outcome.

### Illustrative HTTP response

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/account/me
Content-Length: 0

```

**`307`/`308` preserve the method when clients follow redirects automatically**; for `POST`/`PUT` with sensitive bodies, inspect the redirect target and never forward bodies to unverified hosts.

### What to check

- Is the destination origin after redirect permitted under the applicable policy?
- Host-only cookies on `api.example.test` may not be sent to `api-v2.example.test`.
- App-sent `Authorization` headers can be stripped under cross-origin redirect rules; do not assume they are always kept.
- Does the final actual response have ACAO/ACAC matching the **frontend page's origin**?
- Preflight may be required under Fetch rules for post-redirect requests.
- Browser support/conditions for preflight redirects have compatibility nuances requiring testing; avoid complex preflight redirect chains.

### Rejecting redirects upfront if needed

```js
await fetch('https://api.example.test/private/export', {
  credentials: 'include',
  redirect: 'error'
});
```

`redirect: 'error'` tells Fetch to reject redirects instead of following automatically. This helps when policy forbids sending follow-up requests to unexpected redirect destinations; do not only check `response.redirected` after redirection has already occurred.

## 25. HTTP/1.1, HTTP/2, and HTTP/3: semantics of `*` do not change

In HTTP/1.1, a request has:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>

```

Response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"id":7}
```

In HTTP/2 or HTTP/3, logical field description:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /account/me
origin: https://app.example.test
cookie: sid=<session-cookie>
```

Logical response:

```text
:status: 200
access-control-allow-origin: https://app.example.test
access-control-allow-credentials: true
content-type: application/json
```

This is a **conceptual representation**, not raw HTTP/2/HTTP/3 frames. HTTP fields are case-insensitive; HTTP/2 and HTTP/3 transmit field names in lowercase. **CORS wildcard and credentials mode do not change by HTTP version.**

**TLS handshake failure, TCP reset, QUIC connection failure, or HTTP/2 stream reset** can make Fetch reject without an HTTP response; do not infer `403`/`504` from a network error alone.

## 26. Spring Web MVC: configuring exact origins and ACAC

For a Java application using Spring Web MVC, with frontends:

```text
https://app.example.test
https://admin.example.test
```

and API:

```text
https://api.example.test
```

Centralized CORS configuration:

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

### Why use explicit `allowedOrigins`

With `allowCredentials(true)`, do not use `allowedOrigins("*")` as a valid credentialed access configuration. Declare trusted origins. Spring handles permitted source origins properly instead of requiring developers to echo headers arbitrarily.

| Spring config | Related response header |
|---|---|
| `allowedOrigins(...)` | `Access-Control-Allow-Origin` |
| `allowCredentials(true)` | `Access-Control-Allow-Credentials: true` |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` |
| `exposedHeaders(...)` | `Access-Control-Expose-Headers` |
| `maxAge(600)` | `Access-Control-Max-Age` |

**`allowedOrigins` does not create session cookies, verify tokens, enable CSRF protection, or fix authorization bugs.** Those belong to security and business layers.

### Can `allowedOriginPatterns` be used with credentials?

Some Spring versions support **`allowedOriginPatterns`** to configure origin matching. The framework can respond with the **specific matched origin** rather than the literal pattern. Yet framework support **does not make accepting all `*.example.test` safe**.

For credentialed APIs:

- Prefer an **exact-origin list** whenever possible.
- If patterns are used for multi-tenancy, restrict scheme, port, and the set of ownership-verified domains.
- Avoid patterns covering subdomains where users can publish untrusted content/websites.
- Test invalid origins, deleted tenants, subdomain takeovers, and staging origins.
- Verify the **actual ACAO header** is a valid serialized origin, not `https://*.example.test`.

## 27. Spring Security: designate one source of CORS policy

In applications with Spring Security, `OPTIONS` typically **carries no cookies/credentials**, so security filters must not demand a session on preflight and return `401` before the CORS handler applies policy.

One way to configure `CorsConfigurationSource` for Spring Security:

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
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type",
            "If-Match", "X-CSRF-Token"
        ));
        cors.setExposedHeaders(List.of(
            "ETag", "Retry-After", "X-Request-ID"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

Example excerpt in `SecurityFilterChain`:

```java
// Spring Security 6: integrate CORS into the filter chain.
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization, and CSRF remain configured separately
// per cookie/session model, permissions, and application data protection.
```

**Do not copy both the Spring MVC configuration in Section 26 and this Spring Security configuration simultaneously without defining how they interact.** They illustrate options for choosing **one clear CORS policy source**, avoiding conflicting ACAO/ACAC headers across layers.

### Expected processing order

```text
Browser
  → Gateway / load balancer
  → CORS handling in security/filter chain
  → Authentication and CSRF for actual request
  → Authorization / controller
  → Response with proper ACAO/ACAC for allowed origin
```

**Never drop authentication across the whole API** merely because preflight lacks cookies. Preflight is evaluated per CORS policy; the actual request must still undergo full security.

## 28. Node/Express pseudo-code: selecting origin before responding

To understand the logic independently of frameworks, below is **JavaScript-syntax pseudo-code**, not complete Express middleware:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);
const allowedMethods = new Set(['GET', 'POST', 'PUT']);
const allowedHeaders = new Set([
  'content-type', 'authorization', 'x-csrf-token'
]);

function selectCorsPolicy(origin, requestedMethod, requestedHeaders) {
  if (!allowedOrigins.has(origin)) return null;

  if (requestedMethod !== null && !allowedMethods.has(requestedMethod)) {
    return null;
  }

  for (const name of requestedHeaders) {
    if (!allowedHeaders.has(name.toLowerCase())) return null;
  }

  return {
    allowOrigin: origin,
    allowCredentials: true,
    allowMethods: ['GET', 'POST', 'PUT'],
    allowHeaders: ['Content-Type', 'Authorization', 'X-CSRF-Token']
  };
}
```

**Production notes:**

- Parse and validate `Origin` and field names using an HTTP framework; avoid accepting malformed/multiple headers as a valid origin.
- When not a preflight, `Access-Control-Request-Method` is absent; handle that properly.
- On the actual request, sent header names may differ from preflight; the backend must still validate all data/credentials.
- Do not let attacker-supplied request methods/headers alter the allowlist unexpectedly.
- `Vary` must be **merged** with existing values, not arbitrarily overwritten.
- You may deny CORS by omitting ACAO, yet backend auth/authorization must never depend on missing ACAO.
- Prefer a maintained CORS library/framework over implementing every Fetch edge case by hand.

## 29. JavaScript Fetch: reading credentialed HTTP responses properly

An illustrative client:

```js
async function loadAccount() {
  let response;
  try {
    response = await fetch('https://api.example.test/account/me', {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      possibleCauses: [
        'CORS ACAO/ACAC mismatch',
        'TLS/DNS/connection failure',
        'CSP connect-src or mixed content',
        'Abort or browser policy'
      ]
    };
  }

  const contentType = response.headers.get('Content-Type') || '';
  if (response.status === 401) {
    return { kind: 'authentication_required', status: 401 };
  }
  if (response.status === 403) {
    return { kind: 'access_denied', status: 403 };
  }
  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }
  if (!contentType.includes('application/json')) {
    return { kind: 'unexpected_media_type', contentType };
  }
  try {
    return {
      kind: 'success',
      status: response.status,
      body: await response.json()
    };
  } catch {
    return { kind: 'invalid_json' };
  }
}
```

### Why not map `TypeError` to `403`?

`fetch()` **does not reject merely because the server returned HTTP `401`, `403`, `404`, or `500`** when JS is allowed to read the actual response. Conversely, a CORS failure generally causes Fetch to reject like a network error **without supplying `Response.status`**. Inspect Network, Console, and gateway logs rather than guessing a status.

### Do not auto-retry POST/PUT after rejection

If the server created an order or updated data while the response lacked ACAC, JS may be unable to read the outcome. Blindly retrying can duplicate the action. Design **idempotency keys, status verification, and retry policies** when needed.

## 30. XMLHttpRequest: `withCredentials` and exact ACAO

With XHR:

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', 'https://api.example.test/account/me');
xhr.withCredentials = true;

xhr.onload = () => {
  console.log('HTTP status:', xhr.status);
  console.log('Content-Type:', xhr.getResponseHeader('Content-Type'));
};

xhr.onerror = () => {
  console.log('CORS or network failure');
};

xhr.send();
```

`xhr.withCredentials = true` is the mechanism requesting cross-origin XHR with credentials per browser rules, analogous to needing `credentials: 'include'` in Fetch.

The response must include:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

and cookie policies still apply. **XHR does not bypass CORS just because it is an older API**, cannot read `Set-Cookie` via `getResponseHeader()`, and does not accept wildcard ACAO for credentialed responses.

## 31. `curl`: four origin and wildcard tests

**Note:** `example.test` is an illustrative domain. Substitute an authorized environment; never put real session cookies/tokens into shared terminal logs.

### Test A — Permitted origin

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/account/me
```

Expected CORS permission response:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store

```

Here `401` merely illustrates when **curl sends no valid session cookie**; CORS headers can still be emitted for an allowed origin. Never treat ACAO/ACAC as login proof.

### Test B — Second origin in allowlist

```bash
curl -i \
  -H 'Origin: https://admin.example.test' \
  https://api.example.test/account/me
```

If the origin is permitted, ACAO should be:

```http
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

### Test C — Disallowed origin

```bash
curl -i \
  -H 'Origin: https://untrusted.example.org' \
  https://api.example.test/account/me
```

The server must not grant credentialed CORS permission to this origin if it is not allowlisted. The specific HTTP status depends on API policy; **CORS does not mandate a `403` status**.

### Test D — Credentialed PUT preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type, x-csrf-token' \
  https://api.example.test/account/settings
```

Expected preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Curl only inspects the server's HTTP response.** It does not enforce Fetch credentials mode, CORS checks, cookie store/blocked reasons, or preflight caching like a browser. Browser DevTools is where actual behavior is verified.

## 32. Java `HttpClient`: observing HTTP without enforcing browser CORS

Java 11+ `java.net.http.HttpClient` can retrieve status and headers regardless of ACAO/ACAC:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsOriginProbe {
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

        System.out.println("HTTP: " + response.statusCode());
        System.out.println("ACAO: " +
            response.headers().firstValue("Access-Control-Allow-Origin")
                .orElse("(missing)"));
        System.out.println("ACAC: " +
            response.headers().firstValue("Access-Control-Allow-Credentials")
                .orElse("(missing)"));
    }
}
```

This code **does not automatically send cookies or prove user authentication**, so it may receive `401`. Java clients do not apply browser SOP/CORS, yet the server can still enforce TLS, authentication, authorization, and network requirements.

**Do not use "Java/curl can read JSON" to conclude "browser Fetch will read JSON".** Browsers must evaluate credentials mode and CORS response headers.

## 33. DevTools: inspecting wildcards and selected origin

Open **Network**, **Console**, and **Application/Storage → Cookies** in the browser. Do not look only at a single `Access-Control-Allow-Origin` line: inspect **request creation conditions, preflight, actual response, and cookie policy**.

| Order | What to check | Question |
|---|---|---|
| 1 | **Page origin** | What is `window.location.origin` really? |
| 2 | **Request URL** | Does the API share scheme/host/port with the page? |
| 3 | **Fetch credentials mode** | `omit`, default `same-origin`, or `include`? |
| 4 | **Request `Origin`** | Which serialized origin did the browser send? |
| 5 | **Cookie header / cookie store** | Is there an eligible cookie? Blocked for SameSite/privacy/expiry? |
| 6 | **Preflight OPTIONS** | Triggered by PUT/DELETE/JSON/Authorization/custom headers? |
| 7 | **Preflight ACAO** | Exact origin or `*`? |
| 8 | **Preflight ACAC** | Exact `true` when credentials mode is `include`? |
| 9 | **ACAM/ACAH** | Are intended method and header names allowed? |
| 10 | **Actual request** | Was it sent after OPTIONS? Any side effects? |
| 11 | **Actual ACAO/ACAC** | Does the final response have exact origin + ACAC `true`? |
| 12 | **Multiple CORS headers** | Did gateway and backend emit duplicate/conflicting ACAOs? |
| 13 | **`Vary: Origin`** | Are variants cached properly when ACAO varies by Origin? |
| 14 | **Cache controls** | Is `Cache-Control: private/no-store` present for private personal data? |
| 15 | **Console errors** | CORS mismatch or CSP, TLS, mixed content, abort, network failure? |
| 16 | **Redirects** | Did destination origin, cookie scopes, and final response change? |
| 17 | **Error path** | Was `401`/`403`/`502` emitted by filter/gateway or controller? |

### Case A — Network shows `200`, yet Fetch rejects

Check:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

If Fetch used `credentials: 'include'`, this is a **wildcard CORS error**. HTTP `200` can still be a real server response. The browser CORS check blocks JS from reading it.

### Case B — Cookies absent despite valid ACAO/ACAC

Inspect credentials mode, cookie `Domain`/`Path`/`Secure`/`SameSite`, expiry, and **blocked/excluded reasons**. ACAO/ACAC do not force cookies to be sent.

### Case C — OPTIONS `204` yet PUT is never sent

Check preflight ACAO/ACAC, ACAM/ACAH, and whether wildcard was used with `include`. `204` **alone is not enough**.

### Case D — OPTIONS valid, actual `401`

CORS may be correct while the session/token is invalid. If the actual response has valid ACAO/ACAC, JS can read `401`; address authentication instead of loosening CORS.

### Case E — OPTIONS `401` due to missing cookie

Standard preflight carries no credentials. Inspect security filters/gateways; never disable auth on the actual endpoint.

### Case F — Two frontends alternate getting the wrong ACAO

`app.example.test` receives `admin.example.test`'s ACAO or vice versa. Possibly a cache/CDN ignored `Vary: Origin` or a middleware overwrote the header. Compare raw responses and cache metadata.

### Case G — Response has two ACAO fields

Gateway adds `*` while Spring adds an exact origin. The browser may reject because ACAO lacks a single valid value. Designate one CORS policy source.

### Case H — `credentials: 'include'` yet ACEH `*` does not expose ETag

Wildcard ACEH does not work with `include`. List `ETag` explicitly if it must be read, and remember `Set-Cookie` remains forbidden.

### Case I — `GET` without OPTIONS, yet CORS fails

`GET` with safelisted headers and `credentials: 'include'` can **skip preflight**. The actual response still needs exact ACAO + ACAC `true`.

### Case J — Second PUT has no OPTIONS

The preflight cache may still be valid. Do not conclude `PUT` became a safelisted method.

### Case K — JavaScript sees `TypeError: Failed to fetch`

Do not map it directly to HTTP `403` or `504`. CORS, DNS/TLS, CSP `connect-src`, mixed content, client abort, or connection failures can all cause Fetch to reject.

## 34. Table of 28 scenarios: choosing wildcard or exact origin

Assume source origin is `https://app.example.test` and API is `https://api.example.test`, unless a row states otherwise:

| # | Scenario | Policy / expected result |
|---|---|---|
| 1 | Public GET with `omit` mode | ACAO `*` may fit |
| 2 | Public GET with default `same-origin`, cross-origin URL | ACAO `*` may fit |
| 3 | Public GET with `include` mode | **Do not** use ACAO `*` if JS needs to read |
| 4 | Account GET with cookie and `include` | Exact ACAO + ACAC `true` |
| 5 | `include` + ACAO `*` + ACAC `true` | CORS **fails** |
| 6 | `include` + exact ACAO, missing ACAC | CORS **fails** |
| 7 | `include` + exact ACAO, ACAC `True` | CORS **fails** |
| 8 | `include` + exact ACAO, ACAC `true` | Can pass CORS if other conditions match |
| 9 | `include` yet browser sends no cookie | Wildcard ACAO **still invalid** |
| 10 | Source `https://app.example.test`, ACAO `https://example.test` | Origin mismatch |
| 11 | HTTPS source, HTTP ACAO same hostname | Scheme mismatch |
| 12 | Source port 443, ACAO port 8443 | Port mismatch |
| 13 | ACAO `https://*.example.test` | **Not** a valid serialized ACAO origin |
| 14 | ACAO contains two comma-separated origins | Invalid as an ACAO list |
| 15 | Two conflicting ACAO fields | CORS can be rejected |
| 16 | Server reflects all Origins with ACAC `true` | Risk of granting read access to untrusted sites |
| 17 | Server checks origin via exact allowlist | Clear and appropriate design direction |
| 18 | Server allows `Origin: null` by default with credentials | Risk due to opaque origins |
| 19 | Preflight `include` has ACAO `*` | Browser rejects preflight |
| 20 | Preflight `include` has ACAM `*` for PUT | Not treated as wildcard; list PUT |
| 21 | Preflight `include` has ACAH `*` for X-CSRF-Token | Not treated as wildcard; list name |
| 22 | Preflight non-include has ACAH `*`, needs Authorization | `Authorization` must be handled **explicitly** |
| 23 | ACEH `*` with `omit` mode | Can expose non-forbidden response headers |
| 24 | ACEH `*` with `include` mode | No wildcard semantics |
| 25 | ACEH `Set-Cookie` with any mode | JS cannot read `Set-Cookie` |
| 26 | ACAO chosen dynamically by Origin with HTTP cache | Inspect `Vary: Origin` and cache policy |
| 27 | Request lacks Origin | Do not treat automatically as trusted same-origin browser |
| 28 | Curl sets spoofed Origin, reads response | Does not prove browser CORS or user auth |

## 35. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "`*` in CORS always means everything." | The meaning of `*` depends on the **specific header and credentials mode**. |
| "ACAO `*` + ACAC `true` allows all cookies." | Invalid for credentials mode `include`. |
| "ACAC `true` fixes wildcard ACAO." | No; a matching specific-origin ACAO is required. |
| "Exact ACAO makes ACAC unnecessary." | With `include`, ACAC `true` is required. |
| "`Access-Control-Allow-Credentials: false` is the standard way to deny." | The permitting token is `true`; generally omit the header when denying. |
| "`True` and `true` are identical." | ACAC requires the exact value `true`. |
| "No cookie sent means ACAO `*` becomes valid with `include`." | The Fetch CORS check inspects credentials mode, not wire Cookies. |
| "Attaching `Authorization` means Fetch `include`." | App-supplied `Authorization` and browser credentials mode are two distinct mechanisms. |
| "Use ACAO for two comma-separated origins." | ACAO does not accept such a list. |
| "Emit two different ACAOs so the browser picks one." | Multiple/conflicting ACAOs can cause CORS failure. |
| "`Access-Control-Allow-Origin: https://*.example.test` is valid." | No; ACAO is literal `*` or a serialized origin. |
| "Just `endsWith` parent domain is safe." | No; requires origin trust/ownership, scheme, host, port. |
| "Every subdomain of the same company is trusted." | Subdomains/tenants/staging can have different trust levels. |
| "`Origin: null` is definitely localhost." | `null` can be an untrusted opaque origin. |
| "Missing `Origin` proves same-origin browser." | No; client/request type may differ. |
| "Origin is an unforgeable credential." | Non-browser HTTP clients can set `Origin` manually. |
| "Wildcard ACAM always works with `include`." | `*` has no wildcard semantics for `include`. |
| "ACAM must contain OPTIONS because preflight uses OPTIONS." | What matters is the intended main request method. |
| "ACAM allows the user to delete data." | Authorization must still check user/resource. |
| "Wildcard ACAH allows bearer `Authorization`." | `Authorization` is a non-wildcard request-header name and must be explicit. |
| "ACAH lists response headers scripts read." | ACAH is for request headers; ACEH is for response headers. |
| "ACEH `*` opens all headers with `include`." | Not a wildcard under `include`. |
| "ACEH `Set-Cookie` lets you read sessions." | `Set-Cookie` is a forbidden response-header name. |
| "Fetch `include` forces cookies to be sent." | Cookie policies/expiry/partitioning still decide. |
| "Same-site means same-origin." | SOP/CORS check scheme/host/port; `SameSite` checks site relationships. |
| "`SameSite=Strict` stops all CSRF." | Sibling subdomains and threat models require separate evaluation. |
| "Missing ACAO means the request never ran." | The request may cause side effects before the browser blocks reading. |
| "Preflight is a test PUT call with a body." | `OPTIONS` only queries policy and carries no business body. |
| "OPTIONS passing means the user is logged in." | Preflight does not replace actual request authentication. |
| "`Vary: Origin` partitions caches by user." | Origin is not a user; private data needs cache privacy/auth. |
| "`Access-Control-Max-Age` is the cookie TTL." | That is preflight result caching. |
| "Credentialed GET always sends OPTIONS." | Credentials mode alone does not force preflight. |
| "Curl succeeding means browser CORS succeeds." | Curl does not enforce SOP/CORS like browsers. |
| "`no-cors` is how to bypass CORS errors to read JSON." | Opaque responses do not expose real body/status. |
| "HTTP/3 changes CORS `*`." | Framing differs; CORS semantics do not change. |
| "Fetch rejecting means the server wrote no data." | The request may have been processed before an error/CORS block on the response. |

## 36. Practice exercises and answers

**Scenario 1 — Wildcard ACAO.** Frontend uses `credentials: 'include'` to call `GET /account/me`. Server returns ACAO `*` and ACAC `true`. Can JavaScript read the JSON?

**Answer:** **No**, because wildcard ACAO is invalid with `include` mode. Exact origin + ACAC `true` is required when other conditions align.

**Scenario 2 — No cookie.** Same request as above, yet the cookie expired so the browser sends no `Cookie`. Does ACAO `*` become valid?

**Answer:** **No.** The CORS check still inspects `include` mode, not whether `Cookie` appeared.

**Scenario 3 — Public endpoint.** GET public catalog data, Fetch mode `omit`. Can ACAO `*` be used?

**Answer:** **Possibly**, if the API truly intends to publish the response to all origins and other CORS conditions hold.

**Scenario 4 — Exact origin.** Request `Origin: https://app.example.test` and response ACAO `https://app.example.test`, ACAC `true`. Does this prove the user is authorized?

**Answer:** **Not yet.** That is only CORS permission; the backend must still authenticate/authorize the user.

**Scenario 5 — Missing ACAC.** Browser mode `include`, exact ACAO yet missing ACAC. Result?

**Answer:** **CORS check fails** for the credentialed response.

**Scenario 6 — Capitalized ACAC.** Server returns `Access-Control-Allow-Credentials: True`. Does the browser treat it as `true`?

**Answer:** **No.** The permitting value is exact `true`.

**Scenario 7 — Multiple origins.** API wants to permit `app` and `admin`, returning ACAO `https://app.example.test, https://admin.example.test`. Is that right?

**Answer:** **Wrong.** Select **one** allowlist-matched origin per response.

**Scenario 8 — Wildcard subdomain.** ACAO contains `https://*.example.test`. Does the browser interpret it as a glob?

**Answer:** **No.** HTTP ACAO does not support glob patterns; frameworks may support patterns in configuration yet must emit a specific serialized origin.

**Scenario 9 — Different child origin.** Request from `https://app.example.test`, response ACAO `https://example.test`. Is that sufficient because they share a registrable domain?

**Answer:** **No.** Exact origin has a different host.

**Scenario 10 — Default port.** Page `https://app.example.test:443` vs. `https://app.example.test`. Are they the same origin?

**Answer:** **Yes** after default HTTPS port normalization, though non-default ports are different origins.

**Scenario 11 — Http vs. Https.** ACAO `http://app.example.test` for a request from `https://app.example.test`. Valid?

**Answer:** **No**, schemes differ.

**Scenario 12 — Origin null.** A sandboxed frame generates `Origin: null`. Should an API return ACAO `null` + ACAC `true` by default?

**Answer:** **No**, because multiple opaque origins can serialize to `null`. Consider only with a very specific policy after risk assessment.

**Scenario 13 — Missing Origin.** API receives a request with no `Origin`. Can it treat it as a "trusted same-origin browser"?

**Answer:** **No.** Do not infer provenance/trust solely from an absent header.

**Scenario 14 — Reflecting every Origin.** Server sets ACAO to any request `Origin` with ACAC `true`. Problem?

**Answer:** Can let untrusted websites read credentialed responses. An exact-origin allowlist is required.

**Scenario 15 — Suffix matching.** Policy uses `origin.endsWith('example.test')`. Is that enough?

**Answer:** **No.** Risks fake hostnames, fails to validate scheme/port and subdomain ownership.

**Scenario 16 — Arbitrary tenant.** One tenant adds its own origin to the list allowed to access another tenant's session data. Is that safe?

**Answer:** **No.** Ownership verification, tenant boundaries, and separate resource authorization are needed.

**Scenario 17 — Preflight wildcard ACAO.** Browser needs preflight before an `include` PUT; OPTIONS returns ACAO `*`. Is the actual PUT sent?

**Answer:** **No** under the failed-preflight flow. The browser rejects before sending the main PUT.

**Scenario 18 — Actual wildcard after preflight pass.** OPTIONS is right, PUT is sent, and server returns 200 with ACAO `*`. Did the operation update data?

**Answer:** **It may have updated.** JS is still blocked by CORS from reading 200, yet the side effect occurred.

**Scenario 19 — ACAM `*`.** Credentialed PUT preflight receives `Access-Control-Allow-Methods: *`. Sufficient?

**Answer:** **`*` must not be treated as a wildcard** in `include` mode; list `PUT` explicitly.

**Scenario 20 — ACAH `*`.** Credentialed preflight has `X-CSRF-Token`; server returns only ACAH `*`. Should you rely on it?

**Answer:** **No** in `include` mode. List `X-CSRF-Token` and needed header names.

**Scenario 21 — Non-wildcard Authorization.** Fetch `omit` mode yet carries `Authorization: Bearer ...`; server only returns ACAH `*`. Guaranteed sufficient?

**Answer:** **No.** `Authorization` is a non-wildcard request-header name; declare it explicitly.

**Scenario 22 — ACEH `*`.** Credentialed GET gets ACEH `*`, needs to read ETag. Does it expose all response headers?

**Answer:** **No** in `include` mode; list `ETag` in ACEH.

**Scenario 23 — Set-Cookie.** ACEH includes `Set-Cookie`. Can JS read the response cookie with `headers.get('Set-Cookie')`?

**Answer:** **No.** `Set-Cookie` is a forbidden response-header name.

**Scenario 24 — Cross-origin same-site.** `https://app.example.test` calls `https://api.example.test`. Can a `SameSite=Lax` cookie be sent?

**Answer:** **Possibly** because the request is same-site, if cookie scope and `include` mode align. CORS is still needed since origins differ.

**Scenario 25 — Third-party cookie.** ACAO/ACAC are both right, yet the browser blocks third-party cookies. Does ACAC force sending them?

**Answer:** **No.** Cookie policies are independent.

**Scenario 26 — OPTIONS 401.** Preflight lacks cookies so an auth filter returns 401. How to fix?

**Answer:** Let the CORS processor handle preflight per policy before mandatory auth; retain authentication and CSRF protection on the main request.

**Scenario 27 — Preflight passes then 403.** Actual PUT returns `403` despite valid ACAO/ACAC. Is CORS wrong?

**Answer:** **Not necessarily.** The user may lack permission for the action; check authorization.

**Scenario 28 — Vary.** Two origins are permitted; CDN serves origin A's ACAO to origin B. What is needed?

**Answer:** Check `Vary: Origin`, cache keys, edge config, and ACAO source; do not use `Vary` instead of private-data controls.

**Scenario 29 — User data in cache.** API has `Vary: Origin`, yet a shared cache is shared across users A and B on the same origin. Is it safe?

**Answer:** **Not yet.** Different users share the same `Origin`; separate cache controls such as `private`/`no-store`, cache keys, and authorization are required.

**Scenario 30 — Gateway error.** API gateway returns 502 without ACAO/ACAC; frontend sees only a Fetch rejection. Did the controller necessarily run?

**Answer:** **No.** The gateway can emit responses before the controller; diagnose logs at the right layer.

**Scenario 31 — CORS and CSRF.** Form POST can be sent without preflight, even without permission to read the response. Is CORS enough against CSRF?

**Answer:** **No.** The server needs appropriate CSRF controls, auth/authorization, and cookie policy.

**Scenario 32 — CORS and HTTP versions.** Does switching an API from HTTP/1.1 to HTTP/2 let you use ACAO `*` with `include`?

**Answer:** **No.** CORS wildcard semantics do not change by HTTP version.

**Scenario 33 — Curl.** Curl manually attaches `Origin: https://app.example.test` and reads the response. Does that prove browser CORS will pass?

**Answer:** **No.** Curl does not enforce browser SOP/CORS/credentials mode.

**Scenario 34 — Opaque response.** Developer uses `mode: 'no-cors'` and sees `status === 0`. Did the API return HTTP status 0?

**Answer:** **No.** This is usually an opaque filtered response, not a real HTTP status.

**Scenario 35 — Post retry.** POST created an order yet the actual response was blocked by CORS. Retry immediately?

**Answer:** **No.** Verify outcome, idempotency key, and retry policy before resending.

## 37. Configuration, testing, and deployment checklist

1. **Determine complete source origin:** scheme, hostname, effective port.
2. **Distinguish same-site and same-origin**; sibling subdomains can still be cross-origin.
3. **Determine real credentials mode:** `omit`, `same-origin`, `include`.
4. **Do not infer credentials mode solely from whether `Cookie` is present.**
5. **With `include` mode, never use ACAO `*`** if the browser should let JS read the response.
6. **Use exact serialized origin in ACAO** after checking the allowlist.
7. **Return ACAC with exact value `true`** when credentialed CORS is designed for the request.
8. **Never send ACAO containing multiple comma-separated origins.**
9. **Never emit conflicting multiple ACAO fields** between proxy and backend.
10. **Never use literal `https://*.example.test` as ACAO.**
11. **Never reflect arbitrary `Origin` with ACAC `true`.**
12. **Avoid unchecked substring/suffix regexes**; manage exact origins and tenant ownership.
13. **Never allow `Origin: null` or missing `Origin`** as a trusted source by default.
14. **Give preflight responses matching ACAO/ACAC for credentialed requests**, along with required ACAM/ACAH.
15. **Remember preflight typically has no credentials**; do not demand session cookies on `OPTIONS`.
16. **List actually allowed methods in ACAM**, avoiding `*` when `include`.
17. **List request header names in ACAH**, especially `Authorization` and `X-CSRF-Token`.
18. **If JS needs non-safelisted response headers**, list ACEH; wildcard ACEH is not a wildcard with `include`.
19. **Never expect `Set-Cookie` to be exposed**, even if ACEH includes that name.
20. **Actual responses must also carry matching ACAO/ACAC**, not just `OPTIONS`.
21. **Inspect error responses from security filters/gateways**, not only controller successes.
22. **Keep auth/authorization/CSRF validation on actual requests.**
23. **Verify Cookie Domain/Path/Secure/HttpOnly/SameSite/expiry.**
24. **Check third-party-cookie/partitioning restrictions** when cookies are missing.
25. **Test disallowed origins and `Origin: null` too**, not just the happy path.
26. **If selecting ACAO dynamically, use `Vary: Origin` properly** and check the CDN.
27. **Distinguish preflight cache `Access-Control-Max-Age` from HTTP `Cache-Control`/`Vary`.**
28. **Protect account data from shared caching** with appropriate policies.
29. **Check redirect chains**, cookie scopes, `Authorization`, and final origin.
30. **Do not use `no-cors` to read JSON or bypass ACAO rules.**
31. **Use browser DevTools to verify CORS**; curl/Java are only for inspecting HTTP.
32. **Do not assign an HTTP status to a Fetch rejection without a readable `Response`.**
33. **Do not blindly retry POST/PUT after CORS/network errors** if side effects may have occurred.
34. **Establish one clear CORS responsibility layer** across Spring, security filters, and gateways.
35. **Test over HTTP/1.1, HTTP/2, and HTTP/3 as needed**, without assuming framing changes CORS semantics.

**Conclusion:** `*` in CORS **does not have the same meaning in every header**. With **Fetch credentials mode `include`**, ACAO `*` **is invalid**, while `*` in ACAM, ACAH, and ACEH **does not act as a wildcard** under their respective rules; `Authorization` also must be allowed explicitly in request headers. A credentialed API should **select one exact origin from a verified allowlist**, respond with **exact ACAO + ACAC `true`** for eligible requests, handle `Vary: Origin`, and protect caches. Regardless of CORS policy, **cookie attributes, browser privacy controls, authentication, authorization, CSRF protection, and HTTP semantics** must still be verified independently. Understanding these boundaries lets frontends and Java APIs communicate accurately, prevents hard-to-diagnose wildcard failures, and avoids widening data access unintentionally.

### References

- [WHATWG Fetch — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): ACAO/ACAC, CORS checking algorithm, and wildcards with credentials.
- [WHATWG Fetch — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): OPTIONS, allowed methods, and allowed request headers.
- [WHATWG Fetch — CORS non-wildcard request-header name](https://fetch.spec.whatwg.org/#cors-non-wildcard-request-header-name): `Authorization` exception.
- [WHATWG Fetch — CORS-exposed header-name list](https://fetch.spec.whatwg.org/#cors-exposed-header-name-list): wildcard ACEH and readable response headers.
- [WHATWG Fetch — CORS-preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): pre-check result caching.
- [WHATWG Fetch — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): `Set-Cookie` unreadable by JavaScript.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): serialized origin scheme/host/port.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, redirects, statuses, request/response headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, `Cache-Control`, shared/private caches.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): exact origins and wildcards.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials): `true` value, credentialed requests.
- [MDN — Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers): wildcard request headers and `Authorization`.
- [MDN — Access-Control-Allow-Methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Methods): intended methods in preflight.
- [MDN — Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers): wildcard by credentials mode.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): allowlists, preflight, and credentials explained.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): `omit`, `same-origin`, `include`.
- [Spring Security — CORS integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): Spring Security filter chain and CORS handling.
- [Spring Framework — CORS configuration](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): origins, origin patterns, credentials, and Web MVC policy.
