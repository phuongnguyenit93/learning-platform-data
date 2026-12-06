# Conditional Updates and Version Comparison

When multiple requests read and write the same key concurrently, **the last one to finish is not necessarily the latest data**. A request can read an old version, process slowly, and then overwrite a newer result already updated by another request. Redis, Caffeine, or Spring Cache can reduce read latency, yet a plain `put` operation does not inherently understand business version ordering.

**Conditional updates** permit a state change only when a condition still holds at update time. For example, "change from version 17 to 18 only if the record is currently still 17," or "populate the cache with version 18 only if the cache does not already know about version 19." When compare and write execute **atomically**, you reduce risks of *lost updates*, *stale overwrites*, and certain invalidation races.

This lesson belongs to the **Concurrency** chapter of the **DATA_CACHING** module. We progress from CAS (*compare-and-set*), optimistic locking at the source, and revision checks during cache fills, to implementations with **Redis, Caffeine, and Spring Cache**. It also explains boundaries around TTL, eviction, invalidation, cache stampedes, and distributed caches; the goal is **reducing latency and source load while preserving correctness, freshness, and capacity**.

## 1. Why can the same key be written incorrectly?

Suppose PostgreSQL stores a product:

```text
tenantId = tenant-A
productId = p-42
priceMinor = 250000
revision = 17
```

Two administrators open the edit form at the same revision 17. Person A changes the price to 240,000; person B changes it to 230,000. If both operations execute only:

```sql
UPDATE products
SET price_minor = :new_price
WHERE tenant_id = :tenant_id AND id = :product_id;
```

the later update overwrites the earlier one **without detecting the concurrent modification**. This is a form of *lost update*.

Similarly, two cache-aside requests both miss, read the DB at different times, and write to Redis:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as PostgreSQL
    participant W as Writer
    participant B as Request B
    participant C as Redis
    A->>DB: SELECT product -> rev=17
    W->>DB: UPDATE and COMMIT -> rev=18
    B->>DB: SELECT product -> rev=18
    B->>C: SET rev=18
    A->>C: SET rev=17 (arrives late)
    Note over C: Cache rolls back to old copy
```

Here there is not necessarily a *lost update* in the database: the DB already holds the correct revision 18. Yet **the cache regressed** due to a stale result. Both problems look similar on the surface, yet require protection at **two different layers**.

### Two distinct invariants

1. **Source invariant:** A business mutation commits only if the source record's revision still meets the expected condition.
2. **Cache invariant:** A candidate whose revision is lower than a revision the cache already knows must not overwrite a newer copy.

A system can satisfy the source invariant yet still fail at the cache if `SET` is unconditional; conversely, a cache can strictly advance revisions while the DB suffers lost updates if the source does not enforce the condition.

## 2. What is a conditional update?

**CAS – compare-and-set** typically takes the form:

```text
compareAndSet(key, expectedVersion, newValue, newVersion):
    atomically:
        if currentVersion(key) != expectedVersion:
            return CONFLICT
        write newValue with newVersion
        return SUCCESS
