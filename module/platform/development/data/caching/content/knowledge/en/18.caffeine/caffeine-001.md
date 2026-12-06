# Role of Caffeine and Local Cache Scope

A Java service often has to read the same data repeatedly: product information, display configuration, category metadata, or computation results that do not change for several seconds. Every read from PostgreSQL or Redis carries a cost: network round-trip, query execution, serialization, and load handling at the source. **Caffeine** is a high-performance caching library for Java that lets you keep values **in the memory of the JVM process itself**, so subsequent reads can retrieve them immediately without going over the network.

Caffeine's strengths lie in **local access speed, memory bounding capabilities, and coordinated loading for the same key within a single instance**. Its equally important limitation: if an application has 20 JVMs, they have **20 independent caches**. Caffeine does not automatically create a distributed cache, does not automatically broadcast invalidations from instance A to B, and does not turn a cached value into data consistent with the database.

The lesson **"Role of Caffeine and Local Cache Scope"** belongs to the **Caffeine** chapter in the **DATA_CACHING** module. The goal of the module is to reduce latency and source load while still controlling correctness, freshness, and capacity; therefore, we will study Caffeine as **a tool within a caching strategy**, alongside cache keys, TTL, eviction, invalidation, cache stampede prevention, Redis, Spring Cache, and operational measurement.

## 1. What Caffeine Is and Is Not

**Caffeine** is a Java library that provides in-memory caches capable of handling concurrent access, eviction and expiration, key-based loading APIs, statistics support, and several refresh mechanisms.

For example, instead of every request path calling:

```text
HTTP request
    -> ProductService
    -> JDBC/JPA
    -> PostgreSQL
```

we can use:

```text
HTTP request
    -> ProductService
    -> Caffeine L1
         | hit  -> return object from the JVM
         | miss -> load from source -> store in Caffeine -> return
```

Keeping a result in cache **does not mean that data becomes the authoritative source**. If product prices, balances, access permissions, or inventory change, the application still must determine when an entry becomes invalid and under what conditions checking at the source is mandatory.

### Core Points

| Question | Answer |
| --- | --- |
| Where does Caffeine run? | Inside the Java process using the library |
| Do instances share a cache? | **No**; each cache instance manages its own state |
| Does a cache hit need to call Redis/DB? | **No**, if the value is in the cache and the read path uses only Caffeine |
| Does Caffeine automatically persist data across restarts? | No; in-memory cache data is lost when the process terminates |
| Does Caffeine automatically synchronize data with the database? | No; the application must have an expiration/invalidation strategy |
| Does Caffeine automatically broadcast invalidations to 20 JVMs? | No |
| Does Caffeine support concurrent loading for the same key? | It provides APIs with key-level coordination **within the scope of a cache instance** |
| Does Caffeine replace Redis in all situations? | No; Redis solves **remote cache sharing** and other distributed needs |
| Can it be used with Spring Cache? | Yes, via the Caffeine cache adapter/manager |
| Is it suitable as the sole store for business data? | No; entries can expire, be evicted, or disappear on restart |

**First takeaway:** Caffeine is an **in-process read accelerator**, not a miniature database and not a cluster-wide consistent system.

## 2. The Real Boundary of a Local Cache

Consider a service running on three independent instances:

```mermaid
flowchart LR
    LB[Load balancer] --> A[API A]
    LB --> B[API B]
    LB --> C[API C]
    A --> CA[(Caffeine A)]
    B --> CB[(Caffeine B)]
    C --> CC[(Caffeine C)]
    A --> DB[(PostgreSQL)]
    B --> DB
    C --> DB
```

Suppose `product:p-42` has been loaded on instance A:

```text
Instance A:
    Caffeine: p-42 -> revision 10    (hit)

Instance B:
    Caffeine: p-42 not present       (miss)

Instance C:
    Caffeine: p-42 -> revision 9     (hit, but may be stale)
```

A request hitting A, B, or C may observe different behavior even when calling the same endpoint. This is **normal for a local cache**, but it is only acceptable if the business contract allows that level of divergence.

### Scope of Operations

- `cache.put(key, value)` on A only updates cache A.
- `cache.invalidate(key)` on A does not delete from cache B or C.
- `cache.invalidateAll()` on A does not clear the caches across a multi-JVM deployment.
- `cache.stats()` on A only reflects operations observed by **that instance/cache**.
- A's TTL/eviction is managed by A's policy and clock/ticker; there is no centralized Caffeine clock for the whole cluster.
- Deploying/restarting A makes A cold; B and C may still be warm.

A single JVM can also create **multiple Caffeine cache instances or cache regions**. They do not automatically share entries just because they use the same library. Even within one JVM, two different caches with the same key remain two independent state regions.

## 3. Where Does Caffeine Fit in the DATA_CACHING Strategy?

Caffeine is commonly called **L1 (level-one cache)** when combined with Redis:

```mermaid
flowchart TD
    Q[API request] --> L1{Caffeine L1 - local JVM}
    L1 -->|Hit| R[Return result]
    L1 -->|Miss| L2{Redis L2 - shared}
    L2 -->|Hit| P[Consider storing a copy in L1]
    P --> R
    L2 -->|Miss| DB[(Authoritative data source)]
    DB --> V[Check version, TTL, and admission]
    V --> L2
    V --> L1
    V --> R
```

This read path is **an application design**, not something Caffeine knows about Redis by default. Caffeine can be used **on its own** if:

- Data is small and read repeatedly within the same instance.
- The staleness window from TTL/local invalidation is acceptable.
- Each instance can reload data from the source at a reasonable cost.
- A shared cache surviving across deployments is not needed.

You can use **Redis alone** if:

- Sharing values across instances matters more than JVM hit latency gains.
- Data changes frequently, making L1 coherence too complex.
- Application heap is constrained or values are large.
- Centralized cache management is needed without duplicating copies.

And you can use **Caffeine + Redis** when both benefits are significant, provided you have thoroughly designed **lookup, admission, TTL, invalidation, versioning, and failure policy**.

