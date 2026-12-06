# Per-Key Locking and Global Cache Locking

## Learning objectives

In the **Concurrency** chapter of the **DATA_CACHING** module, this lesson covers two synchronization levels when multiple requests access a cache: **per-key locking** and **global cache locking**. After this lesson, you will be able to:

- Explain why multiple requests experience cache misses together, load data from the source concurrently, and trigger a **cache stampede**.
- Distinguish locking per cache key, locking by group/stripe, locking the entire cache, and distributed locking.
- Design a read path using **double-check after acquiring the lock** to reduce duplicate source queries, while understanding the limits of this strategy.
- Analyze lock wait costs, contention, deadlock, starvation, timeouts, and the risk of creating too many lock objects.
- Apply synchronization capabilities in **Caffeine**, Spring Cache `@Cacheable(sync = true)`, and time-bounded locking operations in **Redis** within the right scope.
- Recognize when locks are **insufficient** to protect correctness under invalidation, concurrent updates, or multi-instance cache writes.
- Measure effectiveness via cache hit/miss, duplicate source loads, lock wait times, p95/p99, source load, and capacity.

## 1. Concurrency issue on cache miss

Suppose an API returns product information for `SKU-123`. The key is not yet in the cache and 500 requests arrive within 20 milliseconds. If the cache-aside code only does:

```text
value = cache.get(key)
if value == null:
    value = database.load(key)
    cache.put(key, value)
return value
```

then multiple threads can observe **MISS** before the first request manages to write the value back.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant Cache
    participant DB as Database
    A->>Cache: GET SKU-123
    B->>Cache: GET SKU-123
    C->>Cache: GET SKU-123
    Cache-->>A: MISS
    Cache-->>B: MISS
    Cache-->>C: MISS
    A->>DB: load SKU-123
    B->>DB: load SKU-123
    C->>DB: load SKU-123
    DB-->>A: Product
    DB-->>B: Product
    DB-->>C: Product
    A->>Cache: PUT Product
    B->>Cache: PUT Product
    C->>Cache: PUT Product
```

This causes **duplicate loads** and can trigger a **cache stampede**: CPU, connection pools, database, and network are all forced to process the same request multiple times. As the source slows down, waiting request durations rise further, creating a negative feedback loop.

One technique is to have **one request take responsibility for loading the value** while remaining requests for the same key wait for / reuse the result. This is commonly called **single-flight** or **request coalescing**.

**Locking is not an end in itself.** The goal is to reduce duplicate load pressure, maintain correctness, and avoid forcing independent keys into useless queues.

## 2. Four concepts to distinguish

| Concept | What it controls | What it does not automatically guarantee |
| --- | --- | --- |
| **Lock / mutex** | Who may enter a critical section at a given time | That the loaded value is the latest from the source |
| **Single-flight** | Multiple requests for the same key share one running load task | That the record was not updated during loading |
| **Cache entry atomicity** | A single value is read/written intact per provider guarantees | A consistent snapshot across multiple cache keys |
| **Invalidation/fencing** | Stale entries or stale tasks are no longer allowed to publish results | That all data sources share a common transaction |

For example, a `ConcurrentHashMap` makes operations on the map thread-safe, yet the instruction sequence **GET → null check → DB call → PUT** can still execute concurrently across multiple threads. Thread safety of **individual methods** differs from atomicity of the **entire workflow**.

Additionally, you must clarify **what operation is being locked**:

- Loading the cache on miss.
- Refreshing the cache after a soft TTL.
- Writing the cache after a source change.
- Invalidation and reload.
- Updating a group of keys that must remain consistent.

A lock that works well for *load coalescing* does not necessarily guarantee *write ordering* or *data consistency*.

## 3. Per-key locking

Per-key locking allows **one load operation per key** at a given time, while different keys still process in parallel.

Example with an empty cache:

```text
Requests A1, A2, A3 -> lock(key=A) -> one load for A
Requests B1, B2     -> lock(key=B) -> one load for B
Request C1          -> lock(key=C) -> one load for C

