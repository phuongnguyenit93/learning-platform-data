# Distinguishing Thread Safety from Atomicity of the Entire Load Flow

## 1. The problem: a thread-safe cache can still load duplicate data

In the **DATA_CACHING** module, a cache is used to reduce latency and load on the data source, while also controlling correctness, freshness, and capacity. When a service serves many concurrent requests, choosing Caffeine, Redis, or Spring Cache is only part of the design: you need to understand **which unit of operation is protected against contention**.

Suppose product `product:t7:42` is not yet in the cache. Two requests, A and B, arrive almost simultaneously. The cache uses a **thread-safe** data structure: each individual `get` and `put` operation is safe under concurrent access from multiple threads.

~~~java
ProductDto getProduct(String key) {
    ProductDto value = cache.getIfPresent(key);
    if (value != null) {
        return value;
    }
    ProductDto loaded = productRepository.loadByKey(key);
    cache.put(key, loaded);
    return loaded;
}
~~~

The code above can trigger **two queries to the source of truth for the same key**. There does not have to be memory corruption, an exception, or a partially written value; the problem lies in a **multi-step workflow** that is not coordinated as a single logical operation.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant C as Thread-safe cache
    participant B as Request B
    participant D as Source of truth
    A->>C: GET key
    C-->>A: MISS
    B->>C: GET key
    C-->>B: MISS
    A->>D: load(key)
    B->>D: load(key)
    D-->>A: value v1
    D-->>B: value v1
    A->>C: PUT key = v1
    B->>C: PUT key = v1
    Note over D,C: Two loads, even though each GET/PUT is thread-safe
~~~

If hundreds of requests miss a hot key at the same time, this behavior contributes to a **cache stampede**: source DB/API request volume spikes, connection pools saturate, and service timeouts and p99 latency increase. This lesson in the **Concurrency** chapter focuses on distinguishing:

1. **Thread safety:** the cache structure does not corrupt when multiple threads call its supported operations.
2. **Per-key atomic loading:** for a missing key, competing requests coordinate to avoid multiple simultaneous loads within a defined scope.
3. **Consistency of the entire read/write path:** does data placed in the cache remain valid when the source of truth changes, when other instances write, or when invalidation events arrive late?

These three levels **do not imply one another**. Having atomic loading within a single JVM does not mean atomicity across the cluster; having non-duplicate loading does not mean the loaded value is the latest version.

## 2. Five atomicity boundaries to name accurately

When saying "the cache is atomic," you must ask **atomic at which step, on which key, and within which scope**.

| Boundary | Example operation | What can be guaranteed | What is **not** automatically guaranteed |
| --- | --- | --- | --- |
| **A single cache operation** | `GET`, `PUT`, `DEL`, `putIfAbsent` | The individual effect of the operation per provider semantics | Atomicity of the `GET → DB → PUT` sequence |
| **A per-key load operation** | `cache.get(key, loader)`, compute-if-absent | Coordination of concurrent loads for the same key within one cache instance if supported by the provider | No duplicate loads across multiple JVMs |
| **A source transaction** | `UPDATE ... WHERE ...` in the same transaction | Preserves invariants within resources participating in the transaction | Simultaneous update of all caches outside the DB |
| **A distributed coordination attempt** | Per-key lock/lease in Redis | Can limit the number of workers executing while the lock remains valid | No loader running past its lease; no stale writes |
| **A data version end-to-end** | Version/generation + conditional publish | Can reject stale loader results if designed properly | Not achieved automatically just by adding a `version` field |

**Atomicity is not a universal property of the whole system.** For example, Redis can execute a single `SET` command atomically at the key level on the server, but the sequence `GET Redis → query PostgreSQL → SET Redis` spans two systems and multiple commands, so it does not become a transaction just because both systems have their own atomic operations.

### Thread-safe does not mean free of business-level races

A thread-safe collection prevents risks such as internal structure corruption or unsafe updates per its contract. However, two requests can still observe the same "key absent" state, perform the same expensive operation, and write the result. That is an **algorithm-level race**.

Even if the cache ends up holding a single value, reaching that state may have cost hundreds of source queries. Therefore, checking that "the cache ends up with exactly one entry" is **not sufficient** to prove that the load flow was coordinated.

## 3. Step-by-step analysis of the `get → load → put` interleaving

Assumption: the cache is initially empty, the database holds version **v1**, and both A and B need the same key K.

