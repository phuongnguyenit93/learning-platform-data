# Token Transmission Rules

## 1. Why Is Proper Access Token Transmission a Security Requirement?

In OAuth 2.0, an **access token** is a credential that an OAuth client presents to a **Resource Server (RS)** to call APIs. With the **Bearer** type, whoever holds the token string can attempt to use it **without proving a separate cryptographic key**. Therefore, **the path of the token** from the Authorization Server (AS) through the client to the RS is part of the security boundary.

In module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, tokens are typically **opaque access tokens**: the RS does not read claims directly from the string; instead the RS uses **token introspection** per RFC 7662, or an agreed trusted state mechanism, to verify that the token is active, along with its scope, audience, and constraints.

Yet **opaque does not mean safe if leaked**. An unpredictable random token is still a credential that can be captured from logs, URLs, or browsers and reused. A secure system must cleanly separate:

- **Issuance:** AS authenticates grant/client, decides scope, audience, lifetime, and issues token.
- **Transmission:** Client sends the exact token on an appropriate channel, never leaking it via URLs, logs, redirects, or proxies.
- **Verification:** RS receives the token via a supported protocol, verifies state and trusted metadata.
- **Authorization:** RS checks target API, scope, and permissions on specific data.
- **Lifecycle:** Token expiration, revocation, introspection caching, and AS failures are handled safely.

**Default rule for HTTP APIs:** transmit access tokens via the **`Authorization: Bearer <access-token>` header over HTTPS**, using only one token transmission method per request; never put Bearer tokens in URLs.

Example:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_9Zx...illustrative-token
Accept: application/json
~~~

The token in the example is an illustrative dummy value. **Do not** use this example as a real credential, and never embed production tokens in lessons, public test fixtures, or screenshots.

## 2. Seven Invariants of Bearer Token Transmission

A secure transport design must uphold the following conditions across clients, networks, gateways, and RSs:

| Invariant | Reason |
| --- | --- |
| **Right recipient** | Never send tokens to hosts, audiences, or endpoints outside the trusted list |
| **Secure channel** | Use HTTPS/TLS with certificate verification to prevent eavesdropping and request tampering |
| **One credential source per request** | Avoid conflicts among headers, bodies, and queries causing token confusion |
| **No unintended leaks** | Redact tokens in logs, traces, monitoring, crash reports, redirects, and URLs |
| **Do not alter tokens** | Access tokens are opaque strings; never strip prefixes, parse claims, or change case |
| **Trust only after verification** | A syntactically valid Bearer header **does not** prove the token is active or authorized |
| **Deny on failure** | When introspection is unavailable and no valid unexpired trusted cache exists, RS must fail closed |

These invariants **do not depend on opaque vs. JWT**. A JWT Bearer access token must also be transported and protected like a Bearer credential; the main difference lies in how the RS verifies the token.

## 3. Which Bearer Token Transmission Methods Does RFC 6750 Define?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** describes three methods for transmitting a Bearer access token from a client to a Resource Server:

| Transmission method | Location example | Recommendation |
| --- | --- | --- |
| **HTTP Authorization header** — §2.1 | `Authorization: Bearer <token>` | **Preferred for HTTP APIs** |
| **Form-encoded request body** — §2.2 | `access_token=<token>` in `application/x-www-form-urlencoded` body | Use only for compatibility reasons and meeting all standard conditions |
| **URI query parameter** — §2.3 | `/resource?access_token=<token>` | **Discouraged** because URLs easily leak credentials |

RFC 6750 requires that clients **must not use more than one access token transmission method in the same request**. For example, never send both a Bearer header and an `access_token` query parameter simultaneously.

Do not interpret a method being described by the standard as a recommendation to use it for new APIs. **The Authorization header** is more suitable and safer in most modern designs.

### Illustrative Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant P as Reverse Proxy / Gateway
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>P: HTTPS + Authorization: Bearer opaque-token
    P->>P: TLS, routing, giới hạn header, redact log
    P->>RS: Chuyển credential qua hop tin cậy
    RS->>AS: Introspection qua HTTPS + xác thực RS
    AS-->>RS: active, scope, aud, iss, exp theo contract
    RS->>RS: Kiểm tra token, required scope, quyền bản ghi
    RS-->>C: 200 hoặc 401/403/503 phù hợp
~~~

Here the gateway does not automatically replace the RS's responsibilities. If the gateway verifies tokens and issues internal assertions on behalf of the RS, design explicit **trust boundaries between hops**; never treat an `X-Authenticated-User` header from a client as trusted metadata.

## 4. Preferred Method: HTTP Authorization Header

A Bearer access token is normally presented in a request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_G8a...random-reference
Accept: application/json
~~~

With token response:

~~~json
{
  "access_token": "ot_G8a...random-reference",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

The client uses the exact `access_token` value issued by the AS and the **token type** announced by the AS. Do not prepend `Bearer` to the **token value saved in storage**; `Bearer` is the header scheme name, not part of the access token.

Header assembly example:

~~~text
token_value = token_response.access_token
token_type  = token_response.token_type
require token_type matches supported Bearer scheme

headers["Authorization"] = "Bearer " + token_value
send_to_registered_https_resource_server(headers)
~~~

This is **pseudocode**. Real clients should use suitable OAuth/HTTP libraries to manage tokens, HTTPS, redirects, and lifecycles instead of hand-rolling the entire protocol.

### 4.1. Bearer Credential Syntax

RFC 6750 §2.1 specifies credential syntax compatible with `b64token` tokens and permitted characters:

~~~text
credentials = "Bearer" 1*SP b64token
b64token    = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/" ) *"="
~~~

HTTP authentication scheme names are **case-insensitive** per HTTP rules; when creating requests, use the standard capitalization `Bearer`. The **token value** itself must be kept **intact**, without changing case or stripping `=` or other characters.

**`b64token` in ABNF does not mean tokens must contain Base64 payloads or be JWTs.** It describes characters allowed inside the header. Never treat this syntax as proof of a valid token.

### 4.2. Extracting a Single Credential

The RS or gateway should use a maintained HTTP framework parser with clear handling rules:

- Missing `Authorization` on an auth-required endpoint → request Bearer credential.
- Malformed header, empty token, or length exceeding policy bounds → reject.
- Multiple Authorization headers or multiple token presentation methods causing ambiguity → reject per rules, never concatenate arbitrarily.
- Never accept `Bearer null`, `Bearer undefined`, or buggy client placeholders as valid tokens.
- After extracting the token, **must** verify against AS/RS policy; never grant access merely because parsing succeeded.

A length limit can prevent resource-exhaustion requests, yet **must not tie to a specific version format/prefix** if the AS might change opaque token lengths. Limits must be agreed upon across AS, client, gateway, and RS.

## 5. Form-Encoded Body Transmission: Conditions and Limits

RFC 6750 §2.2 permits transmitting access tokens in an **HTTP request entity-body** under narrow conditions, such as:

~~~http
POST /legacy-api/lookup HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&order_id=123
~~~

This is a **compatibility example**, **not a recommended approach** for new APIs.

Core conditions for this method per RFC 6750:

1. Request body is encoded as **`application/x-www-form-urlencoded`** and is a single-part entity-body.
2. Body conforms to relevant form-encoding syntax and uses ASCII characters in transport representation.
3. HTTP method must have **defined request body semantics**; **never use this body method with GET**.
4. **Do not** use if the client can appropriately transmit via the `Authorization` header; the body method **SHOULD NOT** be used unless the header method is unavailable.
5. Use only **one token transmission method**: never simultaneously put Bearer tokens in headers or URL queries.

Do not claim JSON like the following is the standardized form-encoded method:

~~~json
{
  "access_token": "<opaque-access-token>",
  "order_id": "123"
}
~~~

An API might define a custom JSON format, yet **it is not the standard RFC 6750 form-encoded Bearer token transport**. Putting tokens in JSON bodies also creates leak risks through request logging and payload-capturing middleware.

If a legacy body-using endpoint must remain, **assess log/redaction, caching, tracing, request replay, and multi-source request blocking policies**. Plan a migration to headers.

## 6. URL Query Transmission: Why Avoid It?

**Discouraged** example:

~~~http
GET /api/orders/123?access_token=<opaque-access-token> HTTP/1.1
Host: api.example.com
~~~

URLs are typically treated as **shareable resource identifiers**, whereas Bearer tokens are **controlled secrets**. When tokens sit in queries:

| Surface | How the token can leak |
| --- | --- |
| **Browser** | History, bookmarks, copy/paste, screenshots |
| **Referrer** | URL info may be forwarded depending on referrer policy/redirects and access context |
| **Reverse proxy / CDN** | Access logs, cache keys, request analytics |
| **Application logs / tracing** | Raw URLs are typically recorded per request |
| **Monitoring / APM** | Query parameters may enter span attributes or error reports |
| **Third parties** | URLs shared in tickets, chat, documentation, or support tools |

RFC 6750 §2.3 describes query parameters for compatibility, **while noting this method is discouraged** due to security drawbacks. If forced to use it, clients **SHOULD** send `Cache-Control: no-store` and successful server responses **SHOULD** use `Cache-Control: private` per RFC 6750. That **does not eliminate log, history, or referrer risks**.

Example solely to recognize risk-reducing headers on legacy APIs:

~~~http
GET /legacy/resource?access_token=<opaque-access-token> HTTP/1.1
Host: api.example.com
Cache-Control: no-store
~~~

**Do not newly deploy the query method just because Cache-Control was added.** A better plan is supporting Bearer headers, scrubbing tokens from URL logging/telemetry, and migrating clients.

### 6.1. Do Not Put Tokens in URL Fragments to Call APIs

URL fragments such as `#access_token=...` **are not a way to send Bearer tokens to an RS in HTTP requests**, because fragments are normally not sent in HTTP requests to servers. Legacy OAuth flows used fragments in redirects, yet should not be turned into a way to send access tokens to APIs.

For new browser apps, use Authorization Code + PKCE per modern security guidance rather than returning access tokens directly in redirect URLs. Clients must follow flows/response modes supported by the AS and token-leakage mitigations.

## 7. Each HTTP Request Uses Only One Access Token Transmission Method

**RFC 6750 requires clients not to use more than one token transmission method per request.** Invalid combinations:

~~~http
GET /api/orders?access_token=<token-A> HTTP/1.1
Host: api.example.com
Authorization: Bearer <token-B>
~~~

Or:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <token-A>
Content-Type: application/x-www-form-urlencoded

access_token=<token-B>&order_id=123
~~~

Even if `token-A` and `token-B` are identical, the request still uses **multiple transmission methods**. This can cause discrepancies across gateways, proxies, middleware, and backends:

- Gateway verifies Bearer header while backend uses query token.
- Middleware logs body token while SecurityFilter processes another header.
- One layer identifies tenant by token A while another processes the resource under token B.
- Duplicate header fields get merged/normalized differently by HTTP components.

**RS safe policy:** accept only the Authorization header channel for new APIs; detect/reject multi-source requests or unsupported channels, returning `invalid_request` when appropriate. Never arbitrarily pick "the first token" and let another layer use the remaining one.

Also avoid arbitrary custom headers like `X-Access-Token`, `X-Token`, `X-Authorization` in place of the Bearer scheme without a thoroughly documented and tested protocol. They may be logged or handled inconsistently.

## 8. HTTPS/TLS Is a Prerequisite When Carrying Bearer Tokens

**A Bearer token does not prove the holder is its legitimate owner.** If sent over plaintext HTTP, network eavesdroppers can steal and replay the token.

~~~mermaid
flowchart LR
    C[Client giữ Bearer token] -->|HTTPS / TLS đã xác minh| GW[Trusted Gateway]
    GW -->|mTLS hoặc TLS/hop được bảo vệ| RS[Resource Server]
    RS -->|HTTPS / xác thực RS| AS[Authorization Server]
    AS -->|Quyết định introspection| RS
~~~

Operational requirements:

1. Send credentials only to **HTTPS origins trusted and configured by the client**, never inferring origins from tokens.
2. Verify **server certificates** and hostnames; never disable TLS verification to "fix environment issues."
3. Use TLS versions and cipher suites meeting current security policies; avoid outdated settings from legacy standard examples.
4. Protect **every hop carrying credentials**, including behind gateway TLS termination, not just the Internet leg.
5. Restrict access to memory dumps, logs, proxy captures, debugging tools, and tracing systems that can view tokens post-TLS decryption.
6. Never use `http://` fallback when calling APIs or introspection.

**TLS termination does not erase internal network security responsibilities.** Gateways or service meshes can see Authorization headers after decryption; protect downstream paths with mTLS/TLS or verified safe mechanisms, service-to-service RBAC, and egress limits.

### 8.1. Redirects Easily Leak Tokens

If a client sends a Bearer token to `https://api.example.com` and the server redirects to another domain, HTTP libraries vary in whether they **keep, strip, or forward Authorization**.

Safety rules:

- Never automatically **forward Bearer tokens across redirects to untrusted origins**.
- Prefer calling the final configured endpoint directly and minimize redirects on protected APIs.
- If following redirects is necessary, do so only within an **origin allowlist** and ensure the library **does not send credentials to other hosts**.
- Never use 30x responses from token or resource endpoints to send credentials to unknown sites.
- Test hostname changes, HTTP↔HTTPS transitions, port changes, redirect statuses, and gateway paths.

**Do not assume every HTTP client automatically strips Authorization cross-origin.** Behavior varies across clients, versions, and settings; test and restrict explicitly.

## 9. Proxies, Gateways, Load Balancers, and Service Meshes

In practice, Bearer tokens traverse multiple components:

~~~text
Browser / Mobile / Backend Client
    -> WAF / Edge Gateway
    -> API Gateway / Load Balancer
    -> Reverse Proxy
    -> Resource Server
    -> Authorization Server (introspection)
~~~

These components must agree on:

- **Forwarding:** forward credentials only to services matching audience/route; never attach Authorization headers to third-party service requests.
- **Header parsing:** bound sizes, prevent multiple Authorization headers, header injection, or request smuggling.
- **Logging:** redact `Authorization` (not just partially), query `access_token`, and secret-bearing headers.
- **Auth offload:** if the gateway verifies tokens on behalf of the RS, downstream services must **authenticate the gateway's identity** and reject client-spoofed assertions.
- **TLS/mTLS:** protect credentials traversing internal hops.
- **Caching:** prevent private responses from being served by shared caches to other callers.
- **Routing:** select audience and tenant/issuer from trusted configuration, never from unverified metadata.

### 9.1. Example of Headers Never to Trust Directly

~~~http
GET /internal/orders HTTP/1.1
Host: orders.internal
X-Authenticated-User: admin
X-Scopes: orders.write
~~~

These headers **are not OAuth proof** if clients can send them directly. Only with a trusted gateway-authentication design—e.g., gateway strips client headers and creates signed assertions or sends over an authenticated internal channel—may the RS consume them per contract.

If the RS also allows direct access bypassing the gateway, protect the **direct path**; never assume all requests passed through gateway filters.

## 10. Transmitting Tokens from Browsers: CORS, XSS, and BFF

A browser app using `fetch` can send an Authorization header:

~~~javascript
async function getOrder(accessToken, orderId) {
  const response = await fetch(
    "https://api.example.com/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      },
      redirect: "error"
    }
  );
  return response;
}
~~~

