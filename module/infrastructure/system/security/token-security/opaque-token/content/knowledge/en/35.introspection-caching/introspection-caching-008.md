# Stale Authorization Risks

> **Chapter:** Introspection caching  
> **Lesson:** Stale authorization risks  
> **Context:** Spring Security Resource Server (RS) verifies OAuth 2.0 opaque access tokens with the Authorization Server (AS) using RFC 7662 Token Introspection.  
> **Learning Objectives:** Distinguish cached introspection results from permissions that are **still valid at the present time**; analyze token revocation, scope, issuer, audience, tenant, session, ACL, and policy drift; choose TTL according to security limits; design cache keys, invalidation, observability, testing, and handle AS outages according to the fail-closed principle.

## 1. What is stale authorization?

**Stale authorization** is a situation where the Resource Server makes an allow decision based on authorization information that **was once valid**, but at the time the request is processed, that permission **is no longer valid**.

For example:

```text
10:00:00  RS introspect opaque token T -> active=true, scope=orders:write.
10:00:01  RS cache kết quả active=true trong 60 giây.
10:00:10  AS thu hồi token T vì phát hiện bị đánh cắp.
10:00:20  Attacker tiếp tục gửi T đến Orders API.
10:00:20  RS dùng cache cũ -> Authentication thành công.
10:00:21  Nếu các kiểm tra khác cũng cho phép, attacker có thể ghi dữ liệu.
10:01:01  TTL hết, RS hỏi AS lại -> active=false -> từ chối.
```

At 10:00:20, the cache may **not have technically expired yet**, but the authentication result **no longer reflects the actual state**. That is stale authorization.

**TTL expiration** and **permission changes** do not mean happening at the same time. TTL only sets a time boundary for reusing old results; it does not make the AS or RS aware of revocation immediately.

## 2. How do stale authentication and stale authorization differ?

There are two easily confused layers of data:

| Stale data type | Example | Risk |
| --- | --- | --- |
| **Stale authentication/token state** | Cache still believes T is active after AS revokes it | User/attacker uses a token that should be denied |
| **Stale authorization metadata** | Cache still has `orders:write` while AS has reduced the grant, if AS supports dynamic grant updates | Token is granted permissions exceeding its current level |
| **Stale domain authorization** | Account owner moved tenant, order changed owner, ACL revoked | Valid principal accesses data no longer belonging to them |
| **Stale policy** | Admin/role mapping rules changed but cache still contains ALLOW decision from old policy | Action prohibited by new policy is still executed |
| **Stale session/device state** | Session/device locked but AS contract only reflects it after synchronization | Old token remains usable for a period of time |

**Introspection caching** directly makes **the token state and metadata returned by the AS** stale. It is not the only cause of stale authorization: ACL decision caches, DB replicas, AS replicas, policy snapshots, and queues can also cause staleness.

Design point: you must list **all data sources with decision-making authority**, not just the TTL of `OpaqueTokenIntrospector`.

## 3. Standard basis: what does RFC 7662 say about caching?

[RFC 7662 Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) allows the Resource Server to cache introspection responses to reduce network traffic and AS load. However, the price to pay is the **timeliness** of data used in authorization.

[RFC 7662 Section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) emphasizes:

- A short TTL causes the RS to re-check frequently, reducing staleness but increasing QPS to the AS.
- A long TTL reduces AS load but extends the window in which a revoked token can still be used at the RS.
- Sensitive systems may **disable introspection caching** to eliminate specifically the stale risk **caused by the RS cache**; state synchronization lag at the AS must still be considered.
- **If the response contains `exp`, the response must not be cached past the `exp` time.** This is a `MUST NOT` requirement, not a suggestion.
- The AS may return **different metadata for each protected resource**, so a result is not necessarily usable for another RS.

There is no fixed TTL number set by the RFC. Examples like `5s`, `30s`, or `60s` in this lesson are only **assumptions for calculation** and must be approved according to actual sensitivity, load, and SLO.

## 4. Introspection response and access decision are not the same thing

For example, the AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read orders:write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

The data confirmed by the AS are **facts about the token at the time of introspection**. A request still needs:

```text
AS active/token claims được chấp nhận
  AND issuer được tin cậy
  AND audience đúng Orders API
  AND scope đủ cho HTTP operation
  AND tenant đúng
  AND owner/ACL của order cho phép
  AND business policy hiện tại cho phép
  AND DPoP/mTLS proof đúng nếu token sender-constrained
  => mới ALLOW request
```

Introspection caching must not be turned into **caching `allow=true` for all actions**. A token with `orders:read` does not get `orders:write` just because the cached principal is active. Alice's token cannot read Bob's order even if the entry still has TTL remaining.

**Authenticated data** is an input for authorization; **it is not a command to allow**.

## 5. Diagram of places that can create staleness

```mermaid
flowchart TD
    C[Client gửi Bearer T] --> RS[Resource Server]
    RS --> L1[L1 cache trong instance]
    L1 -->|miss| L2[L2 shared cache]
    L2 -->|miss| ASI[AS introspection endpoint]
    ASI --> ASR[AS token store / replicas]
    ASR -->|Token state| ASI
    ASI -->|active scope aud sub| L2
    L2 --> L1
    L1 --> V[Spring Security principal + authorities]
    V --> P[Current policy checks]
    P --> ACL[Owner tenant ACL]
    ACL --> DB[Domain DB / replica]
    DB --> OUT[Authorized operation]
    REVOKE[Revoke / role change / transfer] -.-> ASR
    REVOKE -.-> P
    REVOKE -.-> DB
```

Some important points:

- **L1 cache:** fast, but each pod has different entries and TTLs.
- **L2 cache:** reduces calls to the AS but may add another TTL/stale layer.
- **AS replicas:** may not have seen the revocation yet; the RS receives `active:true` even without caching.
- **Policy/ACL cache:** may still allow a user who has lost permissions.
- **DB replica:** owner/tenant changes may not have replicated yet.
- **Event invalidation:** may arrive late, duplicated, or lost.

The correctness of **a single cache** does not prove the entire authorization path is timely.

## 6. Token revocation timeline: how does the stale window arise?

```mermaid
sequenceDiagram
    autonumber
    participant Attacker
    participant RS as Orders Resource Server
    participant Cache as Positive cache
    participant AS as Authorization Server

    Attacker->>RS: Bearer T (trước revoke)
    RS->>AS: Introspect T
    AS-->>RS: active=true, scope=orders:write
    RS->>Cache: Save entry, TTL 30s
    AS->>AS: Revoke T tại t=12s
    Attacker->>RS: Bearer T tại t=20s
    RS->>Cache: Lookup T
    Cache-->>RS: Còn hạn: active=true
    RS-->>Attacker: Có thể ALLOW nếu các lớp quyền khác cho phép
    Note over RS,AS: T đã bị revoke nhưng RS vẫn dùng snapshot cũ
    Attacker->>RS: Bearer T sau t=30s
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>Attacker: DENY
```

