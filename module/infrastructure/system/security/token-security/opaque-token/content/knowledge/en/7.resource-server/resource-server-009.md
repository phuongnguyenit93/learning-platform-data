# Denying Access

> **Chapter:** Resource Server  
> **Lesson:** Denying Access  
> **Context:** OAuth 2.0 using opaque access tokens; the Resource Server (RS) checks token status via introspection at the Authorization Server (AS).  
> **Objective:** Distinguish authentication errors, insufficient permission errors, and infrastructure failures; select appropriate HTTP codes and `WWW-Authenticate` headers; implement safe, consistent, and operable access denial.

## 1. Why Is Denying Access Part of Security Design?

A Resource Server protects APIs such as `GET /orders/123` or `POST /payments/refunds`. Every request must go through at least two questions:

1. **Is the request authenticated with a valid access token for this RS?**
2. **Does the subject represented by the token have sufficient permissions to perform the action on the specific resource?**

If either answer is "no", the RS **must not perform the protected action**. If the RS **cannot verify** due to an introspection timeout, corrupted response, or dependency outage, it likewise lacks evidence to let the request proceed. Nevertheless, denial reasons must be distinguished so clients handle them properly, operations teams can investigate easily, and sensitive information is not disclosed.

For example, the same `GET /orders/123` request may be denied for different reasons:

| Reason | Specific example | Decision category |
| --- | --- | --- |
| Missing credential | No `Authorization` header | Unauthenticated |
| Invalid access token | Token does not exist, expired, or was revoked | Authentication failed |
| Token intended for another API | `aud` has only Payments API; request targets Orders API | Token not accepted at this RS |
| Token missing scope | Only has `orders:read`, yet request needs `orders:write` | Insufficient granted scope |
| No permission on resource | Token has right scope, yet order belongs to another tenant | Business authorization failed |
| Unable to verify token | AS does not respond to introspection; RS has no valid cache | Verification infrastructure failure |

The first two decisions are **authentication/token validation**, while the later ones relate to **authorization**. This distinction helps the RS use clear error codes: missing or bad credentials are usually `401`; valid tokens lacking sufficient scope or permissions are usually `403`; verification system errors are usually `503`. For sensitive resources, the RS may intentionally return `404` instead of `403` to avoid disclosing that a resource exists, if API policy chooses this approach.

## 2. Path of a Denial Decision

An opaque access token is typically an unpredictable secret string. The RS **does not decode it on its own** to learn the subject, scope, audience, or lifetime. It relies on a trustworthy state source, commonly **OAuth 2.0 Token Introspection** under [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html).

```mermaid
flowchart TD
    A[Request đến Resource Server] --> B{Bearer credential hợp lệ về cú pháp?}
    B -->|Không có| C[401 Unauthorized]
    B -->|Sai cú pháp/nhập nhằng| D[400 invalid_request]
    B -->|Có| E[Tra introspection hoặc cache hợp lệ]
    E --> F{Có kết quả trạng thái đáng tin?}
    F -->|Không: timeout/5xx/schema lỗi| G[503 hoặc lỗi nội bộ phù hợp; fail closed]
    F -->|Có| H{active chính xác là true?}
    H -->|Không| I[401 invalid_token]
    H -->|Có| J{Issuer/audience/hạn/binding đúng?}
    J -->|Không| I
    J -->|Có| K{Scope đủ?}
    K -->|Không| L[403 insufficient_scope]
    K -->|Có| M{Có quyền trên đối tượng?}
    M -->|Không| N[403 hoặc 404 theo chính sách]
    M -->|Có| O[Cho phép xử lý request]
```

The diagram uses common status codes rather than imposing a single choice for all application errors. For example, a system might return `500` for an unrecoverable local configuration error; security-related request syntax errors differ from authentication errors. The **non-negotiable principle** is never turning missing verification evidence into permission granted.

### Three Verification Layers to Separate

- **Layer 1 – Token is active:** `active: true` from a trusted AS, not past expiration per system contract, and not violating token bindings.
- **Layer 2 – Token is usable here:** matching issuer and audience; possessing scope or permission to use the endpoint per RS policy.
- **Layer 3 – Subject has permission on this resource:** checking owner, tenant, membership relationships, object state, and business security requirements.

`active: true` only resolves part of the first layer. Conversely, a user with database permissions cannot bypass presenting a valid access token either.

## 3. Distinguishing HTTP 400, 401, 403, 404, and 503

These codes communicate different situations. In OAuth Bearer Token Usage, [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) defines standard error values that may be placed in the `WWW-Authenticate` header.