A, B, and C can be loaded concurrently.
```

### 3.1. Double-check flow

A read path with per-key locking typically works as follows:

```mermaid
flowchart TD
    A[GET from cache] --> B{Valid HIT?}
    B -->|Yes| C[Return value]
    B -->|No| D[Acquire lock for key]
    D --> E[GET cache again]
    E --> F{Valid value already present?}
    F -->|Yes| G[Release lock]
    G --> C
    F -->|No| H[Read source]
    H --> I{Source read succeeded?}
    I -->|No| J[Release lock, report error/fallback]
    I -->|Yes| K[Write cache per version/TTL policy]
    K --> L[Release lock]
    L --> M[Return result]
```

**Rechecking the cache after acquiring the lock is mandatory** in this model. When request B waits for A to load the same key, B cannot simply trust its MISS result from before waiting; A may have written the value in the meantime.

This should be called *double-check cache lookup*, not to be confused with *double-checked locking* variants used for singleton initialization in the Java Memory Model.

### 3.2. Lock identifier must match the unit of data

If the result depends on tenant, locale, version, or permissions:

```text
catalog:prod:product-detail:v3:tenant-42:SKU-123:vi
catalog:prod:product-detail:v3:tenant-99:SKU-123:vi
```

then the key used for the lock must **distinguish the same dimensions that make cache results differ**. A lock based solely on `SKU-123` could accidentally make two tenants wait on each other.

Conversely, if two requests use **two different lock keys** yet write to **the same cache key**, you no longer guarantee a single load per entry. Derive both cache key and lock key from **the same logical identifier builder**.

With Redis, do not embed access tokens, emails, or sensitive data directly into lock names. Key rules must also avoid delimiter collisions and overly long keys.

### 3.3. Advantages

- Reduces duplicate requests to the database for the **same hot key**.
- Independent keys can still be loaded in parallel, utilizing workers/connection pools.
- Wait time is concentrated mainly on contended keys.
- Suitable for caches with many keys where only some keys suffer stampedes.

### 3.4. Costs and limitations

- Requires maintaining a lock registry, in-flight futures, or relying on the provider's built-in synchronization.
- A single hot key can still accumulate **hundreds of waiting requests**; single-flight does not by itself limit waiting requests or queue size.
- If the leader takes a long time loading, all waiters for that key slow down together.
- Load failures, timeouts, and request cancellations must be handled so the lock is not held indefinitely.
- With multiple JVMs/pods, a lock in one JVM **does not block** requests loading the same key in other JVMs.

**Finer granularity does not mean infinite parallelism.** The database still has connection pool, CPU, QPS, and I/O limits; you need independent source-access limiters.

## 4. Global cache locking

Global locking uses **one shared mutex** for all cache keys within a chosen scope:

```text
Request A -> global lock -> load A
Request B -> waits on global lock even though B != A
Request C -> waits on global lock even though C != A
```

Independent requests are serialized if they must all enter the critical section. This approach may be easy to write, but is usually too broad when you only want to prevent duplicate loads for the same key.

### 4.1. Why can it make latency spike sharply?

Suppose 30 distinct keys miss the cache together, each source load takes 40 ms, ignoring overhead:

- **Global lock wrapping the entire load:** 30 loads must run sequentially; the last request may wait roughly `30 × 40 = 1,200 ms`.
- **Per-key lock:** logically, the 30 keys can be loaded in parallel. If the source has sufficient capacity, request latency can stay close to a single load's latency rather than the sum of 30 loads.

This is an **illustrative model**, not a benchmark result: connection pool or database limits can still make per-key tasks wait. The crucial point is that a global lock introduces a serialization point **even when the source can handle parallel work**.

### 4.2. When a global lock might make sense

- Updating a very small cache structure where **the entire structure is a single invariant** and the operation is extremely fast.
- Swapping an immutable configuration snapshot for the whole cache object in **one brief operation**, rather than locking across database calls.
- A rare maintenance operation with a clear protection scope where other requests cannot observe an intermediate state.

**Do not hold a global lock across slow network/database calls** just to handle a missing key. If coarse synchronization is unavoidable, minimize critical-section duration, separate the read path, and define timeouts, operations, and scalability limits.

### 4.3. A global lock does not necessarily lock the whole system

A `synchronized(globalMutex)` in Java only locks **threads using that exact mutex within the same JVM**. With four pods, each pod has its own global lock; the system can still have four concurrent requests loading the same key.

Synchronizing across pods requires a distributed solution, yet a **cluster-wide cache lock** creates an even bigger bottleneck and adds network/failure modes. Never assume it is a "safer" version of a global mutex.

## 5. Comparing the two options

| Criterion | Per-key lock | Global cache lock |
| --- | --- | --- |
| Exclusion scope | One logical cache key | Entire cache object / configuration scope |
| Independent loading of A and B | Can run in parallel | Serialized if both go through the lock |
| Prevents duplicate load of A | Yes, within the lock scope | Yes, within the lock scope |
| Bottleneck risk | Per hot key | All keys contend together |
| Lock management | Potentially many locks/futures | Usually one lock |
| Metadata overhead | Higher if maintaining a per-key registry | Low |
| Impact when leader loads slowly | Waiters for that key | All requests needing the lock |
| Multi-instance complexity | Requires coordination if cross-node is needed | Local global lock still protects only one node |
| Best suited for | Loading on cache miss, refreshing hot keys | Brief critical sections on a shared structure |
| Does not solve alone | Source changing mid-load, stale refill | Same, plus higher contention risk |

Neither option **inherently guarantees a correct and fresh cache**. Locks control concurrent access to a code region; correctness requires versioning contracts, invalidation, and an authoritative source.

## 6. Java code illustrating a global lock

A simple example:

```java
import com.github.benmanes.caffeine.cache.Cache;