## 4. What Costs Does a JVM Cache Hit Save?

With a Caffeine cache hit, the application typically avoids:

1. A database query or upstream service call.
2. A Redis or HTTP round-trip if the local cache sits in front of those services.
3. Serialization/deserialization of remote results when the Java value is already in the heap.
4. Some contention on connection pools, network, and backend CPU.
5. Certain latency spikes when the backend is temporarily slow.

However, a local cache **is not free**:

- Consumes heap and adds garbage collection pressure.
- Costs time to hash/compare keys and read concurrent structures.
- Incurs computation or synchronization costs during load, expiration, refresh, and invalidation.
- Requires observing/tuning policies and handling staleness.
- Can cause each instance to hold a different copy.

### Quantitative Latency Example

Suppose an endpoint has the following hypothetical processing paths:

| Data path | End-to-end branch latency (illustrative) |
| --- | ---: |
| Caffeine hit | 0.2 ms |
| Caffeine miss, Redis hit | 2 ms |
| Miss in both Caffeine and Redis, DB query | 40 ms |

Given 10,000 requests with an 85% L1 hit rate, and among the 15% L1 misses a 90% L2 hit rate:

\[
H_{\text{end-to-end}}
=0.85+(1-0.85)\times0.90
=0.985
\]

Correspondingly:

```text
8,500 requests -> Caffeine hit
1,350 requests -> Redis hit after L1 miss
  150 requests -> must proceed to source
```

Estimated average latency:

\[
E[L]\approx0.85(0.2)+0.135(2)+0.015(40)
=1.04\text{ ms}
\]

This is a **hypothetical calculation**, not a benchmark. Here, the Redis hit rate is **conditional on the requests reaching Redis**, so you must not directly add 85% and 90%. And **you cannot compute p95/p99** from this average formula: when the DB is overloaded, even a small miss rate can drive p99 sharply higher.

## 5. What Types of Data Fit Caffeine Well?

| Data type | Suitability | Rationale and conditions |
| --- | --- | --- |
| Small product card, read hundreds of times/s on one JVM | **High** | Avoids many Redis/DB GETs with little heap |
| Nearly immutable configuration metadata | **High**, if versioned | Must handle config updates in a timely manner |
| Rarely changing code/name catalogs | **Fairly high** | Small values, good reuse frequency |
| CPU-heavy computation results, pure by key | **High**, if properly scoped | Avoids recomputation; must have memory bounds |
| Large product detail, rarely re-read per node | **Selective** | L1 easily consumes heap; Redis or projection may be better |
| 20 MiB report, rarely accessed | **Usually low** | Consider snapshots/object storage/pagination |
| Displayed reference price | **Conditional** | Needs TTL and invalidation within freshness SLO |
| Final checkout price | **Not as final source of truth** | Verify authoritative price/quote |
| Inventory for stock deduction | **Not as final source of truth** | Requires conditional DB operation/transaction |
| Access permissions requiring immediate revocation | **Very cautious** | Cache must not bypass authorization policy |
| Negative `NOT_FOUND` result | **Conditional** | Short TTL, tenant-scoped, do not turn errors into absence |

**Do not pick Caffeine solely because the data is small.** A 1 KiB key read once a day has no reuse benefit. You must consider **per-instance re-reads**, not just cluster-wide reads.

## 6. Getting Started with Caffeine's `Cache<K,V>` API

In Java, `Cache<K,V>` fits when the application wants explicit control over when to load/write and does not need a single fixed loader for the whole cache.

Practical example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.UUID;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductCard(UUID productId, String name, long priceMinor) {}

class ProductCardCache {
    private final ProductRepository repository;

    private final Cache<ProductKey, ProductCard> cache =
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    ProductCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    ProductCard find(UUID tenantId, UUID productId) {
        ProductKey key = new ProductKey(tenantId, productId);

        return cache.get(key, k ->
            repository.findCard(k.tenantId(), k.productId())
                .orElseThrow(ProductNotFoundException::new));
    }

    void invalidate(UUID tenantId, UUID productId) {
        cache.invalidate(new ProductKey(tenantId, productId));
    }
}
```

This hypothetical snippet assumes `ProductRepository`, `ProductNotFoundException`, and caller-side authorization are defined. It demonstrates:

- The key uses an immutable `record ProductKey` containing both **tenantId** and **productId**.
- `maximumSize(20_000)` bounds the entry count near the configured limit, preventing unbounded growth.
- `expireAfterWrite(20s)` sets an age limit from Caffeine's write/update time.
- `cache.get(key, mappingFunction)` returns the cached value or computes it when no valid entry exists.
- `invalidate(key)` removes the entry **on this instance**.

### Basic Operations

| API | Role | Notes |
| --- | --- | --- |
| `getIfPresent(key)` | Look up without invoking a loader | Returns `null` when absent; do not confuse with business `NOT_FOUND` |
| `get(key, mappingFunction)` | Get or compute value by key on miss | Coordinates same-key loads within the cache instance |
| `put(key, value)` | Insert a value into the cache | Does not automatically compare business versions |
| `invalidate(key)` | Remove a single entry | Only on the calling cache instance |
| `invalidateAll()` | Remove all entries from this cache | Watch out for cold miss storms |
| `asMap()` | `ConcurrentMap` view for atomic per-key operations | Does not extend atomicity to Redis or other instances |
| `estimatedSize()` | Approximate entry count | Not actual bytes or a strictly exact snapshot |
| `stats()` | Read statistics if `recordStats()` is enabled | Statistics apply only to this cache instance |

### Why Prefer `cache.get(key, mappingFunction)`?

Manual code:

```java
ProductCard value = cache.getIfPresent(key);
if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}
```

can cause **two threads to both observe a miss and both call the DB**. With Caffeine, using `get(key, loader)` **coordinates computation for the same key** within a cache instance, reducing duplicate loads. However:

- If the loader is very slow, requests for the same key may wait, so source timeouts/limits are needed.
- If the loader throws an exception, the call does not turn the error into a cache hit; the caller must handle retry/fallback.
- If the loader returns `null`, Caffeine does not store a null value as a normal positive entry.
- Only calls going through **the same cache instance** benefit from this coalescing.
- With 20 JVMs, there can still be 20 concurrent loaders for the same key when all miss together.

## 7. `LoadingCache`: A Unified Loader for a Cache Region

If every entry in a region is loaded the same way, `LoadingCache<K,V>` lets you define the loader at cache creation time:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductCard> productCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build(key -> repository.loadCard(key.tenantId(), key.productId()));

ProductCard card = productCache.get(new ProductKey(tenantId, productId));
```

