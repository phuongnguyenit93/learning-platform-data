# CacheManager, Cache, and Cache Region Name Mapping

> **Chapter:** Spring Cache  
> **Module:** `DATA_CACHING`

## 1. Where does a name like `products` actually point?

A Spring Boot service has a method:

```java
@Cacheable(cacheNames = "products", key = "#p0")
public ProductView findProduct(String productId) {
    return repository.loadProduct(productId);
}
```

This short snippet **does not say where the data lives**. The same name `products` can be backed by:

- **Caffeine in the heap of a single JVM**;
- **Redis** shared across multiple instances;
- another cache provider implementing Spring's abstraction;
- or a cache region retrieved via a custom-configured `CacheManager`.

With `CaffeineCacheManager`, the `products` region can be a local Caffeine cache. With `RedisCacheManager`, the same logical `products` region is commonly mapped to Redis keys prefixed with the region name, such as `products::P42` under a typical default configuration. These two regions **do not synchronize with each other**, even though they share the same logical name.

To avoid misunderstanding how Spring Cache works, three questions must be answered:

1. How does `@Cacheable(cacheNames = "products")` **select a cache region name**?
2. **Which `CacheManager`** is responsible for returning the `Cache` for that region?
3. Once `Cache` receives a key/value, **where is it physically stored, and with what TTL/eviction/serialization and invalidation?**

That is the subject of this lesson: **CacheManager, Cache, and Cache Region Name Mapping**.

In the **DATA_CACHING** module, we learn to reduce latency and data-source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, and measurement with **Caffeine, Redis, and Spring Cache**. A proper cache region name is the first step; the design must also clarify data scope, storage location, freshness, availability, and cost.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish the roles of `CacheManager`, `Cache`, `CacheResolver`, and `@Cacheable`.
2. Explain the flow **Spring proxy → select region → lookup key → hit/miss → loader → put**.
3. Describe how `cacheNames` maps to local Caffeine, remote Redis, and separate cache regions.
4. Distinguish **logical region names** from **Redis key prefixes**, databases, tenants, and Redis Cluster hash slots.
5. Configure multiple cache regions, TTLs, maximum size/weight, and appropriate key generation.
6. Select a `CacheManager` when an application has multiple backends without causing conflicts or provider mix-ups.
7. Design eviction, cache updates, negative caching, and invalidation without assuming a DB–cache transaction.
8. Write integration tests, observe cache hit/miss/TTL, and handle self-invocation, serialization, and namespace migration issues.

## 2. Mental model: logical region first, backend second

Spring Cache provides an **abstraction** for using caches. Two central interfaces:

- `org.springframework.cache.CacheManager`: looks up/returns a cache region by **name**.
- `org.springframework.cache.Cache`: performs operations on **keyed entries**, such as `get`, `put`, `evict`, `clear`.

A region, or **cache region**, is a set of entries managed under the same logical name such as `products` or `categories`.

```mermaid
flowchart TB
    API[ProductController] --> S[ProductService.findProduct]
    S --> A[Spring cache interceptor]
    A --> R[Select CacheManager / CacheResolver]
    R --> M[CacheManager.getCache products]
    M --> C[Cache products]
    C --> P{Backend configured by CacheManager}
    P --> CF[Caffeine local JVM]
    P --> RD[Redis remote]
    P --> O[Other provider]
    A -->|Cache miss| DB[(Repository / authoritative source)]
```

**The paths in the diagram represent configuration possibilities, not automatic simultaneous writes to all three backends.** For a specific invocation, the resolver/manager and cache configuration determine which cache regions are used.

### 2.1. Why doesn't Spring automatically choose Caffeine or Redis?

`@Cacheable` expresses the method's **intent to use caching**. It does not contain enough information to decide:

- whether to use local memory or remote Redis;
- how many JVMs need to share the data;
- whether TTL is 30 seconds or 10 minutes;
- RAM limits/eviction per key group;
- what value serializer type to use;
- whether negative caching or stale results are permitted.

These decisions live in **`CacheManager`, provider configuration**, and business rules. Spring Cache lets you change the implementation without rewriting every method, **but it does not make provider constraints disappear**.

## 3. The `CacheManager` contract

The `CacheManager` interface primarily provides two concepts:

```java
// Conceptual signature of org.springframework.cache.CacheManager:
Cache getCache(String name);
Collection<String> getCacheNames();
```

You do not redeclare this interface when using Spring. `getCache("products")` looks up the `Cache` object for the `products` region; `getCacheNames()` provides the region names known to the manager.

### 3.1. Key considerations

1. **One `CacheManager` can manage multiple regions**: `products`, `categories`, `productSearch`.
2. **A region name is not a DB table name** and is not necessarily a single Redis key.
3. `getCache(name)` **can return `null`** if the name does not exist or the manager disallows dynamic creation.
4. Some managers **create caches dynamically when a new name is first requested**, while others only allow a pre-registered fixed list.
5. `getCacheNames()` describes the regions currently managed/known by the manager; **it is not an entry count** and may not list every name that could be dynamically created later.
6. Two different `CacheManager` instances can both have a region named `products` that **points to different backends or namespaces**.

### 3.2. Example partitioning by function

| Region name | Data | Goal | Illustrative policy |
| --- | --- | --- | --- |
| `productViews` | Product view by tenant, locale | Reduce catalog queries | 2-minute TTL, local cache if appropriate |
| `categories` | Rarely changing categories | High hit rate, lower latency | 30-minute TTL, invalidation on edit |
| `productSearch` | Search results | Avoid heavy queries, high key variance | 20-second TTL, bounded admission |
| `pricingPreview` | Reference prices | Fast reads, bounded staleness acceptable | Short TTL, version/freshness check |
| `negativeProductLookup` | Verified non-existent IDs | Reduce cache penetration | 10-second TTL, delete on product creation |

These TTLs are **hypothetical assumptions for learning configuration**, not recommendations for every domain. **Checkout prices, access permissions, and inventory** typically require checking the authoritative source or stricter consistency mechanisms.

### 3.3. "Region" is not a security boundary

Putting `products` and `pricingPreview` into two cache names does not create ACLs, tenant isolation, or encryption. If the cache key lacks tenant, user/locale, or permission scope, entries can be wrongly reused even if the region name is selected correctly.

Region names help organize **policies, metrics, and namespaces**, not replace authorization.

## 4. The `Cache` contract: keyed entries and operations

The `org.springframework.cache.Cache` interface provides common operations:

```java
// API concepts excerpted, omitting other overloads/return types:
cache.get(key);             // Cache.ValueWrapper or null
cache.get(key, ValueType.class);
cache.put(key, value);
cache.evict(key);
cache.clear();
```

### 4.1. A `get` result is not simply a raw value

For `Cache.get(Object key)`, Spring uses `Cache.ValueWrapper` to distinguish:

