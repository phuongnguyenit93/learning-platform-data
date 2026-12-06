# The nbf Field

## 1. Why Care About `nbf`?

In OAuth 2.0, the **Authorization Server (AS)** issues an access token to a Client; the **Resource Server (RS)** receives the token when the Client calls an API. A token may have been **issued** yet **not yet reached the time at which it is permitted to be used**. The `nbf` (*not before*) field expresses that timestamp.

For example, a system prepares to grant access to a reporting API starting at 09:00. The AS issues an access token at 08:55 but attaches an effective start time of 09:00. If the token arrives at the API at 08:57, it **must not be accepted**, even though the token already exists, has not been revoked, and has not reached expiration.

For the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, we pay special attention to **opaque access tokens**: the RS cannot read `nbf` from the token string. The RS calls **OAuth 2.0 Token Introspection** per RFC 7662 so the AS confirms `active` status and, if provided by the AS, time metadata including `nbf`, `iat`, and `exp`.

This lesson focuses on **the `nbf` field in the introspection response** and answers design questions:

- What does `nbf` mean exactly and how does it differ from `iat` and `exp`?
- How does the AS return `active=false` when a token has not yet reached its valid time?
- Does the RS need to re-check `nbf` if it already received `active=true`?
- How do caching, clock skew, revocation, and introspection failures affect it?
- Can time boundaries be tested without loosening audience, scope, and access permissions?

> **Core principle:** An **issued** token is not necessarily **active**. The condition `now >= nbf` is part of the permitted time window; it **does not replace** checking `active`, `exp`, audience, scope, and business policy.

## 2. Definition According to Standards

RFC 7662 defines `nbf` as an **optional property** in the introspection response, containing a timestamp **before which the token must not be accepted for processing**, represented as a timestamp measured in **seconds since 1970-01-01T00:00:00Z UTC**.

Per RFC 7662:

- `nbf` is metadata **not required** to appear in every response.
- When returned, it expresses **the earliest valid start point for using** the token.
- `active` is the **required** field of the response, carrying a Boolean value.
- The AS evaluates `active` based on token state and its validity period, potentially along with other policies.

RFC 7519 (JWT) also defines the `nbf` claim meaning **Not Before**. For JWTs, the time value is a **NumericDate**. Although time semantics are similar, the trust path differs: JWTs require **verifying signature and claims**; opaque tokens require **verifying status via a trusted AS source**, typically introspection.

### 2.1. Related vocabulary

| Term | Meaning | Can it be inferred from opaque token string? |
|---|---|---|
| **`nbf` — Not Before** | **Earliest** time the token can be accepted. | **No**. |
| **`iat` — Issued At** | Time the AS issued the token. | **No**. |
| **`exp` — Expiration Time** | Time the token **expires**; at and after this point the token is not accepted. | **No**. |
| **`active`** | AS's assessment of whether the token is active per state/policy. | **No**. |
| **`expires_in`** | Access token duration announced by the AS to the Client upon issuance, **in seconds**. | **No**. |
| **`scope`** | Granted action scopes. | **No**. |
| **`aud`** | Target API/resource of the token. | **No**. |

**Important distinction:** `iat` only states *when the token was created*; `nbf` states *from when the token is accepted*. Do not assume the two timestamps are equal.

## 3. Time Window: `nbf`, `iat`, and `exp`

A typical case:

```text
AS phát token          Token bắt đầu hợp lệ          Token hết hạn
       |                        |                        |
       v                        v                        v
     iat                       nbf                      exp
08:55:00                   09:00:00                  09:05:00
       |---- Chưa được dùng ----|---- Được xét dùng -----|
```

Between `iat` and before `nbf`, the token has been issued but does not yet satisfy the time condition. From `nbf` until before `exp`, the token **may** be accepted if not revoked and all other policies are met.

**Boundary rules** without clock skew tolerance:

```text
time_window_valid =
    (nbf is absent OR now >= nbf)
    AND
    (exp is absent OR now < exp)

token_authorized =
    active == true
    AND time_window_valid
    AND issuer_is_trusted
    AND audience_matches_api
    AND required_scope_present
    AND business_permission_granted
```

The block above is a **mental model** for a complete contract, not a recommendation to ignore `exp` when missing: any field **mandatory under RS policy** must still be required. If the profile requires `nbf`/`exp` yet the response lacks them, the RS must not silently treat the condition as true.

### 3.1. Exact Unix timestamp example

Consider the following UTC timestamps:

