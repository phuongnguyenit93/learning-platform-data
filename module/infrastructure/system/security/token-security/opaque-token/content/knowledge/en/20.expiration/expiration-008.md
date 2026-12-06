# Rejecting Expired Tokens

In OAuth 2.0, an access token **is only valid within a time window and set of conditions defined by the Authorization Server (AS)**. Once expired, clients must not keep using the token to access protected resources. With **opaque access tokens**, the Resource Server (RS) typically cannot read a trustworthy expiration from the token string; it must rely on **introspection** per RFC 7662 or an established trusted verification mechanism to know whether the token remains active.

The **"Rejecting Expired Tokens"** lesson belongs to the **Expiration** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. It builds the expired-token rejection mechanism from AS to RS, explaining `exp` and `expires_in`, time boundaries, clocks and clock skew, introspection timeouts, caching, refresh tokens, token revocation, scope/audience, observability, and expiration-boundary test suites.

> **Core principle:** **Expired tokens must not grant new access.** With opaque tokens, the AS must evaluate expiration when returning introspection and the RS must use **valid verification evidence**. When unable to verify, the RS **does not allow by default**. Once a token is verified expired, the RS rejects with an appropriate Bearer response, typically **HTTP 401 with `invalid_token`**, rather than trying to "silently extend" it at the API.

## 1. What does an expired token mean?

An access token can be issued by the AS for a specific duration. After the defined expiration time, **the token is no longer eligible for acceptance** even if the token string still exists in the browser, BFF, database, or logs.

Distinguish these concepts:

| Concept | Meaning | Who holds primary responsibility? |
|---|---|---|
| **Expiration** | Point at which the token's granted usage time ends | AS decides, RS enforces during verification |
| **`exp`** | Absolute expiration timestamp, typically Unix timestamp seconds in metadata/JWT | AS issues/publishes; RS checks if used |
| **`expires_in`** | Remaining lifetime seconds at token response time | AS advertises to OAuth client |
| **Issued at (`iat`)** | Issuance time when present | AS; may assist policy checks |
| **Not before (`nbf`)** | Token must not be accepted **before** this point if applied | AS/RS per contract |
| **Revocation** | Token terminated **before or independently of expiration** | AS and trusted state source |
| **Session expiry** | App/BFF session expired | App/BFF |
| **Refresh token expiry** | Credential used to request new access tokens no longer accepted | AS |
| **Cache TTL** | Duration RS may use cached introspection results | RS/AS policy; does not replace `exp` |

For example, an opaque access token issued at **10:00** with a 10-minute lifetime:

```text
10:00:00  AS cấp token T
10:00:00  Token T đang active theo các điều kiện khác
10:09:59  Token T có thể còn hợp lệ nếu chưa bị thu hồi
10:10:00  T đạt mốc hết hạn; không được cấp quyền mới
10:10:01  Dù client vẫn giữ chuỗi T, RS phải từ chối
```

This example assumes synchronized AS/RS clocks and no extra leeway. In real systems, a **finite, approved** clock-skew policy is needed, never used to arbitrarily increase lifetimes.

### Expiration differs from revocation

A token may be revoked at 10:03 despite expiring at 10:10, or expire naturally at 10:10 without any revocation action.

```text
effective_token_acceptance =
    issued_and_known
    AND not_before_satisfied
    AND not_expired
    AND not_revoked
    AND trusted_issuer
    AND expected_audience
    AND required_scope
    AND resource_authorization
```

**This is a logical description**, not a standard OAuth schema. Each condition requires evidence from the right source. Active token status is insufficient if audience, scope, or data permissions are unmet.

## 2. Roles of Authorization Server and Resource Server

The **Authorization Server** is the authority issuing tokens and managing lifetime policy. With **opaque reference tokens**, the AS typically stores records holding issuance time, expiration time, status, and metadata.

The **Resource Server** is the API receiving Bearer access tokens. It must reject expired tokens without relying on client assertions. The RS can:

- Call a **configured trusted introspection endpoint**.
- Use introspection results that are **verified and within permitted TTL**.
- Check `exp` and time constraints in trusted metadata if supplied and required.
- Check issuer, audience, scope, tenant, and business permissions before granting access.

The **Client** may know `expires_in` to proactively obtain a new token, but **must never have final say on whether a token still works with the RS**. A compromised client could alter in-memory expiration info or deliberately send an expired token.

### Component diagram

```mermaid
flowchart LR
    C["OAuth Client / BFF"] -->|"Bearer opaque token"| R["Resource Server"]
    R -->|"Introspection (khi cần)"| A["Authorization Server"]
    A -->|"Token state lookup"| D[("Token store")]
    D -->|"expires_at, revoked, scope, audience"| A
    A -->|"active + metadata hoặc lỗi"| R
    R -->|"Kiểm tra lifetime + aud + scope + ACL"| P["Quyết định truy cập"]
    P -->|"Cho phép / 401 / 403 / 503"| C
```

**Point to remember:** Expiration must be evaluated in the **verification pipeline**, not inferred from finding the token in the database. A token record not yet deleted by a cleanup job **does not prove the token is active**.

## 3. How does the AS decide expiration and store token state?

An illustrative record:

```yaml
opaque_token_record:
  fingerprint: "HMAC-SHA256-of-token"
  issuer: "https://auth.example.com"
  client_id: "orders-web"
  subject_id: "user-123"
  tenant_id: "tenant-a"
  scopes: ["orders:read"]
  audiences: ["https://api.example.com/orders"]
  issued_at: 1924988400
  expires_at: 1924992000
  status: "active"
  revoked_at: null
```

This is **illustrative** data. The AS can store only a **one-way fingerprint** of the opaque token for lookup rather than the raw bearer token, reducing the risk of tokens being stolen directly from the DB. Metadata must still be protected per policy.

During introspection, the AS may apply logic:

```text
introspect(presented_token, authenticated_resource_server):
    validate_introspection_request_and_authorize_caller()

    record = token_store.find_by_fingerprint(presented_token)

    if authoritative_lookup_succeeded and record does_not_exist:
        return {"active": false}

    if authoritative_lookup_failed:
        return DEPENDENCY_ERROR

    now = authoritative_current_time()

    if record.revoked or now >= record.expires_at:
        return {"active": false}

    if record.not_before exists and now < record.not_before:
        return {"active": false}

    if caller_is_not_allowed_to_introspect_token(record):
        return {"active": false}  # Theo chính sách RFC 7662

    return {
        "active": true,
        "scope": granted_scopes_visible_to_caller(record),
        "aud": audience_visible_to_caller(record),
        "exp": record.expires_at,
        ...authorized_metadata
    }
```

**Important:** When a token expires, the AS can return `active: false` **without stating the expiration reason**. This avoids leaking metadata of inactive tokens or tokens the caller is unauthorized to inspect.

**Do not equate `lookup failed due to timeout` with `token does not exist`.** An AS returning `active: true` on a database error is dangerous; returning `active: false` as a definitive conclusion can cause availability failures and bad metrics. Classify dependency errors separately.

