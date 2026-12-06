# Lifecycle of a Cache Entry: Load, Read, Update, Expiration, and Eviction

> **Chapter:** Direction  
> **Module:** DATA_CACHING

Caching reduces latency and the number of hits to data sources (databases, APIs, or computation services), yet every cache entry is merely a **copy with a lifecycle**. When copies are created, used, modified, and removed at the wrong times, a system can return stale data, waste memory, or overload the data source. This lesson follows the lifecycle of **a single cache entry** to explain how to choose TTL, eviction policies, and invalidation, and how these mechanisms manifest in Caffeine, Redis, and Spring Cache.

## 1. Learning Objectives

After this lesson, you can:

- Describe the states and events of a cache entry from its first read until it no longer exists.
- Distinguish **cache miss, expiration, explicit invalidation**, and **resource-driven eviction**.
- Choose when to load, rewrite, or delete a cache entry based on freshness and correctness requirements.
- Explain the impact of TTL, bounded memory, concurrent access, and multi-instance deployments.
- Use Caffeine, Redis, and Spring Cache examples to connect the theoretical lifecycle to real operational behavior.

## 2. What Does a Cache Entry Contain?

Suppose an e-commerce service reads product details for ID `42`. The authoritative record lives in the database, while the cache stores a copy to return results faster.

```text
Key:       product:42:detail
Value:     {"id":42,"name":"Bàn phím","price":125000,"version":8}
Written:   10:00:00
TTL:       300 seconds (from the latest write)
Expires:   10:05:00
```

**Key** determines which entry is being accessed; **value** is the reused data; **TTL** or expiration rules define how long the entry is permitted to live under the freshness policy; **size/weight** and access frequency may influence removal when memory is tight. `version` in the example is application-defined metadata to identify the data version, not a mandatory field in all cache systems.

A good key must reflect every factor that alters the result. If content depends on language, tenant, or filters, the key must include them—for example, `tenant:acme:product:42:locale:vi`. Two requests with different results sharing the same key can return the wrong data even if the TTL is completely accurate.

## 3. Lifecycle Map

```mermaid
stateDiagram-v2
    [*] --> Absent: Never loaded
    Absent --> Loading: Read / cache miss
    Loading --> Valid: Origin returns data; write cache
    Loading --> Absent: Error / not stored
    Valid --> Valid: Read / cache hit
    Valid --> Valid: Overwrite / refresh TTL
    Valid --> Expired: Expiration condition reached
    Valid --> Absent: Invalidation / eviction
    Expired --> Loading: Next read / miss
    Expired --> Absent: Physical deletion
    Absent --> Loading: Next read
```

The diagram shows **logical states**; it does not assert that a cache always physically deletes an entry the exact instant its TTL ends. An entry may already be expired and no longer returned, while its memory is reclaimed only during a subsequent access or cleanup pass.

| Stage or Event | What Happens? | Consequence for the Next Read |
| --- | --- | --- |
| **Load** | Key has no usable value; fetch data from origin and put it in cache. | Becomes a hit if loading succeeds and the entry remains valid. |
| **Read** | Look up key; if entry is still valid, use the copy. | A hit does not necessarily extend the TTL. |
| **Update/Refresh** | Replace cached value or reload after origin changes. | May start a new TTL cycle depending on policy. |
| **Expiration** | Entry exceeds its allowed time limit. | Treated as a miss, even if memory is not reclaimed immediately. |
| **Invalidation** | Application proactively deletes/marks invalid upon knowing data changed. | Next read must reload. |
| **Eviction** | Cache yields space to other entries under resource policies. | Next read is a miss, even if TTL has not expired. |

Key takeaway: **a cache hit only indicates that the cache can return a value under its policy; it does not prove that the value matches the data source at that moment**.

## 4. Stage 1 — Loading Data on a Cache Miss

With the common **cache-aside** style, the application coordinates the read process itself:

1. Construct the key for the request, e.g. `product:42:detail`.
2. Read from the cache. If a valid entry exists (**hit**), return the value immediately.
3. If absent (**miss**), read from the authoritative data source.
4. On a successful read, write the value to the cache along with TTL/size policies.
5. Return the data to the caller; subsequent calls can use the cached copy.

```text
GET /products/42
   |
   v
Cache GET product:42:detail
   | hit                 | miss
   v                     v
Return data          Read database
                         |
                         v
                    Cache SET + TTL
                         |
                         v
                    Return data
```

Some libraries or frameworks provide a **read-through/loading cache**: the code calls the cache, and the cache itself invokes a loader function on a miss. Regardless of who coordinates, a miss still incurs reading the origin and (if applicable) writing to the cache. If the origin fails, choose the handling explicitly: return an error, return fallback data, or allow serving a stale copy for a bounded time. **Serving expired data is not the default behavior of every cache**, and is only appropriate when business logic permits it.