| Time | Thread A | Thread B | Cache K | Source load count |
| --- | --- | --- | --- | --- |
| T1 | `get(K) → MISS` | — | Empty | 0 |
| T2 | — | `get(K) → MISS` | Empty | 0 |
| T3 | `load(K)` starts | — | Empty | 1 |
| T4 | — | `load(K)` starts | Empty | 2 |
| T5 | `put(K, v1)` | Loading | v1 | 2 |
| T6 | Done | `put(K, v1)` | v1 | 2 |

Both `get` and `put` complete normally. Even though A and B both return the correct v1 in this example, the system performed **twice the expensive work** for a single key.

With cache-aside, what matters is usually not "only one thread is ever allowed to read value K," but that **requests that miss K together can share the result of one load**. This organization is commonly called **single-flight** or **request coalescing**.

### Another race: an old result overwrites a newer result

If the source of truth changes while two loads are in flight, the results can have **different versions**:

~~~text
T1  A misses K, reads source and receives v1; A pauses before PUT.
T2  Source of truth commits v2; system deletes cache K.
T3  B misses K, reads source and PUTs v2 into cache.
T4  A resumes and PUTs v1 into cache.
T5  C reads K and HITs v1 even though the source of truth is already v2.
~~~

At T4, each `put` call can still be atomic and thread-safe. The bug is the **publishing order of results from the two loaders**, not the cache writing a torn object. You must prevent a stale loader from putting an old value back, or ensure an appropriate check at publish time.

This is also why **stampede prevention and stale-write prevention are two distinct goals**: coordinating loads reduces duplicate requests, whereas protecting freshness requires a clear relationship among source versions, the cache, and invalidation.

## 4. Seemingly simple locking approaches and their limits

### 4.1. Locking around each `get` or `put` is not enough

~~~java
ProductDto result;
synchronized (lock) {
    result = cache.getIfPresent(key);
}
if (result == null) {
    result = repository.loadByKey(key);
    synchronized (lock) {
        cache.put(key, result);
    }
}
~~~

The lock here protects only **small fragments**. After A observes a miss and releases the lock, B can still observe a miss. Both loaders continue to run in parallel. Adding `synchronized` to individual operations does not make the **entire read–load–write flow** atomic.

### 4.2. Locking the entire flow avoids duplicate loads but creates contention

~~~java
synchronized (singleGlobalLock) {
    ProductDto existing = cache.getIfPresent(key);
    if (existing != null) {
        return existing;
    }
    ProductDto loaded = repository.loadByKey(key);
    cache.put(key, loaded);
    return loaded;
}
~~~

Within **one JVM**, this code can prevent two threads from entering the loader for the same key simultaneously if all relevant access paths honor the same lock. However, it also serializes **unrelated** keys: a query for product 42 waiting on the DB can block a query for product 99. This increases tail latency and can create a bottleneck under high load.

Locking the entire flow also does not protect across other processes or automatically synchronize with a source-of-truth update event. Placing a coarse lock without measuring throughput often just shifts the problem from "the DB receives duplicate loads" to "many requests waiting on a single lock."

### 4.3. Locking per key and rechecking after acquiring the lock

A better idea is to **group only requests for the same key**:

~~~text
read(K):
    value = cache.get(K)
    if HIT: return value

    acquire lock(K)
    try:
        value = cache.get(K)  # Must recheck
        if HIT: return value

        value = source.load(K)
        cache.put(K, value)
        return value
    finally:
        release lock(K)
~~~

**Why must you recheck?** Both A and B can miss before acquiring the lock. A acquires the lock first, loads the value, and releases the lock; when B gets to run, if it does not recheck the cache, B will still query the DB again based on its own stale miss result.

In practice, do not build an unbounded `Map<Key, Lock>` and forget to clean it up: millions of distinct keys can allocate millions of lock objects. You need a cleanup mechanism, appropriately traded-off lock striping, or a cache provider's loader API that already handles load synchronization.

## 5. ConcurrentHashMap: which API is atomic at the key level?

Java's **ConcurrentHashMap** supports safe concurrent operations and several compound APIs, but their semantics differ:

| API | Primary action | Does it avoid duplicate `load` calls if used this way? |
| --- | --- | --- |
| `get(K)` | Look up an existing entry | **No**; two threads can both receive null |
| `put(K, V)` | Write a value | **No**; two threads that already loaded can both write |
| `putIfAbsent(K, V)` | Write only if no entry exists yet | **No** if `expensiveLoad()` was already called to construct V **before** the operation |
| `computeIfAbsent(K, loader)` | Compute and associate a value when the key is absent as a compound operation | **Can** coordinate loaders within the **same map** per the API contract; must understand exceptions and null |

Example that does **not** avoid duplicate source queries:

~~~java
ConcurrentHashMap<String, ProductDto> map = new ConcurrentHashMap<>();

ProductDto getProduct(String key) {
    ProductDto found = map.get(key);
    if (found != null) {
        return found;
    }

    // Two threads that miss together still both call repository.loadByKey(key).
    ProductDto candidate = repository.loadByKey(key);
    ProductDto winner = map.putIfAbsent(key, candidate);
    return winner != null ? winner : candidate;
}
~~~

`putIfAbsent` chooses which value is retained in the map. However, both calls to `repository.loadByKey` have already happened beforehand. A caller's result can also differ from the map's state if the source changed between loads; returning `winner` when present uses the value selected by the map according to its rule, but does not itself verify the freshness of `winner`.

Example using a compound operation:

~~~java
ConcurrentHashMap<String, ProductDto> map = new ConcurrentHashMap<>();

ProductDto getProduct(String key) {
    return map.computeIfAbsent(key, repository::loadByKey);
}
~~~

Within the **same ConcurrentHashMap**, `computeIfAbsent` has atomic semantics for finding/computing/associating an entry; the mapping function is executed under the API's constraints so that there are not multiple concurrent computations for the same key in the same map. However:

- If the loader returns **null**, no entry is stored and a subsequent call may have to load again.
- If the loader throws an exception, the computation is not treated as successful; subsequent requests may retry. There is no "load only once forever" guarantee.
- The mapping function should be short; holding slow I/O operations inside the callback can block some other updates depending on the map's bucket/locking structure. Avoid recursively modifying the same map from inside the mapping function.
- This map **does not provide built-in TTL, eviction, or capacity policies**; using it for a long-lived cache requires adding memory management or choosing a dedicated library.
- Each JVM has its own map; two JVMs can still load the same key simultaneously.

Therefore, in real-world DATA_CACHING problems, using **Caffeine** with a coordinated loader API is usually more convenient and safer than building a custom cache on `ConcurrentHashMap`.

## 6. Caffeine: `Cache.get(key, mappingFunction)` differs from `getIfPresent + put`

With Caffeine, distinguish between two code patterns:

~~~java
// Pattern prone to duplicate loads: individual operations are still thread-safe.
ProductDto value = cache.getIfPresent(key);
if (value == null) {
    value = repository.loadByKey(key);
    cache.put(key, value);
}
~~~

~~~java
// Pattern that coordinates loading per key within the same Caffeine cache.
ProductDto value = cache.get(key, repository::loadByKey);
~~~

Under the semantics of **Caffeine `Cache.get(K, Function)`**, looking up and computing on absence is handled atomically within the scope of **that cache instance**. Requests for the same key in the same JVM do not all execute the mapping function simultaneously just because they observed an initial miss.

Example cache implementation with TTL and a capacity bound:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductLocalCache {
    private final ProductRepository repository;
    private final Cache<String, ProductDto> cache =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofSeconds(90))
                    .recordStats()
                    .build();

    public ProductLocalCache(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductDto get(String tenantId, long productId) {
        String key = tenantId + ":" + productId;
        return cache.get(key, repository::loadByKey);
    }

    public void invalidate(String tenantId, long productId) {
        cache.invalidate(tenantId + ":" + productId);
    }
}
~~~

In this example, `repository::loadByKey` must accept the exact key and return a valid DTO; the key must include other factors that affect the result (tenant, locale, schema version, filter, etc.) if any exist. A **null** value is not stored as a normal entry in Caffeine `Cache.get`; if negative caching is needed, you must design a marker/representation type and a separate TTL.

### Guarantees to state accurately

**Caffeine atomic load avoids duplicate work within one cache instance**, but:

1. Caffeine in instance A and Caffeine in instance B are **two independent caches**; both can still miss and load the same key.
2. The source of truth committing a new version is not automatically bound atomically to Caffeine's load; you must examine the ordering of `load` and invalidation.
3. A loader can fail, time out, or return null; subsequent calls can load again.
4. `maximumSize` and TTL can cause a key to miss again later; "each key is loaded only once" is a **wrong** phrasing if understood over the entire system lifecycle.

If the same JVM uses Caffeine's own synchronous operations to `get` and `invalidate` a key, the cache provider can coordinate/serialize those effects according to its API contract. However, **you must not treat that as a guarantee covering DB transactions, Redis, events arriving from another JVM, and other cache tiers**.

### LoadingCache and AsyncLoadingCache

Caffeine also provides **LoadingCache** to declare the loader when creating the cache:

~~~java
LoadingCache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(90))
        .build(repository::loadByKey);

ProductDto value = cache.get("t7:42");
~~~