This is an **illustrative example of header transmission**, not a guide to store access tokens directly in JavaScript for every threat model. In real apps, clients must manage token lifecycle, network errors, status checks, and safe redirect/URL policies.

### 10.1. CORS Is Not OAuth Authentication

For cross-origin requests using Authorization headers, browsers usually perform a **CORS preflight** to check server policy. CORS controls **which origins' JavaScript may read responses and issue browser-controlled requests**, not replacing RS token checks.

The RS must:

- Permit only registered **origins** (for cross-origin browser apps).
- Configure `Access-Control-Allow-Headers` to include `Authorization` when browsers send the header.
- Grant only necessary method/header policies, never enabling arbitrary origins unchecked.
- Never assume requests bypassing browsers/CORS are blocked: backend clients or scripts can call APIs directly.

**CORS is not an anti-token-theft mechanism**. Anyone holding a Bearer token can try calling the API from a client not bound by browser CORS.

### 10.2. XSS and Token Storage

If malicious JavaScript runs in the app's origin, it can read any token readable by legitimate JavaScript or perform actions on behalf of the user in that context.

Controls include:

- Prevent XSS at the source: context-aware escaping, avoiding HTML injection, proper CSP.
- Reduce token privileges and lifetimes; never put access tokens in URLs.
- Limit third-party scripts permitted to run in the origin.
- Consider a **Backend For Frontend (BFF)** keeping access tokens on the backend rather than returning tokens directly to the browser.

### 10.3. BFF and Cookies Are Not Bearer Headers from Browsers

In the BFF model, the browser can send a **session cookie** to the BFF, while the BFF sends `Authorization: Bearer <token>` to the RS. Thus browser-side JavaScript does not necessarily see Bearer access tokens.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backend For Frontend
    participant RS as Resource Server
    B->>F: HTTPS + session cookie
    F->>F: Xác minh session, CSRF policy
    F->>RS: HTTPS + Authorization: Bearer token
    RS-->>F: API response
    F-->>B: Data đã lọc theo quyền
~~~

**Cookies** carry different concerns: CSRF, SameSite, Secure, HttpOnly, session fixation, and cookie domain/scope. A sound BFF design handles CSRF/session security too, rather than treating "hiding Bearer tokens from the browser" as enough.

## 11. Tokens Issued at the Token Endpoint Differ from Tokens Used at the RS

Distinguish interactions:

| Interaction | Credential / information sent | Purpose |
| --- | --- | --- |
| **Client → AS token endpoint** | Authorization code + PKCE or grant; client auth when needed | Request access token |
| **AS → Client token response** | `access_token`, `token_type`, `expires_in`, `scope` when appropriate | Return credential and issuance metadata |
| **Client → RS API** | `Authorization: Bearer <access_token>` | Present access token to access resources |
| **RS → AS introspection** | Access token in `application/x-www-form-urlencoded` body + RS auth | AS verifies token status/metadata |
| **Client → AS refresh endpoint** | Refresh token per grant + client binding | Request new access token; never send refresh token to RS |
| **Authorized client → AS revocation endpoint** | Token to revoke per RFC 7009 + auth if needed | Ask AS to invalidate token |

A very common point of confusion: **the RS sending an access token in the body when calling RFC 7662 introspection** is the **introspection protocol between RS and AS**, **not** advice for OAuth clients to send access tokens in request bodies to resource endpoints. Both protocols have distinct roles and protections.

### 11.1. Example of AS Returning a Bearer Token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_Kg4...random-token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

Clients must not send `client_secret`, `refresh_token`, or `authorization_code` to the RS instead of an access token. Also **never send access tokens to unrelated AS endpoints** simply because the token sits in memory.

