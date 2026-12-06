# The Role of the Spring Cache Abstraction and Cache Provider Libraries

A Spring Boot application can add a few lines of `@Cacheable` and significantly reduce database queries. However, that annotation is **not a self-operating cache memory**. It is part of the **Spring Cache abstraction**: Spring intercepts method calls, computes keys, looks up caches, and decides whether the method needs to be invoked. The actual data is stored in JVM memory, Redis, or another system **by the cache provider library/technology**.

Distinguishing these two roles prevents many common mistakes: enabling `@Cacheable` and assuming data expires automatically; choosing Redis and thinking Spring guarantees the freshest data after a transaction; configuring two `CacheManager` beans and assuming you have an L1/L2 cache; or placing permission checks inside the method body and accidentally bypassing them on a cache hit.

This lesson belongs to the **Spring Cache** chapter of the **DATA_CACHING** module. The module's goal is to design caches to reduce latency and source load while controlling correctness, freshness, and capacity; practice cache keys, TTL, eviction, invalidation, cache stampede prevention, and distributed caching using **Caffeine, Redis, and Spring Cache**, and then measure operational effectiveness. In this lesson, the focus is on **the contract and responsibility boundaries of Spring Cache**, rather than configuring a single provider in isolation while ignoring business semantics.

## 1. The foundational question: Does Spring Cache store data?

**Spring Cache** is an abstraction in the Spring Framework featuring interfaces such as `Cache` and `CacheManager` along with annotation-based caching mechanisms. It defines *how the application interacts with the cache*.

**The cache provider/library** implements *where the data lives, how capacity is managed, when entries expire, and whether access goes over the network*.

```mermaid
flowchart TD
    HTTP[HTTP request] --> F[Business facade: authentication, authorization]
    F --> P[Spring cache interceptor / AOP]
    P --> K[Generate cache key and select cache]
    K --> CM[CacheManager / Cache adapter]
    CM --> CA[Caffeine: in-JVM]
    CM --> RE[Redis: remote shared]
    P -->|Miss needs load| S[Service method]
    S --> DB[(PostgreSQL authoritative source)]
```

The Caffeine and Redis branches in the diagram represent **two cache provider options**, not a default sequential fallback. A standard Spring Cache configuration selects one corresponding `Cache` for each cache operation.

### Proper division of responsibilities

| Responsibility | Spring Cache abstraction | Cache provider / application |
| --- | --- | --- |
| Recognizing cached methods | Yes: interceptor + annotation | Not needed |
| Computing keys from parameters | Yes: key expression, `KeyGenerator` | Can additionally apply key serializer/prefix |
| Selecting cache/manager | Yes: `CacheResolver`, `CacheManager` | Provider creates the actual storage region |
| Looking up HIT/MISS in a cache | Calls the `Cache` API | Provider decides how entries exist |
| Storing values in RAM/over network | Not directly | Caffeine, Redis, other providers |
| Specific TTL/expiration | No universal TTL on `@Cacheable` | Provider/config, or custom adapter |
| Eviction due to memory pressure | Does not decide the algorithm | Caffeine/Redis policy |
| Serialization/replication/Cluster | Not guaranteed by itself | Redis driver/provider |
| Invalidation via annotation | Can invoke evict/clear | Provider only deletes within its managed scope |
| Consistency between Redis and DB | **Not guaranteed by itself** | Business architecture/outbox/versioning |
| Permission checks and tenant scope | Does not replace the application | Application must enforce before a hit |
| Cluster-wide stampede prevention | Not by default | Coordination/loader/source depending on design |

**Conclusion:** Spring Cache standardizes how *the cache is called*, without replacing data policies or cache operational responsibilities.

## 2. Three layers to distinguish when reading a Spring system

A caching system can be viewed in three layers:

1. **Business layer:** defines when data is allowed to be stale, which key belongs to which tenant, which source is authoritative, and which data must be re-verified.
2. **Spring Cache integration:** intercepts method calls, generates keys, looks up caches, invokes the loader when needed, and issues `put`/`evict` commands.
3. **Cache implementation:** Caffeine/Redis manages entries, TTL, eviction, memory, I/O, serializers, and availability.

```text
Business contract
  "Product summary may be stale up to policy limits;
   checkout price must be verified at the source"
          |
Spring Cache
  @Cacheable(cacheNames = ...)
  key SpEL / CacheManager
          |
Implementation
  CaffeineCache / RedisCache / custom Cache
          |
Runtime constraints
  heap/GC, Redis RAM/network, TTL, failover
```

If the business layer has not determined **which results are cacheable** or **the conditions for returning stale copies**, switching from Caffeine to Redis will not make the system more correct. Conversely, if the decisions are clear and you only want to swap engines, the abstraction layer reduces provider-coupled code.

## 3. Two foundational interfaces: `Cache` and `CacheManager`

### `org.springframework.cache.Cache`

The `Cache` interface is the contract for reading, writing, and deleting data within **a single cache region**. Common methods include:

| API | Role | What to understand |
| --- | --- | --- |
| `get(key)` | Looks up an entry by key, returning a wrapper or miss indicator | The wrapper may wrap a valid null value if the provider supports it |
| `get(key, type)` | Retrieves the value cast to the desired type | Must respect type/conversion rules; null can be ambiguous |
| `get(key, Callable<T>)` | Computes the value via a loader when missing | Load synchronization depends on provider capabilities |
| `put(key, value)` | Writes into the cache | Does not itself prove the version is newer than the DB |
| `evict(key)` | Requests deletion of a key | Deletion scope is determined by the provider |
| `clear()` | Requests clearing the cache region | Can be expensive and cause a cold miss storm |

Java snippet using the API manually instead of annotations:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

class ManualProductCache {
    private final CacheManager cacheManager;
    private final ProductRepository repository;

    ProductCard read(ProductKey key) {
        Cache cache = cacheManager.getCache("productCard");
        if (cache == null) {
            throw new IllegalStateException("Unknown cache region: productCard");
        }
        return cache.get(key, () -> repository.loadCard(key));
    }
}
```

This is a *usage pattern* example; fields/constructors and domain types must be added in the actual project. `get(key, Callable)` can reduce concurrent load depending on the provider, but **does not promise cluster-wide distributed single-flight**.

### `org.springframework.cache.CacheManager`

`CacheManager` returns a `Cache` by name:

```java
Cache cache = cacheManager.getCache("productCard");
```

The name `productCard` is commonly called a **cache name/region**. With Caffeine, a region may be a memory region inside the JVM. With Redis, a region may correspond to keys with a distinct prefix/TTL/serializer in the Redis service.

**Do not equate cache name with Redis key.** A Redis cache implementation might construct the final key as `productCard::tenant-A:p-42` or another representation, depending on the prefix/serializer.

## 4. Annotation mechanism runs via an interceptor, not "magic inside the method"

Spring Cache is typically enabled with `@EnableCaching` or the corresponding Boot configuration, and calls pass through the Spring AOP caching interceptor.

```mermaid
sequenceDiagram
    participant R as Caller
    participant P as Spring proxy/interceptor
    participant K as Cache
    participant M as Method body
    participant DB as Database
    R->>P: readProduct(tenant, id)
    P->>K: Lookup key
    alt Cache hit
        K-->>P: Value
        P-->>R: Value (method body does not run)
    else Cache miss
        K-->>P: Missing entry
        P->>M: Invoke method
        M->>DB: SELECT product
        DB-->>M: Product
        M-->>P: Value
        P->>K: Cache put
        P-->>R: Value
    end
