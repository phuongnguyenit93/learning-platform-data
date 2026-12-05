# Proxies and Headers

**Chapter:** Bearer token  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, Clients typically send access tokens to a **Resource Server (RS)** using the HTTP header `Authorization: Bearer <token>`. In real-world architectures, requests rarely go straight to the RS: in front may sit a **reverse proxy, API Gateway, ingress controller, CDN, load balancer, or service mesh**. These components determine which headers are forwarded, which component verifies the token, and which identities the backend is allowed to trust.

**A Bearer token is a credential based on the principle "whoever holds the token can present the token."** If the token leaks via headers, logs, or an untrusted backend, the party holding the token can attempt to use it within its granted lifetime, audience, and scope. This property does not change whether the access token is **opaque** or JWT. The difference: with an **opaque access token**, a proxy/gateway/RS cannot decode the token itself to learn permissions; the party responsible for verification usually must query the **Authorization Server (AS)** via **token introspection (RFC 7662)**.

**Lesson objective:** design the path of the `Authorization` header through proxies safely; distinguish pure proxies from token-verifying gateways; prevent header-stripping bugs, token leaks, or trusting fake identity headers; protect TLS, caches, CORS, and error handling in distributed systems.

## 1. Which Header Holds the Bearer Token?

**RFC 6750** describes how to use OAuth 2.0 Bearer tokens to access resources. The recommended method is sending the token in the **`Authorization` request header** with the `Bearer` authentication scheme.

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_DEMO_TOKEN_VALUE
Accept: application/json
```

In the example, `opa_DEMO_TOKEN_VALUE` is a dummy token, not a live secret. The Client must send the **exact token string issued by the AS**, without decoding it itself, adding quotes, or altering characters.

### Several HTTP Principles

| Component | Meaning | Security note |
|---|---|---|
| **`Authorization`** | Header carrying the credential a Client presents for a protected resource. | This is **sensitive data**; do not record raw values in logs. |
| **`Bearer`** | HTTP authentication scheme used by RFC 6750. | Scheme is handled per HTTP authentication rules; case-insensitive per standard, yet parsing code must be strict. |
| **Token value** | Access token string issued by the AS. | Do not infer scope, audience, or token lifetime from the opaque string's name/prefix. |
| **HTTPS** | Secure channel between token-transmitting points. | Do not use plaintext HTTP with Bearer tokens; pay attention to each hop when TLS terminates at a proxy. |

In HTTP, **header names are case-insensitive**. For example, `Authorization` and `authorization` are the same HTTP field name. With HTTP/2 and HTTP/3, header names are typically represented in lowercase; applications must not depend on uppercase casing.

### Bearer Token Format Is Not Arbitrary Data

RFC 6750 defines Bearer credential syntax compatible with `b64token`. When transmitting via headers, the Client must keep the token verbatim within allowed syntax; do not Base64-encode an extra time and do not URL-encode arbitrarily. Malformed tokens containing newlines, internal whitespace, or control characters must be rejected rather than forced into headers.

**Do not accept two tokens in the same request** and arbitrarily pick a "convenient" token: multiple `Authorization` headers, a comma-merged single header, or both header and query parameter can cause discrepancies between gateway and backend. Establish **a single credential presentation method** and reject ambiguous representations.

## 2. Why Do Proxies Complicate Bearer Token Handling?

A typical request path:

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Authorization: Bearer"| P["Reverse proxy / API Gateway"]
    P -->|"Request được chuyển tiếp"| RS["orders-api (Resource Server)"]
    P -.->|"Introspection nếu gateway kiểm token"| AS["Authorization Server"]
    RS -.->|"Introspection nếu backend kiểm token"| AS
    RS -->|"Truy cập tài nguyên nếu đủ quyền"| DB["Order data"]
```

Along this path, merely misconfiguring the proxy can cause:

- **Lost headers:** the proxy fails to forward `Authorization`, making the backend see an unauthenticated request and return 401.
- **Token leaks:** access logs, tracing, debug responses, header dumps, or requests to other backends contain raw Bearer tokens.
- **Misplaced trust in identity:** the backend accepts `X-User-Id` or `X-Scopes` injected by the Client and treats them as gateway verification results.
- **Wrong-target token usage:** the proxy forwards a token meant for `orders-api` to `payments-api` without checking audience.
- **Skipped verification:** the gateway or backend trusts a token merely because it "looks opaque."
- **TLS termination flaws:** only the Client → proxy leg is encrypted, while proxy → backend traverses an unprotected network.

**Proxies and gateways are infrastructure components, not automatically OAuth Resource Servers.** Their actual role depends on where authentication, authorization, and token verification responsibilities sit.

## 3. Three Architectures to Distinguish

### Architecture A — Pure Reverse Proxy: Backend Verifies Bearer Tokens Itself

The proxy forwards raw `Authorization` over a protected channel to the backend. The backend is the true RS and performs introspection/permission checks.

```text
Client
   -- Bearer opaque-token --> Reverse Proxy
   -- Bearer opaque-token --> orders-api (RS)
   -- POST /introspect --> Authorization Server
```

**Advantages:** the RS retains control over verifying audience, scope, token lifetime, and business permissions. **Condition:** the proxy sends credentials only to **backends authorized to receive them** and must protect internal networks; never forward tokens to logging, monitoring, or untrusted upstreams.

In this model, the proxy must **forward headers accurately**, yet must not turn header values into verified claims. If the proxy has no responsibility to verify tokens, seeing `Authorization` does not mean it authenticated the Client.

### Architecture B — Gateway Verifies First Then Forwards Authenticated Requests

The gateway acts as the **edge token-enforcement point**. It extracts the Bearer token, calls AS introspection, checks the token and route, then forwards a **verified identity context** to the backend under an internal contract.

```text
Client -- Bearer opaque-token --> Gateway
Gateway -- HTTPS + credential RS --> AS introspection
Gateway -- authenticated internal identity context --> Backend
Backend -- object-level authorization --> Data
```

**Advantages:** centralized verification, less duplicated logic. **Risk:** if the backend has a direct access path or trusts externally supplied headers, attackers can **bypass the gateway**. Gateway and backend must agree on internal proof, trusted connections, stripping spoofed headers, and object-level authorization.

### Architecture C — Gateway Verifies, Backend Also Verifies

The gateway blocks invalid tokens at the edge; the backend re-verifies tokens/audience or receives separate credentials matching trust boundaries.

**Advantages:** deeper defense, useful for Zero Trust environments or independent service teams. **Trade-off:** higher introspection traffic and latency; must avoid conflicting results from separate caches and protect tokens when forwarded.

No model is automatically best. **What is mandatory** is knowing who checks `active`, `aud`, `scope` and who checks per-resource permissions; never let both gateway and backend assume "the other side did it."

## 4. `Authorization` Differs from `Proxy-Authorization`

These are two HTTP headers serving **two different authentication relationships**:

| Header | Authenticates to whom? | Associated error codes |
|---|---|---|
| **`Authorization`** | Origin server/protected resource; in OAuth usually carries Bearer access token to RS. | Usually **401** with `WWW-Authenticate`. |
| **`Proxy-Authorization`** | An **HTTP forward proxy** requiring Client authentication to use that proxy service. | Usually **407 Proxy Authentication Required** with `Proxy-Authenticate`. |
| **`WWW-Authenticate`** | Header **in response** from server describing authentication challenge for resource. | Paired with 401; can carry `Bearer`. |
| **`Proxy-Authenticate`** | Header **in response** from HTTP proxy describing challenge for connecting via proxy. | Paired with 407. |