## 4. RFC 7662: RS detecting expired opaque tokens via introspection

Upon receiving an access token from a client:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_Y2v8K7d...
Accept: application/json
```

The Resource Server calls the configured AS endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_Y2v8K7d...&token_type_hint=access_token
```

If the AS determines the token has expired:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

If the token remains active, the AS may return:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Per **RFC 7662**, the `active` field is a mandatory **boolean** in a successful introspection response. Fields such as `exp`, `scope`, `aud`, `iss`, and `sub` are optional metadata per contract and caller permissions.

### Does `active: false` always mean the token expired?

**No.** It can also mean the token does not exist, was revoked, is not yet valid, or the caller is not permitted to introspect the token per policy. The AS is not required to disclose the exact reason.

| AS response | What does RS know? | Action |
|---|---|---|
| `{"active":false}` | Token not considered active by AS in caller context | Reject; may return `invalid_token` to client |
| `{"active":true,"exp":...}` | AS confirms active and supplies deadline | Verify metadata, expiration, audience, scope, and policy |
| `{"active":true}` | AS confirms active, omits deadline | Use matching AS cache/contract policy; do not invent expiration |
| `{"active":"false"}` | Wrong data type | Do not grant access; response/protocol error |
| HTTP 500/503 or timeout | No fresh conclusion | **Unknown**; fail closed if no unexpired cache evidence |
| HTTP 401/403 from AS | RS unauthenticated/unauthorized to introspect | Do not assume client token expired; handle RS–AS error |

**Do not coerce the string `"true"` to boolean true**, and do not treat HTTP 200 alone as proof the token is still usable.

## 5. Exact rejection point: `now >= exp`

Given a trusted absolute expiration timestamp, the standard check is:

```text
if current_time >= expires_at:
    reject_token_as_expired()
```

At `exp`, the token is already expired; **do not wait one extra second**. In JWTs, RFC 7519 specifies that a token **must not be accepted on or after `exp`** (small clock-skew leeway may be considered). In opaque metadata, AS and RS need a corresponding time contract.

### Boundary example

Suppose `expires_at = 1_925_000_000` (Unix seconds) with no leeway applied:

| `now` (seconds) | Relation to `exp` | Expiration-only decision |
|---:|---|---|
| 1.924.999.998 | `now < exp` | Time remaining |
| 1.924.999.999 | `now < exp` | Time remaining |
| 1.925.000.000 | `now = exp` | **Expired, reject** |
| 1.925.000.001 | `now > exp` | **Expired, reject** |
| 1.925.000.060 | `now > exp` | **Expired, reject** |

If a token is unexpired by the clock yet has been revoked, it **must still be rejected**. The table above isolates only **the expiration condition**, not the overall access decision.

### Use the right time type

`exp` in JWTs is **NumericDate**; common `exp` fields in introspection are likewise represented as seconds since the Unix epoch per RFC 7662 contract. Avoid confusing **seconds** with **milliseconds**.

Wrong:

```javascript
// Sai: Date.now() trả milliseconds, exp thường là seconds.
if (Date.now() >= metadata.exp) {
  deny();
}
```

Right when applying a seconds-based `exp` contract:

```javascript
const nowSeconds = Math.floor(Date.now() / 1000);
if (nowSeconds >= metadata.exp) {
  deny();
}
```

Use `Date.now()` or equivalent only when the runtime has a managed clock; **synchronizing clocks across AS/RS** is an operational responsibility.

## 6. How does `expires_in` differ from `exp`?

The AS typically returns a token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_Y2v8K7d...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in = 600` means a **relative duration of 600 seconds** from issuance/response generation per protocol and implementation rules. It is **not Unix timestamp 600**.

The client can estimate a deadline to know when to refresh:

```text
client_receives_token_at = local_clock_now
estimated_deadline = client_receives_token_at + expires_in - safety_margin
```

However:

- The client receives the response **after the AS issued the token**; estimating from receipt time incurs network/queue error.
- Client clocks can drift from the AS.
- Tokens can be revoked **before** `expires_in`.
- A BFF can refresh early to avoid requests processing right at expiration.
- **RS should never trust client-sent metadata like `X-Expires-In` or query timestamps** to decide validity.

### Distinguishing where each appears

| Field | Where commonly seen | Form | Usage |
|---|---|---|---|
| `expires_in` | Token endpoint response | Relative seconds | Client plans refresh/avoids soon-to-expire tokens |
| `exp` | JWT claim or introspection metadata | Absolute timestamp, usually Unix seconds | RS/AS checks expiration when trusted |
| `expires_at` | Internal token store | Absolute timestamp per schema | AS decides lifetime |
| `Max-Age` | Cookie | Seconds browser keeps cookie | Does not prove access token is still active |
| `cache_ttl` | Cache at RS/BFF | Duration cached data may be used | Does not extend token lifetime |

**Do not convert an unverified `expires_in` into `exp`** by adding an arbitrary clock, then treat it as validity evidence at the RS.

## 7. Clock skew and leeway: handling clock drift without over-permitting

In distributed systems, clocks across AS, RS, API gateways, and BFFs can drift by seconds if sync is poorly configured. **Clock skew** causes two services to evaluate the deadline differently.

Example:

```text
Đồng hồ AS: 10:09:58
Đồng hồ RS: 10:10:03
exp của token: 10:10:00

AS có thể chưa coi token hết hạn theo thời gian nó thấy.
RS đã cho rằng exp bị vượt 3 giây.
```

With JWTs, RFC 7519 permits a **small leeway** to handle clock skew on `exp` and `nbf`. With opaque tokens, a **clear AS/RS contract** is needed on using `exp` and time, since the AS may already conclude `active:false` during introspection.

### Recommended policy

1. **Prioritize fixing clocks:** use a trusted time synchronization service; monitor drift.
2. **Small, finite, bounded leeway:** never use large numbers to hide system bugs.
3. **Leeway never overrides revocation:** `active:false` is a signal to reject; never "extend" due to clock skew.
4. **Do not unintentionally double-count leeway:** e.g., AS allowing 30 extra seconds and RS extending another 30 seconds.
5. **Caches do not cross safe deadlines:** typically trim TTL before `exp` with a safety margin instead of using leeway to keep caches longer.
6. **Test at exact boundaries**, including when AS and RS clocks run at different speeds.

### Two approaches to distinguish

- **Server-side expiration enforcement:** AS is the authoritative state source, returning `active:false` immediately when the token expires per AS policy.
- **RS using trusted `exp`:** if metadata has `exp`, RS can reject early when expired per its own clock; some JWT profiles support controlled small leeway.

**Do not turn leeway into an acceptance window for tokens already declared inactive by the AS.** If strict "reject at exact AS boundary" is required, synchronize and align time math rather than adding arbitrary extra time.

### Bad example

```text
if exp < now:
    if introspection_down:
        allow_token_for_another_hour()