If revoked at `t=12s` and the entry's TTL expires at `t=30s`, the stale window can be **18 seconds** long in this model.

**Note:** `18s` is not a "guaranteed maximum" revocation time. If the AS replica is still stale, it may return active again after TTL and the RS caches a new stale snapshot. If reliable event invalidation deletes the entry early, the window can be shorter.

## 7. Mathematical model for the stale window

Suppose:

- `t_fetch`: the time when the RS stores the AS active result.
- `t_revoke`: the time when the token is revoked from a business perspective.
- `TTL`: the maximum time-to-live measured from fetch.
- `t_expire = t_fetch + TTL`.
- The AS already sees the revocation as soon as the RS queries again.

When `t_fetch < t_revoke < t_expire`:

\[
\text{stale window} \approx t_{\text{expire}}-t_{\text{revoke}}
\]

In that ideal model, stale window ≤ TTL. If the cache was just refreshed right before revocation, it can be nearly equal to TTL.

If the AS replicates revocation with a maximum delay of `Δ_AS`, a **conditional** estimate is:

\[
\text{worst-case visibility lag} \lesssim \Delta_{\mathrm{AS}} + TTL_{\mathrm{effective}}
\]

Conditions to use this estimate: AS lag is **upper-bounded**, the cache does not extend TTL on read, there is no indefinite negative/positive fallback, and every fetch after the AS has synchronized returns inactive. Without those conditions, **you cannot promise a fixed bound based solely on TTL**.

If there are multiple cache layers, you must calculate the actual data path; do not assume lag equals only L1's TTL.

## 8. SLO: asking the question "how long until permissions are lost?"

A system can set a **revocation visibility SLO** as follows (hypothetical example):

| Action | Risk level | Permission update target |
| --- | --- | --- |
| View already-authorized public data | Low | Short TTL may be acceptable |
| View records with PII | Higher | Very short TTL or fresh introspection |
| Change user permissions | High | Verify policy/ACL at write time |
| Transfer money, delete data, issue API key | Very high | Do not rely solely on cached positive state |
| Logout a single device | Medium to high depending on threat model | Clear revoke-to-deny bound |
| Revoke suspected stolen credential | High | Fast invalidation/kill switch path required |

There is no universal SLO. A measurable enough definition:

> "From the time the AS confirms revocation of an access token, under defined network/cluster conditions, 99.9% of requests using that token are rejected within ≤ X seconds and all requests after the hard threshold of Y seconds must be rejected."

This is a **specification template**, not committed numbers. You must distinguish the **measurable percentile** from the **maximum bound** and define behavior for requests already in-flight before revocation.

## 9. TTL cannot be chosen based on performance alone

An illustrative design formula:

\[
TTL_{\mathrm{effective}} = \max\left(0,\ \min\left(
TTL_{\mathrm{config}},
TTL_{\mathrm{remaining\ token}},
B_{\mathrm{revocation}},
B_{\mathrm{policy}}
\right)\right)
\]

Where:

- `TTL_config`: maximum cache duration configured by the RS.
- `TTL_remaining token`: `exp - now - safetyMargin` when the AS returns `exp`.
- `B_revocation`: stale budget allocated to the RS cache, **not necessarily equal to the entire SLO** if the AS has replication lag.
- `B_policy`: duration metadata/policy snapshots are allowed to be stale.
- `safetyMargin`: margin to handle clock skew and propagation.

**Constraints must be checked on insert and on read.** Setting a 60s TTL when the token `exp` is in 8s means **you cannot cache for 60s**.

If `exp` is missing, do not automatically treat the token as "forever": use a short/approved positive TTL or refuse to cache for token profiles that require expiry.

## 10. Example of choosing TTL across multiple budgets

At `12:00:00`, the RS receives `active:true`:

```text
Config TTL:               40s
Token exp còn lại:        18s
Safety margin:             2s
Revocation cache budget:  10s
Policy freshness budget:   5s

Effective TTL = min(40, 18-2, 10, 5) = 5s
```

If policy allows 5s caching, the entry expires at `12:00:05`. If the token only has 3s left until expiration:

```text
Config TTL: 40s
Remaining exp: 3s
Safety margin: 2s
Revocation budget: 10s
Policy budget: 5s

Effective TTL = min(40, 1, 10, 5) = 1s
```

If `exp` has already passed or the remaining time is less than the safety margin, the cache validity must be **0** or the token must be rejected depending on the contract.

A safety margin cannot by itself fix an AS that replicates revocations too slowly; it only handles clock skew and technical budgets.

## 11. `exp` is a hard limit under RFC 7662

A counterexample:

```json
{
  "active": true,
  "scope": "orders:read",
  "exp": 1893492900
}
```

If the token expires at `exp`, the cache must not continue returning an active result after that timestamp, **even if the custom TTL has not expired**.

[RFC 7662 Section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) has a `MUST NOT` requirement against caching past the `exp` returned in the introspection response.

Tests should cover:

- `exp = now + 1s`, config TTL 30s → do not return from cache after 1s.
- `exp = now` or in the past → do not grant Authentication from a cached entry.
- `exp` wrong type / excessively large number → validate against schema and fail closed when policy requires.
- Missing `exp` → policy for missing expiration must be decided explicitly.
- If the AS returns `exp` as a numeric timestamp, conversion code must use **Unix seconds**, not confuse with milliseconds.
- If the library already converts the attribute to `Instant`, read it according to the library/version type rather than arbitrarily casting to `Long`.

**Do not reset `expiresAt` just because of a cache hit.** That is one of the bugs that can keep a revoked token usable for hours.

## 12. "Cache still valid" does not mean "token still valid"

An entry might contain:

```text
cacheEntry:
  fetchedAt: 12:00:00
  localExpiresAt: 12:00:30
  activeAtFetch: true
  scope: orders:write
  subject: alice
```

At `12:00:20`, the local TTL has not expired. Yet the AS may have revoked the token at `12:00:05`. The cache does not know about that event unless:

- The RS queries the AS again.
- The AS pushes a reliable invalidation event.
- The RS checks an updated revocation/version fence.
- Another policy source denies the action even though the cached token is still active.

Therefore `cacheHit` only means "the entry is still within the reuse budget"; **it does not prove authorization is fresh**.

Metrics must distinguish `cache_hit` from `authorization_freshness`; do not report a high hit rate as security proof.

## 13. Different staleness layers: scope, role, session, and revoke

| Change | What can the AS do? | What can the cache still hold? |
| --- | --- | --- |
| Revoke access token | Return `active:false` once effective | `active:true` |
| Logout/grant revoke | May make access token inactive per contract | Principal from old grant |
| Reduce scope | May revoke/reissue, or return new scope projection if AS supports it | Old `SCOPE_orders:write` |
| Lock account | May revoke grants/tokens; not automatic across all ASes | Old `sub` and permissions |
| Revoke role | May reflect via AS claim mapping or app policy | Old `ROLE_ADMIN` |
| Move tenant | AS/identity store updates context | Old `tenant_id` |
| Change order owner | Domain DB/ACL updates | "Alice is owner" decision in a separate cache |
| Change policy server | Policy requires additional conditions | ALLOW decision from old policy |