- **No entry present:** the wrapper is `null`.
- **Entry present holding a null value per provider/policy:** the wrapper exists, while `wrapper.get()` may be `null`.
- **Entry present holding an object:** the wrapper holds the value.

Not every provider allows caching nulls. Some adapters support nulls via an internal marker; managers can also be configured to **disallow caching null values**.

```java
Cache products = cacheManager.getCache("products");
if (products == null) {
    throw new IllegalStateException("Unknown cache region: products");
}

Cache.ValueWrapper wrapped = products.get("tenantA:P42");
if (wrapped == null) {
    // Cache miss.
} else {
    Object cachedValue = wrapped.get();
    // Entry exists; cachedValue may still be null if policy permits.
}
```

**A cache miss does not mean the product does not exist.** It can be due to TTL, eviction, invalidation, key mismatch, cache failure, or cold cache. To cache 404/NOT_FOUND, model negative results intentionally.

### 4.2. Atomic loading is a provider-dependent capability

Operations like `Cache.get(key, Callable<T> valueLoader)` support get-or-load on miss. The degree of synchronization among concurrent loaders for the same key **depends on the `Cache` provider implementation**.

Do not assume every `CacheManager` provides distributed single-flight. Caffeine can coordinate loads within a single JVM, but two JVMs using two identically named local regions can both load `P42` from the source.

### 4.3. What is `getNativeCache()` used for?

`Cache.getNativeCache()` lets you access the underlying cache implementation when truly needed:

- with Caffeine, you can access the native cache to read stats/policies if exposed by the adapter;
- with Redis, do not assume it returns the same Java type or an in-JVM object like Caffeine.

**Avoid coupling business code deeply to the native cache** if you want to keep the abstraction swappable. Use native APIs inside controlled adapters/infrastructure.

## 5. Execution flow of `@Cacheable` from request to cache region

Assume the service is Spring-managed and caching is enabled.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#p0")
    public ProductView find(ProductKey key) {
        return repository.loadView(key);
    }
}
```

`ProductKey`, `ProductView`, and `ProductRepository` are application types. This example suits a local provider supporting immutable object keys; if Redis is used, you need rules to convert the key into a stable Redis string, discussed later.

### 5.1. A cache hit

```mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring Cache Interceptor
    participant M as CacheManager
    participant K as Cache productViews
    participant R as Repository
    C->>P: find(ProductKey)
    P->>M: getCache("productViews")
    M-->>P: Cache productViews
    P->>K: get(cacheKey)
    K-->>P: Cache hit ProductView
    P-->>C: Return cached ProductView
    Note over R: Repository is not called on hit
```

### 5.2. A cache miss

```mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring Cache Interceptor
    participant M as CacheManager
    participant K as Cache productViews
    participant R as Repository
    C->>P: find(ProductKey)
    P->>M: getCache("productViews")
    M-->>P: Cache productViews
    P->>K: get(cacheKey)
    K-->>P: Miss
    P->>R: Execute method body / repository.loadView
    R-->>P: ProductView v8
    P->>K: put(cacheKey, ProductView v8)
    P-->>C: Return ProductView v8
```

**This is a conceptual model.** The Spring cache interceptor also evaluates `condition`, `unless`, provider errors, `sync`, and other annotations. If the method body makes multiple downstream calls, a miss can trigger multiple origin calls; do not equate **one miss = one SQL query**.

### 5.3. When is the region name resolved?

At the `@Cacheable(cacheNames = "productViews")` annotation level, Spring determines the logical name from the operation metadata. `CacheResolver` (or the default resolver backed by `CacheManager`) looks up the matching cache. `KeyGenerator` or SpEL `key` determines the **entry key inside the region**.

Two distinct axes:

```text
cacheName = "productViews"           // Selects the region
entryKey  = ProductKey("A", "P42")   // Selects the entry

cache lookup identity ≈ (selectedCacheInstance, entryKey)
```

Do not write code relying only on entry keys while ignoring regions, because `productViews` and `pricingPreview` may share the same ID `P42` while storing **different data types and different policies**.

## 6. Mapping cache names with Caffeine: local regions per JVM

### 6.1. Example `CaffeineCacheManager` configuration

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
public class LocalCacheConfig {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productViews", "categories"
        );
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
        );
        return manager;
    }
}
```

In this example:

- `productViews` and `categories` are **two logical cache regions** created by the same manager.
- Each region has its own **native Caffeine cache**; values in `productViews` never appear in `categories`.
- The shared builder configuration `maximumSize(20_000)` and `expireAfterWrite(2m)` applies to each region according to the manager's configuration, **not as a combined quota of 20,000 entries across both regions**.
- `recordStats()` enables statistics for analyzing hit/miss/load/eviction per provider.
- Region names in this configuration are explicitly listed; if a method references an unregistered name, resolution may fail instead of creating an arbitrary region.
- Each JVM has a separate manager/cache instance per Spring application context; this is **not** distributed Caffeine.

### 6.2. Static names and dynamic names

Some `CacheManager` implementations, including common `CaffeineCacheManager` configurations, support:

- **Static mode:** pre-register region names; only those names are valid.
- **Dynamic mode:** create a cache region the first time an unseen name is requested.

| Name management approach | Advantage | Risk |
| --- | --- | --- |
| Fixed list | Catches typos like `products`/`product` early; explicit config | Adding a new region requires updating config |
| Dynamic creation | Convenient for valid variable region counts | Typos in annotations can silently create new regions; region/memory growth |

In production services with known cache names, **prefer explicitly controlled names**. Never dynamically create regions per user, productId, or requestId: **region names** are not meant to hold entry-key cardinality.

### 6.3. What if two regions need different TTLs?

In the shared-builder example above, both `productViews` and `categories` share the same policy. If `categories` needs a 30-minute TTL while `productViews` needs 2 minutes, you can:

- configure **separate native caches per region** inside `CaffeineCacheManager` where supported by the API/version;
- or split regions across separately configured `CacheManager` beans and select the right manager per operation;
- or use explicit abstractions/adapters if per-entry policies are needed.

**Do not merely change `cacheNames` and expect Spring to infer each name's TTL.** Inspect the provider configuration and how regions are constructed.

### 6.4. Duplicate names across two JVMs

```text
JVM A: CaffeineCacheManager → productViews → P42 v7
JVM B: CaffeineCacheManager → productViews → P42 v8
```

Two regions with the same name **do not share entries**, have no replication log, and do not automatically broadcast invalidations. When the DB changes, JVM A may retain v7 until TTL, an event, or a version guard removes the entry.

## 7. Mapping cache names with Redis: logical regions to Redis keys

With `RedisCacheManager`, the region name is used to **identify a group of keys** in Redis via the cache writer/configuration. A common naming convention is:

```text
logical cacheName = "productViews"
logical entryKey  = "tenantA:P42"

physical Redis key ≈ "productViews::tenantA:P42"
```

