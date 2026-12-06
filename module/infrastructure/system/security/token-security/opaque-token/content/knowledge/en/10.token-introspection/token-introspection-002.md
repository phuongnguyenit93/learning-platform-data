# RFC 7662

> **Chapter:** Token introspection  
> **Lesson:** RFC 7662  
> **Context:** OAuth 2.0 using opaque access tokens; the Resource Server needs to know whether a token is still valid, which API it was issued for, and what permissions it carries.  
> **Goal:** Read and implement the introspection protocol according to the standard, distinguish token status from HTTP status, design trust boundaries, and safely handle revocation, caching, and network errors.

## 1. What problem does RFC 7662 solve?

In OAuth 2.0, the **Authorization Server (AS)** issues access tokens to clients and the **Resource Server (RS)** uses tokens to verify access rights. An access token can be a JWT carrying signed claims, or an **opaque reference token** containing only a hard-to-guess secret handle. With an opaque token, the RS cannot read the token string itself to know `scope`, `aud`, subject, or expiration time.

[RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html) defines a mechanism for an authorized party, typically an RS, to **send a token to the AS and receive status/metadata that can be used to make decisions**.

```text
Client giữ: access_token = "random-opaque-handle"

Resource Server cần biết:
  - Token này đang hoạt động hay không?
  - Ai/cái gì được đại diện?
  - Token dành cho chính API này không?
  - Có scope để thực hiện thao tác không?
  - Đã hết hạn hay bị thu hồi chưa?

Authorization Server:
  - Xác thực và phân quyền caller của introspection.
  - Tra cứu trạng thái theo token.
  - Trả active cùng metadata được phép tiết lộ.
```

RFC 7662 standardizes the **lookup interface**; it does not mandate that the AS store a SQL record for each token, nor does it require the access token to be opaque. **JWTs can also be introspected** if the AS and RS choose stateful verification. A common difference is that JWTs can be signature-verified locally, whereas opaque reference tokens usually require introspection or a trusted lookup mechanism.

A foundational point: **introspection provides token verification facts; it does not make the final authorization decision for every API**. The RS must enforce audience, scope, sender-binding checks, and business permissions on the requested resource.

## 2. Roles and trust boundaries

| Component | Function in introspection | Secrets and responsibilities |
| --- | --- | --- |
| **OAuth Client** | Receives access token and presents it when calling the API | Keeps the token safe; does not read opaque tokens itself or self-assert permissions |
| **Resource Server** | Receives token, calls introspection, evaluates result | Authenticates to the AS with its own credential; checks audience, scope, endpoint policy |
| **Authorization Server** | Issues/revokes tokens, protects introspection endpoint | Authenticates and authorizes callers, decides `active`, returns minimal metadata |
| **Token/Grant Store** | Provides token state and grant permissions to the AS | Stores expiry, revoked, grant, client, subject, audience, and scope by design |
| **Gateway/sidecar** (if any) | Can perform introspection on behalf of the backend API | Does not trust identity headers sent by the client; protects traffic to the backend |

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token State Store

    C->>RS: GET /orders/123 + Bearer <opaque-token>
    RS->>AS: POST /introspect + token (RS đã được xác thực)
    AS->>S: Kiểm tra token, expiry và thu hồi
    S-->>AS: Trạng thái và metadata
    AS-->>RS: JSON active, scope, aud, exp, ...
    RS->>RS: Kiểm hiệu lực, audience và scope
    RS->>RS: Kiểm owner/tenant của đơn hàng 123
    RS-->>C: 200, 401, 403 hoặc 404 theo kết quả