`LoadingCache` is suitable when:

- The key has enough information for the loader to fetch the right data.
- The loader is centralized, easy to test, and has a clear error policy.
- Automatic loading on miss or refresh via the corresponding API is beneficial.

Do not pass a **permission-sensitive actor** into the loader via a global variable or `ThreadLocal` and skip authorization on cache hits. A `get` hit can return an object without running the loader, so permissions must be checked **before the lookup path** and the key must reflect all dimensions affecting the value.

### When to Use `AsyncLoadingCache`?

For some I/O-heavy applications, you can consider an asynchronously loaded cache:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.CompletableFuture;

AsyncLoadingCache<ProductKey, ProductCard> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadCard(key.tenantId(), key.productId()),
                executor));

CompletableFuture<ProductCard> cardFuture = asyncCache.get(
    new ProductKey(tenantId, productId));
```

This example uses the executor passed by Caffeine to the loader. **Do not assume async automatically makes the DB faster.** If the underlying loader is still blocking JDBC, it **occupies a thread** from the executor. You must ensure:

- The executor has adequate capacity, a bounded queue, and a rejection policy.
- There is an overall request timeout.
- When a caller cancels waiting, whether the background task continues and at what cost.
- When multiple instances miss simultaneously, the source is still protected.
- The common executor is not abused for heavy blocking tasks when the application runs other workloads.

Async cache is an **execution model** choice, not a distributed mechanism or a fresher-data guarantee.

## 8. Caffeine Is Not a Persistent Store

Keeping objects in the heap has consequences:

```text
Process start -> cache cold
First request -> load and warm
Subsequent requests -> hit while entry remains valid
Process restart/kill -> cache disappears
New process start -> cold again
```

This is usually desirable because a true cache is **rebuildable from the source**. However, during bulk deployments, all new JVMs start cold, which can cause a load spike on the DB/Redis.

### Operational Handling

- Roll out deployments in batches rather than restarting all instances at once when source capacity is limited.
- Prewarm **a genuinely hot subset of keys**, rather than scanning the entire database into the heap.
- Limit concurrent source loads and apply backoff during overload.
- Monitor **cache warmup duration**, post-deploy L1 hit rate, and Redis/DB QPS.
- Do not rely on Caffeine as the sole store for **critical sessions, balances, business quotas, or payment states**.

**Do not add manual persistence to a cache just to simulate a database** if the problem actually requires durable storage; use the proper data store and redefine the cache's role.

## 9. TTL and Expiration in Caffeine

Two easily confused policies:

| Policy | General behavior | Risks to consider |
| --- | --- | --- |
| `expireAfterWrite(T)` | Entry expires after an interval from the relevant write/update | Can serve stale data for up to T since write, barring invalidation |
| `expireAfterAccess(T)` | Entry expires if not accessed within interval T | Very hot keys can stay alive indefinitely without source revalidation |
| `expireAfter(Expiry)` | Variable expiration policy per entry/read/update, when needed | More complex; must verify semantics and measure |
| `refreshAfterWrite(T)` | After threshold T, entry becomes **eligible** for refresh via appropriate loader | Not synonymous with expiration or a guarantee of timely refresh |

### Timeline Comparison

With `expireAfterWrite(30s)`:

```text
T=0  put product rev=10
T=5  get -> hit
T=20 get -> hit
T=30 entry expires per policy; subsequent get must reload
```

With `expireAfterAccess(30s)`:

```text
T=0  put product rev=10
T=20 get -> hit, inactivity window resets
T=40 get -> hit, continues extending cache lifetime
T=60 get -> may still hit rev=10
```

**If a product changes at the source without invalidation**, a hot key using `expireAfterAccess` can stay stale for a very long time. Do not use it as a standalone hard freshness mechanism for data requiring timely updates.

### Expiration vs. Eviction

- **Expiration** is based on an entry's time condition.
- **Eviction** can remove an entry before its TTL when the cache approaches its capacity limit.
- **Invalidation** is an explicit removal by the application due to source data changes or another rule.
- **Refresh** proactively loads fresh data and may replace a still-valid value.

**TTL does not guarantee a key stays resident until expiration.** It can still be evicted; and the local cache can be completely wiped on JVM restart.

## 10. Early Refresh Is Not a Hard Data Deadline

Caffeine supports `refreshAfterWrite` on eligible loading caches, allowing a new value to be fetched **before the entry is forced to expire**. Example:

```java
LoadingCache<ProductKey, ProductCard> cache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> repository.loadCard(key.tenantId(), key.productId()));
```

Key distinctions:

1. After 20 seconds, an access can **trigger a refresh**.
2. `refreshAfterWrite` **is not a timer that automatically runs at second 20**; standard refresh is triggered by access.
3. While refreshing, Caffeine may return the existing entry per loading cache semantics if it is still permitted.
4. Once expired, the old entry is no longer served as a valid cache hit under the policy.
5. If refresh fails, the serving policy for the entry must be understood properly; **never assume refresh always succeeds**.
6. A successful refresh updates the entry and its associated timestamps, but **only truly refreshes from the source** if the loader actually reads/verifies sufficiently fresh data.

### Hard Deadlines Must Follow the Source Version Across Tiers

If Caffeine L1 loads from Redis L2 a value validated at the source 55 seconds ago and sets L1 TTL=20 seconds, L1 could hold that value **past 60 seconds from source validation**.

The solution is to carry metadata:

```json
{
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Backpack"
  }
}
```

L1 must enforce `hardExpiresAt` per the contract or cap the remaining TTL to the deadline, never resetting the hard deadline just because it copied from L2. And **a short cache age does not guarantee the current source version** if the reader loaded from a lagging replica or the source changed right after validation.

## 11. Caffeine Memory: Entry Count Differs from Actual Bytes

Caffeine resides in the application heap, so budgeting must account for **object footprint**, cache metadata, transient allocations, and GC.

### `maximumSize`

```java
Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .build();
```

Configures a policy-level capacity limit by **entry count**. It does not know whether 50,000 entries are 200 bytes or 100 KiB per value. If sizes vary widely, using `maximumSize` alone can cause memory pressure.

### `maximumWeight` and `weigher`

```java
record WeightedProduct(ProductCard value, long estimatedHeapBytes) {}