The `≈` means **configuration-dependent**. Prefixes, key conversion, serializers, and Spring Data Redis versions can alter the full key. Never deduce the full key from the annotation alone without checking the actual configuration.

### 7.1. Example `RedisCacheManager` with per-region TTL

```java
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

import java.time.Duration;
import java.util.Map;

@Configuration
@EnableCaching
public class RedisCacheConfig {

    @Bean
    CacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "productViews",
                defaults.entryTtl(Duration.ofMinutes(2)),
                "categories",
                defaults.entryTtl(Duration.ofMinutes(30))
            ))
            .build();
    }
}
```

This example uses common Spring Data Redis APIs and requires **dependencies, imports, authentication/TLS/connection pooling configuration, and compatible versions**. The TTLs are purely illustrative. `entryTtl` applies the expiration policy per cache configuration; the actual implementation sets expiry on write through the corresponding Redis adapter.

**Points to remember:**

- `productViews` and `categories` can **share the same Redis deployment** while having different key prefixes and TTLs.
- Two regions are not necessarily **two Redis databases, two Redis shards, two servers, or two ACL scopes**.
- Configuring region names separately clarifies policies; it does not create replicas or strong consistency.
- `disableCachingNullValues()` disables storing nulls for regions using that config; if negative caching is needed, design explicit result types or a dedicated policy.
- With Redis Cluster, each full Redis key is hashed to a slot; **cache names do not create isolated slots**.

### 7.2. A Redis namespace is not a database

```text
productViews::tenantA:P42
categories::tenantA:C1
productSearch::tenantA:q=phone
```

Three keys have different prefixes yet may reside in the same Redis instance sharing `maxmemory`, eviction policy, CPU, and network. A logical region is a **namespace**, not an isolated resource unit with a hard quota.

In Redis Cluster, these keys may map to different hash slots. If multi-key same-slot operations are needed, design appropriate **full Redis keys/hash tags**. Cache region names do not resolve `CROSSSLOT` errors.

### 7.3. Do not disable prefixes arbitrarily

If you remove the cache-name prefix, the same logical key `P42` in two regions can become **the exact same physical Redis key**:

```text
productViews + P42 → P42
pricingPreview + P42 → P42
```

One cache can overwrite the other, leading to **wrong value types, wrong TTLs, or data leaks**. If you must alter the prefix, enforce stable namespace rules and test for collisions/migrations before rollout.

### 7.4. The serializer is part of the mapping

A Java `ProductKey` might look like `ProductKey[tenant=A, id=P42]` when `toString()` is called, but must not be treated as a durable serialization contract. In Redis:

- Keys must be converted into **strings/bytes stable across application versions**.
- Values need an appropriate serializer (JSON, binary, JDK serialization, or another schema).
- Two services sharing a region/key name with different serializers may fail to read each other's values.
- Changing value schemas may require **versioned namespaces/keys and migration**.

**Clearly separate "cache name" and "cache entry key":** changing either changes the identity/lookup path, which can cause cold misses or leave orphaned old keys.

## 8. Building proper entry keys: tenant, locale, schema, and version

Suppose a product has localized translations and tenant-specific prices. Caching by `#productId` alone is insufficient.

An immutable key in Java:

```java
record ProductKey(String tenantId, String locale, String productId) {}
```

With Caffeine, such a record provides field-based `equals/hashCode`, fitting a local cache:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView get(ProductKey key) {
    return repository.loadView(key);
}
```

With Redis, use an explicit, validated **canonical key string**:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0.tenantId() + ':' + #p0.locale() + ':' + #p0.productId() + ':v2'"
)
public ProductView get(ProductKey key) {
    return repository.loadView(key);
}
```

This SpEL snippet illustrates the case where ID components already have safe formats and cannot contain arbitrary delimiters. For inputs with special characters, use a **`KeyGenerator`/canonical encoder** that handles escaping, normalization, length, and validation to prevent collisions.

### 8.1. Is the default `KeyGenerator` enough?

In Spring Cache, `SimpleKeyGenerator` normally:

- No parameters: produces a sentinel key.
- One non-null parameter: uses that parameter directly.
- Multiple parameters: creates a `SimpleKey` wrapping the parameters.

This default is convenient, but does not ensure inclusion of **tenant from security context, locale, schema version, currency, or permission scope** if they are not method parameters. Every cache region needs an explicitly defined **key contract**.

### 8.2. `#p0` vs. `#result`

`#p0` references the first method parameter, usually more reliable than SpEL parameter names if Java compilation does not retain parameter-name metadata. `#result` is only available at phases/annotation contexts where **the result has already been computed**, such as certain `unless` or post-invocation `@CacheEvict` cases.

Never use `#result` as the lookup key for `@Cacheable` when the operation must look up the key **before running the method**.

### 8.3. Cache names may also need versioning on schema changes

```text
productViewsV1::tenantA:P42
productViewsV2::tenantA:P42
```

Separating regions by schema version can make rollouts safer, at the cost of **two sets of cached keys** coexisting, lower hit rates immediately after version changes, and needing cleanup/TTL for the old namespace. Whether to version in `cacheName` or the key depends on migration policy and sharing across services.

## 9. When an application has multiple `CacheManager` beans

An application may want:

- `CaffeineCacheManager` for `productViewsLocal`;
- `RedisCacheManager` for `sharedProductViews`;
- or other managers for specialized needs.

Pitfall to avoid: **having the same region name in two managers does not tell Spring which one to pick automatically**.

### 9.1. Selecting by bean name on the annotation

```java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "productViewsLocal",
    key = "#p0"
)
public ProductView getLocal(ProductKey key) {
    return repository.loadView(key);
}

@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "sharedProductViews",
    key = "#p0.tenantId() + ':' + #p0.productId()"
)
public ProductView getShared(ProductKey key) {
    return repository.loadView(key);
}
```

This assumes the application defines beans named `localCacheManager` and `redisCacheManager`. `cacheManager` on the annotation selects the specific manager for the operation; it does not transfer values between Caffeine and Redis.

### 9.2. When no manager is specified?

Spring Cache needs a **determinable default manager** or an explicit resolver configuration. When multiple `CacheManager` beans exist, use an appropriate mechanism such as:

- a designated default manager via Spring/Boot configuration;
- `@Primary` when bean selection semantics fit;
- caching configuration via `CachingConfigurer`;
- or declaring `cacheManager = "..."` on every critical operation.

Avoid relying on accidental bean ordering to select a cache backend. Adding a `RedisCacheManager` in a deployment and accidentally switching the active manager can cause **cold caches, serializer errors, different TTLs, and DB QPS spikes**.

### 9.3. When to use `CacheResolver`?

`CacheResolver` selects **a collection of `Cache` instances** for an operation based on context (method, arguments, routing policy...). For instance, some data classes need local caching while others need remote caching.

However, a resolver should not become arbitrary logic that reads a key locally in one case and writes to Redis in another without clear rules.