```

This is not clock-skew leeway; it is **ignoring expiration**.

## 8. Checking `nbf`, `iat`, and unreasonable lifetimes too

Expiration is mandatory in many contracts, yet not the only time constraint.

| Field | Meaning | Check |
|---|---|---|
| `exp` | Expiration time | Reject at/after deadline per policy |
| `nbf` | Not valid before specified time | Reject before `nbf`, outside permitted leeway |
| `iat` | Issuance time | Can assess token age and spot anomalous time metadata |
| `auth_time` (if in contract) | User authentication time | Use only if app requires authentication recency |
| `max_token_lifetime` (policy) | Maximum lifespan set by AS | Prevent tokens issued with policy-violating long lifetimes |

Anomalous metadata example:

```json
{
  "active": true,
  "iat": 1924995000,
  "exp": 1924991000
}
```

`exp` is smaller than `iat`. If those fields are part of a trusted mandatory contract, this signals **an issuance or metadata error**. Do not fix it by swapping the two numbers or assuming the token is active forever.

**Do not infer `iat` or `nbf` merely because fields are missing:** RFC 7662 does not force the AS to return all metadata. The RS needs a contract defining which constraints are mandatory and alternative evidence sources.

## 9. Expired-token rejection pipeline at the Resource Server

A safe processing path must **separate parsing the Bearer header from token verification and permission checks**.

```mermaid
flowchart TD
    A["Client gọi API với Bearer token"] --> B{"Có đúng một credential hợp lệ về cú pháp?"}
    B -- "Không" --> X["401 hoặc invalid_request theo tình huống"]
    B -- "Có" --> C{"Có cache introspection còn trong TTL?"}
    C -- "Có" --> D["Đọc metadata đã xác minh"]
    C -- "Không" --> E["Introspect tại AS tin cậy"]
    E --> F{"Kết quả introspection?"}
    F -- "active:false" --> G["401 invalid_token"]
    F -- "timeout/5xx/schema lỗi" --> H["Không cấp quyền; lỗi phụ thuộc"]
    F -- "active:true" --> D
    D --> I{"Token có hết hạn theo bằng chứng hiện có?"}
    I -- "Có" --> G
    I -- "Không" --> J{"Issuer/tenant/audience/scope hợp lệ?"}
    J -- "Không" --> K["Từ chối theo chính sách"]
    J -- "Có" --> L{"ACL/quyền trên tài nguyên?"}
    L -- "Không" --> M["403/404 theo chính sách"]
    L -- "Có" --> N["Thực hiện nghiệp vụ"]
```

Never execute side-effect queries or access protected data **before** authentication middleware concludes the token is acceptable.

### If `exp` is absent from the introspection response

A `{"active":true}` response **can be valid per RFC 7662**. Therefore, one cannot default to "missing `exp` = infinite token," nor claim every AS must return `exp`.

Two options per contract:

- **AS guarantees `active` already includes expiration checks**, RS can trust `active:true` at introspection time, **without caching too long** when a deadline is absent.
- **RS requires knowing a specific deadline**, so missing `exp` or equivalent evidence means **insufficient data**; reject or raise a contract error without granting access.

Never pull a global default lifetime to "patch in `exp`" for a specific token without AS grounds.

## 10. HTTP responses when a token has expired

Per **RFC 6750 — OAuth 2.0 Bearer Token Usage**, the `invalid_token` bearer error covers expired, revoked, malformed, or equivalently unusable tokens.

A typical response when an access token is verified expired:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_token"}
```

There is no need to return exact `expires_at`, `sub`, client secrets, or token contents in the response. Avoid overly granular distinctions like "this token existed and expired N minutes ago" unnecessarily; details can aid token probing.

### Comparing scenarios

| Situation | Verification state | Usually appropriate HTTP |
|---|---|---|
| No `Authorization` on protected endpoint | Missing credential | **401**, Bearer challenge; when no auth info is sent, usually no `error` |
| Empty/malformed `Bearer` | Invalid request credential | **400 `invalid_request`** or 401 per published parser/framework |
| AS returns `active:false` for expired token | Inactive | **401 `invalid_token`** |
| JWT `exp` passed with signature/profile verified | Token no longer valid | **401 `invalid_token`** |
| Token active yet missing scope | Token lacks permissions | **403 `insufficient_scope`** when applicable |
| Token active, right scope, no permission on record | Authorization denial | **403** or **404** per policy |
| AS timeout/5xx on cache miss | Token not yet verified | **503** or matching dependency error; do not claim expired |
| AS returns 401 for bad RS introspection credentials | RS–AS auth/permission error | Do not grant access; internal/dependency error rather than claiming client token expired |

**401** signals to the client that the credential was not accepted; **403** indicates the token may be valid yet lacks permissions. **503** for dependency failures prevents clients from endlessly prompting users to log back in while the AS is down.

### Do not put `invalid_token` on AS timeout errors

If the AS is disconnected, the token might still be unexpired. The RS must **fail closed** if no valid cache exists, yet the result is **insufficient evidence**, distinct from concluding the token expired.

## 11. Introspection caching: the dangerous window at expiration boundaries

Caching `active:true` results reduces requests the RS sends to the AS. However, a cache entry not trimmed by `exp` can cause the RS to keep accepting a token **after expiration**.

### Wrong example

```text
10:09:55  RS introspect T: active:true, exp=10:10:00
10:09:55  RS cache kết quả trong 60 giây
10:10:20  RS vẫn đọc active:true từ cache
10:10:20  RS cho phép request -> SAI, T đã hết hạn 20 giây
```

The mistake is using a **fixed 60-second policy TTL** without checking that the token's `exp` only had 5 seconds left.

### Trimming TTL by expiration

A calculation using verified `exp`:

```text
seconds_until_expiry = exp - now

effective_ttl =
    max(0, min(policy_max_positive_ttl,
               seconds_until_expiry - safety_margin))
```

Example:

```text
policy_max_positive_ttl = 30 giây
exp - now               = 5 giây
safety_margin           = 1 giây

effective_ttl = max(0, min(30, 5 - 1)) = 4 giây
```

The cache can expire **before** the token to reduce the risk of post-deadline acceptance. Even while a cache entry exists, the RS should still **check time during authorization** if `exp` is enforced as a constraint, not relying solely on cache eviction.

### When introspection lacks `exp`

If the AS omits `exp`, the RS **does not know the absolute deadline** and must rely on the `active` contract + very cautious caching policies:

- Never assign the token a long default lifetime.
- Optionally **do not positive-cache** and introspect per request if strict expiration is required.
- If AS–RS have a contract-verified maximum remaining lifetime, use within the evaluated bound.
- Never pick multi-hour TTLs just because `active:true`.
- If "never accept past expiration" cannot be met with available data, **fix the introspection contract** or verification mechanism, not merely RS code.

### Negative caches and dependency errors