| HTTP | When to use | Bearer error if appropriate | What should the Client do? |
| --- | --- | --- | --- |
| **400 Bad Request** | Request contains malformed bearer parameters, duplicate token delivery methods, or `invalid_request`-style errors | `invalid_request` | Fix request structure; do not resolve via blind refreshes |
| **401 Unauthorized** | Endpoint requires an access token but none was sent; or presented token is invalid | Missing token: usually omit `error`; bad token: `invalid_token` | Supply a valid token or perform refresh/login via valid flow |
| **403 Forbidden** | Token is valid yet lacks scope; or principal is not permitted to perform the operation | Missing scope: `insufficient_scope`; ACL errors may omit Bearer code | Do not auto-retry with the same token; acquire proper permissions |
| **404 Not Found** | Resource does not exist; or policy intentionally conceals forbidden resources | Usually no Bearer-specific error needed | Do not conclude with certainty whether the object exists |
| **503 Service Unavailable** | AS or introspection infrastructure is unavailable, lacking a trustworthy verification result | Do not use `invalid_token` if the token has not been verified | Retry in a controlled manner, honoring `Retry-After` when provided |

`401` is named "Unauthorized" in HTTP yet typically indicates **lacking valid authentication**; `403` indicates the server **understood the request yet refuses to authorize it**. For missing or invalid token requests, a Bearer-protected resource server typically sends `WWW-Authenticate: Bearer ...` per RFC 6750 conventions.

**Note:** When an API has multiple authentication mechanisms, infrastructure errors, special constraints, or resource-concealment policies, a more tailored status/header combination may be needed. Do not turn this table into a rule that "every non-200 error is `401`".

## 4. Missing Token or Malformed Token Submission

A client calls a protected API without sending credentials:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Accept: application/json
```

The response may be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

When **credentials are completely absent**, RFC 6750 recommends omitting the `error` code or extra error details from the challenge. Thus, `invalid_token` does not need to be returned if the client has not even presented a token.

If the client sends a malformed header or creates ambiguity in token extraction, handle it at the parsing layer:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer
```

This example lacks a token value; the RS can return `invalid_request` per API contract:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
```

Principles:

- Accept access tokens only from the configured method, preferring `Authorization: Bearer <token>`; never hunt for tokens in query strings or bodies when the API forbids them.
- If a request has multiple bearer transmission methods or conflicting `Authorization` headers, reject; **never pick one value and ignore the rest**.
- Cap header and token lengths before memory allocation/lookup. Return safe errors without echoing raw token contents.
- Never allow clients to self-assert `X-Authenticated-User`, `X-Scope`, or `X-Token-Active` to bypass token checking.
- Never treat opaque token characters as a JWT payload, and never infer permissions from token prefixes or length.
- Enforce HTTPS; clients should never put bearer tokens in URLs, logs, browser history, or telemetry.

Browser CORS preflight (`OPTIONS`) requests must be handled per trusted CORS policy, without treating a Bearer-less preflight as a token error for the subsequent business request. That does not mean any origin is allowed to call the API or receive permissions; CORS responses must stay within the allowed origins and methods list.

## 5. Introspection Returns `active: false`: Denying Inactive Tokens

In the opaque reference token model, the RS typically sends the token over HTTPS to the AS-configured introspection endpoint using the **RS's own credentials**, for example:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

The AS may respond:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Key point: **HTTP 200 at introspection is the status of the lookup request**, not proof that the access token is valid. The RS must verify whether the JSON `active` property is an actual boolean `true`.

If `active: false`, the RS typically denies the original request with:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

The AS may return `active: false` in many cases: token does not exist, expired, was revoked, or the RS is not authorized to know the token's status. **Do not expose detailed reasons to the client** solely from an `active: false` response. For example, a message like "user-42's token was just revoked by admin A at ..." is both unnecessary for the client and increases information-disclosure risk.

### When Introspection Returns `active: true`

Example metadata:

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
  "exp": 1893492900
}
```

Under RFC 7662, **`active` is the mandatory field; other metadata is optional per the standard**. An RS may establish a stricter contract requiring the AS to return `aud`, `iss`, `exp` for token checking. If the contract requires them yet the response omits those fields, **do not let it pass automatically**. Classify that case as a verification error or upstream configuration/integrity error as appropriate; never treat missing metadata as proof of valid permissions.

For the contract using the metadata specified in this lesson:

- `iss` must match the configured trusted issuer.
- `aud` must contain the current Resource Server's identifier.
- `exp` must be a valid Unix time integer in seconds greater than the current time; `nbf`, if present, must be evaluated.
- `scope` is split by whitespace and matched per exact scope.
- If the token is sender-constrained (mTLS, DPoP), the RS must additionally check key/certificate possession proof per the corresponding standard.

Issuer, audience, expiry, or sender-binding failures can be handled as **a token unacceptable at this RS**, usually returning `401 invalid_token`. This decision differs from a valid token missing scope, which is handled in the next step.

## 6. Valid Token but Missing Scope: `403 insufficient_scope`

Suppose `Orders API` requires:

```text
GET  /orders/123    => orders:read
POST /orders        => orders:write
DELETE /orders/123  => orders:delete
```

A client presents a token with `scope: "orders:read"` to call `POST /orders`. The token may be active, right issuer, right audience, and unexpired; **yet it lacks permission for the write action**.

Typical response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

In [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html), `insufficient_scope` is the Bearer error for requests lacking sufficient scope; the server **may** include a `scope` attribute indicating the required scope. Including the scope list in the response must weigh API sensitivity: for administrative operations or internal permission details, return less detailed messages.

Three common mistakes:

1. **Prefix matching:** `orders:read-all` does not automatically equal `orders:read`; two scopes relate only if policy defines them explicitly.
2. **Forgetting audience:** `orders:write` in a token intended for Payments API still must not be used to call Orders API.
3. **Treating scope as ownership:** `orders:read` does not mean every subject can view every order; the RS still checks owner/tenant/ACL.

Do not use `401 invalid_token` for an already-verified valid token **merely because it lacks scope**, as the client may misinterpret it and refresh a token that still lacks those permissions. The client needs to know a proper grant or scope is required rather than retrying endlessly with the same token.

## 7. Valid Token and Sufficient Scope but Lacking Resource Permission

**Object-level** authorization is where many severe vulnerabilities occur. Example:

```text
Token:
  active   = true
  sub      = customer-42
  scope    = orders:read
  audience = Orders API

Resource:
  order_id = 123
  owner_id = customer-99
```

Even though the token is valid and carries `orders:read`, subject `customer-42` is not automatically permitted to read `customer-99`'s order. At the RS, owner/tenant checks or ACL relationships must **deny**.

Two common response options:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

Or, if the product adopts a policy concealing resource existence:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

[RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) allows servers to intentionally use `404` instead of `403` to avoid disclosing the existence of forbidden resources. Crucially, **keep the policy consistent** across path checks, listings, details, logs, and dependency errors.

For example, if `GET /orders/123` returns 404 for an unowned resource yet `DELETE /orders/123` returns 403 with the owner's name, an attacker can still deduce the resource exists. A concealment policy cannot be applied to just a single endpoint.

### Multi-Tenant Model

For multi-tenant SaaS, checking `sub` or owner alone is insufficient. An operation may require:

```text
principal.tenant_id == resource.tenant_id
AND principal.permission includes required_action
AND resource.status allows operation
AND principal has object-level access
```

Some conditions can be placed directly in database queries to avoid misreading resources, such as querying by **both `order_id` and trusted `tenant_id`**. Never treat an arbitrary client-sent `tenant_id` as the source of truth, and never use `client_id` from introspection as proof of ownership unless the system explicitly defines that relationship.

## 8. When Introspection Is Unavailable: Safe Denial and Error Classification

A distinct situation from `active: false` is when the **RS fails to receive a trustworthy introspection result**:

- AS times out or is unreachable.
- AS returns HTTP `5xx`, TLS certificate error, or unparseable response.
- RS uses wrong credentials, causing the AS to return `401` to the **introspection call itself**.
- Response lacks mandatory fields under the token-checking contract.
- RS cache has exceeded TTL, or token exceeded `exp`, so stale data cannot be used.

In these cases, the RS **must not infer `active: true` from the token appearing well-formatted**. The baseline policy is *fail closed*: perform no protected action without sufficient evidence.