`cacheManager` and `cacheResolver` on a cache operation represent **two ways of specifying resolution**; do not configure conflicting ones expecting Spring to guess. If using a custom resolver, test read/write/eviction consistency across every branch.

### 9.4. `CompositeCacheManager` is not automatic L1 + L2

`CompositeCacheManager` can check multiple `CacheManager` beans in order to locate a cache region. It **does not guarantee** the semantics "check Caffeine L1, on miss check Redis L2, on miss query DB, then populate both tiers".

If an earlier manager dynamically creates any requested name, it may return a cache immediately so later managers **are never consulted** for that region. For true L1/L2, design a dedicated **multi-tier `Cache` adapter**/read path, TTL, invalidation, refill, and observability.

## 10. `@CacheConfig` and class-level region conventions

When multiple methods share a region, `@CacheConfig` declares class-level defaults:

```java
@Service
@CacheConfig(cacheNames = "productViews")
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(key = "#p0")
    public ProductView get(ProductKey key) {
        return repository.loadView(key);
    }

    @CacheEvict(key = "#p0")
    public void invalidate(ProductKey key) {
        // Illustrates cache operation only; does not update DB here.
    }
}
```

In this example, `@CacheConfig(cacheNames = "productViews")` supplies the default name for operations that do not specify `cacheNames`. A method can still override `cacheNames`/manager/key generator on its own annotation.

**`@CacheConfig` does not create a `CacheManager`** and does not force the provider to pre-define `productViews`; the name must be resolvable when the operation runs.

### 10.1. Recommended naming conventions

Choose a consistent convention across the codebase:

```text
productViews
productSearchResults
categoryTree
missingProductIds
```

Avoid vague names:

```text
default
cache
data
stuff
```

Region names should reflect **data kind and policy**, not individual entry IDs:

```text
WRONG: cacheName = "product:" + productId
RIGHT: cacheName = "productViews", entryKey = properly scoped productId
```

With millions of product IDs, creating millions of cache regions makes monitoring, configuration, and memory far harder to manage than keeping entry keys inside one region.

## 11. `@Cacheable`, `@CachePut`, and `@CacheEvict` from a region-name perspective

Annotations change **when the cache is read/written**, without deciding the backend:

| Annotation | Primary flow | Effect on cache region |
| --- | --- | --- |
| `@Cacheable` | Check cache; on hit usually skips method | Lookup by `cacheName` + key; on miss may put |
| `@CachePut` | Run method and put result | Updates entry by `cacheName` + key |
| `@CacheEvict` | Evict entry or whole region per options | Deletes key/region by `cacheName` |
| `@Caching` | Combine multiple cache annotations when needed | Can affect multiple regions per config |
| `@CacheConfig` | Set class-level default `cacheName`/manager/key generator | Does not read/write entries directly |

### 11.1. Same region name requires compatible keys

```java
@Cacheable(cacheNames = "productViews", key = "#p0.productId()")
ProductView get(ProductKey key) { ... }

@CacheEvict(cacheNames = "productViews", key = "#p0")
void invalidate(ProductKey key) { ... }
```

**This is an intentionally buggy example.** `@Cacheable` stores under the `productId` (`String`) key, whereas `@CacheEvict` deletes the `ProductKey` (object) key. Eviction may "succeed" yet **fail to remove the actual entry**.

Fix by using **the same `cacheName`, the same key generator/SpEL contract, and the same scope** across read/write/delete. Centralizing key rules in an adapter/`KeyGenerator` is less error-prone than repeating expressions.

### 11.2. `@CachePut` does not mean safe update

`@CachePut` runs the method to produce a result and writes it to the cache. When the DB also changes:

- The DB transaction may roll back after the cache put occurred.
- The cache put may fail after DB commit.
- A concurrent writer or stale loader may write an older value after a newer value.
- Updating one region does not automatically evict dependent regions like `productSearchResults`.

**Define commit ordering, invalidation, version guards, and fallbacks.** Do not treat `@CachePut` as a distributed transaction or synchronization mechanism across all cache regions.

### 11.3. `@CacheEvict(allEntries = true)` is powerful

```java
@CacheEvict(cacheNames = "productSearchResults", allEntries = true)
public void invalidateSearchCache() {
    // When method finishes normally per policy, requests clearing the whole region.
}
```

`allEntries = true` does not delete "just one entry"; it requests clearing the entire region. With Redis, depending on the cache writer/configuration, clearing a region can involve scanning/conditionally deleting many keys, incurring high cost and causing a miss storm. With local Caffeine, it clears only the region in the current JVM.

Do not clear an entire region simply because key invalidation has not been designed; evaluate entry counts, namespaces, source QPS, and recovery capacity.

## 12. `condition`, `unless`, `sync`, and their impact on mapping

`@Cacheable` options adjust caching rules:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0",
    condition = "#p0 != null",
    unless = "#result == null"
)
public ProductView get(ProductKey key) {
    return repository.loadView(key);
}
```

- `condition` is evaluated **before** deciding to cache the invocation; if false, caching can be bypassed.
- `unless` is evaluated **after** the result is produced to decide whether to skip storing the entry.
- `sync = true` requests synchronized value computation when supported by the provider; it does not create distributed single-flight.

### 12.1. Right `cacheName`, yet `unless` keeps hit rate low

If the repository returns null for `P99` and `unless="#result == null"`, the null result **is not cached**. Every lookup for `P99` will keep missing and hitting the DB.

To reduce cache penetration:

- Use an explicit result wrapper representing `FOUND`, `NOT_FOUND`, and error;
- or cache nulls if the provider permits and the TTL policy fits;
- or create a separate negative cache region with a shorter TTL.

Never cache **timeouts/5xx** as `NOT_FOUND`. Distinguish clearly between "DB proved non-existence" and "source is currently unresponsive".

### 12.2. Limitations of `sync = true`

In Spring Cache, `sync = true` has provider-dependent support limits, typically requires **a single cache region** for the operation, and cannot be combined with certain options like `unless`. Check your actual Spring version and provider. It does **not** guarantee:

- a single loader across multiple JVMs using Caffeine;
- a single loader across two different `CacheManager`s;
- atomic DB–Redis transactions;
- that a slow stale loader cannot publish an older version after invalidation.

To prevent system-wide cache stampedes, design properly scoped single-flight/coalescing, bulkheads capping loaders, TTL jitter/refresh, and version guards as needed.

## 13. When does a region exist and when is it lost?

### 13.1. With local Caffeine

```text
JVM A starts → CaffeineCacheManager creates productViews
Load P42 → Caffeine holds entry
JVM A restarts → local region recreated, old entries lost
JVM B still has its own CacheManager
```

A cache region name **does not guarantee persistence** across JVM restarts. During rolling deployments, new JVMs can generate bursts of cold misses, putting sudden load spikes on the database.

### 13.2. With remote Redis

```text
App A restarts → whether Redis keys remain depends on TTL, eviction, Redis lifecycle
App B with same Redis config + namespace → can read written keys
```

However, sharing depends on:

- Same Redis deployment, database/cluster route, and cache name prefix.
- Same key conversion and serializer/schema.
- Compatible data versions and TTLs.
- Primary/replica read policy, replication lag, and access permissions.

Redis keys can expire via TTL, be evicted, or be lost during failover; a cache region name does not make values as durable as the source data.

### 13.3. Regions sharing names across deployments

If staging and production share a Redis namespace without proper isolation, cache keys can **dangerously collide**. Namespacing by environment/version reduces mistakes, but production isolation should rely on credentials, networking, ACLs, deployment/topology, and secrets management—not just a string prefix.

## 14. Invalidation after DB updates: mapping does not solve consistency

A database transaction updates `P42` from v7 to v8. Across cache regions, the following may exist:

```text
productViews::tenantA:P42       → v7
productSearchResults::tenantA:q → list containing old P42
categoryTree::tenantA:C1        → dependent relationship with P42
```

Evicting the exact `productViews` key does not automatically clear **dependent cache regions**. And with Caffeine across three JVMs, local eviction on JVM A does not delete entries on JVMs B/C.

### 14.1. A timeline to watch

```mermaid
sequenceDiagram
    participant W as Write service
    participant DB as Database
    participant C as Cache region productViews
    participant A as Request A
    W->>DB: Update P42 v8 in transaction
    DB-->>W: COMMIT
    W->>C: Evict P42
    A->>C: get P42
    C-->>A: Miss or value depending on timing
    A->>DB: Load source P42 v8
    A->>C: Put v8
