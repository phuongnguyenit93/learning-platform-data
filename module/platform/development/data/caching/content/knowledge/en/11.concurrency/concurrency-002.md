# Why Check-Then-Write Can Trigger Multiple Source Loads

> **Chapter:** Concurrency  
> **Module:** `DATA_CACHING`

## 1. One cache miss does not mean only one source query

Suppose an e-commerce application stores product information in Redis to reduce latency for the `GET /products/P42` API. When the cache does not contain the product, the service reads the database and populates the cache:

```text
value = cache.get(key)
if value == null:
    value = database.load(key)
    cache.put(key, value)
return value
```

This flow looks reasonable for a single request. However, when **two or more requests read the same key at nearly the same time**, both can observe a cache miss **before** either request finishes writing the result to the cache. As a result, both requests query the database and both `put` the same value.

This is the **check-then-act / check-then-write** problem: the next action is decided based on an inspected state, but that state can change before the action runs. In caching, this race commonly causes **duplicate loads** or a **cache stampede** when concurrency is high.

In the **DATA_CACHING** module, reducing latency and source load must go hand in hand with correctness, freshness, and capacity. Therefore, in addition to cache keys, TTL, eviction, invalidation, and read/write strategies, you must control **duplicate source loads** when using Caffeine, Redis, Spring Cache, or multiple application instances.

### Learning objectives

After this lesson, you will be able to:

1. Describe precisely how a race between `get` and `put` causes multiple requests to load from the source concurrently.
2. Distinguish **thread-safe operations** from **atomic read–load–publish**.
3. Understand **single-flight / request coalescing**, single-JVM scope, and distributed scope.
4. Apply `LoadingCache.get` / atomic loaders for Caffeine; identify the limits of Spring `@Cacheable(sync = true)`.
5. Outline a multi-instance Redis solution with a time-bounded lock, double-check, timeout, token, and error handling.
6. Avoid writing stale values after source data changes, and limit source load when thousands of **distinct keys** miss simultaneously.
7. Measure duplicate loads, p95/p99, source load, error rates, and memory/connection pressure.

## 2. The basic race: two requests see a miss together

Suppose the cache initially does not contain `product:P42`; A and B are two independent requests:

| Time | Request A | Request B | Cache state |
| --- | --- | --- | --- |
| `t0` | `GET product:P42` → miss | | Key absent |
| `t1` | | `GET product:P42` → miss | Key still absent |
| `t2` | Sends DB query | | No result yet |
| `t3` | | Sends DB query | No result yet |
| `t4` | DB returns `v7`, A `SET`s cache | | Holds `v7` |
| `t5` | | DB returns `v7`, B `SET`s cache | Holds `v7` |

There are **2 cache misses and 2 DB reads**, even though only one load was needed to populate the cache. Higher traffic allows hundreds of requests to enter the gap between `GET` and `SET`.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant DB as Data source
    A->>C: GET P42
    C-->>A: Miss
    B->>C: GET P42
    C-->>B: Miss
    par Concurrent loads
        A->>DB: load(P42)
        DB-->>A: v7
    and
        B->>DB: load(P42)
        DB-->>B: v7
    end
    A->>C: PUT P42=v7
    B->>C: PUT P42=v7
    Note over A,B: Source was queried twice
