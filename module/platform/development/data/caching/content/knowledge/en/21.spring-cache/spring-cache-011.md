# Behavior When Methods Return Null or Throw Exceptions

> **Chapter:** Spring Cache  
> **Module:** `DATA_CACHING`

## 1. Two outcomes that look similar yet carry completely different meanings

A product lookup API uses Spring Cache:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView findProduct(String id) {
    return repository.findView(id); // May return null or throw an exception
}
```

When product `P42` exists, the method returns `ProductView`. When ID `P99` does not exist, the repository returns `null`. When the database times out, the repository throws `DataAccessException` or an application exception.

These three situations **must never be treated identically**:

1. **Found:** returns a valid value, usually a good candidate for caching.
2. **Confirmed not found:** returns `null` or `Optional.empty()`. May be negatively cached (*negative caching*) if the contract permits, with a fitting TTL and fully scoped keys.
3. **Unknown due to error:** method throws an exception from timeouts, network failures, or processing errors. **You cannot deduce the data does not exist**, and Spring Cache does not turn exceptions into cached negative results automatically.

Merely confusing situations 2 and 3 can turn a 10-second database outage into minutes of false 404 responses for every user.

In the **DATA_CACHING** module, caches must cut latency and source load while controlling **correctness, freshness, and capacity**. This lesson connects how Spring Cache handles `null`/exceptions with cache keys, TTL, eviction, invalidation, stampede protection, Caffeine, Redis, and multi-JVM operations.

### Learning objectives

After this lesson, you will be able to:

- Explain how `@Cacheable` handles methods returning objects, returning `null`, or throwing exceptions.
- Distinguish a **cache miss** from a **cache hit holding null** via `Cache.ValueWrapper`.
- Understand the roles of `allowNullValues`, `unless`, and differences across Caffeine/Redis providers.
- Recognize `Optional.empty()`, empty collections, and **negative caching** without confusing them with source errors.
- Separate **business/loader** exceptions from **cache provider** exceptions, and identify when `CacheErrorHandler` is invoked.
- Explain how exceptions affect `@CachePut`, `@CacheEvict`, and DB commit timing.
- Test `sync = true`, async results, retries, fallbacks, and multi-instance setups.
- Define metrics and cache policies that neither corrupt data nor trigger retry storms.

## 2. Three decision layers: annotation, Spring abstraction, cache provider

Spring Cache is an **abstraction**, not an independent cache engine. A request flows through these components:

```mermaid
flowchart TD
    A[Caller invokes Spring proxy] --> B[Cache interceptor]
    B --> C[Select CacheManager and Cache name]
    C --> D[Cache.get key]
    D --> E{Lookup result}
    E -- Hit with value --> F[Return value, skip method]
    E -- Hit with supported null --> G[Return null, skip method]
    E -- Miss --> H[Run method / source loader]
    E -- Provider error --> I[CacheErrorHandler / failure policy]
    I -->|Propagate| J[Throw exception]
    I -->|Ignore get error| H
    H --> K{Method result}
    K -- Value --> L[Put per policy]
    K -- Null --> M[Put null if permitted and not vetoed by unless]
    K -- Exception --> N[Propagate; do not put successful result]
    L --> O[Return value]
    M --> P[Return null]
```

This diagram **models the typical execution path**, not internal documentation for a specific Spring version. `condition`, `unless`, `sync`, provider error handling, and async adapters can alter branches.

### 2.1. Responsibilities of each layer

| Layer | Responsible for | Does not guarantee itself |
| --- | --- | --- |
| `@Cacheable` | Declaring region, key, cache conditions, result-storing rules | TTL, eviction, Redis replication, DB consistency |
| Spring cache interceptor | Deciding hit/miss, invoking method when needed, using `Cache` | Knowing which business exception means 404 vs. 503 |
| `CacheManager` | Returning cache regions by name | Sharing regions across JVMs automatically |
| `Cache` implementation | Storing/returning/evicting entries per provider | Key correctness, business null/error semantics |
| Local Caffeine | Fast lookups, TTL/eviction inside one JVM | Cross-JVM invalidation, durable source |
| Remote Redis | Shared cache across identically configured JVMs | Strong DB–Redis read-after-write, immunity to network failures |
| Application | Separating found/not-found/error, TTL, key scope, fallbacks | Skipping contracts simply because hit rate is high |

**Design rule:** the caching layer decides *whether `null` can be stored*; only the application decides *whether storing `null` is valid in business terms*.

## 3. `Cache.ValueWrapper`: hit-null differs from cache miss

A very common mistake is thinking:

```text
cache.get(key) == null  ⇔ method returned null
```

This is **false** for Spring's `Cache.get(Object key)` API.

### 3.1. Two levels of null

Spring uses `Cache.ValueWrapper` to signify entry presence:

```java
Cache cache = cacheManager.getCache("productViews");
if (cache == null) {
    throw new IllegalStateException("Region not configured");
}

Cache.ValueWrapper wrapped = cache.get("tenantA:P99");
if (wrapped == null) {
    // MISS: no entry present, or entry expired/evicted.
} else {
    Object value = wrapped.get();
    if (value == null) {
        // HIT holding null, IF the provider allows storing nulls.
    } else {
        // HIT with non-null value.
    }
}
```

| `Cache.get(key)` result | Meaning | Should method body run on `@Cacheable` read? |
| --- | --- | --- |
| Returns `null` wrapper | Cache miss | Normally **yes** |
| Returns wrapper, non-null `get()` | Cache hit | Normally **no** |
| Returns wrapper, `get()` is `null` | Cache hit holding null | Normally **no** |
| Throws runtime exception | Provider/cache access error | Depends on `CacheErrorHandler`/failure policy |

**Never use `Cache.get(key, SomeType.class)` directly to distinguish hit-null from miss** if typed retrieval returns `null` for both. Inspect the wrapper or count actual loader executions.

### 3.2. A quantitative example

Suppose `P99` is confirmed absent in the DB. If the region **allows valid null storage**:

```text
Request 1: Cache MISS → DB lookup P99 → null → cache null
Request 2: Cache HIT-NULL → return null → skip DB
Request 3: Cache HIT-NULL → return null → skip DB
```

If the region **disallows null storage**:

```text
Request 1: Cache MISS → DB lookup P99 → null → not cached
Request 2: Cache MISS → DB lookup P99 → null → not cached
Request 3: Cache MISS → DB lookup P99 → null → not cached
```

Both systems emit **identical null responses** yet generate drastically different DB call counts. A hit-null cache can curb **cache penetration**, provided not-found is confirmed, TTL is sufficiently short, and creation triggers invalidation.

## 4. Does `@Cacheable` automatically cache nulls?

There is no single answer **true for all providers/configurations**.

The Spring Cache abstraction separates entry presence from entry content; **whether nulls are stored** depends on the cache implementation/adapter and configuration.

### 4.1. General behavior table

| Configuration | Method returns null | Expected effect |
| --- | --- | --- |
| Provider/adapter allows nulls; no `unless` excluding null | May write a **null marker** | Subsequent calls may hit-null, skipping source |
| Provider forbids nulls | Cannot store null as a normal entry | May skip or fail on put, depending on implementation |
| `@Cacheable(unless="#result == null")` | `unless` is true | Skips putting null on normal result path |
| Method throws exception | No valid result | No entry created from failed result in normal `@Cacheable` flow |
| Method returns non-null wrapper representing `NOT_FOUND` | This is a valid object | Cached per TTL/policy unless excluded |

**Never infer from the name "Spring Cache" or "Redis" alone whether null is stored or skipped.** Inspect the manager, null-support flags, and provider version; write a two-call test measuring loader counts.

### 4.2. Caffeine: native core rejects nulls, Spring adapter can wrap them

Native Caffeine `Cache<K,V>` does not accept raw `null` as an entry value. Spring's `CaffeineCache`/`CaffeineCacheManager` can **adapt nulls using a sentinel/`NullValue`** when configured to allow them.

Example disabling null storage via Spring's adapter:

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
class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViews");
        manager.setAllowNullValues(false);
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(45))
            .recordStats());
        return manager;
    }
}
```