```

The standard pattern is **DB commit first, then cache invalidation**; evicting before commit can cause a loader to read uncommitted old data and repopulate stale values.

**However:** committing the DB and then evicting the cache still leaves a **stale window** between commit and evict; if the app crashes there, the event can be lost. Placing `@CacheEvict` on a `@Transactional` method does not guarantee cache eviction executes **after successful DB commit** under all AOP/advisor orderings; you must verify the actual ordering/transaction semantics.

### 14.2. More reliable strategies

- Execute invalidation after commit using transaction synchronization or properly implemented/tested `AFTER_COMMIT` events.
- If invalidations must survive process crashes, use a **transactional outbox**/durable events/replay.
- Attach **`sourceVersion`/generation** to cached values or keys to block stale loaders/writers.
- For data requiring strong read-your-writes, use min-version checks, bypass the cache, or read the authoritative source.
- For multi-tier caches, establish invalidation delivery policies for both Caffeine L1 and Redis L2; TTL is a fallback layer, not proof of strong consistency.

No single Spring Cache annotation replaces this entire protocol.

## 15. TTL, eviction, and setting policies by region name

### 15.1. TTL is the age of an **entry**, not the age of the `CacheManager`

Saying the `productViews` region has a 2-minute TTL generally means **each entry** is configured to expire after that duration according to the provider's policy. A cache region can live for months in the process while entries inside continuously expire and reload.

### 15.2. Do not apply one TTL to all regions

| Region | Update frequency | Read pattern | Illustrative policy |
| --- | --- | --- | --- |
| `categories` | Low | Many repeated reads | Longer TTL, invalidate on edit |
| `productViews` | Medium | Hot products | Moderate TTL, version guard |
| `productSearchResults` | High/large cardinality | Many one-hit queries | Short TTL, bounded size/admission |
| `missingProductIds` | Can transition absent → present | Repeated reads of missing IDs | Short negative TTL, evict after create |
| `pricingPreview` | Freshness-sensitive | High reads | Very short TTL/bypass per business rules |

All of these are **conditional assumptions**, not a universal default TTL. Increasing TTL to boost hit rate can increase the stale response rate.

### 15.3. Eviction belongs to the provider

Caffeine provides `maximumSize`/`maximumWeight` and local per-cache-instance eviction. Redis has `maxmemory`/eviction policies and per-node/instance resources; a cache region **does not receive its own dedicated RAM quota** merely by having a distinct name.

In Redis Cluster, keys of a region may span multiple shards; one shard can evict heavily even when the cluster overall has free memory. Monitor distribution and hot keys rather than looking only at aggregate hit rate.

### 15.4. Cases where changing a `cacheName`'s TTL does not immediately affect all entries

Changing `RedisCacheManager` TTL or Caffeine config and deploying can behave differently:

- Old entries in Redis may retain the expiry set when they were written until replaced or expired.
- Local caches in new JVMs start with the new config and empty data.
- Old JVMs continue using the previous config during a rolling deployment.
- Newly versioned regions may reload all keys, causing a cold-start burst.

Rollout plans must account for **provider behavior and lifecycle**, rather than assuming a new TTL applies retroactively to all existing keys.

## 16. Common mistakes when choosing region names

### 16.1. Typos creating a different region

```java
@Cacheable(cacheNames = "productViews", key = "#p0") // right
ProductView find(ProductKey key) { ... }

@CacheEvict(cacheNames = "productsViews", key = "#p0") // wrong: extra s
void invalidate(ProductKey key) { ... }
```

Consequences:

- With a static manager, an error may occur because the region cannot be found.
- With a dynamic manager, `productsViews` can be created as a separate region; evict runs **without deleting the entry** in `productViews`.

Solution: define region names centrally as constants, write verification tests, and restrict dynamic region names.

### 16.2. Same `cacheName` across two managers

```text
localCacheManager  → productViews (Caffeine)
redisCacheManager  → productViews (Redis)
```

Spring does not copy entries between the two regions. If one method uses `@Cacheable(cacheManager="localCacheManager")` and another uses `@CacheEvict(cacheManager="redisCacheManager")` with `productViews`, invalidation **does not reach the region holding the entry**.

### 16.3. Key collisions when changing prefixes

`productViews::tenantA:P42` and `pricingPreview::tenantA:P42` are safe in separate namespaces if serialization and scope fit. Disabling prefixes turns both into `tenantA:P42`, risking overwrites or type errors on read.

### 16.4. Mistyped SpEL keys

`key="#id"` can fail to resolve if Java parameter names are not retained, or if the method parameter has another name. `#p0` is usually clearer for the first parameter; for multiple fields, use a `KeyGenerator` or an explicit canonical key method.

### 16.5. Creating too many dynamic regions

`@Cacheable(cacheNames = "product:"+productId)` is not valid static annotation syntax, yet a custom resolver calling `getCache("product:"+id)` per request can spawn unbounded cache instances. Keep **one `productViews` region** and use `productId` as the entry key.

## 17. Self-invocation: right `CacheManager`, yet the interceptor does not run

A common mistake is calling a cacheable method from another method **on the same bean** when using Spring proxy mode:

```java
@Service
public class ProductService {
    @Cacheable(cacheNames = "productViews", key = "#p0")
    public ProductView find(String id) {
        return repository.loadProduct(id);
    }

    public ProductView findInternal(String id) {
        return find(id); // Self-invocation: usually bypasses cache advice
    }
}
```

In standard proxy mode, `this.find(...)` bypasses the Spring proxy, so `@Cacheable` may not be applied:

- `CacheManager.getCache(...)` is not invoked by the interceptor on that path.
- The repository is called every time, even though the annotation looks right.
- Provider cache hit/miss dashboards show no corresponding lookups.

Solutions:

- Extract the cacheable method into a separate bean invoked **through a Spring proxy**;
- or move Cache abstraction calls into an explicit adapter;
- verify wiring/proxies in integration tests.

Do not conclude a cache region is broken just because an annotated method shows zero hits. First verify **whether calls actually pass through the interceptor**.

## 18. Multi-tier Caffeine + Redis: one region name or two?

Design:

```text
Request
   ↓
Caffeine L1 per JVM
   ↓ miss
Redis L2 shared
   ↓ miss
Database
```

The Spring Cache abstraction **does not automatically create an L1→L2 pipeline** when you register two managers with the same region name. A real multi-tier cache requires:

1. Look up L1, then L2 on L1 miss.
2. Load from the source when both miss, with concurrency limits.
3. Populate L2 and L1 with matching value/version/TTL.
4. Invalidate both tiers after source data changes.
5. Handle Redis outages, fallbacks, and stale policies.
6. Track metrics **separately per tier** so denominators are not mixed.

You can use two distinct regions `productViewsL1`/`productViewsL2` inside an adapter, or implement a composite `Cache` under `productViews` with an explicit contract. Either way, ensure `put`/`evict` and error handling work properly, not just `get`.

### 18.1. Per-tier hit rates

Suppose:

```text
10,000 requests through the application:
  Caffeine L1: 6,000 hits, 4,000 misses
  Redis L2 receives 4,000 lookups: 2,800 hits, 1,200 misses

L1 hit rate = 6,000/10,000 = 60%
L2 hit rate = 2,800/4,000 = 70% (of requests reaching L2)
Effective hit rate = (6,000+2,800)/10,000 = 88%
```

Do not add `60% + 70%` into a 130% hit rate. Nor assume source QPS is strictly 1,200/period if single-flight, refreshes, bypasses, retries, or fan-outs occur.

### 18.2. Why cache names need metric labels

If a dashboard only shows "90% cache hit rate" without `cacheName`, `CacheManager`/provider, and `tier`, you cannot tell if that comes from:

- local Caffeine on JVM A;
- Redis L2;
- the `categories` region which naturally hits more than `productSearchResults`;
- or another provider.

Metrics must clarify **context and denominators**, not just show a percentage.

## 19. Observing and verifying mappings in production

### 19.1. Questions you must be able to answer

| Question | How to verify |
| --- | --- |
| Which `cacheName` does the operation use? | Check annotation, `@CacheConfig`, custom resolver |
| Which `CacheManager` does the operation use? | Check bean config, `cacheManager`/`cacheResolver` |
| Does the region exist? | `getCache(name)`, `getCacheNames()`, test static/dynamic mode |
| Is the cache local or remote? | Provider type, connection config, environment |
| What is the full Redis key? | Prefix, key conversion, and serialization in integration tests |
| What are the per-region TTL/size settings? | Provider config, empirical test before/after expiry |
| Does evict delete the right entry? | Test same region + same key before/after mutation |
| Are there cache hits returning wrong data? | Tenant/scope validation, `sourceVersion`, and freshness |
| Are there cold misses on scale-out? | JVM restart/deployment metrics, source QPS |
| How many backend keys does a region create? | Trace/cache adapter, safe sampling, Redis metrics |

### 19.2. Recommended dashboard metrics

```text
cache_lookup_total{cache_name,provider,tier,result=hit|miss|error}
cache_load_total{cache_name,result=success|failure}
cache_eviction_total{cache_name,cause}
cache_operation_duration_seconds{cache_name,operation}
cache_entry_expiration_total{cache_name}
api_request_duration_seconds{endpoint}
origin_read_calls_total{dependency,reason}
stale_response_total{data_group}
cache_invalidation_delay_seconds{cache_name}
```

These are **suggested application-instrumented metric names**, not a list automatically exported verbatim by Spring/Redis/Caffeine. Built-in Caffeine stats, Redis `INFO`, and Micrometer meters differ in naming/granularity by provider and version.

### 19.3. Avoiding metric cardinality explosion

`cache_name` is a good label **when the list of regions is fixed and small**. Never put `productId`, arbitrary `tenantId`, raw Redis keys, emails, or query strings into metric labels. Millions of label values consume monitoring RAM/CPU and risk exposing sensitive data.

### 19.4. Do not confuse Redis server stats with app cache stats

Redis `keyspace_hits`/`keyspace_misses` count key lookups under Redis server semantics, potentially spanning multiple namespaces, and do not reflect Caffeine hits. To evaluate `productViews`, measure at the application/provider per region and **aggregate over the same window**.

## 20. Testing with a Spring context and real providers

### 20.1. Testing region name mapping

A configuration test:

```java
// Excerpt from a JUnit 5 test in a Spring test context.
@Autowired
CacheManager cacheManager;

@Test
void regionsAreRegistered() {
    assertNotNull(cacheManager.getCache("productViews"));
    assertNotNull(cacheManager.getCache("categories"));

    assertTrue(cacheManager.getCacheNames().contains("productViews"));
    assertTrue(cacheManager.getCacheNames().contains("categories"));
}
```

Note that `getCacheNames()` only reflects regions known to the manager and depends on dynamic/static behavior. With a dynamic manager, calling `getCache` inside a test can **create the region** right then; ensure the test verifies whether that is expected. With a static manager, also test that a misspelled name **does not silently exist**.

### 20.2. Testing cache hits through a Spring proxy

```text
Arrange:
  fakeRepository.loadView(P42) returns v7, increments sourceCallCount
  use Spring-managed ProductQueryService
  clear test region before each scenario in a controlled manner

Act:
  service.find(P42) → v7
  service.find(P42) → v7

Assert:
  sourceCallCount == 1
  selected CacheManager.getCache("productViews") contains entry P42
```

If you manually instantiate `new ProductQueryService(repository)` instead of using a Spring-managed bean/proxy, annotations are not applied. Tests must genuinely execute through interception.

### 20.3. Testing region names and keys for eviction

```text
1. Call find(P42) twice → source called once.
2. Update source to v8 with simulated commit.
3. Run invalidation on right manager + right region + right key.
4. Call find(P42) again → source called a second time and returns v8.
5. Verify v7 is no longer served on the tested API path.
```

With multiple dependent regions, test every region requiring invalidation; do not inspect only a single key.

### 20.4. Testing local Caffeine vs. remote Redis