```

Key characteristic: **on a hit, the method body may not execute**. This affects:

- Authorization checks placed only inside the method.
- Logging/tracing/counters executed inside the method body.
- Side effects being skipped.
- Transaction annotations and execution scope.
- Source version checks that only run in the loader.

**Only memoize read/computation functions with a clear contract.** A method that creates an order, deducts inventory, or writes a mandatory audit record must not be annotated with `@Cacheable` and risk being skipped on a hit.

## 5. Minimal example: `@EnableCaching` and `@Cacheable`

Base configuration:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheFeatureConfiguration {
}
```

Reading cached data:

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductCard(UUID productId, String name, long priceMinor) {}

@Service
class ProductCardReader {
    private final ProductRepository repository;

    ProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.findCard(tenantId, productId)
            .orElse(null);
    }
}
```

`ProductRepository` is an application interface that must be implemented. Using `#p0` and `#p1` for the key avoids relying on whether Java parameter names are preserved at runtime for SpEL to resolve `tenantId` or `productId`; you still need to analyze key strings and types when moving to Redis.

### What happens across two requests?

```text
Request 1: read(A, p42)
  -> cache miss
  -> repository.findCard(A, p42)
  -> cache put
  -> response

Request 2: read(A, p42)
  -> cache hit
  -> DOES NOT call repository
  -> response
```

However, if the configuration lacks a proper `CacheManager` or the annotation interceptor is not enabled, the example might **not cache as intended**. Never rely solely on the presence of `@Cacheable` in source code; run an integration test that counts repository invocations.

## 6. `@Cacheable` outputs the method result, not the HTTP response

Spring Cache typically caches **the method's return value**, not the entire HTTP response and all its components.

For example:

```text
@GetMapping("/products/{id}")
  -> Controller calls ProductCardReader.read(...)
  -> Spring Cache returns ProductCard
  -> Controller/HTTP layer builds ResponseEntity and serializes JSON
```

This means:

- If the view depends on locale, tenant, feature flag, or role, the key must reflect that.
- If the return value is a mutable object, callers can mutate the value held in a local cache.
- Do not assume a cache hit guarantees the HTTP response has the right headers/status/authorization policy.
- Data returned from Redis may be deserialized into a new object, whereas Caffeine may return the exact same object reference in the heap.

**Do not use caching as a veil over semantic changes** between the method and the response. Whichever boundary you cache at, you must have contracts and tests at that boundary.

## 7. `condition` and `unless`: Are they different?

The two conditions on `@Cacheable` are evaluated at different times:

- `condition`: decides **whether caching applies to this invocation**, based on the context before the result.
- `unless`: decides **not to store the result after the method runs**, typically based on `#result`.

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0.toString() + ':' + #p1",
    condition = "#p1.length() <= 100",
    unless = "#result == null || #result.size() > 500"
)
public List<ProductCard> search(UUID tenantId, String query) {
    return repository.search(tenantId, query);
}
```

This example demonstrates:

- Overly long queries can **bypass the cache**.
- `null` results or very large lists are not stored.
- `List.of()` has size 0, so it is **not excluded** by the size condition if the query succeeds and caching empty results is allowed.

**Note** a subtle point: when the cache **already hits**, the method does not run, so `unless` is not used as a filter for every existing cached value. Do not place authorization policies or hard freshness rules only inside `unless` expecting them to be checked on every hit.

### `unless` does not replace TTL/eviction

`unless` can skip writing a large value, but it does not automatically set a short TTL for negative results or bound total memory. That requires provider configuration or a custom adapter.

## 8. Cache keys: one of the most critical decisions

A correct key must correspond to **the parameters that actually determine the cached value**.

```text
productById("tenant-A", "p-42", "vi")
    => catalog:prod:product:v3:t:A:id:p-42:lang:vi
```

If the key is only `productId`:

```text
tenant-A / p-42 -> 250.000đ
tenant-B / p-42 -> 175.000đ
Shared Redis key "p-42" -> may return the wrong tenant's data
```

This is a **correctness and security** bug. With Spring, a cache hit can bypass the repository query containing the `tenantId` filter, so you cannot rely on the repository always filtering properly when the key is wrong.

### Keys must account for all relevant dimensions

| Dimension | When it must be included in the key |
| --- | --- |
| Tenant/organization | When data is partitioned by tenant |
| Object ID | When the value depends on a specific object |
| Locale | When text/formatting is localized |
| Role/visibility tier | When the representation varies by permission |
| Filter/sort/page | When caching query/list results |
| View/schema version | When the serializer or DTO changes |
| Feature flags | When they alter the content |
| Currency/pricing context | When it affects displayed prices |
| Environment/service namespace | When multiple environments/services share Redis |

Do not put raw access tokens, emails, phone numbers, or raw PII into keys just to avoid collisions. Use normalized identifiers or appropriate permission structures, and protect logs/metrics.

### A correct key alone does not replace authorization

If a user loses read permission after the cache is populated, a tenant-scoped key alone does not prevent an unauthorized caller from reading it. **Authorization must be evaluated at a boundary that always runs**, before the cache interceptor decides on a hit.

## 9. Default key generator and custom `KeyGenerator`

Spring provides `SimpleKeyGenerator` by default based on method parameters:

- No parameters → `SimpleKey.EMPTY`.
- One parameter → the parameter itself may be used as the key.
- Multiple parameters → creates a `SimpleKey` containing the parameters.

Using complex/mutable parameters as keys can lead to changing `hashCode()/equals`, serializer errors, or uncontrollable key representations when switching from Caffeine to Redis.

### A centralized key generator

```java
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ProductKeyConfiguration {

    @Bean("productKeyGenerator")
    KeyGenerator productKeyGenerator() {
        return (target, method, params) -> {
            if (params.length < 2) {
                throw new IllegalArgumentException("Expected tenantId and productId");
            }

            String tenant = params[0].toString();
            String product = params[1].toString();

            return "catalog:product:v3:t:" + tenant + ":id:" + product;
        };
    }
}
```

And usage:

```java
@Cacheable(
    cacheNames = "productCard",
    keyGenerator = "productKeyGenerator"
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

The code illustrates a specific method signature; in a real project, you need key-part normalization/escaping, validation, and a clear decision on who owns the namespace. **Do not declare both `key` and `keyGenerator` for the same cache operation**; they are mutually exclusive alternatives.

### Distinguishing application key and physical Redis key

A Redis provider may prepend a prefix such as `productCard::` to the key generator's output. Therefore, when designing Redis Cluster hash tags or key migrations, you must inspect the **final serialized key bytes**, not just the Java object returned by `KeyGenerator`.

## 10. First provider: In-JVM Caffeine

Caffeine is an in-process cache library suited for holding **small, hot, repeatedly read values within the same JVM**.

Configuring a dedicated `CaffeineCacheManager`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineProviderConfig {

    @Bean("caffeineCacheManager")
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummaryL1");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats());

        return manager;
    }
}
```

Usage path:

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productSummaryL1",
    key = "#p0.toString() + ':' + #p1.toString()",
    unless = "#result == null"
)
public ProductCard readLocal(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

**This configuration applies per application context/JVM.** If 20 instances are deployed:

```text
API JVM A -> Caffeine A
API JVM B -> Caffeine B
API JVM C -> Caffeine C
...
API JVM T -> Caffeine T
```

Each JVM maintains its own entries, TTL, eviction, and statistics. Calling `Cache.evict(key)` on A **does not automatically delete** the value on B or C.

### When to choose Caffeine?

- Small, hot values where Redis/DB round-trip cost is significant.
- Staleness is acceptable within the defined TTL/invalidation policy.
- Heap has headroom and GC overhead does not increase excessively.
- Per-key single-flight is needed within a single JVM.
- Cache entries do not need to survive application restarts.

Caffeine does not automatically ensure a single cluster-wide loader, does not emit invalidation events, and does not make DB transactions atomic with the cache.

## 11. Second provider: Remote shared Redis

Redis caching moves data **outside the JVM**, allowing multiple API instances to share the same cache region and avoiding duplicating every value on the heap.

A typical Spring Data Redis configuration:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisProviderConfig {

    @Bean("redisCacheManager")
    CacheManager redisCacheManager(RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration productConfig =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productSummaryL2", productConfig))
            .build();
    }
}
```

