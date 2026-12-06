# Bounded Retries and Idempotency Checks

Suppose a cart view request calls Redis `GET` and hits a timeout. A single retry might ride out a brief network blip. However, if the application is executing `INCRBY` to increment sales counts or running a cache-update script, a timeout can happen **after Redis has already executed the command**: resending it risks applying the update **twice**. Conversely, if every layer in the application retries three times on its own, a single request can trigger dozens of source calls, pushing an already overloaded Redis or PostgreSQL down faster.

Therefore, designing cache retries requires answering two independent questions: **Should this operation be retried?** and **If retried, at most how many times, for how long, and under what load budget?** The first question concerns **idempotency**, uncertain outcome states, and data versions. The second concerns **deadlines, backoff, jitter, circuit breakers, bulkheads, single-flight, overload, and user experience**. A retry is useful only if it preserves business semantics without destabilizing the whole system.

The lesson **"Bounded Retries and Idempotency Checks"** belongs to the **Fault Tolerance** chapter in the **DATA_CACHING** module. The module's goal is designing caches to **reduce latency and source load**, while controlling **correctness, freshness, and capacity** using cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, **Caffeine, Redis, and Spring Cache**. We examine GET/SET/DEL/INCR/Lua/CAS scenarios, HTTP and event consumption, end-to-end retry capping, Java/Redis examples, fault tests, and operational criteria.

## 1. Retry and Idempotency Are Two Different Properties

**Retry** means re-executing an operation after an error or uncertain outcome, hoping the next attempt succeeds.

**Idempotency** of an operation means executing the same operation multiple times has **an end effect per contract indistinguishable from executing it once**. The familiar mathematical definition:

\[
f(f(x)) = f(x)
\]

For instance, setting `status = PAID` can be idempotent if free of extra side effects. Incrementing `counter = counter + 1` is non-idempotent because running it twice produces a different outcome than once.

**An idempotent operation should not necessarily be retried infinitely.** Every attempt still spends CPU, connections, bandwidth, locks, and user wait time. Conversely, a non-idempotent operation **can still be retried safely** if the application uses **idempotency keys, deduplication, version checks, or state machines** to block duplicate side effects.

### Intuitive Examples

```text
SET currentStatus = "PAID"
Repeated with same value, same conditions:
    usually leaves the final state unchanged.

INCRBY paidOrderCount 1
Repeated twice:
    paidOrderCount increases by 2 instead of 1.

GET product
Repeated:
    makes no active state mutation under Redis GET semantics,
    yet may return a different snapshot if a writer interleaves.

DEL cacheKey
Repeated with no concurrent writer:
    same absent state.
Yet if a fresh SET happens between two DELs:
    the second DEL can delete the fresh entry!
```

**Do not judge idempotency solely by Redis command name**; consider TTLs, versions, concurrent writers, time, and business side effects.

## 2. A Cache Miss Is Not an Error to Retry

When Redis processes `GET key` successfully and returns nil/null, that is a **valid cache miss**. Immediately sending three more `GET`s for the same key usually adds no information: the key remains absent, whereas the data source knows whether the product exists.

Classify before building policies:

| Outcome | Nature | Basic Action |
| --- | --- | --- |
| `HIT_VALID` | Valid value exists, fresh enough, matching scope | Return value |
| `MISS` | Cache confirms no entry | Hand off to bounded source loader |
| `HIT_STALE` | Entry exists but lacks sufficient freshness | Follow soft/hard deadlines and stale policy |
| `CACHE_UNAVAILABLE` | Redis timeout, connection drop, or unroutable | May perform short read retry if budget left; else degrade/fallback |
| `CACHE_DECODE_ERROR` | Received unreadable payload | Do not network-retry to "fix" schema |
| `SOURCE_NOT_FOUND` | Source confirms non-existence | Domain NOT_FOUND; negative cache if allowed |
| `SOURCE_TIMEOUT` | Source unresponsive | Retry read only when truly safe and within budget |
| `WRITE_OUTCOME_UNKNOWN` | Write command may have run before timeout | **Never resend blindly** if non-idempotent |

Key decision point: `MISS`, `CACHE_UNAVAILABLE`, and `SOURCE_NOT_FOUND` must follow **three distinct logic branches** even when the final UI occasionally displays "no data" for each.

## 3. Uncertain Outcomes After Timeouts

A client-side timeout does not necessarily mean Redis never ran the command.

```mermaid
sequenceDiagram
    participant App as Application
    participant Net as Network
    participant Redis as Redis node
    App->>Net: INCRBY counter 1
    Net->>Redis: INCRBY counter 1
    Redis->>Redis: counter: 40 -> 41
    Redis--xNet: Reply lost in transit
    Net--xApp: Timeout
    Note over App: Unknown whether counter incremented
    App->>Redis: Retry INCRBY counter 1
    Redis->>Redis: counter: 41 -> 42
    Redis-->>App: 42
```

The caller receives `42` even though the business event required incrementing once from 40 to 41. **The bug lies in retrying without knowing the first attempt's outcome**, not a lack of Redis atomicity: each `INCRBY` stayed atomic.

Similar situations occur with:

- Redis `ZINCRBY` incrementing ranking scores.
- `LPUSH`/`RPUSH` appending events to lists.
- `SADD` is usually idempotent for single-element membership, yet external side effects may not be.
- A Lua script both mutating data and returning an error/timeout.
- Commands creating a lease/lock with TTL and token.
- Sending messages or webhooks to invalidate/materialize data.
- Writing DB transactions where the client times out during COMMIT.

**Timeout is a caller-observed result, never proof that side effects did not happen.**

## 4. Three Questions to Answer Before Every Retry

Before writing `retry(3)`, determine:

1. **Operation:** pure read, value overwrite, increment, state transition, or side-effecting action?
2. **Failure stage:** definitely unsent, sent without reply, or explicit error code confirming non-execution?
3. **Retry contract:** given the same request ID and input, does resending yield a **single unique business outcome**?

Examples:

```text
GET Redis timeout:
    read-only -> may retry within budget.

SET cache payload rev42 timeout:
    same value can be rewritten, yet must check TTL,
    current version, and interleaved rev43 writers.

INCRBY counter 1 timeout:
    unsafe without deduplication.

DEL cacheKey timeout:
    consider whether key may have been refilled with newer rev between DELs.

DB write/create order timeout:
    needs idempotency key and durable outcome store;
    never unconditionally retry POST/INSERT.
```

**Idempotency must be defined by observable business effects**, not merely syntactic simplicity.

## 5. Classifying Errors by Recoverability

Not every exception warrants a retry.

| Error | Usually Retry? | Reason / Caveat |
| --- | --- | --- |
| Brief Redis GET network timeout | Maybe once within deadline | Read may recover |
| Redis connection reset/failover | Maybe when client can reroute | Must bound load and time |
| Redis `MOVED`/`ASK` | Let cluster-aware client handle | Routing, not business miss |
| Redis `TRYAGAIN` | Maybe short backoff | Temporary cluster state |
| Redis `CLUSTERDOWN` | Limited; breaker/fallback | Do not loop until cluster returns |
| Pool acquisition timeout | Usually shed load, avoid multiplying retries | Pool choked by overload |
| Invalid JSON/schema version | Never retry same bytes | Persistent until fixed/invalidated |
| Redis `NOAUTH`/`NOPERM` | Never hot-retry | Wrong permissions/config |
| Cache MISS | Never pointlessly retry cache GET | Read source via loader |
| Source DB `NOT_FOUND` | Never retry as transient error | Domain result |
| DB transient read timeout | Maybe if read is safe and budget remains | Avoid amplifying DB load |
| Duplicate event ID | Do not reapply delta | Outcome already applied or confirmed |
| Serialization bug/NPE | Never auto-retry | Repeats error and storms |
| Memory/CPU overload | Usually shed load/breaker | Retries add pressure |

Inspect error translation in your exact Redis client/Spring Data Redis version, timeout settings, and driver version. Never build policies via `catch(Exception e)` and retry everything.

## 6. Retry Layers and the Risk of Call Multiplication

A request may traverse:

```text
Mobile client
  -> Gateway
      -> Spring API
          -> Redis client
              -> Redis Cluster / source
```

If **four layers** each allow up to three attempts for the same downstream action, calls at the bottom layer in the worst case can reach:

\[
3^4=81\text{ attempts}
\]

This is an **illustrative upper bound** for nested retries; not every system generates 81 calls. Yet it shows no layer can treat `maxAttempts=3` as "small" without knowing retries below it.

### A Pragmatic Rule

- Designate **one boundary responsible for application retries** per operation.
- Know how many internal retries/redirects the driver performs.
- Propagate request deadlines down through layers.
- Layers must not reset deadlines and attempt budgets on their own.
- Use circuit breakers and bulkheads when error rates climb.
- Clients/gateways should retry only semantically safe requests to avoid amplifying traffic.