| Test | `CaffeineCacheManager` | `RedisCacheManager` |
| --- | --- | --- |
| Cache hit within same instance | Yes | Yes |
| Same region name across two JVMs shares values | **No** | Possible, if same Redis config/key/serializer |
| JVM restart retains cached values | No | Depends on Redis persistence and TTL |
| TTL runs on local cache clock | Yes, testable with `Ticker` | Redis server TTL; local `Ticker` does not control it |
| Same name produces same physical key from Java object | Uses Java key `equals/hashCode` | Uses converter/serializer + prefix |
| `evict` in one JVM affects another JVM | Not automatically | Possible if same physical Redis key |
| Redis Cluster hash slots matter | No | Yes, for multi-key and routing |
| Caffeine stats/provider API | Yes | Not native Caffeine stats |

**Never test Redis TTL by advancing a Caffeine `Ticker`.** When using real Redis or test containers, Redis controls the TTL. Use appropriate test environments and never touch production caches for testing.

### 20.5. Comprehensive test matrix

| Scenario | Expectation |
| --- | --- |
| Static `CacheManager`, valid name | Resolves the right region |
| Static `CacheManager`, wrong name | Does not silently create region; error detected |
| Dynamic manager, wrong name | Test catches unwanted new region |
| Two `CacheManager`s with same name | Operation uses designated manager |
| `@CacheConfig` default and override | Region name chosen properly per method |
| `#p0` vs. default key | Lookup/evict keys match |
| Key missing tenant/locale | Test catches scope mismatch |
| Redis prefix on/off | No collisions across regions |
| Serializer/schema change | Does not silently misread old types/values |
| Caffeine TTL/size | Entries expire/evict per policy, JVM heap healthy |
| Redis TTL | Entries expire per Redis server clock |
| Null/negative results | Does not confuse `NOT_FOUND` with timeout |
| Self-invocation | Test detects proxy bypass |
| `@CacheEvict` after DB commit | No premature/missed invalidation per contract |
| Stale loader after invalidation | Does not write/serve forbidden version |
| Local JVM A/B | Does not assume shared Caffeine state |
| Cache outage | Bounded fallback; source protected from stampede |
| All-entries eviction | Cold misses do not overwhelm the source |

## 21. Troubleshooting workflow for "`@Cacheable` isn't working"

**Step 1 — Check interception.** Is `@EnableCaching` or auto-configuration active? Is the method called through a Spring proxy or self-invocation? Is the bean Spring-managed?

**Step 2 — Verify annotation and `cacheName`.** Do the names in `@Cacheable`, `@CachePut`, and `@CacheEvict` match? Does `@CacheConfig` override them? Is there a typo or a custom resolver returning unexpected `cacheNames`?

**Step 3 — Verify manager/resolver.** Are there multiple managers? Which one is selected for the operation? Is the cache instance Caffeine or Redis? Does `CompositeCacheManager` have a dynamic manager listed first?

**Step 4 — Verify entry key.** Are `#p0`, `#id`, key generator, tenant, locale, and schema version generated identically across get/put/evict?

**Step 5 — Verify policy.** Does `condition` bypass caching? Does `unless` prevent puts? Is TTL too short? Are nulls uncached? Is memory pressure evicting entries?

**Step 6 — Verify Redis.** Inspect the full Redis key after prefix/serializer; check endpoint/cluster/db. Are there network errors, auth/TLS failures, Redis Cluster redirects, replica lag, or serialization exceptions?

**Step 7 — Measure the source.** How many times is the repository actually invoked? Are there single-flight, refreshes, retries, or background jobs? Does cache hit rate use the same denominator as API requests?

**Step 8 — Test correctness.** Even on hits, do values have the right tenant, version, and freshness? Are invalidation events dropped or overwritten by late loaders?

**Never fix issues by setting infinite TTLs or running `clear()` across production** before finding the root cause; that can mask misconfigurations and trigger staleness or cache stampedes.

## 22. Practice: two regions, two backends, one data contract

### 22.1. Problem statement

A service has these operations:

- Read product descriptions for display: high repeated reads, short local caching allowed.
- Read category tree: shared across multiple JVMs, rarely changes.
- Update product price: must invalidate related results and never serve checkout price solely from stale cache.

Initial design:

```text
productViewsLocal → CaffeineCacheManager, 2-minute TTL, bounded
categoryTree      → RedisCacheManager, 30-minute TTL
source-of-truth   → Database
```

TTLs are hypothetical inputs for practice and must be adjusted to actual SLAs/freshness requirements.

### 22.2. Requirements

1. Configure two `CacheManager` beans with **explicit bean names**.
2. Annotate each `@Cacheable` operation with the right `cacheManager` and `cacheNames`.
3. Design product keys with appropriate tenant, locale, ID, and version.
4. Verify the Caffeine region is local and the Redis region is shared across two JVMs.
5. Set per-region TTL/size appropriate to each provider.
6. Write a test where two reads with the same key invoke the loader only once per cache instance.
7. Write a test where identical entry keys in two regions do not collide.
8. Simulate a DB update commit and invalidate the right region/key; test against stale loaders.
9. Measure per-region hit/miss, source QPS, p95/p99, memory/GC, and stale responses.
10. Simulate a Redis outage and a Caffeine cold restart; verify fallbacks do not overload the database.

### 22.3. Observation calculations

Suppose in 5 minutes:

```text
productViewsLocal:  8,000 hits, 2,000 misses (one JVM)
categoryTree Redis: 3,000 hits, 1,000 misses (lookups actually reaching Redis)
API total requests: 15,000
```

```text
productViewsLocal hit rate = 8,000 / 10,000 = 80%
categoryTree Redis hit rate = 3,000 / 4,000 = 75%
```

**You cannot add 80% + 75%** to compute a system-wide hit rate, as these can be **two regions, two request types, and two different denominators**. Nor conclude the source was called only 3,000 times if other requests bypassed/refreshed/retried/fanned out. To measure source load reduction, measure **actual origin calls against an equal-scope baseline**.

### 22.4. Acceptance criteria

- `CacheManager` selection is **deterministic**, not dependent on accidental bean ordering.
- Shared `cacheName`/keys are interpreted properly in each provider.
- Zero cross-tenant leaks or serializer mismatches.
- Per-region TTL, eviction, and null/negative policies are explicit.
- Invalidation targets the right key and manager; failures between DB commit and cache evict are handled.
- Caffeine is never mistaken for a Redis replica.
- Cache timeouts/failures are never disguised as ordinary cache misses.
- Monitoring breaks down by `cacheName`, provider/tier, and source load.
- Production all-entries clears are not used as a testing shortcut.

## 23. Common mistakes

**Mistake 1: "`@Cacheable(cacheNames="products")` means Spring will automatically create a Redis cache."** The annotation picks a logical name; the backend depends on the resolved `CacheManager`.

**Mistake 2: "`CacheManager` stores all keys and values."** `CacheManager` locates/manages regions; `Cache` together with the underlying provider executes lookups/storage.