| Field | Value | Interpretation |
|---|---:|---|
| `iat` | `1893456000` | 2030-01-01 00:00:00 UTC |
| `nbf` | `1893456060` | 2030-01-01 00:01:00 UTC |
| `exp` | `1893456360` | 2030-01-01 00:06:00 UTC |

At **00:00:59 UTC**, the token has not reached `nbf`. At **00:01:00 UTC**, the Not Before condition is met. At **00:06:00 UTC**, the token has expired.

```text
00:00:00  issued at (iat)
00:00:30  CHƯA hợp lệ vì now < nbf
00:00:59  CHƯA hợp lệ vì now < nbf
00:01:00  Đã tới nbf; tiếp tục kiểm active, aud, scope...
00:03:00  Trong cửa sổ thời gian, nếu không revoked
00:05:59  Trong cửa sổ thời gian, nếu không revoked
00:06:00  Hết hạn vì now >= exp
```

`exp - iat = 360` seconds, yet **the window in which the token can be used** after `nbf` is only **300 seconds**. Do not confuse the granted token duration with the active duration after Not Before when the token has delayed activation.

### 3.2. Time relationships that should not be assumed

- `iat = nbf` is common when a token is usable immediately, **not a mandatory identity**.
- `nbf > iat` means the token was issued before its effective time; sensible in scheduled workflows.
- `nbf < iat` does not automatically prove an attack; it can result from policy, migration history, or clock sources, yet requires an explicit AS contract.
- `nbf >= exp` produces no valid time window under standard window rules; the RS must reject if such metadata appears and report a contract error.
- `iat` does not substitute for `nbf`, and `expires_in` is not a Unix timestamp.

## 4. Example Introspection Response with `nbf`

### 4.1. Resource Server sends request

First, the Client sends the opaque bearer token to the API:

```http
GET /v1/reports HTTP/1.1
Host: reports-api.example.com
Authorization: Bearer opq_R72_example
```

The RS can call the configured AS RFC 7662 endpoint, authenticating itself with RS credentials:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_R72_example&token_type_hint=access_token
```

Bearer and Basic values in the example are placeholders, not real tokens/secrets. `token_type_hint` is only a token type hint; the AS must still verify the token. The RS never takes the introspection URL from arbitrary Client-supplied input.

### 4.2. When the token has reached `nbf`

Suppose the AS verifies at **2030-01-01 00:01:30 UTC**, the token is unexpired, not revoked, and complies with policy. The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "reports:read",
  "client_id": "reports-web",
  "token_type": "Bearer",
  "sub": "user-42",
  "aud": "https://reports-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893456000,
  "nbf": 1893456060,
  "exp": 1893456360
}
```

**Correct reading:**

1. `active=true` indicates the AS evaluates the token as active at inspection time.
2. `nbf=1893456060` indicates the token must not be used **before 00:01:00 UTC**.
3. `exp=1893456360` indicates the token must not be used **from 00:06:00 UTC onward**.
4. `aud` must match the Reports API identifier per RS configuration.
5. `scope=reports:read` must suffice for the endpoint.
6. The RS still checks permissions on **the specific report or tenant**.

The `nbf` field belongs to **optional** metadata, not defined as mandatory for every introspection response. When deciding to require `nbf`, the AS/RS teams must agree on it in the integration contract.

### 4.3. When the token has not reached `nbf`

Suppose the AS evaluates the token at **2030-01-01 00:00:30 UTC**. The token is not yet inside its validity window. A normal result can be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**The AS is not required to return `nbf` alongside `active=false`.** To limit information leakage, RFC 7662 recommends not providing extra metadata for inactive tokens. Therefore, the RS usually **cannot tell from this response** whether the token is waiting for its start time, has expired, was revoked, or does not exist.

**HTTP 200 + `active=false` is not an endpoint error.** It is a valid introspection response concluding the token is inactive. The RS rejects the access token; never turn `false` into temporary access.

### 4.4. When the endpoint fails

```text
AS timeout / TLS error / HTTP 5xx / response JSON sai schema
                           !=
                 {"active": false}
```

Infrastructure failure means **unable to verify the token**, different from the AS confirming the token is inactive. The RS must **fail closed**; it may return a service error such as `503` when lacking unexpired valid cache. Do not infer the token is waiting for `nbf` from a network error.

## 5. How Does `nbf` Affect `active`?

RFC 7662 requires the AS to report whether the token is active. This state depends on several factors, such as whether the token exists, is unrevoked, and is within its time window. `nbf` is part of that window when applied.

