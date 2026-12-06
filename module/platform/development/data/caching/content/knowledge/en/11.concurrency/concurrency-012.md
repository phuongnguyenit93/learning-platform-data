# Minimizing Lock Scope and Avoiding Cross-Key Locking Deadlocks

## Learning objectives

In the **Concurrency** chapter of the **DATA_CACHING** module, this lesson focuses on two closely related techniques: **shrinking lock scope and hold duration** (*minimize lock scope*) and **avoiding holding multiple data keys in orders that can cause deadlocks** (*cross-key locking*).

After this lesson, you will be able to:

- Distinguish **lock scope** (one key, a key group, an aggregate, the whole cache) from **lock hold duration** (critical-section time).
- Explain why holding a lock while calling a database, Redis, HTTP API, or awaiting a `Future` increases latency, queueing, and lowers throughput.
- Determine when you need **one atomic operation**, when you need **per-key single-flight**, when you need a **multi-key snapshot**, and when invariants must move to the authoritative data source.
- Detect lock cycles across threads; apply **consistent global lock ordering**, `tryLock` with timeouts, or designs eliminating multi-lock acquisition.
- Use `ConcurrentHashMap`, **Caffeine**, **Redis**, and **Spring Cache** without equating single-command thread safety with multi-key transactions or multi-instance consistency.
- Design protections against **stale refills**, invalidation–reload races, expired lock leases, and version/generation/fencing guards.
- Test and measure via lock wait p95/p99, lock hold times, duplicate load counts, source load, staleness, and memory cost.

## 1. Scenario: why can locks turn a cache into a bottleneck?

Suppose a catalog service has two independent keys:

```text
catalog:prod:product:v2:tenant-42:sku-A
catalog:prod:product:v2:tenant-42:sku-B
```

When both miss the cache together, requests A and B can load data from the source in parallel if the database has capacity. Yet an implementation using a shared mutex:

```java
synchronized (cacheMutex) {
    Product product = repository.load(tenantId, sku);
    cache.put(cacheKey, product);
}
```

forces B to wait through A's entire load even though they share no record. If loading A takes 200 ms, B waits roughly 200 ms just to enter the lock, before even starting to load B. When the source slows down, wait times scale with requests across distinct keys.

Conversely, holding **two mutexes** for two related keys in different orders can leave threads waiting on each other forever:

```text
Thread 1: holds lock(A) -> waits for lock(B)
Thread 2: holds lock(B) -> waits for lock(A)
```

**Design goal:** lock only the exact data needing protection and only for the necessary duration; when multiple items must be locked, enforce a consistent protocol across every update path.

## 2. Four guarantee layers not to conflate

| Mechanism | What does it protect? | What does it not guarantee automatically? |
| --- | --- | --- |
| **In-JVM mutex** | Threads sharing that mutex do not enter the critical section concurrently | Other JVMs, database transactions, source versions |
| **Per-cache-key single-flight** | Concurrent same-key misses share one running load | Source not changing mid-load; no stale writes |
| **Cache provider atomic operations** | Single update within provider-supported scope | Consistent snapshots across multiple keys or source systems |
| **Source transaction / version check** | Business invariants per source isolation and protocol | L1/L2 copies automatically cleared or refreshed |

Therefore, saying "we use locks so the cache is always right" **is not enough**. State clearly: which lock, which data it protects, which code paths participate, across how many instances, and which condition validates writing a value.

### 2.1. Scope and duration are two independent variables

- **Narrow scope, long hold:** one hot key can make thousands of same-key requests wait, while other keys proceed.
- **Broad scope, short hold:** one cache-wide mutex may be tolerable for swapping an in-memory pointer.
- **Broad scope, long hold:** the worst bottleneck pattern, especially with I/O inside.
- **Narrow scope, short hold:** usually the ideal target for per-key cache/metadata updates, yet does not solve multi-key invariants alone.

## 3. Identifying the exact critical section

A **critical section** is code where interleaving from another thread can violate a protected invariant. Before adding a mutex, ask:

1. Which condition **must be read and mutated as a single logical step**?
2. Does that state live in **one key**, multiple keys, or the database?
3. Which writers can mutate that same state?
4. Without the lock, what exact interleaving produces wrong results?
5. On error or timeout midway, what state has already been published?

For example, `cache.put(key, value)` on a thread-safe provider already protects the integrity of **one put call**. You do not need a global mutex around all independent puts simply because multiple threads share the cache.

However, the sequence:

```text
if cache[key] is absent:
    loadFromDatabase()
    cache[key] = result
```

does not become atomic just because individual `get`/`put` calls are thread-safe. To avoid duplicate loads, use per-key loaders/single-flight or a suitable coordination mechanism.