When using asynchronous loading, **AsyncLoadingCache** allows multiple callers to wait on the same `CompletableFuture` for a key being loaded, rather than each caller issuing its own query. You must configure the executor and timeout and handle errors/cancellation properly; do not block a non-blocking thread's event loop just to wait for a synchronous I/O call.

**Refresh** differs from **expiration + load**: an appropriate refresh policy may allow continuing to serve cached data while refreshing, depending on the API and design; therefore, you must set a clear staleness budget and explicit refresh-error handling. Load synchronization does not replace invalidation when source data changes.

## 7. Spring Cache: default `@Cacheable` and `sync = true`

Spring Cache provides an annotation to express "check the cache; if absent, invoke the method and store the result." For example:

~~~java
@Cacheable(cacheNames = "productById", key = "#tenantId + ':' + #productId")
public ProductDto load(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

Without coordination in the backend, multiple requests that miss together can invoke the method concurrently. Spring allows **hinting per-key load synchronization** via:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductDto load(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

**`sync = true` is a contract that must be supported by the cache provider**, not a claim that every service in the cluster will issue only a single query to the source of truth. In Spring Cache, it requests a call path compatible with `Cache.get(key, Callable)`; actual semantics depend on the cache manager/backend. With Caffeine in a single JVM, it can leverage Caffeine's coordinated loading mechanism. With Redis, you must check the specific implementation/version/configuration; do not infer **distributed single-flight** from the annotation alone.

Limitations to know when designing a method with `sync = true`:

- Cannot be combined with `unless` in this synchronized annotation usage; synchronized methods have specific restrictions on cache declarations and post-computation expressions.
- Should only target a single supported cache per the annotation's constraints; do not assume multiple cache names are synchronized together.
- If the method is called directly **from within the same bean** under standard Spring proxy configuration, the call can bypass caching advice.
- When the loader throws an exception, multiple callers can receive the error; afterwards, a new call may retry loading. You need retry policies and source protection to avoid storms.
- The same cache name backed by different cache managers/instances can have different synchronization scopes.

**`@Cacheable(sync = true)` is not a transaction between the database and the cache.** When the source of truth is written, you still have to define TTL, post-commit invalidation, and handling for composite keys or multi-tier caches.

## 8. Three concurrency scopes: single request, single JVM, and multiple instances

Differences in scope explain why the same code change can work well during development yet perform poorly after scaling:

| Scope | Which requests can coordinate? | Example mechanism | Limitations |
| --- | --- | --- | --- |
| Single request | Steps within the same logical request | Request memoization | Does not coalesce two independent HTTP requests |
| Single JVM | Threads sharing the same cache instance | Caffeine `get(key, loader)`, LoadingCache | Each JVM still has its own loader |
| Multiple JVMs / containers | Instances sharing a key and coordination mechanism | Distributed lock/lease or centralized loader architecture | Network failures, lease expiry, replica correctness |
| Multiple regions/read sources | Systems with replicas and caches across regions | Version/fencing + business-appropriate consistency protocol | Replica lag, failover, propagation delay |

~~~mermaid
flowchart LR
    A["Request A"] --> LA["Caffeine JVM A"]
    B["Request B"] --> LA
    C["Request C"] --> LB["Caffeine JVM B"]
    LA -->|"Miss, loader A"| R[("Redis L2")]
    LB -->|"Miss, loader B"| R
    R -->|"Miss"| D[("Source of truth")]
    Note["Caffeine coalesces within each JVM,<br/>does not coordinate loaders between A and B"]
    LA -.-> Note
~~~

If a key just expired in Redis, both JVM A and JVM B can miss across cache tiers and load from the source of truth simultaneously. Redis's data structures are not corrupted; the issue is that **clients independently decided to load**.

When designing a distributed cache, measure first: do duplicate loads occur **within one JVM**, across multiple JVMs, or at both layers? Do not introduce a distributed lock if the bottleneck is simply two threads loading in one instance; nor should you promise that local Caffeine coalescing will protect the source when there are dozens of instances.

## 9. Redis: one atomic command does not turn cache-aside into an atomic workflow

Redis executes many key operations with server-side atomic semantics. In cache-aside, however, an application might execute:

~~~text
GET product:t7:42       -> MISS
SELECT product FROM DB  -> value
SET product:t7:42 value EX 90
~~~

Two instances running **the same sequence of commands** can still both get a MISS on GET and both query the DB. The final SET being atomic on Redis does not undo the query that already happened.

### Distributed lock to limit concurrent loads

One option is to use a per-key lock before loading data:

~~~text
Client A:
    GET value -> MISS
    SET lock:product:t7:42 token-A NX PX 3000  -> OK
    GET value again                          -> still MISS
    load from source of truth
    SET value EX 90
    release lock if token still matches

Client B:
    GET value -> MISS
    failed to acquire lock
    bounded wait / backoff / recheck value
    if value is present later -> use value
~~~

Here `SET ... NX PX` acquires a **time-bounded lease** when no lock exists yet. The **lock** TTL and the **cached data** TTL are two separate durations: the lock only coordinates loaders; it does not dictate how long a cached copy may remain stale.

**Do not release the lock with an unconditional `DEL lockKey`.** If A's lease expires and B has already acquired the same lock key with `token-B`, A finishing late and calling `DEL` will mistakenly delete B's lock. You need an **atomic token-comparison and delete** operation on Redis.

Conceptual example using Lua:

~~~lua
-- KEYS[1] = lock key, ARGV[1] = unique token of the lease owner
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

In a real application, you must implement lock acquisition, sufficiently distinct tokens, timeouts, retry/backoff, lock-contention observability, and handling of flaky Redis connections. A correct lock-release script **does not** automatically solve all distributed risks.

### Lease expiring before the loader finishes

~~~text
T1  A acquires lock token-A, 3-second lease; starts reading source.
T2  A hits a GC pause or source query takes longer than 3 seconds.
T3  A's lock expires; B acquires lock token-B and starts loading.
T4  B reads v2, SETs v2, and releases token-B.
T5  A resumes, still holding result v1, and SETs v1.
T6  A releases token-A; compare-token does not delete B's lock,
    but the SET v1 has introduced stale data.
~~~

Therefore, **a correct lock release alone is not enough to ensure the right data is published**. If you need to prevent an old loader from overwriting newer data, you must gate the value write with a version/fencing token or an appropriate publish-time verification mechanism. Increasing the lease timeout only reduces probability, unless there is a genuinely guaranteed time bound on the entire flow.

In particular, **a distributed lock does not create an atomic transaction with the database**. A lock coordinates who is doing the work, but does not by itself decide whether data read from a lagging replica is allowed to be written.

## 10. How do single-flight, mutex, distributed lock, and version differ?

| Goal | Mechanism to consider | Scope and limitations |
| --- | --- | --- |
| Reduce duplicate loads on same-key miss within one process | Caffeine atomic loader, local single-flight | Does not coordinate other JVMs |
| Reduce duplicate loads across multiple instances | Distributed loader coordination, distributed lease, or shared loader tier | Introduces wait time, failover, lease expiry |
| Prevent an old copy from being SET after newer data | Generation, monotonic version, and conditional publish | Version must be maintained consistently at an authoritative location |
| Ensure business operations do not break invariants | Transaction, conditional update, lock at the owning source | Cache must not be treated as the decision maker |
| Reduce miss waves when many keys expire together | TTL jitter, proactive refresh | Does not solve hundreds of requests missing **one** key together |
| Limit load when cache is unavailable | Timeout, circuit breaker, rate limit, bulkhead | Optimizes availability, does not change data semantics |

There is no single **"best lock"** for every case. You must state the goal clearly: **saving duplicate queries, protecting freshness, or preserving business invariants**. A system may need several mechanisms working together because each protects a different layer.

## 11. Invalidation racing with a loader: atomic load is not enough to guarantee freshness

Having atomic get-or-load in a cache within one JVM does not mean the database, Redis, and all invalidation events are inside that same lock.

Suppose:

1. A loader in instance A starts loading key K and reads **v1** from the source.
2. A write transaction in instance B commits **v2** in the source of truth.
3. B deletes Redis K and emits an invalidation event.
4. A is processing result v1; depending on the read/cache path and event ordering, the stale result may still be published or returned to a request that started before the write.
5. If the cache store executes an unconditional `SET` after invalidation has taken effect, K can **resurrect with v1**.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Loader A
    participant D as Source of truth
    participant B as Writer B
    participant R as Redis cache
    A->>R: GET K
    R-->>A: MISS
    A->>D: Read K
    D-->>A: v1
    B->>D: UPDATE K to v2
    D-->>B: COMMIT
    B->>R: DEL K (invalidation)
    A->>R: SET K = v1, EX 90
    Note over R: v1 resurrects after DEL
~~~

**The key point is synchronization scope.** If the same local cache has `get(key, loader)` and `invalidate(key)` coordinated per key by the provider, certain orderings can be serialized within that cache. However, **DB commit in B, asynchronous events, Redis, and local cache in A** do not automatically share the same critical section.

To protect freshness at cache write time, consider:

- **Version/generation in the key:** read the authoritative current version and access the corresponding key; old versions are no longer selected as current. Requires a version-update workflow and cleanup of old keys.
- **Conditional publish:** accept a value only if its version is no lower than the value/epoch already known at the cache tier; the check and write must be executed atomically.
- **Re-read or verify version from the source:** suitable when the value must be sufficiently fresh; must account for extra cost/latency and races between verification and SET.
- **Reduce/eliminate caching on critical decision paths:** when the cost of a stale read is too high, perform conditional commands at the source of truth.

Simply attaching a `version` field to the payload **does not automatically prevent** a late v1 loader from overwriting a v2 payload. The cache write path must actually use the version to make the decision.

## 12. Scoping claims: what does "loaded once" mean?

A claim such as **"the key is loaded only once"** needs at least four qualifiers:

1. **For which key?** `product:t7:42` differs from `product:t7:42:vi-VN`; a key missing tenant can corrupt data even when loading is well coalesced.
2. **Within which scope?** One cache instance, one JVM, one Redis cluster, or all regions?
3. **Over which time window?** One concurrent miss episode, one TTL, or the entire lifecycle? TTL/eviction/invalidation can trigger new misses.
4. **Under which failure conditions?** Loader throws an exception, returns null, times out, lease expires, instance restarts, or reads come from a lagging replica?

A more realistic commitment:

> "When multiple threads in **the same Caffeine instance** concurrently call `get(K, loader)` while K is absent, the provider coordinates computation to avoid concurrent duplicate loads for K, within the bounds of the API contract. On errors, expiration, or across JVMs, the system may have to load again."

For distributed services, commitments must explicitly describe locks/leases or a central loader; avoid using "exactly once" for external I/O execution under retries and crashes unless a real guarantee exists. In practice, systems usually aim for **at-most-one active loader per coordination window**, or **best-effort duplicate-load reduction**, together with idempotency for any side effects.

**Loaders should have no business side effects.** If a loader charges money, sends emails, or places orders in addition to reading, every retry, cache miss, or restart can multiply those side effects. Put business mutations on a command path with proper idempotency/transactions; keep cache loaders focused on reading and transforming data.

## 13. When a loader fails: handling exceptions, timeouts, and overload

Atomic loading can cause many callers to **wait together** on a single load. This saves source capacity, but also makes that group of callers dependent on a single slow loader.

| Situation | Possible consequence | Policy to define |
| --- | --- | --- |
| Loader times out | Waiting requests suffer latency or errors together | Reasonable timeout, wait bound, controlled retry |
| Loader throws an exception | No valid new value; subsequent calls may miss again | Do not cache 500 errors as real data; circuit breaker/backoff |
| Source returns "not found" | Repeated reads for the absent key keep querying the source | Short negative caching if appropriate, distinguish 404 from transient errors |
| Cache TTL expires during high traffic | Many requests miss together | Single-flight, jitter across keys, refresh or stale fallback per policy |
| Lock holder dies | Other requests must not wait forever | Leases/timeouts, recovery, lock observability |
| Cache/Redis unreachable | Many instances fall back to the DB together | Load shedding/limits, short timeouts, fail-open/fail-closed choice by data sensitivity |
| Source read result is stale | Stale copy could enter the cache | Version/conditional publish or source with freshness guarantees |

With **stale-while-revalidate**, the application can temporarily return an acceptable stale value within a clear window while only one thread refreshes. This improves latency when the loader is slow, but **is not suitable for decisions that require seeing current data** without additional guarantees.

Avoid accidentally creating **indefinite negative caching** when a loader returns null or throws. If a genuine "does not exist" outcome occurs, wrap it in an explicit value type, assign a separate TTL, and invalidate when the record is created.

## 14. Measuring atomic loading with operational metrics

You cannot conclude that loaders are well coordinated from **hit rate** alone. Hit rate does not tell you how many requests simultaneously queried the source during a miss episode.

| Metric group | Metric | Meaning |
| --- | --- | --- |
| Cache | Hit/miss by cache name, key group, tier | Frequency of entering the miss path |
| Loader | **Loader invocations/sec**, in-flight loads, duration p95/p99 | How often loads run and whether concurrent spikes occur |
| Coalescing | Callers sharing a loader; duplicate loads avoided | Measures the benefit of single-flight |
| Source of truth | Source QPS, connection pool, latency, timeouts | Does the mechanism actually protect the source DB/API? |
| Lock | Acquire success/failure, wait duration, lease expiry, owner mismatch | Inspects risks and cost of distributed coordination |
| Freshness | Cache version, stale-read rate, invalidation lag | Detects stale copies even when loads are coalesced |
| Memory | Cache size/weight, eviction, TTL-expiration | Do misses stem from insufficient capacity or overly short TTL? |
| User-facing | API p50/p95/p99 latency, error rate | Does loader coalescing improve UX or cause long waits? |

A useful diagnostic ratio you can define:

\[
\text{Load amplification} =
\frac{\text{actual source calls for a key during a miss episode}}
{\text{logically necessary loads}}
\]

If 100 requests miss a key together and all query the DB, load amplification can approach **100**; if they genuinely share one load, it is close to **1** for that episode. You must define the **miss episode** and key properly; the number of necessary loads is not always one if the source changes, a load fails, or freshness requirements differ.

### Load calculation example

Suppose key K just expired, **200 requests** arrive within 100 ms, and each DB query takes 80 ms. With uncoordinated `get → load → put`, many requests can open queries before the cache is populated. In a bad case, DB queries in one episode can approach 200. With single-flight inside one JVM, requests hitting the same instance can share one load; if there are **8 instances**, up to a handful of separate loads across instances can still occur when all local caches miss. This is an **illustrative model**; actual measurements depend on load balancing, the provider, and the read source.

The improvement also comes with a trade-off: requests waiting on the first loader can all be delayed if that loader stalls. Measure **follower wait time** alongside queries saved.

## 15. Reproducible concurrency testing

Running `get(K)` sequentially twice only proves the second call can hit; it **does not test** two threads entering the miss path concurrently. You must actively control scheduling using barriers/latches, fake repositories, or an integration environment.

### Scenario A — Thread-safe but duplicate loads

1. Initialize an empty cache and a fake loader that counts invocations.
2. Have A and B call the `getIfPresent → load → put` pattern, synchronized so both observe a miss before being allowed to load.
3. Release the barrier, letting both call the loader and store the result.
4. Verify that **two loads** can be observed, even though the cache ultimately holds only one entry.

### Scenario B — Per-key atomic load in Caffeine

1. Create a single Caffeine cache instance using `get(K, loader)`; have the fake loader pause upon entry.
2. Launch multiple concurrent read requests for **the same K** within one JVM.
3. Hold the loader at a barrier so the remaining requests enter and wait.
4. Release the loader; verify callers receive the expected value and the loader invocation count for the miss episode matches atomic-load semantics.
5. Repeat with **two distinct keys** to verify that independent keys are processed without unnecessary global locking.

### Scenario C — Failures and null

1. Have the loader throw an exception on the first attempt; verify no valid value is cached.
2. Call again and have the loader return valid data; verify an allowed retry succeeds and a transient error is not cached as a real record.
3. Test the loader returning null and observe whether the cache provider stores an entry; if negative caching is needed, test the marker type and separate TTL.

### Scenario D — Multiple JVMs missing Redis together

1. Run at least two instances looking up the same absent Redis key.
2. Synchronize so both observe a miss before the loader runs.
3. Observe that with Caffeine local coalescing alone, both instances can still call the source.
4. If adding a distributed lease, test retry, waiting, acquiring the lock then **re-reading the cache**, timeout handling, and token-verified release.

### Scenario E — Lease expiry and stale loader

1. A acquires the lease and reads v1, then pauses longer than the lease duration.
2. The source commits v2; B acquires a new lease, loads, and SETs v2.
3. Resume A. If A SETs v1 unconditionally, verify it can overwrite the newer version.
4. Add conditional publish/generation enforcement; verify A's v1 write is rejected while not mistakenly deleting B's lease.

### Scenario F — Concurrent invalidation

1. Have a loader read v1 and pause before the SET command on a distributed cache-aside path.
2. A writer commits v2 and deletes the cache key.
3. Release the old loader to SET v1; observe stale resurrection when version protection is missing.
4. Test conditional versioning or a sufficiently fresh source read path to verify the desired behavior.

Tests must observe **source invocation counts, results returned to callers, final version in cache, and retries/timeouts**. Checking only that the application does not throw an exception is insufficient.

## 16. Practical scenario: a hot product across eight Spring Boot instances

A catalog API has **8 Spring Boot instances**, each using **Caffeine L1**, and the cluster shares **Redis L2**. One product K is very hot; when the Redis key expires, many concurrent requests hit the nodes.

### Initial state

- Each instance uses `getIfPresent → Redis GET → DB load → put` as separate operations.
- Redis uses a fixed 120-second TTL; many keys are warmed up around the same time, causing waves of misses.
- Caffeine has `maximumSize` and TTL, though not every node holds a copy of K.
- DB p99 spikes when many requests query one key concurrently.

### Tiered remediation plan

1. **Measure the root cause:** DB load count for the same key per miss episode, waiting request count, Redis miss rate, and API p99. Distinguish a single-key stampede from many keys expiring simultaneously.
2. **Coordinate within the JVM:** replace the L1 `getIfPresent + load + put` sequence with Caffeine's appropriate atomic loading API. If using Spring Cache, verify `sync = true` with the actual cache manager in use.
3. **Evaluate across nodes:** if 8 instances still cause too many DB loads, consider distributed coordination in Redis or a centralized loader. Do not use a global lock across the entire catalog.
4. **Protect against failures:** set source timeouts, bound waiting/retried requests, and optionally return stale copies per policy if business rules permit.
5. **Protect freshness:** after updating a product, invalidation must cover L1/L2 scopes properly. A loader reading from a lagging replica or holding an expired lease must not overwrite a newer version if the business requires that consistency level.
6. **Desynchronize across keys:** add TTL jitter for keys often created in batches; understand that jitter does not replace single-flight for a single hot key.
7. **Re-measure:** compare source QPS, load amplification, p99, lock wait, TTL/eviction, and stale-read counts before/after under the same workload.

The goal is not "zero loads," but **each valid miss produces a controllable number of loads**, while data matches commitments and the system remains recoverable when loaders/caches fail.

### Illustrative design contract

~~~yaml
# Architecture description, not a directly runnable Spring config file
cache: product-by-id
sourceOfTruth: product-service
keyDimensions: [tenantId, productId, locale, schemaVersion]
localCache:
  technology: caffeine
  loadMode: atomic-per-key-within-JVM
  capacity: bounded
  ttl: business-specific
sharedCache:
  technology: redis
  atomicCommands: true
  readLoadWriteTransaction: false
  stampedeControl: distributed-coordination-if-needed
  lock:
    scope: per-key
    lease: bounded
    release: compare-token-and-delete
freshness:
  invalidation: after-source-commit
  staleWritePrevention: generation-or-conditional-publish-if-required
observability:
  - loader-invocations
  - concurrent-loads-per-key
  - source-qps
  - lock-wait-p99
  - stale-read-rate
  - request-p99
~~~

## 17. Comprehension check questions

1. Why are both `ConcurrentHashMap.get` and `put` thread-safe yet two requests can still query the DB together?
2. Does `putIfAbsent(key, expensiveLoad())` prevent duplicate loader execution? Why or why not?
3. Where does the boundary lie between `Caffeine.getIfPresent + put` and `Caffeine.get(key, mappingFunction)`?
4. Why can atomic loading in one Caffeine instance still produce multiple DB loads when deployed across eight JVMs?
5. Why must a loader **recheck the cache** after acquiring a per-key lock?
6. A global mutex can avoid duplicate loads, but what performance problem does it cause?
7. Why must `SET lockKey token NX PX ...` be paired with a token-checked release? If the lease expires mid-work, what can happen to the data being SET?
8. What is the difference between "not loading duplicates" and "not overwriting a newer version with stale data"?
9. Can a system using `@Cacheable(sync = true)` claim that all instances will call the source only once? What must be verified in the provider?
10. When a loader fails and many followers are waiting, which metrics must the system balance?
11. Which metrics distinguish a single-key cache stampede from a TTL expiration wave across many keys?
12. Design a test where A reads v1, B commits v2 and invalidates, and then A SETs v1. What versioning mechanism can reject the stale SET?

## 18. Principles to uphold when designing cache concurrency

**Thread safety protects operations and data structures according to the API contract. Atomicity of the load flow protects the miss → load → publish workflow within a defined scope. End-to-end correctness also depends on the source of truth, versioning, transactions, invalidation, and other instances.**

Within one JVM, prefer APIs designed for atomic loading such as **Caffeine `Cache.get(key, loader)`** or Spring Cache **`@Cacheable(sync = true)`** when the backend supports it and requirements fit. With distributed Redis, distinguish atomic commands from multi-step workflows; if loader coordination is needed, design locks/leases with timeouts, cache rechecks, owner-verified releases, and stale-write prevention whenever freshness matters.

Finally, **never let a cache loader replace a business transaction**. A good cache reduces source reads, avoids unnecessary duplicate loads or traffic spikes, keeps TTL/eviction within capacity budgets, and does not corrupt decisions when data changes. Verify this with concurrency timelines, concurrent coordination tests, and operational metrics rather than looking only at whether individual `get`/`put` calls "run safely."