Example of a resource server rejecting a token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example of a forward proxy requiring authentication **to use the proxy**:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
```

**Do not move the Client's OAuth access token into `Proxy-Authorization` just because the API sits behind a reverse proxy.** In most API Gateway systems, tokens are still presented via `Authorization`; whether the gateway needs separate credentials to call backends or the AS is a **separate server-to-server connection** matter.

A reverse proxy may act as an origin-facing gateway using a separate Client auth mechanism; that does not make `Proxy-Authorization` the standard field for API access tokens.

## 5. Which Headers Must Be Forwarded, Which Must Be Stripped?

Practical rules depend on models A/B/C, yet require a **controlled allowlist** rather than unconditionally forwarding every header.

| Header/header group | Pure proxy | Token-verifying gateway |
|---|---|---|
| **`Authorization: Bearer ...`** | Forward intact to the **right target RS** if model assigns RS verification. | May strip before calling backend if backend accepts only verified context; or forward if backend must also check tokens. |
| **`Proxy-Authorization`** | Do not use as origin Bearer token; do not forward as API credential. | Same; must distinguish forward proxy auth. |
| **`X-User-Id`, `X-Roles`, `X-Scopes`, `X-Client-Id`** | Treat as **untrusted Client data** unless other guarantees exist. | **Strip Client-sent versions**, then insert verified context only if protected by internal channel/contract. |
| **`X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded`** | Use only after identifying trusted proxy chain. | Do not use directly as OAuth proof; avoid spoofing and miscomputing URL/tenant. |
| **`Cookie`** | Forward only when API/app genuinely needs it and has cookie policy. | Do not treat cookies and Bearer tokens as one auth mechanism; define clear precedence/recipient. |
| **`Connection` and hop-by-hop fields** | Must follow HTTP rules for connection-specific fields. | Do not arbitrarily pass hop-by-hop headers to backend. |
| **`Traceparent` or request ID** | May forward after bounding/validation. | Useful for observability, without attaching tokens or sensitive identity info. |

**Note:** `Authorization` is generally a resource-facing authentication header, **not a hop-by-hop header** merely because a proxy exists. However, reverse proxies may be configured to **preserve, replace, or delete** headers when forwarding. Test the actual path; do not guess defaults from product names.

### Hop-by-Hop Header Rules

HTTP has connection-management fields like `Connection`, and fields listed in `Connection` must be processed per hop-by-hop rules. A gateway must follow this handling while **preventing Clients from abusing header variants to make intermediaries and backends interpret requests differently**.

With HTTP/2 or HTTP/3, do not forward raw HTTP/1.1 connection-specific headers to backends. Use proxies/frameworks that implement protocol translation properly instead of manually concatenating header strings.

## 6. Building Trust Boundaries for Internal Identity Headers

Suppose the gateway introspected a token and wants to pass context to the backend:

```http
GET /orders/42 HTTP/1.1
Host: orders.internal.example.test
X-Verified-Subject: employee-123
X-Verified-Scopes: orders:read
X-Verified-Client: orders-web
```

These are **only examples of internal headers**, **not an OAuth standard**. The backend may trust them only under **the right protective architecture**:

1. The gateway strips any externally sent Client identity headers before setting new ones.
2. The backend **cannot be called directly** by unauthenticated Clients, or requires authenticated connections to authorized gateways/services.
3. The gateway → backend path has required **TLS/mTLS and network/identity authorization**.
4. Context is bound to the request/route with anti-tampering protection, such as **signed context** or another trusted channel.
5. The backend continues checking **business permissions** on specific orders; `orders:read` does not automatically grant access to all orders.

### Header Spoofing Scenario

An attacker sends:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_ATTACKER_TOKEN
X-Verified-Subject: admin
X-Verified-Scopes: orders:export
```

If the backend trusts `X-Verified-Scopes` from the Client or the gateway fails to strip headers before forwarding, the attacker can **escalate privileges via fake headers**. Thus, **having the word "Verified" in a header name does not make the data trustworthy**.

When multiple proxies exist, know **which proxy is authorized to reset headers**, reject or sanitize headers at the outermost edge, bound trust paths, and prevent environments/tenants from reusing shared keys or auth contexts.

## 7. How Are Opaque Tokens Verified at a Proxy/Gateway?

