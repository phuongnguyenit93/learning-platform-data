# Role of Fencing Tokens When the Destination Resource Supports Them

> **Chapter:** Concurrency  
> **Module:** `DATA_CACHING`

## 1. Why can a system with distributed locks still write wrong data?

Suppose a system runs four Spring Boot instances sharing Redis as a cache. When `product:P42` suffers a cache miss, each instance can try acquiring a **distributed lock** to avoid querying the database simultaneously. One instance becomes the **leader** loading the data while the others wait.

To prevent a lock from being held forever if a leader crashes, the system sets a **lease** (lock ownership duration), e.g., 5 seconds. Yet a leader can still pause due to GC, network glitches, or slow source queries, then resume **after its lease expired**. If a new leader already acquired the lock, two leaders can simultaneously try writing results to the cache or another resource.

```text
T0   A receives permission to load key P42 with 5s lease
T1   A starts reading DB v7; thread pauses
T5   A's lease expires
T6   B receives new load permission, reads DB v8
T7   B writes cache P42 = v8
T8   A resumes, writes cache P42 = v7  ← data rolls backward
```

A lock with a TTL does not automatically guarantee the old task stops the instant the lease expires. A **fencing token** lets the **destination resource** detect and **reject late operations from an older owner**.

In the **DATA_CACHING** module, lowering latency and source load must pair with correctness, freshness, and capacity. We study cache keys, TTL, eviction, invalidation, cache stampedes, and distributed caches, applying Caffeine, Redis, and Spring Cache. Fencing tokens solve an essential piece of **concurrency correctness** when coordinating cache loads/writes, yet do not replace TTL, invalidation, source versioning, single-flight, and operational measurement.

### Learning objectives

After this lesson, you will be able to:

1. Explain why **lease expiration** can produce a stale worker even when distributed locks were granted properly.
2. Distinguish tokens used for **safe unlocking** from **monotonically increasing** fencing tokens.
3. Describe the conditions required for a destination resource to actually reject operations carrying stale tokens.
4. Design **atomic check-and-write** and persist the **highest accepted fence** at the destination.
5. Analyze guarantee scope and cases where fencing tokens **are not enough**, including stale operations arriving ahead of newer ones.
6. Combine fencing with Redis, Caffeine, Spring Cache, data versions, invalidation, and tombstones.
7. Test lease expiry, pauses, failovers, out-of-order events, and high load with concrete metrics.

## 2. What is a fencing token?

A **fencing token** is an ordered value, typically a **monotonically increasing integer**, issued each time resource ownership is successfully granted. A new owner must receive a token **strictly greater than** tokens of earlier ownerships within the same resource scope.

Example for lock `load:product:P42`:

```text
A granted first:  fence = 101
B granted next:   fence = 102
C granted after:  fence = 103
```

Every write targeting the **protected resource** carries its fencing token. The destination maintains `highestAcceptedFence`:

```text
if incomingFence < highestAcceptedFence:
    REJECT_STALE
else:
    check other business conditions
    update highestAcceptedFence and apply side effect atomically
```

Once the destination has accepted an operation with token `102`, a stale task carrying `101` is rejected when it later tries to write, even if worker A is still running or unaware its lease expired.

**Core principle:** a token works because **the destination resource checks it**, not because the worker feels confident it still holds the lock.

### 2.1. Stale leader sequence diagram

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock coordinator
    participant B as Worker B
    participant D as Destination resource
    A->>L: Acquire P42
    L-->>A: fence=101, lease until T5
    A->>A: Pause / GC / slow network
    Note over L: Lease 101 expires
    B->>L: Acquire P42
    L-->>B: fence=102
    B->>D: write(P42, v8, fence=102)
    D-->>B: Accept, highestFence=102
    A->>D: write(P42, v7, fence=101)
    D-->>A: Reject stale fence 101
    Note over D: v8 is not overwritten by v7
