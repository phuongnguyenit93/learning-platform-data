# Receiving Bearer Tokens

## Learning Objectives

After this lesson, you can:

- Explain what a **Bearer access token** is and where a Resource Server (RS) receives the token in an HTTP request.
- Analyze the `Authorization: Bearer <token>` header under OAuth 2.0 Bearer Token Usage (RFC 6750), including missing, malformed, or multi-source token cases.
- Clearly distinguish **receiving/extracting a token**, **verifying a token**, and **authorizing an operation**.
- Describe how an RS forwards an opaque access token to an Authorization Server (AS) for **introspection** under RFC 7662; checking `active`, audience, scope, lifetime, and business permissions.
- Return 400/401/403/503 errors appropriately in context without exposing tokens in responses, logs, URLs, or traces.
- Design a secure token reception point when using an API gateway, reverse proxy, caching, revocation, and AS connectivity failures.

## 1. What Is a Bearer Token and Who Receives It?

A **Bearer token** is a token used under the mechanism that any party **possessing the valid token value** can present it to request access within the token's granted scope. Under [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), an RS supports Bearer authentication via the HTTP `Authorization` header.

In OAuth 2.0, a typical flow is:

1. **Client** is issued an access token by the AS through an appropriate grant.
2. Client sends the access token when calling a **Resource Server** API.
3. RS reads the token and verifies it using a trusted mechanism.
4. RS checks whether the token is intended for the right purpose, has sufficient endpoint permissions, and has permissions for the specific data.
5. RS allows or denies the request and returns an appropriate response.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    C->>RS: GET /orders/123 + Authorization: Bearer <opaque-token>
    RS->>RS: Trích xuất Bearer token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active, scope, aud, exp, sub...
    RS->>RS: Kiểm tra trạng thái, phạm vi và quyền đơn hàng
    RS-->>C: 200 nếu hợp lệ / 4xx hoặc 5xx phù hợp
~~~

In this module, an **opaque access token** is treated as a string that cannot be self-interpreted by the RS. The RS does not decode the token to infer identity, scope, or expiration date; the RS typically queries the AS via **token introspection**. The token string might look like this (mock data only):

~~~text
opq_Y6vN1tH8pQ4sR7xK2
~~~

It is impossible to conclude whether that token is still valid or intended for which API just by looking at the string.

**Key point:** **receiving a Bearer token ≠ valid token ≠ authorized request.** These are three distinct verification steps.

## 2. Receiving Tokens in the HTTP Authorization Header

### 2.1. Recommended Sending Method

The Client sends an HTTP request to the RS:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_Y6vN1tH8pQ4sR7xK2
Accept: application/json
~~~

The main components include:

| Component | Example | Meaning |
|---|---|---|
| **Authorization** | HTTP header name | Where the Client presents authorization credentials to the RS. |
| **Bearer** | Authentication scheme name | Indicates that the following value is a Bearer token. |
| **One or more spaces** | `Bearer <token>` | Separates the scheme from the token value according to Bearer syntax. |
| **Token** | `opq_Y6vN1tH8pQ4sR7xK2` | Secret value that must be kept **intact**, used for verification. |

RFC 6750 requires Resource Servers **to support the Authorization header method**. OAuth 2.0 also describes passing tokens via a form body or URI query under certain conditions, but **the header is the preferred choice**. For new APIs, the contract should specify accepting tokens only from the Authorization header unless compatibility requirements are separately evaluated.

Notes when reading the header:

- The header name `Authorization` and scheme name `Bearer` are matched case-insensitively per HTTP semantics; **the token value must preserve case**.
- The RS must extract exactly **one** Bearer credential per request. Do not concatenate tokens, and do not sequentially try multiple tokens.
- A token does not necessarily take the form of a three-part JWT or decodable Base64. An opaque token should be treated as unstructured data issued by the AS.
- Do not put tokens into logs/debug output, even when the request is rejected. Syntax checking only aims to extract the token; it does not prove the token was issued by the AS.

### 2.2. Bearer Syntax and Handling Malformed Input

Under RFC 6750, Bearer credential syntax has the form:

~~~text
Authorization: Bearer <b64token>

b64token = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/" ) *"="
~~~

The symbol `b64token` is the RFC's syntax rule name; **it does not mean the RS must Base64-decode an opaque token**. Valid token strings from an AS may vary in length; the RS may apply policy-appropriate header and token size limits to reduce DoS risk.

Examples to distinguish:

| Request | Handling approach |
|---|---|
| `Authorization: Bearer opq_ABC123` | Extract the string, then verify; must not grant access automatically. |
| Missing `Authorization` | Return appropriate Bearer challenge if the endpoint requires a token. |
| `Authorization: Bearer` | Credential lacks a value; treat as malformed request. |
| `Authorization: Basic ...` | Scheme is not Bearer; if the endpoint only supports Bearer, do not use this credential to call introspection. |
| `Authorization: Bearer tokenA tokenB` | Malformed syntax; do not take one part and let it pass. |
| Two `Authorization` headers or two ambiguous credentials | Reject the request instead of silently prioritizing one value. |
| `Authorization: Bearer opq_abc` alongside `access_token` in query | Do not silently pick the first or second token; handle per anti-multiple-transmission-method policy. |

In implementation, **web servers, frameworks, or reverse proxies may normalize headers** before middleware runs. The RS needs to rely on header-reading APIs capable of detecting duplicates or configure proxies to drop ambiguous requests. Header reading and matching must be consistent between gateway and application to avoid two layers interpreting different credentials.

### 2.3. Why Avoid Query Parameters and Form Bodies?

RFC 6750 mentions passing access tokens via:

- **Authorization request header:** `Authorization: Bearer <token>`; the recommended standard method.
- **Form-encoded body:** only under limited RFC conditions; not a common method for JSON APIs.
- **URI query parameter:** `?access_token=<token>`; mentioned in the RFC but **should not be used** because it easily leaks through URLs and intermediary infrastructure.

Example to avoid:

~~~http
GET /orders/123?access_token=opq_Y6vN1tH8pQ4sR7xK2 HTTP/1.1
Host: api.example.test
~~~

URLs often enter proxy logs, browser history, monitoring, analytics, or shared links; the token can be inadvertently exposed. When designing APIs, **do not support query tokens** to reduce token intake paths and avoid ambiguity.

RFC 6750 also stipulates that a Client **must not use multiple token transmission methods in the same request**. An RS needs a clear policy for requests intentionally sending tokens across multiple locations; do not try each location until a valid token is found.

## 3. Extracting a Token Differs from Verifying a Token

After receiving an HTTP request, the RS goes through the following decision layers:

| Layer | Question to answer | Source of evidence |
|---|---|---|
| **1. Extraction** | Does the request have exactly one Bearer credential per the API contract? | HTTP header via a trusted parser. |
| **2. Verification** | Is the token active and issued/recorded by a trusted AS? | Introspection or a trusted verification mechanism. |
| **3. API constraints** | Is the token intended for this RS, with sufficient scope and within lifetime? | Trusted metadata and RS policy. |
| **4. Data authorization** | Is the subject allowed to operate on the specific resource? | Business rules, ownership data, and system constraints. |

~~~mermaid
flowchart TD
    A["HTTP request tới RS"] --> B{"Đúng một Bearer token?"}
    B -->|"Thiếu"| C["401 + Bearer challenge"]
    B -->|"Sai cú pháp / nhiều token"| D["400 invalid_request hoặc lỗi theo chính sách"]
    B -->|"Có"| E["Xác minh với AS / cache còn hiệu lực"]
    E --> F{"Kết quả tin cậy?"}
    F -->|"AS lỗi / timeout"| G["503: không thể xác minh"]
    F -->|"Có"| H{"active === true?"}
    H -->|"Không"| I["401 invalid_token"]
    H -->|"Có"| J{"Đúng aud, thời hạn, scope?"}
    J -->|"Sai audience / hết hạn"| I
    J -->|"Thiếu scope"| K["403 insufficient_scope"]
    J -->|"Đúng"| L{"Được phép truy cập tài nguyên cụ thể?"}
    L -->|"Không"| M["403/404 theo chính sách"]
    L -->|"Có"| N["Thực thi API"]