One can visualize internal AS logic:

```text
function determineActive(record, now):
    if record does not exist:
        return false
    if record.revoked:
        return false
    if record.notBefore is defined and now < record.notBefore:
        return false
    if record.expiresAt is defined and now >= record.expiresAt:
        return false
    if clientOrGrantIsDisabled(record):
        return false
    return true  // Còn phải thỏa những chính sách AS khác
```

This is pseudocode illustrating the **AS**, not a way for the RS to guess from the token string.

### 5.1. Two opposite mistakes

**Mistake A — checking only `exp`:** "The token hasn't expired so it can be used right away." If `nbf` is in the future, the conclusion is wrong.

**Mistake B — checking only `nbf`:** "It's past `nbf` so it must be valid." The token could be expired, revoked, wrong audience, or missing scope.

**Correct:** The RS requires `active=true` from trusted introspection, while also checking mandatory metadata and policies. If `active=true` yet `nbf` is clearly in the future and policy permits no leeway, this is a **contradictory response**: the RS must reject and log the anomaly, never self-correcting AS data.

### 5.2. If `nbf` does not appear

Absence of `nbf` in the response **does not prove** the AS does not apply a start-time restriction. The AS may have checked that condition when computing `active` without disclosing the metadata.

The RS needs one of two explicit contracts:

- **Rely on `active` for the not-before condition:** the AS commits to returning `active=true` only when the validity window is met. The RS still verifies other required fields.
- **Require `nbf` for independent checking:** the AS must return this field on active responses. If missing or invalid schema, the RS rejects and reports an integration error.

Do not add defaults like `nbf=0` or `nbf=iat` merely because parser code dislikes handling missing values. Those two choices can alter the meaning of AS policy.

## 6. Is `nbf` Required for Opaque Tokens?

**No.** RFC 7662 only requires `active` in the response. `nbf` is optional metadata.

| Situation | Appropriate assessment |
|---|---|
| AS does not issue delayed-activation tokens; introspection omits `nbf`. | RS can rely on `active` and contract-required metadata. |
| AS has delayed-activation tokens; introspection before `nbf` returns `active=false`. | RS rejects; does not need to know the exact reason. |
| AS returns `active=true` with `nbf` in the past or equal to now. | Proceed to check `exp`, issuer, audience, scope, and business permissions. |
| AS returns `active=true` with `nbf` in the future beyond policy leeway. | Reject and log contradictory response. |
| AS omits `nbf` despite RS contract requiring it. | Reject per contract; never synthesize a timestamp. |
| RS receives string `"1893456060"` instead of agreed number type. | Reject schema mismatch unless an approved compatibility rule exists. |

**Contract tests** between AS and RS should exist: not just "present or absent `nbf`", but also numeric type, unit, `active` state before/after the boundary, and impact of revocation.

## 7. Combining `nbf` with Issuer, Audience, and Scope

A token can only be accepted by the API if it satisfies **all**:

| Condition | Field/information | Why still needed even after `nbf`? |
|---|---|---|
| Trust source | AS/`iss` per contract | Tokens issued by another AS do not automatically have access to this API. |
| Token validity | `active=true` | The AS may have revoked or blocked the token. |
| Start time | `nbf` if present/required | A token not yet valid must not be accepted. |
| End time | `exp` if present/required | Expired tokens must not be reused. |
| Target resource | `aud` | A Billing API token must not be used at Reports API. |
| Action scope | `scope` | `reports:read` does not grant `reports:write`. |
| Business permission | Ownership/tenant/policy | Users may only view reports they are authorized for. |
| Sender constraint (if any) | mTLS/DPoP proof | Limits anyone holding the token from using it. |

For example, `active=true`, `nbf` passed, `exp` unexpired, and `scope=reports:read`, yet `aud=https://billing-api.example.com`. **Reports API must still reject** because the token is not intended for it.

Do not take `nbf` from `X-Not-Before` or self-sent Client parameters. Time conditions must come from a **trusted AS** or official verification contract, not self-declared caller data.

## 8. Checking `nbf` at the Resource Server

The RS should organize verification into two parts: **obtaining AS-confirmed information** and **applying API policy**.

