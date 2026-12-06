# Caller Context, Desired Data Types, and Authentication Information

When an HTTP request arrives at a server, more than just the **method** and **URL** determine how it is handled. The client can also send information about **the context that initiated the request**, **the desired representation type**, and **authentication credentials**. These three groups of data are easily confused: `Origin` is not user identity; `Accept` does not describe the body the client is sending; and `Authorization` does not guarantee the user has permission for every resource.

Within the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, this lesson connects reading URLs, methods, headers, and bodies with common issues in the request–response journey: **content negotiation**, **CORS**, **authentication/authorization**, **caching**, **redirects**, protocol version differences, and errors when requests traverse proxies. The goal is to understand the true semantics of HTTP fields and their trust limits.

After this lesson, you will be able to:

- Identify the **target server** and **calling context** without confusing `Host` with `Origin`, `Referer`, or the connection's IP address.
- Read `Accept`, `Accept-Language`, and `Accept-Encoding` and distinguish them from `Content-Type` and `Content-Encoding`.
- Explain the roles of `Authorization`, session cookies, `401`, `403`, and `407` responses, and authentication challenge fields.
- Analyze a CORS request with preflight, and understand the limits of CORS and `Sec-Fetch-*` headers.
- Diagnose errors caused by proxies, caching, authentication, or content negotiation using HTTP examples and `curl`.

## 1. Reading a complete request with all three groups of information

Suppose a web app at `https://app.example.test` calls the API `https://api.example.test` to fetch a report:

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Referer: https://app.example.test/
Accept: application/json
Accept-Language: vi, en;q=0.7
Accept-Encoding: br, gzip
Authorization: Bearer TOKEN_REDACTED

```

This example models a typical request from a **browser configured to send a bearer token**; actual headers depend on request type, browser policies, and the application. `TOKEN_REDACTED` is only a placeholder, not a usable token.

| Group | HTTP field | Meaning |
|---|---|---|
| Target | `Host: api.example.test` | Which logical server the request targets; mandatory in HTTP/1.1. |
| Source/context | `Origin: https://app.example.test` | Origin of the context initiating the request, especially important for CORS. |
| Source/context | `Referer: https://app.example.test/` | URI or partial URI of the previous document per referrer policy, if sent. |
| Desired response | `Accept: application/json` | Client prefers receiving a JSON media type representation. |
| Desired response | `Accept-Language: vi, en;q=0.7` | Client prefers Vietnamese, then English at lower preference. |
| Desired response | `Accept-Encoding: br, gzip` | Client advertises content codings it can decode. |
| Credentials | `Authorization: Bearer ...` | Client presents authentication credentials for the server to verify. |

**Method `GET` and path `/v1/reports/r-42`** still specify the operation and resource. The additional fields help the server decide **whether access is allowed**, **which representation to return**, and **whether a browser calling from another origin may read the response**.

A successful response *might* look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin, Accept, Accept-Language
Content-Length: 29

{"id":"r-42","name":"Report"}
```

In this example, the ASCII JSON body is 29 bytes. `Cache-Control: no-store` is an illustrative choice for private report data; it does not mean every authenticated response must use `no-store`. If the server varies `Access-Control-Allow-Origin` by `Origin`, `Vary: Origin` helps caches distinguish CORS header variants. If media type or language varies by request, `Vary` may need to list those corresponding request fields.

> **Three separate questions:** “Where is the request going?” — target URI and `Host`; “Which context initiated the request?” — `Origin`/`Referer` and other signals when present; “What is the sender allowed to do?” — authentication, authorization, and the specific resource. Never substitute the answer to one question for another.

## 2. Caller context: target is not source

### 2.1. `Host` or `:authority` indicates the **target** server

In HTTP/1.1:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test

```