```

**Two different HTTP requests** appear here:

1. The Client sends an access token to the RS to **access a resource**.
2. The RS sends that same token value to the AS over a protected internal channel to **inspect the token**.

The credential the RS uses to authenticate to the introspection endpoint **is different from the client's access token being inspected**. When the AS returns an authentication error to the RS, it must be handled differently from the AS evaluating the access token as `active: false`.

## 3. Introspection request per RFC 7662

RFC 7662 uses **HTTP POST** to the AS's introspection endpoint. The endpoint URL is configured/published by the system through a trusted mechanism and must not be taken arbitrarily from the token or client input.

The body is sent as `application/x-www-form-urlencoded` with the main parameters:

| Parameter | Required? | Meaning |
| --- | --- | --- |
| `token` | **Yes** | The exact token value that the RS needs to inspect |
| `token_type_hint` | No | A hint about the token type for efficient AS lookup, e.g., `access_token` or `refresh_token`; not proof the token belongs to that type |

Minimal HTTP example (all data and domains are illustrative):

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

`Authorization: Basic` in this request only illustrates one RS authentication method; the AS may use another method per contract and security policy, such as mTLS. Do not confuse it with `Authorization: Bearer <opaque-access-token>` on the **client → RS** request.

Practical `curl` example, assuming environment variables have been created and securely protected:

```bash
curl --request POST "https://auth.example.com/oauth/introspect" \
  --user "${INTROSPECTION_CLIENT_ID}:${INTROSPECTION_CLIENT_SECRET}" \
  --header "Accept: application/json" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=${ACCESS_TOKEN}" \
  --data-urlencode "token_type_hint=access_token"
```

The example command lets you understand the wire format; in production, RS credentials should be issued/managed by a suitable secret system or workload identity. Avoid putting tokens or secrets into shell history, logs, error reports, and process arguments readable by other components. Enable TLS certificate verification, set finite timeouts, and bound response size.

### Is the token_type_hint a security check?

**No.** The AS must rely on the actual token, supported token types, and state it manages. `token_type_hint` can help choose a preferred lookup store, but must not allow a token to turn itself into an access token by declaring `token_type_hint=access_token`.

A system with separate stores for different token types still needs to check the actual type before returning metadata. Avoid using `token_type_hint` to bypass audience, expiry, revocation, or introspection query permission checks.

## 4. Successful response: `active: true` and metadata

For an active token when the caller is allowed to receive information, the AS responds with JSON. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:list",
  "client_id": "storefront-web",
  "username": "customer42",
  "token_type": "Bearer",
  "exp": 1893495600,
  "iat": 1893492000,
  "nbf": 1893492000,
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "jti": "internal-token-id-862"
}
```

`Cache-Control: no-store` is an illustrative protective choice of the system above; RFC 7662 does not require every system to forbid caching introspection. If the AS/RS allows caching, a dedicated policy must be implemented as presented below.

### Standard fields to understand

| Field | Type and meaning | Points to watch |
| --- | --- | --- |
| **`active`** | **Boolean, required**. The AS determines whether the token is active. | Only accept boolean `true`; do not coerce from string `"true"` or number `1`. |
| `scope` | String of scopes separated by **spaces**. | Do not assume the response is a JSON array; check each whole scope. |
| `client_id` | OAuth client that was issued the token. | Not synonymous with end user or Resource Server. |
| `username` | Human-readable user identifier. | Do not use as an immutable identifier or authorization key without a contract. |
| `token_type` | Token type in OAuth semantics, e.g., `Bearer`. | The RS must process according to supported token types; do not guess from string structure. |
| `exp` | Expiration time, Unix time in seconds. | Check current time is before `exp`; cap cache TTL by `exp`. |
| `iat` | Time the token was issued, Unix time in seconds. | Useful for audit/policy; does not replace `exp`. |
| `nbf` | Time the token becomes valid, Unix time in seconds. | If returned, check the token is not used before `nbf`. |
| `sub` | Subject represented by the token, identifier determined by the issuer. | May not be an end user (e.g., application grants); design principals clearly. |
| **`aud`** | Target audience/service, can be a string or list of strings. | The RS must confirm the token is intended for **itself**. |
| `iss` | Issuer that issued the token. | Only trust configured issuers; do not accept self-declared issuers from clients. |
| `jti` | Token identifier in JWT ID semantics when provided by the AS. | Do not take `jti` as a bearer token or access permission. |

**Only `active` is a required field per RFC 7662**. Other fields in the table are optional under the standard; the AS may provide fewer, or add extension fields with private namespaces/contracts. For example, the AS may omit `username` for the RS for data minimization reasons.

This leads to an important design requirement: **the RS and AS must agree on a metadata contract**. If the Orders API requires issuer, audience, scope, and expiry for authorization, do not assume `active: true` will always be accompanied by those fields just from reading RFC examples.

## 5. Inactive token response: `active: false`