```mermaid
flowchart TD
    A[Nhận request và Bearer token] --> B{Có token đúng dạng?}
    B -->|Không| X[401 invalid_token]
    B -->|Có| C[Đọc cache hợp lệ hoặc gọi AS introspection]
    C --> D{Kết quả introspection đáng tin?}
    D -->|Lỗi/timeout và không có cache| Z[Fail closed - lỗi dịch vụ]
    D -->|Có| E{active là Boolean true?}
    E -->|Không| X
    E -->|Có| F{nbf/exp và token type đạt policy?}
    F -->|Không| X
    F -->|Có| G{Issuer và audience đúng?}
    G -->|Không| X
    G -->|Có| H{Scope và quyền trên tài nguyên đủ?}
    H -->|Không| Y[403 hoặc 404 theo policy]
    H -->|Có| J[Cho thực hiện request]
```

### 8.1. Pseudocode with boundary checks

```text
function authorizeWithIntrospection(bearerToken, routePolicy):
    result = introspectOrReadFreshTrustedCache(
        bearerToken, routePolicy.trustedAuthorizationServer
    )

    if result.unavailable:
        return TEMPORARILY_UNAVAILABLE   // Không được cho qua

    metadata = parseStrictJsonObject(result.body)

    if metadata.active is not Boolean:
        return INVALID_INTROSPECTION_RESPONSE
    if metadata.active != true:
        return INVALID_TOKEN

    if routePolicy.requiresNbf and metadata.nbf is absent:
        return INVALID_INTROSPECTION_RESPONSE
    if metadata.nbf exists:
        if not isValidNumericDate(metadata.nbf):
            return INVALID_INTROSPECTION_RESPONSE
        if trustedNowSeconds() < metadata.nbf - allowedClockLeewaySeconds:
            return INVALID_TOKEN

    if routePolicy.requiresExp and metadata.exp is absent:
        return INVALID_INTROSPECTION_RESPONSE
    if metadata.exp exists:
        if not isValidNumericDate(metadata.exp):
            return INVALID_INTROSPECTION_RESPONSE
        if trustedNowSeconds() >= metadata.exp + allowedClockLeewaySeconds:
            return INVALID_TOKEN

    if both nbf and exp exist and metadata.nbf >= metadata.exp:
        return INVALID_INTROSPECTION_RESPONSE

    if not issuerAudienceAndTokenTypeAreAcceptable(metadata, routePolicy):
        return INVALID_TOKEN
    if not exactScopesAllowAction(metadata.scope, routePolicy.action):
        return INSUFFICIENT_SCOPE
    if not businessPolicyAllows(metadata, routePolicy.resource):
        return FORBIDDEN

    return AUTHORIZED
```

**Important note on leeway:** the expression in the example describes **policy-bounded tolerance**, not a suggestion that the RS should accept tokens early. For exact-time activation requirements, set `allowedClockLeewaySeconds=0`; if nonzero is allowed, evaluate the maximum early margin permitted. The AS must still return `active=true`; the RS must **never** use leeway to turn `active=false` into true.

Distinguish responses:

- **`401 invalid_token`**: token missing, inactive, wrong audience, or invalid for RS.
- **`403 insufficient_scope`**: token verified yet lacks sufficient scope/permission for the action.
- **`503` or equivalent service error**: AS introspection failed and RS has no valid active verification; this is not proof the token was revoked.

When there is a JSON/schema error in the response, the RS must **fail closed and log an integration error**, instead of coercing types to allow access.

### 8.2. Why not use `nbf` from the response alone?

Suppose the AS returns `active=false` yet metadata accidentally also contains a past `nbf`. If the RS only checks `nbf` and allows access, it has **bypassed the AS's active decision**. Whenever `active=false`, the RS rejects even if timestamps look reasonable.

## 9. Clock Skew and Time Units

The AS and RS can run on different machines, regions, and runtimes. Misreading units or skewed clocks causes `nbf` to be checked too early or too late.

### 9.1. Seconds or milliseconds?

The `nbf` field in an introspection response is expressed in **seconds since the Unix epoch**. Many runtimes provide time in milliseconds:

```javascript
// Ví dụ minh họa cách thống nhất đơn vị, không thay thư viện OAuth.
const nowSeconds = Math.floor(Date.now() / 1000);
const nbfSeconds = 1893456060;
const expSeconds = 1893456360;

const inTimeWindow = nowSeconds >= nbfSeconds && nowSeconds < expSeconds;
```

Do not compare `Date.now()` directly against `nbf` because that compares milliseconds with seconds. Do not turn `nbf` into an unspecified-timezone date string and compare using local time.

### 9.2. Clock skew tolerance