```

Key condition in this diagram: **B's token 102 was accepted by the destination before A sent its late operation**. If the destination has not yet seen the new token, that edge case needs closer analysis in the limitations section.

## 3. Unlock tokens and fencing tokens are two different concepts

A common Redis lock implementation uses:

```redis
SET lock:product:P42 "random-owner-token" NX PX 5000
```

`NX` acquires only if the lock key is absent; `PX 5000` sets a 5-second lease. The string `random-owner-token` proves **authority to delete one's own lock**:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

This Lua script keeps an old worker from deleting a newer lock after its old lease expired. Yet random strings **have no ordering**, so the destination resource cannot tell which token was granted earlier or later just by comparing them.

| Property | Owner/unlock token | Fencing token |
| --- | --- | --- |
| Primary goal | Ensure only the current lock holder releases its lock | Destination rejects writers from older ownership generations |
| Typical form | UUID or hard-to-guess random string | Monotonically increasing number/generation |
| Check operation | Equality check against token stored at lock key | Ordering comparison against highest accepted fence |
| Blocks stale writers at destination? | **No**, protects only unlock operations | Yes, **if** destination executes an appropriate atomic guard |
| Needs management across failovers? | Yes, to prevent wrong deletion | Yes, to prevent regressive/duplicate generations |

One grant can carry **both**: `ownerToken` for releasing and `fence` for writing data. Never call a random UUID a fencing token merely because it is sent along with requests.

## 4. Four conditions for fencing to truly protect data

### 4.1. Reliable ordered token issuance

The lock coordinator must issue a token **strictly larger than every previously issued token** for the same resource, even across multiple lock nodes, retries, crashes, or failovers.

Redis `INCR` is atomic on the instance handling the command, yet with asynchronous replication and failover losing recent counter state, previously issued tokens can repeat or **go backward**. Thus you cannot cite "using Redis INCR" as default proof that token order holds across all failures.

Coordination systems managing consistent sequences/revisions can support ordered token generation, provided you understand the grant protocol: **token issuance and ownership confirmation must have a reliable ordering relationship**. Never issue tokens in a detached step where an old holder / late task can obtain a larger number than a newer grant due to a grant race.

### 4.2. Every writer must carry a token

If one service writes to the cache via plain `SET` bypassing the guard while another uses `conditionalPut(fence)`, the unguarded path can still overwrite data.

**Rule:** every code path capable of mutating the same resource—including loaders, refresh workers, event consumers, batch jobs, hotfix tasks, and operational tooling—must obey the same protocol or be access-restricted so none can bypass it.

### 4.3. Destination resource enforces atomic check-and-write

You must never do:

```text
storedFence = resource.readFence(id)
if incomingFence >= storedFence:
    resource.writeValue(id, value)     # Race exists in this gap
    resource.writeFence(id, incomingFence)
```

Two writers can read the same highest fence and overwrite each other out of order. **Checking the token, applying the side effect, and updating the highest fence** must lie inside one atomic/serialized boundary at the destination resource.

If the business mutation writes to a database while the fence lives only in Redis, the two systems share no transaction; checking a Redis fence and then writing the DB **is not atomic**. To protect the DB, the fence must be checked/updated in the same DB transaction as the data or via a destination API with an equivalent contract.

### 4.4. Destination retains highest fence durably enough

If the destination accepted `fence=102` and a restart wipes `highestAcceptedFence`, old task `101` can be accepted again as if it were the "first" writer. Hence the durability of fencing state must **match the data's guarantee requirements**.

Specifically:

- If the fence lives inside a cache entry with TTL/eviction, expiration or eviction removes the ordering barrier.
- Across multiple shards/replicas, designate **one authoritative verification point** for the resource being written.
- If metadata and payload reside in two systems without a shared transaction, redesign to avoid losing atomicity.
- Fencing state protects only the exact **resource ID scope** it applies to; stay consistent across namespaces, tenants, and identifiers.

## 5. What guarantees does fencing provide—and not provide?

Suppose grants are numbered monotonically and the destination already accepted `102`:

```text
highestAcceptedFence = 102
write(fence=101) → REJECT
write(fence=102) → depends on same-owner/same-operation rules
write(fence=103) → can ACCEPT, if valid and from a newer grant
```

**Primary invariant:** once the destination records a higher fence, lower fences can no longer cause new side effects on that resource.

### 5.1. Analyzing an easily overlooked edge case

```text
T0  A receives grant 101
T5  A's lease expires
T6  B receives grant 102 but hasn't sent its command to destination yet
T7  A sends write(101) to destination; highestAcceptedFence is still = 100
T8  Destination may accept write(101)
T9  B sends write(102), destination accepts
```

**Highest-accepted-token fencing does not automatically stop A from writing at T7**, because the destination has not seen token 102 yet. It guarantees that **once 102 has been accepted by the destination**, 101 cannot overwrite 102. If business rules demand "from the exact second the lease expires, A must never write," you need a stronger mechanism: e.g., the destination verifies the active lease generation at write time, or enforces an end-to-end atomic ownership-handoff boundary.

This is the distinction between:

- **No regressive overwrites by an old writer after a newer writer was accepted.**
- **Zero operations from an expired-lease holder after the expiration instant.**

Never claim the second guarantee merely because the system has fencing tokens.

### 5.2. Equal tokens do not imply idempotency

A worker holding fence `102` may perform multiple sequential operations. If the destination sees `fence == highestAcceptedFence`, specify:

- Are **multiple valid writes by the same owner** allowed, or only one write per grant?
- If a request is retried, how do you avoid duplicate side effects (e.g., deducting inventory twice)?
- What orders two operations sharing **the same fence**?

Fencing orders **ownership generations**, not every operation inside one generation. You may still need an `operationId`, operation sequence, idempotency key, or business transaction. For jobs writing a single snapshot per grant, accepting only one unique `opId` result can be simpler.

### 5.3. Fencing does not replace source data versioning

`fence=102` means the grant is newer than `101`, **not necessarily** that the data it loaded from the source is a newer version. If B reads from a lagging replica receiving `product v7` while A just read primary receiving `v8`, fencing alone can allow B to write v7 because B holds the higher grant.

To prevent regressive business values, you may need an independent **sourceVersion** check:

```text
candidate = {
    fence: 102,        # grant order
    sourceVersion: 7,  # source mutation order
    value: ...
}
```

The destination needs a clear combined contract: fence blocks older ownership workers, while source version blocks stale source data or unmet freshness. Never compare along a single axis and assume it protects every scenario.

## 6. Designing atomic fencing at the destination resource

### 6.1. Conceptual protocol

Suppose the destination API exposes `applyIfCurrentFence(resourceId, fence, operation)`:

```text
acquireLease(resourceId):
    grant = coordinator.acquire(resourceId)
    # grant holds monotonic fence and ownerToken

