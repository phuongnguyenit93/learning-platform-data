# State Synchronization

## 1. Why must token state be synchronized?

In an OAuth 2.0 system with multiple **Authorization Servers (AS)** and **Resource Servers (RS)**, an opaque access token may be issued by an AS in region A, checked by an AS in region B, and used concurrently across dozens of RS instances. When a token expires, is revoked, or grant permissions change, **every authoritative component making access decisions must observe the new state promptly enough**.

Suppose an employee has `orders-api` access revoked at 10:00:00. AS-1 writes the revoked state successfully, yet:

- AS-2 is reading a **replica** that has not received the change and continues returning introspection `active: true`.
- RS-1 caches the `active: true` result for 30 seconds so it does not call introspection again yet.
- RS-2 received the cache-deletion event and blocked the token.
- RS-3 has lost connection to the AS and cannot verify the token.

Without synchronization design, the same token can be **accepted at RS-1 yet denied at RS-2** at the same time. This state can occur in an *eventual consistency* architecture, but there must be **agreed risk bounds**, never assumed safe by default.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, state synchronization is especially important because **opaque access tokens** are typically verified by the RS via **token introspection (RFC 7662)**. The RS depends on authoritative AS data, directly or through caching. Scope, audience, expiration, revocation, and grant status can all affect whether a token remains accepted.

> **Lesson goal:** design how to **write, propagate, observe, and enforce state changes** of tokens/grants across multiple AS–RS instances, clearly knowing **consistency levels, latency, failure behaviors, and testing evidence**.

## 2. State layers to distinguish

"Synchronizing token state" is not merely copying one `status` column between two databases. A system may have multiple information sources with different roles:

| Layer | Example | Role | Risk when out of sync |
| --- | --- | --- | --- |
| **Authoritative state at AS** | Token record, grant, expiration, revocation marker | Determines validity conditions per policy | Different AS instances yield different results |
| **Replicas/distributed stores** | Primary/replica, multi-region database | Serves reads/writes with varying latency and geographic scope | Replica lag causes reading stale state |
| **Introspection response** | `active`, `scope`, `aud`, `exp`, `client_id` | AS publishes evaluated result to valid caller | RS receives outdated metadata |
| **Introspection cache at RS** | Unexpired `active:true`, token-bound metadata | Reduces network load and latency | RS still trusts pre-revoke snapshot |
| **Business permission cache/representation** | Membership, order owner, account state | RS authorizes on specific object | Valid token while resource permission was withdrawn |
| **Event stream and audits** | `token.revoked`, `grant.disabled`, version, correlation ID | Propagates notices, tracking, and recovery | Lost or mishandled invalidation events |

Replicas must not be treated as **equal authoritative sources** if the architecture is not designed to resolve conflicts. It is necessary to identify **the state-change commit point** and which rules cause a token to stop being accepted.

One thing to remember: RFC 7662 provides **`active: true/false`** responses, **it does not standardize an enum** of `ISSUED`, `REVOKED`, `EXPIRED` for internal AS stores. The internal states below are architectural examples only.

## 3. Effective state is derived from multiple conditions

The AS can store a token with status `issued`, yet **at check time**, validity must depend on real constraints.

```text
effective_active(token, caller, now) =
    token_exists
    AND token_not_revoked
    AND grant_and_client_acceptable
    AND now >= not_before_if_any
    AND now < expires_at
    AND sender_binding_valid_if_required
    AND caller_allowed_to_introspect_this_token
    AND other_applicable_authorization_server_policy
```

This expression is an **illustrative model**. An AS may use different policies and return metadata scoped by the caller. What matters is that **effective state must be computed from accurate, synchronized data sources**, not merely from a flag value saved a few minutes ago.