RFC 7519 allows JWT processors to apply a **small leeway** to handle clock skew on time conditions. With introspection responses, the RS can verify metadata per contract and apply corresponding tolerance **if security policy allows**. However:

- **The AS is the primary source** deciding `active` for opaque tokens. Never relax `active=false` to valid because the RS clock differs from the AS.
- For business rules forbidding access before an exact time (e.g., scheduled data release), enforce time controls at the **data/API source** or trusted time source with strict policy, rather than relying solely on wide leeway.
- Set leeway to an approved small number of seconds, monitor NTP/skew; never use several minutes "just to be safe" when error bounds are small.
- If `nbf` is far ahead of current time while introspection reports `active=true`, that is an integration/clock anomaly; reject per policy and alert.

**There is no mandatory leeway number for all systems.** It must be decided based on shortest valid lifetime, security SLA, and actual clock accuracy.

### 9.3. `nbf` and `exp` boundaries

Under strict conditions:

```text
now == nbf  -> đã thỏa Not Before
now <  nbf  -> chưa được dùng
now == exp  -> đã hết hạn
now >  exp  -> đã hết hạn
```

Hence the common phrasing is the **half-open interval `[nbf, exp)`**. The time window is only one of the conditions; a token can still be rejected even when `now` lies inside the window.

## 10. `nbf` and Introspection Caching: Special Case of `active=false`

Caching helps the RS reduce AS calls, yet status decisions before `nbf` require special caution.

### 10.1. Risk of caching `active=false` for too long

Suppose:

```text
00:00:00  AS phát token (iat)
00:00:30  RS introspect, AS trả {"active":false} vì chưa đến nbf
00:00:30  RS cache kết quả âm 120 giây
00:01:00  Đến nbf, token có thể trở thành active ở AS
00:01:10  Client gọi API lần nữa
00:01:10  RS vẫn trả 401 từ cache âm cũ
00:02:30  Cache âm hết hạn, RS mới kiểm tra AS trở lại
```

The token could be valid from 00:01:00 yet the RS keeps rejecting until 00:02:30. This is a **decision freshness bug** if the product requires permissions to start on schedule.

**The catch:** `active=false` responses usually **do not disclose `nbf`**, so the RS does not know when the state might turn true. Therefore, designs with future-activated tokens should:

- Not cache `active=false`, **or** negative-cache with a short TTL strictly bounded by product requirements.
- Have rate limiting and cache size controls so random tokens cannot exhaust resources.
- Not allow requests before `nbf`; when negative cache expires, re-introspect to get a fresh decision.
- Ensure the Client understands activation wait behavior via app/AS contract; discourage aggressive retry loops.
- Not guess the cause of `active=false` to bypass cache early; every new allow decision requires fresh proof.

### 10.2. Risk of caching `active=true`

Once the token is active, the RS can cache metadata for a bounded time. If the AS revokes the token or changes permissions, stale cache may continue allowing requests.

Illustrative TTL cap when metadata has valid `exp`:

```text
positive_cache_ttl = max(
    0,
    min(max_ttl_by_policy, exp - now - safety_margin)
)
```

Positive cache lifetime must align with **revocation latency** and never exceed expiration. If `exp` is not returned yet contract permits, the RS needs an independent conservative TTL and never caches indefinitely.

**Do not cache a shared `token → allowed=true` across all APIs.** Cache verified metadata partitioned by AS/tenant/introspection caller context and check **audience, scope, and object permissions** on every request.

### 10.3. Cache invalidation and race conditions

When the AS revokes a token, the AS can emit an invalidation event for the RS to evict cache. However, the following can happen:

1. RS sends introspection while the token is still active.
2. AS revokes the token and pushes an invalidation event.
3. RS deletes the old entry.
4. An old `active=true` response arrives late and is written back into cache by the RS.

Version/epoch, cache generation, or appropriate anti-race strategies are needed, combined with short TTLs as a final backstop. **`nbf` does not solve the revocation race**: those are two separate constraints.

### 10.4. Bounding cache by both start and end times

If the RS receives a trusted `active=true` response with `nbf`, before using metadata or caching, the RS must ensure `nbf` is already satisfied per policy. An entry with `exp` near expiration must not be kept longer just because `nbf` lies in the past.

When receiving `active=false`, the RS has no right to rely on an assumed `nbf` to flip negative cache into positive cache at some future point. **Only fresh introspection or trusted state evidence can permit the token.**

## 11. Choosing Issuance Timing: Use `nbf` or Issue "Just in Time"?