### 3.1. Hold locks only for shared-state transitions

A clean division of work:

| Task | Usually need mutex guarding cache metadata? | Reason |
| --- | --- | --- |
| Canonicalizing key from input | No | Can compute outside lock |
| Auth checks / input validation | Usually no | Never lock cache for invalid requests |
| Calling database or HTTP API | Avoid whenever possible | Unpredictable I/O latency |
| JSON serialization or heavy computation | Do outside | Consumes CPU without mutating shared state |
| Swapping verified pointer/version | May need brief atomic step | Contended state transition |
| Updating in-memory index structures | Yes if multiple fields must stay consistent | Hold lock only around structure mutation |
| Running arbitrary callbacks | Avoid | Callbacks may acquire other locks, block, or re-enter |
| Synchronous logging / remote metrics | No | Can prolong lock hold duration |

**Explicit exception:** sometimes loading cannot leave coordination if you must guarantee only one loader runs. Even then, track *ownership of the in-progress task* via a future/in-flight marker rather than **holding a traditional mutex across the entire I/O**.

## 4. Example: moving slow operations outside the mutex

### 4.1. Bottleneck pattern

```java
synchronized (globalCacheLock) {
    var cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    var loaded = repository.find(key); // I/O under global lock
    cache.put(key, loaded);
    return loaded;
}
```

If the repository takes 500 ms, every other miss needing that mutex blocks. Switching `globalCacheLock` to a per-key lock removes cross-key contention, yet still holds **same-key** waiters through the I/O duration.

### 4.2. Use mutex only to elect the leader; waiters await a future

*Single-flight* pseudocode:

```text
lookup(key):
    cached = cache.get(key)
    if cached valid:
        return cached

    lock(registryMutex)
    try:
        if inFlight[key] exists:
            future = inFlight[key]       // follower
            leader = false
        else:
            future = new Future()
            inFlight[key] = future       // leader
            leader = true
    finally:
        unlock(registryMutex)

    if not leader:
        return await(future, deadline)   // does not hold registryMutex

    try:
        cached = cache.get(key)          // recheck after becoming leader
        if cached valid:
            result = cached
        else:
            result = loadFromSource(key) // does not hold registryMutex
            publishToCacheIfCurrent(result)

        complete(future, result)
        return result
    catch error:
        completeExceptionally(future, error)
        raise error
    finally:
        removeInFlightIfSame(key, future)
```

**Key point:** the shared mutex only protects reading/updating **the in-flight task registry**, not the source call itself. Distinct keys can each elect leaders and load in parallel.

Still, this example does not automatically solve data versioning, invalidation, or hanging leaders. You still need timeouts, cleanup, bounds on in-flight keys/waiters, and stale-refill guards.

### 4.3. Waiting on a future still carries cost

Not holding a mutex during `await` helps, yet one hot key can still leave **10,000 requests waiting on the same future**, consuming sockets, stacks/fibers, or heap. Apply:

- Per-request deadlines; cancel/end waiters past limits.
- Caps on active waiters per key or per endpoint.
- Circuit breakers / rate limiting / backpressure for the source.
- Fallback or *stale-while-revalidate* **only if** the domain allows.
- Leader exception handling so futures never stay stuck forever.

Single-flight cuts **duplicate loads**, not the cost of keeping waiting requests open.

## 5. Locking one key or multiple keys: decide by invariant

Suppose the cache stores:

```text
cart:42:items
cart:42:discount
cart:42:total
```

An update path modifies `items` and `total` together. If each key has its own mutex, a reader could see old `items` with new `total`. Acquiring both locks requires **lock ordering** to prevent deadlocks.

First, however, re-evaluate **data boundaries**:

- If all three fields are always read and updated as an aggregate, caching a single `CartSnapshot` with `version` under **one key** is usually much simpler.
- If parts must stay separate due to size or read patterns, use a shared `snapshotId` and publish an active pointer once all fragments are ready.
- If final totals require a source transaction, **let the database/payment system enforce invariants** rather than relying on local mutexes.
- If bounded inconsistency is acceptable, invalidate by group with appropriate TTLs and staleness metrics.

**Never start by acquiring three mutexes concurrently** before checking whether key design makes multi-locking unnecessary.

## 6. Cross-key deadlocks: conditions and timeline

A classic deadlock involves conditions such as: non-shareable resources, holding a lock while waiting for another, no safe automatic preemption, and a **wait cycle**.

Example:

```text
Thread A                              Thread B
--------                              --------
lock(user:42)                         lock(cart:42)
reads/prepares update                 reads/prepares update
lock(cart:42)      <-- waits          lock(user:42)      <-- waits

A holds user:42, needs cart:42
B holds cart:42, needs user:42
=> Cycle A -> B -> A
```