performOperation(grant):
    input = authoritativeSource.read(resourceId)
    outcome = destination.atomicApply(
        resourceId = resourceId,
        fence = grant.fence,
        operationId = uniqueOperationId,
        expectedSourceVersion = input.version,
        mutation = updateFrom(input)
    )

    if outcome == REJECT_STALE_FENCE:
        discardLoadedResult()
        return LOST_OWNERSHIP
    if outcome == REJECT_OLD_SOURCE_VERSION:
        return DATA_TOO_OLD
    return outcome
```

This is **contract pseudocode**, not a built-in Redis/Caffeine/Spring API. Rejection outcomes must propagate to callers: if the cache rejects writing `v7` yet the service still returns `v7`, response correctness can still be violated.

### 6.2. Guard example inside a database transaction

If the **destination resource is a relational database** capable of checking the fence alongside business mutations, one design maintains a `resource_fences(resource_id, highest_fence)` table. Assuming the guard row already exists, this SQL outlines the logical order:

```text
BEGIN TRANSACTION

SELECT highest_fence
FROM resource_fences
WHERE resource_id = :id
FOR UPDATE;

IF :incoming_fence < :highest_fence:
    ROLLBACK
    RETURN REJECT_STALE_FENCE

-- Check source version, idempotency/operation order as needed.
UPDATE resource_data SET ... WHERE resource_id = :id;
UPDATE resource_fences
SET highest_fence = :incoming_fence
WHERE resource_id = :id;

COMMIT
```

This is **transaction pseudocode**, not a complete stored procedure. `SELECT ... FOR UPDATE` locks the guard row and all writers must go through **the same row / transaction domain** so checking, mutating, and updating the fence form one atomic unit. Guard rows must be initialized safely via UPSERT when new resources appear; if the query returns no row, there is nothing to lock. Additionally, protect against direct write paths bypassing this protocol.

If business logic updates **multiple resources**, a fence keyed only on `P42` does not give atomicity across resources; the transaction must uphold the full invariant. Tokens also do not replace `available >= quantity` checks when deducting stock or checking balances.

### 6.3. When the destination resource is a Redis cache

Redis can check the fence and write the payload in **one Lua script**. The simplified example below assumes the cache Hash stores `fence` and `payload` under the same key:

```lua
-- KEYS[1] = data key
-- ARGV[1] = normalized fencing token
-- ARGV[2] = serialized payload
-- ARGV[3] = positive TTL in ms
--
-- Token is a fixed-length decimal string,
-- zero-padded on the left, for lexicographical comparison.