`nbf` is useful for delayed-validity mechanisms, yet not every scheduling problem should be solved with pre-issued tokens.

| Option | When suitable | Things to watch |
|---|---|---|
| **Pre-issue token, `nbf` in future** | AS explicitly supports inactive tokens and system has reason to prepare credentials early. | Protect token before activation hour, avoid prolonged negative caching, provide schedule info to Client. |
| **Issue token right before use** | Service can reliably call token endpoint when starting work. | Must handle outages, retries, clock skew, token acquisition bursts. |
| **Use business rules at RS** | Timestamp relates to access permission for a **specific report**, data version, or publication schedule. | Check object permission at execution time, do not rely solely on `nbf` as publication policy. |
| **Use appropriate scope/audience/consent** | Goal is restricting action or target API, not start hour. | `nbf` does not replace authorization policy. |

**Example:** a financial report is only published at 09:00. If the RS receives a token with `nbf=09:00`, that token still does not guarantee the report can be published at 09:00 to everyone with read scope. The RS needs **per-report** authorization and publication time policies. If publication is rescheduled, policy may have to change, without expecting all already-issued tokens to update themselves.

### 11.1. Does the Client know `nbf`?

Per RFC 7662, introspection is primarily intended for the RS or parties authorized by the AS; **normal Clients do not have permission to call the endpoint to read token metadata**. Standard token responses have `expires_in` but are not required to provide `nbf`.

If the AS issues tokens before effective time, the system should have a **separate application contract** so the Client knows the expected start time or uses just-in-time token acquisition. Never ask the Client to guess `nbf` from an opaque token and discourage the Client from polling the API continuously to "test whether it is active yet".

## 12. How Does `nbf` Relate to `expires_in`?

`expires_in` is a **duration** announced in the token response, typically seconds from when the AS creates the response; `nbf` is an **absolute timestamp** in token/introspection metadata.

Example token issued at 00:00:00:

```json
{
  "access_token": "opq_R72_example",
  "token_type": "Bearer",
  "expires_in": 360,
  "scope": "reports:read"
}
```

The AS applies `nbf=00:01:00`, `exp=00:06:00` in this example. Seeing `expires_in=360`, the Client knows the token expires in about 6 minutes, **not proof the token is usable immediately**. If used before 00:01, the AS can return `active=false` when the RS introspects.

**Do not use the formula `nbf = iat + expires_in`.** These two values serve different purposes. Never use `iat` as a substitute for `nbf`. When `nbf` is in the future, the actual usable window can be shorter than the duration from issuance to expiration.

## 13. `nbf` When Comparing Opaque Tokens with JWTs

Both JWT access tokens and opaque access tokens can carry a "not before" constraint, yet how the RS learns of it differs:

| Aspect | Opaque token + introspection | JWT access token |
|---|---|---|
| Receiving `nbf` metadata | AS may return `nbf` field in introspection response. | `nbf` claim may reside inside signed JWT. |
| Source authentication | RS uses trusted connection, introspection credentials, and AS response. | RS verifies signature with trusted issuer key and token profile. |
| Status decision | `active` is a mandatory signal in introspection. | JWT validator checks claims, no mandatory `active` if only offline check. |
| Time condition | AS usually enforces validity window; RS can also check `nbf` if returned. | RS checks `nbf` and `exp` in claims per profile/library. |
| Early revocation | Fresh introspection can receive `active=false`; cache creates delay. | JWT can still pass signature check until `exp` without denylist/online state. |
| Input security | Never read `nbf` from opaque string. | Never read `nbf` from unverified JWT payload to make access decisions. |

**A JWT with valid `nbf` is not automatically a valid API access token.** The RS must verify issuer, audience, expiration, JWT profile/type, signature, and scope. In particular, an OpenID Connect **ID token** is not an access token for the RS, even with `nbf`/`exp` and the same issuer.

If the system is migrating opaque ↔ JWT, test **the exact same `nbf` timestamp** on both branches, with clear leeway policies, avoiding one branch accepting early while the other rejects. Do not automatically fall back a JWT with an invalid signature to introspection as a verification bypass.

