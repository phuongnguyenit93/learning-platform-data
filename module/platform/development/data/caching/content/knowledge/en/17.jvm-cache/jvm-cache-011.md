# Choosing a Cache Library Instead of Building Complex Mechanisms Yourself

> **Chapter:** Caching in the JVM  
> **Module:** `DATA_CACHING`

## 1. When Does a `Map` Start Becoming a Cache System?

A Java service reads product details from a database. To lower latency, the development team creates a `ConcurrentHashMap<String, ProductView>` and writes:

```java
ProductView find(String productId) {
    ProductView cached = localMap.get(productId);
    if (cached != null) {
        return cached;
    }
    ProductView loaded = repository.findProduct(productId);
    localMap.put(productId, loaded);
    return loaded;
}
```

In single-threaded tests, this lowers database reads. Once deployed, however:

- Hundreds of requests read the same key while cold: multiple threads miss and hit the database together.
- No entry count cap: heap grows until the JVM hits GC pressure or `OutOfMemoryError`.
- Product prices change, yet values in the map never expire.
- Large, rarely read entries push memory upward with little benefit.
- Deletions, cross-instance synchronization, hit/miss statistics, and loader failure handling grow steadily more complex.

The team begins adding `synchronized`, TTLs, cleanup threads, LRU, retries, counters, and invalidation events. At that point, they **are no longer merely using a map**—they are **building a custom cache library** with subtle concurrency races and edge cases they must maintain long-term.

**Key takeaway:** JVM cache libraries such as **Caffeine** provide battle-tested mechanisms purpose-built for eviction, expiration, concurrent loading, and statistics. **Spring Cache** provides integration abstractions for Spring applications; Redis can serve as a shared cache tier across multiple JVMs. Adopting an appropriate library is generally safer and more economical than assembling a complex cache engine atop `ConcurrentHashMap`, though libraries **do not automatically solve business consistency** or cluster-wide coordination.

In the **DATA_CACHING** module, the goal is reducing latency and source load while controlling correctness, freshness, and capacity. This lesson focuses on the **use a JVM library vs. build yourself** decision, connecting cache keys, TTL, eviction, invalidation, stampede control, Redis, and Spring Cache.

### Learning Objectives

After this lesson, you can:

1. Identify the boundary between a simple `Map` data structure and a cache needing lifecycles, concurrency control, and memory bounds.
2. Compare **Caffeine**, **Spring Cache**, related abstractions, and hand-rolled cache code.
3. Choose atomic loading APIs instead of racy `get → load → put` pairs.
4. Configure size/weight, TTL, refresh, and stats accurately without confusing semantics.
5. Handle null/not-found, source errors, mutable objects, invalidation, and multi-JVM scope.
6. Write acceptance criteria covering p95/p99 latency, origin QPS, heap/GC, and freshness.
7. Plan a migration from a custom cache to a library with tests and rollback safety.

## 2. Not Every `Map` Needs a Cache Library

A small, immutable lookup table constructed once at startup may need nothing more than:

```java
Map<String, String> isoLabels = Map.of(
    "VN", "Viet Nam",
    "JP", "Japan",
    "US", "United States"
);
```

No TTL, eviction, miss loader, stats, or invalidation. That is **static reference lookup data**, not a cache of a mutating source. Adding a cache library here would be needless complexity.

Conversely, whenever an application needs one or more of the following, evaluate a mature cache library before writing custom code:

| Need | If Built Manually with a `Map` | How a Library Helps |
| --- | --- | --- |
| Bounding the working set | Must count entries and pick victims manually | Maximum size/weight and eviction policies |
| TTL / expiration | Must manage clocks, races, and cleanup | Expiration policies and expired-entry handling |
| Loading on miss | `get` then `put` causes duplicate loads | Atomic load / single-flight within cache scope |
| Refresh while serving existing values | Must manage threads, refresh errors, stale state | Refresh policies and async loading per provider |
| Concurrent reads | Overly coarse locks or version overwrites | Concurrent cache APIs built for many threads |
| Hit/miss counting | Easy to miscount, double-count, or race | Built-in stats (still pair with business metrics) |
| Protecting heap | Map grows without bound | Bounded caches and eviction (still measure real memory) |
| Spring integration | Hand-written interceptors and lifecycles | Spring Cache abstraction + `CacheManager` |
| Testability | TTL tests rely on `sleep`, races hard to reproduce | Controllable clock/ticker and test hooks |

**Principle:** **reuse general mechanisms, write your own business rules**. Let the cache library own data structures and entry lifecycles. The application still owns **keys, versions, when staleness is permitted, post-commit invalidation, and the authoritative source**.

## 3. Hidden Costs of a Hand-Rolled Cache

### 3.1. Thread-Safe Does Not Mean the Whole Load Flow Is Atomic

`ConcurrentHashMap` protects individual `get`/`put` calls, yet this sequence does not become atomic:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant M as ConcurrentHashMap
    participant DB as Database
    A->>M: get(P42)
    M-->>A: null
    B->>M: get(P42)
    M-->>B: null
    par Both read source
        A->>DB: load(P42)
        DB-->>A: v7
    and
        B->>DB: load(P42)
        DB-->>B: v7
    end
    A->>M: put(P42,v7)
    B->>M: put(P42,v7)
    Note over A,B: Two DB loads for one cold key