Not every result should be cached. For instance, a transient network error should generally not be cached as a permanent answer. If you want to cache "not found" results (*negative caching*) to curb repeated lookups, set a short TTL and ensure temporary errors are not turned into false data.

### When Many Requests Miss Together

Suppose a popular key just expired, and 500 concurrent requests all see no valid value. If all 500 query the database simultaneously, the cache has produced a **cache stampede**: a load spike right when the origin needs protection.

Several ways to mitigate risk, depending on system requirements:

- **Per-key request coalescing (single-flight)**: one request loads the data while others wait and share the same result. An in-process lock only protects a single instance.
- **Pre-expiration refresh or bounded stale serving**: apply only if freshness allows; separate the serving-fresh expiration from the hard expiration.
- **Staggering TTLs (jitter)**: avoid having large batches of keys expire in the exact same second.
- **Concurrency limits and origin protection**: configure timeouts, query limits, and load-shedding strategies when the origin is overloaded.

In a multi-instance system, a local lock is not enough to prevent stampedes across machines. You need shared coordination or to accept a controlled level of duplication. If using a Redis lock, it must have an expiration time and ensure only the owner can release it; never unconditionally delete a lock when a load has overrun its timeout.

## 5. Stage 2 — Reading While an Entry Is Valid

A **hit** read reduces latency and avoids calling the origin. However, whether reading affects the entry's lifetime depends on policy:

| Policy | Expiration Reference Point | What If It Is Only Read Continuously? | Examples |
| --- | --- | --- | --- |
| **TTL after write** (`expireAfterWrite`) | Since the last creation or value update. | Does not auto-extend the deadline. | Caffeine `expireAfterWrite(5 minutes)`. |
| **TTL after access** (`expireAfterAccess`) | Since the last read or write. | Valid accesses can extend the lifetime. | Caffeine `expireAfterAccess(5 minutes)`. |
| **Key-bound TTL in Redis** | Counts down from the command setting/extending TTL. | A regular `GET` **does not** extend TTL. | `SET ... EX 300`; requires `EXPIRE` or `GETEX` to extend. |

For example, an entry is written at 10:00 with a 5-minute post-write TTL. Even if read at 10:04:59, it still expires around 10:05. Conversely, with an expire-after-access policy, a read at 10:04:59 can push expiration to nearly 10:09:59.

**Choose policy by data semantics**: data that must be rechecked periodically fits expire-after-write; data that may stay as long as it remains actively used can fit expire-after-access. In both cases, TTL is a limit enforced by the cache, not a guarantee that the data source has not changed beforehand.

## 6. Stage 3 — Updating When Origin Data Changes

Suppose the price of product `42` in the database changes from `125000` to `119000` at 10:02 while the cache still holds the old copy. Without a sync mechanism, a request at 10:03 can receive the old price until TTL expires or the entry is deleted. This is a **freshness** and **consistency** problem, not a cache miss bug.

Three common options are:

| Approach | Update Flow | Pros | What Needs Control |
| --- | --- | --- | --- |
| **Invalidate after origin write** | Write database successfully, then delete related keys. | Simple; next read reloads the new value. | Commit vs. cache delete order; races with in-flight loads. |
| **Write-through / concurrent update** | Write origin and update cache via coordinated logic. | Can keep cache warm for the next read. | Two stores do not automatically form an atomic transaction; need handling if one side fails. |
| **Write-behind / write-back** | Write cache first, then push changes to origin later. | Can reduce write latency. | Risk of lost writes, reordered updates, and hard recovery; use only with proper durability design. |

In typical CRUD applications, **writing the database successfully then invalidating affected keys** is a controllable starting point. "Affected keys" can exceed the detail key: updating a product price can also invalidate cached price-filtered product lists or statistical summaries.

Pay special attention to transactions: if the cache is deleted **before the database commits**, another request can miss, read the old version from the database, and repopulate the cache. Invalidation should be coordinated with successful commit timing (e.g. a post-commit hook); simply annotating a method to evict cache does not inherently guarantee this ordering in every transaction configuration.

### Stale-Load Race Condition

```text
T1: Request A misses -> starts reading v8 from database (slow)
T2: Request B updates database to v9 -> invalidates key
T3: Request A finishes and writes v8 into cache
T4: Request C hits v8, even though database is at v9
```

This is a **race condition between load and invalidation**. A short TTL can shrink how long stale data persists, but cannot prevent the race. Systems needing high consistency can use data versioning, compare-and-set before replacement, per-key serialization of operations, or event-ordered update designs. The exact choice depends on the origin store and actual transaction guarantees.

## 7. Stage 4 — Expiration

**Expiration** occurs when an entry violates its time condition. An expired entry is generally no longer eligible to be returned as a hit. However, do not conflate two things:

- **Logical expiration:** the cache treats the entry as invalid upon lookup.
- **Physical reclamation:** memory is freed when cleanup routines or cache operations process that entry.

Redis has mechanisms to check upon access and clean up expired keys in the background; Caffeine also performs maintenance tied to cache operations and can be assisted by a scheduled maintenance pass. Therefore, do not use "past TTL" as proof that memory dropped at that exact millisecond.

A TTL that is too **long** reduces misses but extends how long stale data can be served when invalidation is missing. A TTL that is too **short** increases origin reads, serialization/network overhead, and stampede risk. One way to pick an initial TTL is to consider **maximum business-acceptable staleness**, change frequency, load cost, and availability of invalidation events; then measure and tune.

If business logic demands immediate accuracy—such as verifying stock levels right before deducting inventory—a short-TTL cache **does not replace** concurrency-controlled check-and-write operations at the authoritative data source.

## 8. Stage 5 — Eviction and Invalidation

Two events can cause an entry to disappear **before its TTL expires**, for different reasons:

**Eviction** stems from resource pressure: the cache reaches its limit on entry count, weight, or memory; a policy selects which entry makes room. For example, Caffeine has `maximumSize`, while Redis has `maxmemory` together with `maxmemory-policy`. Redis supports policies such as `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`, or `noeviction`; behavior depends on the configured policy. Do not assume every cache evicts the exact least-recently-used entry.

**Invalidation** is proactively requested by business logic: a user updates a price, an update event arrives, or an administrator requests deleting a key. An entry might have plenty of TTL left yet still must be removed from read results because its value is no longer trustworthy.

| Situation | Primary Mechanism | What to Do on the Next Miss |
| --- | --- | --- |
| 5-minute TTL has elapsed | Expiration | Reload according to policy. |
| Cache is full and must free memory | Eviction | Reload; consider adjusting capacity if misses are excessive. |
| Product price changes | Invalidation | Read new version from origin. |
| Administrator deletes key manually | Invalidation | Reload or return an error if origin is unavailable. |

**No TTL does not mean a key lives forever**: it can still be deleted by the application or evicted (depending on policy). Conversely, **having a TTL does not mean eviction cannot happen ahead of time**.

## 9. Implementation Examples: Caffeine, Redis, and Spring Cache

### 9.1. Caffeine: In-Memory Cache on One Instance

The following Java example illustrates loading, reading, and lifecycle limits. Here `loadProductFromDatabase` is an application method querying the data source, and `ProductDto` is a project-defined DTO type.

```java
Cache<Long, ProductDto> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

// If a valid entry exists: hit. Otherwise: invoke loader function.
ProductDto detail = productCache.get(42L, this::loadProductFromDatabase);

// When product changes, proactively remove the stale key.
productCache.invalidate(42L);

// Can inspect cache statistics such as hits/misses/evictions.
System.out.println(productCache.stats());
```

`expireAfterWrite` and `maximumSize` are **two independent mechanisms**: an entry can hit its TTL even with plenty of memory remaining, or be evicted when the cache needs room even before TTL expires. Caffeine optimizes retention based on access frequency and recency; `maximumSize` does not mean pure LRU. In a multi-instance application, each process's Caffeine cache is **separate**; calling `invalidate` on one instance does not automatically remove keys on other instances.

### 9.2. Redis: Shared Network Cache

The following commands can be run individually in the Redis CLI to observe a key's lifecycle:

```redis
SET product:42:detail '{"id":42,"price":125000,"version":8}' EX 300
GET product:42:detail
TTL product:42:detail

# Once database is updated: proactively delete the old copy.
DEL product:42:detail

# On next load, write new version with new TTL.
SET product:42:detail '{"id":42,"price":119000,"version":9}' EX 300
```

`SET ... EX 300` sets **both value and expiration** in one operation; `GET` does not extend TTL; `TTL` returns remaining seconds, `-1` if the key exists with no expiration, and `-2` if the key does not exist. `DEL` deletes intentionally. If you genuinely need TTL extended on every read, the application must use an appropriate command such as `GETEX ... EX ...` or coordinate TTL updates while accepting the altered freshness semantics.

Redis can be shared by multiple instances, allowing nodes to read the same key and observe invalidation via `DEL`. In return, there is network latency, serialization cost, memory limits, Redis error handling, and key isolation across environments/tenants. Eviction depends on server configuration, not on every `SET EX` command automatically triggering at the TTL mark.

### 9.3. Spring Cache: Binding Lifecycle to Business Methods

Spring Cache is an **abstraction layer**; `@Cacheable`, `@CachePut`, and `@CacheEvict` express intent, whereas storage behavior, TTL, and eviction depend on the `CacheManager` and provider such as Caffeine or Redis.