## 14. Common `nbf` Integration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating `nbf` and `iat` as the same. | Allows token early or rejects valid token. | Handle each field according to its semantics. |
| Checking only `exp`. | Token with future `nbf` gets used early. | Require `active=true`, check `nbf` when returned/per contract. |
| Checking only `nbf`, skipping `active`. | Revoked tokens can be accepted. | `active` is mandatory in the introspection model. |
| Treating `active=false` as permanently revoked token. | Negative cache too long, blocking tokens valid after `nbf`. | Do not guess reason; short or no negative cache TTL. |
| Accepting `"nbf":"1893456060"` as number unchecked. | Schema gets coerced arbitrarily and may cause time bugs. | Strict parser with agreed format. |
| Comparing `nbf` in seconds with `Date.now()` in milliseconds. | All tokens rejected or accepted at wrong time. | Convert units explicitly. |
| Allowing minutes of clock skew despite exact-hour activation need. | Token accepted early outside policy. | Small or zero leeway, synchronize clocks. |
| Trusting `X-Not-Before` header from Client. | Client alters valid hours itself. | Only use metadata from trusted AS. |
| Seeing `active=true` and skipping audience/scope. | Tokens from another API get accepted. | Check issuer, audience, scope, and object permissions. |
| Not distinguishing introspection error from `active=false`. | Semantically wrong 401, hides AS outages, or accidentally allows. | Fail closed, classify network/HTTP/schema errors separately. |
| Caching `token → allowed=true` on shared gateway. | Token used across wrong API/tenant. | Cache metadata by source, enforce per-route policy. |
| Using `nbf` to replace business calendar. | Reports/resources opened on wrong schedule. | Add time/permission controls in business logic. |

## 15. Test Matrix for the `nbf` Field

A test suite should verify both **actual AS responses** and **decisions at the RS**. Actively shift clocks in a controlled test environment or use clock abstraction, never altering production host clocks.

| Scenario | Data/state | Expectation |
|---|---|---|
| 1 second before `nbf` | `now = nbf - 1`. | Token not accepted under zero-leeway policy. |
| Exactly `nbf` | `now = nbf`. | Satisfies Not Before constraint; must still check `active` and other permissions. |
| 1 second after `nbf` | `now = nbf + 1`. | Satisfies start-time constraint. |
| Exactly `exp` | `now = exp`. | Token expired, not accepted. |
| `nbf` greater than `exp` | `nbf > exp`. | Response forms no valid window, must reject. |
| `nbf` equal to `exp` | `nbf = exp`. | No valid window; reject. |
| Before `nbf`, introspection | AS returns `{"active":false}`. | RS rejects; does not infer token was revoked. |
| At/after `nbf`, introspection | AS returns `active=true` and valid metadata. | RS can accept if issuer/aud/scope/permissions pass. |
| `active=true` yet `nbf` in future | AS response contradicts time policy. | RS fails closed, alerts. |
| Missing `nbf` | Optional field, contract does not require. | RS relies on `active` and other checks. |
| Missing `nbf` when contract mandates | Response missing field. | Reject and report integration error. |
| `nbf` is string | `"nbf":"1893456060"`. | Reject wrong type per strict schema check. |
| `nbf` is null/array/object | Invalid JSON shape. | Reject schema mismatch. |
| AS returns HTTP 5xx | No valid response yet. | Fail closed; use unexpired cache only when policy permits. |
| AS returns `active=false` due to revoked token | Whether `nbf` reached/passed is irrelevant. | Reject token. |
| Cache `active=false` before `nbf` | Negative cache TTL 120s, `nbf` arrives in 30s. | Identify activation delay; adjust cache policy. |
| Cache `active=true` near `exp` | Token 5s left, cache policy 30s. | Positive cache does not exceed expiration. |
| Wrong audience | `active=true`, `nbf` passed, `aud` is another API. | `401 invalid_token`. |
| Missing scope | `active=true`, `nbf` passed, insufficient scope. | `403 insufficient_scope`. |
| Invalid tenant | `active=true`, `nbf` passed, wrong tenant. | Reject per business/tenant authorization. |
| RS clock skewed | RS slow or fast by a few seconds vs. AS. | Per approved leeway policy; never ignore `active=false`. |
| Parallel JWT/opaque | Same Not Before semantics, two verification mechanisms. | Neither branch accepts early outside policy. |

**Boundary-second tests** should use injected clocks (dependency injection) or mocked time in AS/RS tests. Also test sending introspection right before `nbf` with the response arriving after `nbf`: if the response is `active=false`, the RS **must not flip it to true** because the clock at receipt has passed the mark; it must re-query the AS per policy.

## 16. Case Study: Scheduled Activation Token for Viewing Reports

**Hypothetical context:**