| Change | What must be synchronized? | Expected impact |
| --- | --- | --- |
| Token just issued | Metadata, expiration time, grant, scope/audience | Introspection knows new token per issuance commitment |
| Token expired | Time and expiration condition, events not strictly required | AS/RS reject once expired |
| Token revoked | Authoritative revocation marker; cache/invalidation | Fresh verifications return token inactive |
| Grant or Client disabled | Grant/Client status and link to token | Related tokens blocked per policy |
| Scope/permission withdrawn | Grant/policy state and impact on issued tokens | Do not retain withdrawn rights past defined bounds |
| Refresh token rotation | Old–new token relationship and single-use consumption state | Prevent two concurrent refreshes from both succeeding contrary to policy |

**Expiration `exp` and revocation are two distinct mechanisms.** A token can expire solely because the clock advances, without needing a periodic process updating `status=EXPIRED`. Delaying record cleanup does not mean the token remains active.

## 4. Typical architecture: authoritative AS, RS observing via introspection

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer opaque token| R1[RS instance 1]
    C -->|Bearer opaque token| R2[RS instance 2]
    R1 --> K1[(Cache introspection 1)]
    R2 --> K2[(Cache introspection 2)]
    R1 -->|Introspect khi cần| A1[AS instance A]
    R2 -->|Introspect khi cần| A2[AS instance B]
    A1 --> D[(Kho trạng thái có thẩm quyền)]
    A2 --> D
    A1 -->|Sự kiện sau commit| E[Event bus]
    E -->|Invalidation| R1
    E -->|Invalidation| R2
```

The diagram describes a **reference architecture**, not a mandatory OAuth 2.0 requirement. An AS may use multiple database replicas or another architecture; it may also omit an event bus if TTL/security budgets permit.

There are **two state propagation paths**:

1. **Pull path:** RS introspects the token via AS. When the AS reads new state and the RS does not use stale cache, the RS learns of revocation.
2. **Push path:** AS publishes revocation/policy-change events so the RS deletes caches or updates policy versions sooner.

Push paths can reduce detection time, but **must not be assumed to always deliver reliably**. A lost event, a restarting RS, or a network partition can leave an instance without the invalidation. TTL and cache-miss verification must still be clear.

## 5. Consistency levels to understand before designing

Consistency choices directly impact security and availability:

| Model | Property | Trade-off for token state |
| --- | --- | --- |
| **Strong/linearizable read** on critical state | Reading after a committed revoke observes new state per store guarantee | Reduces staleness, but may raise latency/lower availability on quorum loss |
| **Read-your-writes** within a session/flow | The writer sees its own updates | Other AS instances/RSes might not see them yet |
| **Eventual consistency** | Replicas converge if the system keeps operating | A replica may report active after revoke for an unbounded period if uncapped |
| **Bounded staleness** | Bounds age of stale data under defined operating conditions | Requires measuring/verifying replica lag and failure windows |
| **Event invalidation** | RS receives signal to purge cache before TTL | Depends on auth, delivery, and event recovery |
| **Short-lived tokens** | Tokens expire automatically after short period | Reduces max abuse window, does not replace revoke when urgent block needed |

**No option guarantees both absolute instant blocking after every revoke and always allowing every request during any network partition.** Systems must define priorities: for sensitive APIs, it is usually necessary to **deny access when a valid token cannot be proven** (*fail closed*).

At least three timestamps should be aligned:

- **`t_commit`**: state change is successfully committed by the authoritative AS/store.
- **`t_visible`**: AS instances serving introspection can observe the new state.
- **`t_enforced`**: RSes stop accepting the token per policy, including caches and authorization layers.

**`t_commit` is not synonymous with `t_enforced`.** Publishing a revoke event or returning HTTP 200 for a revoke request also does not by itself prove every RS has stopped accepting the token.

## 6. Revocation timeline: why caching slows synchronization

Suppose the authoritative AS commits revocation of `otk_X` at 10:00:05. The RS introspected the token at 10:00:00 and cached positive for a 30-second TTL.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache RS
    participant A as Authorization Server
    C->>R: Request với otk_X (10:00:00)
    R->>A: Introspect otk_X
    A-->>R: active true
    R->>K: Cache đến 10:00:30
    Note over A: Revoke commit lúc 10:00:05
    C->>R: Request lúc 10:00:12
    R->>K: Cache hit vẫn còn TTL
    K-->>R: active true từ trước revoke
    R-->>C: Có thể chấp nhận theo cache policy
    Note over K: Đến 10:00:30 cache hết hạn
    C->>R: Request tiếp
    R->>A: Introspect lại
    A-->>R: active false nếu AS thấy revoke
    R-->>C: Từ chối token
```