## 12. Do Not Forward Tokens to APIs with Different Audiences

In microservices:

~~~text
Browser -> API Gateway -> Orders API -> Payments API
~~~

The AS issues an access token with audience `https://api.example.com/orders`. Orders API might need to call Payments API to calculate charges, yet **must not by default forward the raw Orders Bearer token down to Payments**.

Flawed scenario example:

~~~text
Incoming:
  Authorization: Bearer T-orders
  aud(T-orders) = Orders API

Orders -> Payments:
  Authorization: Bearer T-orders   # Sai audience cho Payments
~~~

Safer path:

1. Orders API authenticates and authorizes the incoming request.
2. If permitted to call Payments, Orders uses its **own client credentials** or **token exchange/delegation** per AS policy to obtain a token **intended for Payments**.
3. The downstream token has Payments audience, minimal scope, and subject/actor bound per contract.
4. Payments verifies **its own token**, rather than trusting that Orders verified another token.

RFC 8693 describes **OAuth 2.0 Token Exchange** if supported by the system. Token exchange **does not automatically allow privilege escalation**; the AS still checks caller, grant, resource, scope, and policy.

If using a gateway for controlled forwarding, document **who is responsible for audience checks** at each hop. Never use "issued by the same AS" to justify a wrong-audience token.

## 13. Other Protocols and Token Transmission Scenarios

### 13.1. gRPC over HTTP/2

With gRPC, clients can send access tokens in **request metadata** corresponding to the HTTP Authorization header, when the API and gRPC library use that Bearer protocol:

~~~text
gRPC request metadata:
  authorization: Bearer <opaque-access-token>
~~~

HTTP/2 requires lowercase field names on the wire; this **does not change the token value**. Metadata can be logged by gRPC interceptors or distributed tracing; redact credentials in both client and server interceptors.

gRPC RSs must still check tokens, scopes, audience, and business policies per RPC. **Never treat an open TCP/TLS connection or live gRPC channel as permission to call every method**.

### 13.2. WebSockets from Browsers

Standard browser WebSocket APIs **do not allow JavaScript to arbitrarily add an `Authorization` header during the handshake** like `fetch`. That is no reason to put long-lived Bearer access tokens in query strings.

Designs to consider:

- **Session cookie** for the WebSocket handshake with Origin verification, session/CSRF, and appropriate policy.
- **Short-lived, single-use connection ticket** issued via an authenticated HTTPS API, bound to audience, origin/session, and purpose; if put in the URL, assess log risks and use an ultra-short window.
- **Authentication message** after establishing the WSS channel, with unauthenticated timeouts, restricted actions, and never logging access tokens in message logs.

These are **custom application protocols**, not the default HTTP resource request Bearer transport provided by RFC 6750. Regardless of choice, never allow sensitive business messages before verification, and never skip revalidation/revocation on long-lived connections.

### 13.3. Server-Sent Events and Streaming

SSE normally uses HTTP GET. Thus sending Bearer tokens in a **form body** does not fit, and putting `access_token` in query URLs remains risky. When browser APIs cannot attach Authorization headers as needed, use `fetch` streaming with headers, BFF/session, or a security-reviewed connection design.

For long-lived streams, **token expiration while the stream is open** requires clear rules: close and require reconnecting, revalidate periodically, or combine with session policies. Never treat handshake auth success as an infinite license.

### 13.4. Do Not Put Tokens in Message Queue Payloads

For asynchronous processing via queues, avoid copying raw user Bearer tokens into message payloads or dead-letter queues for workers to use hours later. Tokens can expire, have the wrong audience, leak inside messaging systems, or be replayed.

Instead, workers should generally use their **own service identity**, or a bounded AS-approved delegation/token exchange mechanism. Messages carry **business identifiers and contract-protected authorization context**, not unnecessary copies of sensitive credentials.

## 14. HTTP Caching: Prevent Serving One User's Response to Another

Distinguish **two different cache layers**:

1. **HTTP response cache** at browsers, CDNs, proxies, or gateways, which may hold private API data.
2. **Introspection result cache** at the RS, storing token verification decisions for a bounded TTL.

These two layers solve different problems.

### 14.1. Caching Token Responses

OAuth 2.0 requires token responses carrying sensitive credentials to be protected, typically including:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"<opaque-access-token>","token_type":"Bearer","expires_in":600}
~~~

Never allow token responses to be cached by browsers/CDNs/proxies and served to another user. `Pragma: no-cache` mainly serves HTTP/1.0 compatibility; `Cache-Control: no-store` states the intent not to store responses.

### 14.2. Caching Resource Responses

An API returning account data under Bearer authentication may use:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"order_id":"123","status":"DRAFT"}
~~~

Depending on sensitivity and performance needs, organizations can pick other cache policies yet must **prove no cross-user/tenant/audience data mixing**. Never assume having an Authorization header makes every proxy, CDN, or custom cache auto-configure safely.

If a shared cache exists at a gateway, cache keys and response policies must account for **identity, permissions, tenant, audience, and content-affecting factors**. For many private-data APIs, **disabling shared caching** is the simpler, safer choice.

### 14.3. Caching Does Not Make Tokens Permanent Credentials

A client holding an access token near `expires_in` may use it per policy; the RS may only cache **verification results** for its own TTL. Never confuse these two lifetimes:

~~~text
access_token_lifetime = 600 seconds
introspection_positive_cache_ttl = 15 seconds
~~~

A 10-minute token does not mean the RS may cache `active:true` for the full 10 minutes. Revocation can occur before expiration. When TTL expires, the RS must re-verify or fail closed if no trusted data source is available.

## 15. Bearer Challenges and HTTP Error Classification per RFC 6750

The Resource Server can use **`WWW-Authenticate`** to indicate the Bearer scheme and associated errors. Distinguish **no token**, **bad transmission request**, **invalid token**, and **valid token with insufficient permissions**.

| Situation | Meaning | Typically appropriate response |
| --- | --- | --- |
| No Bearer credential on protected endpoint | Unauthenticated | HTTP 401, `WWW-Authenticate: Bearer` |
| Same request sends token via header and query/body | Improper credential presentation | `invalid_request`, usually HTTP 400 |
| Malformed header or empty token | Invalid Bearer request | HTTP 400 or 401 depending on error and RFC handling |
| Nonexistent, expired, or revoked token | `invalid_token` | HTTP 401 |
| Active token yet wrong audience or issuer | Rejected at current RS | Usually HTTP 401 / `invalid_token` |
| Valid token lacking required scope | `insufficient_scope` | HTTP 403 |
| Right scope yet subject not permitted on record | Business authorization failure | HTTP 403 or 404 per policy |
| Unable to introspect due to AS timeout or HTTP 5xx | **Infrastructure verification error** | Fail closed; possibly HTTP 503 |