A token value may:

- Not exist in the store or have no verification recognized by the AS.
- Have expired according to `exp`.
- Have been individually revoked or invalidated via grant/session/policy.
- Not yet have reached its effective time, if the AS determines it is not yet active.
- Fall outside the scope that the introspection caller is permitted to know.

In this case, the AS can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Per RFC 7662, a response for an inactive token **should not contain additional metadata about the token**. That helps avoid revealing whether the token ever existed, which user it belonged to, or why it was revoked. The AS can intentionally return `active: false` when it does not want to provide token information to the caller.

**Both status layers must be read:** HTTP `200` means the introspection request was processed validly; `"active": false` means **the token is not considered active**. The Resource Server typically returns `401 Unauthorized` with Bearer `invalid_token` for the corresponding API request.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

The RS should not publicly report "token does not exist", "token was just revoked by administrator", or "that account is locked" merely because it saw `active: false`. It needs to respond per the API contract and record operational diagnostics securely.

### Does `active: true` guarantee usability at every API?

**No.** The AS may know a token exists and is still active, yet it was issued exclusively for the Payments API or only has read scope. The RS must continue checking:

- Issuer and audience matching its own API.
- Validity time, token type, and sender constraints if applicable.
- Scope for the endpoint.
- Business permissions such as owner, tenant, ACL, and resource state.

These steps must not be replaced by a single conditional `if (result.active) allow()`.

## 6. Distinguishing introspection endpoint errors from token status results

This is a point that easily causes production bugs. One must look at **which request** has the HTTP status:

| Response from AS to introspection call | Meaning | Safe handling at RS |
| --- | --- | --- |
| `200` + `{"active": true, ...}` | AS recognizes token as active; context needs checking | Continue verifying metadata and business permissions |
| `200` + `{"active": false}` | Token is inactive or status is not disclosed | Reject client request, usually `401 invalid_token` |
| `400` for missing `token` or malformed request | **RS sent an invalid introspection request** | Report integration error; do not automatically blame client token |
| `401`/`403` because introspection caller is not permitted | **RS** credential/permission has an issue | Fail closed, alert operations; do not blame client token |
| `429`, `5xx`, timeout, TLS certificate error | AS, network, or load policy encountered a failure | Do not infer token is active; bounded retry/circuit breaker |
| `200` but missing `active`, invalid JSON type, or non-contract data | No trustworthy verification response | Reject, investigate contract/deployment |

For infrastructure errors when no valid cache exists, the RS can return `503 Service Unavailable` to the client to distinguish **unable to verify** from **verified invalid token**. If an internal configuration error is the cause, `500` may be appropriate per API policy. What is forbidden is turning an upstream error into `active: true` or executing the protected operation.

**A `401` error from AS introspection differs from a `401` returned by the RS to the client.** One says the RS is not authenticated/authorized by the AS; the other says the client lacks a valid access token for the resource. Conflating the two cases can cause the client to refresh/re-login infinitely without fixing the RS's expired credential.

## 7. Implementing the Resource Server side correctly

A processing flow can be broken into the following steps:

1. **Extract credential** from the allowed channel, usually `Authorization: Bearer <token>`. Do not accept tokens from query strings when the API does not support it.
2. **Validate request** and enforce input length limits before contacting the AS.
3. **Check valid introspection cache** if present; otherwise, call the trusted endpoint using the RS's own credential.
4. **Distinguish valid responses from upstream errors**. Only use responses whose source is authenticated, properly parsed, and containing a boolean `active`.
5. **Reject if inactive**, while also checking issuer, audience, expiry, token type, and bindings per contract.
6. **Check scope** corresponding to the endpoint (e.g., `orders:read`).
7. **Check business permissions** by subject, tenant, and current resource.
8. **Allow request processing** only after all required conditions are satisfied.