```

The decisive requirement is that **comparison and mutation must be atomic with respect to the protected state**. Running `GET`, checking in the application, and sending `SET` in another network call allows data to change in between.

Distinguish three condition types:

| Type | Condition | When to use |
| --- | --- | --- |
| **Expected-version CAS** | `current == expected` | When a command intends to modify the exact copy a user read, to detect conflicts |
| **Accept no older than current** | `candidateRevision >= currentRevision`, or `>` when appropriate | When cache fills/refreshes from a source can finish out of order |
| **Floor-based fencing** | `candidateRevision >= knownFloor` | When a cache key may be empty from deletion/eviction yet the system already knows a newer version exists |

All three are **conditional updates**, but they are not interchangeable. A client-supplied `expectedVersion` is not proof of write permission; always authenticate the actor and enforce tenant and business constraints.

### Three outcome types to represent explicitly

```text
APPLIED   -> state updated per condition
CONFLICT  -> current revision differs from expected condition
ERROR     -> uncertain whether operation completed due to infra error/timeout
```

**Never turn a timeout into CONFLICT or SUCCESS.** A network command may have executed on the server while the response was lost. When retrying, you need a way to re-read state, an idempotency key, or a proper recovery contract.

## 3. Choosing a version to compare

A useful version must be generated and maintained by an **authoritative source** with an explicit scope.

| Candidate | Suitable for newer/older comparison? | Notes |
| --- | --- | --- |
| `revision BIGINT` incremented inside entity write transactions | **Yes**, when all write paths obey it | Optimistic locking or conditional updates |
| Aggregate revision spanning multiple tables | **Yes**, if incremented whenever any dependency changes | Suitable for caching DTOs joined across tables |
| Generation/epoch of a query set | **Yes**, for switching namespaces on lists/searches | Can trigger widespread cold caches |
| `updated_at` timestamp | **Conditionally** | Resolution, clock skew, and commit ordering can cause collisions/errors |
| Kafka offset | **Meaningful only within the same partition** | Not a global ordering across topics/partitions |
| Content hash | **Cannot establish ordering** | Same hash identifies content, not which copy is newer |
| JSON/DTO `schemaVersion` | **No** | Structural version, not data version |
| Remaining TTL | **No** | Measures storage lifetime, not commit order |

**Comparison scope:** the revision of product `tenant-A/p-42` must never be compared against `tenant-B/p-42`. Multi-tenant keys must include tenant and resource ID, and enforce authorization on both cache hits and misses.

If a product's price is derived from `products`, `prices`, and `tenant_discounts`, the `products` row revision alone may not cover the full output. You may need an **aggregate revision**, a well-defined version vector, or a dependency-set generation.

### The ABA case: identical content does not mean the old version

```text
revision=10: status=ACTIVE
revision=11: status=PAUSED
revision=12: status=ACTIVE
```

An old request carrying `status=ACTIVE` from revision 10 looks identical in content to revision 12, yet **must not be treated as fresh** just because field values match. Because state transitioned in between, compare revisions rather than comparing values or hashes alone.

When IDs can be deleted and reused, you also need an **incarnation/generation** to tell the "old entity" apart from a "new entity with the same ID." Never let a late event from a previous incarnation overwrite a later incarnation.

## 4. Optimistic locking in the database: protecting business updates

Example price-change command using a previously read `expectedRevision`. In PostgreSQL:

```sql
UPDATE products
SET price_minor = :new_price_minor,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id
  AND revision = :expected_revision
RETURNING revision;
```

- If **one row** returns and the transaction commits, the application knows the new revision.
- If zero rows return, the record may not exist, may not belong to the tenant, or the revision changed; differentiate per security/application policy.
- If the transaction rolls back, never report success or emit invalidation for uncommitted changes.
- If a command modifies multiple rows, other invariants must still be checked within **the same transaction** using appropriate isolation/locking.

Two requests both sending `expectedRevision=17` to change price: when the DB enforces the condition, **both cannot succeed in advancing 17 to 18**. The losing request must handle the conflict, typically by reloading state and requesting a new decision.

### Spring Data JPA and `@Version`

In Spring Data JPA, an entity can use a `@Version` field to support optimistic locking:

```java
@Entity
public class Product {
    @EmbeddedId
    private ProductId id;

    @Version
    private Long revision;

    private long priceMinor;

    public void changePrice(long priceMinor) {
        this.priceMinor = priceMinor;
    }
}
```

When the entity is updated through the appropriate ORM flow, the provider checks the version on write and can throw `OptimisticLockException` or the corresponding Spring exception on conflict. Verify mapping rules, locking, transactions, and exception handling for your actual application version.

**Warning:** a direct SQL statement, bulk update, or import job **does not automatically honor `@Version`** just because the entity carries that annotation. All writers must share the same revision contract or DB-level lost-update protection.

This is **source protection**. After commit, the cache still needs invalidation or version-checked updates; `@Version` on an entity does not teach Redis how to compare revisions.

## 5. Why two commands, GET then SET, are not enough

A commonly seen piece of logic:

```text
current = redis.GET(key)
if candidate.version >= current.version:
    redis.SET(key, candidate)
```

Suppose two workers run concurrently:

```mermaid
sequenceDiagram
    participant A as Worker A rev=17
    participant B as Worker B rev=18
    participant C as Redis
    A->>C: GET -> rev=16
    B->>C: GET -> rev=16
    B->>C: SET -> rev=18
    A->>C: SET -> rev=17
    Note over C: Each worker's condition held earlier, yet final result is wrong