Cache<ProductKey, WeightedProduct> cache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, WeightedProduct entry) -> {
        long estimate = entry.estimatedHeapBytes() + 128;
        return (int) Math.max(1L, Math.min(estimate, Integer.MAX_VALUE));
    })
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

**This enforces a budget using application-estimated weights**, not an automatic exact heap-measurement mechanism. The added 128 bytes for key/overhead in the example is purely illustrative and must be calibrated with a profiler/heap dump.

Important notes:

- `maximumWeight` caps the total weight reported by `weigher`; it **does not guarantee RSS/heap grows by exactly that limit**.
- Keys, cache nodes, object graphs, GC, and temporary copies consume extra memory.
- `weigher` is typically computed when an entry is created/updated and does not automatically reflect subsequent mutations of a **mutable object**.
- A very large value can be deserialized/allocated **before** admission/eviction handles it, so a **per-entry size cap** and source checks are needed.
- Scaling out instances increases total cluster Caffeine memory proportionally to the number of replicas.

### Keep Values Immutable

If a cache stores a mutable `List<Product>`, external code could modify the list without calling `put`. Then:

- Two requests could observe unexpected changes within the same JVM.
- The previously computed weight no longer reflects the true size.
- Business logic can break due to shared mutable object state.

Prefer **immutable records/DTOs, defensive copies** when needed, and never return raw mutable objects that callers can alter.

## 12. Estimating Memory Across Multiple Instances

Suppose:

```text
16 API JVMs
Each JVM holds 25,000 product cards
Estimated total heap per entry (value + key + overhead): 2 KiB
```

Then:

\[
B_{\text{L1 per JVM}}
\approx25,000\times2\text{ KiB}
=50,000\text{ KiB}
\approx48.8\text{ MiB}
\]

\[
B_{\text{L1 cluster}}
\approx16\times48.8
\approx781.3\text{ MiB}
\]

This is an **estimate of resident memory**, not peak total heap consumption. Headroom must be reserved for GC, temporary objects, request buffers, and service structures across **the entire application**.

### When Autoscaling from 16 to 32 JVMs

If each instance still keeps 25,000 entries, the nominal replicated budget rises from about 781 MiB to about 1.56 GiB. In practice, when fixed traffic is spread across more JVMs:

- Each key may be re-read less frequently per instance.
- L1 hit rate may drop.
- Cold loads/refreshes may increase.
- Total RAM spent on redundant copies can grow.

Therefore, measure **per-JVM local reuse** before choosing entry counts/weights; do not infer from cluster-wide hotness that every JVM needs the same working set.

## 13. How Local Caffeine and Shared Redis Differ in Sharing Scope

| Criterion | Local Caffeine | Shared Redis |
| --- | --- | --- |
| Cache hit | Reads object inside JVM | Network GET to Redis |
| Latency | Typically low, no network | Includes network/server/deserialization |
| Memory | Heap of each JVM | Redis RAM, plus replication/allocator overhead |
| Do instances hold the same value? | Can hold **a separate copy per JVM** | One logical key shared across the cluster |
| API restart | Local cache is lost | Redis can retain valid data |
| Eviction | Inside JVM per Caffeine policy | Redis `maxmemory`/eviction policy/TTL |
| Deleting a key | Only on the calling instance | Deletes logical key in Redis per topology |
| Updating other Caffeine replicas | Not automatic | Does not replace L1 fan-out |
| Cache stampede | Single-flight reduces load **within one JVM** | Shared misses can still trigger multiple loaders |
| Hot key | JVMs absorb load via local hits | A single slot/shard can become a hot spot |
| Consistency with DB | Application must design it | Application still must design it |

Crucial point: **shared Redis does not mean always returning the current PostgreSQL version.** During the commit → invalidation window, Redis can still return stale data. With Caffeine, nodes can also miss invalidations or have independent TTLs.

**Caffeine does not always require Redis** in every service. Using the fewest tiers that meet the SLO simplifies operations and consistency.

## 14. Integrating Caffeine with Spring Cache

Spring Cache provides the `@Cacheable`, `@CachePut`, and `@CacheEvict` abstractions; Caffeine integrates via `CaffeineCacheManager`.