`setAllowNullValues(false)` configures policy **on the Spring adapter**. If methods can still return null and annotations omit `unless`, test **put-null behavior on your exact adapter version**, including potential exceptions, rather than assuming silent skipping.

When intentionally **not caching nulls**, express it explicitly on the annotation via `unless = "#result == null"` paired with consistent provider config.

### 4.3. Redis: null markers and serializers matter

`RedisCacheManager`/`RedisCacheConfiguration` have dedicated null policies and serializers. Example disabling null caching on a region:

```java
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
CacheManager cacheManager(RedisConnectionFactory connectionFactory) {
    RedisCacheConfiguration configuration =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofSeconds(30))
            .disableCachingNullValues();

    return RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(configuration)
        .build();
}
```

`disableCachingNullValues()` forbids storing nulls in that Redis cache configuration; exact behavior when attempting a null put must still be verified on your **Spring Data Redis version**. If null caching is enabled, the serializer/representation must be compatible with the null marker used by the adapter.

Never mix serializers arbitrarily across `StringRedisTemplate`, `RedisTemplate`, and `RedisCacheManager`: one key might write bytes another reader cannot decode, raising errors even when Java returned null cleanly.

### 4.4. Different regions may need different policies

`productViews` might disallow nulls to prevent stale not-founds, while `missingProductIds` uses a short negative TTL.

**Cache region names** are helpful boundaries for splitting TTL, serializer, and metric policies. Yet distinct region names do not create dedicated Redis nodes; keys still share deployment resources.

## 5. `unless="#result == null"`: intentionally skipping nulls

Simple usage:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0",
    unless = "#result == null"
)
public ProductView findProduct(String productId) {
    return repository.findView(productId);
}
```

When the method returns null, `unless` inspects the result and instructs Spring **not to write to the cache**. In normal synchronous execution:

```text
P99 request #1:
  lookup miss → load DB → null
  unless true → skip cache put

P99 request #2:
  lookup miss → load DB → null
  unless true → skip cache put
```

### 5.1. `condition` differs from `unless`

| Attribute | Evaluation timing | Available data | Meaning |
| --- | --- | --- | --- |
| `condition` | Before cache processing | Method args, invocation context | Should caching apply to this call? |
| `unless` | After method returns result | Method result (`#result`) and context | Should putting this result be skipped? |

Example:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0.productId()",
    condition = "#p0 != null && #p0.cacheEligible()",
    unless = "#result == null"
)
public ProductView find(ProductQuery query) {
    return repository.loadView(query);
}
```

`ProductQuery` is an application-defined type. This example is safe only if product ID alone suffices as key scope; in multi-tenant/localized systems, include those dimensions in the key or you risk returning wrong data despite a sound null policy.

### 5.2. `unless` does not remove pre-existing null entries

Suppose a previous deployment **already cached null** under `P99`. A new release adds `unless="#result == null"`. When requests hit-null, the method **does not run**, so `unless` has no new result to inspect and **does not delete the old entry**.

Consider:

- When old entries expire by TTL or evict.
- Whether changing cache namespace/key versions makes sense.
- Whether controlled invalidation/migration rollout is needed.
- Redis and Caffeine L1 across JVM versions may follow differing null policies during rollout.

**Never assume adding `unless` immediately fixes existing cached entries in production.**

### 5.3. `unless` does not automatically handle HTTP 404s

If a method returns `ResponseEntity.notFound().build()`, that is a **non-null object**. `unless="#result == null"` **does not** exclude it. Conversely, if a service throws `ResourceNotFoundException`, `unless` does not turn the exception into a cacheable null.

Decisions to cache 404s belong in the **business model layer**: return an explicit confirmed `NOT_FOUND` value, or use an explicit negative cache adapter with short TTL and invalidation.

## 6. `Optional.empty()` and empty collections do not share the same semantics

### 6.1. `Optional<ProductView>`

Example:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public Optional<ProductView> findProduct(String id) {
    return repository.findById(id);
}
```

Recent Spring Cache versions provide built-in `Optional` support: the inner value may be stored as the cached value, and `Optional.empty()` may be represented as a **null** result by the adapter/abstraction. On cache hits, Spring wraps the result back appropriately for the method signature.

**Consequence:** never assume `Optional.empty()` is stored as a raw `Optional` object in native Caffeine or Redis. Test against your **exact Spring version, cache provider, and serializer**, especially with `unless="#result == null"`; `#result` in cache SpEL may refer to the **unwrapped business value**, not the outer wrapper.

### 6.2. Empty collections are valid values

```java
@Cacheable(cacheNames = "productSearch", key = "#p0")
public List<ProductView> search(String query) {
    return repository.search(query); // May return List.of()
}
```

`List.of()` **is not null**. It represents a valid query with zero matching items and is cached normally.

Still, empty search results change when new products appear. TTL, admission, and invalidation still require explicit policies; never assign long TTLs simply because an empty list is tiny.

### 6.3. Business exceptions are not null

```java
public ProductView requireProduct(String id) {
    return repository.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
}
```

This method **throws an exception** when absent; standard `@Cacheable` does not cache thrown exceptions. To cache "confirmed absent", use an explicit **result type** or dedicated negative-caching adapter rather than expecting providers to interpret exception subtypes.

## 7. Negative caching: storing `NOT_FOUND` under control

Negative caching curbs repeated source queries for non-existent IDs, subject to rules:

- Non-existence is **confirmed by the authoritative source**.
- Short TTL proportional to how soon records may be created.
- Cache key includes **tenant, permission scope, locale, schema** whenever output depends on them.
- Invalidation or authoritative read after creation / read-your-writes per contract.
- Never cache network errors/DB timeouts as `NOT_FOUND`.

### 7.1. Using an explicit result object

```java
enum LookupStatus {
    FOUND,
    NOT_FOUND
}

record ProductLookup(
    LookupStatus status,
    ProductView value,
    long sourceVersion
) {
    static ProductLookup found(ProductView value, long version) {
        return new ProductLookup(LookupStatus.FOUND, value, version);
    }

    static ProductLookup notFound(long version) {
        return new ProductLookup(LookupStatus.NOT_FOUND, null, version);
    }
}
```

`ProductLookup` is a **non-null object**, even when `value` is null inside `NOT_FOUND`:

```java
@Cacheable(
    cacheNames = "productLookups",
    key = "#p0",
    unless = "#result == null"
)
public ProductLookup loadLookup(ProductKey key) {
    return repository.findView(key)
        .map(v -> ProductLookup.found(v, v.sourceVersion()))
        .orElseGet(() ->
            ProductLookup.notFound(repository.currentVersion(key)));
}
```