### 6.1. Deadlocks do not come only from two explicit lock statements

- A cache callback may acquire another lock.
- Service B may call back into service A and acquire locks in reverse order.
- One thread holds a JVM lock then opens a DB transaction; another holds a DB row lock then calls code needing the JVM lock.
- A flush/refresh job takes a group lock then entry locks; an update API takes an entry lock then needs the group lock.
- An expired distributed lock with a still-running old worker causes contention and regressive writes, even without a classic deadlock.

To find deadlocks, inspect **the lock-ordering graph across all interacting code paths**, not one method in isolation.

## 7. Method 1: establish a global lock ordering

When holding multiple locks concurrently in one process is unavoidable, a fundamental rule is:

1. Convert every resource to be locked into a **stable, canonical identifier**.
2. **Deduplicate keys.**
3. Sort them by a **single shared total order**, e.g., lexicographical order on canonical keys.
4. Acquire locks strictly from smallest to largest.
5. Keep the critical section extremely short.
6. Release locks in **reverse order**, including on exception paths.

Example:

```text
Resource IDs to protect: cart:42, user:42
Canonical order:         cart:42 < user:42

Every thread calls lock(cart:42) then lock(user:42).
No thread may ever use the reverse order.
```

For resources belonging to **the same ordering system** when no unexpected extra resources appear after locking starts, this rule eliminates one source of wait cycles.

**Crucial requirement:** every code path must obey the same order; if one path locks in reverse, deadlocks can still happen. Cache lock ordering also **does not order database row locks**, because the database manages its own locking independently.

### 7.1. Why deduplicate keys?

Suppose the key list is:

```text
[product:A, cart:42, product:A]
```

If locks are non-reentrant, acquiring `product:A` twice deadlocks the thread against itself. Even with `ReentrantLock`, duplicate acquisitions raise hold counts and complicate unlocking. Always **deduplicate before locking**.

### 7.2. Scope keys properly

If tenants A and B both have `cart:42`, locking on bare `cart:42` forces unrelated tenants to wait on each other. Distinguish app/environment/domain/tenant/resource whenever they affect data identity:

```text
orders:prod:cart:v1:tenant-A:cart-42
orders:prod:cart:v1:tenant-B:cart-42
```

Never put unbounded raw user input or secret tokens into lock keys. Cache keys and lock identities should come from **the same controlled canonicalization function**.

## 8. Method 2: striped locking to bound mutex counts

A registry holding "one mutex per key ever seen" grows memory endlessly. **Striped locking** pre-allocates a fixed array of mutexes and maps each key to a stripe via hashing.

```text
stripeIndex = floorMod(hash(canonicalKey), stripeCount)
```

Advantages:

- Bounds lock objects, avoiding memory growth proportional to key cardinality.
- Easy to sort **by stripe index** when multiple stripes are needed.
- Avoids having to delete locks while waiters might hold references.

Trade-off: distinct keys can hash to the same stripe and **block each other unnecessarily**. That is *false contention*, not true per-key locking.

### 8.1. Java illustration of stable stripe lock ordering

```java
import java.util.Collection;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

public final class OrderedStripedLocks {
    private final ReentrantLock[] stripes;

    public OrderedStripedLocks(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be > 0");
        }
        stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    private int indexFor(String key) {
        return Math.floorMod(key.hashCode(), stripes.length);
    }

    public <T> T withLocks(
            Collection<String> canonicalKeys,
            Supplier<T> shortCriticalSection) {

        int[] ids = canonicalKeys.stream()
                .mapToInt(this::indexFor)
                .distinct()
                .sorted()
                .toArray();

        int acquired = 0;
        try {
            for (int id : ids) {
                stripes[id].lock();
                acquired++;
            }
            return shortCriticalSection.get();
        } finally {
            for (int i = acquired - 1; i >= 0; i--) {
                stripes[ids[i]].unlock();
            }
        }
    }
}
```

How it works:

- `distinct()` removes duplicate stripes when multiple keys hash to the same lock.
- `sorted()` ensures all threads acquire locks in **the same index order**.
- `finally` unlocks acquired locks in reverse order, even if the callback throws.
- `shortCriticalSection` should execute **very brief in-memory work**, never calling databases/APIs or awaiting futures.
- All paths acquiring multiple stripes must follow this ordering, never manually taking one stripe and then calling `withLocks` needing a smaller stripe.

**This is illustrative code**, not a multi-JVM transaction. Distinct keys can collide on stripes, and callbacks can still break rules if they acquire external mutexes. Production code also needs timeout policies, contention monitoring, and verification that the locked invariant is truly protected.

