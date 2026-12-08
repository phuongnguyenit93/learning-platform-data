# Spring Cache: Cacheable, CachePut, and CacheEvict

Spring Cache separates caching rules from direct Redis access code. The application declares which methods may serve cached results, which methods always execute and update the cache, and which operations invalidate cached entries. A `CacheManager` determines how those rules are implemented on top of Redis.

The three core annotations are `@Cacheable`, `@CachePut`, and `@CacheEvict`. They execute at different points in a call and do not automatically guarantee immediate consistency between a database and Redis. Understanding keys, TTLs, proxies, transactions, and concurrency lets you use this abstraction while staying in control of data behavior.

Examples use Spring Boot 3.2, Spring Framework 6.1, and Spring Data Redis 3.2 as the baseline. They use synchronous methods returning DTOs; `Future` or reactive return types must be evaluated against your framework and cache provider versions.

## 1. Three Annotations with Three Responsibilities

| Annotation | May Skip Method Body? | Normal Cache Effect |
|---|---|---|
| `@Cacheable` | Yes, if a valid cached result is found | On miss, executes the method and may store the result |
| `@CachePut` | No; the method always runs | Writes the new result to cache when conditions match |
| `@CacheEvict` | Not a method-skipping mechanism | Invalidates an entry or the entire cache |

Product example:

```text
findById(id)    -> can use @Cacheable
rename(id, ..)  -> can use @CachePut if it returns a complete fresh snapshot
remove(id)      -> can use @CacheEvict
```

`@CachePut` is not an alternate syntax for `@Cacheable`. A method with side effects always executes under `@CachePut`, even when an entry already exists in cache.

Never put `@Cacheable` on an operation whose side effects callers expect on every invocation. A cache hit skips the entire method body, including any validation or auditing logic placed inside it.

## 2. Required Infrastructure

A Boot project using Redis for caching can include dependencies via the project BOM:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-cache")
implementation("org.springframework.boot:spring-boot-starter-data-redis")
```

Enable annotation processing:

```java
@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheConfiguration {
}
```

A Redis connection must be configured and reachable. Having the dependency does not start a Redis server automatically.

Execution flow:

```mermaid
flowchart LR
    C[Caller via Spring proxy] --> I[Cache interceptor]
    I --> M[RedisCacheManager]
    M --> R[Redis]
    I --> S[Service method when needed]
    S --> D[Authoritative database]
```

Configuring a `RedisTemplate` with JSON does not automatically govern Spring Cache's serialization format. `RedisCacheManager` manages its own serializer configuration. When multiple cache managers exist, specify which manager annotations use or define a clear default.

## 3. Configuring Namespaces, TTLs, and Serializers

Suppose the cache stores only one DTO type:

```java
public record ProductView(
        String id,
        String displayName,
        long priceMinor,
        long version) {
}
```

The following configuration declares the `productById` cache using String keys and typed JSON values:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class ProductCacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        var keys = RedisSerializationContext.SerializationPair
                .fromSerializer(new StringRedisSerializer());
        var values = RedisSerializationContext.SerializationPair
                .fromSerializer(
                        new Jackson2JsonRedisSerializer<>(ProductView.class));

        RedisCacheConfiguration productCache =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofMinutes(10))
                        .disableCachingNullValues()
                        .computePrefixWith(name -> "shop:v1:" + name + "::")
                        .serializeKeysWith(keys)
                        .serializeValuesWith(values);

        RedisCacheWriter writer = RedisCacheWriter
                .nonLockingRedisCacheWriter(factory, BatchStrategies.scan(1000));

        return RedisCacheManager.builder(writer)
                .cacheDefaults(productCache)
                .withInitialCacheConfigurations(
                        Map.of("productById", productCache))
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

Each option serves a distinct purpose:

- The prefix creates namespaces such as `shop:v1:productById::815`, separating caches and format generations.
- The ten-minute TTL illustrates acceptable staleness and retention; it is not a universal value for all products.
- Nulls are disallowed; methods returning null need a corresponding exclusion rule.
- The value serializer is bound to `ProductView`, so do not reuse this cache for other return types.
- Disabling dynamic cache creation surfaces misspelled cache names instead of silently creating stray namespaces.
- Batch `SCAN` bounds each key-discovery pass during full-cache eviction within driver/topology support; it does not make clearing atomic.
- `transactionAware` aligns certain cache updates with Spring transactions; it does not create distributed transactions with databases.

When declaring a custom manager like this, YAML cache properties do not automatically apply to manually built objects. Know which configuration owns TTLs, serializers, and writers.

Normal TTLs are applied on write and updated when the entry is rewritten. A cache hit does not automatically extend TTL into a sliding expiration.

## 4. Cacheable: Read Cache First, Call Source on Miss

Service example:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "productById",
            key = "#p0",
            unless = "#result == null")
    public ProductView findById(String id) {
        return repository.findViewById(id);
    }
}
```