~~~

**Why are four layers needed?** A token may be active and have scope `orders:read`, yet be issued for `payments-api`; orders-api must reject it. Even when the audience matches, `user-42` is still not implicitly permitted to view `user-99`'s order.

## 4. Resource Server Verifies Opaque Tokens via Introspection

### 4.1. The RS Is the Caller, Not a Public Client

In the common opaque token model, the RS sends the token to the AS's **introspection endpoint** under [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_Y6vN1tH8pQ4sR7xK2&token_type_hint=access_token
~~~

In a real request, the `token` parameter must be properly **form URL-encoded**. `token_type_hint=access_token` is an optional hint, not a substitute for verification; the AS may ignore the hint.

The AS protects the endpoint with RS authentication/authorization suited to the system. Basic authentication in the example is one possibility; the AS may also support other methods. **Do not place RS credentials in an SPA/mobile app or accept an introspection URL from Client input.**

Because a Bearer token grants access if intercepted, **Client → RS** and **RS → AS** must be protected with TLS; the RS must also verify the AS host. Keep tokens out of URLs, logs, traces, and error messages.

### 4.2. Active Response

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

**This is an example response**, not a list of mandatory fields. Under RFC 7662, the mandatory field in an introspection response is **`active`** as a Boolean. The fields `scope`, `aud`, `exp`, `client_id`, `sub`, `iss` are **optional**; the AS may restrict metadata based on token type and the permissions of the querying RS.

- **active:** the AS evaluates whether the token is active in the introspection context.
- **scope:** granted permissions, typically a space-delimited string of scopes.
- **aud:** target resource/audience set for which the token is permitted; must be matched against `orders-api`.
- **exp / nbf:** expiration time / not-before time if provided; uses NumericDate in **Unix seconds**, not milliseconds.
- **sub:** subject bound to the token, which does not automatically allow accessing any other subject's data.
- **client_id:** identifier of the Client issued the token, not a scope or proof of business permission.

**The RS must verify audience according to its trust contract with the AS.** If metadata omits a field required by RS policy, another designed trust binding must exist, or the RS must **reject the request**; do not interpret an absent field as "allowed everywhere".

### 4.3. Inactive Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

This is a valid introspection result: the token is **inactive**. It may have expired, been revoked, not exist, or the AS may not disclose information to the caller. Do not infer the exact cause solely from `active: false`.

**HTTP 200 on introspection does not mean the Bearer token is valid.** The RS must verify `active === true` before evaluating permissions.

If the introspection endpoint returns **401 due to wrong RS credentials**, **5xx**, **timeout**, or schema-invalid JSON, the RS does not yet have a trustworthy verification result. This is a dependency/configuration error that must be handled safely; it **must not be turned into `active: true`** nor mislabeled as "token revoked".

## 5. Pseudocode for the Bearer Token Reception Layer

The following example separates **reading the HTTP header** from **verifying the token** and **resource authorization**. This is language-agnostic pseudocode, not a complete production middleware.