```mermaid
flowchart TD
    A[RS nhận Bearer token] --> B{Token được truyền hợp lệ?}
    B -->|Không| C[401 hoặc 400 theo lỗi]
    B -->|Có| D[Cache hợp lệ hoặc gọi introspection]
    D --> E{Phản hồi xác minh đáng tin?}
    E -->|Không| F[Không xử lý request; 503 nếu lỗi hạ tầng]
    E -->|Có| G{active === true?}
    G -->|Không| H[401 invalid_token]
    G -->|Có| I{Issuer, aud, exp, binding hợp lệ?}
    I -->|Không| H
    I -->|Có| J{Scope đầy đủ?}
    J -->|Không| K[403 insufficient_scope]
    J -->|Có| L{Có quyền trên tài nguyên?}
    L -->|Không| M[403/404 theo chính sách]
    L -->|Có| N[Cho xử lý nghiệp vụ]
```

For a large system, a shared middleware layer can handle calling introspection, but the RS must still know the **audience** it accepts and the scope for a specific operation. If a gateway sends principal headers to the backend, it must strip same-named headers supplied by external clients and use an authenticated internal channel; the backend must not trust arbitrary headers from the Internet.

## 8. Safe introspection call pseudocode

The JavaScript snippet below **illustrates the structure of an RS → AS adapter**; it assumes `authConfig` and credentials are configured from a trusted source. In production, an HTTP library supporting timeouts, TLS verification, observability, and proper error handling is needed.

```javascript
// Chạy ở Resource Server, KHÔNG chạy trong trình duyệt.
// Các giá trị secret phải được cung cấp bởi secret manager / config.
async function introspectWithTimeout(accessToken, authConfig) {
  const body = new URLSearchParams({
    token: accessToken,
    token_type_hint: "access_token"
  });

  const credentials = Buffer.from(
    authConfig.clientId + ":" + authConfig.clientSecret,
    "utf8"
  ).toString("base64");

  const response = await fetch(authConfig.introspectionEndpoint, {
    method: "POST",
    headers: {
      "Authorization": "Basic " + credentials,
      "Content-Type": "application/x-www-form-urlencoded",
      "Accept": "application/json"
    },
    body: body.toString(),
    signal: AbortSignal.timeout(1500)
  });

  if (!response.ok) {
    // HTTP 401 của endpoint là lỗi auth giữa RS và AS;
    // không phải bằng chứng rằng token người dùng inactive.
    throw new Error("introspection_http_error_" + response.status);
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().includes("application/json")) {
    throw new Error("invalid_introspection_content_type");
  }

  const result = await response.json();
  if (
    result === null ||
    typeof result !== "object" ||
    Array.isArray(result) ||
    typeof result.active !== "boolean"
  ) {
    throw new Error("invalid_introspection_response");
  }

  return result;
}
```

**Notes on application:** `authConfig.introspectionEndpoint` must come from trusted configuration, not from a token or request header. Illustrative Basic authentication is not suitable for every AS authentication method; if using mTLS, private_key_jwt, or another mechanism, replace with the corresponding adapter. `AbortSignal.timeout` is an API available in modern Node.js environments; if the environment does not support it, replace with the timeout mechanism of the chosen HTTP client.

Do not log `accessToken`, the `token=...` body, the `Authorization` value sent to the AS, or secrets. A typical HTTP client may automatically log request bodies when debugging; enable redaction and restrict observed metadata.

### Feeding introspection results into permission decisions

```javascript
const ISSUER = "https://auth.example.com";
const ORDERS_AUD = "https://api.example.com/orders";

function validateReadOrderToken(info, nowUnixSeconds) {
  if (info.active !== true) {
    return { ok: false, status: 401, error: "invalid_token" };
  }

  // Hợp đồng riêng của Orders API yêu cầu các trường này.
  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];
  const contextIsValid =
    info.iss === ISSUER &&
    audiences.includes(ORDERS_AUD) &&
    Number.isSafeInteger(info.exp) &&
    info.exp > nowUnixSeconds &&
    (info.nbf == null ||
      (Number.isSafeInteger(info.nbf) && info.nbf <= nowUnixSeconds));

  if (!contextIsValid) {
    return { ok: false, status: 401, error: "invalid_token" };
  }

  if (typeof info.scope !== "string") {
    // Thiếu dữ kiện theo hợp đồng introspection của hệ thống.
    return { ok: false, status: 503, error: "invalid_introspection_contract" };
  }

  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { ok: false, status: 403, error: "insufficient_scope" };
  }

  return { ok: true, subject: info.sub ?? null, clientId: info.client_id };
}
```