An appropriate response for a temporary upstream error:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{"type":"about:blank","title":"Service Unavailable","status":503}
```

`Retry-After` is an example when the server has a basis to suggest retry timing; if unknown, omit this header. Persistent RS misconfiguration errors may be surfaced as `500` per operational design; not every internal error has to be `503`.

### Why Not Return `401 invalid_token` for Introspection Errors?

If the AS returns `401` to the **RS** due to a wrong client secret, that is an issue in the RS–AS relationship. There is no evidence that the **user's access token** is invalid. If the RS returns `401 invalid_token` to the end client, the client may keep refreshing/re-logging in without ever fixing the outage.

Conversely, when the AS returns **HTTP `200` with `{"active": false}`**, that is a token status verification result, giving the RS grounds to return `401 invalid_token`.

| AS call result | Meaning | RS action |
| --- | --- | --- |
| `200 {"active": true, ...}` | Token active per AS; RS conditions still need checking | Continue verifying audience/scope/expiry/permissions |
| `200 {"active": false}` | Token inactive or status undisclosed by AS | Reject, typically `401 invalid_token` |
| `401` or `403` at introspection endpoint | **RS's** credentials/permissions have an issue | Deny end request, report internal error, do not attach `invalid_token` |
| `429`, `5xx`, timeout, TLS error | Infrastructure or rate limit | Bounded retries, circuit breaker, fail closed |
| `200` but invalid JSON/schema | Insufficient data to trust result | Deny and monitor integration errors |

If a specific contract permits using an **unexpired introspection cache** during AS errors, the RS may apply that policy for designated endpoints. An expired cache must never "revive" a token; for payment commands or privilege changes, fresh status on every request may be required by risk posture.

## 9. Introspection Caching and the Revocation Window

An opaque token can be revoked by the AS before `exp`, yet the RS may still hold the prior `active: true` response in cache. Therefore, even an RS adhering to the verification flow may **not yet see the revocation command** if the TTL is long.

```text
10:00:00  RS introspect access token A -> active=true.
          Cache A trong 30 giây.
10:00:05  AS thu hồi A.
10:00:10  RS dùng cache cũ -> A có thể vẫn được chấp nhận.
10:00:30  Cache hết hạn -> RS introspect lại -> active=false.
          Những request sau bị từ chối với invalid_token.
```

This is a **state-staleness window**, not a failure of the AS to revoke. To meet revocation targets, the RS must coordinate with the AS on TTL, invalidation, and token store consistency.

Example cache bound when `exp` is present:

```text
remaining = exp - now - safety_margin
cache_ttl = max(0, min(configured_max_ttl, remaining))
```

Both `exp` and `now` are in Unix time seconds. **Never cache `active: true` beyond `exp`**; even on a cache hit, the RS must check current expiration. For APIs requiring mandatory audience, issuer, or expiry, the AS must supply that metadata per contract; never guess missing fields.

When using caching:

- Keys must avoid exposing raw tokens; consider HMAC of the token, along with issuer and RS context if multiple callers query.
- Never cache `5xx`, timeouts, or parse errors as `active: true` results.
- If caching `active: false`, pick a short TTL and consider abuse resistance; configuration/issuance flow changes could make stale negative data inappropriate.
- When the AS emits revocation events, a **reliable invalidation** mechanism is needed; still maintain a finite TTL in case events arrive late or get lost.
- Cached data may include personal info (`sub`, `client_id`, scopes), so restrict access permissions, retention, and logging.

Do not equate **token verification caching** with **object authorization decision caching**. ACLs, owners, and tenants can change without the token changing; the authorization layer needs its own freshness policy.

## 10. Denying When Sender-Constrained Tokens Fail Conditions

Systems may use **sender-constrained access tokens** to reduce the risk of stolen tokens being replayed, for example:

- **mTLS-bound token:** token is bound to a client certificate per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html).
- **DPoP-bound token:** client presents proof of key possession per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html).

With this token type, the RS cannot check only `active: true`, scope, and audience. It also needs to verify that the current request actually comes from a party proving possession of the valid key/certificate.

Denial cases include:

- Missing DPoP proof when the endpoint mandates DPoP.
- Invalid DPoP proof signature or claims; `htu`/`htm` mismatching the request; proof replayed within the anti-replay window.
- Client's mTLS certificate does not match the access token's binding.
- Client tries presenting a bound token as an ordinary bearer token at an endpoint that does not support that mode.

Specific HTTP codes and `WWW-Authenticate` must follow the **configured authentication mechanism** and corresponding specification, rather than automatically reusing the exact Bearer challenge string for every DPoP/mTLS error. The invariant principle remains: **if token binding is not verified, grant no access**.

## 11. Designing Useful Denial Responses Without Exposing Secrets

A denial response typically serves two audiences: the **client** needing to know whether to get a new token, fix the request, or stop; and **operations** needing error categories to investigate. Avoid pushing sensitive internal AS/RS data into public responses.

Sample JSON body using [RFC 9457 Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html):

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"

{
  "type": "https://api.example.com/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this operation."
}
```