A method using that cache:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0.toString() + ':' + #p1.toString()",
    unless = "#result == null"
)
public ProductCard readShared(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

These Java snippets are **educational configuration examples**; they require imports, constructors, connection factory management, TLS/ACL, serializers, error policies, and alignment with the project's Spring Boot/Spring Data Redis version.

### What does Redis change?

- A cache hit incurs network I/O, Redis server processing, and serialization/deserialization.
- TTL and eviction are managed according to Redis/region configuration.
- One logical key can be read from multiple JVMs.
- Redis Cluster introduces hash slots, routing, and resharding/failover.
- Cache entries can survive API restarts, but must not be assumed permanently durable.
- You must handle Redis outages, timeouts, failovers, and replica lag.

**A shared Redis cache does not guarantee the freshest data relative to PostgreSQL.** The update source and cache invalidation are two separate systems that require consistency design.

## 12. Comparing the abstraction and providers in a responsibility table

| Criterion | Spring Cache | Caffeine provider | Redis provider |
| --- | --- | --- | --- |
| Recognizes `@Cacheable` | Yes | No | No |
| Intercepts calls via proxy | Yes | No | No |
| Generates SpEL keys | Yes | Receives resulting key | Receives resulting key |
| Data storage | Not an engine | JVM heap | Redis RAM |
| Specific TTL | No single standard annotation TTL | `expireAfterWrite/Access` | `entryTtl` / Redis expiry |
| Eviction | Does not choose algorithm | Size/weight/window admission/eviction | `maxmemory` policy and expiry |
| Hit latency | Depends on provider and interceptor | Usually low, no network | Involves network |
| Scope | Selected via manager | Cache instance inside JVM | Shared remote region/Cluster |
| Serialization | Does not fully handle by itself | Can hold Java objects directly | Key/value codecs strictly required |
| Cache loss on API restart | Depends on provider | Yes | Redis may still retain data |
| Multi-JVM invalidation | Does not broadcast automatically | No | Shared L2 key; separate L1s still require fan-out |
| Source consistency | Not guaranteed by itself | No | No |
| Cache miss coalescing | Depends on provider | Local per-key API available | No distributed single-flight by default |
| Outage | Built-in error handling hooks | Heap/GC/cold start | Network, server, failover |

**An abstraction does not erase the physical properties of the provider.** When switching from Caffeine to Redis, the annotation API may stay the same, but serialization, latency, privacy, failure modes, and deployment topology have all changed.

## 13. Selecting a `CacheManager` when multiple providers exist

When an application has **two `CacheManager` beans**, Spring needs to know which manager each operation uses. You can specify it explicitly:

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productSummaryL1",
    key = "#p0 + ':' + #p1"
)
public ProductCard readFast(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0 + ':' + #p1"
)
public ProductCard readShared(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

The two methods above illustrate **two separate choices**. They are **not yet** an L1→L2 layer where a single method call automatically tries Caffeine and then Redis.

### What is `CacheResolver`?

`CacheResolver` can select one or more caches based on the operation context. It is useful when you need to route caches based on call characteristics; however, a cache-selecting resolver **does not by itself define**:

- Reading Caffeine first, then Redis.
- Promoting data from L2 to L1.
- Cross-tier hard TTL deadlines.
- Complete invalidation across all replicas.
- Atomic version guards between tiers.

Those require a **cache adapter/tiered cache provider with explicit semantics** or custom application orchestration.

### Does `CompositeCacheManager` perform tiering automatically?

**No.** `CompositeCacheManager` can try multiple cache managers to **find a cache with a matching name**. It is not an engine that performs fallthrough lookups on each **data cache miss** and writes/promotes to both tiers.

Do not treat placing `CaffeineCacheManager` before `RedisCacheManager` in a composite as proof that you have L1→L2. You need integration tests that actually verify the miss path, promotion, TTL, and invalidation if you intend to use multiple tiers.

## 14. Boot auto-configuration and provider selection

Spring Boot can **auto-configure caching** depending on dependencies, beans, and properties. When multiple providers are on the classpath or you define custom `CacheManager` beans, the active choice may differ from what you expect.

An illustrative configuration when intentionally using Caffeine:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productCard
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=15s,recordStats
```

Depending on the Spring Boot version and already-defined beans, properties/auto-configuration apply differently. If you define a `CacheManager` bean manually, **verify which bean is actually used**; do not assume properties always override manual beans.

### Verification steps

1. Is `@EnableCaching`/the cache interceptor active in the Spring application context?
2. How many `CacheManager` beans exist, and which one is chosen as the default?
3. Are `cacheNames` pre-created properly or created dynamically on lookup?
4. Is the actual provider Caffeine, Redis, or another fallback?
5. Does `@Cacheable(cacheManager="...")` point to the right bean?
6. Are TTL/serializer/eviction applied to the **right region**?
7. Does calling the same key twice actually load from the source only once?

**Do not infer from build.gradle/Maven dependencies that the cache is running the right provider.** You must test the runtime configuration; this lesson does not require reading or modifying build files.

## 15. TTL, refresh, and eviction are not universal attributes of `@Cacheable`

An annotation:

```java
@Cacheable(cacheNames = "productCard")
public ProductCard read(...) { ... }
```

**does not carry a standard TTL**. TTL depends on where data is stored and how it is configured:

| Mechanism | Example policy | Scope |
| --- | --- | --- |
| Caffeine | `expireAfterWrite(15s)` | Per local cache instance |
| Caffeine | `expireAfterAccess(30s)` | Entry expires after idle period without access |
| Caffeine | `refreshAfterWrite(20s)` | Loading cache eligible for refresh, not a hard expiry |
| Redis | `RedisCacheConfiguration.entryTtl(60s)` | Redis cache region |
| Redis | `EX`/`PX` on command | Key written directly with expiration |
| Custom adapter | `hardExpiresAt` in envelope | Cross-tier freshness policy |

**TTL is not the same as eviction:** an entry can be evicted due to memory pressure before it expires.

### Freshness differs from physical expiration

If a product's price changes in the DB right after the value is cached, the entry can be **stale** even with 50 seconds of TTL left. Physical TTL only partially bounds staleness; reflecting changes sooner may require **after-commit invalidation, CDC, source revisions, or read-your-writes tokens**.

### Caffeine `expireAfterAccess` can be dangerous for hot keys

A continuously read key may never stay "idle long enough" to expire under an access policy, even if the source has changed. For data that must refresh within a hard bound, use write-based expiration/hard deadlines and appropriate invalidation mechanisms.

## 16. `@CachePut` and `@CacheEvict`: Spring invokes cache operations, not DB edits

The three common annotations serve different purposes:

| Annotation | Primary behavior | Risk |
| --- | --- | --- |
| `@Cacheable` | May skip method body on hit; stores result on miss | May skip side effects/authorization |
| `@CachePut` | Executes method and requests updating cache with result | Does not automatically compare versions or bind to DB transaction |
| `@CacheEvict` | Requests deleting key/cache on operation | Does not synchronize all JVMs or guarantee after-commit |

Example:

```java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0.toString() + ':' + #p1.toString()"
)
public void invalidateShared(UUID tenantId, UUID productId) {
    // Only illustrates cache evict behavior.
}
```

**Do not treat an empty body with an annotation as a sufficiently reliable invalidation pipeline.** You need to know when the method is called relative to transaction commit, retries when Redis fails, derived keys, and Caffeine L1.

### What does `beforeInvocation` mean?

With `@CacheEvict`, you can choose `beforeInvocation=true` to request eviction before the method runs, or rely on the default behavior of evicting after **a successful method invocation according to the cache interceptor**.

**"After method" does not automatically equal "after DB COMMIT".** If caching and transaction proxies are nested in a different order or the method starts an internal transaction, there can be windows where the cache is cleared before or after commit unexpectedly.

An integration test must verify the **actual ordering** between commit and invalidation in the production configuration, rather than inferring it from the annotation name.

## 17. PostgreSQL transactions and the cache are two separate atomic domains

Suppose a price update method runs:

```text
BEGIN DB TRANSACTION
UPDATE product SET price = ...
Spring Cache EVICT
COMMIT DB TRANSACTION
```

If eviction arrives **before commit**, a reader can miss, read the **old version** from the DB, write the old version to the cache, and then the writer commits the new version. Conversely, if the DB commits successfully but Redis eviction fails, the stale cache entry remains.

### One approach: after-commit invalidation

You can publish a domain event and use:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

record ProductChanged(UUID tenantId, UUID productId, long revision) {}

@Component
class ProductInvalidationListener {
    private final ProductCacheInvalidator invalidator;

    ProductInvalidationListener(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        invalidator.invalidate(event.tenantId(), event.productId(),
                               event.revision());
    }
}
```