`Host` is the target URI's authority; it does **not** state which web page initiated the request. In HTTP/2 and HTTP/3, standard requests express the target via pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/profile
```

This is a logical display of the header block, not raw bytes on the wire. `:authority` corresponds to the server **receiving** the request; it does not replace the **caller's** `Origin`.

### 2.2. `Origin`: scheme, host, and port of the initiating context

A web **origin** is defined primarily by the normalized triple **scheme + host + port**. Thus:

| URL | Same origin as `https://app.example.test`? |
|---|---|
| `https://app.example.test/dashboard` | Yes — different paths do not change the origin. |
| `https://app.example.test:443/settings` | Yes — default HTTPS port normalizes identically. |
| `http://app.example.test/dashboard` | No — different scheme. |
| `https://api.example.test/profile` | No — different hostname. |
| `https://app.example.test:8443/dashboard` | No — different port. |

Browsers typically send `Origin` on CORS requests and many state-changing requests, though **not every request is required to include `Origin`**. Its value can also be `null` in contexts with an opaque origin; that is not a hostname named “null.”

Example:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

The request targets **`api.example.test`**, initiated from **`app.example.test`**. The `Origin` header **is not proof of identity**: non-browser clients can craft or modify this header at will. The server can use it for CORS policies or supplementary CSRF checks, but **must never grant access solely because `Origin` matches an allowed domain**.

### 2.3. `Referer`: reference URI, not an auth token

The standard field name is spelled **`Referer`** (a historical misspelling of “referrer”). It can provide the address of the document initiating the navigation or request, for example:

```http
GET /assets/chart.svg HTTP/1.1
Host: cdn.example.test
Referer: https://app.example.test/dashboard

```

`Referer` may be **omitted or truncated** due to `Referrer-Policy`, privacy policies, request types, or browser rules; do not assume the full path is always present. Servers should avoid logging or inferring unnecessary personal data from this field. Non-browser clients can also set it to any arbitrary value.

**Quick distinction:** `Origin` carries only the **origin** without path/query; `Referer` can carry a **reference URI** or only the origin depending on policy; `Host` carries the **target authority**.

### 2.4. `User-Agent` and Fetch Metadata are contextual info

`User-Agent` is a self-declared description of client software. It helps with compatibility and diagnostics, yet can be altered, spoofed, or reduced by browsers.

Modern browsers can send **Fetch Metadata request headers** such as:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty

```

`Sec-Fetch-Site` indicates the relationship between initiator and target by *site* (e.g., `same-origin`, `same-site`, `cross-site`, or `none`); `Sec-Fetch-Mode` and `Sec-Fetch-Dest` provide additional request context. **Same-site differs from same-origin**: two subdomains can share a site while having different origins. These headers support defense-in-depth policies for web servers, yet do not replace authentication, authorization, or anti-CSRF tokens.

Not every client sends `Sec-Fetch-*`. Server-to-server clients or `curl` may omit them; a server must not blindly conclude a request missing these headers is valid or invalid without a deliberate policy.

### 2.5. Source IP and forwarding headers through proxies

A TCP/QUIC connection has a peer address, but when a client passes through a CDN, reverse proxy, or load balancer, **the application server usually sees the proxy's IP**, not directly the end user's IP.

```mermaid
flowchart LR
    A[Browser / HTTP client] --> B[CDN / Load balancer]
    B --> C[Reverse proxy]
    C --> D[Application]
    B -. Source info normalized by proxy .-> C
    C -. Forwarded / X-Forwarded-For if configured .-> D
```

Systems may use:

- `Forwarded: for=192.0.2.10;proto=https;host=api.example.test` — standardized field describing prior-hop details.
- `X-Forwarded-For: 192.0.2.10, 198.51.100.20` — common convention that can hold an address chain across proxies.
- `X-Forwarded-Proto`, `X-Forwarded-Host` — common conventions for client-facing scheme and host.

**Never trust these values if clients can supply them directly**. The application must know **which trusted proxies** are allowed to add/modify headers, how to strip spoofed values at the edge, and how to select the right hop. A source IP may also represent NAT/VPN or shared networks; IP alone never proves an account's identity or permissions.

## 3. Desired data types: content negotiation

**Content negotiation** is the mechanism by which the client describes characteristics of representations it accepts, and the server picks a suitable representation for the response. Key headers include:

| Request field | What does it describe? | Example |
|---|---|---|
| `Accept` | Accepted media types for the **response**. | `application/json`, `text/html` |
| `Accept-Language` | Preferred language(s) for the representation. | `vi, en;q=0.7` |
| `Accept-Encoding` | Content codings the client can decode. | `br, gzip` |
| `Content-Type` | Media type of **request content** if the client sends a body. | `application/json` |
| `Content-Encoding` | Content coding applied to content sent by the client. | `gzip` |

The last two rows describe **uploaded data**, not response selection. Never confuse `Accept: application/json` with `Content-Type: application/json`.

### 3.1. `Accept` and media ranges

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Accept: application/json, text/html;q=0.8, */*;q=0.1

```