**Important:** In many OAuth models, scopes are permissions **fixed when the token is issued**. Changing a user's role **does not necessarily change the scope of an already-issued token**. If immediate revocation of effectiveness is required, you need to **revoke/rotate the token or have an AS contract reflecting dynamic entitlements** — you cannot expect cache expiration to automatically change the scope of a token that is still valid at the AS.

## 14. Stale scope after write permission is revoked

The scenario depends on whether the AS has **dynamic scope projection** or revokes grants:

```text
T0: AS introspection(T) -> active=true, scope=orders:read orders:write.
T1: Admin rút quyền ghi của Alice.
T2: AS policy trả scope=orders:read (hoặc active=false).
T3: RS vẫn dùng cached SCOPE_orders:write từ T0.
T4: Alice POST /api/orders -> có thể vượt quyền nếu không có guard khác.
```

Questions to answer via tests:

1. Does the AS actually change its response when permissions change?
2. If the AS still keeps the old scope, can permission only be revoked via revoke/reissue or local policy?
3. Does the RS cache the `OAuth2AuthenticatedPrincipal` object or a precomputed `Authentication` with old authorities?
4. Is there another permission service checking current write permissions?
5. What are the TTL and invalidation budget for `orders:write`?
6. Do any side effects occur before authorization refreshes?

**Do not conclude "stale cache" if the system still accepts the old scope even without caching**; that could be a token lifecycle/AS policy issue.

## 15. Locking a user or logging out does not prove the access token was revoked

A system might do:

```text
User clicks Logout.
BFF invalidates browser session.
OAuth client revokes refresh token.
Access token T vẫn có exp cách đó 10 phút.
```

Not every AS automatically revokes all access tokens when a refresh token is revoked. [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) outlines considerations regarding the relationship between revocation and token types.

You must distinguish:

- **BFF session expired:** browser session is no longer usable, but bearer token T may still be active.
- **Refresh token revoked:** prevents the client from getting new tokens; old access tokens may still be usable depending on AS policy.
- **Access token T revoked:** AS can return `active:false`.
- **RS caches T as active:** even if the AS has revoked T, the RS may not see it within the TTL.

If the goal is "device logout takes effect within 5s", tests must identify **which exact token/session is revoked at the AS**, then measure RS requests until rejection. Do not just check that the UI returned to the login page.

## 16. Tenant reassignment: old principal can become the wrong context

Suppose Alice is moved from `tenant-A` to `tenant-B`. Orders' introspection cache:

```json
{
  "sub": "alice-orders",
  "tenant_id": "tenant-A",
  "scope": "orders:read"
}
```

If the app uses `tenant_id` in the cached principal as the sole source of tenant, Alice can continue viewing tenant A's data during the stale window.

Mitigations depend on architecture:

- AS revokes the token and issues a token for the new tenant.
- Cache invalidation by subject/tenant/grant or version.
- Authorization service/DB checks **current membership** on sensitive operations.
- Policy separates tenant-scoped tokens, not allowing one global token across all tenants.
- Do not accept a client-sent `X-Tenant-Id` and overwrite the tenant in the principal.

Tests need **cross-tenant deny** even when the token is `active:true`. If the membership cache differs from the introspection cache, both must be measured.

## 17. Domain ACL/owner can change between two requests

In Orders:

```text
T0: Alice owns order A-101.
T1: Alice introspects token T; scope=orders:read.
T2: Order A-101 transferred to Bob.
T3: Alice GET /api/orders/A-101 using T.
```

The cached token scope may still be valid; **what changed is order ownership**, not token state.

If the service only checks `hasAuthority("SCOPE_orders:read")` and reads the order by ID, that is **BOLA/IDOR** even when introspecting every request. Mitigation:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject;
```

If the system caches owner/ACL results, that cache also needs an invalidation/freshness policy. Do not treat "opaque tokens are always introspected online" as a complete solution for stale ownership.

## 18. Policy changes while the ALLOW decision cache still holds

Another more dangerous cache is the **authorization decision** cache:

```text
authorizationDecisionCache[
    subject=alice,
    action=delete,
    resource=order-A-101
] = ALLOW
```

If a new policy requires approval or the `orders:delete` permission is revoked, the old decision must not be reused without context.

A decision cache needs minimum constraints:

- Identity/subject matching issuer and tenant.
- Resource ID, action, relevant attributes, and owner version.
- Policy version or authorization epoch.
- Short expiration and invalidation when policy/ACL changes.
- Do not use an ALLOW result for a different action/resource.
- Do not cache "ALLOW any order" from a check on a specific order.

**A safer approach** for sensitive actions is usually to cache **minimal token metadata**, then compute object permissions from current state.

## 19. Audience/issuer drift can also cause token substitution

[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) recommends audience restriction and requires an RS to reject tokens not intended for it.

An AS can return different metadata for Orders and Billing. If the cache key is only the raw token, Billing RS could retrieve a result returned by the AS **for the Orders RS caller**, even though projection/scope/audience differ.

For example:

```text
Orders caller introspects T:
  active=true, aud=Orders, scope=orders:read.

Billing caller introspects T:
  active=false or different projection.

Wrong shared cache:
  key=T -> Orders principal.
Billing RS hits cache -> may bypass AS caller-specific policy.
```

This is a **cross-resource trust violation**. Saying "token T is unique" is not enough. The cache must distinguish issuer, RS caller, audience policy, tenant, and trust contexts that affect the response.

A malfunctioning AS is also no excuse for an RS to try the token against unrelated issuers; doing so can leak the bearer token.

## 20. Cache key: do not use raw token or standalone token fingerprint

A structurally safer cache key:

```text
namespace:
  issuer_id
  resource_server_client_id
  expected_audience
  trusted_tenant_context
  policy_version
  token_confirmation_context_if_relevant

token_index:
  HMAC-SHA256(K_cache, raw_access_token)
```

Key calculation can be expressed as:

```text
cacheKey =
  namespace + "|" + HMAC(K_cache, raw_token)
