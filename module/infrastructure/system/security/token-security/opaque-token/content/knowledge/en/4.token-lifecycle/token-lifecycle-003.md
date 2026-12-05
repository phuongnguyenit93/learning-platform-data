# Token Usage

> **Chapter:** Token Lifecycle  
> **Lesson:** Token Usage  
> **Goal:** Understand how clients use access tokens to call APIs, how Resource Servers verify an opaque token, and how to safely handle when a token expires, is revoked, or the introspection system fails.

## 1. Where does "token usage" sit in the OAuth 2.0 lifecycle?

After the Authorization Server (AS) issues an access token, the client uses the token to request access to a resource at the Resource Server (RS). At this stage, what matters most is not how the client obtained the token, but **whether each request using the token is authenticated and authorized accurately**.

The lifecycle can be pictured as follows:

```mermaid
flowchart LR
    A[Client nhận access token] --> B[Client lưu giữ an toàn]
    B --> C[Client gửi token đến API]
    C --> D[RS kiểm tra hiệu lực và quyền]
    D -->|Được phép| E[RS xử lý request]
    D -->|Không được phép| F[RS từ chối request]
    E --> G{Còn cần gọi API?}
    G -->|Có, token còn hợp lệ| C
    G -->|Hết hạn hoặc bị thu hồi| H[Cấp token mới nếu được phép]
    H --> B
```

Three actors to distinguish:

| Actor | Responsibility when the token is used |
| --- | --- |
| **Client** | Keeps the token secret, sends the token over a secure channel to the right API, reacts appropriately when receiving authentication errors. |
| **Authorization Server** | Manages token validity, lifetime, grants, revocation state, and provides introspection to authorized RSs. |
| **Resource Server** | Validates the token, confirms the right audience/scope, verifies permissions on specific resources, processes or rejects the request. |

In a system using **opaque access tokens**, the token value is typically just a secret string that does not self-describe permissions, e.g., `Xw9kL...8Qa`. The Resource Server cannot deduce the user, scope, or expiry by reading this string. It needs information from a trusted source, typically **OAuth 2.0 Token Introspection** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html).

Distinguish three common token types:

- **Access token:** presented by the client to the RS to call APIs; this is the subject of this lesson.
- **Refresh token:** sent by the client to the **AS's token endpoint** to request a new access token when authorized; must not be sent to a business API like `/orders`.
- **ID token (OpenID Connect):** contains information about the user authentication event intended for the client; does not automatically replace an access token when calling an OAuth Resource Server.

**Opaque** describes that consuming parties should not interpret the contents of the access token. **Bearer** describes the presentation mechanism: whoever possesses a bearer token can attempt to use it, so it must be protected like a secret. An opaque access token is often also a **bearer token**, though the two concepts belong to different dimensions.

## 2. Flow of using an opaque access token

Suppose the application `storefront-web` has received a valid access token to read orders. The API receiving the token is `https://api.example.com/orders`, and the system's AS is `https://auth.example.com`.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant S as Token state store

    Note over C: Đã có access token từ AS
    C->>R: GET /orders/123 + Authorization: Bearer <token>
    R->>A: POST /introspect (RS tự xác thực)
    A->>S: Tra cứu trạng thái access token
    S-->>A: Active, audience, scopes, expiry
    A-->>R: active=true + metadata được phép
    R->>R: Kiểm tra issuer, audience, expiry, scope
    R->>R: Kiểm tra người dùng có quyền với đơn 123
    alt Mọi điều kiện thỏa
        R-->>C: 200 OK + dữ liệu đơn hàng
    else Token không hợp lệ
        R-->>C: 401 Unauthorized
    else Thiếu quyền
        R-->>C: 403 Forbidden hoặc chính sách che giấu tài nguyên
    end
```

The point to remember is that **introspection verifies token status; authorization for specific operations is still decided by the RS**. For instance, `active: true` with scope `orders:read` does not mean the client can read all orders. The RS must also verify that the subject has permission to view order `123`.

In this model, the AS can change token state after issuance: expired, revoked, or grant disabled per policy. The next introspection call can reflect that change, unless data is cached or there is synchronization lag.

## 3. Client sending access tokens properly

### 3.1. Use the Authorization header

For HTTP bearer tokens, the common and recommended sending method is:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Illustrative example with `curl`, where `ACCESS_TOKEN` has been safely placed into the environment:

```bash
curl --request GET "https://api.example.com/orders/123" \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json"
```

The header takes the form `Authorization: Bearer <token>`: there is a space after `Bearer`, do not put the token in the `username` part, and do not append the token to the URL. An access token is a **credential**, not descriptive data that the client can arbitrarily modify.

Some incorrect usages:

```http
# KHÔNG dùng: token dễ lọt vào lịch sử, log và công cụ quan sát URL
GET /orders/123?access_token=abc123 HTTP/1.1