Without invalidation, the RS can continue using the verified snapshot **until TTL expires**. With lagging AS replicas, **a fresh introspection after revoke can still receive `active: true`** from an old replica; caching that result further extends the acceptance window.

In a simple bounded model:

```text
worst_case_revocation_visibility
  ≲ maximum_authoritative_state_read_lag
   + maximum_positive_cache_ttl
   + processing_and_network_margin
```

This is only an **architectural budget estimate** if each component has measurable limits. If replication lag is unbounded or an RS is allowed to use stale cache during outages, **no final block bound can be inferred** from the formula above.

For example, a target of "all RSes block token within at most 10 seconds after `t_commit`" requires that **the budget for replication, caching, and event propagation sum to under 10 seconds**, plus safety buffer. Setting TTL to exactly 10 seconds while ignoring other latencies **does not prove the target is met**.

## 7. Synchronizing state across Authorization Server instances

Before optimizing RS caches, ensure **AS instances evaluate authoritative state consistently**. Several design strategies:

### 7.1. Reading from a store with appropriate consistency guarantees

For sensitive revocation data, the AS can use a read source meeting required consistency (such as primary/leader reads or a properly designed consensus mechanism). This reduces cases where AS-2 introspects against a lagging replica. In return, latency and availability when the leader disconnects may be affected.

**Reading from primary does not automatically guarantee everything** if token and grant data live in separate stores without consistent transactions. Ensure all conditions needed for the `active` decision are observed under the same consistency contract.

### 7.2. Bounded replication and lag checks

An AS may use replicas to handle heavy load, but must measure **actual replication lag** and define how to handle replicas lagging past threshold. For instance, if a replica is behind by more than 2 seconds, the AS can route to a more consistent read source or **decline to confirm tokens active** when lacking evidence. Never silently return stale results indefinitely.

### 7.3. Grant state affecting multiple tokens

If a grant is revoked, the AS can:

- Write `grant.revoked_at` and join/link tokens to the grant on every introspection to evaluate;
- Or maintain a grant version/epoch, then compare token state against policy epoch;
- Or invalidate related tokens using operations with corresponding consistency guarantees.

Updating `grant.status` in one place is insufficient if introspection elsewhere **only checks `token.status` and ignores the grant**. Clearly define how grant revocation impacts already-issued access tokens.

### 7.4. Avoiding "split-brain" for revocation

During a network partition, two regions cannot arbitrarily both treat themselves as authoritative writers without conflict resolution rules. For access-blocking updates, prioritize models that **do not lose revocation events**; if a region lacks sufficient info to confirm active, it should return a verification error per policy rather than waving through.

## 8. Persisting state changes and post-commit events

A common bug is:

1. AS emits `token.revoked` event.
2. Process errors before committing the revocation transaction.
3. RS deletes cache, yet a new introspection sees the token active, creating inconsistent state.

Conversely, if AS commits revoke successfully then crashes before emitting the event, RSes receive no invalidation signal. Risk can be reduced via the **transactional outbox pattern**:

```mermaid
flowchart TD
    A[Nhận yêu cầu thu hồi] --> B[Transaction tại kho có thẩm quyền]
    B --> C[Cập nhật token/grant revoked]
    B --> D[Ghi outbox event cùng transaction]
    C --> E{Commit thành công?}
    D --> E
    E -- Không --> F[Rollback, không báo revoke đã commit]
    E -- Có --> G[Worker đọc outbox]
    G --> H[Publish event có ID và phiên bản]
    H --> I[RS xử lý: invalidate cache]
    H --> J[Audit và monitoring]
    I --> K[RS introspect lại khi cần]
```