Configuration example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LocalCacheConfiguration {

    @Bean("productLocalCacheManager")
    CacheManager productLocalCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummaryL1");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats());

        return manager;
    }
}
```

This configuration creates a **cache region inside the JVM running the application context**. If the same application runs on 10 instances, each instance has its own `productSummaryL1` region.

A read service:

```java
@Service
class CachedProductReader {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "productLocalCacheManager",
        cacheNames = "productSummaryL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductCard find(UUID tenantId, UUID productId) {
        return repository.findCard(tenantId, productId).orElse(null);
    }
}
```

These Java snippets are **illustrative templates** requiring project-specific imports, constructor/dependency injection, repository implementation, and `@EnableCaching` or auto-configuration. Returning `null` on not-found in this example **does not establish negative caching**; caching negative results requires defining a dedicated sentinel, TTL, and authorization scope.

### Spring Proxy Pitfalls

1. `@Cacheable` only takes effect when calls go through Spring's **cache interceptor/proxy**. **Self-invocation** from another method in the same bean can bypass the interceptor.
2. On a hit, the body of `find(...)` **does not execute**. If authorization lives inside the method body, a cache hit can bypass permission checks.
3. `@Cacheable(sync = true)` requests synchronized loading for the same key **according to the provider's capability**; it does not create a distributed lock across JVMs.
4. `@CachePut` writes a result via the cache operation; it **does not compare `sourceRevision`** or block stale overwrites.
5. `@CacheEvict` in the same service only affects the corresponding cache on **the executing instance**.
6. `@Transactional` does not automatically share snapshots with the local cache or commit atomically with the DB.
7. Configuring multiple `CacheManager` beans does not automatically create a full **Caffeine L1 → Redis L2 → DB** pipeline with promotion and invalidation.

## 15. Authorization Checks Must Run Before Cache Hits

A safe design separates responsibilities:

- **Business facade:** authenticates and verifies the actor's read permission.
- **Cached reader:** only fetches scoped values.
- **Repository:** always filters by tenant and protects the source.

```java
@Service
class ProductQueryFacade {
    private final ProductAuthorization authorization;
    private final CachedProductReader reader;

    ProductCard read(UserPrincipal actor, UUID tenantId, UUID productId) {
        authorization.assertCanRead(actor, tenantId, productId);
        return reader.find(tenantId, productId);
    }
}
```

In this example, `authorization.assertCanRead(...)` runs **before** calling the cached reader, even when the result is a cache hit. If the value depends directly on the role/actor, `tenantId` and `productId` alone in the key may not suffice; include any dimensions affecting the result or avoid sharing the value that way.

**A fast cache hit returning cross-tenant data is a security bug.** Never trade away key scoping or authorization checks for a higher hit rate.

## 16. Invalidation After Source Changes

A common cache-aside flow:

```text
GET:
    cache hit -> return
    cache miss -> read DB -> cache put -> return

UPDATE:
    modify DB in transaction
    COMMIT
    invalidate affected cache keys
```

If you invalidate before the DB commits, a reader might cache-miss, read the **uncommitted/old** DB state, and put the stale value back before the transaction commits. Therefore, **post-commit invalidation** is typically required, accounting for races.

### Post-Commit Event Example

```java
public record ProductChanged(UUID tenantId, UUID productId,
                             long revision) {}

@Component
class LocalProductInvalidator {
    private final CacheManager productLocalCacheManager;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void handle(ProductChanged event) {
        var cache = productLocalCacheManager.getCache("productSummaryL1");
        if (cache != null) {
            String key = event.tenantId() + ":" + event.productId();
            cache.evict(key);
        }
    }
}
```

This is an **example for one cache instance in the JVM running the listener**, not a broadcast to other nodes. The key constructed in the listener must **match exactly** the `@Cacheable` key (in production, use a centralized key builder/namespace). The event must actually be published within the appropriate transaction and the listener properly registered.

**An in-memory post-commit event is not a durable message.** If the process crashes after DB commit but before the listener runs, the invalidation can be lost. When reliability is needed, consider a transactional outbox or an event pipeline with retries and idempotency.

### Multi-Instance Challenge

```mermaid
sequenceDiagram
    participant W as Writer JVM A
    participant DB as PostgreSQL
    participant A as Caffeine A
    participant B as Caffeine B
    participant C as Caffeine C
    W->>DB: UPDATE rev10->11; COMMIT
    W->>A: invalidate local key
    Note over B,C: Do not automatically receive invalidation
    B->>B: GET rev10 if still in local cache
    C->>C: GET rev10 if still in local cache
```

To reflect changes on B and C, you can:

- Set a **short L1 TTL**, accepting a bounded staleness window.
- Broadcast **fan-out invalidations** to every instance holding the cache.
- Check **generation/revision** before accepting a local hit if required.
- Move certain data types to **shared Redis** or read the source directly.
- Use **hard deadlines** and reconciliation when an instance misses events.

If using Kafka and all instances share **one consumer group**, each partition record is typically delivered to only one member and **is not broadcast to all JVMs**. Redis Pub/Sub can deliver in real time, but offline subscribers can miss messages. Any fan-out mechanism must have **delivery and recovery semantics** matching the freshness SLO.

## 17. Local Cache Is Not Part of the Database Transaction Snapshot

A `@Transactional` method can read from Caffeine, but Caffeine does not participate in PostgreSQL's isolation level.

Example:

```text
T0 Caffeine product price rev10 = 250000
T1 BEGIN transaction
T2 UPDATE DB price=240000, rev11 (not yet COMMITted)
T3 Inside transaction, call @Cacheable to read product
T4 Caffeine hits rev10 -> returns price 250000
T5 Billing logic computes using stale data
```

**Database read-your-writes does not automatically propagate to the cache.** If logic needs recently modified data or enforces transactional invariants, use managed entities/repositories and proper versioning/locking at the source.

Conversely, **do not write uncommitted data to a shared cache** for other requests to read: if the transaction rolls back, the cache may retain data that was never committed. Even with a per-JVM Caffeine cache, the same process serves other concurrent requests/transactions, so the risk still exists.

**Design guideline:** caching is suitable for display/reference data; locking prices, updating balances, and deducting inventory must rely on conditional checks at the authoritative source.

## 18. Races and the Stale Overwrite Problem

Caffeine provides atomic per-key coordination **within a single instance**, but that does not automatically enforce business revision ordering across multiple loaders or delayed events.

```mermaid
sequenceDiagram
    participant R1 as Slow Reader
    participant DB as Database
    participant W as Writer
    participant C as Caffeine
    R1->>DB: Read rev10
    DB-->>R1: rev10
    W->>DB: COMMIT rev11
    W->>C: invalidate key
    R1->>C: put rev10 after invalidation
    Note over C: Stale data can resurrect