Meaning:

- `application/json`: accepted, default preference `q=1`.
- `text/html;q=0.8`: HTML also accepted, with lower weight.
- `*/*;q=0.1`: other media types accepted at low preference.

Values of `q` range from **0 to 1**, where `q=0` means **not acceptable** for that option. The server must evaluate media range specificity and matching rules, rather than simply sorting strings alphabetically. If `Accept` is absent, the client specifies no media type restriction in this field; the server can choose based on defaults or endpoint rules.

For example, two clients can request the **same target URI** while preferring two representations:

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Accept: text/csv

```

If the endpoint supports both JSON and CSV, the server can return the corresponding media type. If it cannot supply a representation meeting the constraints, it can return **`406 Not Acceptable`**. Under HTTP semantics, a server may also disregard client preferences and return another representation; specific behavior should be documented and tested.

### 3.2. `Accept-Language` and language preferences

```http
GET /docs/getting-started HTTP/1.1
Host: docs.example.test
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5

```

The client prioritizes Vietnamese for Vietnam, then general Vietnamese, then English. This is a **negotiation preference**, not a guarantee that the server has a translation. The response might include:

```http
HTTP/1.1 200 OK
Content-Language: vi
Content-Type: text/html; charset=utf-8
Vary: Accept-Language

```

The block above illustrates **response headers only**, omitting the body and full framing. `Content-Language` describes the intended audience language of the representation; `Vary: Accept-Language` instructs caches to differentiate responses when language selection depends on this field.

### 3.3. `Accept-Encoding` and content compression

```http
GET /assets/app.js HTTP/1.1
Host: cdn.example.test
Accept-Encoding: br, gzip

```

The server may choose `Content-Encoding: br` (Brotli), `gzip`, or return uncompressed content depending on capability and negotiation rules. `Accept-Encoding` **is not TLS**, and `Content-Encoding` describes **representation** coding, unlike `Transfer-Encoding: chunked` which handles **HTTP/1.1 framing**.

If content coding is used to pick a cacheable variant, the response generally needs `Vary: Accept-Encoding`. With command-line tools, rely on client decompression capabilities rather than treating compressed body bytes as directly readable text.

### 3.4. Request `Content-Type` and `415` errors

Suppose an endpoint accepts JSON to generate a report:

```http
POST /v1/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/pdf
Content-Length: 16

{"query":"http"}
```

`Content-Type: application/json` describes the **submitted body**; `Accept: application/pdf` describes the **desired response**. The ASCII JSON body is 16 bytes.

If the API does not support JSON as request content, the server can return **`415 Unsupported Media Type`**. If the server supports the request content yet cannot generate a PDF response matching the client's constraint, it can return **`406 Not Acceptable`**. Neither case can be diagnosed by looking at `Content-Type` or `Accept` in isolation.

## 4. How does content negotiation affect caching?

When responses vary based on request headers, caches need to know which fields participated in representation selection. `Vary` is a **response field** that helps distinguish negotiated responses:

```http
GET /docs/start HTTP/1.1
Host: docs.example.test
Accept: text/html
Accept-Language: vi

```

The response may contain:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=300
Vary: Accept-Language, Accept

```

This example shows response headers only. Another client requesting `Accept-Language: en` may receive different content if the server has an English version. **`Vary` does not change the target URI**; it specifies which request fields must be checked when deciding whether a stored response can be reused.

If the server returns `Access-Control-Allow-Origin` depending on `Origin`, it may need **`Vary: Origin`** to avoid serving the wrong CORS headers from a shared cache. When responses are personalized by token/cookie, apply **appropriate private caching policies**; never assume `Vary: Authorization` alone protects user data. Choose `Cache-Control: private` or `no-store` per business needs and HTTP policy.