```

**The HMAC key must be kept secret and rotated in a controlled manner.** Do not use the raw access token as a key in Redis/logs, or put a fixed hash into metrics due to the risk of request correlation and credential material leakage.

Two principles:

1. Namespace fields come from **configuration/trust context**, not client-asserted `?tenant=...` or `X-Issuer`.
2. A cache hit must not automatically treat sender binding as verified. With DPoP/mTLS, the proof/cert **must be verified for the current request** even when token metadata is cached.

If the AS response is completely tenant-independent, tenant may not be needed in the key; however, that decision must be proven by the AS contract and isolation tests.

## 21. What content should be cached to avoid carrying unnecessary stale data?

Options:

| Cache value | Benefit | Risk/condition |
| --- | --- | --- |
| Full JSON response | Easy to implement | May store unnecessary PII/claims, parser/version drift |
| `OAuth2AuthenticatedPrincipal` | Directly tied to Spring | Authorities/tenant can go stale, serialization is not a public contract |
| Normalized and minimal metadata | Reduces data exposure, easier policy checks | Requires proper mapping, migration on schema changes |
| Boolean `active` | Small | Insufficient scope/audience/subject for authorization |
| `ALLOW` decision | Fastest | Easily becomes BOLA when action/resource/policy changes |
| `active:false` negative entry | Reduces junk token flood | Can deny a token that becomes active later |

**Do not cache the entire `Authentication` with raw token credentials** unless there is a genuine need, threat model, encryption/retention, and appropriate access controls.

When scopes/roles are computed from the response, version the mapping: new mapper code should not use an old authority set created under a previous policy if that escalates privileges.

## 22. Expire-after-write vs expire-after-access

Distinguish two TTL types in Caffeine/Redis-style cache design:

- **Expire-after-write:** entry expires based on time since it was created or genuinely refreshed.
- **Expire-after-access:** each read can extend the lifetime.

For a positive introspection cache:

```text
T0: AS active=true; write cache with 30s.
T0+25s: client uses token; cache hit.
T0+50s: client uses token; cache hit.
T0+500s: client continues activity.
```

If TTL is **extended after every read**, the token might never be re-introspected as long as the attacker sends requests regularly. This is a critical bug if policy requires bounded revoke-to-deny.

Use **absolute expiry from successful verification**, not extension via cache hits. If a refresh is desired, a **new successful introspection** must be performed; only then can a new fetchedAt be set per contract.

**Mandatory test:** consecutive cache hits do not extend the token beyond the configured TTL or `exp`.

## 23. Clock skew, time source, and expiration checks on read

Within a single JVM, elapsed time measurement should use a monotonic clock or an appropriate library scheduler. However, `exp` metadata is **epoch seconds**, based on wall clock.

Separate:

- **Duration-based TTL**: use monotonic elapsed time to resist wall-clock jumps.
- **Absolute-timestamp `exp`**: requires a sufficiently synchronized wall clock and safety margin.
- **Distributed cache**: entries have absolute expiration and server-side TTL; avoid differing interpretations across nodes.
- **Restored cache**: do not reset TTL from scratch just because of a process restart.
- **Clock drift**: choose safety margin/hard validation according to the threat model.

A cache entry should contain `validatedAt` and `notAfter` (per contract) or store an appropriate absolute deadline. On read, verify both entry expiration and token `exp`, rather than relying solely on background eviction.

If a clock jumps backward or a Redis restore makes an entry look like it has a very long time remaining, there must be hard limits/validation to prevent resurrecting old permissions.

## 24. Stale-while-revalidate: fast but can open an abuse window

The `stale-while-revalidate` pattern is commonly used in data caching:

```text
Entry hết TTL.
Trả bản cũ ngay cho request.
Đồng thời hỏi AS ở background.
Lần sau dùng bản mới.
```

For **authorization**, that is a risky choice: the current request could be granted permissions based on a revoked token.

Do not automatically use SWR for `active:true` just because an HTTP response caching/Redis library supports it. If the organization approves a grace mechanism:

- Define an **absolute staleness cap**, without continuous renewal.
- Specify allowed endpoints/actions; very sensitive ones generally should not use it.
- Require the cached entry to have already been verified by the AS for the right issuer/RS/tenant.
- Do not use AS timeouts to repeatedly extend grace.
- Measure/alert on stale-serving count and revoke-to-deny lag.
- When fresh proof is missing, default to **fail closed**.

A simpler, more provable option: **cache for a short TTL, and upon expiration query the AS synchronously or deny**.

## 25. Stale-if-error and "last known good" are security decisions

When the AS fails with 503/timeout:

```text
Cache:
  lastSuccessAt = 12:00
  expiresAt = 12:00:10

AS outage:
  now = 12:00:12
```

If the RS returns a principal from an expired entry for "last known good", it is **accepting stale authorization outside the budget**.

Decision table:

| Situation | Can the principal be reused? |
| --- | --- |
| AS timeout but cache **still within TTL** and policy allows | Possible, still check authorization |
| AS timeout, cache expired | **No** under the default fail-closed policy |
| AS HTTP 401 due to wrong RS secret | Do not use expired cache as a fix for misconfiguration |
| AS returns a fresh `active:false` | Do not use old positive cache to override |
| TLS trust error | Do not disable TLS verification and do not extend cache |
| Circuit breaker OPEN | Do not create a new Authentication if valid cache is missing |
| Very sensitive protected action | May require fresh introspection, not using cached positive |

**Key point:** an AS error response is not confirmation that the token is still active. Availability is managed via timeouts, redundancy, rate limiting, and clear policy, not via "accept any token".

## 26. Negative caching: stale deny also has downsides

Not only stale `active:true` causes staleness. An `active:false` cache can also block a valid token:

```text
T0: Token T vừa phát hành nhưng replica AS chưa thấy -> active=false.
T0: RS negative-cache T trong 60s.
T0+2s: Replica AS cập nhật; T active=true.
T0+10s: RS vẫn trả cached inactive.
```

Another case is a token with `nbf` in the future: it cannot be used at time T0 but can be valid at T0+Δ.

Policy needed:

- Short negative cache TTL or do not cache when a token can transition inactive→active.
- Partition by issuer, RS caller, tenant.
- Do not treat `active:false` as "token permanently revoked".
- Do not store reason/private metadata of inactive tokens if the AS does not provide them.
- Do not retry every negative result to the point of overloading the AS.
- Measure `false_negative_duration`/user impact separately from stale-positive security risk.

**Negative cache does not grant permissions**, so its risk profile differs from positive cache, yet it still requires proper design for availability and user experience.

## 27. AS replication lag: cache expiration can still yield stale results

Suppose the AS has multiple replicas:

```text
AS-primary: token T revoked at 10:00:00.
AS-replica-B: chưa nhận revoke tới 10:00:08.
RS cache expires at 10:00:03.
RS re-introspects T via replica B at 10:00:04.
Replica B returns active=true.
RS caches a new positive entry for another 30s.
```

The result can remain stale until `10:00:34` even though the RS properly enforced a 30s TTL.

To bound this:

- AS has a clear consistency contract for revocations/verifications.
- Introspection endpoint prefers authoritative sources when needed.
- Replication lag has metrics/alerts.
- Have a monotonic revocation fence/token version if the architecture supports it.
- RS TTL factors in the AS lag budget.
- High-risk APIs can call the authoritative AS or a fresher verification path.

**Do not claim "if TTL=5s then revocations are seen within ≤5s"** if an AS replica can be older than 5 seconds.

## 28. L1/L2 cache and multiple RS replicas

A design:

```text
Client
  -> RS-Pod-1 -> local L1 cache
  -> Redis L2 cache
  -> AS

Client
  -> RS-Pod-2 -> local L1 cache
  -> Redis L2 cache
  -> AS
