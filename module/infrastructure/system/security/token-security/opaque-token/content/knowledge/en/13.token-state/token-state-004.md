# Unknown State

In an OAuth 2.0 system, checking an access token does not always return a definitive result. A Resource Server (RS) may receive an opaque access token but **fail to contact the Authorization Server (AS)** to introspect; the AS may encounter an error reading its state store; the response may have an invalid schema; or the system may not yet know which permitted issuer the token belongs to. In such situations, the verification state at the RS is **unknown** (*undetermined*).

The topic **Unknown state** belongs to the **Token state** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. This lesson explains the boundary between *a token verified as active*, *a token verified as inactive*, and *insufficient evidence to conclude*. On that foundation, it presents how to handle RFC 7662 introspection, `scope`, `audience`, expiration, revocation, caching, and fault tolerance so **verification failures are not turned into authorization bypasses**.

> **Core point:** `unknown` **is not a standard value of the `active` field in RFC 7662**. It is an **internal state of the verification process** when the RS (or verification layer) does not yet have a reliable conclusion. For protected resources, `unknown` must **not grant access**; yet it also **should not be misrecorded as a revoked token**.

## 1. Distinguishing token state from token verification outcome

We need to answer **two different questions**:

1. **What is the true state of the token at the authoritative source?** For example: the token was issued, has not expired, and has not been revoked; the token has expired; or the token was revoked.
2. **Does the system handling the request have enough evidence to know that state?** For example: did the RS receive a trusted introspection response, or only a timeout error?

If the AS just marked a token as revoked, that is a true state of the token. But if the RS cannot connect to the AS and has no unexpired cache, the RS **does not yet know** whether revocation occurred. `unknown` describes **the RS's state of knowledge**, not proof that a new token was created with a special state named "unknown".

### Three-verification-outcome model

A system can define three internal outcomes:

| Internal outcome | Meaning | Access to protected resource |
|---|---|---|
| **`VERIFIED_ACTIVE`** | Trusted evidence exists that the token is active in the verification context | **Do not grant access immediately**; continue checking audience, scope, expiration, data permissions |
| **`VERIFIED_INACTIVE`** | Authoritative source confirms the token is inactive in the verification context, or a trusted disqualifying condition applies | **Deny token** |
| **`UNKNOWN` / `INDETERMINATE`** | Unable to reach a conclusion due to missing information or check failure | **Do not grant access**; treat as verification/dependency error when appropriate |

Enum names are chosen by the application; **OAuth 2.0 does not require using these three labels**. They help developers avoid confusing AS disconnection with a revoked-token result.

Example with token `T`:

```text
AS: Token T còn hiệu lực
RS: Gọi introspection -> timeout
RS: Không thể kết luận về T -> UNKNOWN

AS: Token T đã bị thu hồi
RS: Gọi introspection -> {"active": false}
RS: Đã có kết luận đáng tin cậy -> VERIFIED_INACTIVE

AS: Token T còn hiệu lực
RS: Gọi introspection -> {"active": true, ...}
RS: Đã xác minh trạng thái hoạt động -> VERIFIED_ACTIVE
RS: Vẫn phải kiểm tra audience, scope và quyền nghiệp vụ
```

**There is no "default to true" answer when unknown.** That is the difference between secure verification design and code that can be bypassed by a network failure.

## 2. What does RFC 7662 actually define?