public final class GlobalLockLookup {
    private final Object globalMutex = new Object();
    private final Cache<String, Product> cache;
    private final ProductRepository repository;

    public GlobalLockLookup(
            Cache<String, Product> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    public Product find(String key) {
        Product cached = cache.getIfPresent(key);
        if (cached != null) {
            return cached;
        }

        synchronized (globalMutex) {
            // Double-check: another request may have just loaded the value.
            cached = cache.getIfPresent(key);
            if (cached != null) {
                return cached;
            }

            Product loaded = repository.load(key);
            if (loaded != null) {
                cache.put(key, loaded);
            }
            return loaded;
        }
    }
}
```

In this example:

- Only **cache miss** requests enter the global mutex.
- Cache hits do not wait on this lock.
- Misses for different keys still **must queue up** while one request is calling `repository.load`.
- `null` is not cached as a negative result in Caffeine. If keys frequently do not exist, use a dedicated `NOT_FOUND` marker/type to avoid repeated loads across episodes.

`Product` and `ProductRepository` are hypothetical application classes. The code only illustrates the mechanism and does not handle timeouts, invalidation races, cancellation, or distribution.

## 7. Per-key single-flight with Caffeine

If using Caffeine, **do not rush to build a separate lock map**. The synchronous `Cache.get(key, mappingFunction)` API computes the value for a key atomically within that cache object, preventing multiple threads from running the mapping function for **the same key** simultaneously.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, Product> productCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

Product product = productCache.get(
        "catalog:prod:product:v1:tenant-42:sku-SKU-123",
        key -> repository.loadByCacheKey(key));
```

**Semantics worth remembering:**

- Requests in the same JVM using **the same cache object and the same key** can share one load on cache miss.
- Distinct keys can be processed concurrently; this is not an application-imposed global lock.
- If the mapping function returns `null`, Caffeine **does not store that entry**; subsequent requests can still miss. Negative caching must use a non-null result if needed.
- If the loader throws an exception, the cache does not record the error as a product record; the application needs timeouts, fallbacks, and proper error classification.
- Do not perform recursive updates to **the same cache** inside the mapping function if that risks breaking internal computation/locking contracts.
- This synchronizes **within one cache object**, and does not guarantee only one load across multiple JVMs/pods.

**Caution when reloading on a slow source:** keeping a computation running for a key can make same-key requests wait. Configuring timeouts, waiting-request limits, circuit breakers, and observability is the responsibility of the application and source client.

### 7.1. When you need single-flight control outside the cache

Sometimes the load path involves multiple steps that do not fit into `Cache.get` or uses an asynchronous API. You can maintain a per-key `inFlight` registry so requests wait on the same `CompletableFuture`.

Illustrative synchronous example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;

public final class SingleFlightLookup {
    private final Cache<String, Product> cache;
    private final ProductRepository repository;
    private final ConcurrentHashMap<
            String, CompletableFuture<Product>> inFlight =
                    new ConcurrentHashMap<>();