- `active:false` caches can be kept very briefly if policy permits, while accounting for races on freshly issued tokens and replication lag.
- **Never cache timeouts, HTTP 5xx, or bad RS–AS credentials** as `active:false`.
- Never cache `active:true` indefinitely or serve stale entries during AS disconnects.
- Cache keys must separate issuer/AS, tenant, caller/RS, audience, and parameters affecting results.
- Respect cache directives, including `Cache-Control: no-store` when applicable; never override them just to boost cache hit rates.

### Token expiration and revocation detection lag differ

Expiration is a known time boundary; revocation can happen anytime before expiration. Positive TTLs also introduce **revocation detection lag**. Even when caches are trimmed right at `exp`, the RS can still accept an AS-revoked token **within a remaining TTL window**; appropriate invalidation/TTLs are needed for fast revocation.

## 12. Timeline: expiration, revocation, and caching in parallel

Suppose token T is issued at 10:00, expires at 10:10, and RS caches introspection results for 30 seconds.

```text
10:00:00  AS cấp T, exp=10:10:00
10:08:00  RS introspect T -> active:true, cache 30 giây
10:08:20  AS thu hồi T
10:08:25  RS có thể vẫn thấy cached active:true
10:08:30  Cache RS hết hạn
10:08:31  RS introspect lại -> active:false
10:10:00  Expiration tự nhiên của T, dù nó đã bị thu hồi trước đó
```

**Case without revocation:**

```text
10:09:57  RS introspect T -> active:true, exp=10:10:00
10:09:57  RS chỉ cache tối đa < 3 giây theo safety margin
10:10:00  RS từ chối request mới, không đọc cache active cũ
```

The same token can be rejected for any of several conditions: revoked, expired, wrong issuer/audience, insufficient scope, or data permissions. **The Client does not need to know every internal reason**, but metrics should help operations distinguish them.

## 13. Race condition: token expiring while a request is processing

Expiration boundaries do not only appear **between two requests**. One request can be accepted **right before the deadline** and take longer to process than the token's remaining lifetime.

Example:

```text
10:09:59.900  API nhận PATCH /orders/42
10:09:59.950  Middleware xác minh T còn hạn
10:10:00.000  T đạt mốc expiration
10:10:02.000  Handler commit thay đổi đơn hàng
```

Two policies must be distinguished:

1. **Check at request start:** token must be valid at authentication time. Afterward, the authorized request may complete per transaction policy, even if the token expires during processing.
2. **Re-check at sensitive/commit point:** for high-risk operations or long processes, the system can require re-verification before committing/executing critical actions.

There is no general OAuth rule that *every in-flight operation must abort at the exact nanosecond of `exp`*. Decisions must rest on **threat models and authentication-timing contracts**. However, **new requests starting after the token expired** must not be accepted under normal token policy.

### Avoiding TOCTOU bugs

*Time of check to time of use* (TOCTOU) happens when verification and permission use are separated in time. To reduce risk:

- Do not cache business authorization decisions indefinitely from initial auth results.
- For long jobs, design **revalidation checkpoints** or dedicated capabilities with controlled lifetimes.
- Keep auth/commit timestamps and audits clear.
- Never pass expired tokens to downstream jobs to "continue context" without another authorization mechanism.
- Never arbitrarily alter `exp` or copy old tokens into new records to avoid reauth.

### Batch and stream examples

A stream/WebSocket authenticated at connection open can outlive the access token. System policy must define:

- Closing the connection on expiration.
- Requiring **reauthentication** with a new token.
- Using sessions/leases with controlled separate lifetimes.
- Revalidating before sensitive operations.

**Do not assume authenticating at connection start permits every action forever.**

## 14. How should Clients and BFFs handle expiring tokens?

A good client should **avoid sending tokens known to be expired**, though the RS must still verify independently.

### Client receiving `expires_in`

```javascript
function createTokenLease(token, expiresInSeconds, nowMs = Date.now()) {
  if (typeof token !== "string" || token.length === 0) {
    throw new Error("No access token");
  }
  if (!Number.isFinite(expiresInSeconds) || expiresInSeconds <= 0) {
    throw new Error("Invalid lifetime");
  }

  const safetyMarginMs = 30_000; // Ví dụ 30 giây
  const estimatedExpiresAtMs = nowMs + expiresInSeconds * 1000;
  const stopUsingAtMs = Math.max(nowMs, estimatedExpiresAtMs - safetyMarginMs);

  return { token, estimatedExpiresAtMs, stopUsingAtMs };
}
```

**Example only schedules client-side token usage.** The AS is the authoritative lifetime source; clients receive tokens late and clocks can drift. A safety margin is typically placed **before the estimated deadline**, not after it.

### When a BFF stores tokens server-side

In a BFF architecture:

- The browser holds a session cookie; the BFF holds access/refresh tokens server-side.
- When the access token nears expiration, the BFF can fetch a new token via a valid grant if it has a refresh token.
- The BFF does not send refresh tokens to the RS; it only uses refresh tokens at the AS token endpoint.
- The BFF avoids concurrent refreshes of the same old token via an appropriate **single-flight/lock**.
- If refresh fails because the token was revoked or the grant is invalid, the BFF stops API calls and prompts new interaction/authorization as appropriate.
- If the AS is temporarily unavailable, the BFF **does not extend lifetime** and does not use tokens known to be expired.
- The BFF must distinguish session expiry from access-token expiry; an unexpired session does not make the access token active.

### What if the browser has an expired token?

The frontend can receive HTTP 401 `invalid_token` and perform a valid flow to obtain a new token (if available), avoiding endlessly resending **the same rejected token**. Never write raw tokens into logs, URLs, or telemetry. Do not treat every 401 as expiration when other causes exist: malformed tokens, revocations, wrong issuer, and RS policies.

### Never refresh inside the Resource Server as implicit authorization

The RS generally **must not use a client's refresh token to request a new access token**. The RS protects resources, rather than owning the client's grant/refresh token. When a token expires, the RS **rejects**; the client/BFF handles renewal per OAuth.

## 15. Refresh tokens also have their own limits and bindings

An expired access token does not mean the user session must stop immediately if the client has a valid refresh token and the AS allows issuing a new token. Still, **refresh tokens do not grant unlimited authority**.

Flow:

```mermaid
sequenceDiagram
    participant C as OAuth Client / BFF
    participant A as Authorization Server
    participant R as Resource Server
    C->>R: API request với access token T1 đã hết hạn
    R->>A: Introspect T1
    A-->>R: active:false
    R-->>C: HTTP 401 invalid_token
    Note over C: Client quyết định refresh theo grant hợp lệ
    C->>A: POST /token grant_type=refresh_token (xác thực client nếu cần)
    alt Refresh token hợp lệ và grant còn hiệu lực
      A-->>C: Access token T2 (có thể refresh token mới theo policy)
      C->>R: API request mới với Bearer T2
      R->>A: Introspect T2 nếu cần
      A-->>R: active:true + metadata
      R-->>C: Kết quả sau kiểm tra scope/audience/ACL
    else Refresh token hết hạn/bị revoke/không hợp lệ
      A-->>C: invalid_grant hoặc lỗi phù hợp
      C->>C: Dừng retry bằng token cũ; xử lý reauth
    end
```