This is an **illustrative application model**; `ProductKey`, `ProductView`, and repository APIs are app-provided. `repository.currentVersion(key)` illustrates a separate metadata fetch, not a Spring API. In production, read data and version consistently rather than risking a race across two queries.

**Never cache `ERROR` as a status inside `ProductLookup` under the same TTL merely because it is also non-null.** If errors are wrapped in result objects, enforce separate policies so transient failures never enter negative caches.

### 7.2. Positive and negative results need separate TTLs

| Result type | Illustrative TTL | Why different? |
| --- | --- | --- |
| `FOUND` | 120 seconds | Existing entities may stay stable longer |
| `NOT_FOUND` | 10 seconds | Avoid serving 404 long after entity creation |
| Timeout/5xx | Never cache as `NOT_FOUND` | Does not prove entity absence |
| Permission denied | Never share negative entry across wrong scope | Permissions change by user/tenant |

These are **hypothetical values**, not universal TTL defaults. Use **separate cache regions** with different TTLs or **per-entry expiry** in the provider (e.g., Caffeine `Expiry`) when needed; Spring Cache does not assign TTLs based on Java enums automatically.

### 7.3. After creating a product

```text
t0:  find P99 → NOT_FOUND cached for 10s
t1:  INSERT P99 into database → COMMIT
t2:  invalidate negative entry P99 across affected tiers
t3:  find P99 → reads fresh data / >= required source version
```

Without invalidation, users keep getting 404 until the negative TTL expires. Some apps tolerate short eventual consistency windows; those requiring read-your-writes must design min-version/source-bypass or reliable invalidation.

### 7.4. Never confuse negative caching with tombstones

`NOT_FOUND` means **"the source currently sees no such object"**. A versioned tombstone is an **intentional deletion marker** blocking old loaders from resurrecting deleted values. The concepts are related yet not unconditionally interchangeable.

## 8. When a method throws an exception: normal `@Cacheable` flow

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView load(String id) {
    if (sourceUnavailable()) {
        throw new IllegalStateException("DB unavailable");
    }
    return repository.loadView(id);
}
```

On a **cache miss**, when the method body throws an exception:

1. No normal result exists for Spring to write from that call.
2. The exception normally propagates to the caller through Spring invocation.
3. No "negative null" is created automatically from the exception.
4. Subsequent requests miss again and call the source unless fallback/circuit-breaker strategies or valid cached entries exist.

**Spring Cache does not automatically cache exceptions via `@Cacheable` alone.** If intentionally caching a failure outcome, design semantics, TTL, permissions, and recovery explicitly—and avoid doing so for transient source errors.

### 8.1. Timeline of a failing source

```mermaid
sequenceDiagram
    participant A as Client A
    participant C as Spring Cache / provider
    participant DB as Database
    participant B as Client B
    A->>C: get(P42)
    C-->>A: Miss
    A->>DB: load(P42)
    DB-->>A: Timeout exception
    Note over C: No normal result put
    B->>C: get(P42)
    C-->>B: Miss
    B->>DB: load(P42) again
```

If many requests miss simultaneously during a DB outage, not caching exceptions means **the source gets hit repeatedly**. That is a retry-storm/cache-stampede problem. The fix is not caching timeouts as 404, but **deadlines, circuit breakers, bounded retries, bulkheads, rate limits**, or stale-on-error if business policy permits.

### 8.2. What if a valid entry already existed before the source failed?

With `@Cacheable` and a **valid cache hit**, the method body normally **does not run**, so expected repository exceptions do not occur on that call.

Still, this **does not guarantee freshness safety**: the entry might be stale, revoked in permissions, or below min-version. Flows requiring real-time accuracy must bypass cache, check versions, or read the authoritative source.

### 8.3. Exceptions before vs. after side effects inside the method

Suppose a method:

```text
1. Writes to the database successfully.
2. Fails sending an event and throws an exception.
3. Spring skips caching the failed invocation's result.
```

Skipping cache put **does not mean the database rolled back**. Separate source transactions from cache lifecycles; analyze all side effects against real transaction boundaries, especially across DB commits, event outboxes, and cache invalidation.

## 9. Cache provider exceptions differ from source method exceptions

Two independent failure paths exist:

**Source/loader error**:

```text
Cache miss → repository.load(P42) → DB timeout
```

**Cache provider error**:

```text
@Cacheable → Cache.get(P42) → Redis timeout / serializer exception
```

The second occurs **before the method is ever invoked**. Spring provides the `CacheErrorHandler` interface to handle exceptions thrown by cache operations (`get`/`put`/`evict`/`clear`).

### 9.1. Which errors is `CacheErrorHandler` for?

| Error | Origin | Is `CacheErrorHandler` the main handler? |
| --- | --- | --- |
| Repository throws `DataAccessException` | Method/loader | **No**; handle in service/fallback logic |
| Business validation throws exception | Method | **No** |
| Redis `GET` timeout | Cache access | **Yes**, via get-error handler |
| Redis `PUT` fails after source load | Cache put | **Yes**, via put-error handler |
| Cache evict fails | Cache invalidation | **Yes**, via evict-error handler |
| Cache clear fails | Cache clear | **Yes**, via clear-error handler |
| Value belongs to wrong tenant on hit | Business correctness | **No**; handler cannot detect this |

Handlers have no magic ability to classify business errors. **Never treat `CacheErrorHandler` as a global exception handler for controllers or repositories.**

### 9.2. Default vs. custom policies

In standard Spring Cache setups, default handlers like `SimpleCacheErrorHandler` **rethrow runtime exceptions from cache operations**. Consequently, a Redis failure can fail requests **even while the database is healthy**.

You can configure the handler to ignore `GET` errors and fall back to the source (*fail-open on cache read*), provided you weigh:

- A Redis outage converts all hits into misses, spiking DB QPS abruptly.
- If the DB cannot absorb that load, un-throttled fail-open cascades outages.
- If freshness/authorization relies on version metadata, fallbacks must uphold the contract.
- When cache `PUT`/`evict` fails, handling **differs from `GET`**: ignoring evict errors can leave severely stale values behind.

**Never apply "ignore all cache errors" uniformly across all operations.**

## 10. Example handler ignoring cache read errors while keeping write/delete strict

Illustrative Spring Cache configuration:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.SimpleCacheErrorHandler;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheFailureConfiguration implements CachingConfigurer {
    private final CacheErrorHandler strict = new SimpleCacheErrorHandler();

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException exception, Cache cache, Object key) {
                // Illustrative: log + increment cache_get_error metric here.
                // Not throwing => allows fallback to method loader.
                // Must be paired with source bulkheads/rate limits.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException exception, Cache cache,
                    Object key, Object value) {
                strict.handleCachePutError(exception, cache, key, value);
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException exception, Cache cache, Object key) {
                strict.handleCacheEvictError(exception, cache, key);
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException exception, Cache cache) {
                strict.handleCacheClearError(exception, cache);
            }
        };
    }
}
```

**This illustrates error classification**, assuming a matching `CacheManager` is already configured; it is not copy-paste production config. Real implementations must log/emit metrics with **error + `cacheName` + provider + operation**, omitting raw keys containing sensitive data. Put/evict policies vary according to business correctness requirements and retry/reconciliation capabilities.