```

Why does this happen? After `invalidate`, the key can be empty. An in-flight task that read the old version earlier can still call `put`, causing subsequent requests to hit the stale version until its TTL expires.

### Blocking Lower-Revision Puts When an Entry Currently Exists

A pattern using `asMap().compute`:

```java
record VersionedProduct(long revision, ProductCard value) {}

void putIfNewer(Cache<ProductKey, VersionedProduct> cache,
                ProductKey key, VersionedProduct candidate) {

    cache.asMap().compute(key, (ignored, current) -> {
        if (current != null && candidate.revision() <= current.revision()) {
            return current;
        }
        return candidate;
    });
}
```

This per-key computation prevents a lower-revision candidate from overwriting **a newer entry currently present in that cache instance**.

However, note:

1. If the key was deleted/expired/evicted, `current == null`; the cache may not know it previously saw revision 11.
2. Caffeine on A does not know the revision held on B.
3. If a new DB commit has not been delivered via an event, the local cache does not know a newer revision exists.
4. A read from a lagging replica can be stale even if freshly loaded.
5. If two payloads have the same revision but differ, the versioning/aggregate contract is incomplete.

If the requirement is never to regress **after invalidation** within a given window, you need a **version floor, tombstone, or generation** with appropriate retention and durable storage, plus atomic compare-and-write logic. A single-JVM mechanism does not solve cluster-wide distributed races.

## 19. Local Single-Flight Differs from Distributed Coordination

One advantage of Caffeine is coalescing loads by key within the same cache instance:

```text
JVM A:
  Request 1 misses k -> loader
  Request 2 misses k -> joins load
  Request 3 misses k -> joins load

JVM B:
  Request 4 misses k -> separate loader (not shared with JVM A)
```

With 20 JVMs, local single-flight can collapse hundreds of requests/instance down to **one load/instance**, but overall there can still be **20 DB loads for the same key**.

Additional options:

| Bottleneck | Options worth considering |
| --- | --- |
| Many threads in **one JVM** missing together | `cache.get(key, loader)`, bounded loader |
| Many JVMs missing the same key | Shared Redis L2, distributed single-flight when needed |
| A Redis hot key with **very high hit rate** | Caffeine L1, smaller payload, CDN where appropriate |
| Many keys expiring simultaneously | TTL jitter and bounded refresh scheduling |
| DB overloaded when Redis is unavailable | Bulkhead, semaphore, bounded queue, timeouts, rate limits |
| Stale loader finishing after newer loader | Source revision + CAS/fencing, handle stale fill |

**A distributed lock does not turn Caffeine into a distributed cache.** It only coordinates a critical section; you still must handle lock TTL, owner tokens, stalled workers, and correctness on retries.

## 20. Hot Keys: Where Caffeine Shines Most

Suppose a small catalog entry is read 12,000 times/second across **24 API JVMs**. Without L1, if every read hits Redis:

```text
Redis GET: ~12,000/s
```

If Caffeine L1 achieves a 98% hit rate **on this request set**:

\[
Q_{\text{Redis}}\approx12,000\times(1-0.98)=240/s
\]

L1 can nominally eliminate **11,760 Redis GETs/s**, excluding refreshes, invalidations, and other operations. This is a massive impact when Redis is CPU- or network-bound.

However:

- A hot key across 24 JVMs creates **24 replicas**.
- If the product changes, 24 JVMs can hold different revisions without fan-out invalidation.
- If all L1 caches expire simultaneously and Redis misses as well, load can still surge to the source.
- If values are large, local copies can trigger heap/GC pressure.
- With `expireAfterAccess`, a hot key can continue hitting for a long time even after the source changes.

**Hot-key protection must balance both performance and freshness.** Raising L1 hit rate must not slow down propagation of important updates.

## 21. Negative Caching and Source Errors

A nonexistent product may be queried repeatedly. Caffeine does not store `null` as a normal positive entry via `get(key, loader)`. If you want negative caching, design a value explicitly representing that state:

```java
sealed interface ProductLookup
    permits FoundProduct, MissingProduct {}