**Different conditions:**

| Token | Purpose | Recipient | When expired |
|---|---|---|---|
| **Access token** | Call RS to request resources | RS | RS rejects access token; client may request another token |
| **Refresh token** | Request new access token | AS/token endpoint | AS rejects refresh; do not send refresh token as Bearer to RS |
| **BFF session cookie** | Identify browser session with BFF | BFF | BFF rejects session, even if some access tokens remain unexpired |
| **Authorization code** | One-time exchange for tokens in eligible grant | AS/token endpoint | Expired/used code rejected by AS |

**Refresh token rotation** and replay detection are additional mechanisms protecting the grant; they must not be traded for dropping access token expiration.

### Scope and audience after refresh

The AS must not turn the refresh token grant into a way to escalate permissions beyond the original grant. Per RFC 6749 section 6, scopes requested on refresh must not include permissions not originally granted; if scope is omitted, it defaults to the original grant scope. The RS still verifies the **actual scope/audience** of the new access token.

## 16. Multi-region systems: expiration and state skew

In multi-region architectures, the AS may have multiple instances, replicas, and separate caches. A newly issued or revoked token may not synchronize everywhere instantaneously. **Expiration is independent of replication lag**, yet clock drift or stale data can produce diverging outcomes.

| Issue | Scenario | Risk |
|---|---|---|
| **Clock drift** | Region A AS and Region B RS diverge by seconds | Differing accept/reject near `exp` |
| **Replication lag** | `revoked` record has not reached Region B AS | Introspection at B still returns `active:true` before `exp` |
| **Stale metadata** | RS holds old `exp` after token revocation | Cache can permit too long until TTL |
| **AS failover** | Introspection endpoint switches region | Must preserve issuer, caller, and state contract |
| **Misconfigured lifetime** | Region A AS grants 10 min, Region B AS applies 30 min | Issuance policy bug, hard to explain |
| **Database clock vs. application clock** | `expires_at` record uses a different timezone or epoch | Tokens expire hours early/late |

### Standardizing time

- Use **UTC and timezone-aware timestamps** for internal data; `exp` in Unix seconds when specified by contract.
- Never store ambiguous time strings like `12/05/26 10:00` lacking timezone.
- Synchronize via NTP/chrony or equivalent; alert on drift.
- Use **controlled wall clocks** for expiration checks and **monotonic clocks** for runtime durations/timeouts where appropriate.
- Never use a container's local timezone to define token lifetimes.
- Test region failovers, restarts, and clock rollbacks.

**Monotonic clocks** are helpful for measuring timeout/TTL durations within a process, but do not replace reliable absolute timestamps when comparing AS-issued `exp`.

## 17. Pseudocode for rejecting expired tokens with clear check ordering

Below is a conceptual pattern on the RS. It illustrates separating **token absent**, **expired**, **inactive**, **unknown**, and **authorization denied**.

```text
authorize_request(request, required_scope, expected_audience):
    presented = parse_bearer_credential(request)

    if presented is missing:
        return HTTP_401_BEARER_CHALLENGE

    if presented is malformed_or_empty:
        return INVALID_REQUEST_RESPONSE

    context = trusted_auth_server_context_for_route(request.route)

    cached = introspection_cache.get_valid(
        token=presented.token,
        trusted_issuer=context.issuer,
        rs_identity=context.resource_server_id,
        expected_audience=expected_audience
    )

    if cached exists:
        info = cached.metadata
    else:
        try:
            info = authenticated_introspection(
                endpoint=context.introspection_endpoint,
                rs_credentials=context.credentials,
                token=presented.token
            )
        except TransportOrProtocolFailure:
            return HTTP_503_FAIL_CLOSED

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    require_trusted_issuer_and_tenant(info, context)
    require_expected_audience(info, expected_audience)

    if info.exp exists:
        if not valid_unix_seconds(info.exp):
            return DENY_PROTOCOL_OR_POLICY_ERROR

        if trusted_now_seconds() >= info.exp:
            return HTTP_401_INVALID_TOKEN

    else:
        if context.requires_exp_claim:
            return DENY_INSUFFICIENT_VERIFICATION_DATA

        # Chỉ cho phép không có exp nếu AS contract đảm bảo active
        # bao gồm expiration và cache policy đáp ứng yêu cầu.

    if info.nbf exists and token_is_not_yet_valid(info.nbf):
        return HTTP_401_INVALID_TOKEN

    if not scope_set_contains(info.scope, required_scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = derive_authorized_principal(info, context)
    if not business_acl_allows(principal, request.resource):
        return HTTP_403_OR_404_BY_POLICY

    return ALLOW
```

**Pseudocode is not a library implementation.** Real systems still need to validate response JSON, `token_type`, client binding if present, TLS, cache TTL, and issuer selection; most importantly, **never let a branch lacking evidence fall through to `ALLOW`**.

### Why check issuer/audience before scope?

A scope from an issuer untrusted by the RS or a token meant for another API **grants no permissions** on the current API. Check ordering limits cross-token misuse, while expiration and `active` can be checked early to drop invalid requests.

## 18. TypeScript example: checking `exp` independent of real clock

A small function can support time-boundary unit tests. It checks only **the trusted deadline**, without replacing introspection and authorization:

```typescript
type ExpirationResult =
  | { kind: "valid_for_now"; secondsRemaining: number }
  | { kind: "expired" }
  | { kind: "invalid_exp" };

function checkTrustedExpiration(
  expSeconds: unknown,
  nowSeconds: number,
): ExpirationResult {
  if (
    typeof expSeconds !== "number" ||
    !Number.isSafeInteger(expSeconds) ||
    expSeconds < 0
  ) {
    return { kind: "invalid_exp" };
  }

  if (!Number.isFinite(nowSeconds)) {
    return { kind: "invalid_exp" };
  }

  if (nowSeconds >= expSeconds) {
    return { kind: "expired" };
  }

  return {
    kind: "valid_for_now",
    secondsRemaining: expSeconds - nowSeconds,
  };
}

// exp = 1000 seconds, no skew/leeway in this example.
checkTrustedExpiration(1000, 999);  // valid_for_now
checkTrustedExpiration(1000, 1000); // expired
checkTrustedExpiration(1000, 1001); // expired
checkTrustedExpiration("1000", 999); // invalid_exp
```

A project can add a **clock abstraction** to inject `nowSeconds` and avoid depending on system time in unit tests.

**Never apply `Math.abs(now-exp) < 30` to allow tokens**: that can accept arbitrarily expired tokens. If leeway exists, define exact rules and only after checking verified sources, `active`, and security policy.

### Standalone cache TTL function