The `type` URL in the example is an illustrative address; if a system uses custom problem types, proper documentation is required. Error bodies do not have to include every field, yet public fields should remain stable so clients handle them consistently. For Bearer errors, **the `WWW-Authenticate` header remains the standards-based channel**; the JSON body merely supplements API info.

### What to Return and What Not to Return Externally

| Do return | Do not return |
| --- | --- |
| Proper HTTP code, stable error code | Raw tokens, refresh tokens, client secrets, session cookies |
| Message sufficient to fix the request | Full introspection response contents with sensitive `sub`, scopes, audiences |
| Secret-free correlation/request ID | SQL queries, stack traces, signing keys, table names, other tenants' data |
| Missing `scope` when genuinely helpful and non-sensitive | Details on "who revoked the token", another person's account/device |
| `Cache-Control: no-store` for sensitive responses | Token status cacheable publicly without control |

Avoid using the token contents themselves as a correlation ID. Generate random request IDs; if per-token analysis is needed, use internal identifiers or protected hashes/HMACs with proper retention processes.

### CORS, Caching, and Proxies

- Browsers can read responses via CORS only when the API allows the corresponding origin; CORS **does not replace authentication and authorization**.
- Gateways or proxies must preserve the semantics of `401`/`403` and permitted authentication headers; never turn every `403` into `401` causing infinite refresh loops.
- For sensitive data, error and success responses should carry proper caching policies; using `Cache-Control: no-store` is a straightforward safeguard for personalized responses.
- Minimize timing/metadata differences between "does not exist" and "no permission" when adopting a resource-concealment strategy.

## 12. Pseudocode: Denial Decision Engine of Orders API

The JavaScript example below focuses on **decision logic**. `introspectWithTimeout` and `fetchOrderForAuthorization` are assumed to authenticate/connect to trusted sources. This is illustrative code to understand the flow, not complete production middleware.

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

function reject(status, code, challenge) {
  return { allowed: false, status, code, challenge };
}

function parseBearerAuthorization(headerValues) {
  // Framework cần trả đủ các giá trị header Authorization.
  // Nhiều header hoặc nhiều phương pháp truyền token bị từ chối.
  if (!Array.isArray(headerValues) || headerValues.length === 0) {
    return { error: "missing" };
  }
  if (headerValues.length !== 1) return { error: "malformed" };

  const header = headerValues[0];
  if (typeof header !== "string" || header.length > 8192) {
    return { error: "malformed" };
  }

  // Bearer auth scheme không phân biệt hoa/thường.
  const match = /^Bearer +([A-Za-z0-9._~+\/-]+=*)$/i.exec(header);
  return match ? { token: match[1] } : { error: "malformed" };
}