# KHÔNG dùng: token của Orders API để gọi Payments API
GET /payments/123 HTTP/1.1
Authorization: Bearer <orders-only-access-token>
```

[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) describes several methods for sending bearer tokens, including header, form body, and query string under certain conditions. In new applications, **prefer the `Authorization` header**; avoid query strings because of exposure risks in logs, browser history, and intermediaries. Do not use multiple bearer token transmission methods in the same request.

### 3.2. Only send the token to the intended Resource Server

Clients should not broadcast the same bearer token to every API. An access token may be intended only for a specific audience, for example:

```text
audience = https://api.example.com/orders
scope    = orders:read
```

With this token, the client should call the Orders API for the granted operations; the Payments API must reject it even if the token is still active. If an application needs to call multiple APIs, it may need access tokens with different audiences or an authorization mechanism designed and approved by the AS.

Expressing the target resource when requesting a token can use **resource indicators** per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html) when supported by the AS. At usage time, the RS must verify for itself that the token was issued for its API.

### 3.3. Keep tokens in storage appropriate for the client type

| Client type | Protection principle |
| --- | --- |
| Backend server | Keep tokens in controlled memory or a secret store; only services that need to call APIs may use them. |
| Web app with backend | Can use a Backend for Frontend (BFF) architecture to keep access tokens on the backend and use a protected browser session. |
| Single-page application | Limit exposing tokens to untrusted JavaScript code; consider in-memory storage and a design appropriate for OAuth in browser apps. |
| Mobile application | Use OS-provided secret storage mechanisms when token persistence is needed; do not hard-code tokens into the app or logs. |

There is no single storage mechanism that is safe for every client type. For instance, moving access tokens into cookies also requires handling `Secure`, `HttpOnly`, `SameSite`, CSRF, and the boundary between backend and browser. Do not assume "putting it in a cookie" automatically solves all risks.

If the client receives `401 invalid_token` because the token expired, it can request a new access token via a grant/refresh flow **if still authorized**; it must not extend `exp` itself, fabricate a new token string, or send a refresh token to a resource endpoint.

## 4. How does the Resource Server use introspection?

Upon receiving an opaque token, the RS needs to verify the information from a trusted AS. With RFC 7662, the RS sends an HTTP POST to the introspection endpoint:

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

This is a **workflow representation sample**, not a request containing real credentials. The endpoint name may vary by AS. `token` is a required parameter; `token_type_hint` is only an optional hint, not proof of token type. An RS must be **authenticated and authorized** by the AS to use introspection; depending on the system, client authentication, mTLS, or another appropriate protection mechanism may be used. Communication must use HTTPS with valid certificate verification.

Example response for an active token:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893495600
}
```

The timestamps are illustrative only; `iat` and `exp` represent Unix time seconds. `scope` is a space-separated string. Under RFC 7662, **only `active` is required**; other fields are optional depending on implementation. If the RS requires `aud`, `iss`, and `exp` to make a decision, the contract must be configured so the AS always returns those fields; if a required field is missing, reject.

Example response when the token is not considered active by the AS:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**HTTP 200 from introspection only indicates that the lookup request was processed**, not that the token is valid. The AS may also return `active: false` if the RS is not allowed to know the token's status. Do not infer from `active: false` that the token definitely expired, was revoked, or does not exist; systems should avoid revealing the reason to the client side.

### 4.1. Conditions the RS must check

The RS must verify all conditions applicable to its API, not stop at `active: true`:

1. **Trusted source:** introspection comes from the configured AS; the response is retrieved over a secure channel under service-to-service authentication policy.
2. **Validity:** `active === true`; the token has not expired, has reached its valid-from time, and does not violate mandatory constraints.
3. **Audience:** `aud` contains the exact identifier of the Orders API. Tokens meant for other APIs must not be accepted here.
4. **Scope:** operation `GET /orders/123` requires `orders:read`; `POST /orders` may require `orders:write`. Perform exact matching on scope strings, do not use prefix matching.
5. **Token type/issuer/binding:** verify these fields if required by policy/contract; verify key/certificate proof-of-possession when using DPoP or mTLS-bound tokens.
6. **Business permissions:** verify user, tenant, ownership, ACL, or object-specific policy. Scope does not replace these checks.