```typescript
function safePositiveCacheTtlSeconds(
  expSeconds: number,
  nowSeconds: number,
  policyMaxSeconds: number,
  safetyMarginSeconds = 1,
): number {
  if (
    !Number.isFinite(expSeconds) ||
    !Number.isFinite(nowSeconds) ||
    !Number.isFinite(policyMaxSeconds) ||
    policyMaxSeconds <= 0
  ) {
    return 0;
  }

  return Math.max(
    0,
    Math.min(
      policyMaxSeconds,
      expSeconds - nowSeconds - safetyMarginSeconds,
    ),
  );
}

safePositiveCacheTtlSeconds(1000, 995, 60, 1); // 4
safePositiveCacheTtlSeconds(1000, 999, 60, 1); // 0
safePositiveCacheTtlSeconds(1000, 1000, 60, 1); // 0
```

**Limitations:** This function calculates TTL given a trusted `exp`; the system must also obey cache directives/AS policy, verify issuer/RS caller, clocks, expiry, and invalidation. The function does not by itself prove the token is `active:true`.

## 19. Security mistakes when handling expired tokens

### 19.1. Checking only whether the token exists in the database

```text
if token_store.has(token):
    allow()
```

Wrong: records may remain for audit/cleanup past expiration, or be marked revoked. Status, time, and full policy must be checked.

### 19.2. Caching `active:true` longer than remaining lifetime

```text
cache.set(token, introspection_info, ttl=1_hour)
```

If the token only has 20 seconds left, the cache could accept it for nearly an hour. Trim TTL by `exp` if present, or use an AS contract requiring frequent verification.

### 19.3. Trusting client-declared `expires_in`

```text
if request.header["X-Expires-In"] > 0:
    allow()
```

This is caller-controlled input, not trusted AS metadata. Never use it to grant access.

### 19.4. Flipping expired tokens to active when the AS fails

```text
if introspection_timeout:
    return {"active": true}
```

This is fail-open: AS disconnects turn into auth bypasses. Do not grant access without valid cache evidence.

### 19.5. Classifying every verification error as "token expired"

```text
except AnyException:
    return HTTP_401_INVALID_TOKEN
```

Can trigger login/refresh loops when the AS is genuinely down. Separate inactive/expired tokens from network errors, RS–AS credential errors, and response schema errors. **Deny access** in both, yet operational signals and HTTP codes must match.

### 19.6. Assuming decoded/signature-verified tokens are always unexpired

A JWT with a valid signature whose `exp` has passed must still be rejected. An opaque token successfully decrypted/loaded by a BFF from its storage **does not prove it remains active at the AS**.

### 19.7. Relying on cron jobs to delete expired tokens

```text
if cleanup_job_removed_record:
    deny()
else:
    allow()
```

Delayed cleanup from load or database failover must never extend lifetimes. Expiration must be checked in the **verification path**, not solely in a cleanup job.

### 19.8. Rounding and wrong timezones

If `exp` is stored in Unix seconds, clients/RSs must not read milliseconds or parse local timezones causing lifetimes to stretch by hours. Have **schemas and validation** for all timestamps.

## 20. Comparing expiration of opaque tokens and JWTs

| Criterion | Opaque access token | JWT access token |
|---|---|---|
| RS directly reads trusted deadline from token? | **Generally no**, token is not self-describing to RS | Can read `exp` claim, but only trust after verifying signature/profile |
| Source of validity | AS/introspection and trusted metadata | Local signature/claims, sometimes with state checks |
| How AS reports expired token | `active:false` per RFC 7662 | Not necessarily via introspection; RS compares `exp` |
| Needs synchronized clocks? | Yes, especially when RS uses `exp`/cache deadlines | Yes, to evaluate `exp`/`nbf` |
| Revocation before `exp` | AS can return `active:false` when RS re-queries | Valid signature does not see revocation; needs extra mechanism |
| Caching results | Introspection cache needs TTL fitting `exp` and revocation | JWKS/policy cache must fit; never cache access past `exp` |
| When verification unavailable | AS timeouts can produce **unknown** outcome | Missing trusted keys or valid config can also prevent RS verification |
| Scope/audience checks | Mandatory per policy | Mandatory per policy |

**Do not accept a JWT because an unverified payload contains `exp`.** Attackers can put future `exp` values inside a forged JWT string.

**Do not accept an opaque token because it has an `opq_` prefix or looks the right length.** Only trusted verification results provide state evidence.

## 21. Monitoring: measuring expired tokens rejected accurately

Useful metrics:

| Metric or log event | Interpretation |
|---|---|
| `auth_invalid_token_total` | Tokens rejected by RS |
| `auth_expired_token_total` | Cases with trusted evidence token expired |
| `auth_revoked_token_total` | Cases with separate evidence token was revoked; never infer blindly from `active:false` |
| `introspection_active_false_total` | AS returned inactive; **does not default to expired** |
| `introspection_unknown_total` | RS reached no conclusion due to timeout/5xx/schema/credential |
| `introspection_cache_hit_ratio` | Measures cache utilization |
| `introspection_cache_expired_entry_total` | Entries evicted due to TTL or token deadline |
| `as_rs_clock_skew_seconds` | Clock/time-source offset across the system |
| `token_refresh_success_total` | Successful refresh token grants |
| `token_refresh_invalid_grant_total` | Rejected refresh tokens/grants |
| `authorization_dependency_error_total` | AS/KMS/DB errors preventing verification |
| `revocation_detection_delay` | Time to observe revocation at RS |
| `token_post_exp_acceptance_total` | Any request permitted **after verified expiration** — critical alert |

An AS returning `active:false` typically **does not disclose the reason**; the RS should not assign all cases to `auth_expired_token_total`. If expiration-cause metrics are needed, the AS can measure them internally where true state resides, without necessarily exposing them externally.

### Do not log tokens to investigate

**Never log raw bearer tokens**, refresh tokens, full `Authorization` headers, `Cookie`s, client secrets, or introspection responses containing excessive PII. Use request IDs, verified client IDs/issuers, error categories, controlled token fingerprints, and timestamps.

Safe event log example:

```json
{
  "event": "api_token_rejected",
  "route": "GET /orders/{id}",
  "reason": "verified_inactive",
  "issuer": "https://auth.example.com",
  "request_id": "req-m82ax",
  "timestamp": "2026-12-05T03:10:00Z"
}
```

Do not log `reason="expired"` when you only received `active:false` without cause evidence. This distinction keeps audits accurate.

## 22. End-to-end scenario: Orders API and expiration boundary

Suppose:

- AS: `https://auth.example.com`.
- RS: `https://api.example.com/orders`.
- Token T has `orders:read`, Orders API audience.
- AS issued T at 10:00, expiring at 10:10.
- RS positive introspection cache at most 30 seconds, capped by `exp`.
- BFF keeps access tokens server-side and has a refresh token if issued.

### Scenario A: request before expiration

**10:09:30** — BFF sends T. RS introspects, receives `active:true` and full metadata. RS checks `exp`, audience, scope, and order permissions, allowing if all pass. Cache retains at most 30 seconds, never exceeding the verified deadline.

### Scenario B: request right near expiration

**10:09:59** — BFF sends T. Introspection returns `active:true` with `exp=10:10:00`. RS has only ~1 second left to accept and may choose **not to cache** due to safety margin. If a new request arrives past the boundary, RS must reject.