```

Wrapping everything in a global `synchronized` blocks duplicate loads, yet makes **P42 block P99** even though the two keys are unrelated. Under heavy source loads, a global lock quickly bottlenecks throughput.

`ConcurrentHashMap.computeIfAbsent` runs the mapping function atomically per key where appropriate. Still, **it provides no maximum size/weight, TTL, refresh, eviction, metrics, source versioning, or distributed invalidation**. Replacing `get`/`put` with `computeIfAbsent` solves only a fraction of the problem.

### 3.2. TTL Looks Simple Yet Has Many Edge Cases

Custom code might store `expiresAt` in every entry. Yet you must answer:

- Does TTL count from write time, last read, or load completion?
- Which clock? Wall clocks can jump; monotonic clocks fit elapsed durations better.
- Are expired entries purged immediately, or only upon a subsequent request?
- Does a background cleanup thread scanning the map contend with writers?
- Can a loader running across an invalidation write back stale data?
- Across millions of keys, how much CPU does periodic full-map scanning burn?
- When many keys expire at once, can the database survive the load burst?

A library handles most **expiration management and concurrent data-structure** details. The app still selects TTLs matching freshness rules, adds jitter/refresh when needed, and prevents loaders from regressing versions.

### 3.3. Eviction Is Harder Than “Delete the Oldest Key”

A bounded cache balances recency, frequency, entry size, and thread contention. Hand-rolled LRU often updates order on every `get`, raising lock contention while keeping linked lists and maps consistent.

Bounding only **entry count** treats 1,000 entries at 1 KiB identically to 1,000 entries at 2 MiB. Bounding by **weight** requires weight estimation and handling value updates.

Libraries use tuned, tested admission/eviction algorithms; even then, **never assume zero GC pauses or an absolute physical RAM cap**. Heap and RSS still require measurement.

### 3.4. Errors and Lifecycles

Custom caches must also handle loader exceptions, null results, overlapping refreshes, timeouts, cancellations, executor shutdowns, listener/closure memory leaks, post-outage stampedes, and production observability. Most of the real cost appears in **rare edge cases months into operations**, not day-one line count.

## 4. Choosing Tools by Responsibility Layer

| Tool / Approach | Scope and Role | When Suitable | Key Limitations |
| --- | --- | --- | --- |
| Immutable `Map` | Fixed in-JVM lookup | Small constant tables, no TTL/eviction | Not a cache for changing sources |
| `ConcurrentHashMap` | Thread-safe in-JVM map | Small set with explicit app-managed lifecycle | No built-in expiry, eviction, or cache stats |
| **Caffeine `Cache`/`LoadingCache`** | Local in-JVM cache with bounds, expiry, atomic loading | Read-mostly/hot keys, cutting RTT, protecting source | Does not share state or invalidations across JVMs |
| **Spring Cache** | Abstraction/interception in Spring apps | Declarative service caching, swappable `CacheManager` | Not a cache engine itself or a DB–cache transaction |
| Guava Cache or JCache provider | Ecosystem cache API/provider | Existing codebases or standardized provider needs | Evaluate features, versions, and migration cost |
| **Redis remote cache** | Shared cache across JVMs, shardable/replicable | Shared results across instances, L2 tier | Network RTT, serializers, outages, replication lag |
| Custom full cache engine | Owns storage, eviction, loading, concurrency | Only for genuinely specialized needs with dedicated maintenance | Very high correctness, GC, and lock risks |

**Caffeine and Spring Cache are not mutually exclusive.** A Spring app can use `CaffeineCacheManager`: Spring supplies annotations/wrapping, while Caffeine executes local caching. When sharing across JVMs is needed, pair with Redis via `RedisCacheManager` or build L1 Caffeine + L2 Redis with an explicit adapter.

Never claim “library A is always faster than library B” without measuring key sizes, payloads, TTLs, concurrency, GC, and real workloads. Provider versions and feature support also affect semantics.

## 5. Caffeine: How Much Boilerplate Does Its API Eliminate?

### 5.1. Local Cache with Loader, TTL, Bounded Size, and Stats

Java example using Caffeine to cache product lookups:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;

import java.time.Duration;
import java.util.Optional;

record ProductKey(String tenantId, String productId) {}
record ProductView(String name, long sourceVersion) {}

interface ProductRepository {
    Optional<ProductView> findView(ProductKey key);
}

final class ProductReadCache {
    private final LoadingCache<ProductKey, Optional<ProductView>> products;

    ProductReadCache(ProductRepository repository) {
        this.products = Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(45))
            .recordStats()
            .build(repository::findView);
    }

    Optional<ProductView> find(ProductKey key) {
        return products.get(key);
    }

    void invalidate(ProductKey key) {
        products.invalidate(key);
    }
}
```

In this example:

- **Keys are records containing tenant and ID**, preventing two tenants from sharing a cached entry.
- `maximumSize(30_000)` is an **eviction-policy entry limit**, not a strict heap byte cap.
- `expireAfterWrite(45s)` bounds entry age since write/replacement/refresh per provider semantics; it does not verify the DB remained unchanged.
- `recordStats()` enables hit/miss/load/eviction metrics for this cache instance.
- `LoadingCache.get(key)` coordinates loading per key **within this cache instance**, eliminating basic `getIfPresent → load → put` races.
- `Optional.empty()` acts as a **negative result** stored as a non-null value. Note that here **both negative and positive entries share a 45-second TTL**: creating a new product requires invalidating the old entry or assigning a shorter negative TTL when business rules require it.

**Note:** `LoadingCache` does not make the repository immune to network errors. Loaders still need deadlines, exception handling, and source caps. `null` is not a normal cached value in Caffeine; represent absent data intentionally (e.g., `Optional` or sentinel) for negative caching.

### 5.2. Why Use an Atomic Loader Instead of `getIfPresent` Followed by `put`?

Pattern to avoid when duplicate source reads must be prevented:

```java
ProductView findSlow(String id) {
    ProductView value = cache.getIfPresent(id);
    if (value == null) {
        value = repository.load(id);   // Multiple threads can execute simultaneously
        cache.put(id, value);
    }
    return value;
}
```

With Caffeine `Cache<K,V>`, an alternative is per-key atomic lookup-and-compute:

```java
ProductView findAtomic(String id) {
    return cache.get(id, repository::load);
}
```

The second snippet assumes `cache` is a Caffeine `Cache<String, ProductView>`, not a Redis `GET` or `ConcurrentHashMap` API. When concurrent callers miss the same key, the mapping function is coordinated within that cache instance.

Still:

- Never run unbounded network calls inside loaders.
- Never recursively call the same key inside the mapping function, and avoid deadlock-prone work.
- Never put non-idempotent business writes (e.g., decrementing stock) inside a loader, since loads can re-run later.
- Never assume “one load across the entire cluster”: every JVM owns a separate local cache.
- Old loaders can still overlap source updates; enforce version/invalidation guards when correctness demands it.

### 5.3. When to Choose `Cache` vs. `LoadingCache`?