For example, a token allows `orders:read` but lacks `orders:write`. If the client sends `POST /orders`, the request is rejected even though introspection returns `active: true`.

### 4.2. Distinguish `sub` from subject permissions

If the AS uses **client credentials**, an access token may represent an application without an end user. Do not assume a user `sub` is always present. APIs need to build policies based on the grant type and appropriate principal information.

If a token has `sub: customer-42` but order `123` belongs to `customer-99`, the RS must block access. Do not use `sub` or `client_id` in isolation to bypass ownership checks.

## 5. Authorization example at the Orders API

The JavaScript pseudocode below illustrates decision-making in an order-reading endpoint. The functions `introspectAccessToken` and `loadOrder` are assumed to be implemented in infrastructure layers. This is an **illustrative logic sample**, which needs to be integrated with a real framework, RS authentication, and business policies.

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

async function authorizeReadOrder(accessToken, orderId) {
  if (!accessToken) {
    return { status: 401, error: "missing_access_token" };
  }

  let info;
  try {
    // POST introspection qua HTTPS, auth RS, timeout hữu hạn;
    // throw nếu timeout, HTTP lỗi hoặc phản hồi không đáng tin.
    info = await introspectAccessToken(accessToken);
  } catch {
    return { status: 503, error: "authorization_service_unavailable" };
  }

  if (info.active !== true) {
    return { status: 401, error: "invalid_token" };
  }

  const now = Math.floor(Date.now() / 1000);
  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];

  // Hợp đồng hệ thống này bắt buộc có iss, aud, exp.
  if (
    info.iss !== EXPECTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isFinite(info.exp) ||
    info.exp <= now
  ) {
    return { status: 401, error: "invalid_token" };
  }

  const scopes = new Set(
    String(info.scope ?? "").split(" ").filter(Boolean)
  );
  if (!scopes.has("orders:read")) {
    return { status: 403, error: "insufficient_scope" };
  }

  // Ứng dụng phải giải quyết quyền theo mô hình user/client/tenant.
  const order = await loadOrder(orderId);
  if (!order || order.customerId !== info.sub) {
    // 404 có thể phù hợp để không tiết lộ sự tồn tại của đơn hàng.
    return { status: 404, error: "not_found" };
  }

  return { status: 200, order };
}
```

This sample code assumes the access token has been safely extracted from the `Authorization: Bearer ...` header in a middleware layer. A real implementation must validate header formatting, verify binding proofs when using DPoP/mTLS, limit token and response sizes, and check ownership per tenant policy. Do not rely on this example verbatim to implement a production authorization middleware.

In particular, database errors when calling `loadOrder` need to be handled as infrastructure errors in the calling layer; they must not turn into "allowed". If an API uses multiple principal types (users and services), authorization branches must be designed explicitly rather than comparing `order.customerId` in every case.

## 6. Expiration, revocation, and repeated token use

An access token can be presented multiple times within its validity window. Every time the RS receives the token, it must satisfy current policy; **a previously successful request must not be treated as a blanket permit for all subsequent requests**.

Illustrative example:

```text
10:00:00  AS cấp opaque access token, exp=10:30
10:02:00  Client gọi Orders API -> introspection active=true
10:08:00  Client gọi lần nữa -> RS phải kiểm token/được phép dùng cache hợp lệ
10:12:00  Người dùng đăng xuất; AS thu hồi token theo chính sách
10:12:01  Client tiếp tục gọi API -> phải bị từ chối khi RS nhận trạng thái mới
10:30:00  Token hết hạn tuyệt đối -> không thể tiếp tục sử dụng
```

Common situations that stop token usage:

- **Expiration (`exp`):** after the expiration timestamp, the token is no longer accepted. If an AS provides `exp` metadata and the RS uses caching, the RS must still check the current time.
- **Token revocation:** the AS can mark a token or grant inactive. Once introspection updates, the RS must reject the token.
- **Permission changes:** the AS can change state or metadata returned via introspection; the RS must still verify permissions at access time on the specific object.
- **Wrong audience/scope:** the token may still be active, yet not permitted for the current endpoint.
- **Mismatched binding:** if the token is bound to a sender's key or certificate, the RS must reject when corresponding proof of possession is missing.

### 6.1. Is reusing a token until expiration safe?

Seeing the same access token across multiple requests **is not necessarily wrong**. Bearer access tokens are normally reused within their validity window. However, an attacker who obtains a bearer token can also replay it. That is why HTTPS, controlled token storage, restricted scope/audience, appropriate lifetimes, and considering **sender-constrained access tokens** in high-risk systems are necessary.

If using DPoP (RFC 9449) or mTLS-bound tokens (RFC 8705), the RS must verify the sender-bound proof on every request per the corresponding standard. Calling introspection alone and seeing `active: true` is not enough to ensure the token is not being used by an unauthorized presenter.

### 6.2. Refresh tokens must not be used to "try calling an API"

When an access token expires, if the client was issued a refresh token, it sends the refresh token to the **AS token endpoint** to request a new access token. Refresh tokens must be handled under their own security requirements (including rotation or sender constraints per policy). Do not send a refresh token in `Authorization: Bearer` when calling the Orders API.

Clients should not automatically retry infinitely upon every `401`. If there is a valid refresh flow, it should usually only attempt a controlled refresh and then retry the request under a safe policy. For state-changing commands such as payments, consider an **idempotency key** or checking outcomes before retrying to avoid duplicate transactions, even if the client did not receive the initial response.

## 7. Caching introspection during the usage phase

Calling the AS on every request helps the RS observe fresher state, but increases round trips and dependency on the AS. Therefore, many systems cache introspection responses.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant X as Introspection Cache
    participant A as Authorization Server

    C->>R: Request A + opaque token
    R->>X: Tra cứu token/issuer/RS
    X-->>R: Cache miss
    R->>A: Introspect
    A-->>R: active=true, exp, scope, aud
    R->>X: Lưu tối đa TTL được phép
    R-->>C: Kết quả request A
    C->>R: Request B + cùng token
    R->>X: Tra cứu cache
    X-->>R: Cache hit còn hợp lệ
    R->>R: Kiểm lại exp, scope, audience và quyền
    R-->>C: Kết quả request B
```