- Authorization Server: `https://auth.example.com`.
- Resource Server: `https://reports-api.example.com`.
- Client: `reports-web`.
- Scope: `reports:read`.
- Token: opaque bearer access token.
- AS issues token at **00:00:00 UTC**, `nbf=00:01:00`, `exp=00:06:00` on example date 2030-01-01.
- RS uses introspection and has a max positive cache policy of **10 seconds**.
- RS also checks tenant and report permissions.

### 16.1. When the Client calls the API early

At 00:00:30, the Client calls `GET /v1/reports/42`. The AS returns `active=false` because `nbf` has not been reached. The RS returns `401 invalid_token` or the unaccepted-token error code per the Bearer contract.

**Return no data**, even if the report exists and the Client holds the token string. Do not guess the status reason to disclose the activation schedule to unauthorized parties.

### 16.2. When start time arrives

At 00:01:05, the Client retries according to application schedule. The RS introspects anew; the AS returns `active=true` and metadata `nbf`, `exp`, `aud`, `scope`.

The RS checks:

1. Introspection response comes from trusted AS and `active` is exact Boolean.
2. `nbf <= now < exp`.
3. Audience matches `https://reports-api.example.com`.
4. Scope contains exact `reports:read`.
5. The user or Client has permission on report 42/that tenant.

Only after these checks does the RS return data.

### 16.3. Token revoked at 00:03:00

The AS revokes the token before `exp`. If the RS just cached `active=true`, it may take up to **10 seconds** or an invalidation mechanism to detect revocation. Passing `nbf` **does not help** detect revoke. The RS must have a cache policy matching the SLA and fail closed when lacking valid verification proof.

### 16.4. Limitation of the solution

If the report's own publication schedule is postponed from 00:01 to 00:10, the `nbf=00:01` token **cannot automatically update the business schedule**. The RS must still check the report's publication schedule. When the Client truly must not use a token before the new schedule, the AS must reconsider issuance/revocation and apply corresponding policy.

## 17. Self-Check Questions

**1.** How do `nbf` and `iat` differ?  
**Answer:** `iat` is when the token was issued; `nbf` is the earliest time the token is accepted. A token can be issued before it is allowed to be used.

**2.** Introspection at 08:59:59 returns `active=false` for a token with `nbf=09:00:00`. At 09:00:00, can the RS turn the cached response into `active=true`?  
**Answer:** No. An `active=false` response does not reliably disclose the reason and cannot be promoted to true by time calculation. Fresh verification or another trusted state mechanism is required.

**3.** A response has `active=true`, `nbf` passed, yet `aud` is the payments API, while the RS is the reports API. May the reports API accept the token?  
**Answer:** No. Right audience, scope, and business permissions are needed beyond time conditions.

**4.** At `now == nbf`, may the token be used?  
**Answer:** The Not Before condition is satisfied under strict rules; however, the token is only accepted if `active=true` and all other conditions pass.

**5.** The AS does not return `nbf` in an `active=true` response. Is this always an error?  
**Answer:** No. `nbf` is optional per RFC 7662. If the RS contract requires it, omitting the field is an integration error; otherwise, the RS relies on `active` and agreed policy.

**6.** Why should `active=false` not be cached for 5 minutes if the system uses future-activated tokens?  
**Answer:** A token can transition from inactive to active at `nbf`; long negative caching causes the RS to keep rejecting after the effective time.

**7.** A token has passed `nbf`, not reached `exp`, yet introspection times out. Can the RS accept the token?  
**Answer:** No, unless an unexpired cache exists per policy. An opaque string does not prove status on its own; the RS must fail closed.

## 18. Standards References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` and metadata in responses, including `nbf`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): semantics of `nbf`, `exp`, `iat` claims and NumericDate; clock skew tolerance for JWT verification.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization and access token issuance, `expires_in`, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how Clients send bearer tokens and `invalid_token`/`insufficient_scope` error codes.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens before expiration.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): how to validate JWT access tokens when comparing with opaque tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token protection practices, misuse prevention, and reducing bearer token risks.

**Takeaway:** `nbf` means **Not Before** — the token must not be accepted before a specific UTC timestamp. In an RFC 7662 introspection response, `nbf` is **optional metadata**, whereas `active` is a **required Boolean**. With opaque tokens, the Resource Server must rely on a **trusted AS**, check the `[nbf, exp)` window when appropriate data is present, and always verify **audience, scope, and business permissions**. In particular, **`active=false` before `nbf` must not be cached for too long or self-promoted to true**, and all verification failures must be handled **fail closed**.