### 10.1. What does ignoring `GET` errors actually do?

On the normal `@Cacheable` path, when the handler does not rethrow a `GET` error, the interceptor **treats it like a cache miss and calls the method**. However:

- The source loader can also fail → source exception still propagates.
- After loading succeeds, cache `PUT` can fail too → put handler decides outcome.
- Nothing automatically limits concurrent fallbacks; a source concurrency budget is required.
- Multi-JVM requests for the same key can burst while Redis is unreachable.

Hence **fault injection** is vital: turn off Redis in test/canary and measure DB QPS, p99, and error rates rather than checking HTTP 200 once.

### 10.2. Why can `PUT` error handling matter?

```text
DB load P42 → v8 succeeded
Redis PUT P42 → timeout
```

Propagating put errors returns HTTP 500 **even though the source returned valid data**. Ignoring put failures lets that request return v8, while subsequent requests keep missing and hitting the DB. Choose based on **SLO, consistency, and operability**; always measure `cache_put_error` and plan recovery.

Never treat `put` failure as proof the DB did not commit; caching and DB persistence are separate operations.

## 11. `@CachePut` when methods return null or throw exceptions

`@CachePut` differs from `@Cacheable`: it **normally always calls the method** and updates the cache with the result after successful execution, per `condition`/`unless`/provider.

```java
@CachePut(
    cacheNames = "productViews",
    key = "#p0",
    unless = "#result == null"
)
public ProductView updateView(String id) {
    return repository.rebuildView(id); // May return null
}
```

### 11.1. Cases to distinguish

| Method outcome | Typical `@CachePut` behavior |
| --- | --- |
| Returns valid value | Attempts to put value per policy |
| Returns null, `unless="#result == null"` | Does not put null |
| Returns null, provider allows nulls without `unless` | May put null marker |
| Returns null, provider forbids nulls without exclusion | Adapter-dependent: may error or handle otherwise |
| Throws exception | No normal result to put |
| Returns value yet cache put fails | Per `CacheErrorHandler`: request may fail or proceed |

### 11.2. Trap: skipping `PUT` does not delete the old value

```text
Cache currently holds P42=v7
updateView(P42) finishes and returns null
unless true → skips PUT
Cache may still retain P42=v7
```

**Not storing null** does not equal **invalidating the old entry**. When records are deleted or invalidated, pair with proper post-commit **eviction/invalidation**. This is critical whenever an update method returns null to signify "deleted" or empty payload.

## 12. `@CacheEvict` and exceptions: deletion timing is a consistency decision

`@CacheEvict` is commonly used to remove entries after data changes:

```java
@CacheEvict(cacheNames = "productViews", key = "#p0")
public void updateProduct(String id, UpdateCommand command) {
    repository.update(id, command);
}
```

By default `beforeInvocation = false`: eviction executes **after the method completes normally** per the cache interceptor.

### 12.1. When the method throws an exception

| Configuration | Method succeeds | Method throws exception |
| --- | --- | --- |
| `@CacheEvict(beforeInvocation=false)` (default) | Normally evicts post-invocation | Normally **skips eviction** on error path |
| `@CacheEvict(beforeInvocation=true)` | Evicts before method | **Already evicted** before knowing if method succeeded or threw |

Example:

```java
@CacheEvict(
    cacheNames = "productViews",
    key = "#p0",
    beforeInvocation = true
)
public void updateProduct(String id, UpdateCommand command) {
    repository.update(id, command);
}
```

`beforeInvocation=true` shrinks the risk of missing eviction if a method throws **after mutating the source**, yet creates a new hazard:

```text
t1: Evict P42 from cache
t2: Concurrent request misses → reads DB v7 (writer uncommitted)
t3: Cache repopulated with v7
t4: Writer commits DB v8
t5: No post-commit eviction remains
→ Cache may keep v7
```

**Do not flip `beforeInvocation=true` across the board to "ensure consistency".** It trades one ordering for another without solving transaction races.

### 12.2. `@Transactional` and `@CacheEvict` do not create a two-system transaction

```java
@Transactional
@CacheEvict(cacheNames = "productViews", key = "#p0")
public void updateProduct(String id, UpdateCommand command) {
    repository.update(id, command);
}
```

Execution order between transaction advice and cache advice must be verified against AOP configuration. Never assume:

```text
Method returned  ⇒ DB COMMITTED ⇒ Cache SAFELY EVICTED
```

Even when eviction is placed **after commit**, a window exists if the process crashes or Redis fails between DB commit and invalidation. When invalidations must never drop:

- Use after-commit callbacks/events with verified semantics.
- Use **transactional outbox**/durable invalidation records when replay guarantees are needed.
- Attach `sourceVersion`/generations/tombstones to stop old loaders publishing stale data.
- For read-your-writes, bypass cache or validate min-version on read paths.

### 12.3. Evict failure is not like get failure

"On cache failure, ignore and read DB" does not apply universally. `Cache.get` errors can fall back to the source; **evict errors** leave **TTL-valid yet business-stale entries** behind. Enforce metrics, retries/outbox/versioning, and fail-closed choices when required.

## 13. Caching nulls across Caffeine L1 and Redis L2: policy mismatch risks

Suppose a service uses Caffeine L1 and Redis L2:

```mermaid
flowchart LR
    A[Request P99] --> L1[Caffeine L1 per JVM]
    L1 -->|Miss| L2[Shared Redis L2]
    L2 -->|Miss| DB[(Database)]
    DB -->|Confirmed NOT_FOUND| L2
    L2 -->|Populate per policy| L1
```

If Redis L2 stores nulls while Caffeine L1 **forbids** them, the same ID can:

- Hit-null in L2 after missing L1.
- Fail to populate L1.
- Keep issuing Redis GETs on every request even though the DB is protected.

Conversely, if Caffeine L1 holds negative entries longer than Redis L2, **L1 can keep returning stale 404s** after Redis and the DB have the new product.

### 13.1. Cross-tier policy consistency

| Issue | Mandatory question |
| --- | --- |
| Null representation | Do L1 and L2 distinguish miss vs. hit-null identically? |
| Negative TTL | Could L1 hold 404s past the business bound? |
| Invalidating creates | After INSERT commit, which tiers clear negative entries? |
| Multi-JVM L1 | Do all JVMs receive invalidations, or enforce hard TTL/versions? |
| Serialization | Does Redis store `NullValue`/sentinels compatible with Java return types? |
| Fallbacks | Does a Redis outage dump all L1 misses straight onto the DB? |
| Metrics | Are L1 negative hits, L2 negative hits, and origin not-founds tracked separately? |

A bare `CompositeCacheManager` does not design L1→L2 read-through or align null/exception semantics. Multi-tier adapters require **explicit contracts for put/evict/failure**, not just lookups.

## 14. `sync = true` and exceptions while the same key misses

`@Cacheable(sync = true)` asks Spring/the provider to coordinate value computation synchronously when supported:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0",
    sync = true
)
public ProductView find(String id) {
    return repository.loadView(id);
}
```

**Common Spring Cache restrictions:**

- Only one cache may be targeted by a `sync` operation.
- Combining with `unless` is unsupported under `sync=true` semantics.
- Synchronization scope depends on the provider; local Caffeine provides no cross-JVM distributed single-flight.
- Does not replace source concurrency limits when many distinct keys miss together.

### 14.1. When the loader succeeds

Within one native cache instance, concurrent callers missing the same key can coalesce onto one loader via `Cache.get(key, Callable)`/provider support. Once a valid response returns, callers share the result per contract.

### 14.2. When the loader throws an exception

```text
100 callers miss P42 together
  ↓