This is an **illustrative skeleton**; the event must be published from an active matching transaction, injection and the invalidator must be implemented, and after-commit logic is not durable by default across process crashes.

### Why is an after-commit event not a complete solution?

- The process can crash after DB commit but before the listener runs.
- Redis may be unavailable right when invalidation is needed.
- Caffeine caches on other JVMs may not know about the event.
- A stale cache-aside reader can still repopulate the value after the key was evicted.
- A single product update may affect list/search/count caches across many keys.

When higher reliability is needed, consider **transactional outbox**, CDC/event consumers with retry/idempotency, reconciliation, and revision guards. Spring Cache is one link in the chain, not a multi-system transaction coordinator.

## 18. Stale fill: cache miss coalescing is not enough to guarantee revision order

A classic race:

```mermaid
sequenceDiagram
    participant R as Stale Reader
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Cache
    R->>DB: SELECT product rev17
    DB-->>R: rev17
    W->>DB: UPDATE rev18; COMMIT
    W->>C: Evict key
    R->>C: Put rev17 after key was deleted
    Note over C: Old version can resurrect
```

Spring `@Cacheable` does not inherently know that rev17 is outdated. Even `@CacheEvict` running on the exact key may not stop an in-flight loader that finishes late.

### Levels of protection

1. **Bounded staleness allowed:** short TTL, after-commit invalidation, and measuring commit-to-visible.
2. **Versioned value:** each cache payload carries `sourceRevision`, comparing versions on write.
3. **Version floor/tombstone:** retain a known revision watermark to block stale fills even if the value key was deleted or expired.
4. **Per-request `minRevision`:** when an actor just wrote rev18, never serve a cached copy below rev18.
5. **Read from the authoritative source:** for checkout prices, inventory deduction, and permissions requiring immediate revocation.

Doing `GET version` followed by `SET value` over **two separate round trips** is not an atomic CAS. With Redis, you may need Lua/transactions on **the same hash slot** or a provider supporting those semantics; with Caffeine, you can use atomic per-key operations inside one JVM, though that does not protect other JVMs.

**Do not treat the cache provider as a source of truth.** If the version floor is lost during Redis failover/eviction, the non-regression guarantee must be re-evaluated or backed by a more durable store.

## 19. Cache hits must never bypass access control

This is a serious flaw with annotation caching:

```java
@Cacheable(cacheNames = "productCard", key = "#p1")
public ProductCard read(UserPrincipal actor, UUID productId) {
    authorization.assertCanRead(actor, productId);
    return repository.loadVisibleProduct(actor, productId);
}
```

If the key only contains `productId` and the value was populated by a previous request, subsequent calls can **hit the cache and skip** `authorization.assertCanRead` inside the method body. If another user has different permissions, data leakage can occur.

### Separating the authentication/authorization facade and the cached reader

