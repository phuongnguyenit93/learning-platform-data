# Read Flow Under the Read-Through Strategy

> **Chapter:** Lookup and Loading  
> **Module:** `DATA_CACHING`

## 1. Problem: How Can Data Be Read When It Is Not Yet in the Cache?

Suppose the API `GET /products/42` needs to display a product's name, price, and description. The original data lives in a database, yet many users frequently view the same product. Querying the source on every request increases latency and database load. A cache helps serve repeated reads, but there will be situations where the cache **does not yet have a value**: the first read, an expired entry, an evicted entry, or an entry just invalidated after a write.

The **read-through** strategy addresses the **lookup and loading** part by placing source-reading logic behind a cache interface. The caller requests `cache.get(key)`; if the key is absent, the cache mechanism invokes a **loader** to fetch data from the source, stores eligible results into the cache, and returns the data to the caller.

In the **DATA_CACHING** module, read-through is a way to structure the read path to reduce latency and source load. It still requires designing cache keys, TTL, eviction, invalidation, freshness control, capacity, cache stampede protection, and effectiveness measurement. **Read-through by itself does not guarantee that data is always fresh, consistent, or available when the source fails.**

### Learning Objectives

After this lesson, you will be able to:

1. Describe each step of a read-through read on **cache hit** and **cache miss**.
2. Distinguish read-through from cache-aside and write-through by **which component is responsible for loading data**.
3. Design a loader with bounded time, handling for non-existent data, and concurrent access.
4. Apply read-through with Caffeine's `LoadingCache`; understand the roles of Redis and Spring Cache in corresponding architectures.
5. Configure TTL, invalidation, memory limits, and operational metrics aligned with the business contract.

## 2. How Does the Read-Through Flow Work?

```mermaid
flowchart TD
    A[Client requests product] --> B[Application calls cache.get key]
    B --> C{Valid entry in cache?}
    C -- Yes: hit --> D[Return value from cache]
    C -- No: miss --> E[Cache or adapter invokes loader]
    E --> F[Loader reads data source]
    F --> G{Source read succeeds?}
    G -- Yes --> H[Store result per cache policy]
    H --> I[Return newly loaded value]
    G -- No --> J[Handle error or not found]
```

### 2.1. On Cache Hit

1. The application determines the cache key from request parameters and data scope.
2. The application calls the cache API, for example `loadingCache.get("product:42")`.
3. The cache finds a valid entry and returns the value immediately.
4. The loader and database **are not called** for this hit.

Hits reduce the number of source queries; actual performance also depends on whether the cache runs in-process (Caffeine) or requires network access (Redis).

### 2.2. On Cache Miss

1. The cache finds no valid entry, or the entry has expired / been evicted.
2. The cache (or cache-reading adapter layer) invokes the configured **loader** function for the corresponding key.
3. The loader reads the authoritative source, validates the data, and converts it into a cache-compatible value.
4. If successful, the cache stores the value according to TTL/size policy and returns it to the caller.
5. If the source read fails or finds no record, the result is handled by a separate **error / negative caching policy**; do not assume every outcome is cached by default.

Timeline example:

| Time | State | Handling | Result |
| --- | --- | --- | --- |
| `t=0` | No `product:42` yet | Miss → loader queries DB → populates cache | First read incurs source-read latency |
| `t=2s` | Entry still valid | Hit | Fast read, no DB query |
| `t=20s` | DB updated product, cache not yet deleted | May still hit | Fast, but risks stale data |
| `t=30s` | Entry expires per illustrative TTL | Miss → loader re-reads DB | Reflects new version if read source sees update |

The table assumes a 30-second TTL from initial load (`expireAfterWrite`) and no proactive invalidation. With invalidation on write, subsequent reads can reload sooner. If reading from a lagging replica, a reload still might not return the newest version.

### 2.3. The Loader Is the Critical Boundary

The **loader** is the logic that knows how to retrieve data when the cache lacks it: querying a repository, calling a downstream API, reading from object storage, or aggregating multiple sources. A solid loader needs clearly defined:

- **Key and scope:** which `tenant`, `locale`, access permissions, data version, or filters alter the result?
- **Data source:** which source is authoritative; does it read from a replica or across a chain of services?
- **Output:** what data type is stored; may `null`, not-found results, or errors be cached?
- **Deadline:** timeout and retry limits; concurrent loader count must be bounded.
- **Freshness:** when is an entry refreshed or invalidated after a write?
- **Observability:** load duration, failure rate, concurrent loads, and QPS against the source.

The goal is keeping a clean read path: from the caller's perspective, `get(key)` returns data or reports an error per contract; loading details are encapsulated behind that interface.

## 3. How Do Read-Through, Cache-Aside, and Write-Through Differ?

These three terms are often confused because all involve a cache and a data source.

| Strategy | Who Proactively Reads the Source on Miss? | Typical Read Path | Write Path |
| --- | --- | --- | --- |
| **Read-through** | Cache or cache adapter with a loader | Caller → cache `get` → loader on miss → source | Not prescribed by read-through; must be designed separately |
| **Cache-aside / lazy loading** | Business or service code | Service calls `get`; on miss reads DB itself, then `put` | Application typically writes source then invalidates/updates cache |
| **Write-through** | Cache layer coordinates writes down to source | Does not separately define miss reading | Writes pass through cache and are forwarded/synchronized with source by design |

**The core difference between read-through and cache-aside is where miss/load logic lives**, not whether cache misses occur. Both approaches can use lazy loading. A wrapper `getProduct(id)` can completely hide cache-aside from a controller, making the external interface look like read-through; when describing a system, specify clearly whether **the loader sits in the cache provider, in an application adapter, or in the service**.

Explicit cache-aside example:

```java
ProductView getProduct(String id) {
    ProductView cached = cache.getIfPresent(id);
    if (cached != null) {
        return cached;
    }
    ProductView loaded = repository.loadProduct(id);
    cache.put(id, loaded);
    return loaded;
}
```

With read-through, the caller might only call:

```java
ProductView getProduct(String id) {
    return loadingCache.get(id); // LoadingCache invokes loader itself on miss
}
```

The cache-aside code above illustrates only the basic flow; if multiple requests miss simultaneously, it does not yet prevent stampedes. Similarly, the `LoadingCache` example does not automatically resolve concurrent access across **multiple application instances**.

## 4. Example with Caffeine `LoadingCache`

Caffeine directly supports this model in the memory of a single Java process. When building a `LoadingCache`, the application supplies a loader function. `get(key)` retrieves an existing value or computes it via the loader when needed.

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

    public ProductView getProduct(String productId) {
        return products.get(productId);
    }

    public void invalidateProduct(String productId) {
        products.invalidate(productId);
    }
}
```

In this example, `ProductRepository` and `ProductView` are application types, not built-in Caffeine classes; `repository.loadView(id)` is assumed to query the source, return `ProductView` when found, and throw an exception when the read fails. Concrete implementations must be provided for these two types.

**Configuration explanation:**

- `maximumSize(10_000)`: target limit on entry count; entries may be evicted when the cache faces size pressure.
- `expireAfterWrite(30s)`: an entry is no longer considered valid 30 seconds after the most recent write or replacement; read hits do not extend this TTL.
- `recordStats()`: enables statistics such as hits/misses, load successes/failures, and evictions to support operational measurement.
- `build(loader)`: attaches the loader to the cache; callers do not need to write `getIfPresent` and `put` branches themselves.

Caffeine computes/loads a key synchronously to avoid multiple threads in **the same cache instance** loading that key concurrently. However, if the application runs 5 JVMs, each JVM has its own local cache; 5 JVMs can still miss `product:42` simultaneously and trigger 5 source calls.

**Non-existent results:** Caffeine does not store `null` values as normal entries. A loader returning `null` does not create a cache entry for that result. If you need to cache a "not found" state, represent it explicitly with `Optional<ProductView>` or a stateful result type with its own policy; do not accidentally cache 404s for too long such that newly created products still appear non-existent.

**When the loader throws an exception:** the load is considered failed and no new value is cached via the normal load path; callers must handle the error per the API contract. Configure timeouts on the repository/downstream rather than letting a request wait forever.

### 4.1. One Hot Key Read Concurrently by Two Threads

```text
Thread A: cache.get("42") → miss ─┐
                                  ├─ same cache instance: one load for key "42"