`ProductRepository` represents the business data source and returns `null` when a product is not found per this example's contract. `#p0` selects the first parameter without depending on whether Java parameter names are preserved in bytecode.

Call flow:

1. The interceptor computes the cache name and key.
2. If a readable entry exists, it returns that value without calling `findById`.
3. On miss, it invokes the repository via the method body.
4. If the result is non-null, it writes the result to cache per configuration.
5. It returns the result to the caller.

`unless = "#result == null"` pairs with `disableCachingNullValues()`. Without excluding null, a miss that finds nothing could fail when attempting to store `null` in a cache that forbids nulls.

Never treat Redis failures or JSON decode errors as cache misses by default. Error handling is a separate policy that must be defined explicitly.

### 4.1. Prefer DTOs Over Arbitrary Persistence Entities

A DTO bounds stored data and stabilizes the JSON contract. Caching ORM entities directly with lazy proxies or deep associations can pull in unintended fields, circular references, and persistence-session dependencies.

Generic types and annotations do not validate the schema of bytes already sitting in Redis. Every writer sharing a namespace must obey the value contract.

## 5. Key Design Is Part of Correctness

A key must include every input that changes the shareable result.

For example, if products vary by tenant and locale, keying solely by `productId` can return content across the wrong context.

| Result Characteristic | Key Component to Consider |
|---|---|
| Varies by tenant | Tenant ID |
| Varies by language | Normalized locale |
| Varies by currency | Currency |
| Varies by permissions or personalization | Allowed sharing scope, or do not share in cache |
| Varies by schema/deployment logic | Appropriate namespace or version |

Spring has a default key generator, but for Redis contracts requiring inspection or sharing, explicit keys are easier to manage. A custom `KeyGenerator` can standardize multi-parameter conventions.

If joining components with `:`, control delimiters and per-component encoding to prevent collisions. Never accidentally rely on an unstable `toString()` of a large object as a key.

Keys should not contain passwords, tokens, or personal data beyond legitimate necessity. Keys frequently surface in logs and operational tools.

### 5.1. condition and unless

```java
@Cacheable(
        cacheNames = "productById",
        key = "#p0",
        condition = "#p0 != null",
        unless = "#result == null")
```

- `condition` is evaluated from call context to decide whether caching applies at all.
- `unless` inspects the result after method execution to decide whether to store it.

`#result` is not available before method execution, such as when computing the lookup key for `@Cacheable`. Never reference `#result` to build the initial lookup key.

Caching conditions do not replace business validation. If an ID is invalid, the method must still behave properly when caching is bypassed.

## 6. CachePut: Always Execute, Then Update Result

If a rename operation returns a complete, reliable snapshot:

```java
@CachePut(
        cacheNames = "productById",
        key = "#p0",
        unless = "#result == null")
@Transactional
public ProductView rename(String id, String newName) {
    repository.rename(id, newName);
    return repository.findViewById(id);
}
```

The method executes on every proxied call. When it succeeds and matches conditions, the result overwrites the corresponding cache key and applies the configured TTL.

`@Transactional` here applies to the configured business data source transaction. It does not make Redis and the database commit as a single system.

Only use `@CachePut` when the return value truly matches what the cache should store. If the method returns a status code, updated row count, or partial DTO, writing it into the `ProductView` cache violates the contract.

An alternative is evicting on mutation so the next read reloads from the source of truth. Choosing between put and evict depends on read cost, result completeness, and related caches needing updates.

Do not combine `@Cacheable` and `@CachePut` on the same method in conflicting ways: one wants to skip the method, while the other requires running it. Even with mutually exclusive conditions, proving evaluation order and conditions is error-prone; splitting into separate methods is usually clearer.

## 7. CacheEvict: Invalidating Cached Data

Example deleting a product:

```java
@CacheEvict(cacheNames = "productById", key = "#p0")
@Transactional
public void remove(String id) {
    repository.deleteById(id);
}
```

Normally, eviction runs after the method returns normally. If the method throws an exception, post-invocation eviction does not happen.

If a method signals failure via a return value such as `false` instead of throwing an exception, check eviction conditions carefully. Normal method return alone does not prove a business mutation took place.

### 7.1. beforeInvocation

```java
@CacheEvict(
        cacheNames = "productById",
        key = "#p0",
        beforeInvocation = true)
```

