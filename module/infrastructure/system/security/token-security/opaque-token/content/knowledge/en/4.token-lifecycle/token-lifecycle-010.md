# Tracking Token State

## 1. What problem does tracking token state solve?

In OAuth 2.0, an **access token** lets a Client call a protected API at a **Resource Server (RS)**. A token might be issued at 09:00, expire at 09:15, be revoked at 09:07, or become unsuitable because granted permissions changed. The RS needs to know **whether the token is still accepted at request time**, not merely whether the token was once issued.

"Tracking state" consists of two related yet distinct tasks:

1. **Authoritative state management** at the Authorization Server (AS): knowing which tokens were issued, are still valid, expired, revoked, or linked to a grant/Client that is no longer permitted.
2. **State observation and verification** at the RS: verifying the token on every API call; with opaque access tokens, the RS typically uses **token introspection (RFC 7662)** and may cache results for a controlled duration.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, token state is the foundation for managing **scope, audience, lifetime, revocation, caching, and fault tolerance**. A sound design must answer: *Is this token active? For which API, with what permissions? How quickly does the RS notice state changes? If the AS cannot be reached, how does the system respond?*

Distinguish three concepts:

| Concept | Question answered | Example |
| --- | --- | --- |
| **Token state** | Is the token still recognized by the AS under current policy? | Active, revoked, expired |
| **Token attributes/permissions** | Whom was the token issued to, which API, what permissions? | `client_id`, `sub` (if any), `aud`, `scope` |
| **Access decision** | Is the specific request allowed to execute? | Token is valid and permitted to read order #42 |

An "active" token state **is not enough** for the RS to accept every request. The RS must still verify audience, scope, and permissions on the specific resource.

## 2. Internal state and introspection results are not the same

The AS may use an internal state model to govern the token lifecycle. For example:

| Illustrative internal state | Meaning | What does the RS usually need to do? |
| --- | --- | --- |
| `ISSUED/ACTIVE` | Token issued, unexpired, not blocked by policy | Continue evaluating metadata and permissions |
| `NOT_YET_VALID` | Valid-from timestamp not reached yet, if `nbf` exists | Reject until eligible |
| `EXPIRED` | Expiration timestamp has passed | Reject |
| `REVOKED` | AS terminated validity before expiration | Reject once new state is observed |
| `DISABLED_BY_GRANT` | Associated grant or Client is no longer valid | Reject per AS policy |
| `UNKNOWN` | Token does not exist or is unrecognized | Reject |

**The state names above are only a design model, not a mandatory OAuth 2.0 standardized set of values.** An AS might not store an `EXPIRED` status in the database, instead deriving it by comparing `exp` against a trusted clock. A token can also be expired **and** revoked; representing it with a single status field loses information if not designed carefully.

With introspection per RFC 7662, the RS typically receives **`active: true` or `active: false`**, not the list of internal states above. The AS may return `active: false` when the token is no longer active, does not exist, or is not permitted to be disclosed as active to the introspecting party. Therefore **do not infer a specific cause from `active: false`**; detailed investigation info belongs in protected internal AS logs.

## 3. Token lifecycle from a state perspective

An access token can transition through the following general states:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Tới thời điểm có hiệu lực
    Issued --> Revoked: Bị thu hồi sớm
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi/khóa grant
    Issued --> Expired: Hết hạn khi chưa sử dụng
    Expired --> [*]
    Revoked --> [*]