The goal of an outbox is to **record state and the intent to emit an event in the same transaction**. Workers may replay events on failure; consumers therefore must be **idempotent**.

Example hypothetical internal event, **not a standard OAuth schema**:

```json
{
  "event_id": "evt-81f4",
  "type": "oauth.token.revoked",
  "issuer": "https://auth.example.test",
  "token_ref": "protected-fingerprint",
  "grant_ref": "grant-42",
  "state_version": 12,
  "committed_at": "2026-12-05T03:00:00Z",
  "correlation_id": "req-91ab"
}
```

Do not put **raw bearer tokens**, refresh tokens, client secrets, or unnecessary personal data onto the event bus. `token_ref` should be a protected internal identifier, permitting only authorized consumers to identify which cache entry needs invalidation.

## 9. Duplicate, out-of-order events, and revocation durability

Event buses usually do not guarantee "exactly-once, globally ordered delivery" in all configurations. Cases to handle:

| Case | Impact if consumer handles naively | How to handle |
| --- | --- | --- |
| **Event replayed** | Clears cache multiple times or triggers wrong workflows | Idempotent invalidation by `event_id`/version |
| **Event arrives out of order** | Old snapshot overwrites new state | Use version/epoch and rules forbidding regression to older states |
| **Event lost** | RS holds `active:true` until TTL expires | Ceiling TTL + replay/reconciliation mechanism |
| **Consumer restarts** | Loses in-memory data and offsets | Persist checkpoints/offsets, reprocess safely |
| **Producer crashes after commit** | Revoke succeeded yet event never sent | Outbox and publish retries |
| **RS partitioned** | Receives no events or introspections | Do not use cache past TTL, fail closed when lacking evidence |

A simple way to prevent "resurrected" state is to **delete caches upon receiving revoke events**, never writing `active:true` directly from events. Future introspection responses must be evaluated from a trusted state source, never using old events to restore permissions.

If using `state_version`, versions must be issued/compared within **the proper identifier scope** (token, grant, or tenant). Never treat local increments from two regions as a global ordering without coordination mechanisms.

### Idempotency and ordering affecting refresh token rotation

Refresh token rotation usually requires the old token to be **consumed only once**. Two concurrent refresh requests must be resolved via **atomic operations at the AS/state store**, not solely via eventual-consistency events. Events serve post-commit synchronization and auditing; they cannot replace atomic update conditions for issuing new tokens.

## 10. Consistent read/write on token issuance and renewal

State synchronization is not only about revocation. Immediately **after the AS issues a new opaque access token**, the RS may immediately call introspection through a different AS instance.

If the new token record has not replicated yet, the RS may receive `active:false` even though the Client just received the token. This is an example of a **read-after-issue visibility gap**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A1 as AS vùng A
    participant D as Kho trạng thái
    participant A2 as AS vùng B
    participant R as Resource Server
    C->>A1: Xin access token
    A1->>D: Ghi token mới
    D-->>A1: Commit theo hợp đồng
    A1-->>C: access_token mới
    C->>R: Gọi API ngay với token mới
    R->>A2: Introspect
    A2->>D: Đọc trạng thái token
    D-->>A2: Token mới chỉ thấy nếu replication phù hợp
    A2-->>R: active true hoặc trạng thái chưa quan sát được