This triggers invalidation *before* the method runs, regardless of whether the method later succeeds or fails. `#result` is unavailable at pre-invocation eviction time.

This does not guarantee consistency automatically. Evicting before updating the database gives concurrent requests a window to miss and reload stale data from the database before the update commits.

Immediate evictions also behave differently from operations that a transaction-aware decorator defers until after commit. Do not assume enabling `transactionAware` defers every eviction variant, especially pre-invocation evictions.

### 7.2. allEntries

```java
@CacheEvict(cacheNames = "productById", allEntries = true)
public void invalidateProductCache() {
}
```

`allEntries = true` invalidates the entire named cache; individual keys are ignored for that operation. It is not a single-product delete and can trigger a wave of simultaneous cache misses.

How clearing executes depends on the writer and key-discovery strategy. Using `KEYS` on a large keyspace can cause latency spikes; batched `SCAN` reduces blocking while scanning keys, yet provides no atomic snapshot when writers run concurrently.

Keep key prefixes distinct. Disabling prefixes can cause cache clearing to affect a wider set of keys than intended. For major data or schema shifts, switching to a new namespace generation is often cleaner than clearing a heavily accessed key set.

## 8. Annotations Work Only Through Interception

In standard proxy mode, calls must pass through the Spring proxy for the cache interceptor to run.

Example of self-invocation within the same bean:

```java
public ProductView detail(String id) {
    return findById(id); // Internal call bypasses the normal proxy.
}
```

Even if `findById` carries `@Cacheable`, that internal call bypasses proxy-based caching. A caller from another bean invoking the Spring-managed service routes through the interceptor properly.

Exact limitations also depend on proxy strategy, method visibility, and overridability. A clean design places cached methods on Spring-managed services called across clear bean boundaries.

Never test annotations by calling `new ProductService(...)` directly and expecting caching to engage. Also do not rely on calls during constructors or incomplete initialization phases to validate caching setup.

## 9. Transaction-Aware Is Not Atomic Redis–Database Commit

With a transaction-aware cache manager, supported cache mutations can be deferred until the current Spring transaction commits successfully. This prevents certain cases of caching results from rolled-back transactions.

Limitations remain:

- The database can commit while Redis subsequently fails to update or evict.
- A stale entry may still be read while the business transaction is in progress.
- Not all immediate cache operations are deferred.
- Transaction status and interceptor ordering must match your actual Spring configuration.

When post-commit invalidation must never be lost, persist an invalidation intent into an outbox inside the business transaction and process it with retries. That mechanism still needs idempotency and monitoring; it does not make the cache instantaneously consistent.

If the application returns an error to the user because a post-commit cache update failed, the caller might retry an already-succeeded business operation. Distinguish business failures from cache-sync failures and protect writes with proper idempotency rules.

## 10. Concurrency Can Reintroduce Stale Data to Cache

A cache-aside race:

```text
T1: cache miss, reads Product version 1 from database
T2: updates database to version 2 and evicts cache
T1: writes version 1 into cache after eviction
```

The cache may then hold version 1 until TTL expiry or refresh. Using `@CachePut` at T2 still does not stop T1 from overwriting with its stale read afterward.

Depending on requirements, mitigations include:

- Bounding acceptable staleness with TTL.
- Skipping caching for data requiring strict consistency at decision time.
- Checking versions when reading or applying cache fills.
- Using version-checked cache writes instead of blind overwrites.
- Ordering updates/invalidations with clear reconciliation paths.

Delayed double-deletion can reduce certain races, yet proves nothing when processing time is unbounded. State the consistency guarantees and bounds explicitly rather than claiming "we evicted, so it is always fresh."

## 11. sync=true and Cache Stampede

Concurrent misses on the same key can hit the repository simultaneously. `@Cacheable(sync = true)` requests synchronized loading per provider capability:

```java
@Cacheable(cacheNames = "productById", key = "#p0", sync = true)
public ProductView findExistingProduct(String id) {
    return repository.findRequiredViewById(id);
}
```

This example assumes the method always returns a valid value or throws; it omits `unless`. At the baseline API version, `sync` has constraints such as disallowing `unless`, allowing only a single cache, and disallowing arbitrary combinations with other cache annotations on the same method.

Never assume `sync=true` acts as a distributed lock across all application instances. Actual scope and effectiveness depend on the cache provider, `RedisCacheWriter`, locking configuration, and version. Verify across multiple instances if your goal is single-flight loading cluster-wide.