## 5. Authentication information: who is calling and what are they allowed to do?

**Authentication** answers “who is the recognized sender or entity?”. **Authorization** answers “which operations on which resources is that entity allowed to perform?”.

For instance, a valid token for user A does not mean user A can read `/users/B/transactions`. The server must check permissions **on each resource and operation**, even after the request passes authentication.

### 5.1. `Authorization` carries client credentials

Typically:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json

```

`Authorization` transmits credentials to the origin server under an **authentication scheme**. Two common schemes:

| Scheme | Format | Notes |
|---|---|---|
| **Bearer** | `Authorization: Bearer <token>` | Anyone holding a valid token can exercise its associated rights within system scope; protect tokens like secrets. |
| **Basic** | `Authorization: Basic <base64-credentials>` | Base64 **is not security encryption**; use only over properly protected connections, usually HTTPS. |

Not every access token is a JWT: tokens can be opaque strings or other formats. Merely reading a token string or decoding a JWT payload **does not verify signature, validity, issuer, audience, or permissions**. The server must validate tokens according to system protocol/contract, checking expiration and authorization rules.

**Avoid placing bearer tokens in path, query, or body just for convenience.** URLs easily surface in history, proxy access logs, or shared links. Headers can also be logged if misconfigured, so enforce HTTPS, redaction, token lifetimes, and proper revocation/rotation.

### 5.2. A `401` response is an authentication challenge

If a resource requires credentials and the request lacks them or presents invalid ones, the server typically returns **`401 Unauthorized`** with one or more challenges in `WWW-Authenticate`:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

`401` has the historical name “Unauthorized,” yet semantically it states the request **lacks valid authentication credentials** for the target resource. A server returning `401` must include an applicable `WWW-Authenticate` challenge. For bearer tokens, the response may add Bearer error details, while avoiding sensitive leaks.

**`403 Forbidden`** means the server understood the request but **refuses to authorize it**. It is typically used when the client is identified yet lacks permission, or is blocked by policy; there is no requirement that every `403` follow successful authentication.

| Scenario | Typical status | What should the client do? |
|---|---|---|
| No credentials when endpoint requires Bearer | `401` + `WWW-Authenticate` | Perform the appropriate login/token-acquisition flow. |
| Token expired or invalid | `401` (may include Bearer challenge details) | Refresh/re-authenticate per contract; avoid infinite retries. |
| Valid token but unauthorized to read resource | `403`, or `404` under resource-hiding policy | Check permissions and target object; never change Host/Origin to bypass checks. |
| HTTP forward proxy requires separate authentication | `407 Proxy Authentication Required` | Use `Proxy-Authenticate` challenge and proxy credentials per policy. |

### 5.3. Proxy authentication differs from origin server authentication

When a client passes through an authenticating HTTP forward proxy, the proxy may respond:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp-proxy"
Content-Length: 0

```

The client uses **`Proxy-Authorization`** to present credentials to the proxy, distinct from `Authorization` intended for the origin server. Never mix the two scopes; especially when using HTTPS over `CONNECT`, proxy and origin have separate responsibilities. Proxies must handle their own credentials safely and not arbitrarily forward them as origin credentials.

### 5.4. Session cookies and CSRF

Many web applications do not send Bearer tokens via JavaScript, instead using **session cookies**:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session=SESSION_REDACTED

```

Browsers automatically attach matching cookies based on domain, path, security, and `SameSite`/credentials policies. The server uses the cookie to look up or verify the session, then checks permissions. Most apps should apply cookie attributes such as **`Secure`**, **`HttpOnly`**, and **`SameSite`** as needed, though they serve different mechanisms:

- `Secure` restricts sending cookies over unprotected connections per browser policy.
- `HttpOnly` restricts JavaScript access to cookies; it does not stop the browser from sending cookies in HTTP requests.
- `SameSite` helps constrain cookies in some cross-site contexts; you must understand `Lax`, `Strict`, `None`, and browser behavior.

With cookie-based authentication, design **CSRF** defenses for state-changing operations (such as CSRF tokens, trusted Origin/Referer verification, and SameSite depending on the model). **CORS is not an authentication mechanism and does not replace CSRF protection**: blocking JavaScript from reading responses does not prevent the browser from sending state-altering requests.

## 6. CORS: does the server allow JavaScript from another origin to read the response?

Suppose a frontend at `https://app.example.test` calls the API `https://api.example.test`. The two URLs have different **origins** because their hostnames differ, even if they belong to the same **site** under domain registration rules.