| Need | Suitable API | Meaning |
| --- | --- | --- |
| App decides when to load and when to admit | `Cache.getIfPresent`, `put`, `invalidate` | Suits business-conditional admission |
| All misses share one standard loader | `LoadingCache.get` | Encapsulates local read-through, cuts boilerplate |
| Compute value atomically if key is absent | `Cache.get(key, mappingFunction)` | Atomic lookup-and-compute per key |
| Heavy I/O loader with async callers | `AsyncLoadingCache`/`AsyncCache` if supported | Manages future lifecycle; monitor queues/executors and errors |
| Batch of IDs loadable efficiently together | Bulk load / `getAll` APIs matching loader | Efficiency depends on batch query implementation, not guaranteed one SQL query |

**Do not enable async by default** thinking it is “faster”: if downstream callers still block waiting on the future, request latency may not drop while executor/queue complexity grows. Use async when the request model or refresh path genuinely benefits.

## 6. Choosing Expiration and Refresh Without Inventing Freshness

Common policies:

| Policy | Primary Semantics | When Suitable | Risks |
| --- | --- | --- | --- |
| `expireAfterWrite(d)` | Entry expires `d` after write/replacement | Data needing a hard age cap from cache write | Synchronized expiry bursts; no automatic DB sync |
| `expireAfterAccess(d)` | Entry expires after `d` idle without access | Session-like data or activity-based reuse | Hot keys live indefinitely even if source changed |
| `refreshAfterWrite(d)` on reload-capable caches | Eligible reads past `d` trigger reload instead of blocking cold misses | Hot keys minimizing cold-miss latency | Can serve stale copy during refresh; errors/queues still apply |
| Per-entry expiration | TTL varies by value/type when supported | Positive vs. negative or multi-tier freshness groups | Complex policies; verify consistency and cost |

**Distinguish expiration from refresh:**

- Expiration makes an entry **no longer a valid hit under cache policy**, forcing subsequent reads to reload or follow another contract.
- Refresh typically keeps returning the **existing value** while reloading asynchronously when an eligible read triggers it; refresh does not run on an exact background timer at duration `d` without lookups or a scheduler.
- `refreshAfterWrite` is not a strong guarantee that every GET after `d` sees the latest data, nor does it replace invalidation.
- Failed refreshes can leave the old entry in place per provider behavior. If the app enforces a **hard freshness limit**, add age/version validation and fail/bypass per contract.

### 6.1. Refresh Example for Bounded Stale-Tolerant Data

```java
LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .refreshAfterWrite(Duration.ofSeconds(20))
    .expireAfterWrite(Duration.ofSeconds(60))
    .build(key -> repository.loadView(key));
```

This is an **illustrative configuration**: data policy must allow serving stale values within the refresh window up to the 60-second ceiling. Verify how your exact provider version and endpoint behave under slow refreshes, failures, or congested executors. Never rely on this for transactional decisions needing immediate state without read-path validation.

### 6.2. Expiry Does Not Mean Instant Heap Cleanup

An expired entry stops being served as a valid hit, yet physical removal happens during cache maintenance, not necessarily at the exact expiry millisecond. Therefore:

- Never use `estimatedSize()` or recently expired keys as proof heap was freed immediately.
- Monitor GC, evictions, entry weights, and maintenance activity.
- Never rely on TTL alone to purge secrets/PII with “exact-second” guarantees when strict compliance applies; design active deletion/invalidation policies.

## 7. Bounded Caches: `maximumSize` Differs from `maximumWeight`

### 7.1. A RAM Calculation Easily Got Wrong

Suppose one JVM keeps 40,000 entries averaging 4 KiB payload:

```text
Payload ≈ 40,000 × 4 KiB = 160,000 KiB ≈ 156.25 MiB
```

Across four JVMs holding **the exact same entries**, payload alone reaches:

```text
4 × 156.25 MiB = 625 MiB
```

Excluding object headers, string/key references, cache metadata, allocators, compiler/JVM overhead, GC headroom, and unrelated objects. Caffeine L1 is not shared memory: hot entries are duplicated across instances.

### 7.2. Two Bounding Approaches

`maximumSize(40_000)` only sets an **entry count** budget; if one entry is 2 MiB instead of 4 KiB, actual bytes surge.

`maximumWeight(...)` combined with `weigher` sets a **weight** budget, such as estimated byte cost per entry. Yet weight **is not automatically retained heap size**; it follows whatever formula the app/serializer/weigher defines.

```java
Cache<ProductKey, byte[]> images = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, byte[] bytes) -> Math.max(1, bytes.length))
    .recordStats()
    .build();
```

This example caps roughly **64 MiB of `byte[]` payloads** per the weigher (minimum weight 1), **not total JVM heap at 64 MiB**. Key/value wrappers, metadata, and GC overhead sit outside that figure. Weights are evaluated when entries are created/updated; **they do not auto-recalculate if mutable values are modified internally after `put`**. Hence prefer **immutable** cached values, or replace entries with newly weighed objects.

### 7.3. Bounded Cache Does Not Stabilize Memory If Loading Is Too Fast

Even a bounded cache can cause allocation/GC spikes when loaders:

- Deserialize thousands of huge payloads before caching.
- Build results that fail admission and get discarded immediately.
- Retain futures/queues holding large in-flight results.
- Create massive temporary objects per request.

Bound **concurrent loaders**, reject oversized results upfront, and measure **allocation rate, live heap size, GC pauses, and p99**—not merely post-eviction entry counts.

## 8. Accurate Cache Keys Matter More Than Fancy Eviction Algorithms

A cache library has no idea whether your key truly represents the business entity.

**Wrong:**

```text
key = productId
```

If output varies by tenant, price zone, locale, or permission state, that key causes different contexts to share one value.

**Better (example):**

```text
key = canonicalEncode("product-view", tenantId, locale, productId, schemaVersion)
```

Or use an immutable record as a local cache key:

```java
record ProductKey(
    String tenantId,
    String locale,
    String productId,
    int schemaVersion
) {}
```

Fields used in `equals/hashCode` must remain immutable while the entry lives in cache; records/immutable types fit well. Keys embedding request timestamps or random UUIDs create **one-hit keys**, ruining hit rates even on bounded caches.