```

Simplified diagram; the AS can issue tokens that are effective immediately, so `Issued` and `Active` do not necessarily have to be two separate stored states. A revocation event is a **policy-driven state transition**, whereas expiration is usually a **time-based condition**. Once time passes `exp`, a token must not "come back to life" simply by clearing a revocation flag.

**The refresh token lifecycle must be tracked separately.** Refresh tokens are used at the token endpoint to request new access tokens; they are not sent to the RS. When **refresh token rotation** is enabled, an old refresh token may transition to a "used" state and be invalidated after one successful exchange. Detecting reuse of an old token can cause the AS to revoke the entire *token family* or grant per policy.

### Example timeline

Suppose the AS issues opaque access token `otk_A` at 09:00, expiring at 09:15:

| Timestamp | Event at AS | What can the RS observe? |
| --- | --- | --- |
| 09:00 | Issues `otk_A` with `orders.read`, audience `orders-api` | Introspection can return `active: true` |
| 09:04 | RS introspects successfully, caches metadata for 20 seconds | Subsequent requests can use unexpired cache |
| 09:07 | Administrator revokes token at AS | New introspection will reflect state per AS contract |
| 09:07:05 | RS holds an unexpired `active: true` cache entry | May still accept if policy allows positive caching until TTL expires |
| After cache expires | RS re-introspects | Gets `active: false`, rejects token |
| 09:15 | Initial expiration passed | Token invalid due to expiration even if stored state hasn't been cleaned up |

This is a **hypothetical scenario** showing that state management at the AS and **state detection lag** at the RS are two distinct problems. To measure the exact moment a token is blocked after revocation, you need to know when the RS loaded cache and when cache expires; the entire timeline above must not be treated as an absolute guarantee.

## 4. What data should the Authorization Server manage?

With reference-style opaque tokens, the AS usually needs a trusted data source to map tokens to grants and metadata. An **illustrative internal** record:

```json
{
  "token_fingerprint": "digest-or-keyed-identifier",
  "token_type": "access_token",
  "issuer": "https://auth.example.test",
  "client_id": "orders-dashboard",
  "subject": "user-123",
  "audiences": ["https://orders-api.example.test"],
  "scopes": ["orders.read"],
  "issued_at": "2026-12-05T02:00:00Z",
  "not_before": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:15:00Z",
  "revoked_at": null,
  "grant_id": "grant-789",
  "state_version": 7
}
```

The fields and storage format above **are not an RFC 7662 schema**. Different ASs may use databases, distributed state stores, or other mechanisms. They illustrate important questions:

- **Identity and secrecy:** find the exact token with a secure lookup key, avoiding storing or logging raw bearer tokens when unnecessary. Tokens must be generated by a cryptographic random generator with sufficiently high unpredictability; a recognizable prefix does not make a token secure.
- **Time bounds:** `issued_at`, `not_before`, and `expires_at` help compute time-based state. Refresh tokens/grants may have absolute or inactivity lifetimes.
- **Issuance constraints:** `client_id`, subject (`sub` if any), `audience`, `scope`, associated grant, tenant, and applicable conditions.
- **Change events:** revocation timestamp, internal revocation reason, actor/source, state version; sufficient to investigate and prevent mutual overwrites.
- **Lifecycle linkage:** access tokens and refresh tokens belonging to a grant or a refresh-token rotation group may need to be invalidated together when policy requires.

The AS should not expose `token_fingerprint`, sensitive revocation reasons, or full internal data in default introspection responses. User identity, grant, or tenant data remains sensitive information to protect; store only what is genuinely needed for operations and auditing.

## 5. Introspection: how the RS queries the state of an opaque access token

With opaque access tokens, the RS **cannot read the token to assert for itself** expiration, scope, or state. A common pattern is calling the AS's **token introspection endpoint** over HTTPS, where the RS is authenticated and permitted by the AS to query.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: GET /orders/42 + Bearer opaque token
    R->>A: POST /introspect (token)
    A->>A: Kiểm tra token, thời gian, thu hồi, grant và chính sách
    A-->>R: active và metadata được phép công bố
    R->>R: Kiểm tra audience, scope và quyền trên đơn hàng 42
    alt Hợp lệ và có quyền
        R-->>C: 200 và dữ liệu được phép
    else Không hợp lệ hoặc thiếu quyền
        R-->>C: 401 hoặc 403 theo nguyên nhân
    end
```

**Illustrative** request with the RS authenticating at the AS:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-example-token&token_type_hint=access_token
```

The AS may return metadata for an active token, for example:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "iat": 1893455400,
  "exp": 1893456000
}
```

Or:

```json
{
  "active": false
}
```

In the example above, the integer timestamps are **illustrative Unix timestamps** and are unrelated to the `2026-12-05` timestamp in the previous example. Under RFC 7662, `active` is the most important field; other fields may be **absent** depending on token type and AS configuration. `token_type_hint` is only a hint to the AS; it must not be treated as proof that the token belongs to that type.

**Distinction note:** HTTP `200` from the introspection endpoint only means the RS received a protocol-compliant introspection processing response; if the JSON contains `active: false`, the token still must not be used. HTTP `401` at the introspection endpoint can indicate **the RS's own credentials** are invalid, completely different from the Client's token being inactive.

### Introspection access control

The introspection endpoint is a sensitive surface because responses can contain metadata about users, Clients, and permission scopes. The AS must protect it with TLS, RS authentication, queryable-information authorization, and restricting returned data. The RS should not send tokens to an introspection URL supplied by the Client; the AS URL must come from trusted configuration.