```

Problems:

- L1 and L2 can create two levels of staleness if TTL logic is **reset at the time it passes through each layer**.
- Pod 1 receives invalidation, Pod 2 misses the event.
- Redis key changes by policy but Pod still keeps old L1.
- Redis failover/restore brings back purged entries.
- Unsynchronized AS tenant/issuer namespaces across app versions.
- A request can hit L1 even though Redis L2 has already deleted it.

**Rule against extending TTL across layers:** store the **absolute notAfter of the initial verification** in the cache entry; when L2 promotes to L1, L1 only caches up to the remaining limit, not granting itself another 30s.

Test multiple pods with **the same token, different fetch times**; testing a single JVM is insufficient to prove a revoked token is removed from all replicas.

## 29. Revocation events can reduce staleness, but are not magic

An architecture may emit events:

```json
{
  "event_type": "access_token_revoked",
  "issuer_id": "auth-prod",
  "token_ref": "<privacy-safe-revocation-reference>",
  "grant_ref": "grant-7c2",
  "sequence": 7842,
  "occurred_at": "2030-01-01T12:00:00Z"
}
```

This is an **illustrative application schema**, not a mandatory RFC 7009/7662 wire format.

Event path:

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant Bus as Durable Event Bus
    participant RS1 as RS pod 1
    participant RS2 as RS pod 2

    AS->>AS: Commit revocation T
    AS->>Bus: Publish revoke(T, seq)
    Bus-->>RS1: Deliver event
    RS1->>RS1: Evict + write revoke fence
    Bus-->>RS2: Deliver event delayed
    Note over RS2: L1 entry có thể vẫn active
    Bus-->>RS2: Deliver event
    RS2->>RS2: Evict + fence
```

Things to check:

- AS commits the revocation before treating the event as authoritative.
- The event bus has a clear at-least-once/ordering/replay policy.
- Every RS replica receives it or has a checkpoint/refresh.
- Both L1 and L2 are invalidated.
- Duplicate events are handled idempotently.
- Old events do not overwrite newer versions.
- Lost/delayed events are measured, without silently promising "immediate".

**An untrusted invalidation message** can be used by an attacker for DoS; authenticate the publisher, protect the bus, and limit sensitive payloads.

## 30. Race condition: delete cache then an old response writes it back

This is a subtle bug, often missed in single-threaded tests:

```text
T0  RS starts introspect T with AS replica; response active=true pending.
T1  AS revokes T; emits invalidate(T).
T2  RS receives event, deletes cache[T].
T3  Old in-flight response from T0 arrives active=true.
T4  RS writes cache[T] = active=true, expires in 30s.
```

Even though the system has revocation events, T is still **resurrected in the cache**.

Design mitigations:

- Store a **revocation tombstone/fence** with a sufficiently long version/epoch.
- Check the fence **right before inserting** a positive response.
- Use a monotonic sequence/version so an old response cannot overtake a newer event.
- If the AS does not provide a corresponding version, you can use local in-flight start time/event arrival fence and a revalidation policy; correctness with clocks/ordering must be proven.
- Do not delete the tombstone before all old in-flight responses can no longer re-enter.
- With a distributed cache, check-and-set/fence should be atomic (e.g., an appropriate transaction/script), avoiding races between check and put.

**Simply calling `cache.invalidate(T)` is not enough to guarantee a revoked token will not be cached again.**

## 31. Tombstone, authorization epoch, and version fence

A conceptual design:

```text
Token T:
  cacheEntry.version = 27
  active = true

Revocation event:
  revokedTokenVersion = 28
  tombstone(T) = 28

Any delayed response:
  response.version <= tombstone(T)
  => reject cache write and authenticated use
```

If the AS/RS uses an **authorization epoch** per subject/grant:

```text
user.authorizationEpoch = 84
cachedPrincipal.authorizationEpoch = 83
=> cache entry stale, do not authorize
```

These fields are **not mandatory RFC 7662 standards**; they are protocol extensions/trust metadata and versioning systems implemented by the architecture.

To make it work:

1. Identify the authoritative source, monotonic version, and scope of application (token, grant, subject, tenant).
2. Combine CAS/check-and-set when updating caches.
3. Handle duplicate, out-of-order events, retries, and network partitions.
4. Avoid the AS returning an old version due to replica lag that the RS accepts.
5. Do not allow the client to supply its own epoch.
6. Test concurrent revocation and in-flight introspection.

If these conditions cannot be guaranteed, choose a short TTL/fresh introspection instead of claiming "near-zero stale".

## 32. Bulk revocation by grant, device, user, and client

Not all events contain a list of raw token IDs:

```text
Logout one device.
Terminate a session.
Disable a user.
Revoke all grants for a client.
Remove user from tenant-A.
Compromise of introspection RS credential.
```

A cache indexed only by token fingerprint has a very hard time deleting **all tokens belonging to a user/grant** without a reverse index. You can design:

- A reverse index `grant_id → token refs` with controlled TTL/retention.
- A subject/client/tenant authorization epoch to invalidate old entries.
- Token family invalidation for rotation/replay incidents.
- An "emergency denylist" controlled by the security team, with expiry and audit.
- Do not store raw tokens in the reverse index or event bus.

However, note that **revoking a refresh token** does not necessarily make current access tokens inactive under all AS profiles. A `refresh_token_rotated` event also does not automatically mean all access tokens in the same family are invalid.

Tests must adhere to the **actual semantics of the AS**, avoiding assuming lifecycles.

## 33. Snapshot/backup/restore can resurrect old cached permissions

An incident:

```text
12:00  Cache entry T active.
12:01  AS revokes T; cache invalidates.
12:03  Redis restored from 11:59 snapshot.
12:04  Restored cache contains T active and TTL reset unexpectedly.
```

If a restore does not preserve absolute expiry/tombstones, a revoked token can become usable again.

Mitigations:

- Cache keys/entries contain absolute notAfter, not just a new relative TTL from restore.
- Epoch/tombstone state must not roll back to an old version.
- Do not restore overly old positive cache snapshots into production without reconciliation.
- After disaster recovery, **flush authentication caches** when freshness cannot be proven.
- Test rolling deploys, Redis failover, backup restore, service restarts, and network partitions.
- When restoring the AS data store, ensure revocation records are properly recovered and do not "resurrect" tokens.

**Data durability is not always a goal of an authentication cache**; dropping the cache and re-introspecting can be safer than restoring old permissions.

## 34. Sender-constrained tokens: caching metadata must not cache proof of possession

A token bound to a presenter via DPoP or mTLS can return `cnf` metadata via introspection.

```json
{
  "active": true,
  "sub": "orders-user-42",
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "<public-key-thumbprint>"}
}
```

Caching `active:true` along with `cnf.jkt` **does not allow skipping DPoP proof verification on a new request**:

- The proof must have a valid signature and public key.
- `htm`, `htu`, and `ath` must match the current method/URL/access token.
- `jti`, freshness/nonce, and replay protection per RFC 9449.
- For mTLS-bound tokens, the current certificate must match `cnf.x5t#S256` per RFC 8705.