For opaque access tokens, the RS typically calls **OAuth 2.0 Token Introspection** per RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_H6rWn8A2...&token_type_hint=access_token
```

The AS must authenticate and authorize the caller per contract. A successful response contains boolean **`active`**, such as:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "web-portal",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Or, for a token not considered active by the AS in the evaluation context:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**RFC 7662 does not standardize the following responses as token states:**

```json
{"active": "unknown"}
```

```json
{"active": null}
```

```json
{"status": "unknown"}
```

If an AS defines a custom extension returning such data, the RS needs a separate contract and **must not treat it as a standard response confirming an active token**. Under a standard RFC 7662 contract, a response missing `active` or returning `active` with the wrong type must be treated as a **protocol/verification error**, leading to the internal outcome `UNKNOWN` and **denying access**.

### `active: false` is not the same as `unknown`

`active: false` is a **conclusion from the AS** after the endpoint processed a valid request. It can correspond to a nonexistent, expired, or revoked token, or one outside the caller's inspection permissions. The AS has no obligation to disclose the detailed reason.

`unknown` arises when **no reliable conclusion is received**, such as timeouts, introspection auth errors, malformed responses, or missing state source for the AS to verify. None of those situations allow inferring whether the token is actually active or not.

| Observation at the RS | Internal verification outcome | Reason |
|---|---|---|
| HTTP 200 + valid `{"active": true}` | `VERIFIED_ACTIVE` regarding **state**, not yet a permission decision | Reliable response obtained, must check metadata next |
| HTTP 200 + `{"active": false}` | `VERIFIED_INACTIVE` | AS concluded inactive in the verification context |
| HTTP 200 + `{"active": "unknown"}` | `UNKNOWN` | Wrong data type per RFC |
| HTTP 200 + empty body or malformed JSON | `UNKNOWN` | No valid verification response |
| HTTP 401 from introspection | `UNKNOWN` for the token; RS–AS auth error | Token might still be active, RS does not know |
| HTTP 403 from introspection | `UNKNOWN` for the token; caller permission error | Need to fix RS permissions/config |
| HTTP 429 from introspection (if used by AS) | `UNKNOWN` | Rate-limited, no token state yet |
| HTTP 5xx or timeout | `UNKNOWN` | Network/AS/state store dependency failure |
| AS returns `active: true` but lacks API-required `aud` | **Insufficient evidence to grant access** | Do not equate active with right audience |

The last case requires distinguishing **token state** from **authorization decision**: the token may have been confirmed active by the AS, yet the RS still lacks enough information to allow using the token on the specific API. The system may report `INSUFFICIENT_VERIFICATION_DATA` internally, or use `UNKNOWN` at the authentication decision level by design, **but must never convert it into permitted access**.

## 3. Where does unknown appear in the opaque token lifecycle?

An opaque access token is typically a **reference token**: the AS links the token handle to metadata and state in a data store. When the RS needs to verify, it calls the introspection endpoint or uses an unexpired cache.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant I as AS Introspection
    participant S as Token Store
    C->>R: GET /orders + Bearer opaque token
    R->>R: Tìm cache introspection còn hạn
    alt Có cache hợp lệ
        R->>R: Dùng metadata đã xác minh
    else Cache miss
        R->>I: POST /introspect + xác thực RS
        I->>S: Tra cứu trạng thái token
        alt Kho trả trạng thái hợp lệ
            S-->>I: Metadata/token state
            I-->>R: active true/false
        else Kho timeout hoặc mất kết nối
            S--xI: Không có kết luận
            I-->>R: Lỗi dịch vụ/timeout
            R->>R: UNKNOWN, không cấp quyền
        end
    end
    R->>R: Nếu active hợp lệ, kiểm tra aud, scope, exp, ACL
    R-->>C: 200 / 401 / 403 / 503 theo kết quả
```

Common sources causing `UNKNOWN`:

| Cause category | Specific example | Handling approach |
|---|---|---|
| **Network between RS and AS** | Timeout, DNS failure, TLS handshake failure | Do not grant access; monitor dependency; bounded retries |
| **AS unavailable** | Introspection returns HTTP 503/500 | Do not assume token active; trip breaker and recover AS |
| **Token store failure** | Database unresponsive; read replica disconnected | AS returns dependency error, does not guess `active: false` |
| **RS–AS auth failure** | Client secret expired, invalid mTLS cert | Do not grant access; restore credentials or config |
| **Response contract error** | Wrong type for `active`, truncated JSON, missing contract-required field | Do not accept; alert deployment error |
| **Unable to identify trusted AS** | Opaque token arrives but RS has no trusted issuer to send introspection to | Reject request; check config/routing |
| **Unable to use cache** | Cache miss and AS disconnected; cache exceeded TTL | Do not use expired cache by default |
| **Distributed state divergence** | Introspection nodes return differing results due to replication lag | Investigate consistency, limit accepting stale state |

**Not every routing or config error needs to be labeled unknown.** For instance, if the API **knows for sure** the token's issuer is not in the allowlist, or the token lacks `Authorization`, there is grounds to reject immediately without calling the AS. Unknown is useful when **state cannot be determined**, not as a generic label for every denied request.

### Record not found differs from database unreachable

This is a critical point at the AS:

```text
lookup(token) -> NOT_FOUND_FROM_AUTHORITATIVE_STORE
    => có thể trả {"active": false}

lookup(token) -> DATABASE_TIMEOUT
    => lỗi dịch vụ; KHÔNG có bằng chứng token inactive

lookup(token) -> REPLICA_LAG_OR_UNCERTAIN_RESULT
    => cần chính sách nhất quán; không được kết luận active
       chỉ vì một replica thiếu dữ liệu
```

If a token was just issued and a replica has not received the record yet, returning `active: false` can cause a **false negative**. If a token was just revoked and a replica holds stale data, returning `active: true` can cause a **false positive**. The architecture must define the read source, consistency level, and revocation SLO; never assume replication is always instantaneous.

## 4. Why must unknown fail closed?

**Fail closed** means **not performing the protected action when valid verification evidence is absent**. This is the handling principle for `UNKNOWN` on APIs requiring OAuth access tokens.

Suppose an RS has the code:

```text
try:
    info = introspect(token)
except Timeout:
    info = {"active": true}
allow_if_active(info)
```