```java
@Service
class ProductQueryFacade {
    private final ProductAuthorization authorization;
    private final CachedProductReader reader;

    ProductQueryFacade(ProductAuthorization authorization,
                       CachedProductReader reader) {
        this.authorization = authorization;
        this.reader = reader;
    }

    public ProductCard read(UserPrincipal actor,
                            UUID tenantId, UUID productId) {
        authorization.assertCanRead(actor, tenantId, productId);
        return reader.readCached(tenantId, productId);
    }
}

@Service
class CachedProductReader {
    private final ProductRepository repository;

    CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    public ProductCard readCached(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

This way, **every request passes through authorization** at the facade before entering the cache interceptor. Whether using Caffeine or Redis, the security boundary is not bypassed on a cache hit.

**Condition:** this example assumes the `ProductCard` payload is the same view for every actor with read permission. If the content varies by role, actor, pricing tier, or locale, the key and model must reflect those dimensions or avoid shared caching in this manner.

## 20. Null, empty, and negative caching: responsibilities between Spring and the provider

A Redis `GET` can return nil because the key is absent; a key whose value is an empty string is still an existing key. In the Spring Cache abstraction, `null` has multiple semantics depending on call signature, serializer, and provider.

Distinguish between:

| State | Meaning | Must not be confused with |
| --- | --- | --- |
| `CACHE_MISS` | No valid entry in cache | Source `NOT_FOUND` |
| `HIT_FOUND("")` | Valid empty string cached | Cache miss |
| `HIT_FOUND([])` | List query succeeded with empty result | Resource `NOT_FOUND` |
| `HIT_NOT_FOUND` | Negative cache confirmed by source | Redis nil |
| `CACHE_UNAVAILABLE` | Redis timeout/connection error | Source `NOT_FOUND` |
| `DECODE_ERROR` | Value present but serializer cannot decode | Normal miss |

Spring can handle cached nulls via value wrappers/sentinels depending on provider and configuration. `RedisCacheConfiguration.disableCachingNullValues()` is an option to **not store nulls**, not a complete negative caching strategy.

### `unless = "#result == null"`

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.findCard(tenantId, productId).orElse(null);
}
```

A non-existent ID may be reloaded on every call because `null` is not cached. If negative lookups are expensive, the application can cache an **explicit `NOT_FOUND` marker** with a **separate short TTL**, while invalidating on CREATE and preventing cardinality explosion.

Never treat timeouts, `FORBIDDEN`, or deserialization errors as a `NOT_FOUND` marker. **Negative caching is a business conclusion**, not a way to mask provider errors.

## 21. `Optional.empty()` and null caching must be tested in practice

A method returning `Optional<Product>` may be handled by Spring Cache via the unwrapping/conversion mechanism of the active Spring version.

```java
@Cacheable(cacheNames = "productById")
public Optional<ProductCard> find(UUID productId) {
    return repository.findCard(productId);
}
```

**Do not assume**:

- `Optional.empty()` always creates a negative Redis key.
- `Optional.empty()` is always a miss.
- A JSON `null` decoded into null still retains key-existence metadata.
- Caffeine and Redis have identical null/Optional semantics.

If the business requires precisely distinguishing `FOUND`, `NOT_FOUND`, and `MISS`, an envelope such as `DomainLookup`/`CacheRead` may be clearer. Always integration-test **cache manager + serializer + annotation + actual return type**, especially when switching providers or upgrading Spring.

## 22. Concurrency: `sync = true` and the limits of single-flight

`@Cacheable` provides an option:

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

`sync=true` asks Spring to coordinate computing the value for the same key using the provider's capabilities. With a compatible Caffeine setup, it can reduce concurrent loaders **within a single cache instance/JVM**.

However:

- **It does not by default** create a distributed lock across 20 JVMs.
- If cache-aside misses on Redis occur concurrently before anyone populates it, multiple DB loaders can still run.
- It does not replace a source bulkhead when many **different** keys miss simultaneously.
- It does not guarantee the value read by the loader is the newest version.
- It has restrictions when combined with `unless`/multiple caches/operations; check the contract for your Spring version.
- Self-invocation bypassing the proxy can also bypass `sync=true`.

**Single-flight reduces duplicate work**, but does not guarantee good p99 if the leader is slow and all followers wait. Across multiple JVMs, you may need Redis L2, distributed coordination, refresh, or precomputation depending on source cost.

## 23. Spring proxy: why self-invocation makes annotations "not run"

Suppose:

```java
@Service
class ProductService {
    public ProductCard readControllerPath(UUID tenantId, UUID productId) {
        return this.readCached(tenantId, productId);
    }

    @Cacheable(cacheNames = "productCard")
    public ProductCard readCached(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

In typical proxy interception mode, calling `this.readCached(...)` within the same object **does not pass through the caching proxy**, so the annotation may not be applied. Similarly, methods not intercepted by the proxy due to visibility/lifecycle can prevent caching from working as intended.

### How to avoid this

- Place the cached reader in **a separate Spring bean**, and invoke it through a Spring-managed bean.
- Ensure the method is invoked through the proxy and has supporting visibility/modifiers.
- Never manually call `new ProductService(...)` and expect annotations to take effect.
- Write integration tests with a real ApplicationContext, calling through the proper service boundary.
- If choosing AspectJ weaving instead of proxies, that is a different model requiring specific configuration and testing.

**An annotation in a source file is not proof that the runtime is caching.** You must verify loader invocation counts and cache hits on the actual execution path.

## 24. Serialization: a major difference when switching from Caffeine to Redis

Caffeine typically holds Java objects directly in the heap. Redis stores bytes/strings/data structures according to the configured serializer. Therefore, when changing providers:

- Objects must be compatibly serializable/deserializable.
- Data types and schema versions must be explicit.
- Avoid Java native serialization if it conflicts with the system's security/compatibility policies.
- Do not let different app versions write the same key using incompatible codecs.
- Key prefixes/serializers affect Redis Cluster hash slots.
- Overly large payloads can increase network/CPU load even on cache hits.

A versioned namespace:

```text
catalog:prod:productCard:v3:t:tenant-A:id:p-42
catalog:prod:productCard:v4:t:tenant-A:id:p-42
```

During a rolling deployment, v3/v4 may coexist in Redis until TTL expires or they are safely cleaned up. When changing cache providers/serializers, monitor memory growth from overlap and handle invalidation events for the corresponding representations.

### Deserialization failure is not a cache miss

If Redis holds v3 JSON while service v4 expects a different schema, a parse failure **does not prove the product does not exist**. The adapter should emit `decode_error` metrics and apply a safe regenerate/bypass policy; avoid `catch(Exception){ return null; }` which leaks errors into business logic.

## 25. Combining Caffeine L1 + Redis L2 does not emerge automatically from annotations

Desired multi-tier architecture:

```mermaid
flowchart TD
    REQ[Request] --> AUTH[Authorization]
    AUTH --> L1{Caffeine L1}
    L1 -->|Valid HIT| RETURN[Return]
    L1 -->|MISS| L2{Redis L2}
    L2 -->|Valid HIT| PROMOTE[Admission + copy L2 -> L1]
    PROMOTE --> RETURN
    L2 -->|MISS| DB[(PostgreSQL)]
    DB --> PUT[Version-aware put L2 / L1]
    PUT --> RETURN