If an attacker has token T without the private key, a cache hit must not cause the RS to skip sender proof. **Do not cache a decision that "proof is valid for all future requests".**

## 35. Different policies for sensitive endpoints

An option:

| Endpoint | Introspection/cache policy |
| --- | --- |
| `GET /api/catalog` | May cache positive within a low-risk budget |
| `GET /api/orders/{id}` | Short TTL, always check owner/tenant |
| `GET /api/payments` | Very short TTL/fresh depending on data |
| `POST /api/payments/transfer` | Fresh authorization, strong transaction policy |
| `DELETE /api/users/{id}` | Fresh entitlement/approval/ACL, do not rely solely on token cache |
| `POST /api/admin/grants` | Enhanced protection, verify current role/policy epoch |
| `POST /api/logout` | Revoke actual token/grant at AS; measure visibility lag |

The goal is **not to apply a single long positive TTL to every resource**. For a "delete all" action, 30s of staleness may be far too long even when acceptable for a read-only catalog.

Technical note: a singleton `OpaqueTokenIntrospector` is used during authentication **before** controller authorization; it does not automatically know all business risks. To have different policies per route, there must be an explicit design at `AuthenticationManagerResolver`/introspector selection or a reliable authorization freshness guard, not just hypothetical per-route TTL YAML with no code using it.

## 36. Fail closed during an AS outage: avoid extending staleness during a crisis

Scenario:

```text
12:00:00 Cache T active, TTL 10s.
12:00:05 AS goes offline.
12:00:08 Request T: cache still fresh -> policy may allow after ACL.
12:00:10 Cache expires.
12:00:11 Request T: AS unavailable -> cannot authenticate.
```

Do not do:

```java
catch (Exception asDown) {
    return lastKnownSuccessfulPrincipalEvenIfExpired();
}
```

This is **failing open** when there is no longer evidence within budget.

A failure taxonomy:

| AS result | Meaning | How to handle |
| --- | --- | --- |
| `200 active:false` | Token inactive | Reject token; invalidate positive entry |
| `401` wrong RS caller secret | RS–AS integration error | Alert, fail closed; do not label user revoked |
| `429` | Rate limit | Retry within budget, fail closed if no result |
| `500/503` | Dependency failure | Breaker/backoff, do not create principal |
| Timeout | Unable to verify | Do not use expired cache; keep latency bounded |
| Certificate error | Trust failure | Do not disable TLS verification |
| Circuit breaker OPEN | Dependency temporarily not called | Do not "accept any" |

A resilient system may use a cache that is **still within its expiration** per policy, but should not have an unbounded "grace until AS returns" for authorization.

## 37. Spring Security: introspection caching needs explicit design and wiring

Spring Security Servlet opaque token support uses `OpaqueTokenAuthenticationProvider` and `OpaqueTokenIntrospector`; the standard implementation calls the AS, checks `active`, and maps `scope` to `SCOPE_` authorities.

Standard Spring Boot properties example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

**Do not assume Spring Boot automatically creates an introspection cache with configurable TTL just because the properties above are set.** If caching is used, you usually need a **custom `OpaqueTokenIntrospector` decorator**, deliberate HTTP caching, or an explicitly described gateway/AS layer.

Fields like `app.security.introspection-cache.*` are **application-specific** and have no automatic effect if code does not bind/use them.

**Effective behavior must be verified**: if a custom bean or DSL specifies a different introspector, Boot properties might not control the actual HTTP client.

## 38. Java: calculating TTL safely with `exp` and freshness budgets

A pure Java 17+ helper example that can be unit-tested:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

final class PositiveCacheTtl {

    static Duration calculate(
            Instant now,
            Instant expiresAt, // Required by this example's contract.
            Duration configuredMax,
            Duration revocationBudget,
            Duration policyFreshnessBudget,
            Duration clockSkewMargin) {

        Objects.requireNonNull(now);
        Objects.requireNonNull(expiresAt);

        Duration untilExpiry = Duration.between(now, expiresAt)
            .minus(clockSkewMargin);

        List<Duration> caps = List.of(
            configuredMax,
            revocationBudget,
            policyFreshnessBudget,
            untilExpiry
        );

        if (caps.stream().anyMatch(d ->
                d.isNegative() || d.isZero())) {
            return Duration.ZERO;
        }

        return caps.stream()
            .min(Duration::compareTo)
            .orElse(Duration.ZERO);
    }
}
```

**Explicit limitations of the example:**

- This snippet assumes the AS contract **includes `exp`**; otherwise, the caller must apply a separate `no-exp` policy, not pass `Instant.MAX` to cache indefinitely.
- The caller must parse `exp` from metadata already verified by the AS, not from an unverified token string.
- The `now` and `expiresAt` instants must use the same reference frame; do not confuse seconds/milliseconds.
- `clockSkewMargin` must be non-negative and validated; all Duration inputs must be valid.
- The helper **only calculates TTL**; it does not validate tokens, decide permissions, or make a cache work on its own.

A production wrapper also needs capacity bounds, eviction, an HMAC key, thread safety, invalidation, metrics, and TTL checking on read.

## 39. Sketch of a cache decorator and check-on-read

Pseudocode:

```java
class FreshnessAwareIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final SecureCache<CacheKey, Entry> cache;
    private final TrustedContext context;
    private final Clock clock;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        CacheKey key = CacheKey.of(
            context.issuerId(),
            context.resourceServerId(),
            context.policyVersion(),
            context.trustedTenantId(),
            hmacFingerprinter.fingerprint(rawToken)
        );

        Entry hit = cache.getIfPresent(key);
        if (hit != null && hit.isStillValidAt(clock.instant())
                && !revocationFence.blocks(key, hit.version())) {
            return hit.principal();
        }

        // Expired cache is not an authorization fallback.
        cache.invalidate(key);

        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(rawToken);

        // Fail closed unless issuer, audience and required metadata validated.
        verifyContract(principal, context);

        Duration ttl = ttlPolicy.forPrincipal(principal, clock.instant());
        if (ttl.isPositive()) { // PSEUDOCODE, Duration has no isPositive().
            // Atomic check against revoke fence before insertion.
            cache.putIfNotRevoked(key, Entry.of(principal, ttl));
        }

        return principal;
    }
}
```

**This is architectural pseudocode**, not immediately compilable Java: `SecureCache`, `TrustedContext`, `CacheKey`, `revocationFence`, `ttlPolicy`, and `Duration.isPositive()` are not standard APIs as written here.

Points to uphold:

1. **Do not return expired entries**, even when the AS is down.
2. **Check the fence before returning and before inserting**, preventing stale responses from reviving a revoked token.
3. **Verify issuer/audience/policy before caching**; do not store unvalidated principals.
4. Do not use the raw token as a key/metric.
5. Do not automatically expand scopes/roles.
6. For sender constraints, **the request's proof must be verified in a separate layer**, without reusing proof checks.
7. When the AS returns `active:false`, the delegate throws an error; do not fall back to an old positive entry.

The cache wrapper must also define who handles exceptions, concurrency, cache stampede, and AS retries, with fail-closed semantics.

## 40. Unit testing: stale authorization requires a fake Clock

A unit test suite should not rely on `Thread.sleep`:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

With a mutable clock for the cache wrapper:

| Scenario | Input | Expected |
| --- | --- | --- |
| Insert active | TTL=5s, exp=+60s | Cached until t=5s |
| Hit t=4s | Entry still valid | Reusable per policy |
| Hit at exact t=5s | Entry expired | Do not reuse |
| Repeated hits | Every second | Do not extend notAfter |
| `exp` in 2s | Config TTL=30s | Stop at/before exp per margin |
| Revoke event at t=2s | Cached active | Entry is invalidated/fenced |
| Late active AS response from before revoke | Newer tombstone version | Do not repopulate |
| Missing aud when Orders required | AS active=true | Do not cache/do not authenticate |
| Cache key tenant/RS changes | Same token | Do not reuse wrong entry |
| AS unavailable and cache expired | No fresh result | Fail closed |

If you only test "when TTL expires, delegate is called again" without testing **when revocation occurs mid-TTL**, the test suite does not yet prove stale authorization risk is managed.

## 41. Integration testing: AS stub and real Bearer filter

Test with WireMock/MockWebServer and a real `SpringOpaqueTokenIntrospector`:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-only-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=test-token-orders-read
```