```

To avoid bugs:

1. Define when a token is considered **successfully issued**: data committed for the introspection path must be readable.
2. Design **read-your-writes or read-after-issue** where needed; do not return the token to the Client before verification-required state is durable/visible per contract.
3. If the AS uses multiple regions, an approved consistency or routing strategy is needed; do not force Clients to retry tokens randomly until a replica sees them.
4. `active:false` caches, if any, must have short controlled TTLs: overlong negative caching can keep rejecting a new token even after replication completes.
5. With refresh token rotation, returning the new token and updating the old token must be managed as a single consistent unit.

**An `active:false` introspection result should not be flipped to `active:true` by the Client/RS simply because "the new token might not have replicated yet".** Availability optimizations must be implemented on the AS/infrastructure side with reliable verification; the RS still fails closed.

## 11. Synchronizing introspection cache results at the Resource Server

The RS may have local per-instance caches, shared caches, or a combination. These options carry trade-offs:

| Approach | Advantage | Challenge |
| --- | --- | --- |
| **Local cache per RS** | Low latency, little dependency on central cache | Each instance sees revoke at different times; invalidation fan-out |
| **Shared cache** | Easy to manage TTL and state across same-scope RSes | Metadata exposure if misauthorized, becomes an extra dependency point |
| **No positive cache** | Observes AS state more frequently | Higher AS load and latency; outages have broader impact |
| **Short TTL cache + push invalidation** | Reduces load and improves blocking speed | Needs secure events and recovery when missed |

A **cache key** should not be merely `hash(token)` in multi-issuer/RS/tenant systems. Introspection results can be scoped by the AS according to caller, audience, or policy. Cache keys must include contexts affecting the result:

- Token value via protected fingerprint/HMAC;
- Trusted **Issuer/AS**;
- Identity of the introspecting RS/caller and corresponding **audience**;
- Verified tenant, policy version when needed;
- Special conditions if the token is bound to sender/device.

**Do not cache business permissions permanently inside token metadata.** A valid token with scope `orders.read` must still be checked by the RS for permission on the specific order under current policy.

### Determining positive TTL

```text
if response.active is not exactly boolean true:
    reject_or_handle_according_to_policy()

remaining_lifetime = response.exp - now  # khi exp được AS cung cấp
positive_cache_ttl = min(
    configured_max_ttl,
    remaining_lifetime,
    maximum_revocation_staleness_budget,
    other_policy_limits
)

cache_only_if_ttl_positive_and_context_valid()
```

This is pseudocode; account for clock skew and manage TTLs using a **monotonic** clock on the RS when appropriate. If `exp` is absent, the RS needs a sufficiently trusted lifetime contract or should opt not to cache; missing `exp` must be denied if the contract requires it.

**Do not extend TTL** when the AS times out or the event bus is disrupted. Using an unexpired positive cache is a policy decision **accepting bounded staleness**, not proof that AS state is definitely still active.

## 12. Synchronizing scope, audience, and resource permissions

When a grant changes, the AS cannot always meaningfully mutate **scope/audience** of already-issued access tokens across every implementation.

For example, access token A once had `scope=orders.read orders.write`. An admin withdraws `orders.write` at time t1. Policy options include:

1. **Revoke token A**, requiring the Client to request a new token with the narrowed scope;
2. **Evaluate validity against current grant/policy** and return `active:false` for the old token;
3. In a stateful/opaque architecture designed to support it, **provide updated scope metadata** on fresh introspection, while defining how RS caches detect the change.

None of these options is automatically guaranteed by RFC 7662. **The AS–RS contract must specify how token state and granted permissions are updated**, especially for high-risk permissions. With locally signature-verified JWT access tokens, old claims stay inside the token; early revocation usually requires separate state checks.

Similarly, **audience must not be implicitly expanded** after issuance: a token meant for `orders-api` must never become valid at `billing-api` just because caches or metadata were mixed. The RS still verifies the exact audience even when `active:true`.

If permissions **on a record** change (e.g., user is removed from the group managing order 42), the RS must consult the business policy source in a timely manner. Token cache invalidation **does not automatically sync** membership caches or data permissions; separate lag budgets and mechanisms must be defined for this layer.

## 13. Do not turn "unverifiable" into "active"

Distinguish three practical states:

| Situation | What does RS know? | Safe action |
| --- | --- | --- |
| Authenticated introspection, `active:true`, sufficient metadata/constraints | Evidence exists to continue permission evaluation | Check scope, audience, exp, record permissions |
| Authenticated introspection, `active:false` | Token not considered active in queried context | Reject token |
| Timeout, connection error, `5xx`, malformed JSON, wrong RS credentials | **Cannot verify** current state | Do not grant access if no valid cache per policy |

**Fail closed** does not mean always returning `401 invalid_token`. If the AS is unavailable, the RS can return **`503 Service Unavailable`** or an appropriate infrastructure error so the Client does not mistakenly assume the session definitely expired.

When using caching:

- Unexpired positive cache may only be used if policy permits accepting that staleness and still checks request permissions.
- Expired cache **must not be resurrected** during outages.
- AS errors must not be written into cache as `active:true`.
- Do not use a **negative cache** `active:false` to mask infrastructure errors; if negative caching is used, TTL and cause must be properly distinguished.

Introspection retries need **finite timeouts, backoff/jitter, concurrency limits**, and per-token/context single-flight to avoid *thundering herds*. If an overloaded AS is hit with infinite retries from every RS, the outage can be prolonged.

## 14. Protecting sync paths and sensitive metadata

Synchronization paths are a security surface, not just operational plumbing:

- **Introspection:** use TLS, with RS authenticated and authorized at the AS. Do not let Clients specify endpoints; avoid SSRF or credential leaks on redirects.
- **Event bus:** authenticate producers/consumers, enforce topic ACLs, encrypt in transit, and filter event payloads.
- **Cache:** enforce read/write permissions, isolate issuer/RS/tenant when needed, bound TTL, and avoid exposing cache keys containing raw tokens.
- **State store:** control revoke/rotation operations, audit, and protect backups; avoid writing raw tokens anywhere.
- **Logs/tracing:** do not log `Authorization` headers, refresh tokens, RS credentials, or full introspection bodies.
- **Administrative events:** revocation requesters must be authenticated/authorized; forged events must not arbitrarily disable accounts or leak metadata.

A **forged revocation event** can cause denial of service if consumers trust arbitrary messages. Conversely, a forged **"token active" event** can be far more dangerous if consumers use it to write `active:true` into cache. The safe rule is **events can invalidate, yet only valid verification evidence from the AS grants access**.

```text
KHÔNG AN TOÀN:
onEvent({ token, active: true }) => cache.put(token, { active: true })