If a gateway is delegated to verify Bearer access tokens, it normally sends the token to the AS introspection endpoint over HTTPS using **the gateway/RS's own credentials**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>G: GET /orders, Authorization: Bearer opaque-token
    G->>G: Chọn route và expected audience từ cấu hình
    G->>AS: POST /introspect (TLS + xác thực gateway)
    AS-->>G: active, scope, aud, exp, client_id...
    alt Token active và quyền hợp lệ
        G->>RS: Request + ngữ cảnh nội bộ đáng tin
        RS->>RS: Phân quyền trên đơn hàng cụ thể
        RS-->>G: Kết quả nghiệp vụ
        G-->>C: HTTP response
    else Token inactive hoặc sai aud/scope
        G-->>C: 401 / 403 phù hợp
    else AS lỗi và không có cache hợp lệ
        G-->>C: 503 hoặc lỗi phụ thuộc
    end
```

Illustrative introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-gateway-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_TOKEN_VALUE&token_type_hint=access_token
```

**`Authorization` in this request is the credential for the gateway to authenticate with the AS**, not the `Authorization: Bearer ...` header the Client sent to the Gateway. The two credentials serve **two different trust relationships** and must not be mixed or stored together insecurely.

The AS may respond:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**RFC 7662** requires `active` to be a Boolean field in a valid introspection response. `scope`, `aud`, `exp`, and `iss` are **optional at the protocol level**, yet may be **mandated by the AS–RS contract** to protect the API. Do not fill in default audience/scope values when data is missing.

### `active: true` Is Only a Necessary Condition

The Gateway/RS must check:

| Condition | Example |
|---|---|
| **Trusted AS/issuer** | Result comes from the right introspection endpoint and tenant domain accepted by the route. |
| **`active` Boolean `true`** | `"active": "true"` (string) is **not** a valid result. |
| **Route's audience** | `GET /orders` requires `aud` including `api://orders`; an `api://payments` token must be rejected. |
| **Operation's scope** | `GET /orders` requires `orders:read`; do not substring-match `orders:read-all`. |
| **Lifetime and state** | Check `exp`/`nbf` if present and per contract; do not use expired caches or known-revoked tokens. |
| **Sender binding if any** | Verify mTLS/DPoP when the token requires sender-constraining. |
| **Resource permissions** | Whether the subject is permitted to view `/orders/42` in the specific tenant. |

A bearer token may still be active yet **not intended for this route**. If the gateway only checks `active`, a token for a low-privilege API can be tried against a sensitive API (token substitution/confused deputy).

## 8. Header Forwarding Configuration: Examples and Limitations

In an NGINX-style proxy, an illustrative configuration can forward `Authorization` to a trusted backend:

```nginx
# Minh họa cho kiến trúc proxy thuần. Backend tự xác minh token.
location /orders/ {
    proxy_pass https://orders-backend.internal.example.test;
    proxy_ssl_server_name on;
    proxy_ssl_verify on; # Cần cấu hình CA tin cậy cho upstream.
    proxy_set_header Authorization $http_authorization;
    proxy_set_header Host orders-backend.internal.example.test;
}
```

**This snippet is not a complete production configuration.** It only explains **forwarding headers accurately** when the backend is a self-verifying RS. Before deployment, check upstream TLS certificates, egress/route allowlists, path rewrites, header sanitization, access logs, timeouts, `Host` contents, `X-Forwarded-*` headers, and backend token-checking policies.

**Do not apply `proxy_set_header Authorization $http_authorization` to every backend** if some services do not need the token; that accidentally sends Bearer tokens where they are unauthorized.

### If the Gateway Already Authenticated and the Backend Does Not Need the Bearer Token

Another architecture can **avoid forwarding raw Bearer tokens**:

```text
gateway_receive(request):
    bearer = parse_single_authorization_bearer(request)
    route = match_trusted_route(request)
    identity = validate_bearer_for_route(bearer, route)
    if identity invalid:
        deny()

    forwarded = copy_only_approved_request_fields(request)
    remove_external_identity_headers(forwarded)
    remove_external_authorization_header(forwarded)

    verified_context = sign_or_bind_to_authenticated_channel(
        identity, route, short_expiry
    )
    forward_to_authorized_backend(forwarded, verified_context)
```

Pseudocode only expresses the **security contract**. There must be guarantees that the backend accepts only context sent by a valid gateway and cannot be called directly. If the backend is responsible for verifying bearer tokens itself, **do not strip the Authorization header** and expect the backend to still verify the old token.

## 9. Handling Multiple Headers, Characters, and Parsing Discrepancies