### Scenario C: request exactly at expiration

**10:10:00** — Token T has reached `exp`. Without leeway per contract, AS returns `active:false` or RS detects `now >= exp` from trusted metadata. RS returns **401 `invalid_token`** without running business logic.

### Scenario D: valid BFF refresh

The BFF has an unexpired refresh token bound to the right client/grant. It calls the token endpoint, receives T2, and uses T2 for new requests. RS verifies T2 independently; issuing T2 **does not extend old T**.

### Scenario E: AS disconnects right at expiration

RS cache still holds T's metadata, yet the deadline has passed. **Do not use that entry.** RS lacks fresh verification evidence: rejects and classifies dependency error when needed. Do not use a valid cookie/session to permit T.

### Scenario F: token revoked early

AS revokes T at **10:07**. Despite the 10:10 deadline, RS must reject once revocation is observed via introspection/invalidation, potentially with cache lag. This is **revocation** policy, not natural expiration.

### Scenario G: unexpired token with wrong audience

BFF sends an unexpired token meant for Billing API to Orders API. RS rejects even though `exp` has not passed. Remaining lifetime **does not prove the token is used on the right resource**.

## 23. Expiration boundary test suite

Test suites should use **fake clocks** or clock abstractions, without depending on long `sleep`s and test machine clocks. Verify both the response and **no business side effects**.

| # | Scenario | Expected result |
|---:|---|---|
| 1 | Unexpired opaque token, AS returns `active:true` | RS proceeds to check aud/scope/ACL |
| 2 | Opaque token at exact expiry, AS returns `active:false` | Reject 401 |
| 3 | Token expired 1 second ago, AS returns `active:false` | Reject |
| 4 | Token expired hours ago, record still in DB | Not accepted |
| 5 | Nonexistent token, AS lookup succeeds | `active:false`, RS rejects |
| 6 | Token revoked before `exp` | Rejected once revocation state is verified |
| 7 | `now = exp - 1`, no leeway | Time check passes |
| 8 | `now = exp`, no leeway | **Expired** |
| 9 | `now = exp + 1`, no leeway | **Expired** |
| 10 | `exp` in seconds, RS uses Date.now milliseconds directly | Test catches unit bug |
| 11 | `exp` is string `"1924992000"` under numeric contract | Reject bad schema, do not auto-coerce |
| 12 | `exp` is `null`/invalid | Do not use as expiration evidence |
| 13 | AS returns `active:true` without `exp`, contract allows | Use `active` per contract and conservative cache |
| 14 | AS returns `active:true` without `exp`, contract mandates deadline | Do not grant access |
| 15 | AS returns `active:"true"` | Do not grant access due to wrong type |
| 16 | AS returns `active:false` with future `exp` | Reject as inactive; never use exp to override |
| 17 | Cache `active:true` TTL 60s while token has 5s left | TTL capped by expiration |
| 18 | Positive cache retains key past `exp` due to late eviction | RS still checks deadline and rejects |
| 19 | Positive cache expired, AS timeout | Fail closed, do not use stale by default |
| 20 | Positive cache unexpired, AS currently failing | Use only within TTL/policy and check policy |
| 21 | Negative cache `active:false` has bounded TTL | Never hold negative forever if system has issuance races |
| 22 | AS 5xx yet RS writes negative cache as expired | Test catches misclassification |
| 23 | AS introspection returns 401 due to bad RS credentials | Do not conclude client token expired |
| 24 | AS DB timeout during lookup | Do not return `active:true` or `active:false` as verified |
| 25 | AS/RS clock skew of a few seconds | Obeys small leeway/contract, raises drift alert |
| 26 | Abnormally large leeway | Config blocked or alerted |
| 27 | AS already returned `active:false`, RS tries leeway | **Must not** allow |
| 28 | `nbf` in future and `exp` not yet reached | Reject token not yet valid |
| 29 | `iat > exp` in mandatory metadata | Reject contradictory time data |
| 30 | Active, unexpired token, wrong issuer | RS rejects |
| 31 | Active, unexpired token, wrong audience | RS rejects |
| 32 | Active, unexpired token, missing scope | RS rejects per scope |
| 33 | Active token, sufficient scope, no permission on order | RS rejects ACL |
| 34 | Browser/BFF session unexpired yet access token expired | Valid BFF refresh or stop; RS rejects old T |
| 35 | Refresh token unexpired, grant valid | AS may issue T2; token T1 is not extended |
| 36 | Refresh token expired/revoked | AS rejects; do not reuse T1 |
| 37 | Client loops infinitely with same token after 401 | Client enforces bounded retry/reauth policy |
| 38 | Request starts before exp, commits after exp | Handled per defined transaction policy |
| 39 | New request starts after exp | Reject |
| 40 | WebSocket/stream outlives expiration | Reauth/disconnect per defined policy |
| 41 | AS replication lag makes region B return stale active | Detect/measure consistency and revocation SLO |
| 42 | Introspection cache reuses across wrong issuer/tenant | Never reuse results cross-context |
| 43 | Expired token sent in `Authorization`, verbose logs | Redaction, no raw token leaked |
| 44 | BFF uses client-side `expires_in` to attach RS access | RS rejects permissions from unverified client metadata |
| 45 | Token has `exp` equal to 0 | Already expired, never grant access |
| 46 | Timestamp contains ambiguous timezone | Parser/schema rejects or converts by rule |
| 47 | AS outage and stale cache yet token past `exp` | Do not grant access |
| 48 | Sender-constrained access token missing proof | Reject even if token is unexpired |

**Mandatory negative check:** For expired token cases, verify the business handler **is never invoked**, no sensitive data is read, and no changes are committed even though the system successfully returned 401.

### Sample Given–When–Then

```text
Given:
  Orders API requires orders:read
  Token T was issued by the trusted AS
  Trusted exp for T is 1924992000
  RS uses a fake clock with now=1924992000
  No positive cache entry may bypass the expiration check

When:
  Client calls GET /orders/42 using Bearer T

Then:
  Resource Server rejects T as expired
  HTTP response is 401 with Bearer invalid_token challenge
  Business handler is not invoked
  Order data is not returned
  Raw T is not written to logs
```

## 24. Incident response: "Why was a token still accepted after expiration?"

When post-deadline token usage is discovered, prioritize identifying **time evidence and the source of acceptance**:

1. **Check token type:** Opaque or JWT? Did AS return `exp` in introspection?
2. **Determine actual timestamps:** Are AS `expires_at`/`exp` in UTC seconds or milliseconds?
3. **Compare clocks:** Do AS, RS, gateway, or DB have drift, wrong timezone, or NTP errors?
4. **Check RS code:** Is `now >= exp` enforced on every request?
5. **Check caches:** Was TTL trimmed by `exp`? Is there stale-on-error or cross-context cache key collision?
6. **Check multi-region:** Which AS returned `active:true`; are there stale replicas or differing lifetime policies?
7. **Check long jobs/streams:** Was access granted before the boundary and continued per policy, or did a new request actually exceed expiration?
8. **Check fallbacks:** Is there a branch returning active/allow on introspection timeout?
9. **Check BFF:** Were session/access tokens confused? Was an old token sent after refresh?
10. **Check audit evidence:** request IDs, AS/RS timestamps, token fingerprints, and redacted logs; avoid uploading raw tokens into general investigation tools.