Provider coordinates same-key load
  ↓
Loader hits DB timeout
  ↓
Callers receive error/fallback per implementation
  ↓
No cached success value stored
  ↓
Subsequent requests may try loading again
```

**Single-flight is not a circuit breaker.** If the loader fails continuously, subsequent waves trigger new failed loads; across multiple keys and JVMs, source load can still surge. Pair with bounded retries, deadlines, bulkheads, backoff, and graceful degradation.

### 14.3. `sync=true` and null

When `valueLoader` returns null, outcomes depend on the provider's null-storage support and how the sync API returns results. Because `unless` cannot exclude nulls with `sync=true` in standard modes, **select compatible configs/policies or a custom adapter** for the desired semantics, and integration-test on the real provider.

If negative TTL must differ from positive TTL, split into two regions or use a supporting provider expiry policy; never expect `sync=true` to design negative caching automatically.

## 15. Async and reactive returns: exceptions can surface after the method returns

In modern applications, methods can return:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public CompletableFuture<ProductView> findAsync(String id) {
    return repository.findAsync(id);
}
```

This method can **return a non-failed future immediately**, while that future **completes exceptionally later**. That differs from a synchronous method throwing directly.

Modern Spring Framework releases (notably from **6.1** for supported async/reactive return types) adapt `CompletableFuture` and certain Reactor types, **depending on cache implementation and async mode config**. Never assume all Spring versions or `CacheManager`s cache futures/results with identical semantics.

### 15.1. Scenarios that must be tested

| Case | What to verify |
| --- | --- |
| Method throws before creating future | No successful result cached |
| Future completes with value | Value cached per version/provider rules |
| Future completes with null | Null policy/`unless`/serialization apply cleanly |
| Future completes exceptionally | Failed result never silently cached as "success" |
| Async cache `GET` timeout | Handler/fallback runs; expected exception reaches caller |
| Two future loaders for same key | Provider actually coalesces loaders |
| Caller cancels future | Cancellation impact on shared loader/cached value |
| Retry after timeout | No unintended duplicate calls/side effects |

### 15.2. Reactor `Mono` and `Flux`

With `Mono<T>`/`Flux<T>`, distinguish:

- `Mono.empty()` completes without emitting a value; not universally identical to Java `null` across all adapters.
- `Mono.error(e)` is an error completion, not `NOT_FOUND`.
- `Flux<T>` can emit multiple items; cache adapters may collect/serialize per implementation/version.
- Backpressure, cancellation, and lazy subscription mean "method call count" may not equal "source subscription/execution count".

Never use `Thread.sleep` to guess when async/reactive cache puts finish. Test using completion signals, controlled schedulers, or reactive test utilities against real providers, covering error/timeout paths.

## 16. Cache errors must never accidentally change HTTP semantics

An API returns:

| Event | Illustrative HTTP | Should it be cached? |
| --- | --- | --- |
| Product found | 200 | May cache valid value |
| Product ID confirmed absent | 404 | May short-term negative-cache per key scope |
| Source data unavailable | 503 | Never fold into long 404 cache |
| Repository timeout | 504/503 per gateway | Never treat timeout as `NOT_FOUND` |
| Permission denied | 403 | Avoid caching under user/permission-less keys |
| Input validation error | 400 | Typically handled outside read-through cache |
| Redis outage while DB healthy | Possibly 200 if fallback works | Must bound source load and record cache-error metrics |

Status codes are **illustrative per application exception mapping**, not returned automatically by Spring Cache. `@ControllerAdvice`/HTTP layers map exceptions and responses while the cache layer manages keys/values.

### 16.1. Never cache response objects to bypass authorization

Even when intentionally caching HTTP 404s, results may depend on tenant, locale, or permissions. A user lacking permission to view a product does not mean the product is absent for everyone.

**Avoid keying solely by `productId`** on permission-scoped data; authenticate and authorize where required. `cacheName`/prefixes are not security boundaries.

## 17. Why does TTL affect null/negative cache freshness?

Suppose a product does not exist at t0, then is created at t1:

```mermaid
sequenceDiagram
    participant A as Client A
    participant C as Negative cache P99
    participant DB as Database
    participant W as Writer
    A->>C: GET P99
    C-->>A: Miss
    A->>DB: find P99
    DB-->>A: NOT_FOUND
    A->>C: Cache NOT_FOUND TTL 30s
    W->>DB: INSERT P99
    DB-->>W: COMMIT
    A->>C: GET P99
    C-->>A: HIT NOT_FOUND if not invalidated
    Note over A,DB: DB has P99 yet cache still returns negative
```

If the business tolerates up to 30 seconds of eventual consistency on creates, a 30-second negative TTL may suffice. If the creator must **immediately read** the newly created product, enforce post-commit invalidation, min-version checks, or bypasses.

### 17.1. TTL does not eliminate loader races

A loader reading `NOT_FOUND` before `INSERT` commits yet finishing **after invalidation** can write the negative result back into the cache. `@Cacheable` does not know the loader observed stale state.

Constraint-dependent fixes:

- `sourceVersion`/generations and stale-write rejection.
- Versioned tombstones/markers if needed.
- Invalidation protocols aware of in-flight loaders.
- Authoritative source reads when immediate freshness is required.

Never extend TTLs to "cut DB call ratios" while leaving such data inconsistencies unresolved.

### 17.2. Provider-specific expiration

Local Caffeine typically uses `expireAfterWrite`/`expireAfterAccess` or custom `Expiry`; Redis sets TTLs per cache config and Redis server clocks. Never assume `@Cacheable` controls expiration durations or clocks.

To test Caffeine TTLs, inject a `Ticker`; to test Redis TTLs, use a test Redis server. **JVM `Ticker`s never expire Redis keys.**

## 18. Testing null caching through a Spring-managed proxy

Minimal **Spring Test + JUnit 5** example distinguishing hit-null from skip-null. The test creates a dedicated `ConcurrentMapCacheManager` to test **Spring abstraction behavior**; Redis and Caffeine require separate integration tests due to differing null-storage and serialization rules.

### 18.1. Test fixture

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;

record ProductView(String id) {}

class FakeRepository {
    final AtomicInteger calls = new AtomicInteger();
    volatile ProductView result;
    volatile boolean fail;

    ProductView find(String id) {
        calls.incrementAndGet();
        if (fail) {
            throw new IllegalStateException("source failed");
        }
        return result;
    }
}

@Service
class ProductQueries {
    private final FakeRepository repository;

    ProductQueries(FakeRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "nullableProducts", key = "#p0")
    public ProductView nullable(String id) {
        return repository.find(id);
    }

    @Cacheable(
        cacheNames = "nonNullProducts",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductView skipNull(String id) {
        return repository.find(id);
    }
}

@Configuration
@EnableCaching
class TestCacheConfig {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager(
            "nullableProducts", "nonNullProducts");
    }

    @Bean
    FakeRepository fakeRepository() {
        return new FakeRepository();
    }