```

### 2.1. Why does a thread-safe cache still have this problem?

Redis processes each command according to its own atomic semantics. Individual operations like `GET` and `SET` execute safely, but **two commands do not automatically combine into a transaction spanning the database read**.

Similarly, a `ConcurrentHashMap` with thread-safe `get` and `put` still does not make the **sequence** `get → load DB → put` atomic. A and B can both receive `null` at slightly different moments and then both load.

Here is the distinction:

- **Each operation is concurrency-safe:** the data structure does not get corrupted.
- **The entire flow loads once per key:** there must be coordination from the decision to load through publishing the result.

### 2.2. Cache entry count must not be used as proof of synchronization

If a key only has one version `v7`, two loads may yield the **same data**. Yet that still wastes CPU, DB connections, network bandwidth, and wait time. More dangerously, if the source changes while loaders are running, A may receive `v7` and B may receive `v8`, and a late `put` order can leave `v7` in the cache.

Thus the problem has two sides:

1. **Performance:** duplicate loads, cache stampede, source timeouts.
2. **Correctness:** an old loader can overwrite a newer result when version/invalidation guards are missing.

## 3. How large can a cache stampede get?

Suppose a hot key is read at **1,000 requests/sec**, average source read time is **150 ms**, and for a brief interval the key expires or has just been deleted. If every missing request calls the source, then in the 150 ms before the first load completes, there can be approximately:

```text
Preliminary concurrent misses ≈ 1,000 req/s × 0.15 s = 150 requests
```

This is a uniform-rate model, not an actual load guarantee. A burst can drive concurrent requests higher. If the DB receives 150 duplicate queries for the same product, source latency can rise, lengthening the miss window and generating even more queries: an **amplification loop**.

### 3.1. Illustration of amplification

```mermaid
flowchart TD
    A[Hot key expires or is evicted] --> B[Many requests see cache miss together]
    B --> C[Each request calls the source]
    C --> D[Source connection pool / CPU load rises]
    D --> E[Queries take longer, timeouts increase]
    E --> F[Window without cache entry lengthens]
    F --> B
```

This is especially dangerous when:

- A deployment causes **local caches to start cold** all at once.
- Many keys are loaded together and expire at almost the same TTL.
- Invalidation after updating popular data causes many users to re-read immediately.
- A Redis instance or network fails, dropping all traffic onto the database.
- Source errors cause loaders to fail, so no valid value gets cached to stop subsequent misses.

Long TTLs can reduce the number of cache misses, but **do not solve the race on the miss that does happen**, and can keep stale copies around too long. You must separate **miss frequency** from **source loads per miss episode**.

## 4. Avoiding duplicate loads within one JVM: single-flight

**Single-flight** (also called request coalescing) means that within a defined synchronization scope, multiple requests wanting to load **the same key** attach to **one in-flight task**. One request acts as leader and calls the source; the other requests wait for that result instead of calling the source themselves.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Loading cache
    participant DB as Database
    A->>C: get(P42)
    C->>DB: load(P42) - leader
    B->>C: get(P42)
    Note over C: B waits for same-key load result
    DB-->>C: v7
    C-->>A: v7
    C-->>B: v7
    Note over A,B: Only one load of P42 within this cache scope
```

**Benefits:** reduces duplicate loads on hot keys, protects the source, and avoids competing `put` operations. **Costs:** follower requests must wait for the result, and the whole group can share the failure of that single loader. Furthermore, per-key single-flight does not bound the number of **distinct keys** loaded concurrently.

### 4.1. Caffeine `LoadingCache`

Caffeine is an in-JVM cache supporting a loader for `get(key)`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;

import java.time.Duration;

public final class ProductReadService {
    private final LoadingCache<String, ProductView> products;

    public ProductReadService(ProductRepository repository) {
        this.products = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build(productId -> repository.loadView(productId));
    }