## 6. How the AS computes active state

Do not implement `active` simply as a `status == "ACTIVE"` lookup. The token must satisfy validity conditions at introspection time. Illustrative pseudocode:

```text
function introspect(token, authenticated_resource_server, now):
    require authenticated_resource_server được phép dùng endpoint

    record = lookup_token_securely(token)
    if record không tồn tại:
        return { active: false }

    if record.revoked_at != null:
        return { active: false }

    if record.not_before != null and now < record.not_before:
        return { active: false }

    if now >= record.expires_at:
        return { active: false }

    if grant/client/subject liên quan không còn hợp lệ theo chính sách:
        return { active: false }

    if resource_server không được phép truy vấn trạng thái token này:
        return { active: false }  # hoặc lỗi/giảm dữ liệu theo chính sách

    return {
        active: true,
        ...chỉ các metadata được phép trả cho resource_server
    }
```

Pseudocode describes logic, **not mandating how an AS must be implemented**. In a real system, checking audience, token presenter, session state, and security constraints may live at the AS, RS, or both. Crucially, **the contract between AS and RS must clarify what conditions `active` encompasses**. The RS must verify the constraints it is responsible for itself, never assuming `active: true` already verified all business permissions.

If the AS uses separate token and grant state tables, grant revocation must be accounted for when introspecting related tokens. An access token that once had an ACTIVE flag must not keep working if policy requires a revoked grant to invalidate those access tokens.

## 7. What must the Resource Server evaluate?

On the RS side, the flow must separate **token validity verification** from **request authorization**.

| Check | Example | If failed |
| --- | --- | --- |
| Trusted verification result | Introspection from trusted AS, `active: true` response | Reject token |
| Lifetime | `exp` not passed; cache does not exceed lifetime | Reject token |
| Issuer/trust | `iss`, if used, matches configured AS | Reject token |
| Audience | `aud` contains identifier `orders-api` per contract | Reject token |
| Scope | `scope` has `orders.read` for GET | Reject operation |
| Subject and Client | Information matches allowed context | Reject per policy |
| Data permissions | `user-123` is permitted to read order 42 | Reject operation |

For example, the RS requires audience `https://orders-api.example.test`. If a token is valid yet `aud` only contains `https://billing-api.example.test`, the RS **must reject**. If the AS/RS contract mandates `aud`, an introspection response **missing `aud`** is also insufficient evidence to accept. Similarly, a token with `orders.read` does not automatically grant permission to read orders of other accounts.

Checks like `iss`, `exp`, and `aud` depend on data supplied by the AS and the security contract; the RS must explicitly define how missing attributes are handled. Never infer that absent metadata means "unrestricted".

## 8. Caching causes RS-observed state to lag

Calling introspection for every request can create high latency and network load. RSs often cache introspection results, yet **cache is a snapshot of past verified state**, not real-time state at the AS.

Example:

```text
t0       AS: token đang active
t0       RS: introspect -> active: true; cache TTL = 30 giây
t0+5s    AS: quản trị viên thu hồi token
t0+10s   RS: vẫn có thể dùng cache active: true còn hạn
t0+30s   Cache hết hạn; RS introspect -> active: false
```

Without proactive invalidation, observed revocation lag depends on when the cache was written and actual TTL. **A 30-second TTL is only an example**, not an OAuth 2.0 requirement or a guarantee that every RS detects revocation in exactly 30 seconds.

A basic TTL policy:

```text
if introspection.active != true:
    reject

remaining_lifetime = exp - now      # khi AS cung cấp exp
cache_ttl = min(
    max_positive_cache_ttl,
    remaining_lifetime,
    other_policy_limits
)

if cache_ttl <= 0:
    reject

cache_positive_introspection(cache_ttl)
```

When `exp` is absent, the RS needs a clear policy with the AS: bound TTL conservatively or avoid caching if validity evidence is insufficient. On later requests, the RS must re-evaluate all conditions not "frozen" in cache, especially resource access policies that change over time.

### Cache keys and trust scope

- Cache keys must distinguish the token, **issuer/AS**, tenant, and RS or policy scope if those contexts alter the decision. An appropriate internal fingerprint/HMAC can be used to avoid storing raw tokens in logs or visible keys.
- Positive cache (`active: true`) must only be written from authenticated introspection responses. Never cache a network error response as if it were `active: true`.
- **Negative cache** (`active: false`), if used, should have a short TTL and clear policy. Never turn transient results or newly issued tokens propagating across regions into unintended prolonged rejections.
- Shared caches must protect data and access permissions; per-RS-instance caches may exhibit different revocation lags.
- When reliable revocation events exist, proactive invalidation or TTL reduction can be used, ensuring that mechanism is fault-tolerant; never assume caches updated synchronously everywhere.