    @Bean
    ProductQueries productQueries(FakeRepository repository) {
        return new ProductQueries(repository);
    }
}
```

**This test fixture is solely for testing** and assumes compatible Spring Framework/JUnit imports and dependencies. `ConcurrentMapCacheManager` normally supports null caching via marker adaptation by default; verify `allowNullValues` on your active version. When declaring `@Bean ProductQueries`, `@Service` on the class serves only as documentation rather than needing duplicate beans; **avoid enabling component scanning over the same class if it causes duplicate beans**.

### 18.2. JUnit 5: cached null counts as a hit

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(TestCacheConfig.class)
class NullCachingTest {
    @Autowired ProductQueries queries;
    @Autowired FakeRepository repository;
    @Autowired CacheManager manager;

    @BeforeEach
    void reset() {
        manager.getCache("nullableProducts").clear();
        manager.getCache("nonNullProducts").clear();
        repository.calls.set(0);
        repository.result = null;
        repository.fail = false;
    }

    @Test
    void storesNullWhenProviderAllowsIt() {
        assertNull(queries.nullable("P99"));
        assertNull(queries.nullable("P99"));

        assertEquals(1, repository.calls.get());
        var wrapped =
            manager.getCache("nullableProducts").get("P99");
        assertNotNull(wrapped);      // Entry exists.
        assertNull(wrapped.get());   // Entry holds null.
    }

    @Test
    void unlessSkipsNullCaching() {
        assertNull(queries.skipNull("P99"));
        assertNull(queries.skipNull("P99"));

        assertEquals(2, repository.calls.get());
        assertNull(manager.getCache("nonNullProducts").get("P99"));
    }

    @Test
    void exceptionDoesNotCreateSuccessEntry() {
        repository.fail = true;
        assertThrows(IllegalStateException.class,
            () -> queries.nullable("P42"));

        repository.fail = false;
        repository.result = new ProductView("P42");
        assertEquals(new ProductView("P42"), queries.nullable("P42"));
        assertEquals(2, repository.calls.get());
    }
}
```

This test must call `queries` **through the Spring-managed bean** so proxies/interceptors run. Direct `new ProductQueries(...)` calls skip annotations.

### 18.3. A note on test ordering and cache state

Never rely on `@Test` execution order. Each test must reset cache regions and repositories; if running parallel tests sharing one Spring context, calling `clear()` causes interference. Isolate contexts/fixtures or disable parallelism for tests sharing cache state.

## 19. Testing against real Caffeine and Redis to know provider behavior

Abstraction tests with `ConcurrentMapCacheManager` **do not prove** other providers behave identically.

### 19.1. Caffeine integration tests

1. Configure `CaffeineCacheManager` with `allowNullValues = true`, short TTL, and valid cache name.
2. Call a null-returning method twice and count repository invocations.
3. Inspect `Cache.ValueWrapper` and native cache stats if needed.
4. Re-run with `allowNullValues = false`; document exact null-put outcome (skip vs. error).
5. Add `unless="#result == null"`; verify no null entry is created.
6. Use a `Ticker` to test TTL boundaries without real waiting.
7. Verify Caffeine L1 across two JVMs **does not share** negative entries.

### 19.2. Redis integration tests

1. Use a test Redis instance/cluster with a separate namespace and real `RedisCacheManager`.
2. Test both with and without `disableCachingNullValues()`.
3. Verify full Redis keys/prefixes and serializers for both values and null markers.
4. Call the same key twice; count DB invocations and check Redis `TTL`/`PTTL` against server time.
5. Inject Redis timeouts on `GET`/`PUT`; observe default vs. custom handler responses.
6. Test method exceptions: ensure Redis never stores source errors as `NOT_FOUND`.
7. Test negative invalidation after `INSERT` commit and retries on cache timeouts.
8. For Redis Cluster, check hash slots/routing when multiple keys are handled together.

Never run `FLUSHALL` or disrupt production Redis for testing. Use dedicated test namespaces/instances and controlled fault injection.

### 19.3. Testing handlers with a fault-injecting cache

Build a fake `Cache` implementation configured to throw on `get` or `put`, wire it into a test `CacheManager`, and verify:

| Test | What to observe |
| --- | --- |
| `get` throws, default handler | Cache exception reaches caller |
| `get` throws, ignoring handler | Interceptor falls back to method and source |
| `get` ignored yet source throws | Source exception still reaches caller |
| `put` throws, propagating handler | Source loaded yet request may fail |
| `put` throws, ignoring handler | Request succeeds yet next call misses again |
| `evict` throws | Invalidation missing; recovery needed |
| Source timeout after negative hit | Test separates source skipped on hit from real source failure |

When testing handlers, keep **the exact Spring Cache version** and AOP path as production; never extrapolate from unit tests calling `handleCacheGetError` directly.

## 20. Behavior matrix for policy decisions

| Situation | Cache result? | Fall back to source? | Watch out for |
| --- | --- | --- | --- |
| Valid found v8 | Usually yes | Not needed on hit | TTL, key scope, version |
| Confirmed not found | Conditionally | On negative miss/expiry | Short TTL, invalidate after create |
| Java null of unknown cause | **Not yet** | Clarify semantics first | Never turn timeouts into 404 |
| Valid `Optional.empty()` | Conditionally | On expiry | Unwrap/`NullValue` semantics per Spring/provider |
| Valid empty list | Possible | On miss | Search query cardinality and freshness |
| Repository timeout/503 | Never cache as `NOT_FOUND` | Per deadline and circuit breaker | Avoid retry storms |
| Business exception | No by default | Per contract | Never cache raw `Throwable` |
| Redis GET timeout | No reliable lookup result | Possible fail-open within budget | `CacheErrorHandler` |
| Redis PUT timeout | Uncertain if entry stored | Per policy | Idempotent retries, source result |
| Redis EVICT timeout | Stale entry may linger | Reconcile/outbox/version | Never assume ignoring is safe |
| Update throws after DB commit | No normal cached result | Re-read source/inspect transaction | Eviction may have been skipped |
| Null cached in Caffeine L1 | May hit-null | Skips Redis/DB on hit | Negative TTL and L1 invalidation |
| Null cached in Redis L2 | May hit-null | Skips DB on hit | Serializer, cross-JVM visibility |

### 20.1. Pragmatic design rules

Choose one of three policies explicitly:

1. **Skip-null:** never cache nulls; simple yet risks repeated DB lookups.
2. **Cache confirmed `NOT_FOUND`:** only verified negative results, with short TTL and invalidation.
3. **Use result envelopes:** every business outcome explicitly modeled, while transient errors remain handled separately.

Never let **provider defaults** dictate business behavior merely because "it caches nulls by default".

## 21. Observability: hit-null shields the DB yet can prolong 404s

A cache dashboard showing only `hit_rate` is rarely sufficient:

```text
cache_lookup_total{cache_name,tier,result=hit_value|hit_null|miss|error}
cache_method_total{operation,outcome=value|null|exception}
cache_put_total{cache_name,outcome=success|skip_null|error}
cache_evict_total{cache_name,outcome=success|error}
negative_cache_hit_total{data_group}
origin_read_calls_total{dependency,reason}
origin_read_duration_seconds{dependency}
api_request_duration_seconds{endpoint}
api_error_total{endpoint,category}
stale_response_total{data_group}
cache_invalidation_delay_seconds{data_group}
```