Thread B: cache.get("42") → miss ─┘
                                  ↓
                              Source DB / API
                                  ↓
                              cache stores result
                                  ↓
                         A and B receive value
```

This is a useful feature of `LoadingCache`, but it does not eliminate the need to bound how many **distinct keys** can be loaded concurrently. If 10,000 different keys miss at once, a massive number of source loads can still occur.

### 4.2. `refreshAfterWrite` Is Not the Same as `expireAfterWrite`

- `expireAfterWrite`: the entry expires; a read after expiration must reload if no valid entry remains.
- `refreshAfterWrite`: the entry becomes **eligible for refresh** when accessed after the configured duration; refreshing can occur asynchronously while the old copy is still served, depending on Caffeine usage and the loader.

Do not interpret `refreshAfterWrite(30s)` as the system running a scheduled sweep every 30 seconds to refresh the entire cache. Read-through with refresh can improve hot-key latency, but if the business requires strict freshness, serving the stale copy during refresh may be unacceptable. Serving stale after source errors requires its own policy and checks; plain `expireAfterWrite` is not a stale-if-error mechanism.

## 5. Redis and Spring Cache in Read-Through Architecture

### 5.1. Redis Does Not Automatically Query the Database on a `GET` Miss

Redis stores and returns data by key. `GET product:42` when the key does not exist returns an absent-value state; Redis **does not inherently know** how to query the application's `ProductRepository`. To provide a read-through experience over Redis, the application needs an adapter/service or a separate infrastructure layer supporting loaders.

Adapter pseudocode:

```text
readProduct(id):
    key = makeCacheKey(tenant, locale, id)
    cached = redis.get(key)
    if cached exists:
        return decode(cached)

    # Coordinate misses and enforce load limits before calling source
    # If using lock/coordination, re-check cache after acquiring load ownership
    loaded = database.loadProduct(id)  # with deadline
    redis.set(key, encode(loaded), ttl=30s)
    return loaded
```

This is **cache-aside wrapped inside an adapter to present a read-through interface**, not an automatic feature of the Redis `GET` command. The example omits coordination, error handling, and contention controls and must not be used verbatim in production.

When multiple instances read a missed key simultaneously, an in-JVM lock is insufficient to prevent system-wide stampedes. Distributed coordination/locking with timeouts, double-checking after acquiring ownership, wait limits, and dead-holder handling can be used. Distributed locks must also be carefully designed (leases, tokens, expiration handling) to avoid two loaders overwriting results out of order. Some workloads are better served by background refresh or load shedding while tolerating a few duplicate loads.

### 5.2. Spring Cache Provides a Proxy-Based Read Experience

Spring Cache provides the `@Cacheable` annotation to check the cache before invoking a method. On a cache miss, the method executes and eligible results are cached; from the controller's point of view, reading looks like read-through.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#productId")
    public ProductView findProduct(String productId) {
        return repository.loadView(productId);
    }
}
```

This example assumes a `CacheManager` has been configured with an appropriate provider. **Spring Cache is an abstraction/interception layer**, not a cache server with a built-in loader; `@Cacheable` invokes the application method on a miss. Expiration policies, size limits, and most failure mechanics come from the provider (such as Caffeine or Redis) and its configuration.

Note that calling a `@Cacheable` method directly from another method **within the same object** typically bypasses the proxy in Spring's default proxy mode, so it may skip the cache. `@Cacheable(sync = true)` can request miss synchronization for the same key **if the cache provider supports it**, but it should not be treated as a distributed lock across multiple JVMs using Redis.

### 5.3. Choosing Where the Cache Lives

| Option | Strengths | What You Must Handle Yourself |
| --- | --- | --- |
| Caffeine `LoadingCache` in JVM | Very fast lookup, supports loader and per-key coordination within an instance | Data duplicated per JVM, cross-instance invalidation, heap and GC |
| Redis + application adapter | Multiple instances can share cached data | Loader lives outside Redis, cross-instance concurrent misses, network, timeouts, eviction, failure coordination |
| Spring Cache + Caffeine/Redis | Shared configuration and cleaner application API | Provider-specific behavior, proxies, transactions, and miss synchronization |