async function decideReadOrder({ authorizationHeaders, orderId }) {
  const parsed = parseBearerAuthorization(authorizationHeaders);
  if (parsed.error === "missing") {
    return reject(401, "missing_token", 'Bearer realm="orders-api"');
  }
  if (parsed.error) {
    return reject(
      400, "invalid_request",
      'Bearer realm="orders-api", error="invalid_request"'
    );
  }

  let info;
  try {
    // Introspection qua HTTPS, RS có credential riêng, timeout hữu hạn.
    // Throw nếu network/TLS/HTTP upstream/schema có lỗi.
    info = await introspectWithTimeout(parsed.token);
  } catch {
    // Không thể xác minh khác với token đã được xác minh là inactive.
    return reject(503, "verification_unavailable");
  }

  if (info.active !== true) {
    return reject(
      401, "invalid_token",
      'Bearer realm="orders-api", error="invalid_token"'
    );
  }

  const now = Math.floor(Date.now() / 1000);
  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];
  const validContext =
    info.iss === EXPECTED_ISSUER &&
    audiences.includes(ORDERS_AUDIENCE) &&
    Number.isSafeInteger(info.exp) &&
    info.exp > now &&
    (info.nbf == null ||
      (Number.isSafeInteger(info.nbf) && info.nbf <= now));

  if (!validContext) {
    return reject(
      401, "invalid_token",
      'Bearer realm="orders-api", error="invalid_token"'
    );
  }

  // Đúng theo RFC 7662: scope là chuỗi phân cách bằng dấu cách.
  if (typeof info.scope !== "string") {
    return reject(503, "invalid_introspection_contract");
  }
  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return reject(
      403, "insufficient_scope",
      'Bearer realm="orders-api", error="insufficient_scope"'
    );
  }

  let order;
  try {
    // Truy vấn bao gồm tenant/ACL phù hợp với mô hình nghiệp vụ.
    order = await fetchOrderForAuthorization(orderId);
  } catch {
    return reject(503, "resource_lookup_unavailable");
  }

  if (!order || order.customerId !== info.sub) {
    // Chính sách API này chọn 404 để che giấu đơn hàng không có quyền xem.
    return reject(404, "not_found");
  }

  return { allowed: true, principal: info.sub, order };
}
```

**Limitations and real deployment requirements:**

- The snippet receives tokens already extracted by the framework from **headers**, assuming middleware rejected other transmission methods (query/body) and duplicate headers merged by proxies. If the framework exposes only a merged header string, detect ambiguity at the HTTP/gateway layer.
- `introspectWithTimeout` must authenticate the AS, cap response size, validate schema, and distinguish `active: false` from infrastructure failures. Fields like `aud`, `iss`, `exp` are mandatory **per this example's contract**, even though RFC 7662 defines them as optional.
- Missing `scope` may be defined by a system as a zero-scope token or an introspection contract violation. The example picks **contract error** to avoid ambiguous handling; specific APIs must specify this clearly.
- The illustrative function handles only customer principals. Client credentials, internal services, and complex tenants require dedicated authorization branches; do not apply this owner comparison to every token type.
- If using mTLS/DPoP, check proof before allowing. Middleware must also enforce rate limiting, auditing, CORS, response protection, and error paths.
- For write requests with financial impact, apply business-layer idempotency/concurrency controls; authentication errors must never let a denied request execute partially.

## 13. API Gateway and Multiple Resource Servers: Where to Deny?

A system may place introspection at an **API Gateway**, sidecar, or shared middleware. Multiple layers then participate in decisions:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant R as Orders Resource Server
    participant DB as Orders Data
    C->>G: GET /orders/123 + Bearer token
    G->>AS: Introspect bằng credential tin cậy
    AS-->>G: active=true + aud + scope + sub
    G->>G: Kiểm token và quyền truy cập tuyến
    alt Token hoặc scope không được phép
        G-->>C: 401 hoặc 403
    else Token hợp lệ cho tuyến
        G->>R: Chuyển principal được bảo vệ
        R->>DB: Kiểm owner/tenant của đơn
        alt Không có quyền với đơn
            R-->>G: 404 hoặc 403 theo chính sách
            G-->>C: Phản hồi từ chối
        else Có quyền
            R-->>G: Dữ liệu đơn
            G-->>C: 200 OK
        end
    end
```

Here, the gateway **must not trust** `X-User-Id`, `X-Scope`, `X-Principal` headers sent by the client. It must strip/overwrite these headers while using an authenticated internal connection so the backend accepts principal info only from a trusted gateway.

Design points:

- **Consistent policies:** Gateway checks tokens, yet the RS still checks owner/tenant and business rules.
- **No bypass via secondary routes:** The backend must not be exposed directly to the Internet if it relies solely on gateway verification; require internal networking or mTLS/trusted workload identity.
- **Consistent errors:** Gateway must not turn introspection timeouts into `401 invalid_token`; the RS must not return `200` and stuff `"error": "forbidden"` in the body.
- **Right audience per RS:** A token intended only for Orders API must not be used by the gateway to call Payments API; calling downstream services requires proper authorization/token exchange design.
- **Correlated logs:** Gateway and RS should use a correlation request ID, without putting raw bearer tokens in traces.

## 14. Practical Scenarios Requiring Decisions

Suppose a system has:

```text
Authorization Server: https://auth.example.com
Orders API audience: https://api.example.com/orders
Payments API audience: https://api.example.com/payments
Scope GET /orders/{id}: orders:read
Scope POST /orders:    orders:write
```

The following table assumes a client calls Orders API, the RS is configured to require `iss`, `aud`, `exp` in introspection, and applies a `404` policy for orders not belonging to the subject:

| Case | Expected result | Checkpoint |
| --- | --- | --- |
| No `Authorization` sent | `401`, Bearer challenge without needing error | Missing credential |
| `Authorization: Bearer` header with no token | `400 invalid_request` per example contract | Malformed syntax |
| Access token revoked by AS | `401 invalid_token` | `active: false` |
| Token still active yet `exp` has passed | `401 invalid_token` | Lifetime |
| Token has Payments API audience | `401 invalid_token` | Token not meant for Orders API |
| Token has Orders audience, only `orders:read`, calling `POST /orders` | `403 insufficient_scope` | Missing scope |
| Token has `orders:read`, reading someone else's order | `404` per concealment policy | Missing resource permission |
| AS returns HTTP 200, body `{"active": false}` | `401 invalid_token` | Do not confuse HTTP 200 with `active` |
| AS returns HTTP 401 because RS used wrong credential | `503` or appropriate infra error | Do not blame client token erroneously |
| AS timeout, cache absent or expired | `503`, fail closed | Missing verification evidence |
| AS timeout, `active: true` cache still within TTL and token not past `exp` | Per endpoint cache policy | Use only still-valid data |
| Active token, right scope, sufficient owner permission | Process request | Passed all three layers |
| Client sends Bearer token via query string against policy | Reject, typically `400 invalid_request` | Do not fall back to insecure transport |

The codes above are **expected outcomes of the illustrative API contract**; not every system must choose the exact same `404`, `503`, or syntax-error handling policies. What matters is that a given cause produces stable behavior compatible with relevant standards.

## 15. Auditing, Logging, and Observing Denial Decisions

A secure API still needs sufficient operational data to answer "why did the denial rate rise?". Do not solve this by printing bearer tokens or full introspection responses to logs.

**Illustrative** audit event sample:

```json
{
  "event": "resource_access_denied",
  "request_id": "req-8e2a",
  "resource_server": "orders-api",
  "operation": "orders.read",
  "result_http_status": 403,
  "reason_code": "insufficient_scope",
  "issuer_id": "auth-primary",
  "principal_ref": "internal-principal-reference",
  "timestamp": "2030-01-01T10:00:00Z"
}
```

Log the principal only once verified and permitted by security policy; if the token is invalid, never guess or log identity from the raw token. Never log `access_token`, `refresh_token`, `Authorization` headers, session cookies, or sensitive body contents.

Indicators to track:

- `401` rates due to missing token, inactive token, or invalid issuer/audience/time.
- `403` rates due to missing scope or ACL; `404` protecting resources per policy.
- Introspection `active: false` rate, upstream `401`/`429`/`5xx` errors, timeouts, and p95/p99 latency.
- Cache hit ratio, remaining TTL, invalidation failures, and actual revocation lag enforced at the RS.
- Signs of token probing, `resource_id` scanning, repeated malformed headers, or abnormal spikes in authentication errors.
- Discrepancies between gateway and backend when two verification/authorization layers exist.

A spike in `403` may stem from legitimate policy changes, scope-mapping bugs, or attacks; check recent releases/configurations before concluding. The goal of auditing is understanding causes **without turning logs into a secondary credential store**.

## 16. Testing to Ensure the RS Truly Denies

Beyond testing success paths, the integration suite must include meaningful denial paths:

| Test case | What to confirm |
| --- | --- |
| Request without Bearer header | `401`, proper challenge, no business execution |
| Malformed Bearer header, multiple credentials, or token in wrong channel | Reject before introspection or per policy; do not pick ambiguous token |
| AS returns `active: false` | `401 invalid_token`; no revocation reason leaked |
| AS returns `active: true` yet lacks required `aud`/`exp` | Reject per contract, do not accept by default |
| Token with wrong audience or issuer | Protected business logic is not called |
| Token has `scope=orders:read-all`, endpoint needs `orders:read` | Do not treat similar string as sufficient if policy has not defined it |
| Missing scope yet active token | `403 insufficient_scope`, with/without `scope` per policy |
| Sufficient scope yet wrong tenant/owner | `403` or `404` consistently across related endpoints |
| AS introspection returns `401`, `5xx`, or times out | Fail closed; distinguish from `active: false`, no infinite refreshes |
| Token expires while cache still exists | Token denied according to current time |
| Token revoked within cache window | Measure revocation enforcement lag against defined target |
| DPoP/mTLS token missing proof or wrong certificate | Denied even if introspection returns `active: true` |
| Client sends fake `X-User-Id` to gateway | Header stripped/overwritten; backend does not trust client |
| Two tenants use the same local `order_id` | Queries and authorization always bind trusted tenant |
| Permission changes between token check and data access | Transaction/permission check at proper time, no granting access on stale facts |

For write requests with financial impact, confirm **no side effects occur** before authentication/authorization completes. Place token-checking middleware ahead of business handlers, and use appropriate transactions/idempotency to prevent inconsistent state from retries or network errors.

## 17. Pre-Operations Checklist

### Protocol and Token Layer