The snippet returns `ok: true` when **it has only just passed token and scope checks**. The handler must still check owner/tenant/ACL and business conditions before returning data. With `client_credentials`, `sub` may not represent an end user; do not assume `sub` is the resource owner.

If using mTLS/DPoP-bound access tokens, the RS must also check binding data and proof of possession on the request; the pseudocode above does not yet show that step.

## 9. How does introspection differ for opaque tokens and JWTs?

| Question | Opaque reference access token | Signed JWT access token |
| --- | --- | --- |
| Does the RS read permissions from the token string? | Usually no: the handle contains no directly readable claims | Can read claims, but still must verify signature and context |
| Can the AS know early revocation status? | Usually yes if managing lookup/grants | Possibly yes if maintaining revocation status or denylist |
| Can RFC 7662 be used? | Yes, very common | Yes, RFC 7662 does not restrict by format |
| Can the token be checked completely locally? | Usually no if the RS only receives a handle and owns no state | Yes, if the RS has trusted keys and policy does not require dynamic state |
| How does an AS outage affect it? | An RS without a valid cache may be unable to verify | The RS can continue local signature checks if it already has keys |
| When is revocation visible? | When introspection/cache receives new state | If only checking signature, usually until expiry; if introspecting/denylist, per state mechanism |

Choosing RFC 7662 is a **lookup-based verification decision**; it does not "turn a JWT into opaque". A JWT access token can still use introspection to reflect revocation status, but performance and resilience then depend on the AS like other stateful verification models.

## 10. Introspection and data access control

The `active` field describes whether the token is active per the AS; other metadata provides context. The values `scope` and `aud` answer different questions:

- **Audience:** which Resource Server was the token issued for?
- **Scope:** which kinds of actions have been granted?
- **Business permission:** does the subject have permission on the **specific object** in this request?

Suppose the AS returns:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "customer-42",
  "client_id": "storefront-web",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600
}
```

Then:

| Request | Decision |
| --- | --- |
| `GET /orders/123`, order belongs to `customer-42` | May be allowed after all checks pass |
| `POST /orders` requiring `orders:write` | Reject `403 insufficient_scope` |
| `GET /payments/123` at Payments API | Reject due to wrong audience |
| `GET /orders/999`, order belongs to `customer-99` | Reject by owner/tenant; possibly `403` or `404` |
| Token `active: false` even if a request previously succeeded | Reject `401 invalid_token` |

**Do not verify only `sub`**. The RS must clearly identify the principal type and check data according to the AS contract. If the subject is a service account from `client_credentials`, permissions may be based on client/grant rather than an end user. If `username` metadata is only for display, it should not be used as a stable authorization key.

## 11. Introspection caching: trading freshness for performance

RFC 7662 allows RSs to apply caching per system policy, but caching creates a **window where stale state may be used**. This is especially important with opaque reference tokens because the AS can revoke tokens before expiration.

```text
10:00:00  RS introspect token A -> active=true; cache 20 giây.
10:00:05  AS thu hồi A.
10:00:07  RS dùng cache active=true -> có thể vẫn chấp nhận A.
10:00:20  Cache hết hạn, RS introspect mới -> active=false.
```

If a product requires revocation within at most 5 seconds, a 20-second cache TTL **without reliable invalidation** does not meet the requirement. One must clearly define when the SLA clock starts (e.g., when the AS confirms the revocation write), cache latency, replicas, and invalidation events.

### Illustrative TTL formula

When the AS returns `exp` in Unix seconds:

```text
remaining_lifetime = exp - now - safety_margin
ttl = max(0, min(configured_max_ttl, remaining_lifetime))
```

TTL **must not let a token outlive `exp`**. The RS must still check `exp` on every request, even on cache hits. If the contract requires `exp` but the AS does not send it, the RS should not guess the lifetime.

Practical caching principles:

1. Cache **verified** introspection data; do not cache network/`5xx` HTTP errors as `active: true`.
2. Use a cache key that does not expose the raw bearer token, e.g., an HMAC of the token. Separate by issuer, RS, or introspection context if metadata/query permissions differ.
3. If caching `active: false`, choose a short TTL and consider abuse/cost; this is a separate design decision.
4. Protect the cache because metadata can contain subject, username, scope, and client ID.
5. When the AS supports revocation notifications, cache invalidation helps reduce latency; a finite TTL is still needed in case events are delayed/lost.
6. Avoid **caching resource authorization decisions** together with the token cache; owner/tenant/ACL can change independently.

When the AS experiences an outage, using a **still-valid** cache is only reasonable if the endpoint's policy allows it. Do not extend cache beyond TTL just to keep the API running.

## 12. Revocation and consistency between AS and RS

Reference tokens have the advantage that the AS can update revocation state without modifying the token string held by the client. Yet a revocation command passes through multiple layers:

```mermaid
flowchart LR
    R[Thu hồi token/grant] --> S[Kho trạng thái AS]
    S --> A[AS replica và cache nội bộ]
    A --> I[Introspection response]
    I --> C[Cache tại RS hoặc Gateway]
    C --> D[Quyết định truy cập]