```

That is a **TOCTOU – time of check to time of use** race. Atomicity must reside **where the protected state lives**.

Within one JVM, you can use per-key atomic operations on a concurrent map. With Redis shared across instances, use a **Lua script** or `WATCH`/`MULTI`/`EXEC` with retries. With a database, use a single `UPDATE ... WHERE revision = expected` or a transaction with suitable locking/isolation.

**Do not rely on a Java `synchronized` lock to protect Redis across multiple instances.** Each instance has its own lock, so it cannot prevent cluster-wide write regressions.

## 6. Redis: writing cache only if candidate is no older

With cache-aside, a source-loaded candidate can arrive late. You can store a Redis hash:

```text
cache key: product:v3:t:tenant-A:id:p-42
hash fields:
  revision = 18
  payload  = {"id":"p-42","priceMinor":240000}
TTL: 60 seconds
```

Example atomic Lua script accepting the candidate when the key is empty or the incoming revision is **greater than** the stored one; on equal revision, treats an equivalent version as already present and **does not reset TTL**.

```lua
-- put_if_newer.lua
-- KEYS[1] = Redis hash key
-- ARGV[1] = candidateRevision, integer within exact comparison range
-- ARGV[2] = serializedPayload
-- ARGV[3] = ttlMilliseconds, positive integer

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if incoming == nil or ttlMs == nil or ttlMs <= 0 then
    return redis.error_reply('Invalid revision or TTL')
end

local currentText = redis.call('HGET', KEYS[1], 'revision')
if currentText then
    local current = tonumber(currentText)
    if current == nil then
        return redis.error_reply('Invalid cached revision')
    end

    if incoming < current then
        return 0 -- REJECT_OLDER
    end
    if incoming == current then
        return 2 -- SAME_REVISION; do not overwrite or extend TTL
    end
end

redis.call('HSET', KEYS[1],
    'revision', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ttlMs)
return 1 -- APPLIED
```

**Meaning and limits:**

- Redis runs a Lua script as a single atomic operation on the keys accessed within the script on the relevant shard; concurrent requests do not interleave between `HGET` and `HSET`.
- `revision` must come from the **authoritative source**, not an arbitrary local counter incremented at each API instance.
- The script compares only against **a value that still exists**. If the key was `DEL`eted, expired, or evicted, it **has no memory** that the cache previously saw a higher revision.
- Equal revisions are skipped to avoid overwriting with different content sharing a revision; if the system can produce **different payloads with the same revision**, the version contract is **incomplete**.
- Lua `tonumber` uses numbers with finite precision: keep revisions in an exactly comparable integer range (e.g., **0 to below `2^53`**) or implement exact string/integer comparison.
- Align schema versions and serializers: the script uses a **Redis hash** with `revision`/`payload`; never share the same key with a Spring Cache adapter writing a differently formatted JSON string.
- Enforce payload size, TTL, namespace, and access control in the application layer; the script does not replace those checks.

### Why not just call `SET NX` or `SET XX`?

`SET NX` writes only if the key does not exist, and `SET XX` writes only if the key already exists. Neither option **compares business versions**. `NX` can reject a newer copy that needs to replace an older one; `XX` can accept a late stale copy simply because the key exists.

If you want revision-based CAS, you need real revision checking. Never treat existence flags as a substitute for ordering comparisons.

## 7. Redis WATCH/MULTI/EXEC: optimistic CAS with retries

Another way to guard Redis mutations is an **optimistic transaction** using `WATCH`:

```text
WATCH key
current = HGET key revision
if condition fails:
    UNWATCH
    return CONFLICT