**Mistake 3: "Region name equals database table name."** They may happen to share a word, but have no mandatory relationship; a region is a group of cached entries.

**Mistake 4: "Creating two Caffeine caches with the same name on two JVMs makes a shared cache."** Each JVM maintains independent local state.

**Mistake 5: "Redis `productViews` is a separate Redis database or shard."** Usually it is a key namespace/prefix in the same deployment, sharing node resources.

**Mistake 6: "With two managers having the same region name, one `evict` clears both."** Evict acts only on the cache instance selected for that operation; it does not broadcast.

**Mistake 7: "`CompositeCacheManager` is L1/L2 cache-aside."** It handles selecting a cache across managers, not a true multi-tier pipeline.

**Mistake 8: "A `CacheManager` with `size=20,000` means 20,000 entries total across all regions."** With a shared-builder Caffeine manager, each native cache region gets its own budget per implementation.

**Mistake 9: "`@Cacheable` and `@CacheEvict` sharing a region name is enough."** Entry keys must match, and the right manager/provider must be selected.

**Mistake 10: "`@CacheEvict` guarantees atomicity with a DB transaction."** No. You need after-commit, failure handling, and outbox/versioning when correctness requires it.

**Mistake 11: "`Cache.get` returning null means the DB lacks the object."** Null can mean miss; cached nulls also depend on wrappers/providers.

**Mistake 12: "Removing the Redis cache prefix shortens keys with no side effects."** It easily causes collisions across regions and serializer schemas.

**Mistake 13: "Changing `cacheName` or serializer has no operational impact."** It can trigger cold misses, leave old keys/stale data, and spike source QPS.

**Mistake 14: "An annotated Spring method is always intercepted by a proxy."** Self-invocation or non-Spring-managed beans bypass interception.

**Mistake 15: "`sync=true` means one loader cluster-wide."** Scope depends on the provider; local Caffeine does not provide distributed single-flight.

**Mistake 16: "High hit rate proves prices/permissions are right."** You still need proper key scope, versioning, invalidation, and source checks when required.

**Mistake 17: "Every `productId` should have its own `cacheName`."** Region names should be few and stable; product IDs are **entry keys**, not regions.

**Mistake 18: "`@Cacheable` automatically runs multi-key Redis transactions."** Each cache operation follows provider semantics; multi-key atomicity requires proper APIs/protocols and hash-slot constraints.

## 24. Self-check questions

**Question 1.** What are the different roles of `CacheManager` and `Cache`?

*Hint:* Manager looks up regions by name; Cache operates on entries inside a region.

**Question 2.** Does `@Cacheable(cacheNames="productViews")` tell you the cache lives in Redis?

*Hint:* No; you must inspect the configured `CacheManager`/provider.

**Question 3.** With a `CaffeineCacheManager` configured with `productViews` and `categories`, is `maximumSize(20_000)` a combined quota for both regions?

*Hint:* Not by default. Regions have separate native caches; check per-cache policies.

**Question 4.** Do two Spring Boot instances using Caffeine with the same name `productViews` automatically share entries?

*Hint:* No; local per JVM.

**Question 5.** When `RedisCacheManager` uses region `productViews` and key `tenantA:P42`, what does the full Redis key typically look like, and why check the config?

*Hint:* Typically `productViews::tenantA:P42`, though prefix/serializer can change it.

**Question 6.** Why can disabling cache-name prefixes cause bugs even when two regions store different object types?

*Hint:* Identical entry keys can become the same physical Redis key, causing overwrites or serializer errors.

**Question 7.** If two `CacheManager` beans both provide `productViews`, how can an annotation explicitly select one?

*Hint:* `@Cacheable(cacheManager="beanName", cacheNames="productViews")`.

**Question 8.** Does `CompositeCacheManager` automatically read L1 miss, then L2 hit, and populate L1?

*Hint:* No; multi-tier needs a dedicated adapter/read path.

**Question 9.** Why can a `productId` key be insufficient for a multi-tenant/localized view?

*Hint:* Different tenants/locales can return different data; the key must include the proper scope.

**Question 10.** `@Cacheable` stores with a `String` key while `@CacheEvict` evicts with a `ProductKey` object. What can happen?

*Hint:* Evict misses the entry even though the `cacheName` matches.

**Question 11.** When does `Cache.ValueWrapper` exist while `wrapper.get()` returns null?

*Hint:* When provider/policy allows caching nulls; unlike a null wrapper, which means miss.

**Question 12.** Why do `@Transactional` and `@CacheEvict` on the same method not automatically guarantee eviction happens after DB commit?

*Hint:* AOP/advice ordering and transaction boundaries must be verified; use after-commit/outbox when required.

**Question 13.** Why does self-invocation run the repository every time despite `@Cacheable`?

*Hint:* Calls within the same bean typically bypass the Spring proxy.

**Question 14.** Does a Redis cache region get its own RAM quota and hash slot simply because its name differs from another region?

*Hint:* No; a key namespace is neither an isolated resource nor a shard.

**Question 15.** When changing a cache name from `productViewsV1` to `productViewsV2`, what happens to hit rate and old keys?

*Hint:* The new region starts cold; old keys may linger until TTL/cleanup, increasing memory usage.

**Question 16.** How are a Caffeine L1 miss followed by a Redis L2 hit counted per tier?

*Hint:* L1 miss, L2 hit; each tier's hit rate uses a different denominator.

**Question 17.** What risks can `@CacheEvict(allEntries=true)` on a Redis region introduce?

*Hint:* Deletes many keys, spikes origin QPS, causes cache stampedes and latency; consider API/scan behavior.

**Question 18.** Why can a cache region with a 99% hit rate still violate business requirements?

*Hint:* It may serve stale data, wrong tenant/permissions, or wrong schema; technical hits differ from valid hits.

## Key takeaways

**Spring Cache manages caches by logical region name, not by physical storage location.** `CacheManager` takes a name like `productViews` and returns a `Cache` object; the cache interceptor uses it to look up, store, or remove an **entry key**. `@Cacheable` only describes the operation, while **`CaffeineCacheManager`** creates local regions per JVM and **`RedisCacheManager`** typically maps regions to Redis key namespaces/prefixes. **A region name is not a Redis database, shard, ACL, or transaction boundary.**

In **DATA_CACHING**, manage **`cacheName`, selected manager, key generation, TTL, eviction, serializer, and invalidation** as a unified contract. When multiple managers exist, specify routing explicitly; across multiple JVMs, never assume Caffeine synchronizes automatically; when the DB changes, use after-commit, versioning/outbox, and fallbacks matching consistency requirements. Measure **hit/miss per region and tier, origin QPS, p95/p99, memory/GC, stale responses, and provider errors**. A well-named cache region only adds value when it **reads the right key, returns accurate data, and reduces source load within operational budgets**.