    public Product find(String key) {
        Product cached = cache.getIfPresent(key);
        if (cached != null) {
            return cached;
        }

        var mine = new CompletableFuture<Product>();
        var existing = inFlight.putIfAbsent(key, mine);

        if (existing != null) {
            // Production: needs a deadline/timeout for waiters.
            return existing.join();
        }

        try {
            // Double-check after becoming the leader.
            cached = cache.getIfPresent(key);
            if (cached != null) {
                mine.complete(cached);
                return cached;
            }

            Product loaded = repository.load(key);
            if (loaded != null) {
                cache.put(key, loaded);
            }
            mine.complete(loaded);
            return loaded;
        } catch (RuntimeException | Error failure) {
            mine.completeExceptionally(failure);
            throw failure;
        } finally {
            // Remove only the mapping created by this leader.
            inFlight.remove(key, mine);
        }
    }
}
```

This coalesces waiting requests per key **within one JVM**, even when `null` is returned from the source, yet **does not cache `null` after the future completes**. Thus subsequent waves of requests can still load non-existent keys repeatedly; for negative caching, store a marker with a TTL.

**Important limitation:** the code above does not handle invalidations occurring between `repository.load` and `cache.put`; an in-flight request can write a **stale version** after an update event. It also lacks deadlines, cancellation, `inFlight` memory quotas, or failover. Do not ship it directly to production without adding those constraints.

In addition, `join()` can block waiters for a long time and throw `CompletionException` if the leader fails; the application must map errors properly and avoid blocking event loops or async I/O pools.

## 8. Striped locking and the lock-registry problem

A manual per-key implementation often starts with the idea:

```text
Map<CacheKey, Lock> locks
```

However, creating one lock per key and **never removing it** can retain millions of lock objects even after cache entries expire. A lifecycle management policy is needed.

**Risk of removing locks too early:**

```text
T1 Thread A holds lock L1 for key K
T2 Registry deletes mapping K -> L1
T3 Thread B creates new lock L2 for the same key K
T4 A and B both enter the critical section for K
```

This is a severe concurrency bug. Therefore, **do not simply remove the lock by key whenever one request unlocks**, if other waiters might still hold references to the old lock.

### 8.1. Striped locking

A simple, memory-bounded approach is to pre-allocate `N` locks and hash each key to one lock:

```text
stripeIndex = floorMod(hash(cacheKey), numberOfStripes)
```

Example with **64 stripe locks**:

```java
import java.util.concurrent.locks.ReentrantLock;

public final class StripedLocks {
    private final ReentrantLock[] stripes = new ReentrantLock[64];