MULTI
HSET key revision candidateRevision payload candidatePayload
PEXPIRE key ttlMs
EXEC
```

If `key` changes after `WATCH` and before `EXEC`, `EXEC` aborts the queued commands; the application **must inspect the result and either retry within bounds or return conflict**. Ensure the same Redis connection retains `WATCH` state through `EXEC`, and account for key expiration/mutation semantics in your Redis version.

This is **pseudocode**, not ready-to-paste production commands. Production code must handle:

- **Bounded** retries with backoff/jitter so a hot key never causes an infinite loop.
- Network errors after `EXEC` leave the result **ambiguous**: never assume the transaction did not execute.
- When the condition fails, do not retry by forcing an old candidate to look "new"; **reload from the source** or report conflict.
- Under Redis Cluster, multi-key transactions/scripts must target keys in the same hash slot per Cluster rules.

**Lua or WATCH?** Lua fits simple, atomic check-and-write operations on Redis. `WATCH` helps when comparison logic is structured optimistically and retries are acceptable. Neither creates a **joint atomic transaction between Redis and PostgreSQL**.

## 8. Redis Cluster and multi-key CAS

If you add a separate **minimum-version floor** key alongside a payload key, ensure scripts read/write both keys on the same Redis shard.

For example:

```text
product:{t-A:p-42}:floor
product:{t-A:p-42}:value
```

The portion inside braces is a **hash tag** instructing Redis Cluster to place both keys in the same slot. Keys should include normalized tenant and ID. Never use a single hash tag for **all products of tenant A**, as concentrating load into one slot creates a hot spot.

With a single hash key holding both revision and payload, the script in section 6 touches one key and avoids multi-key cross-slot issues. When adding floors, cache generations, or derived keys, identify the atomic execution boundary and the true boundary of the invariant.

Never assume two separate Lua scripts on two keys in different slots form an atomic transaction across Redis Cluster. When guarantees must cross shards or span Redis and the DB, move coordination to an **authoritative coordinator/source** or adjust the design.

## 9. Blocking stale fills after key invalidation

CAS comparing only against **the revision currently inside the payload** has a blind spot: an empty key carries no record of newer versions seen earlier.

```text
T0  Reader A loads rev 17 from DB, runs slowly
T1  Writer commits rev 18
T2  Invalidation deletes Redis value
T3  Reader A sees empty key, put_if_newer accepts rev 17
T4  Later requests get rev 17 again
```

The fix is maintaining a separate **version floor**:

```text
product:{t-A:p-42}:floor = 18
product:{t-A:p-42}:value = absent
```

When a commit event for revision 18 arrives, raise `floor = max(floor, 18)`. When a reader attempts to store candidate rev 17, check `candidate >= floor` before writing. **Checking the floor and writing the candidate must be atomic together**, otherwise the race remains.

### Desired atomic flow

```mermaid
flowchart TD
    A[Reader has candidate rev=17] --> B[CAS operation on Redis]
    B --> C{candidate >= floor?}
    C -->|No| D[Reject; do not write cache]
    C -->|Yes| E{candidate >= currentRevision?}
    E -->|No| D
    E -->|Yes| F[Write value with TTL]
    D --> G[Re-read source if response needs freshness]
    F --> H[Allowed to serve per freshness policy]
```

Invalidation consumers and reader puts must follow the same rule:

```text
onSourceCommitted(revision):
    atomic:
        floor = max(floor, revision)
        if cachedValue.revision < floor:
            delete cachedValue

onCacheFill(candidate):
    atomic:
        if candidate.revision < floor:
            REJECT
        else if cachedValue exists and candidate.revision < cachedValue.revision:
            REJECT
        else:
            ACCEPT_IF_POLICY_ALLOWS
```

Things to keep in mind:

- A floor only protects against revisions **already known**. If CDC/events lag, the floor still trails the live source.
- If the floor expires via TTL, is evicted, or is lost on failover, old candidates can slip in again; define floor retention and storage durability to match your guarantee level.
- When a DELETE removes an object, retain a **tombstone revision** to stop old UPDATE events from resurrecting the record.
- If caches join multiple tables, a single-entity floor may be insufficient; use generation/aggregate revisions.
- If CAS rejects the put, **the current request may still hold the old candidate in memory**. If the response requires `minRevision`, verify before returning—either re-read from primary or fail.

Do not deploy floors for every key without capacity sizing: non-expiring floors/tombstones can cause unbounded key growth.

## 10. Comparing versions in Caffeine with `asMap().compute`

Caffeine is a JVM-local cache. One way to block stale candidates within **the same instance** uses per-key atomic map computation:

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.util.concurrent.atomic.AtomicBoolean;

record VersionedProduct(long revision, ProductView value) {}

boolean putIfNewer(Cache<String, VersionedProduct> cache,
                   String key, VersionedProduct candidate) {
    AtomicBoolean accepted = new AtomicBoolean(false);

    cache.asMap().compute(key, (ignored, current) -> {
        if (current != null && candidate.revision() <= current.revision()) {
            return current;
        }
        accepted.set(true);
        return candidate;
    });

    return accepted.get();
}
```

For a given key, `compute` calls are coordinated atomically by the map structure; a `rev=17` candidate cannot overwrite `rev=18` **already present in that instance**. The boolean flag illustrates the outcome; inspect actual API and cache configuration choices.

**Limitations to remember:**