```

This is an **orchestration path that the application must implement or choose a supporting provider for**, not the result of writing:

```java
@Bean CacheManager caffeineCacheManager() { ... }
@Bean CacheManager redisCacheManager() { ... }
```

### Questions to answer before layering tiers

1. If L1 misses but L2 hits, who **promotes** the entry into L1?
2. If the L2 value only has 3 seconds of hard freshness left, should L1 be given a fresh 15-second TTL?
3. When a writer commits, is deleting Redis L2 enough to clear 20 Caffeine L1 caches?
4. During an L2 outage, who distinguishes unavailable from miss and caps DB load?
5. If a rev17 loader finishes after rev18, who blocks the stale overwrite?
6. If a cache region holds negative results, do L1 and L2 share the same business semantics?
7. If a key is 10 MiB, should it be admitted into L1?
8. How do Redis Cluster resharding/failover affect coherence/invalidation?

A `CompositeCacheManager` typically only helps **look up a region in one of several managers**; it does not answer these questions by itself.

## 26. Protecting the source during cache misses or Redis unavailability

A cache reduces source load when healthy, but can **amplify load** during an incident.

Suppose:

```text
Traffic: 15,000 requests/s
Caffeine L1 hit: 80%
Redis L2 receives: ~3,000 lookups/s
Safe DB capacity: ~300 source loads/s
```

When Redis L2 is unavailable, if every L1 miss queries the DB, around **3,000 requests/second** can hit the source—10 times the illustrative threshold. Spring `@Cacheable` does not natively include a global source rate limiter or distributed single-flight.

Measures needed in the architecture:

- **Per-key single-flight** locally/in-provider.
- **Bulkhead/semaphore** capping concurrent loads.
- **Bounded queue** and follower timeouts.
- **Retry budget + backoff/jitter**, avoiding unbounded retries.
- **Stale-while-revalidate** only while data is within its hard deadline and business policy permits.
- **Fail-closed** for data that must be verified at the source when unreadable.
- **Circuit breaker** and well-defined degraded responses when Redis or the DB is failing.

### Cache error ≠ cache miss

Redis connection timeouts, unhandled Cluster redirects, or serialization errors **are not** genuine key misses. You need a `CacheErrorHandler`/adapter or explicit read path so errors are not silently turned into `NOT_FOUND`.

When caching is critical enough that losing it breaks SLOs, a fallback strategy must be **tested under realistic load**, not just with a single unit-tested exception.

## 27. `CacheErrorHandler` and the limits of error masking

Spring Cache provides hooks such as `CacheErrorHandler` to handle provider errors on corresponding cache operations.

Principles:

- **Clear logs/metrics** by operation (`get/put/evict/clear`) and cache region.
- If the business permits cache-aside fallback, a cache-get error may be bypassed **within the source load budget**, not unconditionally.
- If post-commit eviction fails, do not consider the event reliably processed just because the cache handler swallowed the exception.
- A serializer/key schema error may be a bug requiring alerts and fail-fast, unlike transient timeouts.
- For sensitive data, **fail-closed** may be necessary to avoid serving unverified values.
- A Spring Cache-level handler **does not provide DB bulkheads, circuit breakers, or durable retry queues**.

A harmful shortcut:

```java
catch (RuntimeException redisError) {
    return null; // all errors become cache miss / NOT_FOUND
}
```

Better, build a result layer that distinguishes:

```text
CACHE_HIT(value)
CACHE_MISS
CACHE_UNAVAILABLE(reason)
CACHE_PROTOCOL_ERROR(reason)
```

Then the business layer applies the appropriate decision. Not every use case needs a heavy custom wrapper, but **the error contract must be explicit** before choosing to swallow exceptions.

## 28. Correctness differs from hit rate: defining SLOs

Example product summary API:

- Needs reduced DB QPS.
- API p95 under the business threshold.
- Descriptive info can lag slightly within a bounded window.
- Final checkout price must come from the authoritative quote/source.
- Tenants must never access another tenant's data.

A cache with a 99% hit rate that **returns the wrong price** during a transaction is still a critical failure.

### SLO categories to measure

| Category | Question |
| --- | --- |
| Cache hit | How many requests read a valid entry? |
| API latency | p50/p95/p99 across cache, source, and serialization? |
| Source load | DB QPS, connection usage, query latency? |
| Freshness | How long from commit until users see the new version? |
| Consistency | How often is cache `sourceRevision` lower than the source? |
| Security | Can cache hits be accessed by the wrong tenant/role? |
| Capacity | Caffeine heap/GC, Redis used memory/eviction? |
| Resilience | Do Redis timeouts/failovers trigger source overload? |

Do not simply report `@Cacheable` hit counts and declare success. The Spring abstraction is just a tool; **the ultimate goals are latency, source load, and result correctness**.

## 29. Two-tier hit rate formula example

Suppose an endpoint receives 10,000 requests/s.

- \(H_{L1}=0.85\): 85% of requests hit Caffeine.
- \(H_{L2\mid L1miss}=0.90\): among **L1 misses**, 90% hit Redis.

Then:

\[
Q_{L2}=10{,}000(1-0.85)=1{,}500\ \text{lookups/s}
\]

\[
Q_{\text{source}}\approx1{,}500(1-0.90)=150\ \text{loads/s}
\]

System-wide rate resolved before hitting the source:

\[
H_{\text{total}}
=0.85+0.15\times0.90=0.985=98.5\%
\]

**Do not add 85% + 90% = 175%**; the denominator for L2 hits is only the requests that missed L1. This calculation omits refreshes, retries, batching, prefetching, negative results, and multiple requests coalesced into one source load.

### What metrics does Spring Cache measure by itself?

The Spring Cache abstraction does not automatically provide a dashboard covering API p99, stale reads, source QPS, and Redis network bytes. Many metrics come from **provider metrics, Spring Boot Actuator/Micrometer (if configured), client telemetry, and application instrumentation**.

If you need visibility across **two tiers**, you must collect metrics at L1, L2, and the source. A single hit ratio from one provider cannot tell you the database load.

## 30. Capacity and cost are still determined by the provider

### Caffeine across multiple JVMs

Suppose 20 JVMs each hold 10,000 objects with a measured average footprint of 2 KiB/entry:

\[
M_{L1,\text{cluster}}
\approx20\times10{,}000\times2\text{ KiB}
=400{,}000\text{ KiB}
\approx390.6\text{ MiB}
\]

This is a resident memory estimate, excluding unestimated GC/overhead and peak transient allocations. Caffeine `maximumSize` controls entry count; `maximumWeight` uses an **application-defined weigher** and does not measure exact heap bytes automatically.

### Shared Redis

Redis L2 avoids duplicating hot payloads in every JVM, but must account for:

- Key/value memory and data structure overhead.
- `maxmemory`, eviction policy, and TTL.
- Allocator fragmentation, RSS, and buffers.
- Replication factor and failover.
- Network/serialization CPU.
- Redis Cluster slot/primary skew, hot keys/hot shards.

**Redis memory is per node/shard**, not an automatically pooled RAM bucket. If one primary evicts heavily while other nodes have spare memory, inspect slot distribution and key-size distribution.

### Cost decisions must evaluate marginal benefit

If raising Caffeine from 64 MiB to 128 MiB/JVM barely reduces Redis GETs while increasing GC p99, that may be a poor trade-off. If Redis caches rarely repeated values, caching may spend money without cutting DB QPS much. Measure **the hit-rate curve against memory budget** on real workloads.

## 31. Serialization and cache keys in Redis Cluster

Redis Cluster maps keys across **16,384 hash slots**. A key is hashed with CRC16/XMODEM over the full key or a valid **hash tag** inside curly braces.

For example:

```text
product:{t-A:p-42}:value
product:{t-A:p-42}:revision-floor
```

Both keys share the same hash tag and therefore map to the same slot, suitable when a Lua/CAS script must atomically update both the value and revision floor on a single primary.

However, if Spring Redis Cache prepends a prefix containing an earlier hash tag, or the serializer produces unexpected key bytes, **same-slot co-location can break**. Always inspect the **final key in Redis**, not just the annotation's key expression.

### Beware of overly broad hash tags

```text
product:{tenant-A}:p1
product:{tenant-A}:p2
product:{tenant-A}:p3
...
```

This groups every key for tenant A into a single slot. A hot tenant can overload one primary, negating sharding benefits. Only co-locate keys that **genuinely require multi-key atomicity**.

Spring Cache does not turn Redis commands across hash slots into atomic transactions. `@CacheEvict(allEntries=true)` may need to delete many keys using the provider's mechanism; its semantics, latency, multi-shard Cluster risks, and scan/clear strategy must be verified. Never treat `clear()` as a cluster-wide atomic transaction.

## 32. Where to test to prove the abstraction and implementation work?

A good test suite should go through **a real Spring ApplicationContext**, not just invoke a plain Java method directly.

| Test case | What to prove |
| --- | --- |
| First request calls cached reader | Miss → loader invoked → put |
| Second request with same key | Cache hit → loader does not run a second time |
| Two tenants with same product ID | No erroneous entry sharing |
| Changing locale/filter | Different key when representation differs |
| `condition=false` | Cache bypassed properly |
| `unless=true` after method | Result not stored |
| Empty list `[]` result | Valid empty result can be cached |
| Returning `null`/`Optional.empty()` | Matches provider null/negative semantics |
| Self-invocation `this.readCached` | Detects proxy non-interception |
| `@Cacheable` hit when permission revoked | Authorization still executes at facade |
| `@CacheEvict` after DB commit | Actual commit/invalidation ordering holds |
| Redis eviction/failover | Cache unavailable classified, fallback works |
| 100 threads same key on Caffeine | Loader coalescing within one JVM |
| 10 JVMs missing same key | Does not assume distributed single-flight |
| Value exceeding memory budget | Admission/eviction/GC behave properly |
| Changing serializer in rolling deploy | Does not misread keys of another schema |
| L1 holds stale copy, L2 invalidated | Freshness policy bounds staleness |
| Stale loader writes after invalidation | Version guard/floor blocks when required |
| Redis Cluster `MOVED`/`ASK` | Driver routes properly, not treated as miss |
| DB replica lag | Does not serve copy below `minRevision` |

**Do not just mock `CacheManager` to return a value and consider Redis/Caffeine tested.** Mocking helps test coordination logic, but real TTLs, serializers, proxies, connection timeouts, and Cluster routing require **integration tests against the real provider or a representative environment**.

## 33. Example test counting repository invocations

Illustrative snippet using Spring Boot test and a repository mock:

```java
@SpringBootTest
class SpringCacheIntegrationTest {