~~~text
function authenticateAndAuthorize(request):
    // Bước 1: chỉ nhận đúng một header Authorization.
    authHeaders = request.getAllHeaderValues("Authorization")
    if authHeaders.count == 0:
        return 401 with WWW-Authenticate: Bearer realm="orders-api"
    if authHeaders.count != 1:
        return 400 with Bearer error="invalid_request"

    // Bước 2: kiểm tra scheme/cú pháp, không giải mã token.
    auth = parseAuthorizationHeader(authHeaders[0])
    if auth.scheme case-insensitively != "Bearer":
        return 401 with Bearer challenge
    if auth.token missing or not matchesSupportedBearerSyntax(auth.token):
        return 400 with Bearer error="invalid_request"
    if request.alsoContainsTokenInQueryOrBody:
        return 400 with Bearer error="invalid_request"

    // Bước 3: xác minh bằng AS tin cậy.
    // Endpoint, credential, timeout phải là cấu hình phía RS.
    try:
        metadata = getUnexpiredTrustedIntrospectionResult(
            auth.token, expectedRS="orders-api"
        )
        if metadata is absent:
            metadata = postIntrospectionToConfiguredAS(auth.token)
            validateIntrospectionSchema(metadata)
            cacheWithinApprovedTTL(metadata)
    catch introspectionUnavailable or responseUntrusted:
        return 503 Service Unavailable

    if metadata.active is not exactly true:
        return 401 with Bearer error="invalid_token"
    if metadata.exp is present and now >= metadata.exp:
        return 401 with Bearer error="invalid_token"
    if metadata.nbf is present and now < metadata.nbf:
        return 401 with Bearer error="invalid_token"

    // Bước 4: đúng API và đủ scope.
    if not trustedAudienceMatches(metadata, "orders-api"):
        return 401 with Bearer error="invalid_token"
    if not scopeContains(metadata.scope, "orders:read"):
        return 403 with Bearer error="insufficient_scope"

    // Bước 5: kiểm tra quyền nghiệp vụ theo đơn hàng.
    principal = resolveTrustedPrincipal(metadata)
    if not mayReadOrder(principal, request.path.orderId):
        return 403 or 404 according to resource policy

    return continueProcessingRequest()
~~~

When a reverse proxy or framework processes headers before middleware, `getAllHeaderValues` might not return every raw value; the gateway needs to block duplicate/malformed requests early and ensure a consistent interpretation. Specific branches such as `OPTIONS` preflight, public endpoints, refresh/retry, multiple issuers, clock skew, and response challenges must be implemented per actual policy.

**Do not use a criterion like "string starts with `opq_`" to verify tokens.** Prefixes are illustrative only; an attacker can craft strings with the same prefix.

## 6. HTTP Status and WWW-Authenticate When the RS Denies

A common mistake is the RS returning **401 for every case**, or treating AS errors as invalid tokens. RFC 6750 specifies Bearer error codes and `WWW-Authenticate` usage.

| Case | Common response | How the Client interprets it |
|---|---|---|
| No credentials provided | **401**, `Bearer` challenge (usually without error). | Needs to present a valid access token. |
| Broken Bearer syntax, multiple token transmission methods | **400**, possibly `invalid_request`. | Fix the request; do not try tokens one by one. |
| Unaccepted, expired, inactive, or wrong-audience token | **401**, `invalid_token` when appropriate. | Stop using the token; obtain a new one if a valid flow exists. |
| Valid token but missing scope | **403**, `insufficient_scope`. | Additional permissions needed through proper flow; refreshing with same permissions will not resolve it. |
| Valid token but no permission on specific object | **403** or **404** per API policy. | Not permitted to access that resource. |
| Unable to verify due to AS timeout/error/misconfiguration | Often **503** or an appropriate dependency error. | Handle temporary failure; do not infer the token was revoked. |

**Missing token:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

**Invalid token:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**Token missing scope:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
Cache-Control: no-store
~~~

These snippets are examples. Do not include token values, introspection credentials, or internal details in the `error_description` header. For AS errors, the RS should keep **error codes distinguishing dependency outages from token errors**, so the Client does not endlessly loop login or refresh flows.

## 7. Receiving Tokens Behind an API Gateway or Reverse Proxy

In production products, HTTP requests may pass through multiple layers:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS + Authorization: Bearer"| G["API Gateway / Reverse Proxy"]
    G -->|"Kênh tin cậy + thông tin xác thực được bảo vệ"| RS["Resource Server"]
    RS -->|"Introspection qua TLS"| AS["Authorization Server"]
    AS -->|"active + metadata"| RS
    RS -->|"Quyết định và phản hồi"| G
    G --> C
~~~

Questions to resolve before deployment:

1. **Where does TLS terminate?** If TLS termination occurs at the gateway, the path from gateway to RS still needs appropriate protection (e.g., TLS/mTLS or a controlled trusted network), because Bearer tokens and request data remain sensitive.
2. **Does the gateway forward the Authorization header?** Some proxies strip or use this header for their own authentication. Configuration must clarify whether the RS verifies the Bearer token itself or the gateway verifies it on the RS's behalf.
3. **Who is allowed to write verified identity information?** If the gateway verifies the token and then passes internal metadata, the RS must only trust identity context/headers from an **authenticated gateway**, and must block Clients from spoofing those headers.
4. **Can there be two Authorization headers?** Gateway and RS must handle this consistently, avoiding differing parsers between outer and inner layers.
5. **Are there multiple APIs/tenants/ASs?** The RS must use trusted configured AS and audience mappings; never let the Client specify an arbitrary introspection endpoint.

### Two Responsibility-Splitting Models

**Model A — RS verifies independently:** Gateway forwards the token safely to the RS; the RS calls the AS and enforces the entire policy. Simple to assign responsibility, though each RS must have the right verification configuration.

**Model B — Gateway checks the token:** Gateway may introspect and pass authenticated context to the RS over an internal channel. The RS must ensure **only a trusted gateway can create that context**, and must not skip scope/audience/business permission checks if the gateway has not fully enforced them. To reduce risk, block direct access to the RS from untrusted networks and strip client-asserted identity headers.

Do not "authenticate twice" or "blindly trust proxy results" by default; the architecture must explicitly describe **which component verifies what** and how the boundary between them is protected.

## 8. Scope, Audience, and Business Permissions After Receiving a Token

An RS typically has multiple endpoints with different requirements:

| Endpoint | Illustrative minimum scope | Audience | Business check |
|---|---|---|---|
| `GET /orders/123` | `orders:read` | `orders-api` | Subject is allowed to view order 123. |
| `POST /orders` | `orders:write` | `orders-api` | Subject is allowed to create an order in the relevant account. |
| `DELETE /orders/123` | `orders:delete` | `orders-api` | Subject is allowed to cancel/delete the order in its corresponding state. |

These are **example policies**, not mandatory OAuth standard scopes. Scope only indicates the **granted operation group**; audience restricts the **target RS**; and business policy decides **which objects may be acted upon**.

Suppose a token has:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Case `GET /orders/123`: the RS still must check that user-42 owns or is granted permission to read order 123. Case `DELETE /orders/123`: the scope itself is already insufficient, even though the token is active and has the right audience.

A token with audience `payments-api` must not be accepted by the RS at `orders-api` just because both APIs share an AS or have similar-looking scopes. Audience checking prevents **token substitution** across services.

## 9. Accounting for Lifetime and Revocation When Using Introspection Cache

If every HTTP request called the AS, the RS would incur extra latency and put heavy load on the introspection endpoint. **Caching introspection results** reduces network calls but increases how long the RS may accept a revoked token.

Example:

| Time | Event | RS state |
|---|---|---|
| 10:00:00 | RS introspects token, receives `active: true`. | Caches result for 30 seconds. |
| 10:00:05 | AS revokes token due to lost device detected. | AS now considers token inactive. |
| 10:00:10 | Client or holder of copied token calls RS. | RS may still accept if cache is unexpired and other checks pass. |
| 10:00:30 | RS cache expires. | RS must introspect again to see `active: false` once AS has synced. |

The post-revocation acceptance window in the example can be up to **25 seconds** at this RS, not counting AS synchronization lag or multiple RS instances.

Basic rule when the AS returns `exp`:

~~~text
remainingTokenLifetime = max(0, exp - currentTime)
positiveCacheTTL = min(policyMaxTTL, remainingTokenLifetime)
~~~

Clocks and lifetime data must use the same unit, typically **Unix seconds**. If the AS does not return `exp`, use a bounded TTL per policy and AS/RS contract; never cache `active: true` indefinitely.

The cache must match **AS/issuer, RS, tenant, and introspecting caller context** if results can differ; keep tokens/metadata out of logs and public cache keys. `active: false` results may be cached very briefly per policy, though the inactive reason should not be guessed.

When the AS fails and the cache has expired, default to **fail closed**: the RS grants no access without trustworthy verification. Using an **expired cache** to keep serving during an outage is a separate risk decision that must be narrowly bounded because revoked tokens could be accepted.