Example HTTP challenge when no credential is present:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Example invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

Example request using two token transmission methods:

~~~http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
~~~

**Never return raw tokens or sensitive introspection metadata in error messages**. `realm`, `error_description`, and `scope`, if used, must avoid disclosing identities/resources the caller is not authorized to know.

### 15.1. An HTTP 200 Introspection Result Can Mean Inactive Token

An **HTTP-successful** introspection request can return:

~~~json
{"active": false}
~~~

The RS must reject the token. Never treat HTTP status 200 from introspection as `authenticated=true`.

### 15.2. Do Not Confuse RS-to-AS Errors with Client-to-RS Errors

If the AS returns HTTP 401 because the **RS used wrong introspection credentials**, the cause lies on the **RS → AS** path, not proving the client's access token is wrong. The RS still must not grant access, yet should classify operational/configuration alerts appropriately rather than returning a "user entered wrong password" message.

## 16. Verification Process After Receiving a Bearer Token

After extracting the Bearer token, the Resource Server must execute checks independent of transport form:

~~~mermaid
flowchart TD
    A[Nhận HTTP request] --> H{Có đúng một Bearer credential hợp lệ cú pháp?}
    H -->|Không| BAD[401/400 theo lỗi Bearer]
    H -->|Có| T{Xác minh token qua AS hoặc cache còn hiệu lực?}
    T -->|AS lỗi; không có cache tin cậy| UNAVAILABLE[503 / fail closed]
    T -->|Có kết quả| ACTIVE{active là Boolean true?}
    ACTIVE -->|Không| INVALID[401 invalid_token]
    ACTIVE -->|Có| POLICY{Issuer, audience, exp, sender policy đúng?}
    POLICY -->|Không| INVALID
    POLICY -->|Có| SCOPE{Có required scope?}
    SCOPE -->|Không| DENIED[403 insufficient_scope]
    SCOPE -->|Có| ACL{Quyền trên dữ liệu hợp lệ?}
    ACL -->|Không| FORBIDDEN[403/404 theo policy]
    ACL -->|Có| OK[Xử lý request]
~~~

### 16.1. RS Introspects Opaque Token

Per RFC 7662, the RS typically sends a **POST** to a trusted endpoint:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Do not confuse token placement in introspection requests with client resource requests.** In introspection, the RS per **RFC 7662** sends the queried token in the form body while authenticating itself to the AS. That does not alter the recommendation for clients to send Bearer tokens to APIs via Authorization headers.

The AS authenticates and **authorizes the introspection caller** to prevent turning the endpoint into a token-probing tool; requests must travel over TLS without picking the AS from token text.

Illustrative response:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Per RFC 7662, only `active` is a required Boolean field of a successful introspection response. Metadata such as `scope`, `aud`, `iss`, `exp` are **optional per standard**, yet may be **mandatory per the AS–RS contract**. The RS must not guess missing values from scope names, API URLs, or token prefixes.

### 16.2. Audience-Aware Introspection

The AS may authenticate the RS caller identity and **return `active:true` only for tokens carrying that RS's audience**. That is **an implementation policy**, not a default guarantee of every RFC 7662 AS.

A strict contract may require the AS to return `aud` so the RS matches it directly. If the AS omits `aud` while guaranteeing audience by RS caller, the RS must be configured to match that contract and have cross-audience tests. If both metadata and equivalent guarantees are absent, reject the token.

### 16.3. Do Not Grant Access from Self-Asserted Headers

A client might send:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
X-Scope: orders.write
X-Username: admin
X-Audience: https://api.example.com/orders
~~~

These three `X-...` headers **give the token no extra privileges**. The RS must use scope/audience/subject from verified sources. Even when a token is valid and holds `orders.read`, the RS must still check the subject's permission on order 123.

## 17. Introspection Caching and Revocation: Keeping Decisions Fresh

Opaque reference tokens can incur introspection overhead on every request. To cut latency, the RS can cache **verified metadata**:

~~~text
max_positive_cache_ttl = 20 seconds
clock_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(
        max_positive_cache_ttl,
        exp - now - clock_margin
    ))
else:
    ttl = policy_defined_short_ttl_or_zero

cache_key = (
    trusted_issuer,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_key, opaque_token)
)
~~~

If a token has **11 seconds** left until expiration, the example TTL is at most **9 seconds**. These numbers **are not RFC-mandated TTLs**.

Cache principles:

- **Never cache positive results past `exp`** or past AS–RS contract limits.
- **Never share cached results across issuers/tenants/audiences/RS callers**, especially when the AS filters metadata per caller.
- Tokens revoked at the AS may still be accepted by RSs during unexpired positive cache windows. Define a **revocation latency SLO** and invalidation strategy if stricter guarantees are needed.
- `active:false` may be cached very briefly per policy, yet **never cache TLS/timeout/5xx errors as inactive tokens**.
- Never keep raw tokens in cache keys visible in logs/metrics; HMAC and cached data still require protection.
- Never turn cached scope metadata into blanket ownership over all records; the RS must enforce current ACL/tenant checks.

### HTTP Cache and Introspection Cache Are Two Separate Layers

`Cache-Control: no-store` on token responses or API responses is not the only way to bound **internal introspection caches**. Configure verification result caches separately, specifying placement, TTL, revocation mechanisms, read permissions, and potentially sensitive data.

A leaked or revoked token does not become "safe" merely because its value is a hard-to-decode opaque string. Components holding `active:true` results must enforce cache bounds.

## 18. Token Type and Cases Where Bearer Must Not Be Used

When the AS returns `token_type`, clients must obey the corresponding usage method. **Never switch every token type to Bearer for convenience**.

### 18.1. Standard Bearer Token

~~~http
Authorization: Bearer <access-token>
~~~

The token holder presents the credential; the RS verifies the token and permissions.

### 18.2. DPoP-Bound Access Token

With **RFC 9449 — Demonstrating Proof of Possession**, when a token is issued for `DPoP` usage, requests to the RS take the form:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof-jwt>
~~~