    @Autowired ProductCardReader reader;
    @MockBean ProductRepository repository;

    @Test
    void repeatedReadUsesCache() {
        UUID tenant = UUID.randomUUID();
        UUID product = UUID.randomUUID();

        ProductCard value = new ProductCard(product, "Balo", 250000L);
        when(repository.findCard(tenant, product))
            .thenReturn(Optional.of(value));

        assertEquals(value, reader.read(tenant, product));
        assertEquals(value, reader.read(tenant, product));

        verify(repository, times(1)).findCard(tenant, product);
    }
}
```

Using `@MockBean` is familiar across many Spring Boot versions; newer versions may have replacement APIs. Choose the mocking annotation suited to **your active Spring Boot version**. Ensure tests use fresh caches or unique keys to prevent cross-test pollution.

This test verifies caching through the proxy path if the bean is Spring-managed and the interceptor is enabled, but **does not prove**:

- Data is not stale after a writer commit.
- Redis Cluster behaves properly during failover.
- Multi-JVM invalidation propagates sufficiently.
- Production provider matches the test profile.
- The final API still enforces authorization.

Additional tests for TTL, after-commit events, and fault injection are needed for system-wide confidence.

## 34. Synthesis scenario: Choosing Spring abstraction or direct provider APIs?

Suppose there are three data regions:

| Region | Goal | Suggested policy |
| --- | --- | --- |
| `catalogCard` | Small, very hot values, changing a few times/hour | Local Caffeine, appropriate TTL/hard deadline |
| `productDetail` | Larger values, shared across multiple JVMs | Shared Redis, TTL/serializer/schema key |
| `checkoutQuote` | Time-bounded final price needing transactional guarantees | Authoritative quote/source; cache only as hint if allowed |

### When are annotations enough?

`@Cacheable` is usually reasonable when:

- The method is a pure read keyed by parameters.
- The source loader is expensive enough relative to caching.
- Cache keys and null semantics are simple.
- Provider TTL/invalidation satisfies freshness.
- Custom CAS/fencing or complex multi-tier flows are not needed.
- Spring proxy behavior is easy to integration-test.

### When to use an explicit adapter/API?

It can be better when:

- **L1→L2→source** with promotion/admission is required.
- Per-request `minRevision`/source revision guards are needed.
- `hardExpiresAt` must be enforced across tiers.
- Multiple outcomes (`FOUND/NOT_FOUND/UNAVAILABLE`) exist.
- Custom single-flight/distributed coordination is required.
- Redis errors must be classified for bounded fallback.
- You want tight control over cache writes aligned with transaction commits and CDC events.

**There is no rule to "always use annotations" or "always avoid annotations".** The choice depends on cache semantic complexity and testability.

## 35. Safe rollout workflow with Spring Cache

### Phase 1 — Define the contract

- What is the source of truth, and who is authorized to read?
- What is the maximum acceptable staleness?
- How should keys vary by tenant, actor, locale, and view version?
- Is negative caching needed?
- Which data must never be decided solely from a cache hit?

### Phase 2 — Choose provider and scope

- Local Caffeine if values are small/hot per JVM.
- Shared Redis if reuse across multiple JVMs is required.
- Skip L1 if coherence complexity outweighs benefits.
- If two-tiered, define an adapter that genuinely coordinates L1/L2.

### Phase 3 — Declare cache behavior

- `@EnableCaching`/interceptor.
- `@Cacheable` and key strategy.
- Explicit `CacheManager` when multiple providers exist.
- Per-provider TTL/size/eviction.
- Serializer/versioned namespace for Redis.
- Null/empty/negative outcome contract.

### Phase 4 — Ensure correctness

- Authorization before cache.
- After-commit invalidation; reliable event/retry/fan-out per SLO.
- Block stale overwrites/fills with revision/floor when needed.
- Do not reset source age when promoting L2→L1.
- Fallback/bulkhead when Redis or the source fails.

### Phase 5 — Measure and tune

- Hit/miss per cache region/provider.
- Redis GET/s, DB QPS, API p95/p99.
- Caffeine heap/GC, Redis memory/eviction.
- Cache loader count, error rate, Redis latency/failover.
- Commit-to-visible and security validation.
- Canary + rollback when changing TTL/serializer/provider.

**For new implementations, start with the simplest architecture that meets the SLO and add complexity based on measurements.** Do not turn every read method into `@Cacheable` simply because the annotation is short.

## 36. Common misconceptions and how to verify

| Misconception | Why it is wrong | Proper verification |
| --- | --- | --- |
| "Having `@Cacheable` means data is definitely cached." | May lack interceptor/manager or suffer self-invocation | Test repository call count through Spring bean |
| "Spring Cache sets TTL automatically." | TTL lives in the provider/adapter | Measure actual expiration per region |
| "Caffeine and Redis differ only in config." | Scope, I/O, serialization, failure modes differ | Measure p99, network, GC, and outages |
| "Two `CacheManager`s create L1+L2." | No default promotion/invalidation | Trace each tier; test L1 miss/L2 hit |
| "`sync=true` blocks duplicate loads across all JVMs." | Not a distributed lock by default | Test concurrently across multiple JVMs |
| "Cache hits still run authorization inside the method." | Method body may be skipped | Test revoked permissions on a key hit |
| "`@CacheEvict` runs after DB commit." | Method timing and commit timing differ | Test transaction/event sequencing |
| "Redis is the freshest data source." | Commit–invalidation gap, failover, stale fill | Measure `sourceRevision`/commit-to-visible |
| "`null` always means absent in DB." | Could be miss, negative, JSON null, or error | Explicit outcome type |
| "High cache hit rate is enough." | Could be stale/wrong tenant/GC overload | Measure latency, source, freshness, security together |
| "Evict all keys to be safe." | Easily causes cold miss storm/DB overload | Targeted invalidation + bounded warmup |
| "Redis Cluster hash slots create cross-shard transactions." | Atomicity is bounded per slot/node | Test `CROSSSLOT`/transaction contract |

## 37. Practice exercise: catalog across 12 Spring Boot instances

Assumed system:

```text
12 Spring Boot API instances
PostgreSQL: authoritative data
Caffeine L1: 15s expireAfterWrite, 64 MiB weight/JVM
Redis L2: 60s TTL, shared
Spring Cache @Cacheable: used for catalog summary