**Important rule:** caching **token metadata** does not mean caching the decision of "which orders the user may read." Object-level permissions can change and must be evaluated independently under current policy.

An illustrative TTL formula when `exp` is present:

```text
remaining = exp - now - safety_margin
cache_ttl = max(0, min(configured_max_ttl, remaining))
```

All times use the same unit of seconds. The RS must not use cached information past the token's expiration time. If the AS does not provide `exp`, caching behavior must be governed by an explicit contract; for APIs that strictly require knowing token expiration, the RS should reject responses missing `exp`.

**Revocation lag example:**

```text
11:00:00  RS nhận active=true, cache 20 giây
11:00:04  AS thu hồi token
11:00:05  RS có thể vẫn dùng cache active=true
11:00:20  Cache hết hạn, RS introspect mới -> active=false
```

Hence, the statement "opaque tokens revoke instantaneously" is only true if verification and state-distribution mechanisms guarantee it. If the product requires revocation within at most 5 seconds, a 20-second cache without invalidation does not meet that requirement.

### 7.1. Keying and protecting the cache

- Do not use raw tokens as metric labels, log data, or cache keys visible in dashboards. An HMAC of the token can be used as the lookup identifier; protect the HMAC key.
- With multiple issuers, audiences, or different introspection permissions, the cache key should distinguish the appropriate AS/RS context to avoid mixing up responses.
- Only cache introspection responses that have been authenticated and validly parsed; do not cache HTTP `5xx` as `active: true`.
- If caching `active: false`, consider a very short TTL and abuse-prevention impact. Do not treat network errors as `active: false` in the sense that the token is definitely wrong.
- When a revocation-event push mechanism exists, invalidate the cache per a reliable design; test both delayed and dropped event cases.
- Monitor cache hit rate, introspection load, p95/p99 latency, timeout count, and effective revocation propagation time, without collecting secret token contents.

## 8. How to respond to token usage errors

The Resource Server needs to distinguish **invalid token**, **valid token but insufficient permissions**, and **unable to verify due to infrastructure failure**.