The RS must verify the proof (signature, HTTP method, target URI, timestamp, nonce if applicable, key binding, and token) per RFC 9449. **Simply copying the access token value to a Bearer header while dropping the proof does not satisfy DPoP protection**.

A DPoP proof carries request info, yet does not replace audience/scope or object permission checks. If both the private key and token are stolen, risk remains.

### 18.3. mTLS Certificate-Bound Access Token

With **RFC 8705**, a token can be **bound to a client certificate**. An implementation may still send the access token in `Authorization: Bearer <token>`, yet the RS **must verify the TLS client certificate and its binding to the token**.

This clarifies the two axes: seeing a Bearer header **is not enough** to conclude a token is not sender-constrained if the AS–RS contract also requires mTLS. Never equate mTLS client authentication at the token endpoint with the RS enforcing **certificate-bound tokens** upon usage.

### 18.4. ID Tokens or Refresh Tokens Are Not Access Tokens to Call an RS

Never send an **OIDC ID token** as a Bearer access token to APIs unless the API explicitly defines a very specific separate protocol; in standard OAuth/OIDC, ID tokens are meant for clients, with the client as their audience. **Refresh tokens** must be sent to the AS endpoint supporting refresh grants per contract, never placed in the Authorization header to a Resource Server.

## 19. Client Implementation and Control Examples

### 19.1. cURL Calling an API via Header

~~~bash
curl --request GET \
  --url "https://api.example.com/orders/123" \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json"
~~~

In the example, `ACCESS_TOKEN` must be managed securely in the runtime environment. **Never copy real tokens into shell history or support docs.** Keep in mind some systems expose process arguments or command logs; restrict host access and use proper secret management. Do not enable `-v`/verbose in log-collecting environments without masking Authorization.

### 19.2. JavaScript Backend HTTP Client

~~~javascript
async function requestOrder(accessToken, orderId) {
  const target = new URL(
    "/orders/" + encodeURIComponent(orderId),
    "https://api.example.com"
  );
  if (target.origin !== "https://api.example.com") {
    throw new Error("Untrusted resource origin");
  }

  const response = await fetch(target, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    },
    redirect: "error"
  });

  if (response.status === 401) {
    throw new Error("Access token not accepted");
  }
  if (response.status === 403) {
    throw new Error("Insufficient permission");
  }
  if (!response.ok) {
    throw new Error("Resource request failed");
  }
  return response.json();
}
~~~

This is an **example of transport and error handling**, not a complete OAuth client. Callers must still obtain tokens via valid grants, never log `accessToken`, defend against `orderId` injection, and handle retries/token refreshes per policy. `redirect:"error"` helps prevent one class of token forwarding across redirects; other clients may have dedicated redirect blocking.

### 19.3. Never Attach Tokens Globally to All Application Requests

Anti-pattern:

~~~text
global_http_client.default_headers["Authorization"] =
    "Bearer " + access_token

global_http_client.get(user_supplied_url)   # Nguy hiểm nếu URL ngoài AS/RS tin cậy
~~~

A shared HTTP client could be used to call **third-party APIs** and leak Bearer tokens in Authorization headers. Bind tokens to **specific audiences/origins** and create separate HTTP clients per resource server.

If a token is needed for another API, request a token with the right audience rather than reusing an existing Bearer token.

## 20. Spring Security Resource Server Example

In Spring Boot/Spring Security, a Resource Server can process Bearer headers and invoke introspection to verify opaque tokens.

Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
~~~

Introspection credentials reside on the **RS backend** and must come from a secret manager or secure environment variables, never hardcoded in source or browsers. The example assumes the AS supports RS client authentication via Basic; if the AS requires mTLS/private-key JWT, configure the introspector HTTP client accordingly.

Endpoint configuration example:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

This example requires imports, dependencies, and method/path rules appropriate for the actual Spring Security version. Spring Security typically maps introspection scopes to authorities prefixed with `SCOPE_`.

**Easy-to-miss point:** configuring `hasAuthority("SCOPE_orders.read")` **does not automatically verify audience/issuer per custom API policy**. With opaque introspection, configure an additional verification layer in `OpaqueTokenIntrospector` or an equivalent authentication extension point:

~~~text
function validating_introspector(raw_token):
    principal = trusted_delegate.introspect(raw_token)

    require trusted_issuer_contract(principal)
    require expected_audience_match_or_verified_caller_binding(principal)
    require expiry_and_sender_binding_pass(principal)

    return principal    # Chỉ authorities từ scope đã được AS xác nhận
~~~

This is **pseudocode**, not directly compilable Java. Validation policy must run **before considering Authentication valid**, and controllers/services still check order ownership permissions.

### 20.1. Protecting Output Data When Receiving Bearer Tokens

Example:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {
    return orderService.findOrderVisibleToVerifiedCaller(
        orderId, authentication);
}
~~~

The service method must check tenant/subject/ACL; a token with `orders.read` does not grant reading every record. Never take `X-Username`, `X-Scope`, or `order.owner_id` from untrusted inputs as grounds to bypass permissions.

## 21. When Tokens Expire or Are Revoked, What Do Clients Send?

Clients may encounter HTTP 401 `invalid_token` when an access token expires or is invalidated. Behavior depends on the grant:

1. **Do not resend the invalid token repeatedly** hoping the RS will change its mind.
2. If a valid refresh token exists, the client exchanges it at the **AS token endpoint** under the refresh grant, with client/rotation bindings and security policies.
3. If refresh is rejected or the grant ended, the client returns to an appropriate authorization flow or prompts the user to log in again if required.
4. New tokens must be used with the right **token_type** and **audience**; never forward old tokens to another resource.
5. On logout or detected token leakage, invoke **revocation** and purge local data per policy.

Never send:

~~~http
Authorization: Bearer <refresh-token>
~~~

to a Resource Server to "substitute" for an access token. Refresh tokens are credentials for the **client–AS flow**, not access tokens for APIs.

### 21.1. Handling Retries

Clients may retry requests on timeouts yet must distinguish:

- **401 token invalid:** may need a new access token; do not retry the same token infinitely.
- **403 insufficient_scope:** a new token with the same permissions will likely still fail; appropriate permissions/grants are needed.
- **503 AS verification unavailable:** may retry with bounded backoff; changing tokens does not necessarily fix an AS outage.
- **POST/PATCH with side effects:** never retry blindly; use idempotency keys, transactions, or duplicate-prevention mechanisms per business contract.