1. `asMap().compute` does not merge caches on instances A, B, and C into one atomic region.
2. Once an entry expires or is evicted, `current` is `null` and an older revision can be accepted.
3. The `compute` function should be **short, with no DB/HTTP calls inside**, because slow computations cause contention; load data first, then only compare and store inside the atomic operation.
4. Store **immutable values** containing revision and payload; never mutate cached objects in place, or earlier checks become meaningless.
5. A floor in Redis L2 does not automatically make Caffeine L1 serve fresh copies; add L1 invalidation/fan-out, short TTLs, or read-time revision checks when required.

**Distinguish single-flight from CAS:** `cache.get(key, loader)` can coalesce same-key loads within one instance, but does not compare source revisions by default. CAS blocks certain regressive writes, yet does not reduce load counts when many misses happen. You may need **both**.

## 11. Spring Cache: `@CachePut` has no built-in business CAS

Example:

```java
@CachePut(
    cacheNames = "productViewV3",
    key = "#result.tenantId() + ':' + #result.productId()"
)
public ProductView refreshProduct(UUID tenantId, UUID productId) {
    return repository.loadView(tenantId, productId);
}
```

`@CachePut` runs the method and writes the result per provider semantics. If request A loads revision 17 slower than request B loads revision 18, an unconditional put can **write rev 17 after rev 18**.

Similarly:

- `@Cacheable` serves cache-aside, without guaranteeing the newest data across instances.
- `@Cacheable(sync=true)` can help synchronize same-key computation **per provider capability/scope**, yet is not cluster-wide `sourceRevision`-based CAS.
- `@CacheEvict` deletes the entry without retaining a floor unless explicitly built.
- TTL in `CacheManager` only caps lifetime; it does not reject late old operations.
- `@Transactional` on the DB does not merge Redis updates into the same atomic commit.

When real CAS/version guarding is needed, build a **cache adapter with an explicit contract**, backed by a provider supporting appropriate atomic operations:

```java
public record Versioned<T>(long revision, T value) {}

public interface VersionedCache<K, V> {
    java.util.Optional<Versioned<V>> get(K key);

    // Populate only if not going backward relative to known revision/floor.
    PutOutcome putIfFresh(K key, Versioned<V> candidate);

    // Called after source commit and verified event.
    void advanceFloorAndInvalidate(K key, long committedRevision);
}

public enum PutOutcome {
    APPLIED, ALREADY_CURRENT, REJECTED_OLDER
}
```

Have read paths use this adapter instead of mixing unconditional `@CachePut` onto **the same Redis hash key** managed by Lua CAS. If Spring Data Redis serializers and Lua expect different storage formats, payloads become unreadable or lose version guarantees.

## 12. Source conditional updates and cache updates must coordinate in order

A price-change command flow:

```mermaid
flowchart TD
    A[Client sends expectedRevision=17] --> B[Verify permissions and validate input]
    B --> C[DB transaction: UPDATE WHERE revision=17]
    C --> D{Commit succeeded?}
    D -->|No, conflict/rollback| E[Return conflict or appropriate error]
    D -->|Yes, rev=18| F[Emit post-commit invalidation or write outbox]
    F --> G[Consumer advances floor and evicts old cache]
    G --> H[New reader misses, loads source rev>=18]
    H --> I[Atomic putIfFresh]
```

Key points:

1. **The data source** decides whether the command succeeds, typically via optimistic locking, DB constraints, or proper transactions.
2. **Only after commit** is the new revision treated as official.
3. Invalidations carry the **committed revision**, avoiding speculative revisions when transactions might roll back.
4. **The cache guard** must reject old readers writing backward when refreshes complete out of order.
5. **Read paths** still need a freshness contract: a cache hit on rev 17 before the rev 18 event arrives can still be stale.

### Why calling `cache.put` inside a transaction is dangerous

If a writer puts rev 18 into Redis **before the DB commits** and the transaction then rolls back, the cache serves data that never existed at the source. Conversely, deleting the cache before commit lets concurrent readers load the old version back in. Place the boundary clearly **after commit** and recognize that DB and cache are not implicitly one atomic transaction.

When reliable event delivery is needed, a **transactional outbox** writes the message in the same DB transaction; a relay publishes it and invalidation consumers handle retries/idempotency. Even that does not collapse commit time and cache-clean time into one instant; lag must still be monitored.

## 13. Choosing `>` vs. `>=` when comparing versions

A small detail decides exact behavior:

| Condition | Meaning | Consequence |
| --- | --- | --- |
| `incoming > current` | Replace only when revision increases | Keeps existing value/TTL if revision is equal |
| `incoming >= current` | Allows rewriting the same revision | Can reset TTL or replace differing payloads with same revision |
| `incoming == expected` | Optimistic-mutation CAS | Does not imply `incoming` is a newer revision |
| `incoming >= floor` | Meets known minimum watermark | Does not ensure newer than current payload without also checking payload revision |