A system can also place Caffeine (L1) in front of Redis (L2) and then the database. In this setup, you must separately design per-tier TTLs, cross-JVM invalidation, version mismatches between L1 and L2, and stampede risks when both tiers miss. Never assume a multi-tier read path is automatically faster and fresher.

## 6. TTL, Invalidation, and Correctness in Read-Through

### 6.1. TTL Is an Expiration Mechanism, Not a Guarantee That the Source Has Not Changed

If the loader reads a price of 100,000 VND at 10:00:00 with a 60-second TTL, the cache can serve this price while unexpired. If the source updates the price to 120,000 VND at 10:00:01, the cached copy is already stale even though it still hits. For order-confirmation APIs, you must verify the authoritative price per business requirements rather than trusting a cached snapshot.

TTL should derive from a **freshness budget**: how long the system tolerates data not reflecting updates. Yet TTL alone does not guarantee blocking all stale copies; replica lag, failed invalidation events, and reload paths can put stale values into the cache. Monitor versions or source update timestamps to verify.

### 6.2. Invalidation When Data Changes

When updating a product, a common design writes to the data source and then invalidates the cache after the write transaction **commits successfully**. With multi-instance local caches, you need an invalidation broadcast mechanism, short TTLs, or version checks to manage the staleness window.

Typical flow:

```mermaid
sequenceDiagram
    participant W as Write API
    participant DB as Data source
    participant C as Cache
    participant R as Read API
    W->>DB: Update product and commit
    DB-->>W: Success
    W->>C: Invalidate related key
    R->>C: get(key)
    C->>DB: Miss → loader reloads
    DB-->>C: Return updated version
    C-->>R: Return and store new value
```

This is the ideal flow. In real systems, **invalidation and reloading can race**:

1. Request A misses the cache and begins reading version `v1` from the DB.
2. Request B writes version `v2`, commits, and deletes the cache key.
3. Request A finishes late, writing `v1` into the cache after the delete.
4. Subsequent reads may receive stale data again.

Solutions depend on consistency requirements: versioned keys, pre-write version checks on cache put, properly scoped synchronization, or a reliable update/event-publishing protocol. Calling `invalidate()` after commit and setting a TTL alone does not eliminate every race. For workflows requiring strict read-after-write, verify the post-write read path and served version additionally.

### 6.3. Eviction and Reloading

Eviction removes entries due to size limits or replacement policies; it differs from time-based expiration. An evicted entry may still contain fresh data. When accessed again, read-through invokes the loader to reload it, increasing source load. With Caffeine, monitor `evictionCount`, estimated size, and heap; with Redis, monitor `evicted_keys`, `used_memory`, `maxmemory`, and the eviction policy.

A very long TTL paired with too small a capacity can cause continuous eviction and reloading, rendering the cache ineffective. Measure the working set, actual item sizes, and access frequencies before increasing capacity or changing TTLs.

## 7. Cache Stampede: Many Simultaneous Misses

Suppose 800 requests/second read a hot key. When the cache expires, a wave of requests can trigger the loader together. If every request sends a DB query, the database suffers a sudden load spike, raising p99 latency and timeouts.

Common mitigations:

| Mitigation | Effect | Limitation |
| --- | --- | --- |
| **Single-flight / request coalescing** | Merges loads for the same key into one in-flight task | Needs right scope: per JVM or cross-instance |
| **Concurrent loader limit** | Caps concurrent loads to prevent exhausting source connection pools | Waiting requests also need deadlines and rejection paths |
| **TTL jitter** | Prevents many keys from expiring at the exact same moment | Does not prevent a single ultra-hot key from causing many misses |
| **Refresh-ahead** | Maintains hot key data before expiration | Costs background QPS; may serve stale copy during refresh |
| **Bounded stale** | Preserves readability when source is slow/failing if business allows | Must set age limits and a separate stale-storage path |