This is a severe security bug: **simply making the AS unresponsive** allows an invalid or revoked token to be accepted.

An appropriate way to handle it:

```text
try:
    info = introspect(token)
except Timeout:
    record_metric("introspection_timeout")
    return TEMPORARY_AUTHORIZATION_DEPENDENCY_ERROR

if info.active is not boolean true:
    deny_token()

# Chỉ tiếp tục khi info hợp lệ và còn đủ dữ liệu:
check_expected_issuer_and_tenant(info)
check_audience(info)
check_scope(info)
check_time_constraints(info)
check_resource_level_permissions(info)
```

When `UNKNOWN`, the system should **decline to execute the business operation**, though it does not necessarily tell the user **"token expired"** or **"user logged out"**. If the error is simply temporary AS unavailability, prompting the client to re-login repeatedly will not resolve the root cause.

### Fail closed does not always mean HTTP 401

| Context | Typically appropriate API code | Explanation |
|---|---|---|
| Client did not send access token | **401 Unauthorized** | No credential to authenticate |
| AS returns `active: false` | **401 Unauthorized** with `invalid_token` when appropriate | Conclusion reached that token is inactive |
| Token active but lacking scope | **403 Forbidden** with `insufficient_scope` when appropriate | Verified but insufficient permission |
| Token active but lacking permission on record | **403 or 404** depending on policy | Business authorization, may need to hide object existence |
| AS timeout/5xx, RS has no unexpired cache | **503 Service Unavailable** or equivalent dependency error | Token state unknown; not proof of bad token |
| RS introspection credentials failed | **503** or appropriate internal service error, with alert | RS–AS config/trust error, cannot conclude on token |
| Introspection response has invalid schema | **502/503** or equivalent dependency error | No valid verification information |

HTTP status codes must fit the API contract and how the system logs incidents. For example, if a protected endpoint requires a Bearer token and the client omits the header, the response can be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

If the token is valid but AS/RS finds insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

If AS times out on a cache miss:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_dependency_unavailable"}
```

**Do not return raw bearer tokens, introspection secrets, subject metadata, or internal system info** in error bodies. Do not return `invalid_token` for network failures if the RS has no evidence that the token is inactive.

## 5. How does unknown affect caching?

Introspection caching reduces how often the RS must query the AS, but increases the risk of using stale state when the AS revokes a token. It also changes how `UNKNOWN` is handled.

There are three scenarios:

1. **Unexpired `active: true` cache exists:** The RS can use the verified metadata per cache policy and continue checking audience, scope, expiration, and business permissions. Calling the AS again is not strictly necessary.
2. **No cache or cache expired:** The RS must introspect. If the AS fails, verification state is `UNKNOWN` and **access is not granted**.
3. **Expired cache exists:** stale metadata **does not automatically become valid evidence**. It may only be used if there is a specially evaluated, explicitly bounded *stale-on-error* policy that does not violate `exp`.

```mermaid
flowchart TD
    A["RS nhận opaque access token"] --> B{"Cache introspection còn hợp lệ?"}
    B -- Có --> C["Dùng metadata đã xác minh"]
    B -- Không --> D["Gọi AS introspection"]
    D --> E{"Nhận kết quả nào?"}
    E -- "active: true + schema hợp lệ" --> C
    E -- "active: false" --> F["VERIFIED_INACTIVE: từ chối token"]
    E -- "timeout/5xx/schema sai" --> G["UNKNOWN"]
    G --> H["Fail closed; không chạy nghiệp vụ"]
    C --> I["Kiểm tra issuer, audience, scope, exp, ACL"]
    I --> J["Cho phép hoặc từ chối theo chính sách"]