AS stub returns before revocation:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "alice-orders",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

Then switch stub to:

```json
{"active":false}
```

Tests must measure:

- First request through `BearerTokenAuthenticationFilter` → AS is called, principal is correct.
- Second request within TTL → cache hit if policy allows, still checks owner/tenant.
- When AS switches to `active:false`, if cache TTL has not expired, measure the stale window **against SLO**, without assuming immediate rejection.
- After TTL/invalidation → AS is called and request is denied.
- If AS times out when cache is expired → do not return protected data.
- No tokens/RS secrets in logs, URLs, or metrics.
- For tests using only `MockMvc.with(opaqueToken())`, **introspection is not invoked**, so do not use them to conclude caching/revocation behavior.

Note that `@MockitoBean OpaqueTokenIntrospector` in tests can **replace the cache decorator itself**; if you want to test the cache, mock the **delegate** or use an HTTP stub while keeping the wrapper running.

## 42. Chaos, multiple replicas, and real-world measurements

An integration/multi-replica test suite should inject faults:

1. Revoke T then drop the invalidation event to one pod.
2. AS replica A has revoked; replica B still returns active for Δ seconds.
3. L2 cache deletes entry while L1 still holds it.
4. Redis restart/snapshot restore makes TTL wrong.
5. In-flight active introspection response arrives after revocation.
6. Cache is partitioned; RS uses stale fallback outside policy.
7. New policy deployed while old pod uses old permission mapping.
8. Caller RS credential rotated; one pod still uses the old secret.
9. Tenant membership changes during concurrent API requests.
10. An attacker sends T continuously to try extending expire-after-access TTL.
11. DPoP/mTLS token cached while proof/cert does not match the request.
12. AS outage concurrent with token revocation and ownership transfer.

Measure:

```text
revoke_commit_time
first_reject_time_per_RS_instance
last_unauthorized_accept_time
max_observed_visibility_lag
cache_entry_age_at_authorization
stale_positive_count
invalidations_received/applied
AS_state_replication_lag
cache_hit_ratio
introspection_qps
error_rate
```

**Do not measure raw tokens from logs**. Use synthetic tokens, correlation IDs, event IDs, and controlled HMAC keys. All chaos tests must have blast-radius/rollback controls in approved environments.

## 43. Observability: do not measure only hit rate

A useful dashboard:

| Metric | Meaning |
| --- | --- |
| `introspection_cache_hit_ratio` | Call-reduction efficiency, **not safety level** |
| `introspection_cache_entry_age_seconds` | Snapshot age at time of use |
| `introspection_cache_positive_evictions_total` | Number of positive entries evicted |
| `introspection_revocation_event_lag_seconds` | Event delay to RS |
| `revocation_visibility_lag_seconds` | From revoke commit to RS rejection |
| `stale_authorization_detected_total` | Detected ALLOW requests based on changed data (requires reliable measurement) |
| `introspection_as_replication_lag_seconds` | AS replica consistency |
| `introspection_cache_fence_reject_total` | Responses/insertions blocked by fence |
| `introspection_fallback_expired_denied_total` | Count of denials instead of using expired cache |
| `authorization_policy_version_mismatch_total` | Old decisions/versions appearing |

These are **suggested metric names**, not present by default in Spring Security or RFCs.

Good alerts:

- Revocation visibility lag exceeds SLO.
- Cache entry age exceeds policy.
- Invalidation events lost/delayed.
- AS returns active after revocation was committed per authoritative state.
- Cache hit on a token that already has a tombstone.
- Cache unexpectedly grows/revives after restore.
- Positive cache hit on an HTTP route requiring fresh introspection.

**Metrics must not contain raw access tokens, `sub`/email, or introspection client secrets as labels.**

## 44. Freshness decision matrix when handling a request

| Token/metadata state | Cache state | Observed AS state | Decision |
| --- | --- | --- | --- |
| Unverified | Miss | AS active=true + valid policy | Authenticate then authorize |
| Unverified | Miss | AS active=false | DENY |
| Unverified | Miss | AS timeout | Fail closed |
| Verified | Positive hit within TTL, right context | AS not re-queried | Reusable within budget |
| Verified | Positive hit but exp has passed | Any | DENY, do not reuse |
| Verified | Positive expired | Fresh AS active=true | Can re-authenticate |
| Verified | Positive expired | AS 503 | Fail closed |
| Verified | Positive cached | Revoke event arrived | DENY, invalidate/fence |
| Verified | Positive cached | Fresh AS active=false | DENY, do not use old entry |
| Verified | Positive cached | Wrong audience | DENY |
| Verified | Positive cached | Policy version mismatch | Revalidate or DENY |
| Verified | Positive cached | Domain owner changed | Domain ACL DENY |
| Verified | Orders cache | Billing caller | No cross-RS reuse |
| Verified | Tenant A cache | Trusted context tenant B | No cross-tenant reuse |
| Unverified | Negative cache `active:false` within TTL | AS not re-queried | DENY per negative policy |
| Unverified | Negative expired | AS active=true | Authenticate if contract met |
| DPoP token active | Cached metadata has `cnf` | Request proof invalid/missing | DENY |
| mTLS token active | Cached metadata has cert thumbprint | Peer cert invalid | DENY |
| L1 cache hit | L2 invalidated due to revoke | Fence not yet received | Cannot promise near-zero stale |
| Cache restored | Entry has notAfter already passed | AS not needed | DENY, purge |
| Client session logout | Access token not revoked at AS | AS still active=true | Per token lifecycle contract; do not promise logout revokes T |
| High-risk write | Positive cached but policy requires fresh | Not freshly checked | Revalidate or DENY |