Proxies and backends may use different HTTP libraries. The same malformed request can be interpreted differently by each side:

- Two `Authorization` headers containing two different tokens.
- `Authorization` headers merged into a comma-separated string.
- `Authorization` field containing control characters or newlines.
- Headers with unusual whitespace, schemes, escapes, or casing.
- Client simultaneously supplying a token in a header and `access_token` in query/body.
- HTTP/2 receiving one set of headers while the proxy translates to HTTP/1.1 producing a different representation.

**Principle:** accept only **one** properly structured Bearer credential, bound length reasonably, reject ambiguous representations, and have **one security decision point** apply consistent rules. Never concatenate headers so the gateway checks token A while the backend uses token B.

### Safe Bearer Extraction Pseudocode

```text
function extract_bearer(request):
    auth_fields = get_all_authorization_fields(request)
    if count(auth_fields) != 1:
        return INVALID

    value = auth_fields[0]
    if has_control_characters(value) or too_long(value):
        return INVALID
    if not matches_exact_HTTP_Bearer_credentials_grammar(value):
        return INVALID
    if request.also_supplies_access_token_via_query_or_form:
        return INVALID

    return exact_token_octets_from_header(value)
```

**Important:** reference RFC 6750/RFC 9110 grammar and use a well-tested HTTP library to parse. Avoid hand-rolling `startsWith("Bearer ")` and accepting arbitrary remainders, or using `split(",")` to pick the first token. HTTP schemes are case-insensitive; the token value check must preserve exact characters.

## 10. TLS Termination, HTTPS, and Headers Across Each Hop

Seeing `https://api.example.test` on the Client side does not prove the entire path is secure:

```text
Client -- HTTPS --> Edge / TLS terminator
Edge -- ??? --> API Gateway
Gateway -- ??? --> Backend Resource Server
Backend -- HTTPS --> Authorization Server (introspection)
```

Each `???` segment needs an explicit policy: is the network trusted, is encryption or mTLS mandatory, how are services identified, and who can read tokens.

### Connection Checks Needed

1. **Client → edge/gateway:** HTTPS, secure TLS configuration, never let Bearer tokens travel plaintext outside controlled zones.
2. **Edge → gateway → backend:** if raw tokens are forwarded, prefer TLS/mTLS protection and restrict service identities receiving tokens; never assume "internal = safe."
3. **Gateway/RS → AS:** introspection over HTTPS, verify certificates, exact configured endpoint, and RS's own credentials.
4. **Routing:** never forward Bearer tokens to hosts derived from Client input or untrusted redirects.
5. **Certificates and DNS:** check host/SNI, target domain, and egress policy; prevent leaking tokens to lookalike endpoints not belonging to the system.

### Reverse Proxies Can Alter Scheme/Host

Applications behind proxies might see only internal HTTP connections and generate wrong redirect URLs, or trust caller-spoofed `X-Forwarded-Proto: https`. Trust `Forwarded`/`X-Forwarded-*` only from **authorized proxies** with a configured trusted-proxy list.

Never use self-asserted headers like `X-Forwarded-Host` to determine audience, issuer, tenant, or introspection URLs. Those values must come from **protected configuration and contracts**.

### Redirects to Other Origins

Bearer tokens must not be sent across redirects to **untrusted origins**. Some HTTP clients strip `Authorization` when redirects change origins, yet applications must not assume every library or reverse proxy behaves safely across all redirect chains.

When a server receiving a Bearer token returns a redirect, audit redirect policies, target hostnames, egress, and how HTTP clients forward headers. Avoid putting tokens in query strings to "preserve login" across redirects.

## 11. CORS, Cookies, and Browsers in Front of the Gateway

An SPA calling a cross-origin API with `Authorization: Bearer` usually causes the browser to send a **CORS preflight** asking whether the server permits sending the `Authorization` header.

Example preflight:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

The gateway must handle CORS properly **for permitted origins/methods/headers**. Normal preflights **do not send the real request's Bearer token**. If middleware requires a Bearer token on every `OPTIONS` request without a preflight branch, browsers may block requests before reaching the API.