**Recommendation:** if one revision uniquely represents an immutable payload snapshot, equal revisions should return **ALREADY_CURRENT** without rewriting. If you need to refresh TTL after revalidating against the source even when the revision hasn't changed, design a dedicated **revalidation** operation that records verification timestamps and enforces age bounds per contract.

For instance, a loader reading rev 17 from a lagging replica must not accidentally extend rev 17's TTL merely because the revision is "equal." Verification against a sufficiently fresh primary has a different meaning than copying stale cache entries.

For **negative caching**, `NOT_FOUND` must carry an explicit state/version or generation; once the source creates a record at rev 18, an old negative marker must never be "renewed" simply because an earlier reader saw `NOT_FOUND`.

## 14. When CAS fails: retry or return conflict?

Not every rejection calls for a retry.

### Business write commands

If a user submits `expectedRevision=17` while the DB is already at 18:

- **Never silently overwrite 18** by swapping `expectedRevision` to 18 and retrying with the old values; that recreates a semantic *lost update*.
- Reload version 18 and let the user/business workflow merge, abort, or confirm the new change.
- For APIs, use HTTP `409 Conflict` or `412 Precondition Failed` per endpoint contract; if using `ETag/If-Match`, ensure the ETag genuinely binds to the protected version.
- For idempotent commands, use an idempotency key to distinguish retries of the same request from a new command.

### Cache fill/refresh

If candidate rev 17 is rejected because rev 18 or floor 18 is already present:

- This is usually **expected concurrency behavior**, not a critical error.
- Never overwrite just to boost hit rate.
- If the response does not require strict freshness, complete within the documented staleness bound; record a metric for rejected fills.
- If the response requires `minRevision=18`, **never return candidate 17**. Re-read from an eligible source, or return a bounded error/timeout.
- Avoid infinite retries while a replica lags. Fail over reads to primary, apply brief backoff, or fail explicitly.

### Infrastructure errors

When Redis times out, it is uncertain whether the script executed. You must:

- Make operations idempotent across retries.
- Re-read state or rely on revisions to verify when needed.
- Bound retries and waiting requests.
- Never turn cache errors into `NOT_FOUND` or bad business decisions.
- Separate metrics for **version-based CONFLICT** and **infrastructure ERROR**.

## 15. How TTL, eviction, and ABA weaken guarantees

TTL and eviction can **erase the very state CAS relies on**.

Example:

```text
T0 Redis value=rev18
T1 Redis value expires on TTL or is evicted
T2 Old reader carrying rev17 tries to refill
T3 put_if_newer sees empty key -> allows rev17
```

CAS comparing only against an existing payload **cannot prevent T3**. If you require "never regress even after deletion," you must maintain an active floor/tombstone/generation. Yet floors also carry costs:

- Each floor key adds key count and memory.
- If the floor TTL is shorter than the maximum lifetime of a stale request, the race can return.
- If Redis uses an eviction policy that can drop floor keys, document that limit on the guarantee.
- If Redis fails over / loses writes or recovers from an old backup, floors can roll back.
- When IDs are reused, generation/incarnation is needed so two distinct entities are not compared together.

**Never store floors inside a freely evictable cache and promise absolute monotonicity.** If strict guarantees are mandatory, persist versions durably or verify at the source before accepting stale copies.

A special case is **sliding TTL on access**. Hot keys can stay alive indefinitely without revalidating against the source; CAS guards the order of versions received, **not delivery of new version events**. Design freshness/TTL and invalidation independently of CAS.

## 16. Combining with cache stampedes and multiple instances

CAS **does not reduce the number of requests missing together**. When a Redis key expires, 50 instances can query the source simultaneously. CAS only prevents stale results from overwriting newer ones; all 50 source queries may still have fired.

Complementary tools:

1. **Per-key single-flight within each instance:** Caffeine `get(key, loader)` or a controlled promise/future map.
2. **Limit concurrent source loads:** semaphores, bounded queues, timeouts, and backoff.
3. **Distributed coordination when truly needed:** time-bounded locks plus fencing if old workers can resume after expiry.
4. **TTL jitter and early refresh:** spread miss timings apart so many keys do not expire together.
5. **Write-time version guard:** even with locks, block tasks carrying lower revisions. An expired lock does not guarantee the old worker stopped.