    public ProductView findById(String productId) {
        return products.get(productId);
    }
}
```

`ProductView` and `ProductRepository` are application types; the repository must be implemented with appropriate timeouts and source-read rules. When multiple threads call `get("P42")` concurrently on **the same `LoadingCache` instance**, Caffeine coordinates loading that key instead of each thread loading independently.

Important details:

- `LoadingCache` has a built-in load-on-miss mechanism, avoiding manual `getIfPresent`/`put` pairs in the service.
- If the key is currently loading, other requests for the same key can wait for the result rather than calling the repository again.
- If the source load fails, callers receive the error per the API; do not assume exceptions are cached as values.
- Caffeine does not store `null` as a normal entry. If the source lacks a record, define an `Optional`/negative-caching representation if you want to avoid repeated loads for 404s.
- `maximumSize` bounds entries and `expireAfterWrite` bounds age over time; they **do not replace** loader timeouts or concurrency limits.
- One JVM has one local cache; **another JVM has a different cache** and is not included in the same single-flight.

### 4.2. Why `getIfPresent` followed by `put` is still wrong even with Caffeine

```java
ProductView getProduct(String id) {
    ProductView cached = cache.getIfPresent(id);
    if (cached != null) {
        return cached;
    }

    ProductView loaded = repository.loadView(id);
    cache.put(id, loaded);
    return loaded;
}
```

This snippet uses two safe operations, yet **the gap between them still exists**. Prefer `LoadingCache.get` or an atomic loader supported by the cache provider instead of pairing them manually.

### 4.3. Atomic map computation and usage limits

With `ConcurrentHashMap.computeIfAbsent`, computing a value for the same key is coordinated according to the map structure's contract; Caffeine `Cache.get(key, mappingFunction)` also provides atomic lookup-and-compute per key within the cache instance.

```java
ProductView getProduct(String id) {
    return cache.get(id, repository::loadView);
}
```

This is an example of Caffeine `Cache<K,V>.get(K, Function)`, not Redis `GET`. The loader function still needs a deadline, must not call the same cache/key in a dangerous recursive way, and must not perform non-idempotent work where re-execution could cause side effects.

In synchronous map computation, a slow load can block other requests waiting for the key; avoid placing long or deadlock-prone work inside the computation block without controls.

### 4.4. Do not lock the entire cache to load one key

A simple but inefficient approach is a global mutex around every cache miss:

```text
lock(globalCacheLock)
if cache miss: load from DB
unlock(globalCacheLock)
```

This causes **key P42 to block unrelated key P99**. Instead, prefer **per-key** coalescing combined with a limit on total concurrent loaders via a semaphore/bulkhead. The two goals are distinct:

- **Per-key single-flight:** reduces duplicate loads for the same key.
- **Global concurrency limit:** prevents 10,000 distinct keys missing together from overloading the source.

## 5. Multiple instances: an in-JVM lock is not enough

Suppose the system runs **four Spring Boot JVMs**, each with its own Caffeine `LoadingCache`. When all four JVMs miss `P42` at once, each local cache picks a leader and all **four leaders still query the database together**.

```text
JVM A  LoadingCache(P42) ─┐
JVM B  LoadingCache(P42) ─┤
JVM C  LoadingCache(P42) ─┼──→ Database, can receive 4 loads of P42
JVM D  LoadingCache(P42) ─┘
```

There is no bug in Caffeine here: single-flight scope is **only each cache instance**. Likewise, `synchronized`, `ReentrantLock`, or `ConcurrentHashMap` in JVM A does not protect process B.

### 5.1. Shared Redis does not automatically coalesce loaders either

Applications can look up the same key in Redis:

```text
A: GET product:P42 → nil
B: GET product:P42 → nil
A: reads DB
B: reads DB
A: SET product:P42
B: SET product:P42
```

A shared Redis cache **shares the value once it has been written**, but a `GET` returning a miss does not automatically designate a single loader. You need additional **application-level coordination or a mechanism supporting distributed single-flight** if the workload genuinely requires it.

## 6. A pattern for miss coordination via Redis

Goal: only one application instance gets permission to attempt loading a key during a window; other instances **wait with a bound**, recheck the cache, and avoid sending all queries to the source at once.

### 6.1. Leader and follower flow

```mermaid
flowchart TD
    A[GET data key] --> B{Cache hit?}
    B -- Yes --> C[Return entry per contract]
    B -- Miss --> D[Try acquiring load permission with SET lock NX PX]
    D --> E{Acquired lock?}
    E -- Yes: leader --> F[Re-read cache after acquiring lock]
    F --> G{Entry present?}
    G -- Yes --> H[Return entry, release lock]
    G -- No --> I[Load source with deadline]
    I --> J[Write cache with version/TTL guard]
    J --> K[Release lock using own token]
    K --> L[Return valid result]
    E -- No: follower --> M[Wait with jitter and deadline]
    M --> N[Recheck cache or bounded retry for load permission]
    N --> B