Even when per-key duplicate loads are reduced, still bound repository concurrency, pick sensible TTLs, and plan for slow sources. Mass expiry or an `allEntries` eviction can still trigger severe traffic spikes.

## 12. Cache Error Policies Should Match Data Roles

By default, cache access exceptions propagate to callers per Spring Cache error handling. A custom `CacheErrorHandler` can alter this, but never swallow every exception just to make requests appear successful.

Distinguish each failure path:

| Failure | Policy Question |
|---|---|
| Cache get fails | May we fall back to the source of truth? Can the source handle the load? |
| Cache put fails | Can we return the business result and record metrics/retry? |
| Cache evict fails after update | How long can stale data persist? Who retries invalidation? |
| Serializer fails | Is there a schema mismatch or incompatible deployment? |
| Source data failure | Must propagate as a source error, never disguised as a cache error |

When caching is optional, fallbacks must still protect the source of truth with rate limits and concurrency caps. A Redis outage can suddenly shift 100% of read traffic onto the database.

For failed evictions, simply ignoring errors leaves stale data alive until TTL expiry. If that staleness window is unacceptable, use durable invalidation or an alternative design.

Avoid logging payloads, credentials, or sensitive fields on cache failures. Metrics like cache name, operation type, error code, and latency usually suffice for detection; detailed identifiers belong in logs only within authorized scope.

## 13. Nulls, Optional, and Negative Caching

A cache miss and a source returning "does not exist" are distinct situations. Without caching non-existence, repeated requests for nonexistent IDs keep hitting the database.

Negative caching lowers load, yet requires its own TTL and contract. Caching "product not found" too long after a product is created hides the newly created item until the entry is invalidated.

The examples here disallow caching null via both configuration and `unless`. If you use a marker, wrapper envelope, or separate cache for negative results, ensure compatible serializers and invalidation paths when items are created.

Wrapper types like `Optional` have version-specific Spring Cache unwrapping rules; `#result` may refer to the unwrapped business value rather than the `Optional` wrapper itself as someone might guess. Never swap a null example to `Optional` without checking annotation and serializer contracts.

## 14. TTLs and Multiple Related Caches

Renaming a product may affect:

```text
productById
productSearchResults
categoryProducts
homepageFeaturedProducts
```

Evicting a key in `productById` does not fix the other caches. Identify dependencies and choose between targeted updates, grouped invalidation, or differing TTLs.

`@Caching` can declare multiple cache operations when the dependency set is known. Still, grouping annotations does not turn multi-key mutations into an atomic Redis transaction, especially across different Cluster slots.

Set TTLs according to acceptable staleness and reload cost. Caches holding different value types need separate serializer configurations—never reuse the lesson's `ProductView` serializer blindly for unrelated caches.

When changing schemas, a versioned prefix like `shop:v2:` separates old data from new readers. Changing a manager's serializer does not rewrite existing Redis bytes. Also plan for overlapping rollouts where old and new pods run together, avoiding mixed formats in the same namespace.

## 15. Verifying Behavior Through Proxies and Real Redis

Meaningful verification checks include:

1. Calling `findById` twice via the Spring proxy: the second call hits cache without invoking the repository.
2. An internal call within the same bean: verify whether caching applies as expected.
3. Null returned from the source is not stored when nulls are disallowed.
4. `@CachePut` invokes the repository and writes the fresh snapshot under the right key.
5. `@CacheEvict` does not run as a success when the method throws an exception.
6. `beforeInvocation=true` takes effect even if the method later fails.
7. Transaction rollback prevents a deferred cache update from being applied as if committed.
8. Post-commit Redis failures are tracked and have a retry path or bounded staleness.
9. Races between stale cache fills and newer updates stay within consistency guarantees.
10. Multi-instance misses verify the actual locking scope of `sync` and the writer.
11. Keys, prefixes, JSON payloads, and TTLs in Redis match the contract.
12. `allEntries` eviction behaves within expected scope and load limits.

Do not stop at checking annotation presence via reflection or calling a manually instantiated object directly. Verify that the interceptor, cache manager, serializer, transaction boundary, and Redis work together to produce the intended behavior.

Monitor per-cache hits/misses, miss-path source latency, get/put/evict errors, eviction counts, and source load spikes after clears or Redis outages. Per-instance manager statistics do not automatically aggregate across an entire application cluster.

Spring Cache keeps caching rules close to business methods, while `RedisCacheManager` handles keys, bytes, and TTLs. By keeping `@Cacheable`, `@CachePut`, and `@CacheEvict` roles clear and designing explicitly for proxies, transactions, and races, applications reduce read load while remaining honest about where data can be stale and how it recovers.