AN TOÀN HƠN:
onAuthenticatedRevokeEvent(event) => cache.invalidate(event.token_ref)
nextRequest => performTrustedIntrospectionIfNeeded()
```

## 15. Monitoring sync latency and compliance evidence

To claim "a revoked token will be blocked within 10 seconds", you must **measure from the AS to the final RS decision**. A dashboard showing only the count of emitted events does not prove that.

| Suggested metric/audit | What it measures | When spiking/alerting |
| --- | --- | --- |
| `token_revocation_commits_total` | Count of successful AS revoke commits | Check anomalous admin behavior |
| `revocation_commit_to_visible_ms` | Lag from commit until introspection on AS instances sees new state | Replica lag, slow cross-region sync |
| `revocation_commit_to_enforced_ms` | Lag from commit until RS stops accepting token | Revocation SLO breached |
| `event_outbox_backlog` and `event_delivery_lag_ms` | Pending events or slow consumer processing | Invalidation lagging behind |
| `introspection_active_false_rate` | Trend of inactive token results | Policy changes, revokes, expirations rising |
| `introspection_latency_ms` p50/p95/p99 | Cost of reading state at AS | RS tail latency increasing |
| `introspection_cache_hit_ratio` | Ratio of RS cache usage | Can tune TTL while keeping revoke budget |
| `introspection_error_rate` | Timeouts/`5xx`/caller/schema errors | RS forced to fail closed more often |
| `refresh_token_reuse_detected_total` | Detection of old refresh token reuse | Possible replay or race/lost response |

Names above are **examples**, not a standard metric suite. Do not attach raw tokens, `sub`, emails, or fingerprints as high-cardinality labels. When investigating an incident, use protected audits with **correlation IDs**, internal token references, and narrow access scope.

### How to measure `t_enforced`?

For a revocation test, record `t_commit` when the AS confirms the authoritative transaction committed. Send test requests to **each RS instance/zone** with the token; record the last timestamp the API accepted and the first timestamp it consistently denied. Also trace AS introspection responses, cache hits, event deliveries, and failovers to pinpoint root cause.

A test that merely calls `POST /revoke` and checks `HTTP 200` **is insufficient** to prove the SLO. Nor can the entire system be inferred from a single RS when caches and routing differ.

## 16. Design example: requirement to block within at most 10 seconds

Suppose a system handling sensitive data sets the requirement: "After the AS commits revoke, every RS must stop allowing that access token within no more than **10 seconds**, under published operating assumptions."

An **illustrative** budget, not standard values:

| Component | Target limit |
| --- | ---: |
| Lag for new AS state to be readable across all introspection points | 1 second |
| RS maximum positive cache TTL | 6 seconds |
| Network, processing, and inter-instance/clock margin | 2 seconds |
| Buffer | 1 second |
| **Total budget** | **10 seconds** |

If **replica lag exceeds 1 second**, the system needs alerting and appropriate handling, such as reading from a consistent source or declining to confirm active when lacking evidence. If an RS holds a 30-second cache or auto-extends TTL on network loss, **the 10-second requirement is not met**.

Event invalidation can help block sooner, yet if the guarantee relies on events, delivery, retries, auth checks, offline consumer handling, and final deadlines must all be defined. Never take a 100 ms average event latency and claim "every RS blocks within 100 ms".

### Practical design workflow

1. **Define scope:** individual token, grant, user session, or entire Client must be blocked?
2. **Choose authoritative source** and commit point for revoke; define how introspection evaluates token + grant.
3. **Define consistency** of AS replicas, especially for revocation, new token issuance, and rotation.
4. **Bound cache TTL** by `exp` and revoke budget; partition cache by trust context.
5. **Implement invalidation** if needing a tighter SLO than TTL; prepare recovery when events are missed.
6. **Specify fail closed** when AS/cache lacks valid evidence.
7. **Test multi-region** with network partitions, restarts, event reordering, and replica lag; measure results at the RS.

## 17. Critical failure scenarios to test

| Test | Condition created | Expected result |
| --- | --- | --- |
| **Normal revoke** | AS commits revoke then RS re-introspects | Token denied per new state |
| **RS holds positive cache** | Cached `active:true` prior to revoke | Not accepted past approved TTL/budget |
| **AS replica lags** | AS-2 reads pre-revoke version | Does not exceed committed consistency bound; alerts past threshold |
| **Outbox worker crashes** | Revoke committed, worker not yet published | Event resent or ceiling TTL still protects |
| **Duplicate event delivered** | Consumer receives same `event_id` multiple times | Idempotent handling, no erroneous side effects |
| **Out-of-order event** | Old version arrives after new version | Does not restore access from stale data |
| **Consumer restarts** | RS offline while AS emits revoke | Cache does not outlive bounds; replay/reconcile as needed |
| **Network partition** | RS loses connection to AS, cache TTL expires | Do not grant access |
| **AS timeout/`5xx`** | No valid introspection | Do not turn failure into `active:true` |
| **Newly issued token** | Introspect via another replica right after issuance | Result obeys read-after-issue contract |
| **Overlong negative cache** | New token temporarily received `active:false` from lagging replica | Not denied beyond configured TTL |
| **Two concurrent refreshes** | Same rotating refresh token used twice | Succeeds only once per policy, atomic update |
| **Lost refresh response** | AS committed rotation yet Client timed out | No blind retries, designed recovery handled |
| **Revoke entire grant** | One grant has multiple access tokens | Related tokens handled per policy |
| **Scope change** | `orders.write` withdrawn from grant | RS stops accepting withdrawn right within budget |
| **Audience/issuer change** | AS migration or RS config change | Old cache never allows wrong-issuer/audience token |
| **Multi-tenant cache** | Two tenants use similar token/subject references | No metadata or permission leakage across tenants |
| **Clock skew** | AS/RS clocks have controlled drift | Token does not outlive policy, TTL computed safely |

Combine **contract tests** with a mock AS controlling time, versions, and responses, alongside **integration tests** on real systems to confirm transactions, replication, cache invalidation, and final outcomes at the RS. Do not replace end-to-end testing with unit tests that only check an event was published.

## 18. Comparison with JWT when evaluating state synchronization

| Topic | Opaque access token + introspection | Locally verified JWT access token |
| --- | --- | --- |
| Authoritative state | AS typically manages token/grant state | AS issues signed token; RS may rely only on claims and keys |
| Verification at RS | Calls introspection or uses verified cache | Verifies signature, `iss`, `aud`, `exp`, scope locally |
| Early revocation | AS can return `active:false` once new state is visible | Needs denylist, introspection, or extra state mechanism if immediate block needed |
| Sync latency | AS replica lag, network, and introspection cache | Denylist/key/policy cache, or waiting for token expiry |
| When AS unavailable | Cache misses may fail to verify | RS can keep verifying locally if keys remain valid and policy allows |
| Permission protection | RS still checks scope, audience, record permissions | RS also checks similar conditions |

**JWT does not mean "stateless"**; JWT systems can add session stores, denylists, or token versions. **Opaque tokens do not guarantee instant revocation** just because they are references: it still depends on where state is read, sync capability, caching, and failure behavior.

Choose the model based on **latency, verification cost, revocation limits, and fault tolerance** requirements, not merely token size or format.

## 19. Pitfalls to avoid

1. **"Once AS commits revoke, every RS stops accepting the token immediately."** Not if caches or replicas remain stale.
2. **"Replicating a `status` column between databases completes synchronization."** No. Grants, expiration, policies, events, and proper caching are needed.
3. **"With revoke events, TTL is unnecessary."** No. Events can be lost, delayed, or arrive out of order.
4. **"Introspection returning `active:true` guarantees reading the latest state."** Not if AS reads a lagging replica or the system permits staleness.
5. **"On AS timeout, temporarily treat the token as active."** No. Without valid evidence, fail closed.
6. **"Revoking a refresh token always revokes all access tokens."** Revocation scope depends on AS policy and grant/token relationships.
7. **"Can use an `active:true` event to reopen cache without verification."** No. Access grants must rely on trusted verification.
8. **"If a newly issued token gets `active:false`, RS should wave it through."** No. Fix consistency at AS, never bypass validation.
9. **"One test showing RS denies after revoke is enough."** Not when multiple instances, regions, cache layers, and network partitions exist.
10. **"Scope/audience already in cache means no need to re-check per request."** No. RS must still check route, resource, and current policy.
11. **"JWT solves synchronization better because there is no cache."** JWTs typically avoid per-request introspection, yet early revocation/permission changes have their own synchronization challenges.

## 20. Self-check questions

1. Distinguish `t_commit`, `t_visible`, and `t_enforced` in a revoke event.
2. Why can `active: true` from an AS replica be stale state even after the primary AS committed revoke?
3. RS has a 30-second positive cache TTL, revoke target 10 seconds: when does that configuration fail?
4. Which failure between writing revoke and emitting events does the transactional outbox solve?
5. Why must consumers be idempotent and handle out-of-order events?
6. A token just issued in region A returns `active:false` on introspection in region B: what consistency bug could this be?
7. If AS times out and cache expires, what must the RS do to fail closed?
8. Why must cache keys include issuer, RS identity, and tenant when those contexts affect introspection results?
9. In what atomicity requirement does refresh token rotation differ from emitting state events?
10. Which metric proves RSes actually stopped accepting tokens within SLO after revoke?
11. When `orders.write` permission is withdrawn, why might clearing the introspection cache alone be insufficient?
12. Where do opaque and JWT differ regarding state synchronization paths and early revocation requirements?

**Takeaway:** **Token state synchronization** ensures every verification decision relies on **sufficiently fresh authoritative state**, across AS replicas, introspection, RS caches, and invalidation mechanisms. For **opaque access tokens**, `active` returned by the AS must accurately reflect expiration, grants, revocation, and policies; the RS continues verifying **issuer, audience, scope, and resource permissions**. Design must define **consistency levels, commit points, staleness budgets, event handling, TTLs, and fail closed**, and then **measure end-to-end revocation time** across all RSes—never equating "recorded revoke" with "blocked access".