    public StripedLocks() {
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public ReentrantLock forKey(String key) {
        int index = Math.floorMod(key.hashCode(), stripes.length);
        return stripes[index];
    }
}
```

Use `lock.lock()` followed by `try/finally { lock.unlock(); }`. You can use `tryLock(timeout, unit)` when you need to avoid unbounded waiting and define a safe fallback.

**Trade-off:** two distinct cache keys can hash to **the same stripe**, making them wait on each other despite independent data. This is **hash-bucket locking**, not strict per-key locking. Increasing stripe count reduces collisions at the cost of more memory and lock management. With few hot keys, measure collision rates instead of picking 64 blindly.

For many keys with low contention, a loader API with per-key single-flight like Caffeine is usually simpler than a manual lock registry.

## 9. Deadlock, lock ordering, and critical sections

If a thread needs to hold locks A and B simultaneously:

```text
Thread 1: lock A -> wait for lock B
Thread 2: lock B -> wait for lock A
```

both can wait forever: **deadlock**.

Mitigations:

1. **Avoid holding multiple locks simultaneously**; prefer creating a single aggregate cache entry when values must stay consistent together.
2. If holding multiple locks is unavoidable, define a **consistent global ordering** of lock keys and always acquire them in that order.
3. Use `tryLock` with a timeout, release whatever was already acquired on failure, and retry with appropriate backoff.
4. Do not invoke callbacks or services that might acquire locks in an unknown order while already holding a lock.
5. Keep critical sections as short as possible; especially avoid network I/O under a **global lock**.

Locking the entire cache may avoid some simple multi-lock deadlocks because there is only one mutex, yet it creates major contention and **does not prevent** deadlocks involving other resources or nested callbacks.

### 9.1. A lock protects only code paths that honor it

If loader A acquires a per-key lock, while write/invalidation path B modifies the cache **without using the same protocol**, A's lock cannot prevent B from interleaving. With multiple instances, read, write, refresh, and invalidation paths even more easily have different synchronization scopes.

You must list precisely **which writers have permission to modify a cache key** and how races among them are handled, rather than treating a `lock()` call as an all-purpose shield.

## 10. Local locks and distributed locks are not the same

In a multi-instance system:

```text
           Load balancer
           /     |     \
         JVM A JVM B   JVM C
          |     |       |
       Caffeine Caffeine Caffeine
           \     |     /
              Redis
                |
              Database
```

If A, B, and C miss `SKU-123` together, each JVM can start a load; a local per-key lock only reduces duplicate requests **within that JVM**. In principle, **one load per instance** can still remain.

To coalesce across nodes, you need shared coordination, such as:

- A shared cache tier with a single worker refreshing per key.
- Distributed locks/leases in Redis or a dedicated coordination service.
- Partitioning queues/workers by key so only one task loads a given key within the coordination scope.
- Accepting a bounded number of duplicate loads if coordination costs more than a few extra loads.

**Do not assume every system needs a distributed lock.** Compare the avoided duplicate loads against network round trips, lock-wait latency, Redis availability, and operational complexity.

## 11. Redis lease: time-bounded locks and safety limits

A basic pattern to attempt acquiring a lease:

```text
SET lock:catalog:prod:tenant-42:sku-SKU-123 <unique-token> NX PX 5000
```

- `NX`: create the key only if it does not exist.
- `PX 5000`: lease expires after **5,000 ms**.
- `unique-token`: a distinct value per lock ownership; used to avoid mistakenly releasing another request's lease.
- Command success indicates the client **created the lock key in Redis at that moment**; it does not prove it will retain the lock for the entire job duration.

### 11.1. Never execute an unconditional `DEL` on a lock

Task A can run longer than its lease, the lock expires, and B acquires a new lock. If A calls `DEL lockKey` upon finishing, it can delete **the lock now belonging to B**.

You must check the owner's token before releasing. Lua illustration:

```lua
-- KEYS[1] = Redis lock key
-- ARGV[1] = token of the lease holder to release
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

The script compares the token and deletes **atomically within the same Redis server/slot**, avoiding a race between two separate commands. Tokens should be generated to be sufficiently hard to collide; never use a fixed constant token for every request.

### 11.2. Lease timeout does not eliminate two workers running concurrently

```text
T1  A acquires lock with 5s lease
T2  A reads source and stalls for 8 seconds
T3  Lease expires
T4  B acquires new lock, reads data version 42
T5  B writes cache v42, releases lock
T6  A wakes up and writes cache v41
```

Both A and B held **valid locks at different times**, yet A's actions after lease expiry can still cause a regressive write.

**Therefore, a distributed lock does not by itself guarantee no stale writes.** When the source supports monotonically increasing versions, you need a **fencing token/sequence** checked by the write destination, or an **atomic version check-and-write at the write site**. With a Redis cache, a Lua script or equivalent atomic operation can reject payloads with older versions. With a database, the sequence/version check must happen in the database if that is where the invariant is enforced.

**Do not use client timestamps as fencing tokens just because they seem to increase**: host clocks can drift. An owner-identification token for unlocking and a fencing token for rejecting stale tasks **serve two different roles**.

### 11.3. What to do on lock loss or timeout?

Depending on business needs, a request that fails to acquire a lease can:

- Wait with a short timeout and backoff/jitter, then **recheck the cache**.
- Return a policy-bounded stale result if a sufficiently safe value already exists.
- Return a temporary/429/503 response per contract.
- Load the data itself if the system permits a bounded duplicate-load fallback with source protection.
- Retry with a bound, never spinning continuously on a hot key.

You must understand Redis durability, failover, and partition behavior. A lock on a single-instance Redis or failover setup is not automatically a **cluster-wide consensus transaction**; when high safety is required, use coordination and fencing suited to the business risk.

## 12. Distinguish cache-load locks from source-update locks

A conceptual mistake is concluding:

> "We have a Redis lock when updating the cache, so the database and cache are always consistent."

This is **false**. If the database has writers that do not acquire that lock, or if a request read an old snapshot from a replica, the cache can still hold stale data even though the cache write occurred inside a critical section.

### 12.1. Race with post-commit invalidation

```text
T1  Request A holds per-key lock to populate cache from DB
T2  A reads v41, but slows down before writing cache
T3  Request B updates DB to v42, commits
T4  B invalidates key in cache
T5  A writes v41 into cache
T6  Request C hits v41 even though source is already v42
```

If B does not participate in the same lock/fencing mechanism, A's lock does not stop **re-populating the old version after invalidation**.

Ways to reduce risk or solve per requirements:

1. **Values carrying `sourceVersion`:** write only if the incoming version is not older than the current version, using an atomic operation at the cache provider.
2. **Generation in the key:** invalidation advances the generation; request A writes only to the old-generation key, while new readers read the new generation and ignore the old entry.
3. **Version/tombstone on delete:** prevents a request loading a pre-DELETE version from recreating the old value.
4. **Shared update/invalidation protocol:** if all write paths can participate in locking with the right scope and ordering, still verify races and multi-instance scope.
5. **Verify at the authoritative source** for decisions requiring strong consistency.

**Per-key locks primarily solve duplicate loads; versioning/invalidation solves a different problem.** Never sacrifice correctness for a higher cache hit ratio.

### 12.2. Multiple related keys

If one response needs consistency between `product:price` and `product:availability`, two separate per-key locks **do not automatically produce an atomic snapshot**. A request could read key A before a source update and key B after the update.

When invariants span multiple fields, prefer an aggregate snapshot, versioned fragments with conditional pointer publication, or a source transaction; do not assume a single-JVM global lock is a system-wide transaction.

## 13. Spring Cache: what does `sync = true` do?

Spring Cache has the `sync = true` option on `@Cacheable` to ask the provider to synchronize loading the same entry on a miss:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductDetail loadProduct(
        String tenantId, String sku) {
    return repository.load(tenantId, sku);
}
```

This option can reduce duplicate computation when multiple threads miss **the same cache key** together, **if the `CacheManager`/provider supports** the corresponding synchronization semantics.

Limitations to check in your version and configuration:

- `sync = true` is a **hint/contract for the cache provider**; it does not mean Spring creates a system-wide distributed mutex.
- With Caffeine, using an atomic loader inside one cache object can coalesce requests **within the same instance**.
- With Redis, verify whether the specific provider supports synchronization as expected; **do not infer** a single load across all application instances.
- `sync = true` carries usage restrictions in Spring Cache, such as not freely combining multiple cache names or `unless` conditions; test with your project's exact setup.
- This option does not automatically protect against invalidation races, transactional consistency between database and cache, or authorization checks.
- If a method key fails to distinguish tenant, locale, or permission scope, single-flight can **mistakenly coalesce requests that have different results**.

With `@CacheEvict`, deleting by key is a **separate workflow** from load locking. You must coordinate post-commit ordering, event delivery, TTL, and version/generation per business contract.

### 13.1. Self-invocation note

Under standard Spring proxy mechanics, calling `this.loadProduct(...)` from within the same bean holding `@Cacheable` may **bypass the cache interceptor**. In that case, `sync = true` does not apply to the internal call. When testing, invoke through the real bean/proxy path or separate responsibilities across services.

## 14. Deciding how long to hold a lock and handling load failures

If a lock protects only **checking the cache and designating a loader**, hold times can be short, though waiters need a future/coordination mechanism to avoid loading redundantly afterward. If the lock wraps **the entire source query**, same-key waiters wait longer, though the mechanism is simpler.

Define behavior for each case:

| Situation | Behavior to test | Mistake to avoid |
| --- | --- | --- |
| Load succeeds | Update cache per version/TTL, wake waiters | Forgetting to recheck cache after acquiring lock |
| DB timeout | Release lock, return error/fallback | Holding lock indefinitely, caching error as FOUND |
| Leader request cancelled | Decide whether shared load continues | Cancelling shared load immediately when one waiter leaves without checking others |
| Key does not exist | Cache `NOT_FOUND` marker with TTL if appropriate | Repeatedly loading `null` on every burst |
| Redis lock lease expires | Do not write stale result; check version/fence | Assuming old owner may still write |
| Failed to acquire lock | Bounded wait, backoff, or fallback | Busy-looping and spiking CPU / Redis QPS |
| Many distinct keys miss | Preserve controlled parallelism | Global lock making all keys wait on each other |
| Cache provider fails | Limit fallback load, use circuit breaker | Letting all requests flood the DB together |

**Releasing in `finally`** is a vital rule for local mutexes. For distributed locks, conditional token-verified release and expired-lease handling must be implemented safely.

### 14.1. Do not turn a stampede into a "thundering herd" waiting on a lock

When 10,000 requests hit the same hot key, per-key single-flight may reduce DB queries from 10,000 down to one. Yet the system may still be holding **10,000 HTTP connections/futures** waiting on one load. Therefore you need:

- Caps on waiting requests per key or per endpoint.
- Timeouts and deadlines propagated across layers.
- Backpressure/rate limiting at the gateway and application.
- Serving stale within allowed bounds (*stale-while-revalidate*) when appropriate.
- Failing cleanly when the source is down instead of queuing indefinitely.

Single-flight reduces **duplicate work at the source**; it does not automatically eliminate all costs of waiting requests.

## 15. Measuring and choosing lock granularity with data

In the DATA_CACHING module, effectiveness is not just lower latency—it is also controlling source load, freshness, and capacity. To evaluate per-key vs. global locks, measure the following on the same workload:

| Metric | Question |
| --- | --- |
| **Duplicate loads / key / interval** | How many times was the DB called redundantly for a hot key? |
| **Single-flight deduplicated requests** | How many requests shared the same load task? |
| **Lock contention rate** | How many requests actually had to wait on a lock? |
| **Lock wait time p50/p95/p99** | Is lock waiting slowing down requests? |
| **Critical-section hold time** | How long does the leader hold the lock; is slow network I/O inside it? |
| **In-flight waiters count** | How many requests are waiting on a hot key? |
| **Cache hit/miss/eviction** | Do misses come from TTL, eviction, or invalidation? |
| **Origin QPS and pool saturation** | Was source load reduced, or just shifted elsewhere? |
| **API latency p50/p95/p99** | Do users benefit? Does tail latency rise? |
| **Lock timeout/failure rate** | Are many requests timing out waiting or seeing lock-service errors? |
| **Stale refill / version regression** | Are stale results written after invalidation or lease expiry? |
| **Lock registry size / heap bytes** | Are lock objects or uncleaned futures leaking? |

Do not attach individual cache keys as **metric labels** in high-cardinality systems: cardinality can grow enormously. Group by app, environment, domain, status, and controlled hot-key groups; use sampled logs/traces for specific keys while protecting sensitive data.

### 15.1. Test scenario

Design three variants:

- **A. No locking:** plain cache-aside GET → DB → PUT.
- **B. Global lock:** all cache misses enter the same JVM mutex.
- **C. Per-key single-flight:** same key shares a loader; different keys load independently.

Test three workloads at the same total QPS:

1. **One hot key:** 90% of requests hit one key whose TTL expires simultaneously.
2. **Many independent keys:** 1,000 requests hit 1,000 distinct keys on a cold cache.
3. **Shifting hot set:** 50 hot keys alongside many rare requests and invalidation events.

Qualitative expectations:

| Workload | No locking | Global lock | Per-key |
| --- | --- | --- | --- |
| One hot key missing concurrently | Heavy duplicate load, stampede risk | Reduces duplicate load, centralized queue | Reduces duplicate load per hot key |
| Many distinct keys | Parallel possible, but DB can overload | Forces all keys to wait on each other | Allows controlled parallelism |
| Multi-key hot set | Duplicate loads per key | Easily creates cache-wide bottleneck | Coalesces per key, needs waiter bounds |

**These are model predictions**, not pre-measured benchmarks. Measure on your real system/traces, factoring in DB pool limits, network, cache size, and TTL before concluding.

### 15.2. Mandatory test matrix

| Situation | What to verify |
| --- | --- |
| 100 concurrent requests, same key | Only one loader runs within the chosen mechanism's scope |
| 100 concurrent requests, distinct keys | Not needlessly serialized when per-key was chosen |
| First miss returns source error | Lock/future is cleaned up, waiters do not hang |
| Loader returns `null` | Do not assume Caffeine caches negative results automatically |
| Waiter request times out | Lock is not held or released wrongly; error handled |
| Key evicted between calls | Miss path reloads properly, does not assume TTL remains |
| Invalidation event occurs during load | Stale copy is not placed into valid cache past SLA |
| Redis lease expires before loader finishes | Old owner does not delete new lock and cannot regress versions |
| Redis lock service unavailable | Fallback/backpressure exists, does not cause DB stampede |
| L1 cache across multiple JVMs | Do not claim per-JVM locks protect cross-node |
| Two operations needing locks A/B | No deadlock; stable lock ordering |
| Registry sees millions of distinct keys | No memory leak from uncleaned locks |
| Spring `@Cacheable(sync=true)` | Actual provider/call path achieves documented sync behavior |
| Negative cache followed by CREATE | Does not retain `NOT_FOUND` past allowed freshness |

## 16. Case study exercise

A `catalog` service runs **4 instances**, each with Caffeine L1 and sharing Redis L2. The database returns product details in roughly **80 ms** normally. The team uses simple cache-aside and sees traffic spikes right after a hot key's TTL expires.

During one episode:

- 500 concurrent requests ask for the same `SKU-123`.
- Another 100 concurrent requests ask for **100 distinct SKUs**.
- Some requests time out; a product update event can arrive while a loader is running.
- The team is weighing **a global JVM mutex**, **per-key single-flight in the JVM**, or **a per-key Redis lease**.

**Questions:**

1. Why do thread-safe `ConcurrentHashMap` or thread-safe Redis `GET` not solve 500 simultaneous cache misses by themselves?
2. If a global mutex is used for the whole cache, what happens to the 100 independent SKUs?
3. With local per-key single-flight, what is the ideal-case maximum number of concurrent loads of `SKU-123` remaining across the four instances if each instance handles at least one request?
4. Why must you recheck the cache **after acquiring the lock**?
5. If Caffeine `Cache.get(key, loader)` returns `null`, do subsequent requests automatically get a negative hit?
6. A 5-second Redis lease expires; worker A is still running and worker B just acquired a new lease. Why must A not run `DEL` directly on the lock?
7. If A reads `v41`, B reads `v42`, and B writes first, what mechanism prevents A from writing a stale value back to the cache?
8. If `product:price` and `product:availability` must be synchronized as one snapshot, is a separate per-key lock on each key enough?
9. When using Spring `@Cacheable(sync = true)`, can you conclude that only **one request in the entire cluster** will query the database?
10. Which metrics show that per-key locking reduced duplicate loads yet the API remains slow due to too many waiters?

**Reference hints:**

- Thread safety of **individual commands** does not make the `GET → DB → PUT` sequence atomic; multiple requests still see MISS together.
- A global mutex in the JVM makes misses for other keys wait on each other if the critical section includes source loading; p95/p99 can rise.
- Ideally, local per-key single-flight reduces concurrency to **at most one active loader for that key per instance**; across four instances, **4 loads** can still run concurrently if all miss at the same time. Actual counts depend on L2 reads and request distribution.
- Waiting requests can acquire the lock after the leader already populated the cache; double-checking avoids querying the source again.
- `null` is not retained as a value by Caffeine; an explicit `NOT_FOUND`/Optional marker is needed for negative caching.
- A's lease expired; an unconditional `DEL` could delete B's active lock. Use a unique token and Lua compare-and-delete.
- Use `sourceVersion`/fencing token and **atomic conditional updates at the write site**; lock timeout alone is not enough.
- No; you need an aggregate snapshot, versioned fragments, or a source transaction for multi-key invariants.
- No. `sync = true` depends on provider and cache scope, and is not automatically a distributed lock.
- Monitor lock wait p95/p99, in-flight waiters, timeouts, API latency, origin QPS, and load duration; single-flight does not automatically guarantee fast completion for every request.

## Key takeaways

**Per-key locking** lets requests for the same key share one load while allowing independent keys to proceed in parallel; **global cache locking** is simpler but easily introduces unnecessary bottlenecks. Always recheck the cache after acquiring a lock, bound wait times, handle exceptions, and manage lock/future lifecycles. Caffeine `Cache.get` and Spring Cache `sync = true` can support load synchronization within provider scope; Redis leases can coordinate multiple instances but require tokens, TTLs, retries, and **fencing to prevent regressive writes after lease expiry**. Do not confuse single-flight with consistency guarantees: TTL, invalidation, versioning, snapshots, and source transactions still play distinct roles. A sound cache design must reduce **duplicate loads, origin QPS, and latency** while controlling **freshness, correctness, contention, p95/p99, and memory**.