## 9. Tracking expiration, revocation, and renewal are three different tasks

| Activity | Trigger point | Common impact on access token | What to track |
| --- | --- | --- | --- |
| **Expiration** | `now >= exp` | Token is no longer accepted | Rejection rate due to expiration, clock skew, Client late-renewal failures |
| **Token revocation** | Requested by user, Client, or admin; security rules | AS makes token inactive per policy | Revocation timestamp at AS and time when RS rejects |
| **Grant/session revocation** | Authorization withdrawn, account locked, permissions changed | May make multiple related tokens invalid | Scope of affected tokens/Clients/sessions |
| **Token renewal** | Client uses refresh token or requests a new token via corresponding grant | AS issues a **new token** | Whether old token remains valid, whether refresh token rotates |
| **Refresh token rotation** | Old refresh token is consumed and replaced by a new token | May affect refresh token family; does not automatically revoke all access tokens | Reuse of old tokens, races, and family revoke events |

RFC 7009 describes the token revocation endpoint for Clients to ask the AS to revoke tokens. The AS may apply policies revoking related tokens; verify the actual capabilities of the product in use. Never treat "Client deleted token from memory" as having invalidated copied tokens.

**Renewal does not extend the lifespan of the old access token itself.** With opaque access tokens, the new access token is a value that must be independently verified by the RS; never reuse the old token's introspection result for the new token. With JWTs, local signature and `exp` verification also do not automatically reflect early revocation without supplementary state mechanisms.

## 10. Synchronizing state changes in distributed systems

An AS may run multiple instances across multiple network regions. RSs may also have multiple independent caches. State must be updated and observed consistently enough to satisfy security requirements.

Scenarios to design for:

1. **Concurrent revocation and introspection:** a request may read old state right before the revocation transaction finishes. The system contract must define the effective timestamp and allowable lag bounds.
2. **Grant revocation with multiple access tokens:** link or check grant relationships so issued tokens are not missed.
3. **Concurrent rotation operations:** two refresh requests using the same refresh token must not both succeed if policy requires single-use. Update state **atomically**.
4. **Replication lag:** revocation state in region A may not yet have propagated to region B. Consider reliable read mechanisms, sync lag, and acceptable staleness limits.
5. **RS misses invalidation event:** when receiving events via queue/pub-sub, have recovery mechanisms or a ceiling TTL so caches do not last indefinitely.
6. **Clock skew:** time-based expiration decisions require clock sync and reasonable skew policy; never arbitrarily allow expired tokens.

An illustrative coordination model:

```mermaid
flowchart TD
    A[Quản trị viên thu hồi quyền] --> B[AS cập nhật trạng thái có thẩm quyền]
    B --> C[Kho trạng thái token/grant]
    B --> D[Sự kiện thu hồi có xác thực]
    D --> E[RS xóa cache liên quan]
    C --> F[Introspection đọc trạng thái mới]
    F --> G[RS nhận active false]
    E --> F
    G --> H[Từ chối token]
```

The diagram shows **one architectural choice**, not a mandatory OAuth requirement. Push events help shorten observation time but need authenticity and reliability protection; **unexpired introspection and TTL rules** remain fallback mechanisms.

## 11. Operational tracking: measuring state without leaking tokens

Tracking state does not mean logging raw bearer tokens. Both access tokens and refresh tokens hold credential value: anyone who obtains them can use them within permission limits and applicable conditions. Logs should record **events and protected correlation identifiers**.

### An illustrative internal event record

```json
{
  "event": "oauth.token.revoked",
  "occurred_at": "2026-12-05T02:07:00Z",
  "issuer": "https://auth.example.test",
  "token_ref": "hmac-fingerprint-redacted",
  "client_id": "orders-dashboard",
  "grant_ref": "grant-pseudonym",
  "reason_code": "USER_REVOKED",
  "state_version": 8,
  "correlation_id": "request-7f52"
}
```

The `token_ref` value is only a **symbolic example**, not a real algorithm or data. For telemetry, an HMAC of the token using a separately protected key can correlate events without exposing the token; design access control, retention, and key lifecycle. Never expose this record as an endpoint for Clients to query arbitrarily.

Useful event categories:

- **Token issuance:** success, policy blocks, associated grant/Client; never log token values.
- **Revocation:** who or which system requested it, effective time, revoked target type, sync result.
- **Introspection:** `active: true/false` counts, RS auth failure rate, AS errors, timeouts, and latency.
- **Cache:** hit/miss, effective TTL, invalidation successes/failures, count of expired cache entries rejected.
- **RS decisions:** rejections due to invalid token, scope, audience, or business policy; info returned to the Client should be helpful without leaking sensitive reasons.
- **Refresh tokens:** token rotation, reuse detection, concurrent requests, and grant/token-family lock events.

### Metrics to include on dashboards

| Metric | Meaning | Signal needing investigation |
| --- | --- | --- |
| `introspection_requests_total` | Verification traffic at AS | Sudden spike after cache misses or new RS deployment |
| `introspection_latency_ms` at p50/p95/p99 | Latency when RS queries AS | Rising p99 can slow down many APIs |
| `introspection_error_rate` | Connection errors, `5xx`, RS auth errors | RS unable to verify even though tokens may still be valid |
| `token_validation_denied_total` by reason group | Rejected request rate | Spikes after changing audience/scope, config, or revocations |
| `introspection_cache_hit_ratio` | AS load-shedding effectiveness | Drops when new tokens or RS instance counts rise |
| `revocation_propagation_delay_ms` | From AS revocation to RS stopping acceptance | Exceeds defined security SLO |
| `refresh_reuse_detected_total` | Detection of old token reuse | Possible replay or Client race/update bug |

Metric names above are **examples**. Avoid using tokens, `sub`, email addresses, or fingerprints as high-cardinality, leak-prone metric labels; if investigating individual cases, use a separately protected audit system rather than public dashboards.

## 12. Distinguishing "inactive token" from "unable to verify"

These two cases are very different:

- **Introspection has a trusted `active: false` response:** the token is not permitted to be used in that context.
- **Introspection unreachable, timed out, or malformed response:** the RS **does not know** whether the token is still active. Never turn an "unknown" state into "active".

Suggested handling table:

| Scenario at RS | Common safe handling | Operational meaning |
| --- | --- | --- |
| `active: true` and metadata/permissions sufficient | Allow request appropriately | Cache with bounded TTL if policy permits |
| `active: false` | Reject access token, usually `401 Unauthorized` | Do not disclose internal reasons to the user |
| Active token, yet lacking scope/record permission | `403 Forbidden` when appropriate | Distinguish permission errors from session errors |
| Wrong `aud`, expired, or missing mandatory data | Reject token | Check AS/Client and RS configuration |
| Introspection timeout/`5xx`; no valid cache | **Deny access**; may return `503 Service Unavailable` per contract | Verification infrastructure outage; alert needed |
| Unexpired positive cache exists and policy permits | May use valid cache | Accept committed staleness bounds |
| Positive cache TTL expired, AS still failing | Never self-extend TTL | Uphold security rules during outage |

Error handling needs bounded timeouts, connection pooling, bounded retries with backoff/jitter, concurrency limits, and mechanisms to prevent many requests from simultaneously introspecting one token on a cache miss. Uncontrolled retries can put even more pressure on an overloaded AS.

**Fail closed** is a mandatory principle when valid evidence is lacking. However, returning a service error instead of treating every timeout as a bad token helps Clients and operations avoid confusing system outages with users losing their sessions.

## 13. Incident investigation case: revoked yet API still returns 200

An organization requires that after revoking an employee's access, all RSs stop accepting the token within at most **10 seconds**. Operations observes:

| Illustrative timestamp | Event |
| --- | --- |
| 14:00:00 | RS-1 introspects token, gets `active: true`, caches with 30-second TTL |
| 14:00:05 | AS records grant revocation successfully |
| 14:00:12 | RS-1 still returns `200` for a request using the revoked token |
| 14:00:30 | Old cache expires, RS-1 introspects and receives `active: false` |

In a design without invalidation, this behavior **matches a 30-second cache TTL** yet **violates the 10-second revocation requirement**. The issue does not necessarily lie in the AS: authoritative state was updated, while the RS kept using an old snapshot.

A sound investigation procedure:

1. Check the **effective revocation timestamp at the AS** and token/grant links; confirm revocation committed successfully.
2. Check when the RS last introspected, what response was cached, effective TTL, and cache expiration time.
3. Inspect each RS instance, gateway, and cache tier; one instance may differ from another.
4. Verify issuer, audience, scope policies, and whether invalidation was sent/received successfully.
5. Tune TTL limits down to **stay within the appropriate revocation lag budget**, or add reliable invalidation; re-measure under load and failure conditions.
6. Verify the result with an end-to-end test, starting from revocation at the AS until the last time an RS still accepts the token.