```

### Never cache errors as a token state

These items are **not equivalent**:

```text
{"active": false}   # Kết luận token không hoạt động từ AS
HTTP 503            # AS không trả được trạng thái
NETWORK_TIMEOUT     # Không có response
INVALID_JSON        # Không có response hợp lệ
```

If the RS writes a 503 error as an `active:false` cache entry, the system can **reject masses of valid tokens** after the AS recovers. That is an availability failure and corrupts revocation metrics.

Conversely, if the RS caches an `active:true` response infinitely and uses it when the AS fails, the system can **allow expired or revoked tokens**. Both approaches are wrong.

### TTL and time bounds

An illustrative formula when the AS returns a trusted `exp`:

```text
effective_ttl = max(0, min(policy_max_ttl, exp - now - safety_margin))
```

`policy_max_ttl`, `now`, and `safety_margin` must use consistent units (seconds), accounting for clock skew and transmission delay. If `exp` is missing, do not assume an infinite token; use a conservative TTL or do not cache per contract.

### Cache keys must be context-aware

When an AS supports multiple issuers, tenants, introspection clients, and audiences, cache entries cannot be shared arbitrarily across RSes. A secure cache key can include components:

```text
key = HMAC(
    cache_key_secret,
    token_bytes || trusted_issuer || tenant || rs_identity || policy_context
)
```

The illustrative formula must **encode components unambiguously** (for example with clear length/delimiter framing). Do not use raw bearer tokens as metric labels or logs. Configuring a secure fingerprint does not replace cache access control and does not mean metadata may be shared across all RSes.

### Positive cache and negative cache are two separate decisions

- **Positive cache** (`active:true`): may accept verified state within TTL, though it widens the revocation detection window.
- **Negative cache** (`active:false`): sometimes cached very briefly to reduce lookups of junk tokens; must consider the possibility of unpropagated newly issued state or changed information.
- **Errors/unknown**: normally must not be stored as token state results; a separate circuit breaker may reduce load on the AS, but a circuit breaker **does not grant access** and does not turn unknown into inactive.

## 6. Unknown and revocation detection latency

**Revoking a token** and **observing revocation at the RS** are two distinct events.

Suppose token `T` is active:

```text
10:00:00  RS introspect T -> active: true
10:00:00  RS cache kết quả 30 giây
10:00:08  AS ghi T đã bị thu hồi
10:00:12  AS khu vực khác chưa đồng bộ hoàn toàn
10:00:20  RS nhận request, cache còn hạn -> có thể vẫn cho phép
10:00:30  Cache hết TTL
10:00:31  RS gọi AS -> timeout => UNKNOWN => không cấp quyền
10:00:40  RS gọi lại AS -> active: false => VERIFIED_INACTIVE
```

At 10:00:31, **the true state at the AS is revoked**, yet the RS only knows **unknown** due to timeout. It still must deny the request; it must not claim to have received `active:false` evidence. Only when the AS recovers and returns a valid response does the verification state transition to `VERIFIED_INACTIVE`.

### Milestones to measure accurately

| Milestone | Meaning |
|---|---|
| `t_revoke_requested` | Revocation request received |
| `t_revoke_committed` | Revocation decision written at authoritative AS source |
| `t_visible_to_introspection` | Required AS endpoints see the new state |
| `t_cache_invalidated_or_expired` | RSes stop trusting old positive state |
| `t_rs_denies_access` | RS no longer permits requests from the token |
| `t_rs_knows_inactive` | RS has fresh `active:false` evidence, distinct from merely failing closed due to unknown |

If an RS denies a request due to timeout, `t_rs_denies_access` may arrive earlier than `t_rs_knows_inactive`. The two metrics differ in meaning. To publish a revocation SLO, define measurements for **token usability at the API** or **state propagation** rather than mixing both.

### Latency from replication and caching

A mental estimate:

```text
delay_to_observe_revocation
  ~= AS_write_and_replication_delay
   + remaining_positive_cache_TTL_at_RS
   + next_revalidation_delay
```

This is not a hard guarantee because of races, network failures, multiple RS instances, load fluctuations, and invalidation. A 10-second TTL **does not guarantee** every RS stops accepting a token within 10 seconds if the AS syncs slowly or the RS uses stale data.

## 7. Unknown says nothing by itself about scope, audience, and principal

A token may be confirmed active by the AS yet **lack attributes required to authorize** the current API. This is unlike a timeout failure, though the result is **still insufficient evidence to allow**.

Suppose the Orders API requires:

- Trusted issuer: `https://auth.example.com`.
- Audience: `https://api.example.com/orders`.
- Scope: `orders:read`.
- Subject/client permitted to view order `ord-42` and belonging to the right tenant.

AS returns:

```json
{"active": true}
```

This response may be valid under RFC 7662, yet **insufficient information** without an additional contract ensuring audience, scope, and principal. The RS must not invent defaults like `scope="*"` or assume an active token can be used at any RS.

### Layer-by-layer classification

| Layer | Possible outcomes | Decision |
|---|---|---|
| **Introspection transport/protocol** | Trusted response present / No valid response | If absent: `UNKNOWN`, do not grant access |
| **Token state** | `active: true` / `active: false` | If false: deny; if true: check next conditions |
| **Token applicability** | Issuer, audience, scope, time valid / invalid / missing data | Invalid: deny; missing required data: do not grant access |
| **Resource authorization** | Principal has permission / lacks permission | Grant access only if resource policy allows |

These layers are separated to avoid code like:

```text
if introspection_response.active:
    allow_everything()
```

### Safe decision pseudocode