### Remediation by layer

| Identified bug | Fix |
|---|---|
| Using milliseconds vs. seconds | Normalize NumericDate/epoch seconds, add unit tests |
| Positive cache exceeding `exp` | Fix TTL math and check `exp` during authorize |
| Missing `exp` check at RS when contract requires it | Add validation after trusted introspection |
| AS skipping expiration check before returning `active:true` | Fix introspection logic at source |
| Large clock drift | Fix time sync, alert on drift |
| Stale AS replicas or inconsistent token store | Improve consistency/replication and failover policy |
| Overly large leeway | Narrow policy and review threat model |
| BFF refresh race using old token | Single-flight, atomic token update, bounded retries |
| Fail-open on AS timeout | Fail closed, classify dependency errors |
| Streaming workflow lacking lifetime policy | Design periodic reauth/lease/stream cutoff |

## 25. Implementation checklist for rejecting expired tokens

- [ ] AS defines access token lifetimes by grant, client, resource, sensitivity, and policy.
- [ ] AS evaluates expiration during introspection; DB records remaining past expiry **must not be considered active**.
- [ ] RS trusts token state only from verified AS/sources, never inferring from opaque token strings.
- [ ] RS blocks missing/empty/malformed Bearer credentials before introspection or business handlers.
- [ ] `active` is read strictly as boolean; `active:false` rejects the token.
- [ ] When `exp` is in the contract, RS uses **exact Unix seconds** and rejects at/after deadline.
- [ ] Client-side `expires_in` is never used as final evidence at RS.
- [ ] Clear policy exists for `active:true` responses missing `exp`; never assign infinite validity.
- [ ] AS/RS clocks are synchronized and drift-monitored; any leeway is **small and finite**.
- [ ] Leeway never overrides AS-verified inactive/revoked results.
- [ ] Positive introspection caches have short policy TTLs, never exceeding trusted `exp`.
- [ ] RS does not rely solely on cache eviction to enforce token expiration.
- [ ] Cache keys isolate issuer/AS, tenant, RS identity, and audience/context.
- [ ] AS 5xx/timeout/401 introspection errors are never recorded as token-expired conclusions.
- [ ] When no unexpired cache exists and AS cannot verify, RS **denies access**.
- [ ] Expired tokens typically return **401 `invalid_token`** per RFC 6750; active tokens lacking scope may return 403.
- [ ] Responses do not leak raw tokens, unnecessary `sub`, or introspection credentials.
- [ ] RS still checks issuer, tenant, audience, scope, and ACL even when token is unexpired.
- [ ] BFF/client refreshes tokens **before** sending API requests if needed, per valid grant.
- [ ] RS never uses a client's refresh token to renew access tokens itself.
- [ ] Refresh tokens have separate lifetime, client binding, and rotation/revocation policies.
- [ ] Session/cookie lifetimes and token lifetimes are managed separately.
- [ ] Policy exists for long requests/WebSockets/streams crossing expiration.
- [ ] Fake-clock tests exist at `exp-1`, `exp`, and `exp+1`, clock drift, and seconds/ms conversion.
- [ ] Tests exist for near-expiry caching, AS outages, multi-region replica lag, and fail-closed behavior.
- [ ] Metrics separate verified inactive, verified expired, revoked, unknown, insufficient_scope, and AS failures.

## 26. Self-check questions

**1. When must a token with `exp=1000` be rejected if no leeway is applied?**

**Answer:** At `now=1000` or any time afterward. The exact comparison is `now >= exp`.

**2. Is an opaque token with `active:false` in introspection guaranteed to be expired?**

**Answer:** No. The token may be revoked, nonexistent, or not permitted for introspection. The RS must reject without claiming the cause unless the AS supplies that evidence.

**3. A client receives `expires_in=600`. Can it send `X-Expires-In: 600` to the RS to prove the token is unexpired?**

**Answer:** No. This is not RS-verified evidence; the client can tamper with the header. The RS needs AS state or trusted metadata/signatures.

**4. The AS returns `active:true` without `exp`. Must the RS reject every such token?**

**Answer:** Not in every architecture, because `exp` is optional in RFC 7662. However, the RS must have an AS contract ensuring `active` evaluated expiration and proper caching; if an explicit deadline is required yet missing, it must deny access.

**5. The RS caches token T for 30 seconds, yet T only has 3 seconds left before its deadline. Can the cache live the full 30 seconds?**

**Answer:** No if that cache is used to grant access past expiration. Trim TTL by trusted `exp` and safety margin, and check the deadline even on cache hits.

**6. The AS is unreachable and the RS has no unexpired cache. Should it return 401 `invalid_token` and tell the user to log in again?**

**Answer:** Not by default. The RS does not yet know whether the token expired. It must deny access while classifying the verification/dependency error, potentially returning 503.

**7. The access token expired while the refresh token remains valid. Who is responsible for requesting a new access token?**

**Answer:** The OAuth client/BFF per the appropriate grant and authentication method. The RS does not renew access tokens from a client's refresh token.

**8. A JWT has a verified valid signature, yet its `exp` is in the past. Can it be accepted?**

**Answer:** No. A valid signature does not make an expired JWT valid. The RS must check `exp` per profile and time policy.

**9. A token was verified at 10:09:59.9, the operation finished at 10:10:02, `exp=10:10:00`. Is this always an OAuth bug?**

**Answer:** Cannot be concluded mechanically. Policy is needed regarding when authorization is considered valid, operation type, and checkpoints/revalidation for long jobs. However, **new requests received after the token expired** must be rejected.

**10. Why can a token be rejected before `exp`?**

**Answer:** Because the token can be revoked by the AS, have the wrong audience/issuer, lack scope, be before `nbf`, or the principal lacks resource permissions. Expiration is one condition among many verification and authorization conditions.

## Key Takeaways

**Rejecting expired tokens is a mandatory security decision, independent of whether the client still holds the token string or the record remains in the database.** With opaque access tokens, the **Authorization Server** evaluates validity during introspection; the **Resource Server** uses only verified results, checks `exp` if present per contract, along with issuer, audience, scope, and business permissions. A token at or past its deadline **must not be used to grant new access**, aside from well-defined small clock-skew handling that never overrides inactive conclusions from an authoritative source.

**Caches must not extend lifetime**, `expires_in` only assists clients in scheduling usage, refresh tokens must go through the AS and never revive old tokens. When introspection fails, **do not call the token expired or accept it**: fail closed, separating dependency errors from `active:false` and HTTP 401 `invalid_token`. Good designs require synchronized clocks, TTLs honoring `exp`, boundary testing, long-request policies, and separate monitoring of expiration and revocation.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