### CORS Is Not Authentication or Authorization

- `Access-Control-Allow-Origin` determines whether a browser lets code from an origin read responses; it **does not prove a token is valid**.
- Do not rely on `Origin` or `Referer` to replace introspection and permission checks.
- Do not arbitrarily reflect every origin when the API permits sensitive credentials; CORS policies must fit the application.
- CORS applies only to browser behavior; APIs can be called from scripts, mobile apps, or backends unhindered by CORS.

### SPAs Using Bearer Tokens Differ from BFFs Using Cookies

| Architecture | Credential presented from browser | What must be protected |
|---|---|---|
| **SPA calling API directly** | Usually `Authorization: Bearer` in fetch requests. | Minimize token leaks via XSS, storage, logs, and cross-origin forwarding. |
| **Backend for Frontend (BFF)** | Usually session cookie to BFF; BFF holds access token on backend and calls RS. | Proper `HttpOnly`/`Secure`/`SameSite` cookies, CSRF, BFF sessions, server-side Bearer token protection. |

Do not mix session cookies and Bearer tokens on the same endpoint without clearly defining **which mechanism takes precedence**. If using auto-sent cookies, analyze CSRF; if using Bearer tokens in JavaScript, focus heavily on XSS and token storage.

## 12. Logs, Tracing, Caches, and Token Leak Paths

Bearer tokens can leak not only on network hops, but also through **observability and caching systems**.

### Common Places Holding Tokens

| Source | Risk example | Mitigation |
|---|---|---|
| **Proxy access/error logs** | Logging `$http_authorization` or dumping all request headers. | Redact `Authorization`, `Proxy-Authorization`, cookies, and tokens. |
| **Distributed tracing** | Span attributes containing raw headers, request contents, or introspection bodies. | Log only error codes/trace IDs; never log credentials. |
| **Analytics/APM** | Auto-capturing headers or request samples. | Configure sensitive-data denylists/allowlists; verify in practice. |
| **CDN/reverse proxy cache** | Private response for user A served to user B. | Never publicly cache personal data; cache policies verified by auth/identity. |
| **Error responses/debug** | Echoing header values or tokens in responses. | Return generic error codes and request IDs, never expose tokens. |
| **Redirects/URLs/query strings** | Tokens in URLs entering browser history, referrers, or access logs. | Never transmit bearer tokens in URLs. |

For sensitive data responses, a straightforward choice is `Cache-Control: private, no-store` per policy or an equivalent safe caching rule. Shared caches for requests carrying `Authorization` must obey **HTTP caching rules (RFC 9111)**; never ignore that responses are bound to identity and permissions.

### Content Caching Differs from Introspection Caching

These two cache types are frequently confused:

1. **Introspection result cache:** stores token `active` status, scope, audience, and lifetime. Must be permitted by the AS, have finite TTL, never exceed `exp`, and respect revocation latency requirements.
2. **API HTTP response cache:** stores business data returned to users. Must prevent cross-user/tenant/Client leakage and obey HTTP cache headers; response cache lifetimes cannot replace permission verification.

A token may be `active: true` in cache yet already revoked at the AS. Without an invalidation mechanism, the RS/gateway may not know during the TTL window. **There is no way to guarantee instant revocation while caching**; choose TTL/invalidation matching risk.

### Protecting Cache Keys/Token Metadata

Avoid using raw bearer tokens as cache keys visible in logs/metrics. An **appropriately designed HMAC or digest** with AS, tenant, and gateway/RS context can be used, while still protecting introspection metadata and never sharing cache across trust boundaries.

## 13. Error Handling and `WWW-Authenticate` Through Proxies

Proxies/gateways are often where Clients receive final status codes. Preserve **accurate error semantics**:

| Situation | Who determines | Typically appropriate response |
|---|---|---|
| Client omits Bearer token, malformed header. | Gateway or backend RS. | **401 Unauthorized** with `WWW-Authenticate: Bearer` challenge when appropriate. |
| Token `active: false`, expired, or rejected. | RS/gateway from introspection. | **401**; optionally `error="invalid_token"`. |
| Active token, right audience, missing scope. | RS/gateway per route policy. | **403 Forbidden**; optionally `error="insufficient_scope"`. |
| Active token, subject lacks permission on order. | Backend applying business permissions. | **403** or policy-appropriate code. |
| AS introspection returns HTTP 401 due to wrong gateway credential. | AS rejects **gateway**, not Client's token. | Gateway **grants no access**, reports dependency/ops error; do not equate with `invalid_token`. |
| AS timeout/5xx, no valid cache. | Gateway/RS cannot verify token. | **Fail closed**; optionally **503 Service Unavailable**. |
| Dedicated HTTP proxy requires auth to traverse it. | Forward proxy. | **407 Proxy Authentication Required** with `Proxy-Authenticate`. |

Example of insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
Cache-Control: no-store
```

If the backend RS returns `WWW-Authenticate` to the Client, the gateway must **forward or map the header accurately**. Never replace `insufficient_scope` with `invalid_token`, as that causes Clients to refresh/re-login pointlessly. At the same time, avoid disclosing overly detailed internal info such as tenant, user ID, revocation reason, or AS secret names.

### Do Not Mechanically Turn a 401 from the AS into an API 401

For example, the RS introspects with wrong RS credentials: the AS returns HTTP 401. If the gateway copies that raw HTTP 401 to the Client with the introspection endpoint's `WWW-Authenticate: Basic`, the Client may mistakenly think it must supply Basic credentials to the API. **This is an authentication-layering error.**

The RS/gateway should log the AS failure (without logging secrets) and return an appropriate dependency error to the Client. **AS authentication is the RS ↔ AS relationship; Bearer authentication is the Client ↔ RS relationship**.

## 14. Sender-Constrained Tokens and Path Changes Through Proxies

With pure Bearer tokens, possession usually suffices to present the token; to reduce replay risk, systems can use **sender-constrained access tokens**.

### mTLS-Bound Access Tokens

Tokens can be bound to client certificates per **RFC 8705**. The RS must verify that the Client presenting the token **holds the matching key/certificate**. If TLS terminates at the gateway, the backend may not see the original certificate directly.

Therefore, **one cannot simply forward an `X-Client-Cert` header set by any caller** and treat it as proof. The gateway must verify mTLS and pass context over a trusted internal channel, or the backend must verify it directly per defined architecture.

### DPoP

Per **RFC 9449**, a Client can present a **DPoP proof** for a request alongside an access token bound to the DPoP key. The proof binds to the **HTTP method, target URI, timestamp**, and anti-replay checks.

Proxy path rewrites, scheme/host changes, or TLS termination can create **mismatches between the URI the Client signed and the URI the backend sees**. The architecture must specify which component verifies DPoP, how to obtain the trusted canonical public URI, and anti-replay handling, never altering `htu`/`htm` to make checks pass artificially.

**Conclusion:** verifying opaque tokens via introspection only answers status/metadata; it **does not automatically verify sender proof**. When tokens require mTLS/DPoP, proxies make explicitly designing the sender-binding verification point even more critical.

## 15. Header Testing Checklist Through Proxies

For `GET /orders/42` requiring audience `api://orders` and scope `orders:read`, verify:

| Case | Expected result |
|---|---|
| Client sends one valid `Authorization: Bearer ...`, pure proxy forwards to backend. | RS receives **exact token**, introspects, and checks permissions normally. |
| Proxy accidentally strips `Authorization` before self-verifying backend. | RS rejects 401; configuration error detected. |
| Client sends two different `Authorization` headers. | Reject ambiguous request, do not pick a token arbitrarily. |
| Client uses `Proxy-Authorization: Bearer ...` instead of `Authorization`. | Not treated as standard RS credential. |
| Client injects `X-Verified-Scopes: orders:export`. | Gateway strips/ignores; backend does not escalate privileges. |
| Active token with `aud=["api://payments"]`, route `/orders`. | Reject wrong audience, do not forward to orders-api. |
| Active token missing `orders:read` scope. | Reject 403 per policy. |
| Expired token or AS returns `active: false`. | Reject 401, do not use expired stale cache. |
| AS introspection 401 due to wrong gateway credential. | Gateway grants no access, logs ops error, never sends AS Basic challenge to Client as API challenge. |
| AS timeout, introspection cache past TTL. | Fail closed, optionally 503. |
| Proxy has edge TLS yet backend receives bearer over untrusted plaintext network. | Fails channel protection requirement; fix TLS/mTLS architecture. |
| Proxy forwards token to another upstream via redirect or misrouting. | Disallowed; blocked by egress/route allowlist. |
| CDN attempts to cache private user response and serve another user. | No data leak; obeys authorization-aware cache policy. |
| SPA sends CORS preflight `OPTIONS` before `Authorization` request. | Returns preflight per valid allowlist, does not require Bearer token on preflight; real request still checks permissions. |
| Gateway verifies token yet backend has direct path. | Backend rejects direct traffic or self-verifies; gateway cannot be bypassed. |
| mTLS-bound token yet proxy forwards Client-asserted `X-Client-Cert`. | Reject fake proof; requires mTLS/trusted context. |
| DPoP proof bound to public URL while proxy rewrites internal URL. | Verify per designed canonical/trust mechanism, never skip `htu` check. |

### Scenario A — Request to Backend Gets 401 Despite Client Having Token

**Symptom:** Client sends `Authorization: Bearer opa_...` to gateway, gateway returns 401 from backend. **Investigation:** was the header stripped at ingress or proxy? Did the backend receive a valid single `Authorization` header? Is it introspecting the right issuer/tenant with permission to call the AS? **Never fix this by disabling authentication middleware on the backend.**

### Scenario B — API Privilege Escalation via Internal Headers

**Symptom:** backend trusts `X-User-Id=admin` if request comes through gateway. Attacker calls externally with that same header. **Root cause:** proxy failed to strip spoofed headers or backend lacks trust boundaries. **Fix:** strip headers at edge, establish authenticated gateway→backend channel, block bypasses, and check business permissions.

### Scenario C — Token Leaked in Access Logs

**Symptom:** querying logs reveals raw `Authorization` headers. **Consequence:** anyone with log read permissions can obtain unexpired bearer tokens. **Fix:** stop logging credentials, restrict log access, investigate leak scope, revoke tokens if needed, and check all systems storing copies (APM, CDN, error capture, traces).

### Scenario D — 401 from AS Mistakenly Forwarded to Client

**Symptom:** Client receives `WWW-Authenticate: Basic realm="introspection"` from API Gateway. **Root cause:** gateway copied AS response when introspection credentials were rejected. **Fix:** separate **gateway ↔ AS** errors from **Client ↔ RS** errors; never leak internal system challenges to Clients.

## 16. Summary

- **`Authorization: Bearer <token>` is the standard method specified by RFC 6750** for Clients to present access tokens to RSs. It differs from `Proxy-Authorization`, which authenticates to a forward proxy.
- **A proxy is not automatically a Resource Server.** Explicitly choose whether the backend verifies tokens, the gateway verifies tokens, or both, and control forwarding or stripping of headers.
- With **opaque tokens**, the verifying party typically uses **RFC 7662 introspection** to check `active`, audience, scope, lifetime, and revocation status; never guess permissions from the token string.
- **Internal identity headers are trustworthy only with protective boundaries.** Strip Client-asserted headers, block direct backend calls, protect the gateway→service channel, and check object-level permissions.
- **Never forward Bearer tokens to backends that do not need them**, and never record sensitive headers in logs, tracing, URLs, or unsafe shared caches.
- **Accurate HTTP semantics:** 401/Bearer challenge for invalid tokens, 403/`insufficient_scope` for missing permissions; RS-to-AS auth errors are not Client Bearer errors.
- **CORS, TLS termination, redirects, and protocol translation** can all affect how headers traverse proxies; test every hop in practice.
- **Sender-constrained access tokens** require dedicated mTLS/DPoP verification, especially when proxies terminate TLS or rewrite URLs.
- **Fail closed and bounded cache TTL:** never allow tokens when introspection is untrusted, never cache past token expiry, and never violate `no-store`.

### Standard Documents

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9110 — HTTP Semantics (Authentication and field semantics)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