**Each row should have at least one test** at the right layer: unit, HTTP contract, application authorization, multi-replica, or chaos. Not every test always needs to run in fast CI, but there must be a periodic regression path.

## 45. Design checklist against stale authorization

### Trust and protocol

- [ ] AS introspection per RFC 7662; only valid `active:true` produces a principal.
- [ ] Cache entries are created only from results verified for the right issuer/RS/audience.
- [ ] `exp` is a hard limit for every entry if the response includes this field.
- [ ] Missing `exp` has an explicit policy; do not cache indefinitely.
- [ ] Access tokens and RS client secrets are not in plaintext URLs/cache keys/logs.
- [ ] Do not share caches across different RSes/tenants because metadata projections can differ.
- [ ] Do not skip DPoP/mTLS proof checks on an introspection cache hit.

### Freshness and policy

- [ ] Effective TTL is bounded by expiry, revocation budget, and policy freshness.
- [ ] Do not extend positive entry TTL on each read.
- [ ] Do not use unbounded stale-while-revalidate or stale-if-error.
- [ ] AS outage + expired cache = fail closed.
- [ ] Distinguish `active:false`, AS 401 caller credential errors, and timeouts.
- [ ] Role/scope/tenant changes have realistic lifecycle contracts.
- [ ] Owner/ACL is checked at the domain layer; do not treat an active token as sufficient.
- [ ] Sensitive endpoints have separate freshness requirements.

### Distributed consistency

- [ ] L1/L2 share the same notAfter; do not reset TTL when crossing layers.
- [ ] Have event invalidation and fences if near-instant revocation is needed.
- [ ] Duplicate/out-of-order/lost events do not resurrect permissions.
- [ ] In-flight positive responses do not write back after a revoke tombstone.
- [ ] Backup/restore does not restore stale permission caches outside policy.
- [ ] AS replica lag is measured and within the visibility SLO.
- [ ] Multi-replica tests prove all pods stop using T within target.

### Tests and operations

- [ ] Unit tests use a fake Clock, not `Thread.sleep` for TTL boundaries.
- [ ] Test active→revoke→inactive in an HTTP AS stub.
- [ ] Test scope reduction, tenant move, owner transfer, and policy version.
- [ ] Test negative cache inactive→active per AS contract.
- [ ] Test concurrent read/invalidation/in-flight insert race.
- [ ] Test cache miss/expired and AS outage produce no principal.
- [ ] Test that the Spring `OpaqueTokenIntrospector` decorator is actually used.
- [ ] Metrics distinguish hit ratio, entry age, and revoke-to-deny lag.
- [ ] Have an emergency purge/kill switch plan for compromise.
- [ ] Logs/traces/metrics do not leak tokens, credentials, or PII.

## 46. Self-check questions

**1. What is stale authorization?**  
Using permission information that was once valid, but is no longer valid right now, to allow a request.

**2. Does a cache entry still within TTL prove the token is still active at the AS?**  
No. It only indicates that the old snapshot is still within the reuse budget.

**3. What does RFC 7662 stipulate about `exp` when caching an introspection response?**  
If the response has `exp`, **it must not be cached past the `exp` time**.

**4. A token is revoked at t=12s, positive cache started at t=0 with TTL 30s; in the ideal model, how long is the maximum remaining stale window?**  
About 18s from revocation until the entry expires.

**5. Does a 5s TTL guarantee revocations are visible within ≤5s?**  
No, if AS replicas/other caches are still stale or TTL gets reset.

**6. Does reducing a user's write permissions always immediately change the scope of an already-issued access token?**  
No. It depends on the AS contract; you may need to revoke/reissue the token or check current entitlements.

**7. Why cannot an order owner change be solved solely by introspection?**  
Owner/ACL is business data; an active token does not prove the user still owns the order.

**8. How is expire-after-access dangerous?**  
Each cache hit can extend the entry, allowing a revoked token to continue being used if requests arrive continuously.

**9. Should stale-while-revalidate be used by default for positive token status?**  
No. It can return stale permissions before fresh verification.

**10. How should AS outage + expired cache be handled?**  
Fail closed; do not create a principal from an expired snapshot.

**11. Is a cache key based only on the raw token safe?**  
No. There is a risk of leaking the token and mixing issuer/RS/tenant/policy projections.

**12. Why is an HMAC fingerprint better than storing the raw token in the key?**  
It reduces exposure of the Bearer credential when inspecting cache/telemetry; the HMAC key and retention still need protection.

**13. What risk can a negative cache cause?**  
Blocking a token that later becomes active due to `nbf` or AS replication, if false is kept too long.

**14. Why is an invalidation event insufficient if an introspection request is in-flight?**  
An old active response can write back to the cache after the event has deleted it; a tombstone/version fence is needed.

**15. Are tombstone/authorization epoch mandatory standard fields in RFC 7662?**  
No. They are extension mechanisms requiring a contract and tests.

**16. Does one invalidated pod prove all pods reject the token?**  
No. L1 caches/events across pods may be out of sync.

**17. Does a DPoP-bound token cache hit allow skipping verification of the new DPoP proof?**  
No. The current request's proof must still be verified.

**18. Why can restoring from backup cause token "resurrection"?**  
A snapshot may contain old positive entries or reset TTLs/tombstones, causing the cache to accept revoked permissions.

**19. Why is a high hit ratio not enough to measure cache quality?**  
Hit ratio only measures performance; you must also measure entry age, revocation lag, stale-positives, and isolation.

**20. What is the most important principle when caching introspection to avoid stale authorization?**  
**Only reuse verified results within a bounded freshness budget and the right trust context; when valid evidence is no longer present, do not grant permissions.**

## 47. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, response caching, privacy, and `exp`.
- [RFC 7662 — Section 4: Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): stale information and the `MUST NOT` requirement against caching past `exp`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation, access/refresh token relationships, and AS state.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, stolen token replay, and token confidentiality.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience binding.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and request proofs.
- [RFC 8705 — OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, `SCOPE_` authorities, custom `OpaqueTokenIntrospector`.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract of `introspect(String)`.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test utility and limitations.
- [Caffeine — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): time-based expiration, fixed vs access-based TTL.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): TTL, expiration semantics, and correctness when using a distributed cache.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, resource-level authorization.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): owner/tenant checks at resource boundary.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding token and identity metadata leakage in logs.

> **Remember:** **Stale authorization** is not merely a "slightly old" cache hit; it is the risk that **a revoked token, scope, tenant, role, or ACL decision is still accepted**. RFC 7662 allows caching introspection but requires **not caching past `exp`**; TTL must fit revocation/policy freshness budgets and must not be extended on read. AS replica lag, L1/L2 caches, delayed events, and in-flight responses can extend the stale window; isolation, invalidation, version fences, and multi-replica testing are needed. Do not use stale-while-revalidate/fallback to expired cache to pass authentication when the AS is down. Always verify issuer, audience, scope, sender proof if needed, and owner/tenant at the domain layer. **When timely valid token evidence in the proper trust context is absent, the Resource Server must fail closed instead of reusing old permissions.**