| Scenario | HTTP from API (suggested) | Explanation |
| --- | --- | --- |
| No access token at an endpoint requiring authentication | `401 Unauthorized` | Prompts for valid credentials; no need to disclose sensitive details. |
| Token rejected: `active: false`, expired, wrong issuer/audience per policy | `401 Unauthorized` | Usually uses Bearer `invalid_token`. |
| Token active, right audience, but missing scope | `403 Forbidden` | Per RFC 6750, Bearer `insufficient_scope` may be used. |
| Token valid but no permission on the object | `403` or `404` per policy | `404` may be chosen to avoid disclosing resource existence. |
| RS cannot authenticate to introspection, AS timeout/`5xx`, error response | Usually `503 Service Unavailable` | Upstream failure does not prove the user's token is invalid. |
| API rate-limited | `429 Too Many Requests` if API policy applies | Separate throttling errors from token errors. |

Missing-token error sample:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Invalid-token sample:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Insufficient-scope sample:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

These examples follow RFC 6750 bearer token conventions. The RS should avoid returning overly detailed explanations such as "this token was just revoked by admin X at time Y", which could leak session or account information.

### 8.1. HTTP 401 from introspection differs from HTTP 401 from the API

Two cases that must be handled differently:

- AS returns **`200 {"active": false}`**: the introspection call succeeded and the token is inactive; the RS has grounds to reject the client request with `401`.
- AS returns **`401` to the RS itself calling introspection**: usually an authentication/authorization error of the RS against the endpoint. This is a service-to-service configuration or permission incident, not evidence that the client's token is bad. The RS needs to fail closed, safely log an internal error, and typically return a temporary error such as `503` to the client.

Similarly, network errors, timeouts, invalid TLS, unparseable JSON, or data missing required fields cannot be turned into "allow". The RS needs clear policies for each case.

## 9. Incident handling and availability during token usage

Opaque tokens help the AS manage state centrally, but requiring the RS to call introspection introduces a runtime dependency. A single AS or token store without redundancy can leave many APIs unable to verify tokens.

Measures to consider:

1. **Finite timeouts:** introspection must not hang requests indefinitely; the time budget for calling the AS must fit within the API's SLA.
2. **Bounded retries:** only retry transient errors within the time budget, using backoff/jitter; avoid many RSs retrying aggressively and overloading the AS further.
3. **Connection pooling and rate limiting:** manage connection counts and introspection traffic.
4. **Redundant AS/token store:** evaluate revocation state replication lag and failover behavior.
5. **Circuit breaker:** reduce requests to a failing AS, paired with a rejection policy or using previously accepted cache results that are still valid.
6. **Observability:** measure errors, latency, and actual effective revocation time on each RS.
7. **Fail closed:** when verification evidence is lacking, do not switch to allowing access. For sensitive endpoints, prioritize the correctness and safety of access decisions.

Using cache when the AS fails is only reasonable within defined TTL, expiry, and risk boundaries; it should not be "stale forever". That a request was allowed yesterday is not a reason to accept it today when the verification system has lost connectivity.

### Gateways and downstream services

If an API Gateway performs introspection and forwards identity/scopes to backends, internal services must trust the **source** sending metadata. The gateway needs to strip or overwrite identity headers sent directly by external clients, such as `X-User-Id` or `X-Scopes`. The gateway-to-backend channel must be protected, and backends must still enforce business authorization.

When a request traverses multiple services, do not blindly forward the bearer token to all downstream services. Each token has its own audience and intended purpose; complex systems may need token exchange or an explicitly designed internal delegation mechanism.

## 10. Practical scenario: Orders and Payments

Suppose an e-commerce platform has:

```text
Authorization Server: https://auth.example.com
Orders API:           https://api.example.com/orders
Payments API:         https://api.example.com/payments
Client:               storefront-web
```

The AS issues an opaque bearer access token with metadata:

```json
{
  "active": true,
  "sub": "customer-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600
}
```

The following requests are evaluated individually:

| Request | Expected outcome | Reason |
| --- | --- | --- |
| `GET /orders/123`, order belongs to `customer-42` | Allowed if token is active and unexpired | Matching audience, scope, and owner. |
| `GET /orders/456`, order belongs to `customer-99` | Rejected | Wrong ownership even though token is active. |
| `POST /orders` | `403 insufficient_scope` | Token lacks `orders:write`. |
| `GET /payments/123` using the same token | Rejected | Token is not intended for Payments API. |
| `GET /orders/123` after AS revoked the token | `401 invalid_token` once RS gets fresh state | No longer `active: true`; cache may affect latency. |
| `GET /orders/123` when AS times out and no valid cache exists | Usually `503` | RS lacks sufficient evidence to verify the token. |