**Never cache across permission boundaries**: clean keys help prevent cross-tenant leaks, yet authorization must still run per contract. Never assume `@Cacheable` or Caffeine verifies whether a caller is permitted to read a payload.

## 9. An In-JVM Cache Is Not a Distributed Cache

Suppose four Spring Boot instances sit behind a load balancer, each with Caffeine:

```mermaid
flowchart TD
    Client[Client requests] --> LB[Load balancer]
    LB --> A[JVM A - Caffeine L1]
    LB --> B[JVM B - Caffeine L1]
    LB --> C[JVM C - Caffeine L1]
    LB --> D[JVM D - Caffeine L1]
    A --> DB[(Database)]
    B --> DB
    C --> DB
    D --> DB
```

- Key `P42` can be loaded **four times**, once per JVM, even when `LoadingCache.get` works flawlessly inside each instance.
- `cache.invalidate("P42")` on JVM A never removes `P42` on JVM B.
- Scale-out adds cold JVMs, spiking source QPS and hurting p99 for minutes.
- A newer instance can hold a different version from peers when invalidations or replications lag asynchronously.

This is an **architectural boundary**, not a Caffeine flaw. When shared cached state is needed, add Redis L2:

```mermaid
flowchart TD
    Req[Request] --> L1[Serving JVM's Caffeine L1]
    L1 -->|Miss| L2[Shared Redis L2]
    L2 -->|Miss| DB[(Authoritative source)]
    DB -->|Populate per version/TTL| L2
    L2 -->|Optionally populate L1| L1
```

**Redis L2 does not automatically synchronize every Caffeine L1.** Each tier has independent TTLs, capacities, and invalidations; the application must:

- Enforce deadlines along `L1 → L2 → source`.
- Prevent L1 from keeping stale entries too long when Redis/DB updates.
- Add invalidation events/version guards if contracts require them, or cap TTL/staleness.
- Guard Redis outages with bulkheads/rate limits so full RPS never slams the DB.
- Track per-tier hits/misses with accurate denominators.

### 9.1. Do Not Build Ad-Hoc JVM “Replication” with Fragile Listeners

Broadcasting Pub/Sub messages on key changes helps signal invalidations, yet listeners can disconnect, restart, or drop messages. Plain Redis Pub/Sub **does not provide a durable replayable log by default**. When consistency requires offline recovery, consider durable event streams/outboxes, version-based replay, fallback TTLs, and missed-event recovery.

If every read requires strong consistency, **local caching is usually the wrong default for final decisions**. Separate authoritative decision reads from stale-tolerant reads.

## 10. Spring Cache: Use Abstractions Instead of Hand-Rolled Interception

Spring Cache is not a standalone eviction engine. It offers annotations and `CacheManager`/`Cache` abstractions delegating to a **provider**: local Caffeine, remote Redis, or a custom adapter.

### 10.1. Spring Boot Example with `CaffeineCacheManager`

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration
@EnableCaching
public class LocalCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViews");

        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
        );
        return manager;
    }
}
```

In the service:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#p0", sync = true)
    public ProductView find(ProductKey key) {
        return repository.loadViewOrThrow(key);
    }
}
```

`ProductKey` and `ProductRepository` are application types; add Spring Cache/Caffeine dependencies and matching provider config. Here `ProductKey` is an immutable key containing tenant/id. `#p0` references the first parameter without relying on bytecode parameter-name retention; writing `#key` requires Spring parameter name discovery to be active. Each JVM owns a local `CaffeineCacheManager`.

**Notes on `sync = true`:**

- Requests Spring Cache to synchronize value computation **when supported by the provider**, with restrictions on combining certain annotation attributes.
- With local Caffeine, it coalesces concurrent same-key misses **within one JVM**.
- Not a cluster-wide distributed lock ensuring one DB load across all pods.
- Does not stop stale loaders from overwriting caches after DB updates/invalidations.
- Verify behavior on your exact Spring Cache/`CacheManager` version using concurrent integration tests.

### 10.2. Self-Invocation and Proxies

In standard proxy-based Spring Cache configurations:

```java
@Service
class ProductFacade {
    @Cacheable("productViews")
    public ProductView cachedRead(ProductKey key) {
        return repository.loadViewOrThrow(key);
    }

    public ProductView internalRead(ProductKey key) {
        return cachedRead(key); // Same-object call; proxy is bypassed
    }
}
```

`internalRead` invokes the method on **`this`**, bypassing standard caching advice. Operators may assume caching works while every internal call keeps hitting the DB.

Place cache boundaries on beans invoked **through proxies** or use an explicit cache adapter. Avoid writing custom reflection/interceptors when standard abstractions already suffice.

### 10.3. `@CacheEvict` Must Still Respect DB Commits

When a product price updates:

```text
1. DB transaction updates P42 from v7 to v8.
2. DB COMMIT succeeds.
3. System invalidates P42 across required cache tiers.
4. Next request loads v8 from the appropriate source.
```

Spring `@CacheEvict` declares invalidation on the targeted `CacheManager`; it **never creates an atomic transaction across DB and Redis/Caffeine**, nor does it broadcast eviction to Caffeine on other JVMs.

For stronger correctness, trigger invalidation **after commit**, use durable outboxes when events must not be lost, and add `sourceVersion`/generations or tombstones for deletions. Libraries handle **local eviction**; consistency protocols are architectural responsibilities.

## 11. When Results Are Missing or Loaders Fail

### 11.1. Separate Not-Found from Source Errors

Suppose `P99` does not exist. If every request misses and hits the DB, that causes **cache penetration**. To prevent this, cache a DB-confirmed **negative result** with a short TTL.

```text
Result:
  FOUND(value, sourceVersion)
  NOT_FOUND(confirmedAt)
  ERROR(timeout / unreachable / permission)
```

Only confirmed `FOUND` and `NOT_FOUND` are caching candidates per policy. `ERROR` never means the data does not exist.

### 11.2. `null` and Exceptions Are Not Negative-Caching Policies

Caffeine does not treat `null` as a normal stored value. Returning null or throwing has very different semantics from storing `Optional.empty()` or a sentinel. Repeatedly looking up non-existent IDs without negative caching hammers the source.

Solutions:

- Use a typed value object/sealed result or `Optional` as the cached value where suitable.
- Pick a shorter negative TTL than positive TTL when records can be created later; use a separate cache or per-entry `Expiry` when supported.
- Invalidate negative entries on successful `INSERT` or enforce read-after-write version tokens per contract.
- Never cache timeouts/5xx errors as `NOT_FOUND`; bound retries.
- For deletions, consider **versioned tombstones** to prevent old loaders from resurrecting deleted rows, distinct from ordinary negative caching.

### 11.3. When a Loader Fails

If 100 requests wait on one loader and it times out:

- Callers all receive errors or follow fallbacks.
- Good caching coalesces work, yet **cannot make an unhealthy source healthy**.
- If all callers retry at once after failure, a **retry storm** ensues.

Enforce deadlines, circuit breakers, jitter/backoff, a total-loader bulkhead, and monitor `loadFailureCount`/origin timeouts. Never hold global locks while waiting on sources.

## 12. Atomic Loading Alone Does Not Ensure Post-Invalidation Correctness

A classic scenario:

```mermaid
sequenceDiagram
    participant L as Loader A
    participant DB as Database
    participant W as Writer B
    participant C as Local cache
    L->>DB: Read P42 (v7), slow
    W->>DB: Commit P42=v8
    W->>C: invalidate(P42)
    DB-->>L: Returns stale v7
    L->>C: Publish v7 after invalidate
    Note over C: May serve v7 without version protection
```

`LoadingCache.get` alone cannot fix this. Atomic loaders coordinate **overlapping same-key loads within the cache**; they do not serialize against source transactions and cluster-wide invalidations.

Options:

1. Attach monotonically increasing `sourceVersion` to cached values and enforce **conditional publishing**.
2. Use generations/epochs so stale-generation loaders cannot publish outdated copies.
3. For deleted records, versioned tombstones prevent resurrection.
4. If business rules demand read-your-writes or strong freshness, read from the authoritative source at decision time or verify min-version.
5. Measure rejected stale writes and check **response paths too**: if the cache rejects v7 yet the service still returns v7 to the caller, correctness still breaks.

**Fencing tokens** enforced atomically at targets control stale writers in distributed coordination, yet do not exist by default in Caffeine or Spring Cache. Never bolt on complex distributed locks merely to mask a simpler key/version design flaw.

## 13. Capacity and Real Cost: Comparing DIY vs. Library

Suppose a service handles 12,000 RPS, 80% repeated reads on a hot key set, 25 ms direct source reads, and 0.7 ms local cache hits. Illustrative model:

```text
N = 12,000 req/s
Valid hit rate = 80%
Miss-request rate ≈ 12,000 × (1 − 0.80) = 2,400 req/s

Without cache:
  ~12,000 origin read requests/s if 1 request → 1 read

With cache:
  ~2,400 requests/s needing source load path
  excluding batching, coalescing, refresh, retries, or bypasses
```

This is not a promise that the source sees exactly 2,400 calls/s. Single-flight lowers actual calls; refreshes, retries, and fanout raise them. Measure at the source.

### 13.1. Weigh Operational Costs, Not Just Coding Time

| Cost | DIY Engine | Cache Library |
| --- | --- | --- |
| Initial setup | Zero dependencies, short demo | Learning API, dependency/config |
| Expiry/eviction | Build and test all races yourself | Built-in policies, still configure accurately |
| Concurrency | Custom locks, single-flight, queues | Atomic loading within supported scope |
| Metrics | Manually define hits, misses, evictions | Built-in stats + app/source metrics |
| Memory/GC | Easy to miss bounds/metadata overhead | Size/weight caps, still profile heap |
| Upgrades | Maintain all code and races yourself | Manage version compatibility and dependencies |
| Business correctness | Must design yourself | **Still must design yourself** |
| Scale-out / multi-JVM | Must build custom protocols | Local cache still needs Redis/events/consistency |

A library is an **execution substrate**, not a latency/correctness guarantee. Dependency governance, upgrades, CVEs, licensing, debuggability, and compatibility still require attention.

### 13.2. When Caching Is Unnecessary

When data is read once, or the source already responds nearly instantaneously, a local cache can:

- Increase CPU/heap/GC and complexity with little origin QPS reduction.
- Add miss-path latency for lookup + put.
- Extend stale data lifetimes.

Never adopt a cache library merely because you **can** cache. Formulate a hypothesis first: “Caching key group A lowers p99 or origin QPS by X, within Y memory and Z freshness budget.” Without clear goals and measurements, both `Map` and Caffeine can be the wrong choice.

## 14. Measuring Whether the Library Actually Improved Things

### 14.1. Metrics Across Layers

| Layer | What to Measure | Why |
| --- | --- | --- |
| API | p50/p95/p99, throughput, error rate, stale responses | Are end users actually better off? |
| JVM Cache | Caffeine hits/misses, load success/failure, evictions, entry weights | Is the policy keeping the right working set? |
| JVM | Live heap size, allocations/s, GC pauses, threads/executor queues | Are we trading p99 for prettier hit rates? |
| Redis (if used) | GET latency, network, pools, per-shard memory, replication lag | Is L2 becoming a bottleneck? |
| Source | DB/API calls, p95/p99 latency, CPU/IO, connection utilization | Did the cache truly offload the source? |
| Correctness | Served vs. source version, invalidation lag, expired/stale responses | Never buy speed with wrong data |

### 14.2. Caffeine `CacheStats`

```java
var stats = products.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long loaded = stats.loadSuccessCount();
long failedLoads = stats.loadFailureCount();
long evictions = stats.evictionCount();

double hitRate = (hits + misses == 0)
    ? Double.NaN
    : (double) hits / (hits + misses);
```

Here `products` is a `LoadingCache` configured with `recordStats()`. Stats are **per-cache-instance counters**, not cluster-wide totals or raw SQL counts; loaders can retry or fan out. Dashboards showing only hit rate while hiding provider errors, bypasses, stale hits, and source QPS invite bad conclusions.

Across multiple JVMs, aggregate counters with consistent scope; never average **per-JVM percentages** unweighted when traffic varies. Sum hits and misses over identical windows and categories, or display per-instance metrics to spot load skew.