**"At most three attempts" must apply across the entire call path**, not just one annotation.

## 7. Retry Budgets Include Both Time and Resources

A solid retry configuration defines at least:

- **max attempts**: number of tries, *including the first*.
- **per-attempt timeout**: maximum duration per network call.
- **overall deadline**: final cutoff for the whole operation.
- **backoff**: pause before the next attempt.
- **jitter**: randomness to spread retries out.
- **retryable error classifier**: allowed error families.
- **concurrency/QPS budget**: how many attempts the source/cache can bear.
- **idempotency precondition**: whether re-execution is safe.
- **cancel/interrupt policy**: how expired requests stop waiting.
- **metrics**: attempted/recovered/exhausted/rejected.

Example: a request has **250ms** to complete; other business logic needs ~100ms. The cache path has ~150ms for read/cache retry:

```text
T=0..30ms   Redis GET attempt 1
T=30..45ms  jittered wait
T=45..75ms  Redis GET attempt 2
T=75ms      Stop retries; use remaining budget for source
```

Numbers are illustrative; no single config fits all systems.

### The Deciding Inequality

\[
\sum_{i=1}^{N} t_{\text{attempt},i}
+\sum_{i=1}^{N-1} t_{\text{backoff},i}
\le D_{\text{operation}}
\]

If each attempt timeout is 200ms and the deadline is only 100ms, the config contradicts itself. **Never start a new attempt when remaining time is insufficient for meaningful work.**

## 8. Exponential Backoff: Calculation and Limits

A common strategy:

\[
d_i = \min(d_{\max},d_0\cdot2^{i-1})
\]

with:

- `d_0`: base delay before the first retry.
- `i`: retry index, starting at 1.
- `d_max`: delay ceiling.
- Retry count must be **bounded**.

Example `d0=20ms`, `dmax=160ms`:

| Retry # | Unjittered Delay |
| --- | ---: |
| 1 | 20 ms |
| 2 | 40 ms |
| 3 | 80 ms |
| 4 | 160 ms |
| 5 | 160 ms |

With 5 retries, total delay is 460ms, **excluding command execution time**. With a 200ms request deadline, this config is unsuitable.

### Why Jitter?

Thousands of JVMs observe a Redis timeout at T0. If all sleep exactly 20ms and retry together, they create a **synchronized retry wave**.

Example full jitter:

\[
d_i^{\text{jitter}}
\sim U(0,\min(d_{\max},d_0\cdot2^{i-1}))
\]

Retries spread across time. **Jitter does not replace total attempt caps or overall deadlines.** Under severe overload, better is **zero retries**, opening the breaker or returning degraded.

## 9. Should `Retry-After` Be Used?

For HTTP 429 or 503, servers can send a `Retry-After` header advising when to retry if appropriate.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Cache-Control: no-store
```

Meaning in this example: the client may wait roughly 5 seconds before resending—**not a guarantee the backend recovers in 5 seconds**.

In the Redis protocol, there is no per-GET-error HTTP `Retry-After` equivalent. Drivers/clients apply configured retry policies based on Redis error type and deadlines.

**Do not attach `Retry-After` to every error response**; use it only when subsequent requests have a reasonable chance of succeeding without causing harm. Clients must also check whether write requests carry idempotency keys.

## 10. Idempotency Assessment Table for Common Redis Commands

| Operation | Repeating Same Command Idempotent? | What to Check When Retrying |
| --- | --- | --- |
| `GET K` | Read-only for Redis data | May return different value if writer interleaved; check deadline and rate |
| `MGET K1 K2` | Read-only | Multi-key read does not form a DB transaction snapshot |
| `EXISTS K` | Read-only | Does not verify business source |
| `TTL/PTTL K` | Read-only | Value/TTL may change over time |
| `SET K V` | Same final value without other writers | May overwrite a newer revision |
| `SET K V EX 30` | **Not strictly** regarding expiry | Repeating resets TTL, potentially breaching hard freshness |
| `SET K V NX` | Conditional write only if absent | Retry may receive "not set" even though attempt 1 succeeded |
| `DEL K` | Final key absence without concurrent writers | Late DEL can delete a fresh entry |
| `UNLINK K` | Similar to DEL for logical removal | Still races with new writers |
| `EXPIRE K 30` | Not idempotent for expiry timestamp | Resets remaining TTL |
| `EXPIREAT K timestamp` | Same absolute expiry if timestamp kept fixed | Concurrent newer versions still need guards |
| `GETEX K EX 30` | GET also mutates TTL | Not a pure read |
| `INCR / INCRBY` | **No** | Retry can add twice |
| `DECR / DECRBY` | **No** | Retry can subtract twice |
| `ZINCRBY` | **No** | Score can increment twice |
| `LPUSH / RPUSH` | **No** | Can append duplicate elements |
| `SADD K member` | Membership is idempotent | Return count differs; external side effects must be checked |
| `HSET K field value` | Same field/value in isolation yields same final state | Concurrent writes/revisions, TTLs, and external effects |
| `EVAL / FUNCTION` | **Script/function-dependent** | Must review all writes and retry tokens |
| `PUBLISH` | Does not guarantee idempotent delivery | Duplicate/lost messages and consumer contracts |

This table addresses **state effects**, not claiming retrying all read-only commands is always beneficial. Even `GET` can cause overload when retried en masse.

## 11. Distinguishing "Same Return Value" from "Same Effect"

An operation can return different responses across executions while keeping its **business effect unchanged**.

Example `SET K V NX`:

```text
Attempt 1:
    key absent -> SET succeeds
    reply lost

Attempt 2:
    key already exists -> SET NX does not write
    caller sees false
```

If the caller concludes from `false` that "my request failed," it can raise false failures even though **the key holds the exact value attempt 1 created**. Determining the business outcome requires an **ownership token/idempotency key**, or reading and checking whether the stored value belongs to the same request.

Conversely, receiving `200 OK` on two attempts does not prove a side effect ran only once if the request created two events or two orders.

**Idempotency is an end-to-end property**, not just a status code or return value.

## 12. Redis `GET`: Retrying Can Be Safe Yet Must Be Bounded

A pure Redis GET mutates nothing, so one short retry after a transient network failure is often reasonable if the request deadline allows.

```text
GET K -> TIMEOUT
  if retryable AND remainingBudget >= threshold:
      wait with jitter
      GET K again
  else:
      mark CACHE_UNAVAILABLE
      fallback via bounded source loader or degrade
```

Do not do:

```java
while (true) {
    try {
        return redis.opsForValue().get(key);
    } catch (Exception ignored) {
        // Infinite loop burns CPU and makes Redis worse.
    }
}
```

### Points to Verify

- Does the driver have its own retries/redirects for Redis Cluster?
- Does a wrapper turn `GET` into `GETEX`, mutating TTL?
- Are timeouts separated into connect, pool-acquire, and command?
- Are Redis errors classified before deciding to retry?
- When attempts exhaust, does the system return **CACHE_UNAVAILABLE** or fake MISS?
- On DB fallback, is there a global source budget?
- If the request cancelled, do new attempts stop?

**Even a retried failure that eventually succeeds needs a metric**: counting only final successes lets infrastructure degrade long before users see errors.

## 13. `SET`, TTL, and the Risk of Extending Source Data Age

Suppose a cache snapshot was verified at `T=0` and business permits use until `T=60`.

```text
T=0  SET K valueRev42 EX 60
T=55 Retry SET K valueRev42 EX 60
T=60 Hard freshness ends
T=80 Redis still holds K because retry extended TTL to T=115
```

Same payload and same key are **insufficient** to call a retry safe under a **freshness** contract.

A better option:

- Store `hardExpiresAt=T60` inside the envelope.
- Expire by **absolute deadline** where appropriate.
- Before putting, compute remaining TTL from the original hard deadline, not from retry time.
- Guard against a newer source revision having superseded it.
- Never put snapshots already past their hard deadline.

```text
remaining = hardExpiresAt - now

if remaining <= 0:
    do not cache
else:
    put with TTL <= remaining (accounting for clock skew)
```

If multiple JVMs have clock skew, use a trusted time-source policy; do not rely solely on unsynchronized clocks for strict freshness guarantees.

## 14. Is `DEL`/Invalidation Idempotent Under Concurrent Writers?

For an absent key's state, calling `DEL K` twice consecutively has the same final effect as once if **no operations interleave**.

However:

```mermaid
sequenceDiagram
    participant W as Writer event handler
    participant R as Reader
    participant C as Redis cache
    W->>C: DEL K (invalidation rev43)
    C-->>W: Reply timeout after DEL succeeded
    R->>C: SET K = rev43 (fresh load)
    W->>C: Blindly retry DEL K
    Note over C: Deletes fresh rev43 too