**CORS (Cross-Origin Resource Sharing)** is a coordination protocol between browser and server to decide **whether script running on one origin may access the response from another origin**. CORS **does not check user permissions**, and non-browser clients like `curl` are not automatically restricted by browser CORS policy.

### 6.1. A simple CORS request

The browser may send:

```http
GET /v1/public-catalog HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

The server allows the frontend to read the response via headers like:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

If the response lacks matching CORS headers, the browser may **block JavaScript from reading the response**, even though the server already processed the request and returned a network-level status. Thus, a “CORS error” in DevTools **does not by itself prove the request never reached the backend**.

If a CORS response uses `Access-Control-Allow-Origin: *`, it suits certain public resources **without credentialed CORS access**. For requests using cookies or browser credentials that need response readability, **wildcard `*` cannot be combined with credentials**. The server must specify the exact origin and `Access-Control-Allow-Credentials: true` when using credentials under CORS rules.

### 6.2. Preflight with `OPTIONS`

A cross-origin request sending JSON with `Authorization` may trigger a **preflight**. The browser sends `OPTIONS` first:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

```

The server can permit it with:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

Only after the browser confirms the preflight is valid does it send the actual request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/json
Content-Length: 13

{"name":"An"}
```

Preflight asks **whether the method/headers are permitted for a cross-origin request**; it does not prove the user has permission to create an order. The server must still validate the Bearer token and permissions on the POST request. Preflights typically **do not carry the actual request's credentials** under browser rules; API gateways must handle OPTIONS per CORS policy without requiring those credentials on preflight.

**Do not confuse CORS preflight `OPTIONS` with all other OPTIONS requests**: this is a specific browser-generated `OPTIONS` with `Origin` and `Access-Control-Request-*`. `OPTIONS *` in HTTP/1.1 is a server-wide inquiry, not a preflight for an API path.

### 6.3. CORS and cookies

If JavaScript uses `fetch` with `credentials: "include"` to send cookies to a cross-origin API, the server must allow credentialed cross-origin access by returning **`Access-Control-Allow-Credentials: true`** and an explicit **`Access-Control-Allow-Origin`** origin—never wildcard. Cookies must also satisfy `SameSite`, `Secure`, domain/path, and browser policies; adding CORS headers alone is not enough to make cookies transmit.

When an API uses a Bearer token in `Authorization`, requests usually require preflight because that header is not in the CORS-safelisted request headers list. The server must allow the header via `Access-Control-Allow-Headers`; **do not infer that every Bearer-token request always requires cookie credentials**.

## 7. An integrated request-processing flow

```mermaid
sequenceDiagram
    participant B as Browser at app.example.test
    participant P as CDN / Gateway
    participant A as API at api.example.test
    B->>P: GET /v1/reports/r-42, Origin, Accept, Authorization
    P->>A: Forward valid request to API
    Note over A: Determine target URI and route
    Note over A: Authenticate credentials, check resource permissions
    Note over A: Select supported media type/language
    A-->>P: HTTP status + response fields + content
    P-->>B: Response with/without matching CORS headers
    Note over B: Browser enforces CORS before script accesses response