```text
verify_and_authorize(token, request):
    if token is missing or malformed:
        return DENY_MISSING_CREDENTIAL

    result = get_valid_cached_introspection(token, trusted_context)

    if result is missing:
        try:
            result = call_authenticated_introspection(token, trusted_context)
        except TransportOrProtocolFailure:
            return UNKNOWN_DEPENDENCY_FAILURE

    if result.active is not boolean true:
        return DENY_INACTIVE_TOKEN

    if not metadata_has_required_fields(result):
        return DENY_INSUFFICIENT_VERIFICATION_DATA

    if issuer_or_tenant_mismatch(result, request):
        return DENY_WRONG_TRUST_DOMAIN

    if audience_mismatch(result, expected_resource):
        return DENY_WRONG_AUDIENCE

    if token_time_constraints_fail(result):
        return DENY_TIME_CONSTRAINT

    if required_scope_not_granted(result, request):
        return DENY_INSUFFICIENT_SCOPE

    principal = derive_principal_from_trusted_metadata(result)
    if not business_policy_allows(principal, request.resource):
        return DENY_RESOURCE_POLICY

    return ALLOW
```

This pattern is conceptual. In a real implementation, one must **distinguish `active:false` from error responses or missing `active`**, verify issuer and audience with verified data, handle time/clock skew properly, and not leak data via error messages.

## 8. How does unknown differ when checking JWT vs. opaque?

Opaque tokens and JWT access tokens have different common verification models:

- **Opaque + introspection:** RS queries AS when no unexpired cache exists. Unknown typically appears when introspection is unavailable, the response errors, or the RS lacks sufficient trust context.
- **JWT + local verification:** RS checks signature, issuer, audience, time, and token profile. If no suitable verification key exists, JWKS data is unavailable, or configuration is wrong, the RS can also **lack sufficient evidence** to accept the token; it must not default to allowing.

Do not conclude a JWT is valid merely by decoding its payload. Do not accept disallowed algorithms, arbitrary `kid`, or client-supplied JWKS URIs. If definitive proof exists that a JWT has an invalid signature or is expired, that is an **invalid token conclusion**, not unknown.

| Situation | Opaque + introspection | Locally verified JWT |
|---|---|---|
| Verification source temporarily unavailable | AS timeout can cause `UNKNOWN` | Failure to fetch required keys/policies can cause `UNKNOWN` at verification layer |
| Token has proof of expiration | AS returns `active:false`; or trusted time constraint | RS can reject directly via verified `exp` |
| Early revocation | AS can return `active:false` when RS re-checks | Signature verification does not know revocation; needs extra state |
| Behavior when unable to verify | Do not grant access | Do not grant access |
| Scope/audience/ACL | RS still checks | RS still checks |

Introspection **is not only for opaque tokens**: JWT access tokens can also be introspected if the system is designed that way. When adding online revocation checks for JWTs, the verification path can carry similar unavailable/unknown risks as opaque tokens.

## 9. Designing fault tolerance without turning unknown into allow

To reduce requests falling into `UNKNOWN`, do not just patch a line `if error then allow`. Improve **verification dependencies** and operational resilience.

### Solutions at the Resource Server

1. **Budgeted timeouts:** do not wait indefinitely for introspection; set timeouts matching API p95/p99.
2. **Bounded retries with backoff:** retry only likely transient errors, avoid retry storms or infinite loops.
3. **Circuit breaker:** when AS degrades, shed new connection attempts and fail fast; the breaker **does not validate tokens**.
4. **Connection pooling:** reduce TLS/connection establishment overhead per introspection.
5. **Unexpired cache:** reduce AS dependency for repeatedly used tokens; TTL matched to revocation requirements.
6. **Single-flight with context-aware cache key:** coalesce concurrent introspections for the same token if guaranteed not to mix issuer/tenant/RS.
7. **Rate limiting:** block junk tokens from causing introspection storms, protecting AS and RS.
8. **Monitoring:** classify timeouts, DNS/TLS errors, AS 401/403, 5xx, schema mismatches, cache misses, and unknown frequency.

### Solutions at the Authorization Server

1. **Multiple introspection instances** and load balancing/health checks with failover procedures.
2. **State store with appropriate durability and consistency** for issuing, revoking, and reading tokens.
3. **Separate token errors from storage errors:** do not return `active:false` on a lookup timeout.
4. **Manage client credentials and mTLS certificates** to prevent masses of RSes from being locked out when credentials expire.
5. **Minimize metadata in responses** and check permissions of each introspection caller.
6. **Control database load**, warm AS-side caches if any, monitor replication lag and revocation detection latency.
7. **Incident drills** for region loss, schema rollbacks, key rotation, connection exhaustion, and unpropagated newly issued tokens.

### Limits of "stale-while-error"

Sometimes operations teams want to serve data using stale cache when the AS fails. This cannot be treated as a harmless optimization. A token may have been revoked while the cache is stale; sensitive requests could be executed unauthorized.

If an organization **deliberately** accepts stale cache, it must clearly define which endpoints, stale limits, never exceeding trusted `exp`, auditing, mitigation plans, and risk approvers. For APIs modifying sensitive data, **fail closed** is usually the safer choice. Comply with HTTP caching directives and actual introspection contracts; never silently ignore `Cache-Control: no-store`.