### 8.2. Why not delete a lock from the map immediately on unlock?

A common race in `Map<Key, Lock>`:

```text
T1 Thread A still holds lock L1 for key K
T2 Registry removes K -> L1 too early
T3 Thread B creates new lock L2 for the same K
T4 A and B both think they hold exclusive locks on K
```

Even right after A unlocks, waiters may still hold references to L1. If B creates L2, locking splits in two. Dynamic lock cleanup requires proper lifetime/reference counting; built-in single-flight or fixed stripes are usually simpler.

## 9. Method 3: timeouts, retries, and avoiding unnecessary locks

When you cannot guarantee global lock ordering across all paths or workloads are complex, use `tryLock` with a timeout:

```java
if (lock.tryLock(timeout, TimeUnit.MILLISECONDS)) {
    try {
        // Very brief in-memory state update.
    } finally {
        lock.unlock();
    }
} else {
    // Return busy status, retry with backoff, or handle fallback.
}
```

Keep clear distinctions:

- **Timeouts do not prove deadlock freedom.** They stop threads from hanging forever if code releases already-held locks and handles failure.
- With multiple locks, if acquiring the second fails, you must **release the first**; never hold lock A while retrying lock B endlessly.
- Retrying identical lock sequences without jitter/backoff can cause **livelock**: threads repeatedly collide and back off together.
- Some `tryLock` variants return false; interrupts can throw `InterruptedException`. Propagate/restore interrupt state per app contract.
- Enforce an overall request deadline rather than stacking unbounded per-mutex timeouts.

### 9.1. Two phases: prepare outside the lock, publish inside the lock

When updating a complex cache structure:

```text
Phase 1 (outside mutex)
    read source data
    validate format
    compute snapshot
    serialize value

Phase 2 (short critical section)
    verify precondition/version still holds
    swap pointer or write value atomically
    update corresponding metadata
```

**TOCTOU trap** (*time of check to time of use*): data can change between the two phases. Always recheck **preconditions/versions at publish time** instead of trusting checks made before calling the source.

## 10. Locks and single-flight on cache loads: never hold a mutex waiting on I/O

For cache-aside, the goal is usually coalescing same-key misses, not locking every cache read.

A clean flow:

```mermaid
flowchart TD
    A[Lookup cache] --> B{Valid hit?}
    B -->|Yes| C[Return result]
    B -->|No| D[Register or find per-key in-flight]
    D --> E{Leader exists?}
    E -->|Yes| F[Wait on future with deadline, without holding registry lock]
    E -->|No| G[Become leader]
    G --> H[Recheck cache]
    H --> I{Value present?}
    I -->|Yes| J[Complete future with value]
    I -->|No| K[Read source outside mutex]
    K --> L[Write cache if version/generation valid]
    L --> J
    F --> M[Receive result or handle timeout]
    J --> N[Safely clean up in-flight entry]
```

### 10.1. Double-check after becoming leader

When A observes a miss, another loader may have just finished right before A registered as leader. A should recheck the cache before querying the source to avoid redundant DB I/O.

### 10.2. Never treat an in-flight future as a permanent data lock

Once the leader completes or fails, `inFlight[key]` must be cleaned up matching **the exact registered future object**, avoiding an old leader deleting a newer leader's mapping. With `ConcurrentHashMap`, `remove(key, future)` performs conditional removal.

If the future fails, waiters must receive the error or fallback rather than waiting forever. If the loader returns `NOT_FOUND`, cache a negative marker only if business rules allow; never store exceptions as `FOUND` data.

### 10.3. Single-flight also has scope limits

- Within one cache object/JVM, same-key requests can share a loader.
- Across multiple instances, each instance can still spawn a load for the same key.
- Shared Redis L2 cuts misses hitting the source, yet does not provide **distributed single-flight** by default if clients check Redis before any writer populates it.
- Distributed locks/leases add network latency and failure modes, and require fencing for expired owners.

The goal is **sufficient coordination** relative to source cost and SLAs, not guaranteeing zero concurrent loaders under every condition.

## 11. Caffeine and Spring Cache: leveraging built-in atomic scopes

### 11.1. Caffeine `Cache.get(key, loader)`

Caffeine provides `get(key, mappingFunction)` to compute a missing key's value with atomic semantics within the cache object:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
                .build();

ProductSnapshot value = cache.get(
        canonicalCacheKey,
        key -> repository.loadConsistentSnapshot(key));