```

A lock is a **coordination optimization**, not a mechanism that turns the DB and Redis into a strongly consistent transaction. You must check all network errors, timeouts, lock TTLs, and leader crashes.

### 6.2. Creating a leased lock

Redis supports:

```redis
SET load-lock:product:P42 <unique-token> NX PX 5000
```

Where:

- `NX`: set only if the lock key does not already exist.
- `PX 5000`: the lock expires after 5 seconds in this example, avoiding being held forever if the leader crashes.
- `unique-token`: a sufficiently random/unique token per **lock acquisition**, used to avoid mistakenly releasing someone else's lock.

**Do not just use `DEL lockKey` to release the lock**. A leader's lease can expire and another leader can acquire a new lock; the old leader calling `DEL` would accidentally delete the new lock.

On Redis with scripting support, an unlock pattern is **atomic token comparison and deletion**:

```lua
-- KEYS[1] = lock key; ARGV[1] = current leader's token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

This script prevents deleting another leader's lock, but does not prevent **an old leader from writing data after its lease expires**. If source updates can occur during loads, you must control ordering with version/generation, fencing, or conditional cache writes.

### 6.3. Why double-check after acquiring the lock?

Suppose A gets the lock first and loads `P42`; B waits. By the time B acquires the lock, the cache already has the value. If B **does not recheck the cache**, B reads the DB unnecessarily despite the coordination.

Correct order:

```text
1. get key → miss
2. acquire per-key load lock
3. get key again (double-check)
4. load source only if step 3 is still a miss
5. publish with TTL/version guard
6. release lock using token
```

Every step must handle deadlines: reading Redis after acquiring the lock can also fail; do not hold the lock indefinitely while waiting on the network.

### 6.4. How long should followers wait?

Followers must not spin `GET` continuously in a busy loop:

- Wait with short backoff and jitter; optionally combine with notifications if the design supports them.
- Use a **per-request deadline** and bound total retry iterations; requests exceeding their deadline must be handled per contract (timeout, error response, or allowed fallback).
- Do not let all followers fall back to the DB simultaneously at the 5-second mark, as that recreates the stampede at a later point.
- If stale data exists and business rules **permit stale reads**, consider stale-while-revalidate with an explicit hard TTL rather than serving stale data arbitrarily.

### 6.5. Leader loses connection or loads longer than the lease

An important failure pattern:

```text
T0: A acquires lock with 5s lease
T1: A starts DB read, takes 7s
T5: lock expires, B acquires new lock
T6: B reads DB v8 and writes cache v8
T7: A receives DB v7 from slow replica and writes cache v7  ← stale overwrite
```

This is not just a duplicate load—it is a consistency bug. **The lock token only verifies unlock ownership; it does not block a stale writer from writing late.** You must verify a generation/fencing token or source version via an atomic conditional cache write, and ensure all writers follow the same protocol.

If using a **monotonically increasing fencing token ordered by grant sequence**, the write destination must reject tokens lower than an already accepted token; a random UUID used for unlocking **is not an ordered fencing token**. If source data has a reliable version, the record's version can block regressive writes; you must still handle invalidation removing the version guard from the cache.

### 6.6. Distributed locks do not guarantee absolute correctness

A Redis lock with `SET NX PX` is a common mechanism for **reducing duplicate load**, but:

- Locks can be lost during Redis failure/failover; safety properties depend on topology and protocol.
- Lease expiry while a loader is still running yields more than one active leader.
- A single lock key does not create an atomic transaction with the database.
- Requests that bypass the lock protocol may write directly to the cache.
- Followers may time out waiting even while the leader is loading successfully.

For workloads that are not extremely hot, **accepting occasional duplicate loads** while bounding total concurrent loaders can be simpler and more operationally reliable than complex locking. Choose based on load measurements, SLOs, and correctness requirements, not on a goal of "never two loads anywhere in the system" if the protocol cannot truly guarantee it.

## 7. Spring Cache and `@Cacheable(sync = true)`