When retrying, keep applying audience, origin, and redirect policies. Never auto-send tokens to redirect URLs or unverified secondary endpoints.

## 22. Threat Model and Protection Principles at Each Layer

| Layer | Prominent risks | Controls |
| --- | --- | --- |
| **Authorization Server** | Issuing overly privileged tokens, cached/logged responses | Client/grant policy, minimal scope/audience, no-store, secrets management |
| **OAuth Client** | Tokens hit by XSS, leaked in local storage, shell history, or URLs | Appropriate BFF/storage architecture, CSP, never log tokens, bounded lifetime |
| **HTTP library** | Auto-redirects or global headers sending tokens to wrong origins | Per-resource clients, origin allowlists, restricted redirects |
| **Edge / Reverse proxy** | Logging Authorization/queries, misrouting, cross-user caches | Redaction, TLS, auth policies, no shared caching of private data |
| **Gateway / service mesh** | Trusting self-asserted headers, forwarding tokens to other audiences | Trusted gateway identity and assertions, token exchange if needed |
| **Resource Server** | Only parsing Bearer header, skipping active/audience/scope/ACL | RFC 7662 introspection/validation, least privilege, deny-by-default |
| **Introspection call** | RS using wrong credentials, AS timeout/5xx, wire token leak | HTTPS, RS auth, bounded timeout/retry, fail closed |
| **Cache / telemetry** | Stale verification data or tokens appearing in metrics/logs | TTL, issuer/audience partitioning, mask credentials, strict read access |

### Recording Security Events Without Logging Tokens

Audit example:

~~~json
{
  "event": "api.auth.rejected",
  "request_id": "req-204",
  "service": "orders-api",
  "reason_code": "WRONG_AUDIENCE",
  "route": "GET /api/orders/{id}",
  "timestamp": "2026-12-05T02:00:00Z"
}
~~~

This template **does not log Bearer tokens, client secrets, or raw introspection responses**. If linking multiple events for the same token in operations is necessary, an internal HMAC fingerprint may be used, while protecting the key and minimizing retention per data policy.

Never let token-bearing URLs, `Authorization`, `DPoP` proofs, or credentials flow into distributed tracing span attributes without redaction.

## 23. Case Study: Shop Web, Orders API, Gateway, and Reports Worker

### Context

- Authorization Server: `https://auth.example.com`, issuing Bearer opaque access tokens.
- Orders API: `https://api.example.com/orders`, requiring `orders.read`/`orders.write`.
- Reports API: `https://api.example.com/reports`, requiring `reports.read`.
- `shop-web`: uses Authorization Code + PKCE, user `user-42`.
- `reports-worker`: confidential client using Client Credentials.
- All external requests pass through an API Gateway with TLS termination; gateway and RS communicate over a protected service network.

### Scenario A — Proper Header Transmission

AS issues token `T1` for `shop-web`, scope `orders.read`, audience Orders, TTL 10 minutes. Client sends `Authorization: Bearer T1` over HTTPS to Orders. Gateway masks the header from logs and forwards to the right route. RS introspects, verifies `active:true`, audience, scope, and user ACL on the order, then returns results.

**Conclusion:** proper transmission only delivers the credential to the right place; **the RS still must verify it**.

### Scenario B — SDK Puts Token in Query

A legacy SDK calls `GET /orders/123?access_token=T1`. Proxy logs the URL and APM captures full URLs. This risks credential leakage even over HTTPS connections.

**Remediation:** disable the query method for new APIs, migrate SDK to headers, purge or mask tokens from logs/telemetry, assess the incident, and revoke potentially exposed tokens.

### Scenario C — Cross-Origin Redirect

Orders API returns HTTP 302 to `https://reporting.partner.invalid` due to misconfiguration. The client must not forward `Authorization: Bearer T1` to the unknown origin. If the HTTP library follows redirects by default, configure or wrap it to block cross-origin credential forwarding, with regression tests.

**Conclusion:** TLS still fails to protect tokens if the client itself sends the token to the wrong host.

### Scenario D — Two Token Sources

A request contains `Authorization: Bearer T1` and `?access_token=T2`. Gateway parses the header while the backend parses the query.

**Remediation:** reject multi-source requests, logging an error code without exposing tokens. Never let two layers construct Authentication from two different credentials.

### Scenario E — Syntactically Valid Token with Wrong Audience

`T1` is sent to Reports API. Introspection may still return `active:true`, yet `aud=Orders`. Reports API must reject it, rather than relying on similar-looking scopes or a logged-in client.

### Scenario F — Revoked Token While RS Still Has Cache

AS receives a revocation request for `T1`, while Orders API holds an `active:true` cache entry with 8 seconds remaining. Under TTL policy, requests may still succeed within this window. Operations must measure **revocation lag**, add invalidation if risk demands, and never describe revocation as strictly instantaneous.

### Scenario G — AS Introspection Loses Connectivity

RS receives a valid Bearer header yet AS times out with no unexpired cache. RS **fails closed**, possibly returning 503. Never assume the token is valid because of an `ot_` prefix, prior acceptance, or a client-sent `X-User` header.

### Scenario H — Backend Service Sends Right Audience

`reports-worker` is issued token `T2` by AS for Reports API, scope `reports.read`. Worker uses Bearer headers with an HTTP client dedicated to the Reports origin. RS verifies the service token and builds a **service principal**, never assuming the worker is an end user.

## 24. Token Transmission Rules Test Matrix