If the 10-second budget covers network latency, state synchronization, clock skew, and multi-tier caches, **the TTL must leave room for those components**. Never set the TTL to exactly 10 seconds and assume the entire system meets a 10-second SLA.

## 14. State-based testing workflow

The tests below verify **business paths and fault tolerance**, not just returned JSON:

| Scenario | Setup | Expected outcome |
| --- | --- | --- |
| Valid new token | Token unexpired, valid scope/audience | RS allows when resource permissions are also valid |
| Non-existent token | Use unissued random string | Introspection `active: false`, RS rejects |
| Expired token | Test clock passes `exp` | RS rejects even if internal cache previously held an entry |
| Revoked token | AS updates state before `exp` | Fresh introspection returns inactive; RS rejects within committed propagation bound |
| Wrong audience | Token issued for another API | RS rejects even if `active: true` |
| Missing scope | Token lacks `orders.write` permission | RS rejects write operation |
| No permission on record | Token has `orders.read`, but different owner | RS rejects record access |
| Temporary AS introspection failure | Network drop, timeout, `5xx` | Does not accept expired cache; returns appropriate error |
| Revoked while RS is caching | Issue continuous requests after revoke | Measure **the last timestamp the token was still accepted** |
| Multi-instance caching | RS-1 and RS-2 hold metadata from different times | Both meet the revocation lag limit |
| Refresh token rotation | Reuse old refresh token after rotation | AS detects and applies replay handling policy |
| AS changes scope/grant | Withdraw permission during a live session | Does not keep accepting lost permissions beyond security bounds |

Test with **controllable clocks**, rather than long `sleep`s tied to real machine clocks; also verify both RS decisions and AS state. The distinction between **inactive token** and **AS unreachable** should appear in both tests and metrics.

## 15. Common misconceptions

1. **"AS returning `active: true` means the Client can read any API."** No. The RS must still evaluate audience, scope, and record-level permissions.
2. **"Having an ACTIVE flag in the DB means the token is always valid."** No. Expiration, grant revocation, and other policies still apply.
3. **"`active: false` definitely means the token was revoked."** No. The token might be expired, non-existent, or prohibited from disclosing state to the caller.
4. **"Revoking at the AS means all RSs reject immediately."** Not when caches or sync delays exist; propagation time must be measured.
5. **"HTTP 200 from introspection means the token is valid."** No. Check the `active` content of the response.
6. **"If AS times out, temporarily let it through to raise availability."** That grants access without valid evidence and can open severe vulnerabilities.
7. **"Renewing a token automatically deletes all old access tokens."** Not required; old tokens may remain unexpired depending on AS policy.
8. **"To track state, raw tokens must be logged."** No. Monitor with events, protected correlation IDs, and aggregate metrics.
9. **"JWTs having `exp` solves revocation."** No. Locally signature-verified JWTs usually do not know about pre-expiration changes without extra mechanisms.

## 16. Self-check questions

1. Why must **AS internal state**, **introspection `active`**, and **RS access decision** be distinguished?
2. A token is revoked at the AS at 10:00:05; the RS has a 30-second positive cache entry written at 10:00:00. Why might a request at 10:00:12 still be accepted?
3. In an `active: true` response, what should the RS do if the `aud` field is missing while the security contract requires a mandatory audience?
4. What does `HTTP 200` and `{"active": false}` at the introspection endpoint mean?
5. If AS introspection times out, may the RS treat the token as valid because it previously had an `active: true` response whose **TTL has expired**?
6. What is the difference between **Client refreshing an access token**, **AS revoking a token**, and **RS introspecting a token**?
7. Which metrics should be tracked to prove the bound "revocation takes effect across all RSs within at most 10 seconds"?
8. Why can a token with `orders.read` scope still be rejected when calling `GET /orders/42`?

**Takeaway:** Tracking token state means **maintaining authoritative truth at the Authorization Server** and ensuring **Resource Servers observe, verify, and enforce that truth promptly enough**. With opaque access tokens, introspection supplies `active` status and disclosable metadata, while the RS must check scope, audience, lifetime, and data permissions. Caching, revocation, renewal, and network outages create latency and indeterminate states that must be designed, measured, and tested — never turn "unable to verify" into "access granted."