## 10. Design example for Orders API

Suppose a system has:

- AS: `https://auth.example.com`.
- Orders API: `https://api.example.com/orders`.
- Scope required for `GET /orders/{id}`: `orders:read`.
- Opaque access token lives at most 10 minutes.
- Positive introspection cache at RS at most 15 seconds, never exceeding `exp`.
- When AS fails and cache misses: do not grant access, return temporary service error.

### Scenario A: valid token

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_v9F1Qm6...
```

AS returns:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "web-app",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

The RS checks issuer, audience, scope, expiration, and `user-123`'s permission on `ord-42`. Only when all conditions pass is access granted.

### Scenario B: AS confirmed token inactive

AS returns:

```json
{"active": false}
```

The RS rejects the token. This is `VERIFIED_INACTIVE`, not unknown.

### Scenario C: AS timeout

The RS calls introspection, receives a timeout; no unexpired cache exists. **Internal conclusion: `UNKNOWN`.** The RS must not access the order and can return `503 Service Unavailable`. Record the introspection error metric; do not claim the token was revoked.

### Scenario D: unexpired cache during AS failure

The RS has an `active:true` result still within TTL and the token has not exceeded `exp`. According to established policy, the RS may use the cached result **during its valid period**, while still checking business permissions. Once the cache TTL expires, do not auto-extend just because the previous request succeeded.

### Scenario E: insufficient metadata

The AS returns `{"active": true}`, without `aud` or `scope`, while the Orders API requires both. Token state was evaluated active by the AS, yet **the RS lacks sufficient evidence to grant access**. The RS must deny/log a contract error; never default to `orders:read`.

### Scenario F: inconsistent state across regions

AS region A just revoked the token, AS region B has not synced and still returns `active:true`. The RS may err if trusting the stale result; the issue is AS **freshness/consistency**, not a standard `unknown` response. Replication must be monitored and revocation verification designed to meet the SLO.

## 11. Separating unknown state from permission errors and client errors

A system can create a composite enum:

```text
REQUEST_OUTCOME:
  ALLOW
  DENY_MISSING_TOKEN
  DENY_MALFORMED_TOKEN
  DENY_VERIFIED_INACTIVE_TOKEN
  DENY_WRONG_AUDIENCE
  DENY_INSUFFICIENT_SCOPE
  DENY_RESOURCE_POLICY
  INDETERMINATE_INTROSPECTION_UNAVAILABLE
  INDETERMINATE_PROTOCOL_ERROR
  INDETERMINATE_INSUFFICIENT_METADATA