In Caffeine, `LoadingCache` helps coalesce computation for the same key within **one instance**; with shared Redis, coordination across applications or a separate mechanism is required. Even with single-flight, the number of distinct keys missing simultaneously can still be large and must be protected with bulkheads/rate limits.

## 8. Handling Loader Errors and Non-Existent Records

A read API does not only have "hit" and "miss" outcomes. Policies must be defined for every situation:

| Situation | Appropriate Behavior | What to Avoid |
| --- | --- | --- |
| Loader returns valid record | Store entry per policy and return value | Storing without size or freshness bounds |
| Source returns "not found" | Return 404; consider **negative caching** with short TTL if business permits | Caching 404 too long so newly created records stay invisible |
| Source timeout / 5xx error | Bound wait time, return error or use defined fallback | Storing exceptions/error values as valid data |
| Cache server unreachable | May fall back to source under QPS/concurrency limits | Sending all requests straight to DB without protection |
| Both cache and source fail | Reject or serve bounded stale only per contract | Returning overly stale data labeled as "fresh" |

**Negative caching** intentionally stores a "does not exist" outcome to avoid repeated DB reads for missing keys. Distinguish "product does not exist" from "DB is failing", because a source error does not prove the product is absent. Negative cache TTL policies usually differ from positive data TTLs and must align with new-record creation rates.

If `stale-if-error` is needed, you cannot simply use a key already deleted by expiration and expect to retrieve the old copy. You need a mechanism to retain stale copies long enough (soft/hard TTL, backup copy, or refresh policy), bound stale age, and tag responses when served. Never apply stale arbitrarily to payment decisions, authorization grants, or inventory reservations.

## 9. Calculating Hit Rate and Source Load for Read-Through

Suppose an API receives **1,200 requests/second** and has a cache hit rate of **85%**. Assuming each cache miss queries the source exactly once and ignoring refreshes/retries:

```text
Cache hit RPS  = 1,200 × 0.85 = 1,020
Cache miss RPS = 1,200 × 0.15 =   180
Origin QPS     ≈ 180 reads/second
```

If hits average 4 ms latency and misses average 60 ms latency:

```text
Average latency ≈ 0.85 × 4 + 0.15 × 60
                ≈ 12.4 ms
```

This is only an **assumed weighted average**; it cannot be used to compute p95/p99. Because 15% of requests are misses, p95 can fall squarely inside the high-latency loader group. Systems also experience cold starts, refreshes, invalidations, evictions, retries, and bursts, so actual origin QPS in short windows can be much higher.

An illustrative operational SLO for `GET /products/{id}` at 1,200 RPS:

| Goal | Illustrative Target | How to Measure |
| --- | --- | --- |
| Latency | p95 ≤ 120 ms; p99 ≤ 250 ms | End-to-end latency histogram, split by hit/miss |
| Source load | Origin QPS from read flow ≤ 250 QPS at expected load | Measure DB/origin API queries, including refresh and retry |
| Freshness | 99% of reads reflect changes within ≤ 30 seconds | Compare `sourceVersion` and `servedVersion` across instances |
| Capacity | Cache holds working set within allocated memory | Measure heap/Redis used memory, entry count, and eviction |
| Availability | Errors/timeouts remain within endpoint SLO | Measure contract-compliant success, classifying cache/source errors |

These numbers are only for practicing target-setting. A 30-second TTL does not automatically guarantee a 30-second freshness requirement: you must also verify invalidation, source update timing, and propagation lag.

### Minimum Dashboard for Loaders

| Group | Metrics to Track | Purpose |
| --- | --- | --- |
| Cache | Hit/miss ratio, entry count, expiration, eviction | Determine working-set retention effectiveness |
| Loader | Load count, load time p95/p99, success/failure, timeout | Identify slow sources and loading failures |
| Source | Query rate, CPU, connection pool, error rate | Confirm the cache actually reduces load |
| Concurrency | In-flight loads, requests waiting on a key, queue wait | Detect stampedes and bottlenecks |
| Freshness | Entry age, invalidation delay, stale version rate | Verify freshness instead of looking only at hit rate |
| Resources | JVM heap, GC, Redis memory/network, CPU | Prevent the cache from overloading the application |