### 14.3. Controlled Benchmarks

Compare at least four setups:

1. **No cache:** direct source reads with identical workload and network.
2. **Existing DIY cache:** current config, measuring memory and miss duplicates.
3. **Caffeine:** same keys, matching TTL/size/freshness, atomic loader.
4. **Spring Cache + provider:** measure proxy interception overhead and full service path.

Test across phases:

- **Cold:** fresh restart, empty cache.
- **Warm steady-state:** populated working set, stable hit rate.
- **Capacity pressure:** keys exceeding memory budget, continuous eviction.
- **Concurrency:** 100 requests on one key and 10,000 distinct keys.
- **Failures:** loader timeouts, Redis errors, JVM restarts, mid-load invalidation.
- **Freshness:** source v7→v8, min-version checks, or deletes.

Run realistic load tests for API p95/p99 and source QPS, using appropriate microbenchmarks (e.g., **JMH**) only for tiny lookup paths; microbenchmarking an in-JVM `get` **never replaces** end-to-end request, GC, and distributed testing.

## 15. Concurrency Test Example: Only One Local Loader per Key

This test verifies atomic loading **within one JVM**, not cluster-wide single-source-read behavior.

```java
// JUnit sketch: add actual imports, assertions, and cleanup.
AtomicInteger sourceCalls = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch allowLoaderFinish = new CountDownLatch(1);

LoadingCache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(100)
    .build(key -> {
        sourceCalls.incrementAndGet();
        loaderEntered.countDown();
        if (!allowLoaderFinish.await(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("test load timeout");
        }
        return "value:" + key;
    });

ExecutorService pool = Executors.newFixedThreadPool(2);
try {
    Future<String> first = pool.submit(() -> cache.get("P42"));
    assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));

    Future<String> second = pool.submit(() -> cache.get("P42"));
    allowLoaderFinish.countDown();

    assertEquals("value:P42", first.get(2, TimeUnit.SECONDS));
    assertEquals("value:P42", second.get(2, TimeUnit.SECONDS));
    assertEquals(1, sourceCalls.get());
} finally {
    allowLoaderFinish.countDown();
    pool.shutdownNow();
}
```

Test reliability note: in this sketch, the second task **might not have started yet** when the loader is released. Thus `sourceCalls == 1` can PASS even without true overlap. To prove single-flight under genuine concurrent misses, add a latch/barrier confirming the **second caller reached the cache lookup point** before releasing `allowLoaderFinish`, or use suitable test hooks/schedulers.

### 15.1. Do Not Test with Arbitrary `Thread.sleep`

A unit test sleeping 45 real seconds for TTL is slow and flaky. Use controllable tickers/clocks supported by the library, such as `FakeTicker` in the Caffeine testing ecosystem, and verify hits/misses across thresholds. Never build custom scheduler threads just to test expiration when the provider supports virtual time.

### 15.2. Test Correctness Alongside Performance

| Case | Expectation |
| --- | --- |
| 100 threads miss one key in one JVM | Single loader per key within provider scope |
| 100 distinct keys miss concurrently | Global source concurrency cap prevents saturation |
| Negative result | `NOT_FOUND` cached per policy, never conflated with timeouts |
| TTL expiry | Subsequent read reloads or follows refresh contract |
| Value exceeds memory budget | Admission/eviction handles cleanly without in-flight OOM |
| Source error | Caller gets clean error/fallback; no retry storm |
| Old loader spans invalidation | Never returns/writes stale version against contract |
| Instance A invalidates while B still holds entry | Local scope documented; event/version mechanism covers peers |
| Spring self-invocation | Test catches whether proxy was bypassed |
| Redis outage in L1/L2 model | Source connection pool never exhausts |

## 16. When Should You Truly Build Custom Cache Logic?

Not every need maps cleanly onto Caffeine or Spring Cache defaults. **Writing a specialized application layer** can make sense—but **wrap a proven library** instead of building TTL/LRU/locking engines from scratch.

Valid reasons:

- Admission rules based on **miss cost, tenant quotas, security, or domain semantics** beyond standard configs.
- Multi-tier caches needing **version/generation** protocols, tracing, durable invalidation, or race resolution.
- Data groups requiring **value-driven TTLs** and custom read-path validation.
- Reading from dual dependencies with custom fallback plans.
- Schema-specific batch/streaming operations lacking full provider support.

Even then, structure layers cleanly:

```mermaid
flowchart TD
    A[Business service] --> B[Cache facade / adapter]
    B --> C[Key canonicalization + policy / version]
    C --> D[Caffeine local engine]
    C --> E[Shared Redis tier, if needed]
    B --> F[Source loader with deadline/bulkhead]
    B --> G[Observability + invalidation adapter]
```

**Build custom policy and coordination when genuinely needed; reuse the cache engine.** Build an entire engine yourself only when existing providers fail verified requirements, proven by benchmarks, with dedicated engineering capacity to test, profile, and maintain it long-term.

### 16.1. Library Evaluation Checklist

- Does the API support **atomic per-key loading**?
- Do `maximumSize`/`maximumWeight` and eviction fit your key/value profile?
- Do expiration and refresh semantics match requirements?
- How are loader exceptions, nulls/negative results, and async futures handled?
- Does it expose stats and integrate cleanly with API p99 / source QPS instrumentation?
- Does it integrate with Spring Cache/`CacheManager` on your application version?
- Are dependency provenance, licensing, security updates, and compatibility acceptable?
- Do community support, maintenance, and debuggability reduce operational risk?
- Can you inject a fake ticker or test clocks/races deterministically?
- Does a local cache match single-JVM scope or do you also need Redis L2/invalidation?

### 16.2. A Minimal Decision Tree

```text
Small, immutable data with no expiration/eviction?
  ├─ Yes -> A Map/immutable structure may suffice.
  └─ No  ->
      Need local cache with TTL/eviction/loading/concurrency?
        ├─ Yes -> Prefer Caffeine or a suitable JVM cache provider.
        └─ No  -> Verify whether caching is actually needed.

      Spring app needing declarative abstraction?
        └─ Use Spring Cache + provider after verifying scope/proxies.

      Need cache sharing across multiple JVMs?
        └─ Consider Redis/L2 plus invalidation/version rules.

      Have unmet specialized requirements?
        └─ Build an adapter/policy atop an engine; do not rush to rewrite the engine.
```