### How do locks and fencing tokens differ?

A distributed lock can expire while worker A is stuck on a slow DB call. Worker B acquires a new lock and loads newer data. A wakes up later and writes stale results. **Checking only "A held the lock once" is insufficient.**

A monotonically increasing **fencing token** verified by the downstream resource before writing rejects workers with old tokens. However, a lock's fencing token **is not automatically identical to the data's `sourceRevision`**; define both version spaces clearly, which invariants they protect, and where atomic verification executes.

## 17. Concurrency test matrix to implement

Sequential tests rarely uncover races. Force exact interleavings using latches/barriers or a controllable fake data source.

| Scenario | Expected outcome |
| --- | --- |
| Two commands with same `expectedRevision` 17 | Only one DB command commits from 17; the other receives conflict |
| Reader A loads rev 17 slowly, B loads rev 18 fast | A cannot overwrite rev 18 already in cache |
| CAS using separate GET then SET | Test reproduces TOCTOU bug; real implementation uses atomic mechanism |
| Key deleted after rev 18 commit, reader A fills rev 17 late | Floor 18 blocks rev 17 if contract requires it |
| Rev 19 event arrives before rev 18 | Floor does not regress; older event does not downgrade cache |
| Cache value rev 18 evicted, rev 17 arrives | Behavior matches floor/hard contract retention |
| Caffeine A holds rev 17, Redis already has rev 18 | A does not serve past allowed staleness or checks version |
| Loader gets rev 17 from replica when `minRevision=18` | Does not return rev 17 as satisfying the requirement |
| DELETE rev 19 arrives after UPDATE rev 18 | Rev 18 cannot resurrect deleted entity |
| Delete then recreate with same ID | Generation/incarnation separates new entity from old |
| Two candidates share revision yet differ in payload | Surfaces revision-contract bug instead of silently swapping payloads |
| Redis script fails midway / times out | Never treats timeout as APPLIED; bounded retry/reconciliation |
| Redis Cluster puts floor and value in different slots | Test catches cross-slot config rather than claiming atomicity |
| TTL resets on equal-revision write | Does not accidentally extend stale lifetime |
| Spring `@CachePut` writes unconditionally | Never shares CAS keys without a coordinating adapter |
| 100 concurrent misses | Measure DB load counts, latency, rejections, and single-flight effectiveness |
| Actor from tenant B accesses tenant A's key | Cannot read/modify A's key; authorization runs before cache |

Concrete interleaving test example:

```text
R1: SELECT from source -> rev 17; pause before put
W:  conditional UPDATE rev 17 -> rev 18; COMMIT
E:  consumer raises floor to 18 and evicts old value
R2: reads rev 18 from source; putIfFresh -> APPLIED
R1: resumes put rev 17 -> REJECTED_OLDER
ASSERT: cache revision >= 18
```

Also test the reverse ordering:

```text
R1 puts rev 17 first
E raises floor 18 afterwards
ASSERT: rev 17 payload is deleted
R2 reads rev 18 and puts -> APPLIED
```

For distributed systems, test against **real Redis or a close equivalent**, with multiple connections/instances, restarts, and network faults; a single-threaded mock does not prove deployment atomicity.

## 18. Observing CAS and evaluating overhead

A correct CAS design can still slow the system down if conflicts happen constantly or scripts execute repeatedly on every miss.

| Metric | Question to answer |
| --- | --- |
| `cache_conditional_put_total{outcome="applied"}` | How many candidates are accepted? |
| `cache_conditional_put_total{outcome="rejected_older"}` | Are many stale loaders or late events occurring? |
| `cache_conditional_put_total{outcome="same_revision"}` | Are many retries/duplicate loads occurring? |
| `db_optimistic_lock_conflict_total` | Are users/services frequently writing against stale copies? |
| `cache_floor_advance_total` | Do version updates reach the guard steadily? |
| `cache_revision_gap` via sampling | Is the cache lagging behind the source? |
| `cache_stale_response_total` | Did responses violate `minRevision` or freshness contracts? |
| `redis_script_latency` / retry/error rate | Is the atomic guard becoming a bottleneck? |
| `db_query_qps`, p95/p99 source latency | Is CAS or a miss storm overloading the source? |
| Caffeine/Redis eviction, TTL expiry, memory | Are value/floor keys being lost or consuming excessive memory? |
| CDC/event lag, invalidation failures | Why is the floor not advancing promptly after commits? |