```java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto getProduct(Long id) {
        return repository.findDetail(id);
    }

    @CacheEvict(cacheNames = "productDetails", key = "#p0")
    public void updatePrice(Long id, BigDecimal newPrice) {
        repository.updatePrice(id, newPrice);
    }
}
```

On the first call to `getProduct(42L)`, Spring checks the cache and executes the method on a miss. Subsequent calls can hit. `updatePrice(42L, ...)` evicts the corresponding key after the method finishes normally under `@CacheEvict`'s default behavior. If a data-layer transaction exists, design invalidation to occur properly after a **successful commit**. `@CachePut` is an option when you always want the method to run and write the new result to the cache; it does not mean Spring updates the database for you.

With Spring's default proxy mechanism, calling a cached method from **the same object** can bypass the proxy, rendering the annotation ineffective. Furthermore, `maximumSize` and TTL in the configuration above apply to the local Caffeine cache, not a synchronization mechanism across multiple service instances.

## 10. Following a Key in Practice

Suppose post-write TTL is 5 minutes, each origin read takes 40 ms, and a cache hit takes roughly 2 ms. The database is the authoritative source and the application invalidates on price updates.

| Timestamp | Event | State and Behavior |
| --- | --- | --- |
| 10:00:00 | Request A reads `product:42:detail`. | Miss → loads price `125000`, TTL until roughly 10:05:00. |
| 10:01:00 | Request B reads same key. | Hit → returns `125000`; post-write TTL is **not** extended. |
| 10:02:00 | Price in database changes to `119000` and transaction commits. | Invalidation mechanism deletes old key after commit. |
| 10:02:01 | Request C reads same key. | Miss → loads `119000`; new TTL until roughly 10:07:01. |
| 10:03:00 | Cache runs short on space; key is evicted. | Entry disappears even though TTL has not expired. |
| 10:03:01 | Request D reads same key. | Miss → loads `119000` again, sets new TTL. |
| 10:08:02 | No writes or reloads since 10:03:01. | Entry has logically expired; next read must miss or reload. |

This scenario illustrates that **invalidation, eviction, and expiration all end a copy's reusability**, yet each mechanism has a distinct purpose and operational signal. In practice, the millisecond numbers above are illustrative assumptions, not performance guarantees for Redis or Caffeine.

## 11. Observing, Diagnosing, and Designing Policy

In operations, do not look solely at **hit rate**. Track hit/miss ratio, miss causes if possible, eviction counts, origin load time, memory usage, error rates, p95/p99 latency, and served data age. For distributed caches, add network latency, connections, timeouts, and memory usage on Redis.

For example: a service receives 10,000 reads/minute; an 80% hit rate theoretically leaves roughly **2,000 misses/minute** going through the load path, before accounting for request coalescing or exceptions. Raising hit rate can lower origin load, but must not come at the cost of serving overly stale data to tasks requiring immediate accuracy.

When choosing a policy for a key group, answer sequentially:

1. **Where is the source of truth?** Which data can be served from a copy, and which must be confirmed at the origin?
2. **What is the maximum acceptable staleness?** Is expire-after-write, expire-after-access, or refresh appropriate?
3. **Who knows when data changed?** Can keys be invalidated after commit, or must the system wait for TTL?
4. **What if all requests miss together?** Are per-key load coalescing, concurrency limits, or TTL jitter needed?
5. **What if memory fills up?** Will eviction raise misses and overload the origin?
6. **Are there multiple instances?** Is a shared cache, invalidation event broadcast, or independent copies acceptable?
7. **How will policy effectiveness be proven?** Compare latency, origin load, freshness, and resources before/after enabling caching.

## 12. Self-Check

1. A key with a 300-second TTL is read every second, configured with `expireAfterWrite`. When does it expire if there are no new writes?
2. Why can deleting a cache key **before** the database update transaction commits cause old data to reappear?
3. What is the difference between "TTL expired" and "key evicted due to full memory"?
4. Why does `@CacheEvict` on one instance using Caffeine fail to remove the same key on another instance?
5. If 1,000 requests simultaneously access a key that just expired, how would you protect the database?

**Reference hints:** (1) About 300 seconds from the last write; reads do not extend TTL; (2) another request may load the uncommitted version; (3) one is time-driven, the other is resource-driven; (4) each instance has local memory; (5) per-key load coalescing, controlled refresh, TTL jitter, and origin access throttling.

## Conclusion

Cache design is **copy lifecycle** design: load when missing, read while valid, update or invalidate when the origin changes, expire per freshness policy, and evict when freeing resources. Understanding the differences among these events helps you pick the right cache keys, TTL, eviction policies, and invalidation mechanisms, while avoiding cache stampedes, stale data, and unexpected origin load spikes. Caffeine, Redis, and Spring Cache provide tools to implement the lifecycle; the application itself must still define what is **correct** and **fresh enough** for each business workflow.