```

Each layer can cause delay if data is cached or replicas are out of sync. Therefore:

- **Updating at the AS** does not mean **all subsequent requests at every RS are already rejected**.
- The RS can introspect on every request for sensitive operations, or use short TTLs and invalidation appropriate to risk level.
- Even on fresh introspection, the AS still needs to query sufficiently fresh token/grant state.
- When a token is revoked/expired, the AS returns `active: false`; the RS should not accept the token due to parse, cache, or application code bugs.

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) defines the **revocation** mechanism; RFC 7662 defines the **state-query** mechanism. The two standards complement each other, but that does not mean every AS automatically revokes all tokens associated with a refresh token/grant in the same way. Revocation scope must be designed and tested against the actual AS.

## 13. Securing the introspection endpoint

The introspection endpoint is particularly sensitive because submitting a token can return subject, client, scope, and access permission information. Needed controls:

| Risk | Protection |
| --- | --- |
| **Token scanning** | AS requires introspection access permission, authenticates/authorizes RS; rate limits and monitors; returns `active: false` when not allowed to view token |
| **Token exposure in transit** | TLS with certificate verification; avoid URL queries and logging request bodies containing tokens |
| **Using introspection as an oracle about users/tokens** | Return only minimal metadata to authorized callers; do not reveal reasons for `active: false` |
| **Stolen introspection credentials** | Secret manager/mTLS/dedicated credentials for RS; rotation and least privilege |
| **SSRF or fake endpoint** | RS gets introspection URL from trusted configuration; do not follow URLs supplied by client/token |
| **Replay of stolen bearer token** | Reduce TTL/scope/audience; sender-constrained tokens (mTLS/DPoP) where appropriate |
| **Cache used in wrong context** | Key cache by issuer/RS/token and lifetime; validate metadata at RS |
| **AS overloaded by mass introspection** | Valid caching, backpressure, rate limiting, pooling, timeouts, capacity planning |
| **Personal data exposure via metrics/logs** | Log only error codes, request IDs, and safe identifiers; do not log raw tokens/full responses |

**Authorizing the caller is different from API authorization.** The AS decides whether an RS is allowed to *see token information*; the RS decides whether that principal is allowed to *perform an action on a resource*.

If introspection is implemented via an API Gateway, the gateway layer must strip identity headers that clients could send themselves such as `X-User-Id` and only forward verified information over a trusted internal channel.

## 14. Resilience: fail closed while distinguishing causes

Introspection is a runtime dependency if the RS must ask the AS to verify tokens. Therefore, both the success path and error path must be designed.

A production RS should have:

- Finite timeouts, connection limits, budgeted backoff/retry with jitter on transient errors.
- Circuit breakers to prevent a wave of RS instances from simultaneously overloading a failing AS.
- Redundant AS/token store, monitoring replication time and revocation state consistency.
- Valid introspection caching if SLA and risk policy allow.
- **Fail closed** behavior when no trusted verification result exists, along with appropriate error codes so clients do not retry infinitely with a falsely assumed invalid token.

Example error table:

| Issue | What the RS actually knows | Appropriate action |
| --- | --- | --- |
| `active: false` | Token is inactive per AS response | `401 invalid_token` |
| `active: true`, wrong audience | Token cannot be used at current RS | `401 invalid_token` |
| `active: true`, missing scope | Token is valid but lacks permission | `403 insufficient_scope` |
| Introspection timeout | Token state is unknown | Reject, typically `503`, unless valid cache exists per policy |
| AS returns `401` to introspection caller | RS is not authenticated/authorized at AS | Integration error; do not turn into client `invalid_token` |
| AS returns JSON without `active` | Response violates contract | Reject and report integration error |
| ACL/tenant store error | Insufficient evidence of business permission | Reject; do not allow resource processing |

A resilient system also needs testing under flaky networks, slow AS responses, truncated responses, token store replica loss, and when a token is revoked right before/during a request.

## 15. Practical integration scenario: Orders API

Suppose:

```text
Authorization Server: https://auth.example.com
Orders API audience: https://api.example.com/orders
Payments API audience: https://api.example.com/payments
Client: storefront-web
Orders GET scope: orders:read
Orders POST scope: orders:write
```

The AS issues an opaque token and stores internal metadata:

```json
{
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600,
  "revoked": false
}
```

When Orders API introspects, the AS may return:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Requests have different outcomes:

| Request | Result per example design | Explanation |
| --- | --- | --- |
| `GET /orders/123`, order belongs to customer-42 | Possibly `200` if all conditions pass | Active, right audience, scope, and owner |
| `GET /orders/999`, order belongs to customer-99 | `403` or `404` per policy | Valid token but wrong object permission |
| `POST /orders` needing `orders:write` | `403 insufficient_scope` | Scope only grants `orders:read` |
| Same token calling Payments API | `401 invalid_token` | Audience does not include Payments API |
| AS revoked token | `401 invalid_token` after RS sees new state | Introspection returns `active: false`; cache may cause delay |
| AS timeout and RS has no valid cache | Typically `503` | Insufficient verification evidence |

In this scenario, a token with `active: true` **must not** be inferred to have all permissions on Orders API. If tenant, amount, or role limits are needed, the RS must still query current business data.

## 16. Mandatory test scenarios when integrating RFC 7662

| Test | Result to verify |
| --- | --- |
| RS calls introspection with valid credential, active token | AS returns `200` JSON with `active: true` and metadata per contract |
| Non-existent/revoked/expired token | AS returns `active: false` without exposing metadata |
| Caller not permitted to view token | AS does not disclose sensitive status/metadata |
| RS uses wrong introspection credential | AS returns endpoint access error; RS does not blame client token |
| Missing `token` parameter | AS handles request error per protocol, does not grant permission based on missing input |
| Wrong `token_type_hint` | Must not cause AS to allow wrong token or skip verification |
| JSON missing `active` or wrong type for `active` | RS rejects invalid result |
| `active: true` but `aud` does not contain RS | RS rejects API request |
| Missing or inappropriate scope | RS rejects with appropriate authorization code |
| Token expires while metadata is still cached | RS does not allow even on cache hit |
| Revocation right after successful introspection | Measure stale-state window per TTL and invalidation |
| AS timeout, `429`, or `5xx` | RS fails closed, retries with bounds, and creates no phantom permissions |
| RS ACL/tenant/owner error | Does not allow unverified business operation |
| `Authorization` header or body logged | Redaction system ensures tokens/secrets do not leak to logs |
| Gateway receives spoofed `X-User-Id` header from client | Backend trusts only verified metadata from secure internal channel |
| mTLS/DPoP token missing valid proof | RS rejects despite introspection response `active: true` |

Tests must run at the integration level between RS–AS (or an exact-contract mock), because many bugs only appear at the HTTP boundary: JSON data types, timeouts, wrong RS credentials, missing metadata, and caching.

## 17. Common misconceptions

- **"RFC 7662 is only for opaque tokens."** False. The RFC applies to tokens needing introspection; JWTs can also have their status queried.
- **"HTTP 200 from AS means the token is valid."** False. Boolean `active` must be checked.
- **"`active: true` means allowed to call every API."** False. The RS must check audience, scope, expiry, and business permissions.
- **"The RFC requires every response to have `sub`, `aud`, `scope`, `exp`."** False. Those fields are optional per standard; the RS needs a contract with the AS.
- **"The RS can introspect without authenticating."** Inadvisable and violates endpoint protection requirements; the AS must control who can query to prevent token scanning.
- **"Sending `token_type_hint=access_token` proves the token is an access token."** False. It is only a hint; the AS decides the actual type.
- **"Introspection returning `401` means the user's access token is wrong."** False. It can indicate the RS's introspection credentials are wrong.
- **"Opaque tokens revoke instantaneously even with a 5-minute cache."** False. Caches/replicas make state stale.
- **"On AS error, temporarily allow access."** False. If unable to verify and there is no valid cache per policy, fail closed.

## 18. Implementation checklist

### Authorization Server

- [ ] Has a POST introspection endpoint per RFC 7662, handling form `token` and `token_type_hint`.
- [ ] Authenticates/authorizes callers, limits exposed metadata, and rate limits against token scanning.
- [ ] Computes `active` from token/grant state, lifetime, and appropriate policies.
- [ ] Returns `active: false` for inactive tokens without disclosing reasons or metadata.
- [ ] Publishes/contracts optional fields required by RSs such as `scope`, `aud`, `iss`, `exp`.
- [ ] Protects TLS, token state store, caller secrets, and logs.
- [ ] Measures effective revocation time, replica sync, and tests outages.

### Resource Server

- [ ] Uses introspection endpoint from trusted configuration, never taking URLs from clients.
- [ ] Sends form-encoded POST over HTTPS, authenticates with dedicated credential, and sets timeout.
- [ ] Distinguishes endpoint HTTP errors from `200 active:false`.
- [ ] Checks boolean `active`, issuer, audience, expiry, scope, and bindings per contract.
- [ ] Continues checking permissions by resource, tenant, and owner; does not stop at scope.
- [ ] Caches with finite TTL not exceeding `exp`, protects metadata, and measures revocation lag.
- [ ] Fails closed when evidence is missing; only uses unexpired cache if policy allows.
- [ ] Returns appropriate `401`/`403`/`503` and does not log raw tokens.

## 19. Self-check questions

**1. The AS returns `HTTP 200` with `{"active": false}`. May the RS assume the token is valid?**

No. HTTP 200 only confirms the introspection request was processed; `active: false` means the token is not considered active.

**2. If an `active: true` response lacks `aud`, should Orders API assume the token is for itself?**

No. `aud` is optional per RFC 7662, but if Orders API's policy requires audience, missing this field is missing evidence or a contract violation. The RS must reject.

**3. Can `token_type_hint` replace actual token state and type checks at the AS?**

No. It only helps optimize lookup; the AS must verify the token against a trusted state source.

**4. The RS sends wrong introspection credentials so the AS returns HTTP 401. Should the RS tell the client "your token was revoked"?**

No. This is an error between RS and AS. The RS must fail closed, alert operations, and not falsely claim the client's access token is invalid.

**5. A token has `active: true`, valid audience and scope, but the order belongs to another tenant. Which layer blocks it?**

The Resource Server, at the object/tenant authorization step. Token metadata does not replace business permission checks.

**6. A token is revoked while the RS caches `active: true`. What determines when the RS rejects the token?**

TTL, when the cache entry was created, invalidation events, sync lag, and the revocation contract. Introspection state at the AS does not automatically delete all caches at RSs.

**7. Why must the AS protect the introspection endpoint with authentication/authorization?**

To prevent unauthorized parties from probing tokens and reading sensitive metadata about subjects, clients, or granted permissions.

**8. Can the same RFC 7662 be used for JWTs?**

Yes. RFC 7662 specifies the token state-query protocol; it does not restrict tokens to being opaque strings.

## 20. References and further reading

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): **primary source**. Read sections 2.1 (introspection request), 2.2 (response), 2.3 (error), section 4 (privacy), section 5 (security), and sections related to caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): roles of client, AS, RS, scope, grant, and token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): client presenting access token, Bearer challenge, `invalid_token`, and `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation mechanism and relationship with introspection state.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): binding access tokens to intended resources/audiences.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and additional verification steps.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): the case where access tokens are JWTs and the RS can verify claims per profile.

> **Takeaway:** RFC 7662 answers the question **"is the token currently active, and what metadata is the AS allowed to share with the inspecting party?"**. It does not answer **"does this request have permission to act on a specific resource?"**. Proper design needs both reliable introspection, audience/scope/expiry checks at the RS, handling `active: false` differently from HTTP errors, along with clear caching, revocation, and fail-closed policies.