- [ ] Accept Bearer tokens from the configured channel only; reject requests with multiple ambiguous credentials.
- [ ] Use introspection over HTTPS, with RS authentication, timeouts, and response size limits.
- [ ] Distinguish `active: false` from HTTP/TLS/timeout/schema errors at the introspection endpoint.
- [ ] Verify `iss`, `aud`, `exp`, `nbf`, and sender constraints per deployment contract.
- [ ] Do not accept tokens based solely on well-formed strings or an earlier request succeeding.

### Authorization and Response Layer

- [ ] Map scopes to endpoints/operations clearly with exact matching.
- [ ] Check owner, tenant, ACL, and resource state independently from scope.
- [ ] `401` for missing/bad token; `403` for insufficient scope/permission; `404` when hiding resources; `503` when unable to verify.
- [ ] Use `WWW-Authenticate: Bearer` per RFC 6750; do not disclose secrets in challenges/bodies.
- [ ] Never allow denied requests to trigger side effects.
- [ ] Gateway/backend must not trust client-sent identity headers.

### Operations Layer

- [ ] Introspection cache has bounded TTL not exceeding expiry; never fail open on expired cache.
- [ ] Token revocation and permission changes have measured enforcement times and appropriate SLAs.
- [ ] Rate limits, audits, correlation IDs, and metrics categorized by denial reason are in place.
- [ ] Never log bearer tokens, refresh tokens, session cookies, or unnecessary sensitive metadata.
- [ ] Test AS disconnect states, introspection credential errors, multi-region, stale cache, and cross-tenant authorization.

## 18. Knowledge Self-Check

**Question 1.** The RS calls AS introspection and gets `HTTP 200` with body `{"active": false}`. What should the RS return?

**Answer:** Usually `401 Unauthorized` with Bearer `invalid_token`. HTTP 200 only means the introspection request was processed successfully, while the token is inactive.

**Question 2.** The AS returns `HTTP 401` to the RS because the introspection credential expired. Should `401 invalid_token` be returned to the client?

**Answer:** No. That is an authentication error between RS and AS. The RS must refuse to execute the request yet report an appropriate infrastructure/configuration error, usually `503`, instead of claiming the client token is bad.

**Question 3.** Token is active, right audience, and unexpired, yet lacks `orders:write` for `POST /orders`. Which status is appropriate?

**Answer:** `403 Forbidden`, with `insufficient_scope` per RFC 6750 when the API uses Bearer. Resending the same token will not create extra permissions.

**Question 4.** Token has sufficient scope `orders:read`, yet `GET /orders/123` accesses another tenant's order. Why can't `200` be returned?

**Answer:** Scope is only the permission range granted to the token; the RS still must check resource permissions. The RS returns `403`, or `404` if policy wants to hide the order's existence.

**Question 5.** Token is revoked right at 10:00:05, yet the RS cached `active: true` until 10:00:30. Is it guaranteed that at 10:00:06 the RS will return `401`?

**Answer:** No. Without invalidation and while the cache remains valid, the RS might not observe the revocation yet. Caching must be designed within maximum revocation bounds.

**Question 6.** If introspection times out and the RS has no valid cache, can the token be temporarily accepted so the API stays uninterrupted?

**Answer:** No. Fail closed: permit no action without verification evidence. Return an appropriate temporary error so the client applies bounded retries.

**Question 7.** When the RS returns `404` to conceal an order, what must be kept consistent?

**Answer:** List/detail/write endpoints, timing, and error bodies should not inadvertently reveal the order's existence or owner. Internal logs can retain safe denial reasons without exposing them to the client.

**Question 8.** A DPoP-bound token is introspected and returns `active: true`. The client provides no valid DPoP proof. Can the RS let it pass?

**Answer:** No. Sender-constrained tokens must satisfy both status conditions and proof of key possession on the current request.

## 19. Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS/RS/client roles, access tokens, grants, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): presenting tokens, `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` field, metadata, inactive token responses, and introspection security requirements.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation and impact on grants.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): identifying the target Resource Server/audience.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): semantics of `400`, `401`, `403`, `404`, `503`, and authentication headers.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): extensible HTTP error response format.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): binding access tokens to the sender.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth 2.0 security recommendations.

> **Key Takeaways:** The Resource Server must deny requests when a token is invalid, not intended for the RS, lacks scope, lacks resource permissions, or cannot be verified safely. **`401`, `403`, `404`, `400`, and `503` communicate different categories of causes.** Handling denial branches properly protects data, helps clients recover legitimately, and keeps the system operating consistently without disclosing secrets.