A high hit rate paired with huge loader p99 can still disrupt miss requests. Conversely, if eviction is too high, the loader may repeatedly reload the same data even when user traffic is unchanged.

## 10. Test Scenarios Required Before Production

1. **Cold cache:** clear the cache in a test environment, query a key for the first time; verify the loader runs, the result is stored, and the right value is returned.
2. **Warm hit:** call the key again within TTL; verify no new source query occurs.
3. **Expiration:** wait for the entry to expire and call again; verify the source is re-read and TTL matches policy.
4. **Post-write invalidation:** update the source, perform invalidation, and verify subsequent reads see the expected version.
5. **Load-versus-write race:** intentionally make a loader read v1 slower than a v2 update; verify version/invalidation policy satisfies requirements.
6. **Concurrent misses:** fire hundreds of requests for the same key and for many distinct keys; measure source call counts and loader wait times.
7. **Source returns 404, timeout, and 5xx:** verify errors are not miscached as data; negative cache respects TTL if enabled.
8. **Multiple instances:** confirm local caches do not synchronize automatically; test invalidation and concurrent misses across multiple JVMs.
9. **Cache/source failure:** test timeouts, load-limited fallbacks, stale policies, and error contracts.
10. **Resource pressure:** measure memory, eviction, GC, Redis network, and origin QPS at agreed peak load.

Tests must record real metrics rather than merely checking that the API returns HTTP 200. A fast response containing an overly stale record can still be a business failure.

## 11. Common Design Mistakes

- **Equating read-through with Redis `GET`:** Redis has no built-in database-querying loader; an orchestration layer must be added.
- **Letting every request load independently on a miss:** risks stampedes; use per-key synchronized loaders and total concurrency limits.
- **Treating TTL as a consistency guarantee:** records can become stale immediately after loading; apply invalidation, versioning, or authoritative reads as required.
- **Caching exceptions or 404s indiscriminately:** can turn transient failures into prolonged wrong results.
- **Failing to scope cache keys:** keys missing tenant, permissions, or locale can return data from another context.
- **Omitting size limits:** caches grow unbounded, increasing GC or Redis evictions and pushing load back onto the source.
- **Measuring only hit rate:** misses loader p99, DB load, invalidation time, freshness, and resource usage.

## 12. Self-Check Questions

**Question 1.** `LoadingCache.get("A")` is called when entry A does not exist yet. In what order do the steps occur?

*Hint:* The cache detects a miss, invokes the loader with key A, the loader reads the source, the cache stores a successful result per policy, and returns it to the caller. Error/not-found cases require separate branches.

**Question 2.** There are 4 Spring Boot instances, each using a Caffeine `LoadingCache`. All four miss the same product simultaneously. Is it guaranteed that only one DB query is executed?

*Hint:* No. Load coalescing within one `LoadingCache` does not synchronize across JVMs; you must design coordination or accept bounded duplicate calls at the system level.

**Question 3.** Why does Spring Cache `@Cacheable` not mean Redis is performing native read-through?

*Hint:* The Spring proxy checks the cache and executes the application method on a miss; Redis only stores/reads keys. The loader lives in the application via the annotated method.

**Question 4.** A product's price just changed, yet the cache still has 20 seconds of TTL left. Does read-through guarantee the next read sees the new price?

*Hint:* No. On a hit, the loader does not run. You must design invalidation/versioning or read the authoritative source directly depending on the business contract.

**Question 5.** An API receives 1,200 RPS with an 85% hit rate, and each miss calls the source once. What is the average source load from misses?

*Hint:* `1,200 × (1 − 0.85) = 180` source reads/second under the simple model, before adding refreshes, retries, and other load sources.

## Key Takeaways

**Read-through** places cache lookup and miss loading behind a unified read API: the caller invokes `get(key)`, the loader runs when needed, and valid results are stored to serve future reads. Caffeine `LoadingCache` is a direct example; Redis requires an additional adapter/loader, while Spring Cache `@Cacheable` provides similar behavior at the service boundary via a proxy. The quality of read-through depends on accurate cache keys, resource-bounded loaders, TTL/invalidation policies, concurrent miss coordination, error handling, and real-world measurements of latency, source load, freshness, and capacity.