```

This usually avoids maintaining a manual per-key mutex map for simple loads. However:

- A slow mapping function makes same-key requests wait; never recursively load into **the same cache** inside the callback.
- Other cache objects or other JVMs **do not** participate in this coordination.
- If the mapping function returns `null`, Caffeine does not cache null; negative caching needs a non-null value/marker.
- Later cache hits do not prove source versions remain fresh.
- Synchronized loading does not protect against races with invalidation or independent writers.

### 11.2. Spring Cache `sync = true`

```java
@Cacheable(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductSnapshot find(String tenantId, String sku) {
    return repository.loadConsistentSnapshot(tenantId, sku);
}
```

`sync = true` asks the provider to coordinate concurrent loads for the same entry if supported. **Never treat it as a cluster-wide mutex** or multi-key transaction guarantee. Verify behavior in your real `CacheManager` (Caffeine/Redis or another provider), Spring version, and proxy call paths.

This option also restricts annotation combinations (e.g., cache count, `unless`), so it cannot replace an aggregate handler spanning multiple keys.

### 11.3. Spring `@CacheEvict` does not automatically "take the same lock"

```java
@CacheEvict(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku"
)
public void evict(String tenantId, String sku) {}
```

This annotation performs cache deletion. It **does not guarantee** that loaders and invalidation share a common critical section, or that eviction runs post-commit across every update path.

With proxy-based interception, self-invocation (`this.find(...)`) can bypass caching; inspect call paths carefully during design.

## 12. Avoiding cross-key locks via aggregate snapshots

When a response needs multiple parts from the same version, **changing the data structure** is often easier than locking multiple keys.

Shopping cart example:

```text
Instead of:
cart:42:items    -> S10
cart:42:discount -> S10
cart:42:total    -> S10

Use:
cart:42:snapshot -> {version:10, items:[...], discount:..., total:...}
```

A single `put` of the whole value under one key stops readers from seeing **half of a cache update**. Still, the aggregate value **must come from a consistent source snapshot**; assembling three uncoordinated reads and caching them as one JSON does not make the data consistent.

If the aggregate is too large, use immutable fragments tagged with `snapshotId` and an **active pointer**:

```text
cart:{tenant-42:cart-42}:items:s11
cart:{tenant-42:cart-42}:discount:s11
cart:{tenant-42:cart-42}:total:s11
cart:{tenant-42:cart-42}:active -> 11
```

Publishers write all `s11` fragments first, then **conditionally publish the new pointer by version**. Readers pick one snapshot and assemble only fragments **with the matching `snapshotId`**. If any fragment was evicted, the reader retries or reloads from the source instead of patching in a fragment from another snapshot.

This reduces multi-lock acquisition on read paths, at the cost of managing versions, monotonic pointers, fragment TTLs, and snapshot memory.

## 13. Redis: atomic operations do not equal a system-wide mutex

Redis offers atomic commands within supported boundaries, e.g.:

- `SET key value`: writes one value atomically.
- `HSET`: updates a hash per command semantics within one key.
- `MGET`: reads multiple keys in one command under compatible topology/keys.
- `MULTI/EXEC` or Lua: coordinates multiple operations within Redis and Redis Cluster limits.

**Never assume** one Redis command locks the whole distributed system or combines a database and Redis into one transaction.

### 13.1. Redis Cluster: multi-key operations must consider hash slots

Redis Cluster supports multi-key operations only when keys share **the same hash slot**. Example hash tag:

```text
cache:{tenant-42:cart-42}:items
cache:{tenant-42:cart-42}:discount
cache:{tenant-42:cart-42}:total
```

The `{...}` portion routes keys to the same slot. However:

- Putting all app keys under **one global hash tag** creates a hot slot, defeating sharding.
- Even in the same slot, atomic cache operations do not put source reads/writes in the same transaction.
- Keys spanning multiple slots cannot be guarded by a normal multi-key Lua script; change aggregate boundaries, choose another protocol, or accept policy-bounded eventual consistency.

### 13.2. Why two GETs can still observe two generations

```text
GET cache:{cart-42}:items
GET cache:{cart-42}:total
```

If a writer updates both keys between the two `GET`s, the reader gets old `items` and new `total`. Even if the writer used a Redis transaction across same-slot keys, **two separate `GET`s can land on opposite sides of the transaction**. Design the read path too (a single snapshot value, versioned fragments, or an appropriate atomic read command), not just the write path.

## 14. Redis distributed leases do not replace version checks

Multi-pod systems sometimes use Redis to issue **per-key leases**:

```text
SET lock:product:tenant-42:SKU-123 <owner-token> NX PX 5000
```

Success only proves a lease was created at that instant. Five seconds later, the lease can expire even if the old worker has not finished.

Example:

```text
T1 A acquires lease, reads Product v41, stalls long
T2 Lease expires; B acquires new lease
T3 B reads v42 and writes cache v42
T4 A wakes up, tries writing cache v41
```

**Relying on the lease alone**, A can overwrite v42 with v41. You need:

- Distinct `owner-token`s to **release the right lease** without deleting B's lock.
- Increasing `fencing token` / `sourceVersion` per aggregate verified **at the write site**, blocking older writers from publishing lower versions.
- Or generation/snapshots when cache entries are deleted so readers ignore late-arriving fills.

### 14.1. Lua comparing token on lease release

```lua
-- KEYS[1]: lock name
-- ARGV[1]: token of owner requesting unlock
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

This executes an atomic compare-and-delete on the Redis key within supported scope. It **stops deleting another owner's lock**, yet does not stop the old owner from doing I/O past lease expiry. Never conflate an **owner-identity token** with an ordered **fencing sequence**.

### 14.2. Lua comparing version when publishing a cache value

Illustrative code using a hash storing `sourceVersion` and payload:

```lua
-- KEYS[1]: cache hash for one aggregate
-- ARGV[1]: monotonically increasing sourceVersion as integer
-- ARGV[2]: serialized payload
-- ARGV[3]: TTL in ms > 0

local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not incoming or not ttl or ttl <= 0 then
    return redis.error_reply("invalid arguments")
end

local old = redis.call("HGET", KEYS[1], "sourceVersion")
if old and tonumber(old) > incoming then
    return 0 -- Reject regressive write when cache holds a newer version
end

redis.call("HSET", KEYS[1],
    "sourceVersion", ARGV[1],
    "payload", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttl)
return 1
```

When all writers use **the same script on one Redis key**, check and write are atomic within Redis's supported scope. **Key limitation:** if the entry is deleted or evicted, `old sourceVersion` vanishes too. An old request can still write v41 into an empty key even though the source is already at v42.

Hence this script **cannot fully replace** durable generation/tombstone/fencing state or source verification across deletions/evictions. If version numbers exceed safe exact integer precision for Lua numbers, use a suitable comparison representation rather than assuming all version IDs work with `tonumber`. Data from independent sources also lacks a shared version order.

### 14.3. Avoid locking multiple distributed keys simultaneously

One worker acquiring Redis leases for A then B while another acquires B then A still creates **wait cycles**; leases only bound wait times while adding the risk of expired owners continuing work.

Prefer:

- Grouping keys needing joint consistency into one **aggregate** or shared partition where feasible.
- Using source-side versioning / conditional commits instead of multiple distributed locks.
- If multiple leases are unavoidable, acquiring in canonical order under a shared deadline and releasing each with token verification.
- Never opening a source transaction and waiting on multiple leases; avoid cycles between DB row locks and Redis locks.
- Adding telemetry, backoff retries, and policies for Redis unavailability.

**Distributed locks are coordination aids**, not absolute consistency guarantees across clock skew, failover, partitions, or lease expiry.

## 15. Protocol to prevent cache regressions after dropping locks

Moving I/O outside locks reduces contention, so you must guard against **stale results finishing after newer results**:

```text
T1 Loader A registers to load key K from source v41
T2 Source commits v42
T3 Consumer invalidates key K
T4 Loader B loads v42, publishes new copy
T5 Loader A finishes slowly, tries publishing v41
```

One approach stores **generation** metadata per key or group:

```text
T1 A reads generation=7; will write only key K:g7
T2 Source commits and invalidation advances generation to 8
T3 B reads generation=8 and writes K:g8
T4 A may write K:g7, yet g8 readers ignore that entry
```

Requirements:

- Readers **must observe the new generation** within SLA; L1 caching generation numbers too long keeps readers on g7.
- Generations must never be arbitrarily reset to collide with old keys.
- Old-generation keys must have TTLs/cleanup so they do not exhaust RAM.
- Source/search indexes must actually be updated; a new generation reading a lagging index still loads stale data.
- Duplicate events must not needlessly advance generations; process idempotently by `eventId/group`.

**If the business demands strong consistency**, never rely solely on caches and generations: enforce critical read/write conditions at the authoritative source.

## 16. Common design mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Global mutex wrapping all DB calls | Misses on unrelated keys serialize | Per-key single-flight, shrink critical section |
| Unbounded lock map never cleaned | Memory grows with keys ever seen | Provider loaders, fixed stripes, or controlled lifecycles |
| Deleting lock registry immediately on unlock | Can create two locks for one key | Future compare-remove / stripes / proper refcounting |
| Holding lock A then invoking callback taking B | Deadlock if another path holds B then takes A | Global ordering; avoid arbitrary callbacks under locks |
| Acquiring locks in request-input order | Inputs A,B and B,A form a cycle | Canonicalize, deduplicate, sort before locking |
| Holding one lock while endlessly retrying another | Deadlock/livelock and rising latency | Total deadline, release all held locks, backoff |
| Moving I/O outside locks without checking version | Old loaders overwrite newer copies | Conditional publish, generation/fencing |
| Using local locks to protect multiple pods | Cross-node duplicate loads/races persist | Shared coordination if needed, or accept bounded duplicates |
| Treating Redis lease as permanent lock | Old owner keeps writing past lease expiry | Token unlocks, fencing/`sourceVersion` |
| Storing Redis hash version inside TTL entry | Eviction erases latest version record | Durable metadata/generation or source verification |
| Grouping multiple tenants under one mutex | False contention or scope leak | Canonical lock keys matching exact scope |
| Locking two cache keys to ensure a DB transaction | Wrong consistency boundary | Source transactions, aggregate snapshots |
| Waiters waiting forever on a leader | Socket/heap exhaustion, hanging requests | Timeouts, quotas, backpressure |
| Misusing `@Cacheable(sync=true)` as cluster lock | False assumptions | Verify provider and multi-instance scope |

## 17. Measuring lock wait cost vs. source load savings

The **operational goal** is preserving performance **while controlling correctness, freshness, and capacity**.

| Metric | What to learn |
| --- | --- |
| `cache_loads_started` by domain | How many source loads actually started? |
| `duplicate_loads_per_key` | Is the same key loading redundantly in one miss window? |
| `single_flight_waiters` | How many requests are coalesced and waiting? |
| `lock_wait_ms` p50/p95/p99 | How long do requests spend just acquiring locks? |
| `lock_hold_ms` p50/p95/p99 | How long are critical sections; is I/O inside them? |
| `lock_timeout_total` | Are requests rejected/timing out from contention? |
| `striped_lock_collision` | How many unrelated keys collide on stripes? |
| `cache_hit_ratio` / `eviction` | Do misses come from TTL, eviction, or invalidation? |
| `origin_qps` and pool saturation | Did source load drop or just move bottlenecks? |
| `request_latency_ms` p95/p99 | Did lock optimization actually improve UX? |
| `stale_refill_total` / version regressions | Did moving I/O outside locks introduce stale writes? |
| `inflight_registry_size` / heap bytes | Are futures/locks leaking or using too much memory? |
| `l1_l2_invalidation_lag` | Are multiple instances still reading stale keys? |

Never use raw `cacheKey` or `userId` as time-series labels due to cardinality explosion. Use sampled logs/traces with sanitized keys, while aggregating metrics by application, environment, domain, and status.

### 17.1. Simple load calculation model

Suppose 50 distinct keys miss together, each source load taking 40 ms on average:

```text
A. Global lock wrapping DB load:
   ideal sequential completion time for 50 loads ≈ 50 × 40 ms = 2,000 ms

B. Per-key lock, source supports 50 concurrent loads:
   ideal completion time can stay near ≈ 40 ms
```

This is an **idealized assumption**, not a benchmark. The database may have only 10 connections, network bandwidth is finite, and CPU/heap can bottleneck. When optimizing, cap source concurrency and measure p95/p99 instead of spawning unlimited threads.

### 17.2. Three workloads to test

1. **One extremely hot key:** burst hitting one key right as TTL expires; inspect duplicate loads and waiters.
2. **Many independent keys:** requests across distinct keys; inspect global/stripe contention.
3. **Concurrent updates:** slow loaders, invalidation, DELETE/RESTORE, read-after-write; inspect stale refills and versions.

Run with both cold and warm caches, keeping RAM, TTL, source limits, and request mix equivalent before comparing.

## 18. Concurrency and failure test matrix

| Scenario | Pass criterion |
| --- | --- |
| Two requests miss same key in one JVM | Per-key loaders coalesce per expected protocol |
| Two requests miss independent keys | Do not queue behind an unnecessary global lock |
| 100 distinct keys collide on same hash stripe | No data corruption; false contention measured for tuning |
| Lock list contains duplicate keys | No self-deadlock from locking non-reentrant lock twice |
| Two threads request locks A,B and B,A | Both acquire in canonical order; no wait cycle |
| Exception mid-critical-section | All acquired locks release via `finally` |
| `tryLock` times out on second lock | First lock released; no infinite retries |
| Loader times out / throws | Future completes with error, registry cleans up, waiters don't hang |
| Leader cancelled while waiters remain | Explicit cancellation policy, no stuck state |
| Cache evicted mid-load | No corrupt stale data; bounded reload |
| Invalidation after DB commit before `cache.put` | Old result cannot be used by new-generation readers |
| Redis lease expires while old owner still runs | Old owner cannot delete new lease or regress data |
| Redis Cluster keys in different hash slots | Do not assume multi-key Lua/MULTI is atomic |
| L1 Caffeine across multiple pods | Local lock bounds recognized; not mistaken for cluster lock |
| Spring `@Cacheable(sync=true)` | Verified provider actually coalesces loaders within promised scope |
| DB turns very slow | Timeouts/backpressure shed load rather than hanging forever |
| Non-existent key, repeated requests | Negative marker with TTL if valid; timeouts never cached as `NOT_FOUND` |

### 18.1. Deterministic schedule testing

To verify races reliably, insert latches/barriers into tests:

```text
1. Loader A starts reading source version 41.
2. Pause A right before cache.put.
3. Transaction B updates source to 42 and sends invalidation.
4. Loader B loads version 42 and writes cache.
5. Resume A.
6. Verify cache/read path never regresses to version 41.
```

This test is especially vital when **moving I/O out of mutexes**. Shorter lock hold times must never trade correctness away for regressive writes previously masked by a global lock.

## 19. Case study exercise

A shopping cart service maintains three keys in Redis plus Caffeine L1 copies on each pod:

```text
cart:42:items
cart:42:discount
cart:42:total
```

There are 4 pods, 20 threads each. Cart updates modify items and total; reads must return a valid combined state. The current update path uses `Map<String, ReentrantLock>` yet acquires locks in **the order keys appear in the request**. One flow passes `items,total`, another passes `total,items`; both also call the database before releasing locks.

**Questions:**

1. Why can these two requests deadlock? Sketch the wait-for relation.
2. What problem occurs when holding mutexes across a 500 ms database call?
3. Define a **canonical lock order** rule eliminating cycles across two resources.
4. Why deduplicate lock identities before acquiring locks?
5. With 64 stripes, how do two distinct keys landing on the same stripe interact? Does that turn them into one true aggregate?
6. To avoid holding multiple locks, what cache structure fits when `items`/`discount`/`total` are always read together?
7. Moving data loading outside the mutex, why must versions be checked again when publishing?
8. Does a local lock in pod A protect cache updates in pod B?
9. Why can an expired Redis lease leave two workers continuing work, and what stops regressive writes?
10. If a Redis version-checking script reads the version **only from inside the cache entry**, what risk appears when that entry is evicted?
11. Does Spring `@Cacheable(sync = true)` create an atomic transaction across the three keys and database?
12. Pick at least five metrics confirming the new solution cuts contention without corrupting data.

**Reference hints:**

- A holds `items` and waits for `total`, B holds `total` and waits for `items`; cycle A → B → A.
- Long I/O under locks blocks waiters for involved keys, raising lock wait and p95/p99.
- Sort canonical keys in identical order across **all code paths**, then release in reverse order.
- Deduplication avoids locking a non-reentrant lock twice and avoids unlock-count bugs.
- Two keys colliding on a stripe **wait on each other needlessly**, yet remain separate logical items; striping is merely a coordination detail.
- Use **one `CartSnapshot`/version** under a single key if the source produces consistent snapshots; or versioned fragments + active pointer if splitting is required.
- Version 41 loader can finish after version 42 loader; you need conditional publish, `sourceVersion`, generation, or fencing.
- No; a JVM mutex protects only threads using it within one pod.
- Leases have TTLs; old workers can pause long and resume after a new worker acquired a lease. You need owner tokens for unlock and **fencing/conditional writes** to reject stale results.
- Eviction erases the compared version, letting stale requests write into an empty key; you need durable generation/tombstone/metadata or source verification.
- No; annotations support caching/loading within provider scope without merging Redis and the DB into one transaction.
- Measure `lock_wait_ms`, `lock_hold_ms`, duplicate loads, in-flight waiters, origin QPS, request p99, stale refills, snapshot mismatches, registry size, and evictions.

## Key takeaways

**Minimizing lock scope** means holding mutexes strictly for the exact state needing protection and for the shortest possible duration; never hold shared locks across I/O waits when **task registration**, **data loading**, and **conditional publishing** can be separated. When locking multiple keys is required, enforce a **global lock ordering**, deduplicate locks, and release safely; `tryLock` with deadlines prevents infinite waits without replacing sound design. When keys form a joint invariant, an aggregate snapshot or `snapshotId`-tagged fragments are usually safer than cross-locking multiple caches. Caffeine, Redis, and Spring Cache provide atomic operations and loader synchronization within their own scopes; they **do not automatically create multi-instance, multi-key, multi-source transactions**. Every lock optimization must pair with versioning/fencing, invalidation, TTL, memory management, and stale-refill testing. Success must show simultaneously in **contention, duplicate loads, p95/p99, source load, and data correctness**.