record FoundProduct(ProductCard value) implements ProductLookup {}
record MissingProduct() implements ProductLookup {}
```

Then cache `ProductLookup` with its own appropriate policy. Do not misuse negative caching:

- `NOT_FOUND` must be confirmed by an authoritative source within tenant/visibility scope.
- `FORBIDDEN` must never be turned into a shared `NOT_FOUND` marker unconditionally.
- Timeouts, DB errors, and lagging replicas **do not mean non-existence**.
- After `CREATE`, negative markers need invalidation or a short TTL.
- A reader that observed absence before `CREATE` might populate a negative marker after invalidation; accept bounded staleness or use generation/versioning if needed.
- If clients query millions of random IDs, caching every negative entry causes **cardinality explosion**; use admission control/rate limiting.

**Caffeine cache error ≠ source business NOT_FOUND.** When a loader throws an exception, the API path should classify the source error and retry conditions instead of defaulting to "not found".

## 22. Spring `@Cacheable(sync = true)` and Synchronization Limits

In Spring Cache, you can write:

```java
@Cacheable(
    cacheManager = "productLocalCacheManager",
    cacheNames = "productSummaryL1",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

`sync=true` hints Spring to coordinate concurrent computations for the same key via the cache provider's mechanism. However:

- Effectiveness depends on **the actual provider and configuration**.
- It **does not mean** a distributed lock across all 24 JVMs.
- It **does not guarantee** the loaded value is the latest from the source.
- It does not replace authorization or properly scoped tenant keys.
- It does not automatically bound total source QPS when many distinct keys miss simultaneously.
- Spring has restrictions on certain attribute/operation combinations when `sync=true` is used; check your specific version rather than combining options out of habit.

You should also never put `@Cacheable` on a method that performs **business side effects**. If a hit skips the method, the side effect will not run, causing logic bugs. Only cache read/computation functions with a clear **memoization contract**.

## 23. Operating Caffeine: Evictions, Stats, and Alerts

After enabling `recordStats()`, you can read statistics:

```java
var stats = cache.stats();

double hitRate = stats.hitRate();
double missRate = stats.missRate();
long evictions = stats.evictionCount();
long estimatedEntries = cache.estimatedSize();
```

When using `CacheStats`, these quantities are **statistics for the running cache instance**, not cluster-wide hit rates. Furthermore, stats have specific semantics: not every `put`, `invalidate`, or workload at another tier is counted as a single request load.

### What to Monitor?

| Group | Metrics | Meaning |
| --- | --- | --- |
| Cache performance | Hit/miss rate per instance/region | Is L1 genuinely serving many requests? |
| Cache source load | Load success/failure, load duration | Are slow or failing loaders inflating p99? |
| Cache capacity | Estimated size, estimated total weight, eviction count | Exceeding budget/admission or heavy eviction? |
| JVM | Heap used/committed/max, allocation rate, GC pauses | Is the local cache causing memory pressure? |
| Redis L2 | GET/s, network bytes, latency | Is L1 actually offloading Redis? |
| Database | Query QPS, pool utilization, p99 query | Does reducing misses improve source health? |
| Correctness | Stale-read/version gap, commit-to-visible | Are local hits returning expired versions? |
| Invalidation | Event delivery lag, local eviction on change | Are any nodes missing or lagging on events? |
| Operations | Post-deploy warmup time, rejected admissions | Is the cache retaining the right working set? |

In Caffeine, **`estimatedSize()` is an approximate entry count**, not bytes. If using `maximumWeight`, instrument total weight/heap footprint appropriately; do not assume `CacheStats` provides an exact heap memory measurement.

### Diagnosing a Low Hit Rate

Possible causes:

- Overly fragmented keys: identical results whose keys include unnecessary timestamps/random IDs.
- TTL too short relative to reuse cycle.
- Working set larger than budget.
- Traffic spread across too many JVMs, with little per-JVM key reuse.
- Overly frequent invalidations.
- Cold/single-use keys polluting the cache.
- Too many large values evicting hot entries.

Do not blindly raise `maximumSize` when hit rate is low; identify the root cause and measure **the cost per hit saved**.

## 24. Sizing Memory by Working Set Instead of Guessing

Suppose:

```text
JVM heap max:              1 GiB
Used by business logic,
request buffers, libs:     600 MiB at peak
Trial budget for L1:       64 MiB weight
JVM count:                 20
```

Cluster-wide logical L1 weight budget:

\[
20\times64\text{ MiB}=1,280\text{ MiB}\approx1.25\text{ GiB}
\]

However, **64 MiB of weight does not equal 64 MiB of actual heap**, and **1.25 GiB cluster-wide** does not tell you whether each JVM has enough headroom for GC or traffic spikes.

A practical sizing process:

1. Capture actual heap object/key size distributions, not just JSON byte lengths.
2. Collect per-instance access traces to identify high-reuse keys.
3. Trial weight budgets such as 16/32/64/128 MiB.
4. Measure incremental hit rate gains, Redis GET reduction, source QPS, and API p99.
5. Watch GC, allocations, and memory peaks.
6. Choose a budget that meets performance goals **without causing OOM/GC issues or exceeding the staleness SLO**.
7. Re-evaluate after scaling instances, changing serializers/DTOs, or shifting traffic patterns.

**Marginal returns** typically diminish: going from 16 to 32 MiB may yield many hits; going from 64 to 128 MiB may mostly retain cold keys. Budget from workload data rather than assuming more RAM is always better.

## 25. Testing the Boundaries of a Local Cache

A strong test suite proves Caffeine works **within its intended scope**, not merely "call twice and see 1 DB query".

| Scenario | Expected verification |
| --- | --- |
| Two requests for same key in one JVM | Valid cache hit/coalescing; loader not called redundantly |
| Two JVMs missing the same key | Each JVM may load independently; do not assume global single-flight |
| One JVM calls `invalidate(key)` | Other JVMs do not automatically lose the entry |
| JVM restart | Caffeine starts cold with a valid reload path |
| 10,000 hot keys exceeding `maximumSize` | Policy-driven eviction; heap and source QPS stay within limits |
| One very large value | Per-entry admission/weight prevents heap exhaustion |
| Mutable value modified by caller | Immutable/defensive-copy design prevents corrupting shared cache |
| `expireAfterWrite` before/after deadline | Hits before deadline, reloads after deadline |
| `expireAfterAccess` with continuous hot key | Do not treat inactivity TTL as a maximum source-age guarantee |
| Slow refresh load | Hard freshness is still checked per contract |
| 100 concurrent misses, DB slow at 500 ms | Loads per JVM are coalesced; waiters respect budgets |
| `ProductChanged` event arrives after commit | Receiving node invalidates the exact key in its L1 |
| Another node misses event | TTL/generation/bridge fan-out handles within SLO |
| Stale rev 10 reader fills late after rev 11 invalidation | Contract version guard/floor preserves correctness |
| DB replica lag | Do not cache as "fresh" if below `minRevision` |
| Cache key missing tenant | Test catches cross-tenant leak |
| User permission revoked | Authorization still executes before cache hit |
| `@Cacheable` self-invocation | Test catches interceptor bypass |
| Redis L2 unavailable | Valid local cache hits still serve; misses have bounded fallback |
| Rolling deploy changes key schema | Does not misread values from old version |
| Negative cache right after `CREATE` | `NOT_FOUND` does not mask new record beyond allowed limit |

For TTLs, use a **controllable ticker/clock** or appropriate test scheduler to avoid slow, flaky `Thread.sleep` tests. For concurrency, use latches/barriers to deliberately interleave reads, writes, commits, and invalidations. For multi-instance tests, run **two application contexts/JVMs or a harness simulating separate caches**; testing a single Caffeine object does not prove cluster-wide behavior.

## 26. Exercise: Choosing Caffeine Scope for a Catalog Service

A hypothetical system:

```text
API instances: 12 JVMs
Redis L2: shared, TTL 60s
PostgreSQL: authoritative source
Caffeine L1: planned expireAfterWrite 15s

Group A — ProductCard:
  4 KiB/entry
  6,000 GET/s cluster-wide
  Concentrated on 200 hot keys
  DB load per miss: 40 ms

Group B — ProductDetail:
  256 KiB/entry
  400 GET/s cluster-wide
  Spread across 10,000 keys
  DB load per miss: 120 ms

Group C — ProductStock:
  1 KiB/entry
  2,000 GET/s cluster-wide
  Changes frequently
  Used for display only; stock reservation must happen in DB

Requirements:
  ProductCard and ProductDetail must reflect changes within business bounds.
  A Redis outage must not cause a DB miss storm.
  Data must never be shared across different tenants.
```

### Practice Questions

1. Which group is the best fit for **Caffeine L1 + Redis L2**? Why, based on per-JVM hotness and size?
2. For 200 ProductCards × 4 KiB, what is the payload per JVM? Across 12 JVMs, excluding heap overhead?
3. If Caffeine achieves a 98% hit rate on **Group A alone**, roughly how many GET/s from those 6,000 requests/s still reach Redis?
4. If each JVM tried to hold all 10,000 ProductDetails × 256 KiB, roughly how many GiB of payload per JVM is that? Is that reasonable for a typical heap?
5. For ProductStock, why can local cache serve display screens, yet **must not decide stock deductions** from a cache hit?
6. If a writer commits ProductCard rev=18 and only runs `DEL` on the Redis key, are the 12 Caffeine caches cleared automatically? What policy is needed?
7. When Caffeine L1 loads rev=17 from Redis at second 55, can it set a hard freshness deadline at second 70?
8. Do two requests for the same key missing on **one JVM** vs. **two different JVMs** have the same maximum load count?
9. If a loader reads rev=17 before commit but calls `put` after the rev=18 event invalidated the key, what can happen?
10. Which metrics prove adding Caffeine reduced Redis GETs and API p99 without increasing GC or stale lag?
11. Why can putting authorization checks only inside a `@Cacheable` method body be dangerous on a Caffeine hit?
12. During a total Redis outage where L1 only gets 70% hits, how do you bound the misses so the DB is not overloaded?

### Quick Calculation Hints

- **Group A:** \(200\times4\text{ KiB}=800\text{ KiB}\) payload/JVM. Across 12 JVMs, total \(9,600\text{ KiB}=9.375\text{ MiB}\), excluding key/object/metadata overhead.
- **Group A Redis GETs:** \(6,000\times(1-0.98)=120\) GET/s, instead of ~6,000 GET/s without L1 if every request went to Redis; excluding refreshes/invalidations.
- **Group B:** \(10,000\times256\text{ KiB}=2,560,000\text{ KiB}=2,500\text{ MiB}\approx2.44\text{ GiB}\) payload/JVM, excluding heap overhead. **Do not store all of Group B in every Caffeine cache.**
- **Group C:** Cache is suitable for **reference** display with a freshness policy; stock reservation transactions must use atomic conditional operations at the source.
- **Distributed state:** 12 Caffeine caches are 12 separate state regions. Redis invalidation does not automatically clear L1.
- **Freshness:** Carry `sourceRevision`/`hardExpiresAt`, process post-commit events, and block stale fills if required by contract.
- **Failures:** Use single-flight, bulkheads, timeouts, and degradation policies; never let all misses hit the DB unbounded.

## 27. Pre-Production Checklist for Using Caffeine

- [ ] Confirmed Caffeine caches data **per JVM/instance**, not as a shared remote cache.
- [ ] Selected small, hot data with local reuse and significant reload cost.
- [ ] Cache keys include tenant, view/schema, locale/role whenever they affect the result.
- [ ] Authorization runs **before cache hits**, not only inside the loader body.
- [ ] Values are immutable or protected against shared mutable state.
- [ ] Chosen `Cache`, `LoadingCache`, or `AsyncLoadingCache` according to the loading model.
- [ ] Single-flight or source load limiting is in place when many requests miss.
- [ ] TTL/refresh/eviction chosen from freshness SLOs, not hit rate alone.
- [ ] Bounded by `maximumSize` or `maximumWeight` plus a large-value cap.
- [ ] Measured heap/GC, memory headroom, and autoscaling/rolling-deploy impact.
- [ ] Post-commit invalidation covers **all instances**, or staleness is explicitly bounded.
- [ ] Hard age is never reset when copying Redis L2 data up to Caffeine L1.
- [ ] Source revision/CAS/floor in place when needed to prevent stale overwrites and stale fills.
- [ ] Transactional cache hits never replace invariant checks at the source.
- [ ] Negative cache distinguishes `NOT_FOUND` from infrastructure errors/`FORBIDDEN`.
- [ ] Spring Cache proxy, self-invocation, and `sync=true` tested in practice.
- [ ] Metrics cover hit/miss/loading/eviction, Redis GETs, DB QPS, API p99, GC, and stale lag.
- [ ] Tested restarts, concurrency, invalidation, failover, and slow-source scenarios.
- [ ] Canary/rollback plan based on latency, correctness, capacity, and source load.

## Conclusion

**Caffeine is a per-process Java in-memory caching tool that is highly effective at reducing latency and avoiding repeated Redis/DB reads within the same JVM.** The `Cache`, `LoadingCache`, and `AsyncLoadingCache` APIs let you pick the right loading model; TTL, refresh, eviction, `maximumWeight`, and statistics help control data age and heap cost. For small, hot, frequently re-read keys, Caffeine can save a vast number of network round-trips.

However, **Caffeine's scope stops at the running cache instance**. It does not automatically preserve data across restarts, broadcast invalidations, share single-flight across JVMs, or guarantee cache hits match PostgreSQL's current version. When running multiple instances or adding Redis L2, you must design **properly scoped cache keys, hard freshness limits, post-commit invalidation, version guards, source miss limits, and failure handling**. Only by simultaneously measuring **L1 hit rate, Redis/DB QPS, p95/p99, heap/GC, and freshness** can you verify that Caffeine is genuinely **improving performance without sacrificing correctness**.