```

Specific names depend on the product. What matters is **never arbitrarily merging `INDETERMINATE` into `ALLOW` or `INVALID_TOKEN`**. Classification helps:

- **Clients know what to do:** expired tokens can trigger refresh/reauth; AS errors call for policy-based retry without looping user logins indefinitely.
- **Ops sees root cause:** a spike in timeouts differs from a spike in revoked tokens or missing-token requests.
- **Security audits stay meaningful:** unknown is a verification error; it does not prove an attacker used a revoked token or that a user had permission.
- **Revocation SLOs stay accurate:** distinguish requests blocked because they could not be verified from the RS observing an inactive token.

### Minimum observability and metrics

| Metric | Meaning |
|---|---|
| `introspection_request_total` | Number of requests RS sends to AS |
| `introspection_active_true_total` | Number of responses verified active |
| `introspection_active_false_total` | Number of responses verified inactive |
| `introspection_unknown_total` | Number of times no reliable conclusion was obtained |
| `introspection_unknown_by_reason` | Breakdown of timeout, TLS, 5xx, AS 401/403, schema, cache miss |
| `introspection_latency_p50_p95_p99` | Latency impact on API |
| `introspection_cache_hit_ratio` | Ratio of unexpired cache metadata usage |
| `as_token_store_error_rate` | AS state source error rate |
| `as_replication_lag` | Sync lag across regions/nodes |
| `revocation_detection_delay` | Delay for RS to stop accepting revoked tokens |
| `authorization_denied_by_scope_audience` | Distinguishes wrong scope/audience from verification errors |

Metric labels must not contain **raw bearer tokens**, client secrets, or unnecessary personal data. If events must be correlated across RS/AS, use a correlation ID or secure fingerprint/HMAC with proper access control and retention.

## 12. Test suite for unknown state

Tests must focus on **access denial decisions** and **proper error classification**, not just checking the response body.

| # | Input / scenario | Expected result |
|---:|---|---|
| 1 | Valid opaque token; AS returns `active:true` and full metadata | RS checks policy, allows if permissions match |
| 2 | Revoked token; AS returns `active:false` | Reject token with verified inactive conclusion |
| 3 | Nonexistent token, AS lookup succeeds | `active:false`; do not label unknown |
| 4 | AS returns HTTP 500 | `UNKNOWN`, do not grant access |
| 5 | AS returns HTTP 503 | `UNKNOWN`, do not grant access |
| 6 | Introspection timeout | `UNKNOWN`, do not grant access |
| 7 | AS TLS handshake/certificate check fails | `UNKNOWN`, do not bypass TLS |
| 8 | AS DNS or connection down | `UNKNOWN`, do not grant access |
| 9 | AS returns HTTP 401 due to wrong RS secret | `UNKNOWN` for token, separate RS–AS credential error |
| 10 | AS returns HTTP 403 due to insufficient caller permission | `UNKNOWN` for token, fix RS permissions |
| 11 | AS returns HTTP 429 | `UNKNOWN`, bounded retry/backoff |
| 12 | AS returns HTTP 200 with malformed JSON | `UNKNOWN`, do not accept |
| 13 | AS returns `{"active":"unknown"}` | `UNKNOWN` due to invalid schema, not treated as standard OAuth state |
| 14 | AS returns `{"active":"true"}` | Do not accept due to wrong type of `active` |
| 15 | AS returns `{"active":true}` missing required audience | Do not grant access due to missing evidence |
| 16 | AS returns `active:true`, wrong audience | Deny, do not confuse with AS error |
| 17 | AS returns `active:true`, missing scope | Deny due to insufficient scope |
| 18 | AS returns `active:true`, user does not own resource | Deny per ACL |
| 19 | Positive cache unexpired, AS currently failing | Per cache policy, still check aud/scope/ACL |
| 20 | Positive cache expired, AS times out | Unknown; do not use stale by default |
| 21 | Positive cache exceeds `exp` | Do not accept token |
| 22 | AS returns `active:false` after earlier positive cache whose TTL expired | Reject token, do not auto-extend cache |
| 23 | AS store times out yet AS code returns `active:false` | Detect classification bug, do not treat infra failure as true conclusion |
| 24 | Two AS instances return different results after revocation | Detect replication/freshness issue and unmet SLO |
| 25 | RS A introspects, RS B in another tenant uses wrong-context cache | Do not share metadata or permissions cross-context |
| 26 | AS recovers after timeout | New requests can verify again; unknown errors were not cached as inactive |
| 27 | Multiple requests hit cache miss simultaneously | Single-flight/load limiting, no introspection storm |
| 28 | Empty or missing token | Reject before introspection; do not label AS unknown |
| 29 | JWT with clearly invalid signature | Reject token, do not legitimize via fallback |
| 30 | JWT needs verification key while key source fails and no trusted cached key exists | Do not grant access; classify verification error properly |

Assertions must verify that **the business handler did not execute**, did not mutate data, and did not output protected information when the final outcome is `UNKNOWN`.

### Time-series incident testing

An integration test can run:

```text
1. AS phát hành token T cho Orders API.
2. RS introspect T -> active:true, cache 10 giây.
3. AS thu hồi T.
4. Ngắt mạng RS-AS khi cache đã hết hạn.
5. Gọi Orders API với T:
     expected: không cấp quyền; outcome=UNKNOWN.
6. Khôi phục mạng.
7. Gọi lại Orders API với T:
     expected: AS trả active:false; outcome=VERIFIED_INACTIVE.
8. Đối chiếu metrics:
     unknown không bị tính thành invalid_token hoặc successful_access.