```

The diagram shows a **conceptual flow**; actual check order can vary by framework/gateway. An API can reject unauthorized requests **before** media-type negotiation; it can also trigger a CORS error because an error response lacks necessary CORS headers. When debugging, inspect **network path, server status, and browser response-access restrictions** separately.

| Question | Where the answer is usually found |
|---|---|
| Which server is the request going to? | Target URI, `Host`/`:authority`, proxy/TLS configuration. |
| Which page initiated the request? | `Origin`, `Referer` when present, `Sec-Fetch-*`. |
| What is the real source IP? | Peer address, proxy logs, trusted `Forwarded`. |
| What format does the client prefer? | `Accept`, `Accept-Language`, `Accept-Encoding`. |
| What type is the request body? | `Content-Type`, `Content-Encoding`, and API schema. |
| Is the sender authenticated? | `Authorization`, session/cookie, or system-supported auth method. |
| Is the sender allowed to read/modify the resource? | API authorization policy; self-declared headers are insufficient. |
| Can JavaScript read the cross-origin response? | `Origin` and `Access-Control-Allow-*` in response, plus browser policy. |

## 8. Practice with `curl`

Examples use a test API you control at `http://localhost:8080`. Without a running server, commands will fail; these patterns demonstrate how clients construct requests. Never put real tokens in sample commands or shared outputs.

### 8.1. Negotiating the response

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json, text/plain;q=0.5' \
  -H 'Accept-Language: vi, en;q=0.7' \
  'http://localhost:8080/v1/reports/r-42'
```

Inspect request headers and response `Content-Type`, `Content-Language`, and `Vary`. If the server always returns JSON, the endpoint may only support JSON rather than performing multi-type negotiation.

### 8.2. Passing Bearer credentials via header

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer TEST_TOKEN_ONLY' \
  'http://localhost:8080/v1/me'
```

`TEST_TOKEN_ONLY` is a placeholder, so the result may be `401` if the backend enforces real authentication. When testing real systems, keep tokens out of shell history, documentation, screenshots, or logs; prefer secure environment secret injection.

### 8.3. Demonstrating Origin/CORS and curl's limits

```bash
curl --http1.1 -i -v \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/public-catalog'
```

You can observe `Access-Control-Allow-Origin` if the server is configured for CORS. **`curl` does not enforce browser CORS policies**: even without allowing headers, curl reads the response normally. To verify CORS fully, test the browser flow as well.

### 8.4. Simulating preflight

```bash
curl --http1.1 -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  'http://localhost:8080/v1/orders'
```

Read `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Allow-Origin` in the response. `curl` only **simulates** the preflight; it does not automatically issue the subsequent POST after evaluating CORS.

### 8.5. Inspecting a `401` response

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/me'
```

On a Bearer-protected endpoint, the server may return `401` and `WWW-Authenticate: Bearer ...`. If it returns `403` or `404`, check security policy and routing; do not jump to blaming CORS or `Accept`.

## 9. Java Spring Boot: responsibilities of each layer

In a Spring Boot service, the concerns covered in this lesson are usually handled across **different layers**:

| Responsibility | Typical application component |
|---|---|
| Selecting route and response media type | Spring MVC `@GetMapping` with `produces`, message converters. |
| Reading language preferences | `Accept-Language`, locale resolver, or configured `Locale`. |
| Validating Bearer/cookies and checking permissions | Spring Security filter chain, authentication providers, authorization rules. |
| Enforcing CORS | CORS configuration integrated with Spring Security and MVC. |
| Trusting proxy headers | Forwarding config and trusted proxy list at gateway/application. |
| Caching response variants | Cache-Control, Vary, and CDN/proxy layer configurations. |

Controller example showing **reading language** and **selecting response media type**:

```java
@RestController
@RequestMapping("/v1/reports")
class ReportController {
    private final ReportService service;

    ReportController(ReportService service) {
        this.service = service;
    }