Traffic:
  10,000 GET/s
  85% hit Caffeine
  90% of L1 misses hit Redis L2

Requirements:
  Cache key distinguishes tenant + product + locale + schemaVersion
  Product summary has a freshness SLO
  Final checkout price verified at source
  Redis errors must not overload the DB

Incidents to test:
  Writer commits product rev18
  One JVM still holds Caffeine rev17
  One reader read rev17 before commit and returned slowly
  Redis temporary timeout/Cluster redirect
```

### Questions

1. What is Spring Cache responsible for, and what are Caffeine/Redis responsible for in this system?
2. What does `CacheManager.getCache("productCard")` return? Is it guaranteed to be Redis?
3. If two `CacheManager` beans exist, how do you select the right provider for a method?
4. Why do two managers not automatically form L1→L2?
5. When `@Cacheable` hits, does the method body run? How does that impact authorization?
6. With `@CacheEvict` on a transactional method, can you assume events always fire **after COMMIT**?
7. Do a 15s Caffeine TTL and a 60s Redis TTL guarantee source age never exceeds 60s upon promotion?
8. When a rev17 reader populates the cache after rev18 committed/evicted, what is the risk?
9. If Spring has `@Cacheable(sync=true)`, are all 12 JVMs guaranteed to run only one DB load?
10. Is a 200 KiB `ProductCard`, read once per JVM, worth admitting into L1?
11. Do `Optional.empty()` and Redis nil have the same meaning?
12. How should keys be chosen so tenant-A and tenant-B with the same product ID do not share entries?
13. If Redis times out and the code returns `null`, what wrong conclusion might the API draw?
14. To compute the system-wide hit rate, which metric sources must be aggregated?
15. When migrating from Caffeine to Redis, what additional serializer, key bytes, and failure modes must be checked?

### Calculation hints

With 10,000 GET/s total and 85% L1 hit rate:

\[
Q_{L2}=10{,}000\times0.15=1{,}500\ \text{GET/s}
\]

Of those, 90% hit L2; the source receives roughly:

\[
Q_{\text{source}}\approx1{,}500\times0.10=150\ \text{loads/s}
\]

This is a simplified model excluding refreshes, retries, duplicate loaders, and multi-key calls. During a Redis outage, **1,500 requests/s** could try to fall through to the DB without a source bulkhead. You must bound load according to the actual DB budget, not just add cache annotations.

**Freshness:** if L2 loads rev17 at T=0 and L1 copies it at T=55, a 15s L1 TTL can serve it until T=70, even though L2 expired at T=60. You must carry `hardExpiresAt`/source revision across tiers if policy enforces a source age limit.

**Authorization:** enforce before the cached reader, not solely in the method body. **Transaction:** after-commit invalidation with retries/durable events per SLO. **Provider:** explicitly choose Caffeine/Redis, versioned keys/serializers, and verify real metrics.

### Acceptance checklist

- [ ] Understand Spring Cache is an abstraction, not a Redis/Caffeine engine.
- [ ] Distinguish `Cache`, `CacheManager`, `CacheResolver`, and cache providers.
- [ ] Enable caching interceptor and test through Spring bean/proxy.
- [ ] Know when `@Cacheable` skips the method body.
- [ ] Keys reflect tenant, locale, role/view, and schema version when they affect output.
- [ ] Authorization still runs on cache hits.
- [ ] Explicit `CacheManager` specified when multiple providers exist.
- [ ] Do not assume `CompositeCacheManager` creates tiering.
- [ ] TTL/expiration/eviction configured and tested on the right provider.
- [ ] Null/empty/negative/miss/unavailable distinguished.
- [ ] Appropriate transaction commit → invalidation design in place.
- [ ] Source revision/hard deadline/version guard present when needed.
- [ ] `sync=true` tested within provider scope.
- [ ] Backpressure/timeout/fallback present when Redis fails.
- [ ] Serializer/schema versioning in place when using Redis.
- [ ] Measure hit/miss, DB QPS, API p99, Redis network, Caffeine heap/GC, and freshness.
- [ ] Integration tests cover self-invocation, multi-instance, failover, and stale fill.

## Conclusion

**Spring Cache provides an abstraction enabling applications to declare caching at the method level via `@Cacheable`, `@CachePut`, and `@CacheEvict`, alongside the `Cache` and `CacheManager` interfaces.** Spring decides how to intercept calls, select keys/caches, and optionally skip the method body on hits; **Caffeine, Redis, or another provider** actually stores values, manages TTL/eviction, memory, network, and failure modes.

This separation makes swapping engines easier, but **does not eliminate each provider's physical properties and consistency risks**. Caffeine is local per JVM; Redis is remote and shared; two managers do not form L1/L2; cache hits do not run authorization inside the method body; cache eviction is not automatically a durable after-commit operation. A reliable DATA_CACHING system must combine **properly scoped cache keys, TTL, invalidation, version guards, authoritative sources, stampede protection, and observability across hit/miss–latency–source load–freshness** to ensure Spring Cache truly improves performance while preserving correctness.