## 10. Resilience When Receiving and Verifying Tokens

An API may receive a syntactically valid Bearer header yet fail to return a normal result for various reasons.

| Incident | Risk | Mitigation |
|---|---|---|
| **AS timeout** | RS cannot verify token status. | Bounded timeout, limited retries, report dependency error; do not allow through automatically. |
| **AS returns 5xx/429** | Verification service overload or failure. | Backoff, concurrency limits, circuit breaker, and error rate monitoring. |
| **RS credential with AS expires** | Introspection rejected by AS. | Operational alert, update/rotate secret; do not interpret as revoked token. |
| **AS returns schema-invalid JSON** | RS might accept `active` with wrong type. | Validate response: `active` must be Boolean; missing/wrong means do not grant access. |
| **Multiple RS caches diverge** | Same token rejected at RS A yet temporarily accepted at RS B. | Measure slowest node; design TTL, revocation events, and sync uniformly. |
| **Gateway strips Authorization header** | RS thinks Client is missing token. | Fix forwarding policy and inspect token-redacted logs. |
| **Oversized/malformed token input** | Wastes CPU/IO or causes DoS. | Limit header size, reject early, rate limit. |
| **Request with duplicate credentials** | Gateway and RS interpret differently. | Block at outer layer and use consistent parser handling. |

Useful operational metrics include 401/403/503 rates, header parse errors, introspection latency, cache hit/miss, `active: false` rate, TLS errors, and revocation detection lag after events. **Do not log raw tokens for diagnostics**. Use request IDs, timestamps, API routes, and processing status; if token correlation is needed, use a proper secure identification method with strict access control.

## 11. Bearer Tokens, JWTs, and Sender-Constrained Tokens

### 11.1. Bearer Is the Usage Mechanism; Opaque/JWT Is the Representation

An **opaque access token** can be presented using the **Bearer** scheme. A **signed JWT access token** can also be presented using the Bearer scheme. The word **Bearer** does not specify whether the token is opaque or a JWT.

| Criterion | Bearer opaque access token | Bearer JWT access token |
|---|---|---|
| Client sends to RS | `Authorization: Bearer <token>` | `Authorization: Bearer <token>` |
| Common RS verification | Queries AS via introspection, or equivalent trusted state lookup. | Verifies signature and claims locally with trusted keys, optionally with status checks. |
| Early revocation | Usually reflected via fresh introspection; caching can cause delay. | Cannot be known from signature/exp alone; requires denylist, sessions, introspection, or events. |
| Exposure risk | Any holder of the token can attempt to use it within the token's scope. | Similar if the token is used as a Bearer token. |

**JWTs are not automatically safe against token exposure**: signatures protect integrity and issuer authenticity, not proof that the request sender is the legitimate owner of the token.

### 11.2. Sender-Constrained Tokens Change How Tokens Are Received

Some systems need to reduce replayability of stolen tokens using **sender-constrained access tokens**:

- With **mTLS-bound tokens** ([RFC 8705](https://www.rfc-editor.org/rfc/rfc8705)), the RS must verify binding between the token and the matching Client certificate, in addition to token status/permissions.
- With **DPoP** ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)), the Client uses proof-of-possession of a key and the corresponding scheme per protocol, not just an ordinary Bearer header.

These are extension mechanisms requiring specific binding-evidence checks. If a token is issued with a sender-constrained requirement, the RS cannot skip that check merely because introspection returns `active: true`.

## 12. Practice Scenario: Three Requests to orders-api

**Request A — Conditions Met**

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_VALID_FOR_ORDERS
~~~

AS returns `active: true`, `scope: orders:read`, `aud: ["orders-api"]`, `sub: "user-42"`. Order 123 belongs to user-42. **RS returns the data** if remaining checks succeed.

**Request B — Token Still Active, Wrong Permissions**

~~~http
DELETE /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_VALID_FOR_ORDERS
~~~

Token only has `orders:read`, while the endpoint requires `orders:delete`. **RS returns 403 insufficient_scope**, does not treat the token as revoked, and does not let the Client escalate scope.