| Test | Input | Expected behavior |
| --- | --- | --- |
| Standard Authorization header | `Authorization: Bearer T`, valid token | RS extracts one token and proceeds with verification |
| Missing Authorization on protected endpoint | No token | HTTP 401 + Bearer challenge |
| Wrong header scheme | `Authorization: Basic ...` | Not accepted as Bearer token |
| Empty token or placeholder | `Bearer` / `Bearer null` | Does not create successful Authentication |
| Header with unusual syntax | Extra whitespace/out-of-contract values | Parser handles per standard or rejects |
| Valid token with different length/prefix | AS changes opaque handle | RS does not block solely on shape if within bounds |
| JWT with two dots | Unverified JWT | Not automatically treated as valid token |
| Token in form body meeting legacy conditions | `application/x-www-form-urlencoded`, appropriate method | Processed only if RS supports and contract permits |
| Token in JSON body on standard Bearer API | `{"access_token":"T"}` | Not treated as RFC 6750 §2.2 method |
| Token in form body with GET | GET + body | Reject/do not support such token transport |
| Token in query | `?access_token=T` | Rejected by new APIs; legacy applies mitigations and deprecation plan |
| Header and query simultaneously | Two credential sources | Reject `invalid_request` |
| Header and form body simultaneously | Two credential sources | Reject `invalid_request` |
| Multiple Authorization headers | Ambiguous credential | Reject safely, never pick randomly |
| HTTPS to HTTP switch | Redirect or URL downgrade | Never send credentials over HTTP |
| Cross-origin redirect | Destination outside allowlist | Never forward Bearer token |
| Proxy access logs | Authorization header | Token redacted |
| URL/query logs | `access_token` in legacy URL | Redaction, alerting, and remediation |
| CORS preflight | Cross-origin browser with Authorization | Proper CORS policy; RS still verifies token |
| Gateway principal spoofing | Client sends `X-Authenticated-User` | External headers ignored |
| Orders token to Reports | `active:true`, wrong audience | RS rejects |
| Has scope but lacks data ownership | Wrong ACL | RS denies business authorization |
| Introspection HTTP 200 yet inactive | `{"active":false}` | RS rejects token |
| Introspection returns string active | `{"active":"true"}` | Do not coerce to valid Boolean |
| Token missing required scope | Token active/right audience | 403 `insufficient_scope` |
| Expired token | `exp` passed | Reject, never use expired cache |
| Revoked token | AS returns `active:false` | Reject once fresh state verified |
| Cache from another API | Same token, different issuer/RS/audience | Never reuse cross-context results |
| AS timeout, right-context cache within TTL | Trusted result available | May use within TTL, check time/ACL |
| AS timeout, no valid cache | Unverifiable | Fail closed; possibly 503 |
| Wrong RS introspection credential | AS returns 401 to RS | Ops error; never grant access or leak secrets |
| Refresh token sent to RS | Not an access token per contract | RS rejects |
| DPoP token missing proof | Token type is DPoP | RS rejects |
| mTLS-bound token wrong certificate | Proof differs from binding | RS rejects despite matching access token text |
| HTTP 401 vs. 403 | Invalid token vs. insufficient scope | Appropriate status and WWW-Authenticate |
| Retry POST after timeout | Request may have written data | Idempotency/concurrency policy enforced |

**Testing priority** belongs on cases interpreted differently across HTTP layers: header + query, cross-origin redirects, tokens in logs, gateway-forwarded identity, valid token with wrong audience, and AS outages.

## 25. Production Bearer Token Transport Checklist

1. **Token type:** Does the client respect the AS-returned `token_type`, never assuming every token goes via Bearer?
2. **Header:** Do new APIs use `Authorization: Bearer` over HTTPS as the standard method?
3. **One source/request:** Are header + body/query and multiple ambiguous Authorization headers rejected?
4. **Legacy body:** If supporting form bodies, do they follow `application/x-www-form-urlencoded`, HTTP method, and RFC 6750 §2.2 limits?
5. **Legacy query:** Is there a plan to eliminate `?access_token=` and redact across logs, analytics, and CDN/URL caches?
6. **TLS:** Are server certificates verified, HTTP downgrades prevented, and post-gateway hops protected?
7. **Redirects:** Do HTTP clients avoid sending tokens to origins outside allowlists or untrusted endpoints?
8. **Origin/CORS:** Do browser apps have proper CORS policies while the RS validates tokens independently of CORS?
9. **BFF/session:** If holding tokens on the backend, are CSRF, session fixation, and cookies protected?
10. **Proxy/gateway:** Are Authorization headers forwarded only to the right targets, never logged or sent to third parties?
11. **Gateway assertions:** If offloading auth, does downstream verify gateway identity and block spoofed headers?
12. **Audience:** Do tokens reach only target RSs, with backends never forwarding Orders tokens to Payments when audience mismatches?
13. **Introspection:** Does the RS use trusted AS endpoints, TLS, and its own credentials, never sending Bearer tokens to client-supplied URLs?
14. **Validation:** Does the RS check Boolean `active`, issuer, audience, lifetime/sender constraints, scope, and then business permissions?
15. **No-store:** Do token responses and private data have appropriate HTTP caching policies without shared caches mixing users?
16. **Introspection cache:** Are cache keys partitioned by issuer/RS/audience, with TTLs never exceeding `exp` and revocation targets?
17. **Revocation:** Is there an access token revocation mechanism and measurement of how long RSs accept stale caches?
18. **Fail closed:** On AS timeout/5xx or expired caches, does the RS avoid skipping authentication?
19. **Errors:** Do HTTP 401/400/403/503 and Bearer challenges fit context without leaking secrets?
20. **Observability:** Are credentials redacted in application logs, proxies, APM, tracing, crash reports, and tooling?
21. **Non-HTTP clients:** Do gRPC/WebSocket/SSE use dedicated auth mechanisms without putting long-lived tokens in URLs?
22. **Sender constraints:** If the AS issues DPoP/mTLS-bound tokens, does the RS verify required proofs/certificates?
23. **Retries:** When tokens expire or write requests retry, are idempotency and refreshes handled in the right place?
24. **Regression tests:** Are there negative tests for multiple token sources, redirects, wrong audience, stale caches, and AS outages?

**Conclusion:** Bearer access tokens must be **transmitted over a secure channel, to the right Resource Server, using only a single transmission method per request**. For HTTP APIs, the preferred method is **`Authorization: Bearer <access-token>` over HTTPS**; form-body usage applies strictly under standard conditions and URL queries should be avoided. With opaque tokens, proper transmission **is not enough**: the Resource Server must still verify tokens via trusted introspection, check issuer/audience/scope/expiration/revocation, enforce business permissions, and **fail closed** when verification is impossible. Protecting credentials from logs, redirects, caches, browsers, and proxies is just as critical as the token-generation algorithm.

## Standard Reference Documents

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): §2.1 Authorization header, §2.2 form body, §2.3 URI query, §3 WWW-Authenticate, §5 security considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token response, `token_type`, grants, scope, and secure credential transmission requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS verifying opaque access tokens via AS and handling `active`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping access tokens to target Resource Servers.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation/token exchange across resources.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization codes, without making access tokens sender-constrained.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and token type `DPoP`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security measures.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Authorization, WWW-Authenticate, and HTTP authentication.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): RS configuration examples with opaque Bearer access tokens and introspection.