Never put millions of `tenantId`, `productId`, or revision values into metric labels. Use bounded labels for cache region, operation, and outcome; when investigating a specific key, use access-controlled tracing/logs without logging sensitive payloads.

### Three questions when seeing high `REJECTED_OLDER`

1. **Is this normal concurrency?** A hot key may naturally see a few stale refreshes rejected under parallel execution.
2. **Is the read source stale?** Read replica lag can repeatedly serve lower revisions and cause wasted loads.
3. **Is there an ordering/TTL bug?** A writer might be working from old snapshots, a consumer might use the wrong version, or keys might lack tenant/variant dimensions.

A high rejection rate is not necessarily a CAS bug; it is usually a **signal of heavy contention or unsynchronized read sources**.

## 19. Exercise: updating displayed inventory under concurrent load

A service uses PostgreSQL as the authoritative inventory source, Redis L2, and Caffeine L1 across three instances. Inventory views are display-only; stock reservation must happen at the DB.

```text
DB: stock=10, revision=41
Redis: product:t-A:p-42 -> rev=41
Caffeine A/B/C: may hold rev=41

T1  Admin A submits expectedRevision=41, changes stock=8
T2  Admin B submits expectedRevision=41, changes stock=7
T3  One transaction succeeds and raises revision to 42
T4  Invalidation consumer sets floor=42, deletes rev=41 payload
T5  Slow reader from before T3 tries putting rev=41
T6  Reader from primary loads rev=42, puts into cache
```

Answer:

1. Why can two `UPDATE stock = ...` commands without version conditions cause a lost update?
2. Write a SQL `UPDATE ... WHERE revision = 41` ensuring only one request wins. How should conflicts be returned?
3. Why is `Redis GET revision` then `SET` insufficient? Compare with Lua/WATCH.
4. If the consumer `DEL`eted the payload without maintaining a floor, what bug can T5 cause?
5. With `floor=42`, what outcome should putting rev 41 and putting rev 42 return respectively?
6. If Caffeine B still holds rev 41, does Redis CAS automatically make B serve rev 42?
7. If a lagging replica returns rev 41 when the API needs `minRevision=42`, how should the response be handled?
8. Should a reader call `putIfFresh` and automatically return rev 41 even if the put was rejected? Why or why not?
9. Which interleaving tests and metrics prove correctness without overloading the DB?
10. When monitoring shows CDC queue lag, how do you determine whether the cache can guarantee "every GET after commit returns rev 42"?

**Hints:** The DB must enforce updating from revision 41; the cache uses CAS not to go backward after knowing rev 42. A floor/tombstone is needed to block stale fills when the key is empty. L1 must have its own verification/invalidation; if a consistency token requires rev 42, never return rev 41. **Stock reservation** must still execute authoritatively at the DB, never relying on displayed cache snapshots.

### Implementation checklist

- [ ] Separately identify invariants protected at the **DB** and at the **cache**.
- [ ] Revisions reliably increment at the source across all write paths and match entity/aggregate scope.
- [ ] Expected-version CAS runs atomically and conflicts are handled properly.
- [ ] Cache puts compare candidate vs. current revision via Lua/WATCH or per-key atomic APIs, never separate GET+SET.
- [ ] Floor/tombstone or consistency policies cover deleted/evicted keys.
- [ ] Equal revisions, ABA, DELETE/recreate, schema versions, and derived caches are handled.
- [ ] TTL/invalidation never accidentally permits or extends a stale result.
- [ ] Verified Caffeine L1, Redis L2, and read replicas under multi-instance load.
- [ ] Source/version conflicts are distinguished from network/cache errors.
- [ ] Deliberate race tests, retry bounds, single-flight, and metrics for source QPS, latency, and stale reads are in place.

## Conclusion

**Conditional updates and version comparisons are tools against concurrency overwrites, not a way to extend TTLs or replace an authoritative data source.** At the source, optimistic locking protects business mutations; in the cache, atomic compare-and-set preserves load-result ordering; when keys are deleted, version floors/tombstones stop old copies from resurrecting if your guarantees require it. Redis can compare-and-write atomically via Lua or proper WATCH, and Caffeine can protect individual instances via `compute`; standard Spring Cache annotations do not perform CAS automatically. Always place these mechanisms in the context of **post-commit CDC/invalidation, multi-tier caching, replica lag, TTL, eviction, stampedes, and response freshness requirements**. Only when invariants and boundaries are sharply defined can caching cut load effectively without rolling data back to an old version.