**Request C — Token Revoked**

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_REVOKED
~~~

AS returns `{"active":false}`; RS must not return data even though introspection HTTP status is 200. **RS returns 401 invalid_token**. Client may obtain a new token via a permitted grant or request re-authorization; do not retry continuously with the same token.

### Bearer Token Reception Testing Checklist

| Test | Expectation |
|---|---|
| Missing Authorization header | 401, appropriate Bearer challenge. |
| Header with non-Bearer scheme | Do not pass credential to introspection by mistake; respond per API contract. |
| Bearer without token or with malformed extra parts | 400 invalid_request or appropriate syntax error. |
| Two Authorization headers / token via multiple methods | Reject ambiguous request. |
| Random string with `opq_` prefix unrecognized by AS | 401 invalid_token. |
| Introspection HTTP 200 but `active:false` | 401 invalid_token. |
| Introspection returns `active: "true"` as a string | Do not grant access: schema-invalid response. |
| Active token but audience of another API | Reject for wrong audience. |
| Active token but missing endpoint scope | 403 insufficient_scope. |
| Active token, sufficient scope, no permission for order | 403/404 per policy. |
| Token revoked while `active:true` cache still has TTL | Acceptable only within defined window, not beyond exp. |
| AS error and RS has no unexpired cache | Do not grant access; report dependency error, e.g., 503. |
| Gateway strips Authorization header | Detect misconfiguration, do not bypass verification mechanism. |
| Request carrying token enters logging/tracing systems | Token must be redacted/excluded from logs and traces. |

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Receiving a Bearer token means the request is authenticated." | The token must be verified via a trusted source before being treated as valid. |
| "Bearer is always a JWT." | Bearer is a token usage mechanism; the token can be opaque or a JWT. |
| "Opaque tokens need to be decoded to read `exp`." | RS typically queries AS/introspection; Client does not infer claims from the string. |
| "RS only needs to check `active:true`." | Audience, scope, lifetime, sender constraint if any, and business permissions are also needed. |
| "HTTP 200 from introspection means allowed." | `{"active":false}` still comes with HTTP 200. |
| "Tokens can be put in URLs for easy debugging." | Tokens leak easily; prefer Authorization header and do not log tokens. |
| "Client_id or token prefix proves the token is valid." | Identifiers/prefixes do not replace AS verification. |
| "When AS fails temporarily, let requests pass for uptime." | Without trusted results, default to fail closed; stale cache is a risky exception. |
| "A signed JWT cannot be replayed." | Signatures do not prevent replay of a stolen Bearer token. |
| "Both 403 and 401 can be handled by infinite refreshing." | 401 may relate to token validity; 403 is usually missing permission—refreshing the same permissions is insufficient. |

## 14. Self-Check Questions

1. Why should an RS receive access tokens via `Authorization: Bearer <token>` rather than a query string?
2. Why does a string starting with `opq_` not prove it is a valid opaque access token?
3. State the differences between **token extraction**, **token verification**, and **resource authorization**.
4. The AS returns HTTP 200 with `{"active":false}`. What must the RS do?
5. An RS receives a token with `aud: ["payments-api"]` on a request to `orders-api`. What should the outcome be if `active: true`?
6. Why must the RS check permission to view a specific order even when the token has `orders:read`?
7. What happens if a gateway and backend parse two Authorization headers in two different ways?
8. When introspection times out, why might **503** describe the situation more accurately than **401 invalid_token**?
9. An RS caches `active:true` for 30 seconds, and the AS revokes the token after 5 seconds. Why can the RS accept the old token for nearly 25 more seconds?
10. In an mTLS-bound token or DPoP architecture, what additional check does the RS need beyond receiving the token string?

**Key Takeaways:** **A Resource Server receives Bearer tokens from HTTP requests, but only grants access after verification and policy enforcement.** With opaque access tokens, verification is typically performed through Authorization Server introspection. A secure design must read exactly one credential, protect the token at every hop, check status, scope, audience, and per-resource permissions, and handle revocation/caching/AS errors consistently.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