These are **suggested custom-instrumented metric names**; Spring does not automatically export all of them with matching labels. Some providers do not split `hit_null` from `hit_value`; apps may need adapter/service-level instrumentation.

### 21.1. Never mix differing denominators

Suppose in 1 minute:

```text
API requests            = 10,000
Valid positive hits     = 6,000
Confirmed negative hits = 2,000
Cache misses            = 1,500
Cache provider errors   =   500
Actual origin calls     = 2,100 (includes refreshes/retries)
```

```text
Healthy lookup hit rate
  = (6,000 + 2,000) / (6,000 + 2,000 + 1,500)
  ≈ 84.21%

Negative hit share among all API requests
  = 2,000 / 10,000 = 20%
```

**Never claim source load dropped by exactly 84.21%**: source calls reflect misses, bypasses, refreshes, retries, fan-outs, and coalescing. Moreover, high negative hit rates can signal bot scans or bad IDs rather than meaning all 404s deserve long TTLs.

### 21.2. Error metrics must isolate root causes

If the repository times out, that is an **origin exception**; if Redis `GET` times out, that is a **cache provider error**. If the source returns `NOT_FOUND`, that is a **business negative result**. Each triggers different remediation.

Never attach `productId`, raw cache keys, or emails as metric labels: high cardinality and data-leak risks.

## 22. Cache stampedes after source failures and defenses

Suppose a service receives 2,000 RPS at a typical 90% hit rate; the source sees ~200 miss requests/s if each miss loads once.

When Redis fails and a handler **ignores all cache `GET` errors**, source demand can jump near 2,000/s—**10 times** the prior miss rate—before factoring in Caffeine L1, single-flight, or other shields.

```text
RPS = 2,000
Normal miss rate = 10% → ~200 miss requests/s
Cache outage     = 100% cache unusable → ~2,000 fallback requests/s
```

If the DB sustains only 500 reads/s, un-bounded fail-open spreads the outage.

### 22.1. Additional protective layers

- **Per-key single-flight** within instance/provider scope to curb duplicate concurrent loads.
- **Global bulkheads** bounding total in-flight keys, not just same-key concurrency.
- **Separate deadlines** for cache `GET` and origin loads; never exhaust the whole timeout budget on Redis before falling back.
- **Circuit breakers** to avoid hammering failing Redis or DBs.
- **Bounded retries** with jitter and idempotency checks; never retry endlessly.
- **Stale-on-error** only where business contracts permit with hard caps/`sourceVersion`.
- **Throttled warm-up/refresh** so recovering services do not flood the origin.

Never cache exceptions automatically to curb stampedes; that turns brief glitches into prolonged permission/freshness violations.

## 23. Runbook for "strange" nulls or exceptions

### Case A — Method returns null on first call, skips DB on second call

1. Check whether the provider allows cached nulls.
2. Inspect `Cache.ValueWrapper` to confirm **hit-null**.
3. Check if the annotation has `unless="#result == null"`.
4. Verify null genuinely means **confirmed `NOT_FOUND`**.
5. Check TTL, key scope, and post-create invalidation.

### Case B — Method always queries DB for non-existent IDs

1. Check whether `unless` skips null or the provider forbids nulls.
2. Check if it is a true cache miss or proxy bypass (self-invocation).
3. Check if keys vary per request or lack canonicalization.
4. Consider an explicit negative result object/region with short TTL.
5. Measure source calls and avoid caching transient failures as negatives.

### Case C — Redis failure returns HTTP 500 despite healthy DB

1. Separate `Cache.get` errors from repository errors.
2. Inspect default vs. custom `CacheErrorHandler`.
3. Enforce deadlines and track provider error rates.
4. If enabling fail-open, **cap fallback load**.
5. Test Redis failovers/cold starts and source saturation.

### Case D — Update succeeds yet cache still serves stale data

1. Verify DB **actually committed**.
2. Check if `@CachePut` null result was skipped by `unless` while old value remained.
3. Verify `@CacheEvict` `cacheName`, entry key, and selected manager.
4. Inspect `beforeInvocation`, transaction advice, and after-commit timing.
5. Check in-flight loaders, Redis L2, and all Caffeine L1s.
6. Apply versioning/outbox/invalidation retries when needed.

### Case E — Tests pass locally yet behave differently in production

1. Are local tests using `ConcurrentMapCacheManager` while production uses Caffeine/Redis?
2. Do native caches use different null markers/serializers?
3. Are Spring Framework/Boot/Data Redis versions different?
4. Do requests actually cross Spring proxies?
5. Are multiple JVMs, Redis replica lag, TTL/eviction, or cache timeouts involved?

## 24. Practice exercise: designing policy when the source returns null or errors

### 24.1. Context

A service has:

```text
productViews (Caffeine L1 + Redis L2)
  - Product views are heavily read
  - Negative results occur for missing IDs
  - Users can create a new product right after seeing a 404
  - DB may timeout for a few seconds during maintenance
  - API p99 SLO and source QPS are bounded
```

### 24.2. Requirements

1. Choose how to represent `FOUND`, `NOT_FOUND`, and `ERROR` at the service boundary.
2. Choose skip-null vs. negative caching; explain TTL/invalidation on `INSERT`.
3. Show how to inspect `Cache.ValueWrapper` to identify cached nulls.
4. Configure Caffeine or Redis to test allowing/forbidding nulls; test against each real provider.
5. Add `unless="#result == null"` and prove two null requests produce **two source calls** when uncached.
6. Write a test where a loader throws and the source later recovers, ensuring exceptions are not cached as successes.
7. Write a test for Redis `GET` failures, comparing the default handler vs. custom fallback policy.
8. Write a test for `PUT`/evict failures after DB commit, identifying staleness risks.
9. Compare `@CacheEvict(beforeInvocation=true)` vs. default using a concurrency timeline.
10. Test `sync=true` with concurrent callers; explain provider single-flight scope.
11. Add Caffeine L1 across two JVMs; verify negative invalidation after create and hard freshness bounds.
12. Measure origin calls, positive/negative cache hits, errors, p95/p99, memory/evictions, and TTLs.

### 24.3. Acceptance matrix

| Scenario | Passing outcome |
| --- | --- |
| Null + provider permits + no `unless` | First call loads; subsequent calls may hit-null |
| Null + `unless="#result == null"` | Null uncached; source invoked again |
| `Optional.empty()` | Unwrap/null semantics verified on real Spring/provider |
| Empty list | Treated as valid business value, not raw null |
| Loader exception | No success entry cached; exception/response matches contract |
| Cache `GET` failure | Explicit handler policy; fallback never overloads DB |
| Cache `PUT` failure | Outcomes/metrics reflect error; stale data not ignored |
| Cache `EVICT` failure | Retry/reconciliation/consistency policy active |
| Update method returns null | Old cached value never retained against contract |
| Negative cache after create | `NOT_FOUND` entry invalidated/expired within SLO |
| Slow loader after invalidation | Does not publish/serve stale version against contract |
| Multi-JVM Caffeine | Does not assume cached nulls share or cross-invalidate |
| Redis null marker | Serializer/key schema compatible across JVMs |
| Failing async future | Never treated as a cached success result |
| Cache outage | API p99 and source QPS stay within fallback budget |

## 25. Common mistakes

**Mistake 1: "When a method returns null, `@Cacheable` always skips caching."** Providers/adapters may cache nulls; check configuration.