This table illustrates three points: **token validity**, **permission to use the token at the API**, and **object-level permissions** are three distinct verification layers. Skipping any layer can create a vulnerability.

### 10.1. Recommended integration tests

Scenarios to test when implementing the opaque token usage layer:

- Active token satisfying all conditions: valid request succeeds as expected.
- Non-existent, expired, or revoked token: RS returns the appropriate authentication error.
- Token intended for Payments API sent to Orders API: RS rejects.
- Insufficient scope, e.g., `orders:read` used for a write operation: RS returns the appropriate permission error.
- Client has the scope but accesses another tenant's object: RS rejects.
- AS introspection returns HTTP 200 with `active: false`: RS does not treat HTTP 200 as "allow".
- AS introspection returns `401`, `5xx`, timeout, or invalid response: RS fails closed and surfaces an appropriate operational error.
- AS revokes token while cache is still valid: measure actual lag against system requirements.
- Token expires while metadata is still cached: RS still rejects based on current time.
- API Gateway receives forged identity headers from outside: forged headers are neither trusted nor forwarded as-is.

## 11. Checklist for taking the token usage phase to production

### Client

- [ ] Only send access tokens over HTTPS to intended APIs, preferring `Authorization: Bearer`.
- [ ] Never place tokens in URLs, logs, telemetry, or source code.
- [ ] Have a storage strategy suited to the client type, protecting against XSS/CSRF where relevant.
- [ ] Handle `401`/refresh with bounded limits; do not send refresh tokens to resource APIs.
- [ ] Never decode opaque tokens yourself to decide permissions or expiry.

### Resource Server

- [ ] Hard-configure trusted introspection source, RS authentication, and TLS.
- [ ] Verify `active`, audience, scope, time, issuer, and contractual bindings.
- [ ] Check per-object permissions independently of token scope.
- [ ] Have timeouts, network error handling, retry storm prevention, and fail closed.
- [ ] Bound cache TTL by expiry; never use expired cache entries.
- [ ] Never trust identity headers sent by external clients through a gateway.
- [ ] Never log raw tokens; have monitoring and alerting for verification failures.

### Authorization Server

- [ ] Unpredictable tokens managed with explicit state/lifetimes.
- [ ] Introspection restricted to authorized RSs and does not leak information on inactive tokens.
- [ ] Return sufficient metadata for RSs to enforce the audience/scope/expiry contract.
- [ ] Have plans for revocation, state synchronization, redundant operation, and cache invalidation when needed.
- [ ] Test failure modes, token expiration, revocation behavior, and high load with integrated RSs.

## 12. Self-check questions

**Q1.** The AS returns HTTP 200, but the introspection body is `{"active": false}`. Can the RS let the request pass?

**Answer:** No. HTTP 200 only indicates introspection was processed; `active: false` means the token is not considered active.

**Q2.** A client has an `orders:read` token meant for the Orders API. Can it use the token to call the Payments API if both share the same issuer?

**Answer:** No. Having the same issuer does not substitute for audience. The Payments API requires a token intended for itself with the appropriate scope.

**Q3.** An access token is active, but the user is no longer the owner of the order. Which layer must block it?

**Answer:** The Resource Server, at the object/tenant authorization step; one cannot rely solely on introspection and scope.

**Q4.** A token is revoked at 15:00:05; the RS cached `active: true` at 15:00:00 for 30 seconds. Is the token guaranteed to be rejected at 15:00:06?

**Answer:** No. The cache may still be valid within its TTL, unless invalidation exists or policy requires a fresh check.

**Q5.** The RS calls introspection, but the AS times out. Should it return `401 invalid_token` or treat this as a verification error?

**Answer:** Treat this as a verification system error, not conclude the token is bad. Fail closed, typically returning a temporary error like `503` if there is no policy-valid cached entry.

**Q6.** When an access token expires, can the client send the refresh token directly to `GET /orders`?

**Answer:** No. Refresh tokens are used at the AS token endpoint to request a new access token via an authorized flow.

## 13. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, Authorization Server, Resource Server roles, and token lifecycle.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): presenting bearer tokens, security considerations, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, `active` field, endpoint access control, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation and impact on related grants.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): specifying target resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof of key possession when using tokens.

> **Takeaway:** Using opaque access tokens securely is a chain of decisions. The client protects and properly presents the token; the AS provides trusted state; the RS verifies validity, audience, scope, and business permissions on every request. Cache TTLs, revocation capability, and introspection failure handling must be designed in alignment with the system's security requirements.