    @GetMapping(path = "/{reportId}", produces = "application/json")
    ReportView get(
            @PathVariable String reportId,
            @RequestHeader(name = "Accept-Language", required = false)
            String acceptLanguage) {
        return service.loadVisibleReport(reportId, acceptLanguage);
    }
}
```

`ReportService` and `ReportView` are hypothetical application types. Locale selection from a header string should rely on an appropriate parser/policy rather than naive string splitting of `Accept-Language`. **`produces = "application/json"` does not automatically add translations**, and the controller **performs no authentication/authorization** merely by reading headers. A real application needs Spring Security or equivalent, user/token checks in the service, CORS configuration, and compatible caching.

**Never authorize based on `Origin`, `Referer`, or `User-Agent`**. In Spring Security, configure CORS processing order appropriately so browser preflights are handled properly; actual requests must still pass authentication and authorization.

## 10. Troubleshooting by information group

| Symptom | Causes to inspect | Notes |
|---|---|---|
| Browser reports “CORS error” but curl reads response | Missing/mismatched `Access-Control-Allow-Origin`, failed preflight, credentials policy. | Server may **have processed the request**; check DevTools Network and actual response. |
| POST JSON gets `415` | Wrong `Content-Type` or server does not support request content type. | `Accept` does not replace `Content-Type`. |
| Request receives `406` | `Accept` does not match media types the endpoint can return. | Server may also return another representation by policy. |
| Endpoint returns `401` | Missing/invalid/expired credentials; check `WWW-Authenticate`. | Cannot fix by changing `Origin`. |
| Endpoint returns `403` | Denied by policy or lacking permission on resource. | A valid token does not guarantee access to every object. |
| Proxy returns `407` | Proxy requires authentication via `Proxy-Authenticate`. | Distinguish from origin server `401`. |
| Two users see wrong cached data | Cache key, `Vary`, `private`/`no-store` policy, Authorization/cookie. | Never accidentally cache private data in shared caches. |
| Server logs load balancer IP instead of client IP | `Forwarded`/`X-Forwarded-For` configuration and trusted proxies. | Do not trust arbitrary client-supplied IP headers. |
| Only some languages display | `Accept-Language`, `Content-Language`, available translations, and `Vary`. | Language preference does not force translations to exist. |
| No HTTP status received | DNS, TLS, timeout, or transport error. | Failures before a response are not always auth/CORS. |

A practical debugging workflow:

1. Identify **target URI, method, and authority**; check whether the client called the right API and proxy route.
2. Identify **source/context**: browser or server-to-server, whether `Origin` is sent, whether preflight occurs.
3. Inspect **`Accept`/`Content-Type`/`Content-Encoding`** against supported request body and response formats.
4. Check **authentication/authorization**: `Authorization` or cookies, `401`/`403`/`407` responses, and challenges.
5. Check **actual network status**, CORS response headers, and browser response access as two separate steps.
6. If traversing CDN/proxy, inspect **`Vary`, cache directives, and trusted forwarding headers**; redact tokens, cookies, and private data before sharing traces.

## 11. Practice exercises and answers

### Exercise 1 — Distinguishing source and target

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Referer: https://portal.example.test/home

```

Which is the HTTP target? Which is the contextual source? Can user authentication be derived from this?

**Answer:** The target is `api.example.test`; the declared contextual source is origin `https://portal.example.test`, and `Referer` supplies the reference URI per policy. None of these suffice for authentication or authorization; they are HTTP fields that can be absent or forged by non-browser clients.

### Exercise 2 — Sending JSON while wanting PDF

A client sends JSON to request generating a report and wants a PDF back. Which media type goes in `Accept` and which in `Content-Type`?

**Answer:** `Content-Type: application/json` describes the request body; `Accept: application/pdf` describes the response the client desires. `415` typically involves an unsupported request media type; `406` typically involves an unsatisfiable response negotiation.

### Exercise 3 — Language negotiation and caching

Two users call the same `GET /docs/start`, one sending `Accept-Language: vi` and the other `Accept-Language: en`. The server returns two different languages. Which response field must be checked so caches do not mix the two copies?

**Answer:** `Vary: Accept-Language` when the representation depends on this field. `Content-Language` describes the response's language, yet **does not replace `Vary`**.

### Exercise 4 — `401` vs. `403` and `407`

Match the three cases: missing token for the API, valid token lacking permission to read a report, and a proxy demanding client authentication before forwarding.

**Answer:** Missing API credentials typically yield `401` and `WWW-Authenticate`; insufficient permissions typically yield `403` per policy; a proxy requiring its own credentials typically returns `407` and `Proxy-Authenticate`.

### Exercise 5 — Is CORS authentication?

A server returns `Access-Control-Allow-Origin: https://app.example.test`. JavaScript on that origin calls `GET /v1/admin`. Is that CORS header alone enough to allow reading admin data?

**Answer:** No. CORS headers govern browser rules for scripts accessing cross-origin responses; the server must still authenticate the user and verify permissions for `/v1/admin`. An allowed origin does not mean an authorized user.