Spring Cache provides the `@Cacheable` annotation:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#productId", sync = true)
    public ProductView getProduct(String productId) {
        return repository.loadView(productId);
    }
}
```

Meaning: ask the cache provider to synchronize value computation for the same key on cache miss, **if the provider supports it**. For some local providers like Caffeine, a loader-backed lookup can coalesce concurrent misses within one cache.

Keep in mind:

- `sync = true` is a **hint/capability dependent on the `Cache` implementation**, not a promise of "one DB query across the whole cluster."
- When using Redis via `RedisCacheManager`, verify the exact version/provider, locking/non-locking configuration, and real behavior with multi-instance tests; **do not assume** it is a fenced distributed mutex.
- `@Cacheable` is intercepted by a Spring proxy. Calling `getProduct` from **within the same object/bean** under standard proxy setup can bypass interception.
- In Spring Cache, `sync=true` has annotation-combination restrictions (e.g., single cache only, cannot combine with `unless` in typical cases); verify against your Spring version.
- If the loader returns `null`, is missing, or throws an exception, design and test how the cache provider handles it instead of assuming 404s/errors are handled automatically.

### 7.1. Do not confuse `@Cacheable` with native Redis read-through

Redis `GET` does not know how to invoke `ProductRepository`. Spring Cache or an application adapter checks the cache, calls the method on miss, and `put`s the result. Coalescing concurrent misses is a separate layer of responsibility from storing values in Redis.

### 7.2. When Spring Cache does not coordinate enough

If multiple JVMs cause hot-key stampedes against the source, you can:

1. Keep `@Cacheable`/Caffeine for the local hit path and simplicity.
2. Add a distributed coalescing adapter with limits, or rely on a shared Redis L2 and accept occasional duplicate loads.
3. Bound source load concurrency, timeouts, and retries.
4. Use outbox/invalidation/versioning when write data changes, rather than treating single-flight as a consistency solution.

## 8. Not just duplicate loads: race between loader and source update

Suppose A starts loading `v7`, B updates the DB to `v8` and deletes the cache, and then A writes `v7` late:

```text
A: read miss → DB.load(v7) ──────────────────────┐
B: DB.commit(v8) → cache.invalidate(P42)         │
A: cache.put(P42, v7) ←──────────────────────────┘
C: cache hits v7, even though DB is at v8
```

Single-flight reduces duplicate loads **within one scope**, but **does not prevent** a loader that started before invalidation from writing back a stale copy. Measures to consider:

- Monotonically increasing `version` in source data, versioned cache envelope, atomic conditional update.
- Generation/fencing on invalidation so an older-generation loader cannot publish into the new generation.
- Versioned keys and a reliable "current version" pointer; clean up old versions per retention.
- For operations requiring strict freshness, bypass the cache / check the authoritative source.
- If data was deleted, use a **versioned tombstone** to prevent deleted values from reappearing.

**A single `DEL` does not guarantee the cache will always hold the latest version.** You must address loader ordering, replica lag, and invalidation event delivery to every cache instance.

### 8.1. Be careful when writing cache with `SETNX`

Some designs use `SET key value NX` after loading to "let only one writer write," but:

- Two requests can still **both query the DB** before either attempts `SET NX`.
- `NX` only checks whether the key currently exists; it does not compare versions.
- After `DEL`, an old loader can be the first to succeed with `SET NX`, preserving stale data.

Thus `SETNX` at the **result-write step** replaces neither per-key coordination nor version guards.

## 9. Source errors, absent results, and retries

### 9.1. Failing loaders increase thundering herd risk

When a loader encounters a timeout or HTTP 5xx, the cache typically receives no valid value. Subsequent requests continue to see misses and call the source; if each request retries three times, an error episode can turn into a query storm.

You should apply:

- Explicit timeouts per downstream call and an overall request deadline.
- Backoff + jitter and bounded retries; never retry unboundedly.
- A global bulkhead/semaphore limiting concurrent loaders across different keys.
- A circuit breaker when the source is failing; return an appropriate error or stale data **only if business rules permit**.
- Tracking of requests waiting on a leader, loader errors, and duplicate load counts.

### 9.2. Selective negative caching

A non-existent product key (`404`) requested thousands of times repeatedly can cause heavy miss traffic. You can cache an **explicit `NOT_FOUND` result** with a short TTL, if business rules permit and newly created records have an invalidation mechanism.

Do not equate `NOT_FOUND` with timeouts or DB errors; a connection failure **does not prove** the product does not exist. A versioned tombstone on delete serves another purpose: it helps reject old loaders attempting to republish a deleted record.

### 9.3. Followers should not violate contracts when the leader fails

If the leader load fails, waiting followers receive the corresponding error/handling path. Do not silently serve stale data beyond the hard TTL just so the endpoint returns HTTP 200. For checkout pricing, inventory, and access permissions, source errors may force rejection rather than serving stale data.

## 10. Formula for estimating load and single-flight benefit

Let:

- `R`: requests/sec to a hot key while the cache is empty.
- `L`: source load duration (seconds).
- `N`: requests arriving in the window before the first result is cached.

```text
N ≈ R × L
```

For example, `R = 1,000/s` and `L = 0.15s` gives `N ≈ 150`. **Without coordination**, up to nearly 150 duplicate loads can occur if requests arrive before the cache is populated. **With effective single-flight within a scope**, a group of same-key followers can share one load. Actual source load still depends on JVM count, distinct key count, retries, timeouts, lock TTLs, and bursts.

### 10.1. Hit ratio does not tell the whole story

Suppose in one minute there are 60,000 requests for key P42 and only one burst of 150 requests missing together when the key expires:

- If all 150 requests load independently, the source receives up to 150 queries for one refill episode.
- If all 150 requests share one single-flight, the source may receive only one query.
- Once warm, the rest are hits, so **overall hit ratio can be high in both models**.

Therefore, track **origin calls per miss episode**, **in-flight loaders**, **duplicate load count**, and **p95/p99 at expiration time**; looking at hit rate alone is insufficient to detect stampedes.

### 10.2. Do not infer p99 from average latency

Cache hit 2 ms, miss 120 ms, hit rate 98%:

```text
Average latency ≈ 0.98 × 2 + 0.02 × 120 = 4.36 ms
```

This is only a **weighted average**. The p99 can lie in the miss group, and when loads back up during a stampede, p99 can be much higher. Never take a weighted sum of percentiles from two groups to deduce an end-to-end percentile.

## 11. Measurement and concurrency observability

| Metric group | What to measure | How to interpret |
| --- | --- | --- |
| Cache | Hit/miss, expired, evicted, current size/weight | Whether misses stem from cold start, TTL, eviction, or invalidation |
| Loader | Total loads, success/failure, load duration p95/p99 | How many calls actually reach the source |
| Concurrency | In-flight loads per key/total, follower wait count/duration | Whether single-flight coalesces effectively and causes long queues |
| Redis lock (if used) | Acquire success/contended, lease expired, unlock token mismatch | Whether locks are too short or heavily contended |
| Source | Origin QPS, active DB connections, CPU, timeouts, queue wait | Whether stampedes overload the source |
| Consistency | Source/served version, stale writes rejected, invalidation delay | Whether coalescing causes stale reads or regressive writes |
| Resources | JVM heap/GC, Redis memory/network, thread pool | Bottlenecks are not only at the DB source |

**Metric cardinality:** Do not put every cache key or user ID directly into Prometheus labels, as that can create millions of time series. Use namespaces, data groups, outcomes, and controlled sampling/tracing; sensitive keys must never be logged verbatim.

### 11.1. A custom metric set to detect duplicate loads

```text
loader_started_total{cache="products"}      = 250
cache_miss_requests_total{cache="products"} = 4,000
loader_inflight{cache="products"}           = 6
singleflight_waiters{cache="products"}      = 40
```

Numbers are illustrative. Do not naively assume `4,000 − 250` are all coalesced calls, because misses can come from distinct keys or have been filled by another request. Trace/sample by **miss episode** or bounded-cardinality key groups to measure duplication accurately.

## 12. Race and stampede test matrix

| Test | Simulation method | Expectation |
| --- | --- | --- |
| Two threads, same key | Block loader with a latch, let A and B miss together | With single-flight in one instance, one actual load |
| 100 threads, same key | Synchronize start, slow source load | Load count does not scale linearly with request count |
| 100 distinct keys | Generate misses across many keys | Global concurrency limit still protects the source |
| Four JVMs, same key | Start cold local caches simultaneously | Observe per-JVM boundary; verify distributed coordination if required |
| Short-lease Redis lock | Hold leader past lock TTL | Does not delete new leader's lock; no version regression |
| Follower wait exceeds deadline | Hang/time out leader | Follower handles timeout per contract, no infinite spin |
| Loader returns 404 | Many requests for non-existent key | Intentional negative caching, does not mistakenly cache 5xx errors |
| DB timeout/5xx | Block source during load test | No retry storm or caching errors as valid data |
| Invalidation mid-load | A reads v7, B commits v8 + invalidates, A writes late | Does not publish v7 against contract; version/fencing guard |
| Hot keys expire together | Synchronized TTLs and burst | p99, origin QPS, connection pool within budget |
| Redis outage | Drop cache connectivity at peak | Fallback uses bulkhead/rate limit; does not crash DB |
| L1/L2 simultaneous miss | Cold both tiers | Measure source loads and tier-by-tier coalescing |

### 12.1. Concurrency testing with `CountDownLatch`

JUnit outline illustrating the principle of testing a Caffeine loader; the snippet **illustrates the idea** and must be placed inside a test class with imports, executor cleanup, and full timeouts:

```java
AtomicInteger dbCalls = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch releaseLoader = new CountDownLatch(1);