```

In this example, retrying DEL lowers hit rates and causes a miss storm, though not yet stale data. If the key carries a **version floor/tombstone** or special region protocol, blind deletion can also erase consistency state.

### Handling Guidelines

- Invalidation events carry **event ID/source revision**.
- Use **generation-based cache keys**: bump generation rather than DELing every variant.
- Delete/update only if current revision does not exceed event revision, when needed.
- Maintain version floors so old loaders cannot refill lower revisions.
- Retry inside durable queues with ordering/coalescing instead of per-request re-deletion.
- Depending on contract, duplicate DELs may be tolerable if the only cost is an extra miss; however, **understand the consequences**.

**Never call DEL "completely safe" simply because it is idempotent in a concurrency-free key model.**

## 15. `INCRBY` and Counters Cannot Be Retried Blindly

Case where `OrderPaid` updates `paidOrderCount`:

```redis
INCRBY "paid-count:{tenant-A:2026-12-05}" 1
```

After a timeout, you cannot tell whether the counter incremented. If retried:

```text
Business fact: one order moves PENDING -> PAID
Attempt 1 increments count 1250 -> 1251, reply lost
Attempt 2 increments count 1251 -> 1252
DB has only one transition
Redis count is off by one order
```

An event broker redelivering a message after a crash causes the exact same issue, even when Redis never timed out.

### Proper Business-Layer Solution

1. Attach a **stable event ID** or transition identity.
2. Check whether the event has already been applied.
3. Apply the delta **at most once** per event/transition.
4. Keep the check and write inside an appropriate atomic scope.
5. Maintain **reconciliation with the authoritative source** because Redis can still lose state.
6. Define policy for when dedup markers expire and event replays return.

**Adding exponential backoff alone cannot fix double counting.** It merely changes when the bug happens.

## 16. Idempotency Key and Deduplication Example

An event:

```json
{
  "eventId": "evt-payment-943",
  "aggregateId": "order-42",
  "aggregateRevision": 18,
  "eventType": "ORDER_PAID",
  "tenantId": "tenant-A",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Use `eventId` to identify duplicates:

```text
If eventId already processed:
    do not apply count/sum delta again

Else:
    validate event transition/revision
    apply delta
    mark eventId processed
```

**Trap:** if `mark processed` and `apply delta` are two separate Redis commands:

```text
SET dedup:E1 1 NX
(process crash)
INCRBY count 1 never happens
```

then the event is marked processed while the counter **never incremented**. If you reverse the order:

```text
INCRBY count 1
(process crash)
SET dedup:E1 1 NX never happens
```

then redelivery **increments a second time**.

Thus you need **atomic composition** inside one Redis slot or a transaction in the durable source/read model.

## 17. Redis Lua: Atomic Check + Apply + Dedup in One Slot

A condensed pattern using two keys with the same hash tag:

```text
counter key = sales:{t-A:2026-12-05}:paid-count
dedup key   = sales:{t-A:2026-12-05}:processed-events
```

Redis Lua pseudocode:

```lua
-- KEYS[1] = counter String initialized from source baseline
-- KEYS[2] = Set containing applied eventIds
-- ARGV[1] = verified, non-empty eventId
-- ARGV[2] = signed integer delta as string
--
-- Both keys MUST share a hash slot in Redis Cluster.
-- Illustrative mechanism only; normalize retention/recovery.

if redis.call('EXISTS', KEYS[1]) == 0 then
    return { -2, 0 }  -- missing baseline: do not INCR from fake 0
end

if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return { 0, redis.call('GET', KEYS[1]) }  -- duplicate
end

-- Atomic INCRBY on counter, yet consider overflow errors,
-- validation, memory, dedup TTL, and Redis failover.
local after = redis.call('INCRBY', KEYS[1], ARGV[2])
redis.call('SADD', KEYS[2], ARGV[1])
return { 1, after }
```

A Redis script invocation executes **atomically with respect to Redis command interleaving** on an appropriate node; two script requests cannot interleave between commands. Still, distinguish:

- Redis Lua **does not roll back writes already executed if the script hits a runtime error** later on.
- Validate arguments/key types and failure conditions **before** mutating state; the script above lacks full production validation.
- If `INCRBY` succeeds and `SADD` errors, partial state may remain; recovery is needed.
- Dedup sets can grow large in memory, needing retention and event replay horizons.
- Redis crashes/failovers can lose counters and dedup markers depending on durability mode.
- Markers only prove "this event ID was processed in this state"; they do not solve **out-of-order events**.
- On script timeout, the caller can resend the **same eventId**; if the first script succeeded and the marker remains, the second call will not add again. That is the value of idempotency.

**For exact/audit reporting**, prefer maintaining aggregates in DB transactions with a dedup table, using Redis solely to cache snapshots. The Lua example suits only explicit durability/reconciliation contracts.

## 18. Deduplication Does Not Replace Ordering and Source Versions

Suppose an order transitions:

```text
rev5 = PENDING
rev6 = PAID
rev7 = REFUNDED
```

The consumer receives `rev7` before `rev6`:

```text
Apply rev7: paidCount -1
Apply rev6: paidCount +1
Final count may wrongly reflect non-REFUNDED state
```

Even though each event ID applied once, **ordering** broke it.

Strategies:

- Partition brokers by aggregate ID, preserving ordering within guaranteed scopes.
- Per-aggregate `lastAppliedRevision` with gap detection.
- Finite rejection/buffering/replay for late events.
- Recompute from source instead of applying deltas when old/new transitions cannot be verified.
- Build projection snapshots with watermarks, idempotency, and reconciliation.
- When updating caches, use monotonic revisions/floors per scope.

**Idempotent delivery** does not equal **correct business state**. Versioning, ordering, and source verification are also required.

## 19. How Long Must a Dedup Marker Live?

If events can replay after 7 days while Redis markers only live 60 seconds:

```text
Day 1: E1 processed, marker TTL=60s
Day 2: marker expired
Day 7: E1 replayed -> treated as new event -> double count
```

Thus **dedup retention must cover the duplicate/replay horizon** per contract. If markers cannot live indefinitely in Redis, you need:

- Durable markers stored in the DB inside the projection transaction.
- Monotonic per-aggregate revisions when events have ordering/gap semantics.
- Snapshots+watermarks marking applied stream positions.
- Periodic projection rebuilds from source.
- Explicit replay/backfill/reset generations.

**A cached value's TTL is not necessarily the right TTL for a deduplication marker.** A 1-day TTL on a daily counter does not mean events from that day cannot replay two days later.

## 20. "Processed" State Must Be Scoped to Business Operations

`eventId=E1` may feed multiple pipelines:

```text
E1 -> update paidCount
E1 -> update paidSum
E1 -> invalidate categorySummary
E1 -> audit publication
```

If all consumers share a single marker `processed:E1` while performing different side effects, the second consumer sees the marker and **skips work it never performed**.

Design explicit identities:

```text
dedup:<pipeline-name>:<projection-version>:<event-id>
```

Or per-projection transactions/processed offsets. Markers must identify the **operation/subscriber scope**, not just a global event ID.

If a metric definition change v4→v5 requires backfilling, v4 markers should not block v5 projections from recomputing validly. Conversely, retrying the exact v5 operation should retain v5 idempotency.

## 21. Cache-Aside PUT: Preventing Stale Overwrites Matters More Than Retries

Two source loads:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant B as Reader B
    participant DB as PostgreSQL
    participant C as Redis cache
    A->>DB: Read Product rev42
    DB-->>A: rev42
    B->>DB: Read Product rev43
    DB-->>B: rev43
    B->>C: SET key=rev43
    A->>C: Late retry SET key=rev42
    Note over C: rev43 gets overwritten back to rev42!
```

Repeating `SET key value` with the same value is idempotent **in isolation**. With concurrent writers/loaders, however, a late retry **must not overwrite a newer value** when freshness contracts demand monotonic revisions.

### Measures

1. Payloads carry a meaningful `sourceRevision` or generation.
2. Cache puts succeed **only if the candidate is not lower than current revision/floor**.
3. Compare-and-set within an atomic cache scope when needed.
4. Preserve tombstones/floors across invalidations, since `DEL` removes current values.
5. Never reset hard deadlines on retries.
6. For requests requiring `minRevision`, never return lower-revision cached values.
7. If the source versions per-tenant aggregates, use the exact revision for that scope.

**Retry-safety is a data/concurrency problem, not just SET syntax.**

## 22. Version Guard via Redis Script: Principles

A cached envelope:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 43,
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "priceMinor": 250000
  }
}
```

The adapter can keep:

```text
value key: product:{tenant-A:p-42}:value
floor key: product:{tenant-A:p-42}:revision-floor
```

In Redis Cluster, both keys must share **the same hash slot** if a script accesses both. Pseudocode:

```text
if candidate.revision < max(currentValue.revision, revisionFloor):
    reject stale put
else:
    put value preserving source hard deadline
    update floor when justified
```

If the floor key expires or gets evicted before old loaders finish, stale fills can still happen. Size floor retention to the maximum stale in-flight window and consistency SLO, or verify revisions at the source.

**An atomic Redis script cannot create an atomic transaction with PostgreSQL.** For pricing/inventory decisions, the source transaction remains authoritative.

## 23. Retries and Distributed Locks: Do Not Delete Someone Else's Lock

Stampede prevention may use a Redis lease:

```redis
SET "lock:{tenant-A:p-42}" "owner-token-abc" NX PX 3000
```

If the response times out, the caller cannot know whether it holds the lock. **Never generate a new token and retry `SET NX` as a fresh operation treating it as the same acquisition.**

Better:

- One attempt sequence uses a **stable owner token**.
- On timeout, verify ownership when contract permits.
- Locks have **finite lease TTLs**.
- On release, `DEL` only if the stored token matches the owner token.
- Never run bare `DEL lockKey` because the old lease may have expired and another worker acquired it.
- Use fencing tokens/source version checks if old workers can keep writing after lease expiry.
- Source loads have deadlines and avoid holding locks indefinitely.

### Token-Checked Unlock

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token of the same attempt sequence

if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end

return 0
```

This pattern stops a caller from releasing a new owner's lock when tokens differ. It **does not guarantee source work finishes before the lease expires**; preventing stale writes requires source-side fencing.

## 24. Caffeine Single-Flight and Loader Retries

`Caffeine Cache.get(key, loader)` coalesces concurrent same-key calls **within one cache/JVM**. This cuts hundreds of source loads on cold caches, yet does not make loaders idempotent.

A pure DB-reading loader:

```java
ProductCard card = caffeineCache.get(
    key,
    k -> repository.readCard(k)
);
```

If the loader times out, all waiting callers receive the error; retrying all requests together can cause a **retry storm**.

Handling guidelines:

- Retry safe source reads **inside the coalesced loader**, if reads are truly safe.
- Bound the leader's attempts/deadline.
- Followers must not spin up unbounded retry loops.
- Cap waiter counts and enforce follower deadlines.
- Enforce circuit breakers/source bulkheads across **distinct keys**.
- On loader success, verify revisions/hard deadlines before cache put/return.

**Per-JVM single-flight does not replace distributed coordination.** With 20 cold JVMs, the same key still ideally causes ~20 source loads, not one.

## 25. Spring Cache `@Cacheable(sync=true)` Does Not Mean Retry

A method:

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.tenantId().toString() + ':' + #p0.productId().toString()",
    sync = true
)
public ProductCard read(ProductKey key) {
    return repository.readCard(key);
}
```

`sync=true` asks the cache provider to coordinate same-key loading per contract, typically via `Cache.get(key, Callable)`. It **does not add retries**, does not guarantee distributed single-flight, and does not make source operations idempotent.

In practice, verify:

- Actual Spring Cache provider used (Caffeine, Redis, custom?).
- Whether `sync=true` is properly supported by the provider.
- One cache name, not combined with `unless` per operation constraints.
- What exception source loader timeouts throw.
- How cache errors flow through `CacheErrorHandler`.
- If `@Retryable` or Resilience4j is present, is advice ordering right?
- Do calls pass through the Spring proxy, or does self-invocation skip the interceptor?

**Never use annotations as proof of resilience.** Write integration tests counting actual source calls under concurrency, fault injection, and retries.

## 26. Cache GET Errors and Source Loader Errors Do Not Share One Retry Policy

A call through Spring Cache can experience:

```text
Cache.get(key) fails:
    -> Redis timeout, cache unavailable.

Cache.get(key) succeeds with MISS:
    -> source loader starts.

Source loader fails:
    -> PostgreSQL timeout, source unavailable.

Source loader succeeds but cache.put fails:
    -> Cache write error, source value already obtained.
```

If you retry **the entire service method** on every error, a succeeding source loader whose cache put failed may be called again unnecessarily. If the loader has side effects, this can create duplicates.

### Choosing Retry Boundaries

- **Cache GET:** brief retry for transient network/cluster errors, or skip cache to a budgeted fallback.
- **SOURCE READ:** separate retry if safe, within rate/concurrency budgets.
- **CACHE PUT:** depends on best-effort caching; usually do not fail a successful read response just because PUT errored, yet monitor.
- **EVICT/INVALIDATION:** consistency contract and durable retry/event pipeline.
- **SOURCE WRITE:** use transactions/idempotency keys/CAS; never retry blindly.

A `catch(Exception) -> retryServiceCall()` blind to error origins yields unpredictable behavior.

## 27. Circuit Breakers and Bulkheads Are Not Competitors to Retries

Retries target **sparse transient errors**. Circuit breakers and bulkheads handle **widespread failures/overload**:

```mermaid
flowchart TD
    A[Request] --> B{Cache circuit OPEN?}
    B -->|Yes| F[Fallback path with source budget]
    B -->|No| C[GET with retry limit/deadline]
    C -->|HIT| H[Return value]
    C -->|MISS| F
    C -->|ERROR budget exhausted| F
    F --> G{Source bulkhead has permit?}
    G -->|Yes| S[Coalesced bounded source read]
    G -->|No| R[Degraded/503 per business logic]
```

- **Circuit breaker:** stops repeatedly calling a failing backend.
- **Bulkhead:** limits concurrent loads/source resources.
- **Single-flight:** merges concurrent same-key requests.
- **Retry:** repeats only within permitted attempts and deadlines.
- **Fallback:** returns source/stale/error per use case.
- **Idempotency:** prevents retries from duplicating side effects.

**A retry policy without source protection can turn a cache outage into a DB outage.**

## 28. Retry Policies by Operation Type, Not One Blanket Annotation

A system may need four distinct policies:

| Execution Path | Illustrative Attempts | Retryable Condition | When Budget Exhausted |
| --- | --- | --- | --- |
| `Redis GET` for cache-aside | Max 2 tries (including first) | Temporary connect/command timeout | Bounded source fallback |
| `PostgreSQL read` after cache miss | Max 2 tries if idempotent | Transient read error, request deadline left | Explicit SOURCE_UNAVAILABLE |
| `Redis SET` cached snapshot | Usually 1 try, or guarded retry | Same revision, not past hard deadline | Return source value if best-effort; record metric |
| `Redis EVICT` after commit | Retry via job/outbox with idempotent contract | Transport/cluster transient | Keep pending + reconciliation |
| `Redis INCRBY` from event | Never raw retry; use dedup pipeline | Same eventId after atomic check+apply | Route to retry/reconciliation queue |
| `Distributed lease` | Fixed token, short deadline | Retry acquisition only per token protocol | Bound wait or skip cache fill |
| `Checkout/payment action` | Only with idempotency transaction protocol | Ambiguous status → query outcome first | Never create two charges/orders |

These attempt values are **policy examples**, not standard thresholds. Derive real numbers from measured p95/p99 latency, source capacity, Redis SLOs, and business deadlines.

### An Often-Overlooked Detail

A cache `GET` failure can be handled by **source fallback** instead of retrying the cache. During a widespread Redis outage, "0 Redis retries, enter fallback bulkhead" can beat "retry twice then fall back," cutting load on a dying backend and saving time for the source.

**Retrying is an option, not a mandatory reflex whenever an exception occurs.**

## 29. Illustrative Bounded Synchronous Retry in Java

A helper for **blocking I/O paths** clearly expressing attempt count and overall retry wait budget:

```java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Predicate;

final class BoundedRetry {
    private BoundedRetry() {}

    static <T> T call(
            Callable<T> operation,
            Predicate<Exception> retryable,
            int maxAttempts,
            Duration overallBudget,
            Duration maxBackoff) throws Exception {

        if (maxAttempts < 1 || overallBudget.isNegative()
                || overallBudget.isZero()) {
            throw new IllegalArgumentException("Invalid retry budget");
        }

        long deadline = System.nanoTime() + overallBudget.toNanos();
        Exception lastError = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            if (System.nanoTime() >= deadline) {
                break;
            }

            try {
                // Operation itself MUST have a bounded I/O timeout.
                return operation.call();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception error) {
                lastError = error;

                if (attempt == maxAttempts || !retryable.test(error)) {
                    throw error;
                }

                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    break;
                }

                long cap = Math.min(
                    remaining,
                    maxBackoff.toNanos()
                );
                if (cap <= 0) {
                    break;
                }

                // Full jitter in [0, cap) to spread retries.
                long delay = ThreadLocalRandom.current().nextLong(cap);

                if (delay > 0) {
                    TimeUnit.NANOSECONDS.sleep(delay);
                }
            }
        }

        if (lastError != null) {
            throw lastError;
        }
        throw new IllegalStateException("Retry deadline exceeded");
    }
}
```

This is an **educational example**, not a complete production policy: it does not enforce timeouts on `operation.call()` itself. If a Redis call blocks 10 seconds, `overallBudget=100ms` cannot forcibly abort it. Configure driver connect/command timeouts, deadlines/cancellations, and concurrency budgets outside this helper.

### Invoking with a Classifier

```java
String payload = BoundedRetry.call(
    () -> redis.opsForValue().get(key),
    error -> isTransientRedisReadError(error),
    2,                                  // 2 attempts including first
    Duration.ofMillis(100),
    Duration.ofMillis(20)
);
```

`isTransientRedisReadError` must be implemented per your exact driver/Spring Data Redis version. Never use `error -> true`, because schema bugs, ACL errors, or `IllegalArgumentException` do not become recoverable by trying again.

**Do not use blocking helpers on a WebFlux event loop.** With Reactor, use non-blocking retries and proper cancellation.

## 30. Reactor `retryWhen`: Scoping the Error Path Correctly

A reactive Redis pipeline example:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> cacheGetReactive(String key) {
    return Mono.defer(() ->
        reactiveRedis.opsForValue().get(key))
        .retryWhen(
            Retry.backoff(1, Duration.ofMillis(15))
                .maxBackoff(Duration.ofMillis(40))
                .jitter(0.5)
                .filter(this::isTransientRedisReadError)
        )
        .timeout(Duration.ofMillis(100));
}
```

In Reactor, `Retry.backoff(1, ...)` expresses **at most one retry after the initial subscription**, i.e., max two attempts on permitted errors. Outer `timeout(100ms)` caps the **entire subscribed publisher**, provided driver I/O/cancellation is configured properly.

### Why Retry Placement Matters

```java
// WARNING: retrying the whole pipeline may repeat the fallback source too.
cacheGetReactive(key)
    .switchIfEmpty(loadFromDatabase(key))
    .retryWhen(retryPolicy);
```

If both Redis GET and DB fallback sit ahead of `retryWhen`, **a DB error can retry both Redis and DB**, even if the original intent was only retrying Redis GET. Scope operations cleanly:

```text
Redis GET + bounded retry
  -> classify HIT / MISS / CACHE_UNAVAILABLE
  -> source loader with separate bounded policy
  -> optional cache put policy
```

**`Mono.empty()` from Redis lookup and `onError` are two different signals.** Never use `onErrorResume(error -> Mono.empty())` without labeling/cache error metrics, as it turns unavailability into false misses.

## 31. `CompletableFuture` and Cancellation on Retries

An async method may return `CompletableFuture<ProductCard>` while source loading is still running. When retrying on future failure, determine:

- Which futures belong to **the same logical operation**?
- Do attempts share the same key/idempotency token?
- Does a caller timeout cancel a shared leader used by other callers?
- Can old attempts keep writing cache after a newer attempt already succeeded?
- Are in-flight futures and executor queues bounded?

### Race Between Old and New Attempts

```text
T0  Attempt A starts DB read rev42
T1  A hits caller timeout, yet JDBC call is not cancelled
T2  Attempt B starts, reads rev43 -> cache put rev43
T3  A completes late -> cache put rev42
```

Even though both A and B are **read-only source queries**, A's cache fill can write stale data. Hence retry-safe read paths also need **version-aware cache puts or generation guards** when freshness contracts demand it.

### Executor Warning

`CompletableFuture.supplyAsync` uses the common pool unless passed an executor. For blocking JDBC:

- Use a dedicated executor with bounded queues and appropriate permits.
- Never spin up extra attempts when the queue is already full.
- Timing out a future does not guarantee the JDBC operation stopped.
- Check JDBC/driver interruption/cancellation support.
- Avoid leaving stale loaders running indefinitely after all callers gave up.

**Idempotency of a `SELECT` statement does not guarantee monotonic cache results under interleaved retries.**

## 32. Spring `@Retryable`, Resilience4j, and Interceptor Ordering

In Spring you can use Spring Retry, Resilience4j, or an explicit adapter. Conceptual retry annotation example:

```java
// Policy-oriented pseudocode; use API/annotations matching
// your installed Spring Retry version.
@Retryable(
    retryFor = TransientSourceReadException.class,
    maxAttempts = 2
)
public ProductCard loadSource(ProductKey key) {
    return repository.readCard(key);
}
```

Never copy this assuming it suffices. Verify:

1. Dependencies/configuration actually activate Spring Retry.
2. `TransientSourceReadException` is defined and mapped properly.
3. What **advice order** applies when `@Cacheable` and `@Retryable` share a method?
4. Does self-invocation bypass interceptors?
5. Does it retry cache GET/PUT too or only the loader?
6. Do timeouts and total backoff fit inside the request deadline?
7. Is there a circuit breaker/bulkhead at the source?
8. Are idempotency guards present if the source method is not read-only?

**A clearer approach** separates beans:

```text
AuthorizedProductFacade
    -> CachedProductReader
        -> BoundedSourceLoader
            -> ProductRepository
```

There, the loader handles source retries, the cache adapter handles cache retries, and the façade decides domain fallbacks. Real tests more easily observe Redis GETs/source queries than stacking multiple annotations on one method.

## 33. Spring `CacheErrorHandler` and Retries Must Not Mask Failures

When `CacheErrorHandler` suppresses a cache GET exception, Spring Cache proceeds to invoke the method like a cache miss. That can help availability, yet:

- **Redis did not return MISS.**
- It provides no automatic source retry limit/bulkhead.
- The cache backend may be experiencing a widespread outage.
- Masked GET errors can skew hit-rate dashboards.
- A source loader may get retried by an outer annotation/retry wrapper.
- Subsequent cache PUT/EVICT errors carry different semantics.

### Operation-Specific Policy

```text
GET cache error:
    record CACHE_UNAVAILABLE
    fallback only with source budget

PUT after successful source read:
    record cache_write_error
    return source value if cache is best-effort
    guard revision and hard deadline if retrying put

EVICT after DB commit:
    never silently claim coherence if failed
    queue durable invalidation / version check
    reconcile and alert

CLEAR region error:
    do not assume region is empty
    avoid unsafe blind retries when refill races exist
```

**Never "ignore errors for fault tolerance" on invalidations and correctness-critical operations** if a stale cached copy could cause wrong decisions.

## 34. Redis Cluster and Retries During Failover

When Redis Cluster reshards or fails over, clients may encounter:

```text
MOVED
ASK
TRYAGAIN
CLUSTERDOWN
READONLY
Connection reset
Timeout
```

Responses carry different semantics:

- `MOVED`/`ASK`: cluster-aware client routes per protocol.
- `TRYAGAIN`: temporary state possibly warranting backoff.
- `CLUSTERDOWN`: cluster not serving; avoid hammering with retries.
- `READONLY`: write hit a non-writable node.
- Connection reset/timeout: uncertain outcome, especially for side-effecting writes.
- Pool saturation: retrying on the same pool worsens congestion.

**Even an internal driver redirect retry adds cost**, though the application made only one logical call.

### Read vs Write Commands Still Differ

After a `GET` timeout, retrying can be fine if budget remains. After a Lua script increment or lock acquire timeout, use **the same operation token + idempotency check** or state lookup—never assume the command did not run.

For Redis Cluster scripts touching multiple keys, those keys must share a hash slot when atomic multi-key execution is needed. Broad hash tags like `{tenant-A}` for everything can create **hot slots**; pick narrow per-aggregate same-slot scopes.

## 35. One Cache Error Can Multiply Into Thousands of Attempts

Suppose traffic:

```text
API QPS = 40,000
Caffeine L1 hit = 85%
Redis L2 hit = 90% on L1 misses
Source safe capacity = 800 loads/s
```

Normal state:

\[
Q_{L2}=40.000(1-0{,}85)=6.000\text{ GET/s}
\]

\[
Q_{source}=6.000(1-0{,}90)=600\text{ loads/s}
\]

The source has ~200 loads/s headroom under its 800/s budget.

During a Redis outage:

\[
Q_{\text{source candidates}}=6.000\text{ loads/s}
\]

That is 10× the 600/s baseline and **7.5× safe capacity**. If each cache miss/error also retries Redis twice:

\[
Q_{\text{Redis GET attempts}}\le6.000\times2=12.000/s
\]

excluding driver retries. A failing Redis receives **more attempts than original traffic**, while the source still faces thousands of fallback candidates without a bulkhead.

**Cache retries must never turn into unbounded system load multiplication.** During widespread failures, circuit breakers and fallback gating usually beat extra attempts.

## 36. Rate Budgets Differ from Concurrency Budgets

A DB handles:

- `800 reads/s` steady state.
- `120 concurrent queries` at a point in time.

The two bounds do not replace each other. If each query takes 300ms, at 800/s the average concurrency is:

\[
L \approx \lambda W=800\times0{,}3=240
\]

concurrent queries by **Little's Law** in steady state. That is **240**, exceeding the 120 ceiling. That means this hypothetical number set **is inconsistent** if 300ms is how long services hold concurrency slots at 800/s; either 300ms includes queue wait or true sustainable capacity is lower.

Proper design measures:

- Source QPS.
- Active DB queries.
- Query service time vs end-to-end latency.
- Connection pool wait.
- Retry queue wait.
- Source bulkhead rejections.
- p95/p99 rather than only means.

**Never pick permit counts solely from target QPS assuming concurrency matches.**

### Multiple JVMs

With 20 JVMs × 10 source permits/JVM:

\[
C_{\max,\text{cluster}}\approx200
\]

This is just the local-semaphore ceiling, still exceeding 120 if the DB safely handles 120 concurrent. As autoscaling doubles JVMs, the cluster-wide load ceiling grows too. You need replica-aware quotas or source/coordinator-side caps.

## 37. Follower Retries After a Single-Flight Leader Fails

One leader can coalesce many followers:

```text
1 loader for hot key K
300 follower requests wait
Leader gets DB timeout
All 301 callers receive failure
Each caller retries immediately
=> up to 301 new source attempts
```

This is **retry amplification after single-flight failure**.

### Protections

- Leader retries safe reads within budget; followers do not immediately relaunch loaders.
- Bounded follower waits and request deadlines.
- A per-key **failure cooldown**, never faking negative results.
- Jitter on full-request retries if truly needed.
- Bulkheads capping total in-flight distinct keys.
- Stale fallback only when business permits and hard deadlines hold.
- During widespread cache outages, circuit breakers stop all followers from hitting Redis together.

**Failure cooldowns must never turn `SOURCE_UNAVAILABLE` into `NOT_FOUND`.** A controlled adapter may briefly propagate temporary errors, named explicitly and never cached as business negatives.

## 38. Negative Cache: Never Retry Source When Valid NOT_FOUND Exists

A source returns:

```text
DB query succeeded:
    product p-42 not found in tenant-A
```

Can store the outcome:

```json
{
  "kind": "NOT_FOUND",
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z"
}
```

Subsequent lookups within 5 seconds can return NOT_FOUND from negative cache, if the contract allows. This is a **HIT of domain NOT_FOUND**, not a cache MISS.

Do not do:

```text
Redis timeout -> treat as NOT_FOUND
DB timeout -> treat as NOT_FOUND
retry NOT_FOUND 3 times -> if still none, cache forever
```

For newly created products, negative caches can expose 404s for the TTL window; keep TTLs short, invalidate on CREATE, or enforce read-your-writes minRevision/bypass when required.

**Never use source errors to fill the cache with a fake business answer.**

## 39. Retrying Source Writes Needs Durable Idempotency Keys

Even with a caching focus, source writes generate invalidation events. If a POST creating an order times out on commit, client retries must avoid creating two orders.

Logical operation example:

```http
POST /api/orders HTTP/1.1
Idempotency-Key: req-9a7f
Content-Type: application/json

{"productId":"p-42","quantity":1}
```

An implementation must store **identity and outcome** in a durable/transactional store per contract, bound to actor/tenant and request fingerprint. On receiving the same key again:

- Same body/actor → return or look up the completed outcome.
- Different payload with same key → reject conflict.
- Request still in progress → apply pending/wait/query-outcome policy.
- No outcome exists and prior attempt definitely did not commit → may execute.
- Never claim "failed" solely due to client timeout.
- Key retention covers the client's retry window.

### Do Not Rely Solely on Redis `SET NX` for Business Durability

A Redis marker lost via failover/eviction/TTL can permit duplicate creation. If orders/payments must be business-level exactly-once, enforce **unique constraints/transactional idempotency records at the authoritative source** and handle ambiguous outcomes.

Redis can support throttling/short-term dedup, yet does not automatically make source writes crash-safe.

## 40. Transactional Outbox and Idempotent Consumers

For source mutations requiring post-commit cache updates:

```mermaid
flowchart LR
    API[Write API] --> TX[DB transaction: business row + outbox event]
    TX --> DB[(Authoritative DB)]
    DB --> PUB[Outbox publisher / CDC]
    PUB --> BROKER[Durable event transport]
    BROKER --> CON[Idempotent consumer]
    CON --> PROJ[(Reporting projection)]
    CON --> INV[Invalidate/bump cache generation]
    PROJ --> CACHE[Redis/Caffeine cache reads]
    INV --> CACHE
```

Pros:

- Mutation and outbox record share the same DB transaction when properly designed.
- Consumers can retry after network failures.
- Event IDs/revisions prevent duplicate effects.
- Replay and reconciliation are possible after cache misses or Redis outages.

Caveats:

- Outbox publishers can emit duplicates; **consumers must be idempotent**.
- A consumer might update projections yet fail invalidation; recovery is needed.
- Redis does not participate in the DB transaction.
- Cache invalidation can arrive before projection updates if ordering breaks.
- Source watermarks and generations must match exact scope.
- Caffeine L1 on other JVMs is not automatically invalidated by Redis L2 `DEL`.

**Durable retries beat infinite loops in request threads** for invalidations needing eventual delivery guarantees.

## 41. Idempotency of Revision-Based Invalidation

An event:

```json
{
  "eventId": "evt-943",
  "tenantId": "tenant-A",
  "productId": "p-42",
  "sourceRevision": 43,
  "kind": "PRODUCT_UPDATED"
}
```

If the same event replays:

```text
First delivery:
    cache generation floor becomes 43

Second delivery:
    floor remains max(43,43) = 43
```

An update of the form:

\[
floor_{\text{new}}=\max(floor_{\text{old}},eventRevision)
\]

is **idempotent per event revision** if revisions are monotonic/properly scoped and `max` executes atomically. It is preferable to `INCR generation 1` per delivery because duplicate event retries do not keep bumping the generation.

Still, be careful:

- Revision 43 of product p-42 compares only with revision 43 of **the same aggregate/scope**.
- Revisions across two tenants do not necessarily share one ordering space.
- `max` does not replace checking whether the event applied **all other side effects**.
- If floor values vanish on eviction/failover, restore from the source.
- If a mutation affects multiple cache keys, maintain group coherence.
- A version floor newer than the projection can cause repeated read misses; synchronize event ordering.

**Monotonic set-to-max** lowers duplicate-retry risk compared to counter bumps, yet does not fix all consistency races alone.

## 42. Test Matrix by Operation and Fault Stage

| Case | Operation | Fault Injection | Expected |
| --- | --- | --- | --- |
| 1 | Redis GET | Valid nil reply | MISS, no pointless cache retries |
| 2 | Redis GET | Timeout before reply | Retry max N/overall deadline |
| 3 | Redis GET | NOAUTH | No hot-retry |
| 4 | Redis GET | MOVED/ASK | Cluster-aware redirect within budget |
| 5 | Redis GET | CLUSTERDOWN | Breaker/bounded fallback, no fake miss |
| 6 | Redis GET | Malformed JSON codec | CACHE_DECODE_ERROR, no network retry |
| 7 | Redis SET | Reply lost after write | Do not reset hard deadline |
| 8 | Redis SET | New revision put interleaves old retry | Stale candidate blocked |
| 9 | Redis SET NX | First succeeds, reply lost | Retry keeps same owner token and checks outcome |
| 10 | Redis DEL | New value put between DEL and retry | Do not delete blindly if consistency/efficiency needs guard |
| 11 | Redis INCRBY | Reply lost after increment | Same eventId does not increment twice |
| 12 | Lua dedup | Same event ID twice | Second attempt applies no delta |
| 13 | Lua dedup | Marker TTL expires before replay | Detect retention/rebuild limitation |
| 14 | Lua script | Error after partial write | Do not assume rollback; recovery tested |
| 15 | Redis Cluster | Script keys in different slots | Clear fail/policy, never assume atomic |
| 16 | Distributed lock | Owner A lease expires, B acquires | A's unlock never deletes B's lock |
| 17 | Cache put | Redis unavailable after DB load | Source result returned if best-effort |
| 18 | Cache evict | Error after DB commit | Durable retry/version floor |
| 19 | Source read | Transient timeout | Retry per source policy, never multiply whole pipeline |
| 20 | Source write | Client timeout after COMMIT | Idempotency key blocks duplicate |
| 21 | Event consumer | Message redelivery | No double count |
| 22 | Event consumer | rev7 arrives before rev6 | Proper gap/version handling |
| 23 | Spring Cache | `@Cacheable(sync=true)` same key | Count actual loaders/provider semantics |
| 24 | Spring Retry | Self-invocation | Detect proxy bypass |
| 25 | WebFlux | Wrong `retryWhen` scope | Test ensures DB fallback is not unexpectedly retried |
| 26 | Cache outage | 40k requests/s | Source bulkhead stays within budget |
| 27 | Breaker OPEN | Continuous incoming traffic | Does not keep retrying Redis |
| 28 | Request deadline | Retry backoff nearing expiry | Never launches attempt past deadline |
| 29 | Caller cancelled | In-flight shared future | Never wrongly cancels other followers |
| 30 | Cache HIT stale | Request requires higher `minRevision` | Never returns lower-revision value |
| 31 | Negative cache | Valid DB NOT_FOUND | HIT NOT_FOUND with TTL/invalidation |
| 32 | Domain 0 | COUNT=0 from source | Never treated as cache miss |
| 33 | Fallback | Both cache and source time out | Degraded/5xx, never fake results |
| 34 | Replica failover | Non-durable Redis write | Reconciliation/source recovery exists |
| 35 | Autoscale | JVM replicas double | Cluster source permits stay below ceiling |

A unit test mocking an exception **does not prove unknown-outcome write safety**. Those cases need real Redis, fault-injection proxies, or test rigs controlling exact reply-drop points.

## 43. Testing Attempt Counts and Deadlines with Controlled Fixtures

A targeted test:

```java
@Test
void transientCacheReadFailureRetriesAtMostOnce() throws Exception {
    AtomicInteger attempts = new AtomicInteger();

    String result = BoundedRetry.call(
        () -> {
            int n = attempts.incrementAndGet();

            if (n == 1) {
                throw new TemporaryCacheReadException("timeout");
            }
            return "cached-value";
        },
        error -> error instanceof TemporaryCacheReadException,
        2,
        Duration.ofSeconds(1),
        Duration.ofMillis(10)
    );

    assertEquals("cached-value", result);
    assertEquals(2, attempts.get());
}
```

`TemporaryCacheReadException` and JUnit imports are test fixture elements to declare. This test only illustrates the **attempt ceiling**; also verify:

- Codec/non-retryable errors are never retried.
- No retries occur after the request deadline expires.
- No extra operations run on interrupt/cancel.
- Whether the driver retries internally.
- Backoff/jitter spread is acceptable.
- Whether retry budgets are shared across layers.
- Run 1,000 concurrent requests to measure amplification rather than a single fixture.

### Testing Wrong Behavior

```text
Given cache GET timed out
When retry budget exhausted
Then cache outcome = CACHE_UNAVAILABLE
And NOT cache outcome = MISS
And source fallback is called only if source permit granted
And a SOURCE_TIMEOUT does NOT become NOT_FOUND
```

**Assertions on outcome classification and source load matter as much as attempt counts.**

## 44. Fault-Stage Test: "Executed Yet Reply Lost"

A vital testing technique for idempotency:

```text
1. Send event E1 to Redis script/counter.
2. Let Redis execute the side effect successfully.
3. Block or drop the reply before the caller sees it.
4. Force caller to retry with the same eventId.
5. Verify final state reflects E1 only once.
6. Repeat across Redis failover/marker expiry within supported bounds.
```

If tests only simulate "timeout before Redis received the command," they skip **the deadliest failure case for non-idempotent writes**. Distinguish:

- **Failure before send:** may know command did not run if client provides reliable state.
- **Failure after send, before reply:** outcome unknown.
- **Failure after success reply:** caller knows command succeeded; retry unnecessary.
- **Partial multi-system workflow:** Redis/DB/broker may have finished different steps.

Not every fault-injection tool controls each exact point; document what tests can and cannot prove.

## 45. Observability for Retries and Idempotency

| Metric | What to Understand |
| --- | --- |
| `cache_operation_total{op,outcome}` | GET HIT/MISS/ERROR, PUT/EVICT success/fail |
| `cache_retry_attempt_total{op,error_family}` | Why attempts increased |
| `cache_retry_exhausted_total` | How many operations exhausted budget |
| `cache_retry_recovered_total` | How many operations succeeded after retry |
| `cache_retry_delay_seconds` | How much backoff adds to p99 |
| `cache_get_latency_seconds` p95/p99 | Is Redis slowing or burning timeout budgets? |
| `redis_command_timeouts_total` | Redis errors by region/node/classifier |
| `redis_cluster_redirect_total` | Resharding/failover or routing bugs? |
| `idempotency_duplicate_suppressed_total` | How many duplicate events were blocked |
| `idempotency_marker_missing_total` | Dedup retention/baseline issues? |
| `event_out_of_order_total` | Revision gaps/ordering needing handling |
| `cache_stale_write_rejected_total` | Version guard stopped regressions |
| `cache_invalidation_retry_pending` | Unresolved consistency events |
| `source_load_total{reason,outcome}` | Source load due to miss vs cache error? |
| `source_bulkhead_rejected_total` | Did fallbacks exceed budget? |
| `source_load_inflight` / DB pool wait | Is the source overloading? |
| `http_429_total` / `http_503_total` | How users see overload/degradation |
| `cache_revision_gap` / `commit_to_visible_lag` | Do retries/invalidations preserve freshness? |

### Measuring Retry Amplification

\[
A_{\text{retry}} =
\frac{N_{\text{physical attempts}}}
{N_{\text{logical operations}}}
\]

If 1,000 logical Redis GETs produce 1,700 attempts:

\[
A_{\text{retry}}=1{,}7
\]

Rising amplification shows up **before** final errors reach users. It is a useful metric alongside cache availability and source QPS.

Never place raw event IDs, cache keys, user IDs, or tenant IDs in unbounded-cardinality metric labels. Use `cacheRegion`, `operation`, `errorFamily`, and controlled log correlation/sampling.

## 46. Runbook When a Retry Storm Occurs

1. Identify the **point of failure**: Redis GET, source DB, serializer, cluster route, or external API?
2. Check physical attempts per logical request and which layers are retrying.
3. Check Redis timeouts, pool waits, `MOVED/ASK`, failovers, and network.
4. Enable/tune circuit breakers per policy to cut attempts to failing backends.
5. Enforce source bulkheads and queues; do not dump all cache errors into the DB.
6. Audit retry classifiers: are `NOAUTH`, decode errors, MISS, or NOT_FOUND mistakenly retried?
7. Temporarily lower attempts/cut nested retries at appropriate boundaries while keeping deadlines.
8. Check **non-idempotent writes** that were blindly retried for double counting.
9. Verify dedup markers, event outbox lag, and reconciliation status.
10. Check stale fills/invalidations after source commits.
11. As the backend recovers, allow bounded half-open probes and controlled warmup.
12. Re-measure retry amplification, Redis p99, DB QPS, freshness, and user error rates.

**Never treat a retry storm solely by increasing timeouts.** Under overload, longer timeouts hold resources longer and make p99 worse.

## 47. Runbook When Duplicate Event Processing Is Suspected

A dashboard reports revenue doubled after a Redis timeout:

1. Locate source facts and authoritative transaction IDs involved.
2. Compare event IDs published/consumed against outbox/CDC.
3. Determine how many times `INCRBY` or scripts executed the side effect.
4. Check whether dedup markers outlive the replay window and share the right namespace.
5. Check for partial writes on script errors or Redis failovers.
6. Check for event revision gaps/out-of-order arrivals.
7. Compare materialized/Redis aggregates against accurate source queries.
8. **Never manually subtract a delta in Redis** before finding the root cause, as other corrections may be active.
9. Rebuild/reconcile projections from facts, bump cache generations, and invalidate properly.
10. Write a "write succeeded, reply lost" regression test from the discovered failure chain.

When figures relate to payments/inventory, trust source transactions and auditability; never use "current Redis counts" for strong business decisions when the pipeline is unverified.

## 48. Case Study Exercise: Redis Cluster Timeouts and Duplicate Order Events

Hypothetical system:

```text
20 Spring Boot JVMs
Caffeine L1 per JVM, Redis Cluster L2 shared
PostgreSQL authoritative orders/payments

Traffic:
    40,000 GET/s
    Caffeine L1 hit = 85%
    Redis L2 conditional hit = 90% (on L1 misses)
    Source safe steady QPS = 800 reads/s
    Source safe concurrency = 120 queries
    Source query duration (assumed) = 300ms

Current retries:
    Gateway retries 3 times
    Spring API retries 3 times
    Redis client retries 3 times
    Consumer retries E1 until ACK

Fault:
    Redis Cluster failover causes GET/INCRBY timeouts for 30s
    One INCRBY for E1 actually succeeded but reply was lost
    A slow rev42 reader retries SET after rev43
    Some writers COMMIT then cache EVICT fails

Business:
    ProductCard allowed stale <= 30s if asOf present
    Order/payment creation must be idempotent
    Inventory/checkout decided in DB transaction
    OrderPaid event may redeliver for 7 days
```

### Questions

1. How does Redis GET nil differ from Redis GET timeout?
2. Should a cache miss be retried? Why?
3. If `GET` is read-only, why must retries still be bounded?
4. Is `INCRBY` idempotent when replaying the same event?
5. When an `INCRBY` response times out, does the caller know the side effect has not executed?
6. Does repeating `SET key value EX 30` after 25s preserve hard freshness?
7. Is `DEL` for rev43 always safe if a fresh rev43 SET happens between two attempts?
8. Attempt 1 of `SET NX` succeeds but reply is lost; attempt 2 returns false—what does that mean?
9. How long must an idempotency key live if messages can replay for 7 days?
10. Why does event ID deduplication alone not solve rev7 arriving before rev6?
11. Why does product p-42's source revision differ from a per-tenant dashboard's revision?
12. Does an atomically executing Lua script roll back all writes on a runtime error?
13. Which hash-slot requirement must multi-key Lua in Redis Cluster satisfy?
14. When retrying source SELECTs, can a late rev42 loader cause a stale fill?
15. Does `@Cacheable(sync=true)` guarantee one loader across 20 JVMs?
16. When combining Spring Retry with Spring Cache, which interceptor boundaries must be tested?
17. When Redis is unavailable, how many requests/s may want to fall back to DB?
18. If every layer retries up to three times, what amplification is possible?
19. With the source already at 600 reads/s, how much QPS headroom remains below the 800/s budget?
20. With 300ms service time and 120 DB concurrency ceiling, what contradicts the 800/s source assumption?
21. What retry policies suit cache GET, snapshot PUT, post-commit EVICT, and event INCRBY?
22. When the circuit breaker is OPEN, which protective barriers must requests still pass through?
23. If an old lock owner releases late, what token/fencing is needed?
24. When Redis recovers yet invalidation events were lost, is simply pinging Redis sufficient?
25. Which metrics prove retries neither overload the source nor cause duplicate data?

### Quantitative Hints

Redis requests before retries:

\[
Q_{L2}=40.000\times(1-0{,}85)=6.000/s
\]

Normal source reads:

\[
Q_{source}=6.000\times(1-0{,}90)=600/s
\]

Remaining source headroom:

\[
800-600=200\text{ reads/s headroom}
\]

During a Redis outage, up to **6,000 fallback candidates/s** can emerge. If the Redis client retries 3 attempts per GET:

\[
Q_{\text{Redis attempts}}\le6.000\times3=18.000/s
\]

With gateway + API + Redis driver all allowing 3 attempts, worst-case three-layer amplification is:

\[
3^3=27
\]

This is only a model upper bound for one logical operation; layers cannot be multiplied mechanically if they do not repeat the exact call—trace actual per-attempt behavior.

With 300ms source query service time and 600 queries/s:

\[
L\approx600\times0{,}3=180
\]

Meaning even normal load implies an average of **180 actively served queries** under the simple assumption, exceeding safe concurrency **120**. Re-examine latency/queue/capacity measurements and cut concurrency/query costs **even before a cache outage**, not just retry tuning.

### Explanation Outline

- Separate cache MISS, ERROR, stale, and domain NOT_FOUND.
- Separate Redis GET retries from source read retries.
- For INCRBY, use stable event IDs + atomic dedup or transactional DB projections with reconciliation.
- For SET/DEL, use versions/floors and hard deadlines to block stale replays.
- For source writes, persist idempotency keys long enough in durable stores.
- Avoid nested retries; keep total budgets within deadlines and capacity.
- During Redis outages, circuit breakers and source bulkheads bound fallbacks.
- Use outbox/CDC, generation/invalidation retries, and consistency checks.
- When Redis recovers, verify data versions/freshness, not just connectivity.

## 49. Pre-Production Implementation Checklist

- [ ] Every cache operation clearly distinguishes HIT/MISS/ERROR/INVALID/STALE.
- [ ] Valid cache MISSes are never retried.
- [ ] Retry classifiers separate transient network errors, ACLs, codecs, and overload.
- [ ] `maxAttempts` includes the first try; overall deadlines include backoff.
- [ ] Per-attempt command/driver timeouts are set, not just wrapper timeouts.
- [ ] Gateway/API/driver do not repeat the same operation without sharing budgets.
- [ ] Exponential backoff has a cap and jitter.
- [ ] Circuit breakers never count MISSes as backend failures.
- [ ] Source rate/concurrency budgets are enforced on both cache errors and cache misses.
- [ ] Cache GET timeouts never become domain NOT_FOUND or COUNT=0.
- [ ] Redis SET retries never reset hard freshness deadlines.
- [ ] Old cache puts never overwrite newer source revisions.
- [ ] Redis DEL/evict retries are evaluated under concurrent refills.
- [ ] Redis INCRBY/ZINCRBY/LPUSH never blindly retry after unknown outcomes.
- [ ] Event IDs/idempotency tokens stay stable across attempts.
- [ ] Dedup markers cover the replay horizon or live in durable storage.
- [ ] Consumers check ordering/revision gaps, not just duplicate IDs.
- [ ] Lua/scripts are checked for partial errors and Redis Cluster hash slots.
- [ ] Redis failover/eviction is not treated as a durable ledger.
- [ ] Lock acquisition/release uses owner tokens and proper TTLs.
- [ ] Lease-based work has fencing/version guards when needed.
- [ ] Spring Cache `sync=true` is tested with real providers and multiple JVMs.
- [ ] Spring Retry/Resilience4j interceptor ordering and self-invocation are tested.
- [ ] Async/Reactive retries never block event loops or unintentionally retry fallbacks.
- [ ] Cancellations never wrongly abort another caller's shared loader.
- [ ] Negative caching is strictly for source-verified NOT_FOUND.
- [ ] After-commit invalidation has durable retries when freshness requires.
- [ ] Outboxes/CDC, version floors, and reconciliation have recovery paths.
- [ ] Tested "side effect succeeded but reply timed out."
- [ ] Tested duplicate events, out-of-order events, and stale fills.
- [ ] Tested simultaneous Redis outage + DB overload.
- [ ] Metrics exist for physical attempts/logical operation and retry exhaustion.
- [ ] Measure source QPS, p99, breaker OPEN, bulkhead rejects, and freshness lag.
- [ ] Runbooks exist to reduce retries and perform controlled warmup on recovery.
- [ ] Authorization/tenant scope is never bypassed by cache hits or retries.
- [ ] Critical transactions still check invariants at the authoritative source.

## 50. Summary: A Retry Decision Must Prove Two Things

A concise table:

| Question | What Must Be Proven Before Retrying |
| --- | --- |
| **Did the first attempt run?** | If unknown, an idempotency protocol exists or repeating is safe |
| **Will retrying alter business semantics?** | Corresponding version/tenant/key/side-effect guards exist |
| **Is the error transient?** | Driver/provider-based classifier; never retry every exception |
| **Is time left?** | Overall deadline and per-attempt timeout remain sufficient |
| **Can the backend handle it?** | Source/cache bulkheads, breakers, and retry rate budgets allow |
| **Can late success cause regression?** | Version-aware puts, generations, and hard freshness protect |
| **Are incidents observable?** | Attempts, duplicates, stale writes, source load, p99 measured |

**Bounded retries** mean retrying recoverable errors within **explicit attempt counts, time limits, and resource budgets**. **Idempotency** means ensuring resending the same logical operation neither duplicates business side effects nor overwrites newer versions. Both conditions must hold **simultaneously** before retrying side-effecting operations.

## Conclusion

In **DATA_CACHING** systems, valid cache misses normally lead to loaders; meanwhile Redis timeouts, failovers, serializer errors, or source timeouts require **classification** to decide retries, fallbacks, or degradation. A `GET` may retry briefly within its deadline, whereas `INCRBY`, `ZINCRBY`, lock operations, source writes, and Lua scripts **cannot be retried blindly** when the first attempt's outcome is unknown. Even seemingly idempotent `SET`/`DEL` commands must account for **TTLs, hard deadlines, concurrent refills, and source revisions**.

Safe designs require **bounded attempts, overall deadlines, backoff+jitter, classifiers, circuit breakers, source bulkheads, single-flight**, plus matching **idempotency keys/event dedup/version guards**; authoritative sources, outbox/CDC, and reconciliation protect correctness when Redis loses state. Verify via fault injection—especially **"command executed yet reply lost"**—and measure **retry amplification, source QPS, p95/p99, duplicate suppression, stale-write rejections, and commit-to-visible lag**. A good retry policy **does not merely raise one request's odds of success**, it keeps the entire system stable and free of duplicate side effects when infrastructure fails.