### Exercise 6 — CORS preflight

A browser is about to send a cross-origin `POST` with `Content-Type: application/json` and `Authorization: Bearer ...`. Which request may the browser send first? Does that request prove the token is valid?

**Answer:** It may send an `OPTIONS` preflight with `Origin`, `Access-Control-Request-Method: POST`, and `Access-Control-Request-Headers: authorization, content-type`. Preflight only asks permission to use the method/headers via CORS; it does not validate the actual request's token.

### Exercise 7 — Client IP through proxy

An application sees `X-Forwarded-For: 192.0.2.10` and immediately uses it to decide whether the user is on the internal network. What is the risk?

**Answer:** If the header is not controlled by trusted proxies, clients can spoof the IP. Define trusted proxy hops, strip untrusted inbound headers, and enforce access control via proper authentication rather than self-reported IPs.

### Exercise 8 — Bearer token in query

A client sends `GET /v1/me?token=secret123` for quick testing. Should the token be moved into `Origin` or `Referer` to keep it out of the URL?

**Answer:** No. `Origin` and `Referer` convey caller context, not credentials. For Bearer-based APIs, send tokens in `Authorization` over HTTPS and redact sensitive data in logs. Never store real tokens in URLs or shared test commands.

### Exercise 9 — Cookies, CORS, and CSRF

An SPA uses session cookies and calls a cross-origin API via `fetch` with `credentials: "include"`. Is `Access-Control-Allow-Origin: *` alone sufficient to read data and prevent CSRF?

**Answer:** No. Credentialed CORS access requires a specific allowed origin, `Access-Control-Allow-Credentials: true`, and cookies compliant with browser policy. CSRF protection requires dedicated defenses for state-changing actions; CORS does not stop state-altering requests.

## 12. Checklist when designing and reading HTTP requests

| Question | Correct expectation |
|---|---|
| Are **target** and **source** distinguished? | `Host`/`:authority` is target; `Origin`/`Referer` supply source context if present. |
| Are source headers treated as proof of identity? | No; authentication and authorization are checked separately. |
| Are forwarded IPs trusted from any client? | No; trust only metadata managed by identified proxies. |
| Are media type fields used accurately? | `Accept` for desired response; `Content-Type` for submitted request content. |
| Do caches distinguish negotiated variants? | `Vary` and cache policy reflect `Accept`/language/encoding/Origin when relevant. |
| Are credentials sent through appropriate mechanisms? | Bearer/Basic/cookies per policy, using TLS and no secret logging. |
| Are `401`, `403`, and `407` distinguished? | Yes; origin/proxy challenges and authorization policies are not mixed. |
| Is browser CORS verified on both preflight and actual response? | Yes; the actual request is still authenticated and authorized. |
| Is CSRF protected when authenticating via cookies? | Yes; CORS alone does not replace CSRF defense. |
| Do HTTP/1.1 and HTTP/2/3 share header semantics? | Yes, even though request-line, pseudo-headers, and framing differ. |

## Key Takeaways

**Caller context** (`Origin`, `Referer`, `Sec-Fetch-*`, proxy metadata) helps identify context; it **does not replace authentication**. **Desired data types** (`Accept`, `Accept-Language`, `Accept-Encoding`) drive response negotiation; `Content-Type` instead describes request content. **Authentication info** (`Authorization` or session cookies) helps the server identify the caller, yet **authorization must still be checked on every resource**.

Reading these groups together with **method, target URI, response status, cache policy, and browser/proxy context** is necessary to fully explain the HTTP request–response journey. When problems arise, isolate **server HTTP status**, **browser CORS policy**, **representation selection**, and **permission checks** as independent causes to diagnose accurately.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: fields, content negotiation, authentication, and status codes); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 6454 (*The Web Origin Concept*); RFC 7239 (*Forwarded HTTP Extension*); RFC 6750 (*OAuth 2.0 Bearer Token Usage*); RFC 7617 (*Basic HTTP Authentication*); RFC 6265 (*HTTP State Management Mechanism*). For CORS and Fetch Metadata, also consult the WHATWG Fetch specification.