## 17. Migration Plan: Moving from a Custom Cache to Caffeine

### Step 1 — Document the Existing Contract

Inventory cache keys, value shapes, effective TTLs, eviction behavior, 404 caching rules, invalidations, read-your-writes, and source fallbacks. If legacy code relies on quirks (such as null meaning “checked and absent”), swapping providers silently changes correctness.

### Step 2 — Introduce a Stable Facade

```java
interface ProductCachePort {
    Optional<ProductView> get(ProductKey key);
    void invalidate(ProductKey key);
}
```

Business services depend on `ProductCachePort`, backed initially by the legacy map and later by Caffeine. Clarify semantics explicitly: does `get` load from source? In the snippet above, **the interface should be named/documented specifically** because `get` blurs read-through vs. peek. Clearer design:

```java
interface ProductReadThroughCache {
    Optional<ProductView> loadOrGet(ProductKey key);
    void invalidate(ProductKey key);
}
```

With a clear facade, swapping providers avoids touching callers and reduces miss-semantics confusion.

### Step 3 — Migrate One Namespace or Key Group at a Time

Do not swap every cache at once. Start with a small, low-risk cache matching TTL/key/version/negative policies, and canary it. Avoid writing cross-wise into two live engines concurrently without source/version rules, which causes hard-to-debug staleness.

### Step 4 — Compare Metrics and Keep Rollback Ready

Benchmark the legacy map and Caffeine under identical workloads: API p95/p99, origin QPS, GC/heap, hits/misses, TTL/evictions, errors, and versions. If targets miss, roll back via feature flag/adapter or tuned config—**never pile custom patches on top of the library**.

### Step 5 — Retire Redundant Infrastructure Code

Once accepted, remove hand-rolled cleanup threads, LRU/TTL map code, custom global locks, and duplicate counters **through controlled change management**. Keep only genuine business policies, invalidation/distributed coordination, and observability.

## 18. Runbook When an In-JVM Cache Causes Incidents

| Signal | Likely Root Cause | Investigation / Mitigation |
| --- | --- | --- |
| Heap/GC rising | Oversized values, unbounded cache, in-flight loads | Audit size/weight, allocations, memory profiles; trim admission/loads |
| Origin QPS spikes on restart | Cold L1 across many instances | Stagger rollouts, budgeted prewarm, single-flight/bulkheads |
| Hit rate drops after deploy | Key/schema changed, TTL too short, cold cache | Check key normalization, cache versions, evictions, TTL |
| p99 rises despite high hit rate | GC, locks, executor queues, remote cache latency | Trace hit path, GC pauses, network/pools, wait times |
| 404 persists after create | Wrong negative-cache TTL/invalidation | Invalidate post-commit, shorten TTL, check versions |
| Other instances return stale data | L1 invalidation is not distributed | Verify event delivery, version/read paths, or bypass |
| Redis outage saturates DB | All misses fall back straight to source | Circuit breakers, rate limits, loader bulkheads, deadlines |
| Mass loader timeouts | Failing source or unbounded retries | Cut concurrency, cap retries, trip circuit breaker |
| Excessive key evictions | Working set > budget or bad weights | Tune admission/TTL/capacity from data instead of blindly adding RAM |
| Cache hits return wrong data | Bad keys, stale values, mutable objects | Audit tenant scoping, versions, invalidations, value immutability |

Never run production-wide `invalidateAll` or stretch TTL indefinitely just to rescue a hit-rate chart. Mass invalidation chills the cache and risks stampedes; overly long TTLs serve stale data. When incidents impact critical data, fall back to authoritative sources and fail safely.

## 19. Practice Exercise: Replacing `ConcurrentHashMap` with Caffeine

### 19.1. Context

An application runs a hand-rolled cache:

```text
Map<ProductKey, ProductView> map
No TTL, no max size, separate get/put, no stats.
Database source averages 40 ms/read.
Traffic includes hot key P42, many cold keys, and a group of non-existent keys.
```

Goal: adopt Caffeine to eliminate duplicate loads and bound memory while preserving product freshness. Include at least **two JVMs** when testing local scope.

### 19.2. Steps

1. Baseline old `get/put` across 100 concurrent requests for `P42`; count **actual repository calls**.
2. Switch to `LoadingCache.get` with the same loader timeout; re-run to verify single-flight per JVM.
3. Configure `maximumSize` for the working set, then push key count past budget to observe eviction and heap/GC.
4. Add `expireAfterWrite` with an age ceiling from business rules; measure misses and origin QPS on expiry.
5. Add negative results with a short TTL or separate policy; create a new ID after a 404 to test invalidation.
6. Commit DB v8 while a loader is reading v7; test version guards and API outputs.
7. Enable `recordStats()` and API latency histograms; distinguish cache hit rate from avoided source calls.
8. Boot JVM B: confirm local Caffeine lacks JVM A's entries—not a library bug.
9. If adding Redis L2, simulate outages/cold misses to verify fallback budgets.
10. Compare p95/p99, origin QPS, heap, GC, and correctness against baseline before concluding.

### 19.3. Acceptance Matrix

| Check | Expectation |
| --- | --- |
| Concurrent misses on same key | Within one cache instance, loads coalesce per API contract |
| Concurrent misses on distinct keys | External global source concurrency limit works when needed |
| Memory pressure | Size/weight bounds hold; no OOM from excessive in-flight work |
| TTL | Never serves expired entries per policy; refresh tested if enabled |
| Not found | Never mistakes null/404 for source timeouts |
| Create after 404 | Negative entry invalidated/expired promptly |
| Update/delete | Never serves forbidden revisions or resurrects deleted rows |
| Spring Cache | Proxy interception active; self-invocation caught |
| Multi-JVM | Local scope documented; coordination strategy active if needed |
| Outages | No source retry storms; deadlines, bulkheads, fallbacks hold |
| Observability | Hit/miss/eviction/load stats plus real API p99 and source QPS |

## 20. Common Mistakes

**Mistake 1: “`ConcurrentHashMap` is thread-safe, so `get → DB → put` runs only once.”** Individual calls are safe, not the combined sequence; concurrent threads miss together.