```

This test only proves behavior for the simulated conditions. For a real revocation SLO, also measure AS replication lag, concurrent failures, distributed caches, and all RS instances.

## 13. Common mistakes

| Misconception | Correct understanding |
|---|---|
| "`unknown` is a third value of `active` in RFC 7662." | `active` is a boolean; unknown is an **internal state** when no conclusion exists |
| "No result means the token is definitely revoked." | Timeouts and 5xx do not tell whether the token is actually active or not |
| "No result means prioritize uptime and allow." | Violates fail closed, can open authorization bypasses |
| "When AS returns 401, the user's access token is invalid." | HTTP 401 from AS may be due to wrong **RS introspection credentials** |
| "Stale cache is always better than returning an error." | Stale cache may hold state of a revoked or expired token |
| "Having `active:true` is enough permission." | RS still checks issuer, audience, scope, time, and resource permissions |
| "Record not found means database error." | Authoritative not-found differs from timeout/failed query |
| "No audience data means token can be used everywhere." | Missing evidence must never default to granting access |
| "JWTs will never encounter an unverifiable state." | Verification keys/policies may be unavailable; never trust an unverified JWT |
| "Unknown must always return HTTP 401 to client." | Dependency errors usually fit 503 better; do not mislabel `invalid_token` |
| "One fail-closed denial proves AS saw the revocation." | RS may have denied merely because of unknown, not yet knowing token state |
| "Opaque tokens automatically revoke instantaneously." | Caching, state sync, and introspection errors create real limits |

## 14. Self-check questions

**Question 1.** The AS returns HTTP 200 with `{"active": false}`. Should the RS record `UNKNOWN` or `VERIFIED_INACTIVE`?

**Answer:** `VERIFIED_INACTIVE` in a trusted introspection context. This is a valid RFC 7662 state response, not a verification error.

**Question 2.** The RS calls introspection and times out, while the AS has actually revoked the token. May the RS claim to have verified the token as revoked?

**Answer:** No. The RS **does not know** the true state, so the outcome is `UNKNOWN` and it must not grant access. It can only verify inactive when trusted evidence or another disqualifying constraint exists.

**Question 3.** If `active: true` yet the AS omits `aud` while the API requires audience, what does the RS do?

**Answer:** Do not allow automatically. The active result is a first step, but the RS lacks required data to confirm the token is meant for that API. Equivalent verification contract or denial is required.

**Question 4.** When AS returns 503, the RS has an `active:true` cache valid for 8 more seconds. Must it return 503 for this request?

**Answer:** Not necessarily. If policy allows using **valid unexpired** cache metadata and the token has not expired, the RS may use that cache and continue checking scope/audience/ACL. Do not extend the TTL.

**Question 5.** The RS previously cached `active:true` but the cache expired 10 minutes ago. The AS is currently timing out. May the stale result be reused to maintain uptime?

**Answer:** No by default. Using stale requires a special bounded policy and explicit risk assessment; it cannot be used indefinitely, especially on sensitive endpoints.

**Question 6.** The AS queries the primary store and receives a valid not-found. Should the result be treated as unknown merely because the token previously existed?

**Answer:** If that is an authoritative and consistent result per contract, the AS can confirm the token is inactive. If the store is failing or replicas might be out of sync, distinguish cases lacking a reliable conclusion.

**Question 7.** The RS returns 503 on AS timeout. Is this a proper fail-closed "do not grant access" decision?

**Answer:** Yes, provided the RS actually blocks access to the resource. Returning 503 distinguishes verification service failure from an invalid token without proving the token was revoked.

**Question 8.** An API accepts a JWT without a suitable public key to verify its signature. Can it decode the payload and accept `scope`?

**Answer:** No. Unverified claims must not be trusted; valid keys, algorithms, and verification policies are required. If unable to check, do not grant access.

## 15. Design and operations checklist

- [ ] Clearly distinguish **token state at AS** from **verification outcome at RS**.
- [ ] Define `UNKNOWN` as missing trusted evidence; not a standard RFC 7662 `active` value.
- [ ] Check `active` as boolean type; do not coerce `"true"` or `"unknown"` into allow decisions.
- [ ] Separate HTTP 200 `active:false` from timeouts/5xx/401/403 caused by failed introspection calls.
- [ ] Endpoints requiring Bearer tokens block missing/empty tokens before querying AS and cache.
- [ ] When `UNKNOWN` and no unexpired cache evidence exists, RS **does not grant access**.
- [ ] Distinguish API error codes for invalid token/insufficient scope/dependency failure; do not force users to re-login due to AS outage.
- [ ] `active:true` responses still get checked against issuer/tenant, audience, scope, expiration, and business permissions.
- [ ] Mandatory metadata is defined via AS–RS contract; missing evidence does not default to sufficient permission.
- [ ] Positive cache has bounded TTL, not exceeding trusted `exp`; never silently use stale data.
- [ ] Do not cache timeouts/5xx as `active:false`; circuit breakers do not produce token conclusions.
- [ ] Cache keys distinguish issuer, tenant, RS/caller, and introspection policy; protect tokens and metadata.
- [ ] AS has a plan for database timeouts, replication lag, consistency, and token revocation.
- [ ] Measure `UNKNOWN`, `active:false`, cache hits, latency, 5xx, and revocation detection lag separately.
- [ ] Have tests for network failures, expired tokens, revoked tokens, malformed schemas, and wrong audiences.
- [ ] Do not log raw bearer tokens, introspection credentials, or unnecessary sensitive metadata.
- [ ] If using local JWT or sender-constrained tokens, signature/key/proof evidence must still be fully verified.

## Takeaways

**Unknown state is a limit on the system's ability to know, not an OAuth 2.0 standardized access token validity value.** For opaque access tokens, timeouts, AS errors, invalid introspection responses, unavailable state stores, or expired caches can leave the RS **unable to conclude** whether a token is active. In this situation, **denying access** is the safe decision; meanwhile, classify properly so unknown is not confused with a revoked token.

Good design does not aim to make `UNKNOWN` disappear by skipping checks, but rather **reduces the frequency of missing evidence** via reliable AS infrastructure, clear introspection contracts, TTL-bounded caching, replication control, proper timeouts/retries, and thorough observability. Even after verifying `active:true`, the Resource Server must still check scope, audience, expiration, and permissions on each resource.

**References:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