local current = redis.call('HGET', KEYS[1], 'fence')
local incoming = ARGV[1]
local ttl = tonumber(ARGV[3])

if not string.match(incoming, '^%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d$')
    or not ttl or ttl <= 0 then
    return redis.error_reply('invalid fence or ttl')
end

if current and incoming < current then
    return 'REJECT_STALE_FENCE'
end

redis.call('HSET', KEYS[1], 'fence', incoming, 'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ttl)
return 'APPLIED'
```

**Why use a 20-digit string?** In typical Lua runtimes / Redis versions, large integers converted to `number` risk precision loss. Lexicographical comparison of equal-length digit strings preserves non-negative numeric ordering in this protocol. Every writer must follow the same normalization rule and validate inputs. This script illustrates guarding **one key within Redis's atomic execution scope**, without yet checking source version, op-id, or tombstones.

**Critical limitation:** if the Redis key holding `fence` suffers **TTL expiration or eviction**, the highest fence disappears too. Afterward, an old request can write again as if no history existed. This Redis script is suitable for reducing stale overwrites **while metadata stays present**, **not as an absolute durability guarantee**. For stricter stale-writer prevention, persist fencing state in a durable/non-evictable store or revalidate against a reliable ordering source.

Never claim that a cache configured with `maxmemory` and `allkeys-lru` retains fencing watermarks forever. Nor can you assume state survives failover intact unless replication and persistence configurations actually guarantee it.

## 7. How to generate fencing tokens properly

### 7.1. Coordinator must protect grant order, not just increment a counter

Illustrative API call:

```text
grant = lockCoordinator.acquire(key, lease=5s)
grant = {
    ownerToken: "random-UUID-for-unlock",
    fencingToken: 102,
    expiresAt: ...
}
```

This is a **design contract**, not a built-in Redis function. The coordinator must prove:

- Token 102 belongs strictly to the second grant; two holders can never be treated as sharing separate grants of the same generation.
- Once 102 is issued, restarts/failovers never reissue 101 or 102 for a new grant within the required scope.
- Acquire confirmation, lease, and token issuance are properly linearized/serialized.
- When a lock is lost or expires, old requests still carry 101 and cannot forge a new generation.

For example, a token derived from a consensus system's revision/sequence can be convenient when that revision reflects grant order relevant to the protected resource. Never use a machine clock timestamp as a monotonic token unless a protocol reliably guarantees ordering (clock skew and restarts break ordering).

### 7.2. The pitfall of naive `SET NX PX` plus `INCR`

Code like:

```text
if redis.SET(lockKey, ownerToken, NX, PX=5000):
    fence = redis.INCR(counterKey)
    return (ownerToken, fence)
```

does not prove correctness under all failures. Lock and counter are separate operations; the app can crash between them. More importantly, if the `INCR` counter rolls back on failover/restore, grant order stops being monotonic across history. Issuing the token at the **wrong moment** relative to the grant can also give a newer holder a number that misrepresents ownership order.

When using Redis for **best-effort** load coordination, you can accept occasional duplicate loads and rely on source version guards. When **hard safety** is required so the destination never accepts a stale writer, thoroughly verify the coordinator, persistence, failover, token issuance order, and destination enforcement—in some systems, a stronger-guarantee coordinator is needed.

## 8. Fencing in cache design: coordinating with single-flight and TTL

Fencing does not coalesce same-key requests into one loader; **it governs write authority across generations**. Single-flight and distributed locks mainly cut **duplicate loads**; destination fencing rejects **late writes from old holders**.

| Mechanism | Problem solved | Does not solve alone |
| --- | --- | --- |
| Caffeine `LoadingCache.get` | Coalesces same-key loads **within one JVM** | Same-key misses across multiple JVMs, source changing mid-load, writes from other workers |
| Redis `SET NX PX` per-key lock | Reduces concurrent leaders for same key while lease is valid | Old holder resuming after lease expiry; lock loss/failover |
| Random owner token + compare-and-delete | Prevents deleting new holder's lock | Does not tell destination which holder is newer |
| Fencing token + atomic destination guard | Blocks lower token after destination records higher token | Duplicate loads on different keys, stale source data with high token, wrong scope |
| Source version / tombstone | Blocks regressive data updates or deleted items per source order | Does not cut duplicate loads if read paths bypass guard |
| TTL, eviction, invalidation | Governs age and capacity of cached entries | Does not guarantee atomic ownership or writer ordering |

### 8.1. Minimal read path with coordination and fencing

```text
readThrough(key):
    value = cache.get(key)
    if value is acceptable:
        return value

    grant = coordinator.tryAcquire(key)  # Includes monotonic fencing token
    if grant not acquired:
        return waitAndRecheckWithinDeadline(key)

    try:
        value = cache.get(key)            # Double-check after lock
        if value is acceptable:
            return value

        loaded = source.loadWithVersion(key)
        outcome = destination.conditionalPublish(
            key, grant.fence, loaded.version, loaded.value
        )
        if outcome was rejected:
            return readCurrentOrFailByContract(key)
        return loaded.value
    finally:
        coordinator.releaseIfOwner(key, grant.ownerToken)
```

Above is **pseudocode**; `conditionalPublish` must check fence and version inside an appropriate atomic boundary. If the lease expired and an old worker resumes, it **must not return its old loaded copy** once the destination rejects the write. Waiting/rechecking must also enforce deadlines so followers never spin forever.

**Double-checking** stops a follower that just acquired the lock from querying the DB when an earlier leader already filled the cache. It differs from fencing: double-checking cuts needless load, whereas fencing protects write ordering.

### 8.2. Load calculation example

Suppose `product:P42` receives **800 RPS** and each source load takes **200 ms**. If the cache expires and every request arriving before population hits the source:

```text
Requests in the wait window ≈ 800 req/s × 0.2 s = 160 requests
```

In a uniform scenario, heavy duplicate loads hit one hot key. Single-flight / distributed coordination cuts source load substantially. **Fencing does not directly cut 160 requests down to one**: it may reject 159 stale writes while all 160 source queries already ran. Protecting the source requires miss coalescing, loader concurrency caps, timeouts, and controlled retries.

### 8.3. Distinct keys can still overload the source

Even with strictly one leader per key, 10,000 distinct keys missing together still issue 10,000 source loads. You need a **global bulkhead/semaphore**, connection pool limits, deadline-bounded queues, admission control, and optionally TTL-bounded negative caching when keys genuinely do not exist.

Never cache timeout/5xx errors as `NOT_FOUND`. For deleted data, a versioned tombstone differs from normal negative caching because it conveys deletion order.

## 9. Caffeine, Redis, and Spring Cache: where does fencing live?

### 9.1. Caffeine inside the JVM

Caffeine `LoadingCache` coalesces concurrent loads for the same key within one cache instance:

```java
LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(id -> repository.loadView(id));

ProductView view = products.get("P42");
```

`ProductView` and `repository` are application-defined types/variables. This is local read-through, **not a distributed fencing coordinator**. Across four JVMs, each JVM can still load the same key once.

Within one JVM, `cache.asMap().compute(key, ...)` updates values conditionally and atomically per key inside that cache instance. However:

- Tokens/versions must be issued at an authoritative place.
- One JVM cannot assume other JVMs have observed the latest fence.
- Entries holding high-water marks can expire or be evicted; never treat them as durable barriers when strict guarantees are required.

### 9.2. Redis as lock and cache

Redis supports simple locks and Lua scripts for atomic checks/updates within a single server/key scope, yet:

- `SET NX PX` + owner tokens handle mainly leases and releases.
- Fencing requires **monotonically increasing tokens** issued strictly in grant order.
- Fencing state must persist and be obeyed by every writer.
- Redis `maxmemory`, eviction, expiration, failover, and replication affect fence durability.
- A Redis cache and a separate database do not share transactions automatically.

When the resource to protect is a **database or object storage**, checking a fence in Redis alone **is insufficient** if the side effect occurs at another destination lacking its own atomic guard.

### 9.3. Spring Cache

`@Cacheable(sync = true)` can ask the provider to synchronize same-key computation, yet defines no fencing tokens and creates no hard distributed lock:

```java
@Cacheable(cacheNames = "products", key = "#productId", sync = true)
public ProductView read(String productId) {
    return repository.loadView(productId);
}
```

Actual behavior depends on `CacheManager` and the provider. `@CacheEvict` only invalidates entries at the abstraction level without establishing ordered ownership generations or stopping old loaders from repopulating after deletes.

When real fencing is needed, place it in an **adapter/service calling the destination's conditional-write API** instead of assuming annotations handle consistency automatically. Verify self-invocation in Spring proxies and any bypassing write paths.

## 10. When the destination resource does not support fencing

The phrase **"when the destination resource supports them"** is the deciding condition. Some destinations support atomic conditional updates by version/fence; others accept only plain writes without storing/checking high-water marks.

For example, an external service exposing only:

```text
POST /external-task
{ "resourceId": "P42", "value": "..." }
```

Without `expectedVersion`, `fence`, conditional writes, or reliable idempotency APIs, the app **cannot make the destination fencing-safe just by checking a token in the service right before the HTTP call**: right after checking, the lease can expire, a new holder can start, and the stale request still reaches the destination.

Options to evaluate:

- Route mutations through a **single writer / serialized gateway** enforcing durable ordering. Ensure the gateway is the sole permitted write path and handle gateway failovers.
- If the destination offers compare-and-swap, version/ETag, or atomic conditional updates, follow that exact contract.
- Use idempotency keys to avoid duplicate side effects on retries, remembering **idempotency does not order old vs. new holders**.
- Adjust workflows to verify results afterward or run reconciliation, or accept weaker consistency if business rules permit.
- For critical actions whose destination lacks necessary guarantees, never claim the system is "fencing-protected."

**Sending an `X-Fencing-Token: 102` header that the destination ignores provides zero ordering protection.**

## 11. Concurrency protocols and failures to examine

### 11.1. Leader dies after acquiring lock

If A crashes, the lease expires so B can receive a new grant. B gets a higher fence and writes to the destination. If A truly died, no stale write occurs; if A merely paused and wakes up, the destination guard rejects A once its token falls below highest accepted.

### 11.2. Leader writes once then retries after lost response

A sends a write with fence `101`; the destination processes it, yet the response drops. A retries. If no higher token appeared, the destination may see the same fence and accept it again. Preventing duplicate side effects requires an **idempotency key / operation ID**, not a fence alone. If B already used `102`, A's retry must be rejected.

### 11.3. A holder reads a stale replica

B holds fence `102` yet reads product `v7` from a replica while primary already committed `v8`. Destination fencing **cannot tell** the true `sourceVersion` if it only inspects token 102. Write paths need source-version guards or sufficiently fresh source reads per contract; otherwise the "new" leader still publishes old data.

### 11.4. Invalidation and tombstones

On updates or deletes, an old loader can write after `DEL`. A **tombstone with `sourceVersion`** prevents deleted data from reappearing; fencing tokens block writers from expired leases. The two relate yet differ:

- Tombstone/version expresses **object mutation order in the source**.
- Fence expresses **write-grant order at the destination resource**.

To ensure deleted data is not republished, check **the response-return path too**, not just `cache.put`. If the destination rejects v7 yet the loader still returns v7 to the client, the business bug remains.

### 11.5. Failover loses highest fence

Suppose the destination accepted 102, then fails over to a replica missing metadata 102 and showing only 100. A sends a write with 101 and could be mistakenly accepted. The fix requires **durability/replication semantics** aligned with the guarantee, not just a comparison script.

### 11.6. Multi-key or multi-service resources

If an operation updates both `product:P42` and `price:P42`, checking a token only inside `product:P42` does not keep the two keys consistent together. Multi-resource invariants need transactions or suitable coordination protocols. One key's grant order does not automatically govern another key.

## 12. Bounding time, resources, and observability

Fencing makes systems **safer** against late old tasks, not **faster** by itself. New costs include:

- One round trip to acquire ownership and receive a fence.
- Persisting highest fence and verifying atomically at the destination.
- Retries / follower waits under contention.
- Latency when sources slow down, leases expire, and rejected writes need handling.

Therefore, measure **safety** and **performance** together:

| Group | Metric | Purpose |
| --- | --- | --- |
| Coordinator | Grant count, token monotonicity violations, acquire latency | Verify token ordering and acquisition cost |
| Lease | Expired while working, ownership loss, release token mismatch | Detect workers running past lease |
| Destination | `staleFenceRejected`, highest fence, atomic update failures | Confirm destination actually rejects stale writers |
| Loader | In-flight loads, single-flight waiters, load duration p95/p99 | Track duplicate loads and queue times |
| Source | Origin QPS, timeouts, DB connection utilization | Ensure stampedes do not overload source |
| Consistency | `sourceVersion` vs. `servedVersion`, stale write attempts | Block regressions and stale responses |
| Cache | Hit/miss, eviction, expiration, Redis memory, JVM GC | Keep capacity and hit rate within budget |

Never use every `resourceId` or `ownerToken` as a Prometheus label: cardinality explodes and data leaks become possible. Group by namespace, outcome, error source, and controlled trace sampling.

### 12.1. Distinguish load amplification from write rejection

Suppose 100 requests miss together; all 100 loaders read the DB and then 99 `conditionalPublish` calls get rejected by fencing. The cache may end up right, yet **DB load stayed excessive**. Report all of:

```text
source_load_started_total
source_load_success_total
coalesced_waiter_total
destination_stale_fence_rejected_total
origin_qps
```

Seeing a high `stale_fence_rejected_total` and calling it a success is wrong. If source requests per miss episode remain high, improve single-flight and bulkheads.

## 13. Fencing test matrix

| Test | Condition | What to prove |
| --- | --- | --- |
| Token increases across grants | A gets 101, lease expires; B gets 102 | New grants always get larger tokens within resource scope |
| GC pause / stale worker | A pauses; B writes 102; A wakes and writes 101 | Destination rejects A; B's data is not overwritten |
| A writes before B reaches destination | A's lease expires yet write 101 arrives before write 102 | Records **limit** of highest-accepted fencing rather than claiming absolute blocking |
| Wrong unlock | A's lease expires, B holds new lock; A releases | A's owner token does not delete B's lock |
| Two writers race at destination | A and B run concurrently with different tokens | Check and mutation serialize atomically |
| Retry with same fence | A sends request, response drops, retries | No duplicate side effect if contract requires idempotency |
| B reads stale source | B holds high fence yet low `sourceVersion` | Blocks publishing stale source data if freshness required |
| Redis cache eviction | Entry holding highest fence is evicted | Exposes limit; durable guard used if hard safety needed |
| Coordinator failover | Newly issued token not yet replicated | Never reissues old tokens, or system fails cleanly per contract |
| Destination failover | Destination replica lacks latest highest fence | Does not accept stale tokens due to lost metadata |
| Bypassing writer | One code path calls plain `SET` | Test catches and blocks unguarded bypasses |
| Multi-instance Spring | 4 JVMs read cold key together | `@Cacheable(sync=true)` is not mistaken for cluster fencing |
| Delete/loader race | DB deletes v8 while loader holds v7 | Tombstone/source version blocks republishing deleted record |
| Many keys miss | 10,000 distinct keys miss together | Global loader limit and DB QPS stay within budget |

### 13.1. Controlled simulation practice

Set up a mock test coordinator issuing sequential grants 101 and 102. Have a mock destination maintain `highestAcceptedFence` via an **atomic operation** or test database. Use `CountDownLatch` to force exact order:

```text
1. A gets fence=101, starts load; pause before publish.
2. Simulate lease 101 expiry; B gets fence=102.
3. B publishes payload v8; destination.highestFence = 102.
4. Release A to publish payload v7 with fence=101.
5. Assert A gets REJECT_STALE_FENCE.
6. Assert destination still holds payload v8.
7. Assert A does not return v7 to client if contract forbids stale.
8. Repeat swapping A and B order to observe the T7 edge case from section 5.1.
```

After unit tests, run **multi-process integration tests** with real Redis/DB/network fault injection. Two threads in one JVM cannot prove distributed fencing or failover semantics.

### 13.2. Testing coordinator monotonicity

Record ACKed grant tokens across failover/restart tests and verify:

```text
fence(grant n+1) > fence(grant n)
```

Verify within the same resource scope and exact grant order. Happy-path testing is insufficient: specifically simulate crashes between **incrementing counter and ACK**, **ACKed yet unreplicated state**, and **lock expiry mid-work**. Without proving this, never promise "never stale writes" for that system.

## 14. Common misconceptions

**Misconception 1: "Redis lock has a 5-second TTL, so A cannot write after second 5."** A paused worker can resume after lease expiry; you need destination enforcement or current-authority checks.

**Misconception 2: "The lock's UUID is a fencing token."** UUIDs verify release rights; they cannot order grants without an ordering protocol.

**Misconception 3: "Workers checking whether they still hold the lock before writing is enough."** Between check and write, ownership can change. The check must be **enforced atomically** alongside the side effect at the destination.

**Misconception 4: "Checking version in Redis before updating the DB is enough."** Redis check and DB write are not one transaction; if the DB is the destination, use a DB guard or equivalent destination API.

**Misconception 5: "Fence 102 always means newer data than fence 101."** Grant order differs from data version order; worker 102 can still read a stale replica.

**Misconception 6: "Low tokens are always blocked the instant the lease expires."** Highest-accepted fencing blocks low tokens **after the destination sees a higher token**, not instantaneously when a new lease is issued.

**Misconception 7: "Equal tokens mean retries are definitely safe."** Fencing does not automatically make side effects idempotent; operation IDs and sequences may be needed.

**Misconception 8: "Redis key holding highest fence has a TTL so it stays completely safe."** TTL/eviction can purge the watermark and lose the barrier against stale tokens.

**Misconception 9: "Having `@Cacheable(sync = true)` means the whole cluster is fenced."** Spring Cache depends on the provider; it does not supply monotonic coordinator tokens or atomic destination guards.

**Misconception 10: "Fencing eliminates cache stampedes."** Fencing can reject **stale writes**, not coalesce **source queries already sent**.

## 15. Self-check questions

**Question 1.** A has a 5-second lease and token 101; A hits an 8-second GC pause. B gets granted token 102 and writes to the destination. What condition lets the destination reject A when A wakes up?

*Hint:* Destination persisted `highestAcceptedFence=102` and checks token + mutation atomically, so incoming 101 is rejected.

**Question 2.** Why are `SET lockKey randomUUID NX PX 5000` and Lua UUID unlocking not yet a fencing solution?

*Hint:* UUID proves lock-deletion rights, not an order allowing the destination resource to identify older vs. newer holders.

**Question 3.** Destination still holds `highestAcceptedFence=100`. A with token 101 loses its lease, B gets granted 102 yet has not written. If A sends write 101 before B, does watermark-based fencing block A?

*Hint:* Not necessarily; A can be accepted before 102 reaches the destination. State this limit clearly in guarantees.

**Question 4.** Two writes both carry fence 102. Is accepting both guaranteed to be business-correct?

*Hint:* No. Define writes per grant, operation order, idempotency, and business invariants.

**Question 5.** B holds token 102 yet loads `sourceVersion` 7 from a replica while the primary holds v8. Does fencing guarantee B's value is the latest?

*Hint:* No. Tokens order grants; `sourceVersion`/freshness must be governed separately.

**Question 6.** If Redis evicts the key storing `highestAcceptedFence=102`, what can happen?

*Hint:* The destination loses its barrier and may accept an old request with 101 as if fresh; use durable guard storage if promising hard safety.

**Question 7.** Can you attach header `fence=102` to an HTTP request to an API that ignores token comparison and consider it safe?

*Hint:* No. The destination must enforce the protocol; an ignored header never prevents stale writes.

**Question 8.** A system receives 800 RPS on a hot key and source loading takes 200 ms. Roughly how many requests can arrive while waiting, and does fencing coalesce these DB reads?

*Hint:* Roughly 160 requests in a uniform model. Fencing does not coalesce loads; you need single-flight/bulkheads.

**Question 9.** A Redis primary issues fence 102 via `INCR`, then fails over to a replica that missed the counter update. Why is there a risk?

*Hint:* The counter may reissue 101/102 after failover; monotonicity guarantees must be proven at the coordinator.

**Question 10.** To protect an inventory deduction in the database, should the fence check live in Redis or in the same transaction as the inventory update?

*Hint:* Inside the destination's own transactional domain, alongside business inventory conditions; a separate Redis check is not atomic with the DB.

## Key takeaways

**A fencing token is an ordering mark of ownership**, enabling a destination resource capable of **atomic compare-and-write** to reject tasks from older grants once a newer grant has been recorded. It differs from an unlock UUID: UUIDs guard releases, whereas fencing tokens must increase monotonically and be **enforced by the destination**. Reliable guarantees require ordering, atomicity, durability, and consistent scope across the token-issuing coordinator, every write path, and the destination's highest-fence metadata.

In **DATA_CACHING**, fencing complements single-flight, Redis locks, Caffeine `LoadingCache`, Spring Cache, TTL, eviction, invalidation, source versions, and tombstones. It **does not** halt loaders when leases expire, **does not** stop stale operations arriving before a new token reaches the destination, **does not** ensure fresh source reads, and **does not** prevent multi-key miss stampedes. State guarantee scopes explicitly and measure **rejected stale writes, origin QPS, load amplification, p95/p99, freshness, and memory** to speed up caches while upholding business correctness.