LoadingCache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(1_000)
    .build(key -> {
        dbCalls.incrementAndGet();
        loaderEntered.countDown();
        if (!releaseLoader.await(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("loader timeout in test");
        }
        return "value:" + key;
    });

ExecutorService pool = Executors.newFixedThreadPool(2);
Future<String> a = pool.submit(() -> cache.get("P42"));
loaderEntered.await(2, TimeUnit.SECONDS);
Future<String> b = pool.submit(() -> cache.get("P42"));

releaseLoader.countDown();
assertEquals("value:P42", a.get(2, TimeUnit.SECONDS));
assertEquals("value:P42", b.get(2, TimeUnit.SECONDS));
assertEquals(1, dbCalls.get());
pool.shutdownNow();
```

This example shows how to hold an incomplete loader so two requests can target the same key concurrently. A production test should ensure B has actually started waiting before releasing the loader if testing contention deterministically, using a separate latch/ready signal; if B runs after A finishes, the test still PASSes without proving contention.

For multi-instance Redis, run integration tests across **at least two real processes**, not just two threads in one JVM. Log actual repository invocations and timings for each miss episode; ensure tests always clean up keys/locks in an isolated namespace.

### 12.2. Separating performance tests from correctness tests

Seeing only one DB load can still produce wrong data if an old loader runs across a source update. Conversely, if two DB loads occur while results and QPS remain within SLOs, the system may accept the simpler solution.

Criteria to define upfront:

- **Load amplification:** source reads per miss episode / hot key.
- **Latency:** end-to-end API p95/p99, follower wait time.
- **Safety:** no writing or returning versions older than allowed by contract; no misuse of lock tokens.
- **Capacity:** concurrent source loads, connection pool, Redis command QPS, heap/GC.
- **Recovery:** users receive valid responses when a leader dies, a lock lease expires, or the source errors.

## 13. Implementation checklist

- [ ] Specify cache scope: one thread, one JVM, one cluster, or multi-region.
- [ ] Do not assume `get` then `put` is atomic just because each API is thread-safe.
- [ ] Use atomic loader / single-flight when hot keys require request coalescing.
- [ ] Bound concurrent loaders across **distinct keys** and set source deadlines.
- [ ] If using a Redis lock, use `SET NX PX`, unique token, and compare-and-delete on release.
- [ ] Double-check the cache after acquiring load permission.
- [ ] Handle mid-flight lease expiry and stale writers via version/fencing, not token unlock alone.
- [ ] Bound follower waiting with timeouts and prevent simultaneous lock-breaking / DB fallbacks.
- [ ] Separate valid 404s from timeouts/5xx; negative-cache with TTL and invalidation.
- [ ] Define policies for TTL, eviction, invalidation, and loaders affected by version changes.
- [ ] Verify actual effectiveness of Spring `@Cacheable(sync=true)` and the `CacheManager`/provider.
- [ ] Test multiple JVMs, cold start, synchronized TTLs, Redis outage, and slow sources.
- [ ] Measure hit/miss, source calls, follower wait, p99, versions, and resource usage.

## 14. Self-check questions

**Question 1.** Redis `GET` and `SET` are both safe operations. Why can `GET → DB.load → SET` still call the DB multiple times?

*Hint:* Two requests can both read a miss before the first completes loading and writes the cache. Safe individual commands do not make the whole sequence atomic.

**Question 2.** Does one Caffeine `LoadingCache` across four JVMs guarantee the whole cluster calls the DB once for key P42 when all four JVMs miss together?

*Hint:* No; each instance can have its own leader. Broader coordination is needed if strictly required.

**Question 3.** Why does `SET key value NX` after loading the DB not eliminate duplicate loads?

*Hint:* Requests have already called the source before competing on `SET NX`; it only arbitrates writing when the key is not yet present.

**Question 4.** Leader A holds a 5-second Redis lock, and loading takes 8 seconds. B acquires the lock after second 5. Why must A not call a plain `DEL lockKey`?

*Hint:* A could delete B's new lock. Use token compare-and-delete; to prevent late writes, version/fencing is still required.

**Question 5.** Does Spring's `@Cacheable(sync = true)` mean a safe distributed lock linearized with the database?

*Hint:* No. Its effect depends on provider/scope and does not solve DB atomicity or leader failure after lease expiry.

**Question 6.** If 1,000 requests/sec hit a hot key and one load takes 150 ms, roughly how many requests can arrive during the load window?

*Hint:* `1,000 × 0.15 = 150` requests in a uniform model; without coalescing, many duplicate loads can occur.

**Question 7.** Per-key single-flight works, yet the system misses 10,000 distinct keys at the same time. Why is the source still at risk of overload?

*Hint:* Single-flight does not coalesce **distinct keys**. You need appropriate bulkheads/semaphores, timeouts, admission control, and rate limits.

**Question 8.** DB commits v8 and invalidates the cache, while loader A started earlier and tries to write v7. What is still missing if the system already has single-flight?

*Hint:* Single-flight does not coordinate automatically with writers/invalidation. You need a version guard, generation/fencing, or an authoritative read path.

**Question 9.** Should you choose a global lock or per-key lock to reduce duplicate loads? When do you still need a global concurrency limit?

*Hint:* Per-key avoids blocking unrelated keys; a global concurrency limit still protects the source when too many distinct keys miss together.

## Key takeaways

**Checking the cache, loading the source, and writing the cache is not an atomic operation**. Multiple requests observing a miss together will query the DB concurrently before the new entry is populated, causing duplicate loads, cache stampedes, and sometimes version regressions. Caffeine `LoadingCache.get` and atomic loader APIs can **coalesce same-key misses within one JVM**; shared Redis does not automatically coalesce loaders across instances. Spring `@Cacheable(sync = true)` depends on the provider's capability and scope.

To design resilient caching in **DATA_CACHING**, distinguish **per-key single-flight** from **total loader concurrency limits**, enforce deadlines and controlled retries, protect Redis locks with tokens/leases and version/fencing when needed, and verify **result freshness**. Success is not just a high hit rate: it must reduce **origin QPS, load amplification, and p95/p99** without corrupting data or exceeding CPU, connection pool, and memory budgets.