**Mistake 2: “Adding a global `synchronized` equals a cache library.”** Global locks block unrelated keys; TTL, eviction, refresh, and metrics still have to be built manually.

**Mistake 3: “`maximumSize(10_000)` means the cache uses exactly 10,000 × 1 KiB of RAM.”** Value sizes and overhead vary; `maximumSize` is not a byte limit.

**Mistake 4: “`maximumWeight` tracks live heap bytes even after mutating values.”** Weight is app-defined and does not auto-update on internal value mutations.

**Mistake 5: “`refreshAfterWrite` guarantees data is always fresh after the threshold.”** Refresh depends on reads, loaders, executors, and failure handling; enforce explicit freshness contracts.

**Mistake 6: “Caffeine has atomic loading, so no races exist with database updates.”** Stale loaders can still publish/return old copies after invalidation; enforce version/generation guards.

**Mistake 7: “Four JVMs running Caffeine act like four managed Redis replicas.”** Local caches are independent and do not replicate data or handle failover.

**Mistake 8: “`@Cacheable(sync = true)` creates a strong distributed lock.”** Scope depends on provider; never guarantees cluster-wide single load.

**Mistake 9: “Spring Cache abstraction auto-handles TTL, eviction, and DB invalidation.”** Providers execute the cache engine; transactions and business events are application design.

**Mistake 10: “Returning null from a loader caches a negative entry.”** Caffeine does not store null as an ordinary entry; model not-found explicitly.

**Mistake 11: “A high cache hit rate is enough to justify a library.”** Also measure p95/p99, origin QPS, GC/heap, consistency, and error handling.

**Mistake 12: “Using a library eliminates concurrency testing.”** Libraries handle generic mechanics; integration with loaders, timeouts, transactions, and multiple JVMs still needs testing.

**Mistake 13: “Local caches always make requests faster than Redis/DB.”** Huge payloads, GC, or lock contention can worsen p99; measure on real workloads.

**Mistake 14: “Adopting a library requires no dependency management.”** Track versions, compatibility, security updates, lifecycles, and licenses.

## 21. Self-Check Questions

**Q1.** Why are `ConcurrentHashMap.get` and `put` both concurrency-safe, yet `get → repository.load → put` still triggers redundant source reads?

*Hint:* Thread-safe individual steps do not make a multi-step sequence atomic; multiple threads can observe a miss before any value exists.

**Q2.** When can `Map.of` make more sense than Caffeine?

*Hint:* Small, immutable data needing no TTL, eviction, loader, or refresh.

**Q3.** What is the difference between `maximumSize` and `maximumWeight`?

*Hint:* One caps entry count, the other caps total `weigher`-defined weight; neither directly equals physical RAM bytes.

**Q4.** Local Caffeine stops two threads from loading `P42` concurrently in one JVM. When JVMs A and B both miss `P42`, how many source reads can occur?

*Hint:* Each JVM can run its own loader—at least two here without L2 or cluster coordination.

**Q5.** How do `expireAfterWrite` and `refreshAfterWrite` differ?

*Hint:* Expiration removes entries from valid hits by age; refresh triggers reload when eligible while optionally still serving the current value, without guaranteeing immediate freshness.

**Q6.** Why can caching `Optional.empty()` with the same TTL as positive entries keep returning 404 after creating a product?

*Hint:* The negative entry stays valid until expiry; post-`INSERT` invalidation or a tailored negative TTL/freshness policy is needed.

**Q7.** Spring `@Cacheable` skips execution when a service calls its own cacheable method in standard proxy mode. What should you do?

*Hint:* Route calls across a proxy/bean boundary or invoke a cache adapter directly; verify with tests.

**Q8.** If cache library stats report a 95% hit rate, is that enough to conclude origin calls dropped by 95%?

*Hint:* No; refreshes, warmups, bypasses, single-flight, retries, and fanout decouple actual origin calls from cache hits/misses.

**Q9.** In the 40,000 entries × 4 KiB example across four JVMs, roughly how much payload is held if all four retain the same working set?

*Hint:* `156.25 MiB/JVM × 4 = 625 MiB` payload, excluding heap/cache overhead.

**Q10.** A loader reads v7 from a lagging replica, a writer commits v8 and invalidates, and the loader tries to write v7 afterward. Does the cache library handle all of this automatically?

*Hint:* No; enforce versions/generations/tombstones or read from an authoritative source per contract, and guard the response path too.

**Q11.** Why can a test checking `sourceCalls == 1` pass even when two threads never genuinely raced to load?

*Hint:* The second thread may start after the first loader finished; use barriers to guarantee overlap.

**Q12.** An in-JVM cache suffers long GC pauses even though individual lookups are tiny and fast. Which KPIs decide whether to keep Caffeine?

*Hint:* API p95/p99, allocations, live heap, GC pauses, source/Redis QPS, and correctness—never a microbenchmark of `get` alone.

**Q13.** When does wrapping Caffeine in a custom adapter beat writing an LRU+TTL engine yourself?

*Hint:* When you need domain-specific policies/versions/invalidation while delegating generic eviction, concurrency, and expiration mechanics to a library.

## Takeaways

**Never let a `ConcurrentHashMap` gradually morph into a homegrown cache engine of ad-hoc TTLs, LRU lists, global locks, refresh threads, and scattered counters.** When bounded memory, expiration, atomic loading, eviction, stats, or async refreshes are needed, evaluate **Caffeine** or a mature cache provider first. In Spring applications, use **Spring Cache + `CacheManager`** as an appropriate abstraction; `@Cacheable` neither replaces a provider nor creates DB–cache transactions.

In **DATA_CACHING**, use libraries to eliminate infrastructure boilerplate and concurrency hazards, while remembering **the application still owns cache keys, freshness, invalidation, `sourceVersion`, negative caching, deadlines, and fallbacks**. Caffeine lives inside **one JVM**; when data must be shared across instances, pair it deliberately with Redis/multi-tier caching and coordinated invalidation. Prove success with **p95/p99 latency, origin QPS, hits/misses, memory/GC, and version-accurate data**—not merely lines of code deleted or the name of the library chosen.