**Mistake 2: "`Cache.get(key)` returning null is the same as `ValueWrapper.get()` returning null."** One usually means miss; the other can mean hit-null.

**Mistake 3: "Caffeine forbids nulls, so Spring `CaffeineCacheManager` cannot store nulls either."** Spring's adapter can use a null marker when configured.

**Mistake 4: "`unless="#result == null"` wipes all old null entries right after deploy."** `unless` controls new puts; existing hits persist until expiry/invalidation.

**Mistake 5: "`Optional.empty()` is definitely cached as a raw `Optional` object."** Spring adapts `Optional`; test unwrapping and serializers.

**Mistake 6: "Returning `List.of()` is the same as returning null."** An empty list is a non-null business value.

**Mistake 7: "A DB timeout means the product does not exist."** Errors do not prove `NOT_FOUND`; caching 404s on timeouts corrupts behavior.

**Mistake 8: "`@Cacheable` caches exceptions automatically so later requests run faster."** Loader exceptions are not normally cached as results.

**Mistake 9: "`CacheErrorHandler` catches all repository exceptions."** It handles cache-operation errors; business/source errors need separate paths.

**Mistake 10: "Ignoring Redis `GET` exceptions is always safe because the DB is the source."** Cache outages can trigger fallback storms exceeding capacity.

**Mistake 11: "Ignoring `PUT` errors has zero impact."** The current request succeeds while subsequent calls miss and load the source.

**Mistake 12: "Ignoring eviction errors is just like ignoring `GET` errors."** Failed eviction leaves dangerously stale data.

**Mistake 13: "`@CachePut(unless="#result == null")` deletes the old value automatically."** Skipping put is not evicting.

**Mistake 14: "`@CacheEvict(beforeInvocation=true)` is always more consistent."** Early eviction lets concurrent loaders repopulate uncommitted DB versions.

**Mistake 15: "`@Transactional` + `@CacheEvict` is a distributed transaction."** No; verify advice ordering, after-commit/outbox, and races.

**Mistake 16: "`sync=true` ensures one loader across the whole cluster."** Scope depends on provider and JVM count; bulkheads/source caps are still required.

**Mistake 17: "Longer negative TTLs save more source load."** They can preserve 404s after `INSERT` or break read-your-writes.

**Mistake 18: "Matching null policies in Redis and Caffeine syncs invalidation automatically."** Two tiers and multiple JVMs still require aligned keys, versions, and invalidation.

**Mistake 19: "A future-returning method didn't throw, so the result definitely succeeded."** The future can complete exceptionally later.

**Mistake 20: "A high hit rate proves the cache is right."** Verify valid hits, positive/negative outcomes, freshness, and `sourceVersion`.

## 26. Self-check questions

**Question 1.** How does `Cache.get(key)` returning a null wrapper differ from `Cache.get(key).get()` returning null?

*Hint:* A null wrapper usually means miss; an existing wrapper holding null means hit-null if the provider allows it.

**Question 2.** If an ID does not exist and the provider caches nulls, how many times might three consecutive requests call the repository?

*Hint:* Usually once while unexpired, assuming no errors/invalidations and matching lookup/put.

**Question 3.** Adding `unless="#result == null"` makes two not-found requests call the source how many times?

*Hint:* Twice unless another negative cache exists; null is not put.

**Question 4.** Why doesn't native Caffeine `Cache<K,V>` store nulls while Spring's Caffeine adapter can?

*Hint:* The adapter uses a marker/sentinel for cached nulls when policy allows.

**Question 5.** How does Spring Cache adapt `Optional.empty()` and what must be tested?

*Hint:* It may unwrap to a null representation; test `#result`/`unless` and the real provider/serializer.

**Question 6.** Repository throws a DB timeout. Does `@Cacheable` cache the exception or turn it into `NOT_FOUND`?

*Hint:* Not in normal flow; the exception propagates with no cached success result.

**Question 7.** Distinguish repository exceptions from Redis `GET` timeouts. Which belongs to `CacheErrorHandler`?

*Hint:* Redis `GET` is a cache operation; repository timeout is a source/loader exception.

**Question 8.** If a custom handler ignores cache `GET` errors, will requests always succeed?

*Hint:* No; the fallback DB/loader can still fail or overload.

**Question 9.** Why shouldn't you ignore all `evict` errors just like `get` errors?

*Hint:* Failed eviction retains stale data until TTL, causing business errors.

**Question 10.** Does `@CachePut(unless="#result == null")` on an update returning null remove the old cached value?

*Hint:* No; skipping put does not evict the old entry.

**Question 11.** What stale-read race can `@CacheEvict(beforeInvocation=true)` cause?

*Hint:* Evicting before commit lets another miss reload the old DB version, while the writer commits later.

**Question 12.** Is default `@CacheEvict` guaranteed to run if a method throws after DB commit?

*Hint:* No; post-invocation eviction is normally skipped on method exception paths.

**Question 13.** Why doesn't `sync=true` replace a circuit breaker?

*Hint:* It may coalesce same-key loaders within provider scope, yet failing sources still get hit across keys and JVMs.

**Question 14.** A negative entry exists right when a product is `INSERT`ed. What is needed for read-your-writes?

*Hint:* Post-commit invalidation across tiers, min-version checks, or bypassing to the authoritative source.

**Question 15.** Can Redis null caching be tested reliably using only `ConcurrentMapCacheManager`?

*Hint:* No; a real `RedisCacheManager` is required for serialization/TTL/provider error semantics.

**Question 16.** If hit-null occurs 2,000 times out of 10,000 requests, is that good or bad?

*Hint:* You must check whether not-founds are legitimate, creation rates, freshness, source savings, and business goals.

**Question 17.** A method returns a `CompletableFuture` that later completes exceptionally. What must be tested differently from synchronous throws?

*Hint:* Cache completion behavior, async adapters/providers, future errors/cancellation, and retries.

**Question 18.** Redis `GET` fails and a custom handler allows fallback, raising DB reads from 200/s to nearly 2,000/s. Main risk?

*Hint:* Source overload and p99 spikes; circuit breakers/bulkheads/fallback caps must be enforced.

## Key takeaways

**A `null` return value is not automatically a cache miss, and an exception is never a "not found" result.** With Spring Cache, `Cache.get(key)` returning a **null wrapper** normally means miss; an existing wrapper with `get() == null` can be a **cached null hit** if supported by the provider. `@Cacheable` can store nulls per adapter/config; `unless="#result == null"` skips putting nulls in matching flows without deleting pre-existing nulls. `Optional.empty()`, empty collections, and business `NOT_FOUND` must be modeled with true semantics, never confused with timeouts.

**Source methods throwing exceptions are not cached as successes by `@Cacheable`.** Cache operation failures in Redis/Caffeine route through `CacheErrorHandler`; ignoring `GET` errors enables source fallbacks yet requires load caps. `@CachePut` skipping null **does not evict old values**; `@CacheEvict` before/after invocation carries trade-offs with DB commits and loader races rather than forming a distributed transaction. In **DATA_CACHING**, explicitly decide **caching/skipping confirmed `NOT_FOUND`, negative TTLs, key scopes, after-commit invalidation, versioning, and fallbacks**; then verify via **provider integration tests, valid positive/negative hit rates, source QPS, p95/p99, cache errors, and freshness** to speed up reads **without prolonging wrong data or hiding source failures**.
