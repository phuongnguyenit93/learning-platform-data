# Using @Cacheable to Cache Method Results

## 1. How many source reads can a single annotation eliminate?

In the **Spring Cache** chapter of the **DATA_CACHING** module, we need to reduce latency and data-source load while still controlling **correctness, freshness, and capacity**. Spring provides an abstraction for method-level caching; the `@Cacheable` annotation declares that **the result of an invocation can be reused for subsequent calls with the same cache key**.

Suppose an endpoint queries a product's summary:

~~~http
GET /products/42/summary
~~~

If every request executes SQL, 500 requests/second for a hot product can generate many duplicate queries. When caching the method result:

~~~java
@Cacheable(cacheNames = "productSummary", key = "#p0 + ':' + #p1")
public ProductSummary getSummary(String tenantId, long productId) {
    return productRepository.loadSummary(tenantId, productId);
}
~~~

the **first call** with key `t17:42` can run the repository and store `ProductSummary`; **subsequent calls** with the same key can retrieve the result from the cache without executing the method body.

~~~mermaid
sequenceDiagram
    participant C as HTTP Controller
    participant P as Spring Cache Proxy
    participant K as Cache Provider
    participant S as Product Service
    participant D as Database
    C->>P: getSummary(t17,42)
    P->>K: get(productSummary,t17:42)
    K-->>P: MISS
    P->>S: Invoke getSummary body
    S->>D: SELECT Product 42
    D-->>S: ProductSummary rev10
    S-->>P: DTO rev10
    P->>K: put(t17:42, DTO rev10)
    P-->>C: DTO rev10
    C->>P: getSummary(t17,42) again
    P->>K: get(productSummary,t17:42)
    K-->>P: HIT rev10
    P-->>C: DTO rev10, skip method body
~~~

**Core point:** `@Cacheable` does not mean every method call refreshes the cache. On the **HIT** path, Spring can **skip executing the method body**, so database calls, logging, or authorization placed *only inside the method body* may also be skipped on a hit.

### Learning outcomes

1. Configure `@EnableCaching`, `CacheManager`, and `@Cacheable` to cache read method results.
2. Accurately explain the `HIT`, `MISS`, `PUT` flow, returned values, and differences between the Spring Cache abstraction and Caffeine/Redis.
3. Design keys including tenant, ID, locale, or context when values depend on those dimensions; know how to use SpEL and `KeyGenerator`.
4. Choose `condition`, `unless`, `sync`, TTL, and capacity for the workload.
5. Identify proxy/self-invocation bugs, mutation issues, cache stampedes, stale fills, and transaction/invalidation problems.
6. Test via calls through real Spring beans; measure hit rate, DB QPS, API p95/p99, memory, and freshness.

## 2. What does @Cacheable actually do?

### 2.1. Spring Cache is an abstraction, not a cache server

**Spring Cache** provides annotations and the `Cache`/`CacheManager` APIs to organize how an application uses caching. It does not automatically choose Redis, install Caffeine, generate TTLs, or build a multi-tier system.

| Component | Role |
| --- | --- |
| `@EnableCaching` | Enables infrastructure to recognize cache annotations on beans per the active configuration mechanism |
| `@Cacheable` | Enables lookup by cache key; on HIT, may skip executing the method body |
| `CacheManager` | Looks up and manages `Cache` instances by name |
| `Cache` | Interface to read, write, and evict entries through a cache provider |
| `CaffeineCacheManager` | Local caching inside the **JVM heap** using Caffeine |
| `RedisCacheManager` | Shared caching via Redis, requiring network I/O and serializers |
| `KeyGenerator` | Determines the key if no explicit SpEL `key` is declared |
| `CacheResolver` | Determines which cache(s) to use for a call per configuration |

A call to `getSummary` is handled by a Spring proxy/interceptor. If a matching entry exists, the cached result is returned; otherwise, the method runs and its result may be put into the cache. Everything remains subject to `condition`, `unless`, null policy, and provider errors.

### 2.2. The cache key is part of the method contract

Suppose:

~~~java
getSummary("t17", 42L)
getSummary("t18", 42L)
~~~

These are **two distinct requests** if the tenant determines the content. If the key is only the product ID, users in `t18` could receive the DTO cached for `t17`. This is not just a hit-rate issue—it is a **data isolation and security** bug.

Calls may share a cache entry only when **for the same key, the result can be safely reused under the exact same business assumptions**.

### 2.3. Hit/miss does not prove the result is fresh

~~~text
Database Product42 revision 12
Cache Product42 revision 11, TTL 30 seconds remaining
GET cache -> HIT
~~~

A HIT only tells you the key currently has a value at the provider. Spring Cache **does not check revisions against the DB**, does not know a writer just committed, and does not invalidate dependent lists. TTLs, explicit invalidation, transaction boundaries, and version guards must be designed separately.

### 2.4. A cache hit does not eliminate all work

Even on a HIT:

- Spring still resolves the key and cache.
- Redis-backed caches require a network GET and deserialization; Caffeine-backed caches usually access local RAM.
- Authentication/authorization may still need to run in an outer layer.
- The DTO still needs mapping/serialization into an HTTP response.
- Code in controllers/filters/interceptors outside the cached method body still runs.

Therefore, measure latency **across the entire endpoint** along with Redis/DB QPS, rather than seeing the repository skipped and assuming the API is fast.

## 3. Spring Boot + Caffeine example: from zero cache to @Cacheable

We use **Caffeine** for illustration because it runs in a single JVM without needing Redis. You need compatible Spring caching and Caffeine dependencies for the project, typically the Spring Boot cache starter and Caffeine library. Examples below assume Java configuration and appropriate imports.

### 3.1. Enable caching and create a CacheManager

~~~java
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import com.github.benmanes.caffeine.cache.Caffeine;

@Configuration
@EnableCaching
public class ProductCacheConfig {
    @Bean
    public CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummary");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats());

        return manager;
    }
}
~~~

Explanation:

- `@EnableCaching` enables caching processing for Spring beans within the configuration scope.
- `productSummary` is a **logical cache name**, not a database table name.
- `maximumSize(20_000)` limits **entry count**, not 20,000 bytes or 20,000 MiB.
- `expireAfterWrite(2 minutes)` sets Caffeine entry lifetime from write/update time.
- `recordStats()` enables capturing hit/miss/load/eviction metrics in Caffeine if metric bindings/monitoring are configured.

If the service runs across **three JVMs**, each JVM has its own `CaffeineCacheManager` and its own set of entries. This annotation **does not synchronize Caffeine across processes**.

### 3.2. Create the DTO and read service

~~~java
public record ProductSummary(
    long id,
    String name,
    String currency,
    long priceMinorUnits,
    long revision
) {}
~~~

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1 + ':' + #p2",
        unless = "#result == null"
    )
    public ProductSummary getSummary(
            String trustedTenantId, long productId, String currency) {

        // Runs only when no matching entry exists or caching is bypassed.
        return repository.findSummary(
            trustedTenantId, productId, currency);
    }
}
~~~

`ProductRepository` is an application interface:

~~~java
public interface ProductRepository {
    ProductSummary findSummary(
        String trustedTenantId, long productId, String currency);
}
~~~

A call:

~~~java
productQueryService.getSummary("t17", 42L, "VND");
~~~

uses the logical key `t17:42:VND`. On the MISS path, the method runs; Spring caches non-null results. On the HIT path, the repository does not need to run again **provided the entry has not expired and was not evicted/invalidated**.

Points to note:

- `trustedTenantId` must come from an **authenticated security context**, never accepting arbitrary client-supplied tenants.
- Currency/locale must be included in the key when the returned value varies with them.
- DTOs should be **immutable**; avoid mutating values held by Caffeine.
- If data changes before TTL expires, invalidation after DB updates is still needed.
- Currencies, amounts, access rights, and displayed prices must follow trusted business models; never treat the cache as the authoritative source.

### 3.3. Calling through a proxied Spring bean

~~~java
@RestController
@RequestMapping("/products")
public class ProductController {
    private final ProductQueryService productQueryService;

    public ProductController(ProductQueryService productQueryService) {
        this.productQueryService = productQueryService;
    }

    @GetMapping("/{id}/summary")
    public ProductSummary get(
            @PathVariable long id, Authentication authentication) {

        String tenantId = trustedTenantOf(authentication);
        return productQueryService.getSummary(tenantId, id, "VND");
    }

    private String trustedTenantOf(Authentication authentication) {
        // Map from verified principal/claims:
        throw new UnsupportedOperationException(
            "Implement using your application's security context");
    }
}
~~~

This is an **educational code skeleton**, not a deploy-ready endpoint: it requires imports, authorization checks, and implementing `trustedTenantOf` against your real security model. The key point is that the controller calls the **Spring-managed bean** `ProductQueryService`, allowing the proxy/interceptor to apply `@Cacheable`.

### 3.4. Verifying by source query count

A simple verification test should observe:

~~~text
Call 1: getSummary(t17,42,VND) -> MISS -> repository called 1 time
Call 2: getSummary(t17,42,VND) -> HIT  -> repository still 1 time
Call 3: getSummary(t17,43,VND) -> MISS -> repository total 2 times
Call 4: getSummary(t18,42,VND) -> MISS -> repository total 3 times
Call 5: getSummary(t17,42,USD) -> MISS -> repository total 4 times
~~~

This is an **expectation under conditions where TTL has not expired, no eviction occurs, and only one thread runs**, not a production invocation-count guarantee. Because caching is best-effort, entries can expire, be capacity-evicted, or hit provider errors between calls.

## 4. Cache keys: default and SpEL

### 4.1. If no key is declared, what does Spring generate?

With Spring Cache's default `SimpleKeyGenerator`:

| Method parameter count | Typically generated key |
| --- | --- |
| No parameters | `SimpleKey.EMPTY` |
| One parameter | That parameter value itself |
| Multiple parameters | A `SimpleKey` holding the parameters in order |

For example:

~~~java
@Cacheable("productSummary")
public ProductSummary find(long productId) { ... }
~~~

The default key is usually `productId`. If the cache name `productSummary` is shared by **two methods** taking the same key type while returning different projections, business collisions can happen. `cacheName` + key must reflect the value's scope; never assume each method gets a separate namespace.

Note that parameter objects must have stable `equals/hashCode` suited to local caching. With Redis, serializers/key conversion add constraints: do not assume arbitrary POJOs or composite keys convert cleanly into strings across applications.

### 4.2. Writing keys with SpEL

Spring Cache supports Spring Expression Language:

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1"
)
public ProductSummary find(String tenantId, long productId) { ... }
~~~

- `#p0` / `#a0` is the first parameter, `#p1` / `#a1` is the second parameter.
- `#root.args[0]` also accesses parameters.
- `#root.methodName`, `#root.targetClass` can be used when keying by method context.
- `#tenantId` references **by parameter name** when parameter-name metadata is present in bytecode/compiler config (e.g., `-parameters`); `#p0` is less dependent on name metadata.
- `#result` is only available in phases where expressions may access the return value, such as `unless`; never use it to compute a key **before** the method runs.

### 4.3. Keys must include dimensions that alter the value

A projection may depend on:

~~~text
tenantId + productId + locale + currency + permission-scope + schemaVersion
~~~

Not every key needs all of them. The rule is **include every dimension that actually changes the output**:

- Same ID, different tenant: separate keys to prevent data leaks.
- Same product, different locale: separate when content is localized.
- Currency/pricing varying by channel: separate or cache a projection without personalized pricing.
- Content depending on roles/permissions: scope safely rather than simply caching by product ID.
- Changing DTO schema: namespace/version to avoid reading incompatible payloads.

Conversely, adding `requestId`, `traceId`, or current timestamp to the key when output does not depend on them produces nearly a unique key per request and **destroys hit rate**.

### 4.4. Choosing a key generator when SpEL gets too complex

You can use a named `KeyGenerator`:

~~~java
@Bean("productKeyGenerator")
KeyGenerator productKeyGenerator() {
    return (target, method, params) -> {
        String tenant = (String) params[0];
        long productId = (Long) params[1];
        String currency = (String) params[2];

        return "product:v2:tenant=" + tenant
            + ":id=" + productId
            + ":currency=" + currency;
    };
}
~~~

~~~java
@Cacheable(
    cacheNames = "productSummary",
    keyGenerator = "productKeyGenerator"
)
public ProductSummary getSummary(
    String tenantId, long productId, String currency) { ... }
~~~

This example assumes the exact parameter order and types above. In practice, avoid unchecked casts and validate key components; standardize on a single **key contract** tested uniformly across read/evict/write paths. `key` and `keyGenerator` are **mutually exclusive alternatives**; do not specify both on the same annotation.

## 5. Most important @Cacheable attributes

| Attribute | Effect | What to verify |
| --- | --- | --- |
| `cacheNames` / `value` | One or more logical cache names | Differs from physical cache provider/namespace |
| `key` | SpEL expression producing the cache key | Scope, collisions, null, serializer |
| `keyGenerator` | Bean generating the key instead of `key` | Must be deterministic; test read/evict |
| `condition` | Decides **before calling the method** whether caching applies | Cannot depend on `#result` |
| `unless` | Decides **after the method returns** whether to skip caching the result | Can inspect `#result`; unsupported with `sync=true` |
| `cacheManager` | Specifies the `CacheManager` bean | Must have expected cache name and semantics |
| `cacheResolver` | Dynamically selects caches per call | Do not configure conflictingly with `cacheManager` |
| `sync` | Asks provider to coordinate concurrent misses on the same key | Does not automatically become a distributed lock |

### 5.1. `condition` is checked before the method

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    condition = "#p1 > 0"
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

If `productId <= 0`, Spring skips caching for this call under this condition; the method can still execute (and must perform necessary business validation). `condition` **does not turn invalid input into HTTP 400** and does not replace parameter validation.

### 5.2. `unless` decides whether to keep the result

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

If the repository returns null, `unless` prevents that value from being stored in the cache. Consequently, repeated requests for a non-existent ID will keep hitting the DB; if negative caching is desired, use an explicit marker and a conditional short TTL.

`unless` can prevent caching oversized or unsuitable responses, though **SpEL still evaluates an object that was just constructed**. Do not use `unless` to mask authorization failures or retain shared mutable objects in the cache.

### 5.3. `condition` and `unless` are not the same

~~~text
condition == false
    -> do not use cache for this call
    -> method runs normally

condition == true, cache MISS, method returns value
    -> unless == true: do not write result to cache
    -> unless == false: write result per provider
~~~

If the cache already has a HIT and `condition` allows it, Spring can return the HIT **without executing the method**, so `unless` never gets a chance to evaluate a fresh result. That is why dynamic data checks like "revision is the latest" cannot be guaranteed solely via `unless` while stale entries remain HITs.

### 5.4. Choosing the right CacheManager

In an application with multiple cache managers:

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1"
)
public ProductSummary getSummary(
    String tenantId, long productId) { ... }
~~~

Bean names are illustrative. If the default bean is not the intended provider, you may accidentally cache into local Caffeine instead of shared Redis or vice versa, violating expectations on TTL, latency, memory, and invalidation. Inspect the actual `CacheManager` and physical keys instead of inferring from the annotation alone.

## 6. Proxy and self-invocation traps: why is the annotation present yet the method still runs?

By default, Spring Cache typically works through **proxy-based interception**. Only calls passing through the appropriate proxy trigger caching logic.

### 6.1. Calling from another bean: usually the right path

~~~java
@Service
public class ProductFacade {
    private final ProductQueryService queryService;

    public ProductFacade(ProductQueryService queryService) {
        this.queryService = queryService;
    }

    public ProductSummary load(String tenant, long id) {
        return queryService.getSummary(tenant, id, "VND");
    }
}
~~~

If `ProductQueryService` is a Spring-managed bean and caching is enabled, `ProductFacade` calling through the injected proxy reference applies `@Cacheable`.

### 6.2. Internal call within the same object: can bypass the cache

~~~java
@Service
public class ProductQueryService {
    public ProductSummary getFromFacade(String tenant, long id) {
        return getSummary(tenant, id, "VND"); // self-invocation
    }

    @Cacheable(cacheNames = "productSummary")
    public ProductSummary getSummary(
            String tenant, long id, String currency) {
        return repository.findSummary(tenant, id, currency);
    }
}
~~~

In typical proxy mode, `this.getSummary(...)` does not go through the Spring cache proxy; the method body can execute on every call despite the annotation.

**Simple fix:** move the cached method into a separate Spring bean and invoke it via dependency injection. Never instantiate objects with `new ProductQueryService(...)` and expect proxy interception. Use AspectJ weaving or special proxy-invocation workarounds only when the team fully understands their costs and constraints, not as a default.

### 6.3. Visibility, final methods, and initialization

- Prefer caching on **public methods** of beans; non-public/private methods have restrictions depending on proxy/weaving mode.
- `final` classes/methods may be incompatible with class-based proxies depending on proxy type; do not assume every method is interceptable.
- Calls inside constructors or bean initialization phases **should not be expected** to have active cache proxies.
- Calls on objects created via `new`, unproxied test mocks, or self-invocation can bypass interception.
- When using interface/JDK proxies vs. class-based proxies, verify annotations are placed where the active framework configuration/version recognizes them.

**Cache tests must invoke beans through the Spring context**, rather than unit-testing the raw method body and concluding `@Cacheable` is broken.

## 7. TTL and capacity: @Cacheable does not define entry lifetimes itself

`@Cacheable` specifies how Spring looks up and stores method results, but **has no standard universal TTL parameter** such as `@Cacheable(ttl=120)`. **Expiration and capacity depend on the `CacheManager`/cache provider**.

### 7.1. Caffeine: caching in the JVM heap

~~~java
CaffeineCacheManager manager =
    new CaffeineCacheManager("productSummary");

manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(90))
    .recordStats());
~~~

- `expireAfterWrite(90 seconds)`: entries expire relative to write/update time, **not DB commit time**.
- `maximumSize` bounds entry count, **not heap byte size**.
- `maximumWeight` paired with a `weigher` fits cases where value sizes vary widely; it is an alternative to `maximumSize`.
- `expireAfterAccess` removes unread keys, yet hot keys hit continuously can live indefinitely; unsuitable as the sole freshness bound.
- `recordStats()` tracks hit/miss/load/eviction, though it does not measure retained heap directly.

A JVM holding large object graphs in cache can increase long-lived heap, allocation churn, and GC pressure. Choose capacity based on hit-rate gain, API p95/p99, GC behavior, and memory headroom.

### 7.2. Redis: shared caching over the network

An outline configuration with Spring Data Redis:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(90))
        .disableCachingNullValues();

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .cacheDefaults(config)
        .build();
~~~

This snippet omits imports, serializers, key prefixes, and connection setup. `redisConnectionFactory` is an application-configured bean; exact APIs may vary by Spring Data Redis version. Production requires verifying typed serializers, compatibility, and key namespaces.

- TTL expires entries in Redis and yields MISS once invalid.
- `maxmemory-policy` can **evict keys before TTL** under memory pressure.
- `noeviction` or lack of eviction candidates can cause `SET` to fail with OOM errors.
- Redis GET incurs network RTT, client connection wait, payload/codec overhead, and server work.
- Shared Redis across JVMs still does not know when a DB transaction just committed.

### 7.3. TTL, eviction, and invalidation differ

| Mechanism | Cause | Consequence |
| --- | --- | --- |
| TTL expiration | Lifetime reached | Entry becomes MISS |
| Capacity eviction | Cache exceeded size/weight/RAM budget | Entry may be removed before TTL |
| Business invalidation | Source data changed | Delete/version dependent keys |
| Refresh | Application intentionally reloads | Can update value and reset TTL |

If a product is edited at second 10 while cache TTL is 90 seconds, `@Cacheable` does not know the cached copy is outdated. For data needing strong read-after-write, use authoritative read/version paths when needed; never raise TTL to cut DB QPS at the expense of violating the freshness contract.

## 8. `sync=true` and cache stampedes: many requests missing simultaneously

### 8.1. Without `sync`: a hot key can be loaded many times

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant DB as Database
    A->>C: get(product:42)
    B->>C: get(product:42)
    C-->>A: MISS
    C-->>B: MISS
    A->>DB: load rev10
    B->>DB: load rev10
    DB-->>A: ProductSummary
    DB-->>B: ProductSummary
    A->>C: put(rev10)
    B->>C: put(rev10)
~~~

Two concurrent calls see a MISS before either finishes the method. Both query the source. With hundreds of concurrent requests, this is a **cache stampede**, spiking DB QPS, allocations, and API p99 even if hourly hit rate looks high.

### 8.2. Requesting synchronized loading with `sync=true`

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    sync = true
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

`sync=true` asks a supporting provider to coordinate value computation when multiple threads miss the same key concurrently. With local Caffeine, it helps avoid duplicate loaders **within a single JVM**.

**Important limitations:**

- Do not claim `sync=true` creates a **cluster-wide distributed lock** on Redis or across multiple JVMs. Synchronization scope depends on the provider/adapter and must be tested.
- `sync=true` requires a single cache, cannot be combined with `unless`, and has restrictions with other cache operations per Spring Cache rules.
- A slow loader forces waiting callers to block; enforce deadlines, timeouts, and source load limits.
- Loader exceptions need proper error paths; never treat failures as cached results.
- Interleaved invalidations between load and put can still cause **stale fills**; `sync` does not replace a revision guard.
- 1,000 different keys missing together still spawn 1,000 loaders; cap overall concurrency/rate.

### 8.3. TTL jitter, early refresh, and single-flight solve different risks

| Technique | Useful when | Does not solve by itself |
| --- | --- | --- |
| TTL jitter | Many keys expire simultaneously | Stampede on a single hot key |
| Local single-flight | Many threads in one JVM miss one key | Multiple JVMs missing concurrently |
| Distributed coordination | Multiple JVMs loading one key | Correctness if a stale leader puts old data |
| Early refresh | Want to avoid cold misses on hot keys | Background load without concurrency budgets |
| Bounded fallback | Redis/source experiences bursts | Freshness if stale values are returned indiscriminately |

Never use `sync=true` to mask overly broad keys, overly short TTLs, or bulk preloads. It is a load-coordination tool, not a complete consistency strategy.

## 9. When data changes: @Cacheable does not delete stale results automatically

### 9.1. Cache hits after writer commit can still be stale

~~~text
T0: getSummary(t17,42,VND) -> cache Product rev10
T1: writer renames product, DB COMMIT Product rev11
T2: getSummary(t17,42,VND) -> HIT rev10 if not invalidated
~~~

`@Cacheable` only inspects cache keys. It **does not watch SQL UPDATEs**, does not know which writer committed, and does not know which list/search entries depend on a product. When method results change, the application must **evict, update, or version** affected keys.

### 9.2. `@CacheEvict` to remove an entry by exact key

~~~java
@CacheEvict(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public void evictSummary(
        String tenantId, long productId, String currency) {
    // Illustrates cache operation; contains no DB update code.
}
~~~

`@CacheEvict` tells the cache to remove an entry. By default `beforeInvocation=false`, so eviction happens after the method completes normally per the interceptor. However, **"after method returns" does not guarantee "after DB transaction committed"**: check transaction advice/cache advice ordering and actual execution paths.

`allEntries=true` clears the entire cache; this easily causes a MISS burst and DB overload. Never use it to handle single-product changes when exact keys/dependency groups can be targeted.

### 9.3. Choosing after-commit timing

One illustrative pattern is publishing an internal event inside the DB transaction and handling it once the transaction commits:

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    // Constructor and imports omitted.
    @Transactional
    public void rename(String tenant, long id, String name) {
        ProductChanged change =
            repository.renameAndReturnChange(tenant, id, name);
        events.publishEvent(change);
    }
}
~~~

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    // Constructor and imports omitted.
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onChange(ProductChanged event) {
        Cache cache = cacheManager.getCache("productSummary");
        if (cache == null) {
            throw new IllegalStateException("Cache not configured");
        }
        for (String currency : event.affectedCurrencies()) {
            String key = event.tenantId() + ":"
                + event.productId() + ":" + currency;
            cache.evict(key);
        }
    }
}
~~~

**Limitations to emphasize:**

- `ProductChanged` is an application-defined event carrying enough tenant/ID info and affected keys or dependency dimensions (locale/currency/category if any).
- `AFTER_COMMIT` callbacks run in the transaction phase of the current JVM and are **not durable across process crashes** between commit and evict.
- If Redis is L2 and Caffeine is L1 per JVM, deleting from Redis **does not delete** from Caffeine in other JVMs.
- When events must not be lost, consider a **transactional outbox** storing events in the same DB transaction, relayed to a durable stream/broker with idempotent, retrying consumers.
- For strong read-after-write, async invalidation still has a stale window; cache bypass or read-path version checks may be required.

### 9.4. `@CachePut` is not the same as `@Cacheable`

~~~java
@CachePut(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public ProductSummary refreshSummary(
        String tenant, long id, String currency) {
    return repository.loadSummary(tenant, id, currency);
}
~~~

`@CachePut` **always executes the method** and puts the result per configuration, whereas `@Cacheable` can **skip the method on HIT**. Do not arbitrarily combine `@Cacheable` and `@CachePut` on the same method: conditions and execution timing can conflict. The put value must also be fresh relative to the current revision.

## 10. Stale-fill: successful eviction can still be overwritten by a slow loader

### 10.1. A classic race

~~~mermaid
sequenceDiagram
    participant R as Reader A
    participant DB as Database
    participant W as Writer B
    participant C as Cache
    R->>C: GET Product 42
    C-->>R: MISS
    R->>DB: SELECT rev10
    Note over R: Paused before PUT
    W->>DB: UPDATE COMMIT rev11
    W->>C: EVICT key
    R->>C: PUT rev10
    Note over C: Cache holds old version again
~~~

Even when eviction runs **after commit**, a reader that loaded rev10 earlier can put rev10 after the eviction. By default, `@Cacheable` **does not check revisions** before populating.

### 10.2. Ways to prevent stale-fill

| Mechanism | Effect | Conditions/limitations |
| --- | --- | --- |
| Versioned key | Puts rev10 in a different namespace from rev11 | Reader knows new revision from a trusted source |
| Atomic guarded put | Only puts if pre-load generation still matches | Check + put must be atomic at shared cache |
| Revision check | Rejects `loadedRevision < requiredRevision` | Watermark must be fresh and never reset/rolled back |
| L1 coherence gate | Bypasses L1 when subscriber suspects missed invalidation | Reconnect must replay/reconcile/clear |
| Short TTL | Shrinks stale window in some cases | Does not block late puts right after eviction |

If Redis Cluster runs a script for generation + put, participating keys generally must share the same hash slot. With local Caffeine locks, protection does not span Redis or other JVMs.

### 10.3. DB replica lag is a second race

Suppose generation increments after rev11 commits, yet a loader reads a lagging DB replica still at rev10. Guarding only on "loader started at new generation" will not detect the stale value. Compare revisions from a sufficiently authoritative source, e.g., `loadedRevision >= requiredRevision`, or read with appropriate consistency guarantees.

**Blocking a bad cache put does not prove the response was correct.** If the loader fetched rev10 and the put is rejected, the API might still return rev10 to the user. Policy must define when to retry/read the authoritative source vs. when returning stale is permitted under the freshness contract.

## 11. Null, Optional, exceptions, and mutable data

### 11.1. Null results and negative caching

If the repository returns null when no product exists, you can choose **not to store null**:

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductSummary find(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

With `unless="#result == null"`, null results are not put under normal cache evaluation. You must also inspect **provider null support** and how Spring handles wrappers like `Optional` if used.

Repeatedly requesting a non-existent ID can create heavy DB load. **Negative caching** storing a `NOT_FOUND` marker with a short TTL is another option, provided it is scoped by tenant/permissions, invalidated when records are created, and **never caches timeout/500 errors as `NOT_FOUND`**.

### 11.2. Methods throwing exceptions are not cached as successes

A method invoked on MISS that throws an exception normally **has no successful result to put**. Failures occur at different stages:

~~~text
Cache HIT                         -> returns valid result
Cache MISS                        -> calls method/repository
Cache GET ERROR                   -> provider error (Redis timeout...)
Method/repository ERROR           -> source error, not a MISS
Cache PUT ERROR after source OK   -> cache population failed
~~~

In Redis-backed caches, a `GET` can timeout, or a `SET` can OOM when `maxmemory` prevents sufficient eviction. When caching is purely a read optimization, the app can design a **bounded fallback** to return the valid source value if cache put fails. But if Redis is a mandatory business dependency (locks, idempotency), never swallow errors and report success.

Spring Cache has `CacheErrorHandler` and configurable error handling; do not assume all cache exceptions are silently ignored. Distinguish **MISS** from **ERROR**, and enforce request deadlines, retry budgets, circuit breakers, and source load limiters before allowing DB fallback.

### 11.3. Mutable objects can corrupt a local cache

~~~java
List<Product> products =
    productService.loadProducts("t17");

// If the object in Caffeine is still shared by reference:
products.clear();
~~~

If `loadProducts` returns a mutable `ArrayList` cached in Caffeine, a caller mutating that list corrupts data for subsequent requests. Use immutable DTOs, `List.copyOf` where appropriate, defensive copies, and avoid caching session-bound ORM entities.

Redis serialization has different semantics from local object references: mutating a caller's object does not mutate Redis unless explicitly written back. Still, you must control format, schema, memory footprint, and freshness.

### 11.4. Every cache hit must preserve access rights

Consider an unsafe method:

~~~java
@Cacheable(cacheNames = "productPrice", key = "#productId")
public PriceView personalizedPrice(
        long productId, CurrentUser user) {
    return pricingService.quote(productId, user);
}
~~~

If price varies by tenant, user, currency, or entitlement, keying only by `productId` **shares the wrong result**. Either cache non-personalized base data and apply policies separately when building the response, or key properly by all business dimensions with suitable capacity/TTL.

Because a HIT can skip the method body, **authorization checks placed only inside the cached method** can be bypassed. Enforce authorization in a layer before the proxy or design keys/logic so unauthorized requests can never receive another user's entry. **Never drop security dimensions to raise hit rate.**

## 12. Redis, Caffeine, and multiple CacheManagers: knowing which tier holds results

### 12.1. Spring Cache does not automatically build multi-level caches

~~~text
Controller
  -> ProductQueryService @Cacheable
       -> CacheManager
            -> Caffeine Cache    or    Redis Cache
~~~

Merely declaring both `CaffeineCacheManager` and `RedisCacheManager` does not make `@Cacheable` execute:

~~~text
Caffeine L1 -> Redis L2 -> Database
~~~

`CompositeCacheManager` mainly searches caches across managers in order; **it does not build L1→L2 read-through, per-tier population, or fan-out invalidation**.

For a real near-cache, use a cache gateway/adapter or library with explicit behavior:

~~~text
readProduct(key):
    if L1 trusted and L1 HIT: return L1 value
    if L2 HIT and version valid: populate L1, return L2 value
    result = load DB/source within budget
    guardedPut L2 and L1
    return according to freshness contract
~~~

This is **pseudo-code**. Population is only safe with versioning/revisions and proper event wiring; never automatically assume an L2 HIT equals the freshest source state.

### 12.2. Caffeine L1 and Redis L2 have different scopes

| Characteristic | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| Storage | Heap of a single JVM | Out-of-process Redis over network |
| Read path | Local memory lookup | Client/network/Redis command/codec |
| Capacity | `maximumSize/maximumWeight`, JVM heap | `maxmemory`, Redis memory and policy |
| Replication | Each JVM holds a separate cache | Multiple JVMs read the same key |
| Invalidation | Evicting in one JVM does not clear others | Redis `DEL` affects the shared key in Redis |
| Freshness | Can miss events across JVMs | Can be stale from DB→Redis lag, replica lag, stale-fill |
| On failure | JVM restart loses local data | Redis outage/failover, connection timeout, DB fallback |

Redis Pub/Sub delivers invalidations quickly to online subscribers, yet **does not replay** messages missed while offline. When each JVM has L1, you need clear/replay/revision/coherence-gate strategies before trusting cached entries after reconnect.

### 12.3. Typed serializers and cache namespaces

A `RedisCacheManager` can configure TTL and serializer for a cache DTO:

~~~java
RedisSerializer<ProductSummary> serializer =
    new Jackson2JsonRedisSerializer<>(ProductSummary.class);

RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .computePrefixWith(name -> "shop:v2:" + name + "::")
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(serializer));

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .withInitialCacheConfigurations(
            Map.of("productSummary", config))
        .disableCreateOnMissingCache()
        .build();
~~~

**Example limitations:** omits imports and connection config; serializer/constructor APIs vary across Spring Data Redis versions. This typed serializer targets `ProductSummary` and should not be applied blindly to caches holding other DTOs. Production must verify key serializer config, DTO compatibility, schema evolution, null handling, credentials/TLS, and timeouts.

Spring Cache SpEL produces the **logical key**; `RedisCacheManager` may prepend prefixes/cache names and serialize the key to its physical form. If an invalidation path uses `StringRedisTemplate` directly, compute the **exact physical key** or call `Cache.evict(logicalKey)` on the same manager to avoid missing the key.

### 12.4. Trading Redis RTT for L1 costs coherence

An L1 HIT saves a Redis round trip but stores duplicate copies in JVM heaps. Across 20 JVMs, 100 MiB of hot data per JVM takes roughly 2 GiB of local RAM plus overhead. When writer A evicts Redis L2, JVM B may still HIT a stale rev in Caffeine.

Adopt L1 based on **measured hit benefits vs. heap/GC/invalidation costs**. For data with strict freshness rules, checking versions or omitting L1 can beat keeping a high hit rate that serves wrong results.

### 12.5. Large cached payloads carry costs too

Do not cache wide ORM objects or huge JSON payloads just because Redis has RAM. Track:

- Key/value size distributions and Redis `MEMORY USAGE` for representative samples.
- Caffeine retained heap, allocations, and GC pauses when scaling JVMs.
- Redis network bytes, GET/MGET latency, connection wait, and serializer CPU.
- Cache hit rate **by cache name/tier**, DB QPS, and API p95/p99.

On list endpoints, calling `@Cacheable` N times can cause Redis N+1; annotations do not automatically batch them into `MGET`. A batch cache gateway or aggregated projection can cut RTTs while preserving key semantics and proper invalidation.

## 13. Observing @Cacheable: accurately measuring hits, misses, and source cost

### 13.1. You cannot look only at repository call counts

If a cached method calls the DB only once in a test, that proves the hit path works under test conditions. Production operations need to know:

- How many requests HIT/MISS by **cache name** and tier (L1/L2).
- How much DB QPS, query latency, and allocation a cache MISS costs.
- How long Redis GET/PUT takes in **client-observed latency**, including network and connection wait.
- Caffeine size, evictions, post-GC heap, and allocation rate as capacity changes.
- How many values are invalidated by writer commits, and how many events arrive late/are lost.
- API p50/p95/p99, errors/timeouts, and stale reads breaching freshness SLOs.

A high cache HIT rate does not prove correctness: if every request keeps receiving rev10 instead of rev11 after an update, the cache may show 100% HITs while completely failing requirements.

### 13.2. Use cache metrics, while understanding metric scope

Caffeine offers `recordStats()` for hit/miss/load/eviction counts. Spring Boot can bind Micrometer cache metrics depending on the cache manager, version, and bindings.

Redis provides `INFO stats` with `keyspace_hits` and `keyspace_misses`; these are **Redis-instance-level counters**, not necessarily `@Cacheable(productSummary)` HIT/MISS counts when Redis serves multiple apps. Instrument at the cache adapter or cache interceptor to collect metrics **by cache name and outcome**.

| Metric group | Examples | Explanation |
| --- | --- | --- |
| API | HTTP request p50/p95/p99, timeouts | User-facing end-to-end request view |
| Cache | `cache_requests_total{cache,outcome}` | Distinguishes hit/miss/error and cache name |
| L1 | Caffeine `estimatedSize`, hit/miss, eviction | Evaluates local RAM effectiveness |
| L2 | Redis client GET/SET latency, error rate | Captures RTT/pool/codec from the app side |
| DB | Source load count, query p99, pool wait | Shows whether caching truly cuts source load |
| Consistency | Cache invalidation lag, revision mismatch | Detects stale HITs |
| Concurrency | In-flight loaders, duplicate loads | Detects stampedes and queuing |
| Memory | Redis `used_memory`, JVM live heap/GC | Checks whether capacity fits the budget |

Never put raw cache keys, `productId`, `userId`, or `eventId` into metric labels: cardinality can grow unboundedly. Use bounded tracing/logs without PII/secrets when investigating specific keys.

### 13.3. Measure latency outside the method body

When a `@Cacheable` method HITs, its body does not run. Hence a timer placed **inside the method** mostly sees MISSes/source loads, failing to reflect hit latency.

~~~java
@Cacheable(cacheNames = "productSummary")
public ProductSummary getSummary(long id) {
    return timer.record(() -> repository.loadSummary(id));
}
~~~

In the snippet above, the timer primarily measures `repository.loadSummary` **when the method body executes**, not actual cache lookup latency. Instrument at the **proxy caller**, in an interceptor/cache adapter, or measure end-to-end HTTP. For Redis, add client metrics separating connection wait, network RTT, codec, and server execution.

### 13.4. Do not sum percentiles wrongly

Suppose Redis GET p99 is 8 ms and DB query p99 is 150 ms. **Endpoint p99 does not automatically equal 158 ms.** Different requests take different paths; the tail depends on miss ratio, correlation, queuing, and retries.

Measure histograms for the **overall API**, break down by route/hit path, and sample tail traces to identify what genuinely lengthens the critical path. Across multiple JVMs, never average per-instance p99s into a cluster p99; combine raw samples or compatible histogram buckets.

### 13.5. SLOs must include freshness

Illustrative contract example:

~~~text
Latency: 99% of GET /products/{id}/summary
    succeed <= 150 ms over a 30-day window.

Freshness: displayed data lags no more than 30 seconds
    behind committed source changes per product policy.

Safety: never return wrong-tenant/unauthorized data under any circumstance.
~~~

This is an **example**, not a default SLO. For checkout prices or revoked permissions, correctness requirements can be far stricter. Never lower p99 by keeping stale data too long or dropping revision checks on sensitive data.

## 14. Testing @Cacheable through the Spring proxy rather than testing the method directly

### 14.1. Distinguishing unit tests and integration tests

If you write:

~~~java
ProductQueryService service =
    new ProductQueryService(fakeRepository);

service.getSummary("t17", 42L, "VND");
service.getSummary("t17", 42L, "VND");
~~~

that calls a **manually instantiated object**, with no Spring cache proxy. Seeing the repository invoked twice **does not prove** the annotation is broken.

To verify caching, use a Spring context containing `@EnableCaching` and a real `CacheManager`, or test through the proxied bean. The repository can be a counting fake bean so tests do not depend on an external database.

### 14.2. Integration test pattern with a counter

The Java snippet below illustrates the idea using `@SpringBootTest`, a fake repository, and the `ProductQueryService` bean inside a Spring context. Imports/config/test beans should be completed per project:

~~~java
@SpringBootTest
class ProductCacheIntegrationTest {

    @Autowired ProductQueryService query;
    @Autowired CacheManager cacheManager;
    @Autowired CountingProductRepository repository;

    @BeforeEach
    void reset() {
        Cache cache = cacheManager.getCache("productSummary");
        if (cache == null) throw new AssertionError("Missing cache");
        cache.clear();
        repository.resetReads();
    }

    @Test
    void repeatedSameArgumentsUseCachedResult() {
        ProductSummary first =
            query.getSummary("t17", 42L, "VND");
        ProductSummary second =
            query.getSummary("t17", 42L, "VND");

        assertEquals(first, second);
        assertEquals(1, repository.readCount());
    }

    @Test
    void differentTenantMustNotShareCacheEntry() {
        query.getSummary("t17", 42L, "VND");
        query.getSummary("t18", 42L, "VND");
        assertEquals(2, repository.readCount());
    }
}
~~~

`CountingProductRepository` is a test-defined fake implementing your repository interface and Spring test setup. Never use a plain mock/instance outside the Spring container as proof that proxying works. For parallel test runs, ensure per-test cache isolation, separate namespaces, or disable parallel execution to avoid cross-test interference.

### 14.3. Mandatory test matrix

| Scenario | Test setup | Expectation |
| --- | --- | --- |
| Same key twice | Call proxied bean twice within TTL | Method body/source runs once |
| Different IDs | Call `42` and `43` | Two independent entries |
| Different tenants | Same ID, different tenants | No value sharing; permissions still checked |
| Different currency/locale | Output differs by context | Different keys or independent cached projections |
| Self-invocation | Call cached method via `this` | Test demonstrates proxy mode can bypass |
| Cache miss after TTL | Use clock/reasonable test TTL | Source invoked again, fresh data loaded |
| Capacity eviction | Working set exceeds `maximumSize` | Appropriate misses/evictions; cache not treated as DB |
| `condition=false` | Pass non-matching args | Caching skipped for the call |
| `unless=true` | Repository returns null or skippable value | Corresponding result not put |
| Two threads missing together | Barrier makes same key accessed concurrently | Measure duplicate loads, test `sync=true` |
| Multiple JVMs missing together | Run Redis L2 and multiple instances | Do not assume `sync=true` is a distributed lock |
| Redis GET timeout | Fault-inject Redis in staging | Error/fallback per policy, not counted as MISS |
| Redis SET OOM | Test Redis `noeviction`/memory pressure | Do not report fake population success |
| DB COMMIT + invalidation | Writer bumps revision, evicts right key | Reader sees right version per freshness contract |
| DB rollback | Writer rolls back | Uncommitted data never published |
| Stale-fill | Reader loads rev10, writer commits rev11 and evicts, reader puts | Guard blocks stale snapshot |
| JVM restart | Caffeine L1 empty after restart | App recovers safely via L2/DB |
| L1 misses event | Disconnect subscriber on one JVM | Bypass/replay/clear per policy |
| Oversized payload | Very wide projection | Memory/codec budget enforced |

### 14.4. Forcing stale-fill with latches instead of arbitrary sleeps

A race test must control execution order:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

// Inside fake loader or test service:
long generation =
    cacheCoordinator.currentGeneration("t17", 42L);
ProductSummary old =
    repository.loadFromPrimary("t17", 42L);

loadedOld.countDown();
if (!allowPut.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}
boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "t17", 42L, generation, old);
~~~

The coordinator thread waits on `loadedOld`, lets the writer **actually COMMIT rev11**, verifies generation/invalidation occurred, and then triggers `allowPut.countDown()`. Assert `accepted == false` and ensure the next request never populates rev10 into the cache.

`cacheCoordinator` is a custom-defined adapter; this is a **test skeleton**, not a built-in Spring Cache method. Note that `@SpringBootTest` methods annotated with `@Transactional` typically roll back at test end, meaning `@TransactionalEventListener(AFTER_COMMIT)` will not fire. Use `TransactionTemplate` or explicit transaction/commit management when testing after-commit events.

### 14.5. Measuring before/after under realistic load

Benchmark configurations should include:

~~~text
A. No cache
B. @Cacheable + Caffeine
C. @Cacheable + Redis
D. Near-cache Caffeine L1 + Redis L2 via coherent adapter
~~~

Hold constant the hot/warm/cold key workload, instance count, payloads, write rate, TTL, and infrastructure. Report API p50/p95/p99, source DB QPS, cache hit/miss, Redis RTT, heap/GC, evictions, error rate, and stale-read SLOs. Never cite illustrative numbers from this article as real benchmarks.

## 15. Troubleshooting when @Cacheable "does not work" or caches wrong data

### 15.1. Quick diagnostic tree

~~~mermaid
flowchart TD
    A[Method called twice] --> B{Called through Spring bean proxy?}
    B -- No --> P[Check self-invocation, new, final/private]
    B -- Yes --> C{EnableCaching and CacheManager present?}
    C -- No --> CFG[Check configuration and dependencies]
    C -- Yes --> D{Key and cache name match?}
    D -- No --> KEY[Check SpEL, tenant, keyGenerator, prefix]
    D -- Yes --> E{Condition / unless allow caching?}
    E -- No --> COND[Check expressions, null policy]
    E -- Yes --> F{Entry expired TTL or evicted?}
    F -- Yes --> TTL[Check provider, size/weight, TTL]
    F -- No --> G[Check concurrent MISS, cache errors, mutation]
~~~

This tree only helps **prioritize checks**; multiple causes can occur together.

### 15.2. Symptom → evidence → remediation table

| Symptom | Common hypothesis | Verification method |
| --- | --- | --- |
| Repository runs every time | Self-invocation or `new`-instantiated object | Call via bean inside Spring context |
| Cache not created | Forgot `@EnableCaching` or wrong manager | Inspect bean wiring/configuration |
| No HIT despite identical args | Different generated key, tiny TTL, provider eviction | Controlled key logging and cache metrics |
| HIT returns wrong tenant | Key lacks tenant/permission | Test two tenants with same ID and authorization |
| Null values keep reloading | `unless="#result == null"` or provider null policy | Test negative caching separately |
| SpEL error | Parameter names stripped, wrong expression | Use `#p0`, check method signature |
| `sync=true` still spawns many loaders | Multi-JVM/provider semantics or distinct keys | Measure per-instance/global loads |
| DB updated yet API returns stale | Missing evict/version, other JVM L1 stale | Inspect commit→invalidation and each tier |
| Evicted cache reverts to stale | Stale-fill race, source replica lag | Barrier tests and revisions |
| Redis timeouts slow whole API | Unbounded retries, pool wait, or DB fallback flood | Traces, breakers, source limiters |
| Caffeine memory too high | Entry counts/object graphs unbounded | JFR/heap dumps, `maximumWeight` |
| One `cacheName` shared by many methods | Key/DTO collisions | Split namespaces, key versions, and schemas |
| Unit test claims annotation useless | Test invoked unproxied object | Spring integration test |
| Low p99 but high staleness | Excessive TTL, dropped listener events, missing version check | Freshness SLO and stale-read metrics |

### 15.3. Do not fix everything by clearing the entire cache

`cache.clear()` or `@CacheEvict(allEntries=true)` can be useful in controlled admin operations, but readily triggers:

- Simultaneous cache MISSes.
- DB/Redis QPS spikes and cache stampedes.
- Allocation/GC pressure while reloading a large hot set.
- Tail latency p99 spikes and timeouts.
- Difficulty telling which keys actually needed invalidation.

Prefer **evicting exact keys/groups** after writer commits. If broad clears are unavoidable, enforce **bounded rewarming**, source load limiters, impact monitoring, and rollback plans.

### 15.4. Turning off caching for comparison

A valid benchmark comparison must control:

- Identical traffic and key popularity distribution.
- Identical database/dataset, network latency, and application version.
- Identical instance count, concurrency, and error handling.
- Separate measurement of cold start, warm steady-state, TTL boundaries, failovers, and update bursts.
- Identical freshness/authorization SLOs; never "cut latency" by dropping permission checks.

Claiming "80% DB QPS reduction" is only an improvement when API latency, errors, freshness, and RAM/Redis costs also stay within budget.

## 16. Capstone practice: designing a properly cacheable method

### 16.1. Context

Build a Spring Boot service for an e-commerce application:

~~~text
Product(id, tenantId, name, categoryId, revision)
ProductPrice(productId, tenantId, currency, amountMinorUnits, revision)

GET   /products/{id}/summary?currency=VND
PATCH /products/{id}/name
PATCH /products/{id}/price
~~~

Business requirements:

- Multiple Spring Boot instances can run concurrently.
- Database is the authoritative source.
- `getSummary` results may depend on tenant, ID, currency, locale, and revision.
- Prices on listing screens may tolerate brief bounded staleness per policy, but **checkout prices must be verified against a sufficiently authoritative business source**.
- Redis or Caffeine can help reduce DB QPS, while cache memory and tail latency must remain bounded.

### 16.2. Tasks to complete

1. **Enable caching:** configure `@EnableCaching` and a Caffeine `CacheManager` with `maximumSize`, TTL, and stats.
2. **Cache the read method:** write `@Cacheable` for `getSummary(trustedTenant,id,currency)` with a key containing every dimension that changes the output; use an immutable DTO.
3. **Exclude uncacheable values:** use `unless` for null/empty or design negative caching with a separate TTL; do not combine `sync=true` with `unless`.
4. **Verify proxy:** invoke from a Spring-managed controller/facade, test self-invocation, and demonstrate why internal calls do not HIT.
5. **Verify key isolation:** two tenants with the same product ID must never share prices; different currencies must produce distinct keys when output differs.
6. **Measure hit/miss:** use a counting fake repository, Caffeine stats, and API timers; compare source load before/after.
7. **Add Redis:** configure `RedisCacheManager` with clear TTL, serializer, and namespace; measure network RTT, Redis memory, and DB QPS.
8. **Test multiple JVMs:** confirm Redis L2 is shared while Caffeine L1 is local per JVM; build invalidation/freshness policies if adding L1.
9. **Write the update path:** DB COMMIT followed by invalidating the exact keys and dependent projections; consider transactional outbox when event durability is required.
10. **Block stale-fills:** force a slow loader reading rev10 while a writer commits rev11 and puts late; apply revision/generation guards.
11. **Prevent stampedes:** test 100 requests on one key and 100 distinct keys; compare `sync=true`, single-flight, and source concurrency limits.
12. **Fault injection:** Redis timeout/SET OOM, TTL expiry, serializer mismatch on cached values, DB rollback, and a JVM missing an event.
13. **Select final config:** explain why the chosen cache provider, TTL, capacity, sync, and error policy meet latency SLOs and freshness contracts.
14. **Report:** API p50/p95/p99, DB QPS, Redis commands/bytes, Caffeine heap/GC, hit/miss, invalidation lag, and stale violations.

### 16.3. Report table to populate with real measurements

| Metric | No cache | Caffeine `@Cacheable` | Redis `@Cacheable` | Controlled multi-tier |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Measure | Measure | Measure | Measure |
| Request count and timeouts/5xx | Measure | Measure | Measure | Measure |
| DB read QPS/query p99 | Measure | Measure | Measure | Measure |
| Cache hit/miss by tier | N/A | Measure | Measure | Measure |
| Redis GET QPS/client RTT | N/A | N/A | Measure | Measure |
| Caffeine heap/evictions/GC | N/A | Measure | N/A | Measure |
| Cache invalidation lag | N/A | Measure | Measure | Measure |
| Stale reads exceeding SLO | Measure | Measure | Measure | Measure |
| Estimated RAM/network cost | Measure | Measure | Measure | Measure |

"Measure" cells are intentionally blank. Never fill hypothetical numbers into a report as if a benchmark had run.

### 16.4. Self-check questions

- How does `@Cacheable` differ from `@CachePut` and `@CacheEvict` regarding **when the method runs**?
- Why can a HIT call skip the method body?
- If a method has three parameters, what key does `SimpleKeyGenerator` typically produce?
- When should you use `#p0` instead of `#tenantId` in SpEL?
- Why can omitting tenant/locale/currency from the key return wrong results or leak data?
- At what points are `condition` and `unless` evaluated?
- Why is `unless` insufficient to stop a stale value that is already a HIT?
- Does `@Cacheable(sync=true)` guarantee all 20 JVMs load only once?
- Why might a `@Cacheable` method called from within the same bean fail to use the cache?
- Is the TTL of `@Cacheable` configured on the annotation or on the provider?
- Is `maximumSize(20000)` a 20,000-byte heap limit?
- Why can a successful Redis SET with a long TTL still lose its key before TTL expires?
- Does the cache name `productSummary` prevent key collisions across methods?
- If a DB writer commits rev11 and Redis L2 is evicted, why can another JVM's Caffeine L1 still HIT rev10?
- Why does an in-JVM `AFTER_COMMIT` listener not prevent lost invalidations on process crash?
- How can a loader that read rev10 before commit overwrite the cache after `@CacheEvict`?
- When Redis PUT fails after the DB already returned a valid value, what behaviors can the app choose if Redis is purely an optimization cache?
- Why does a timer inside a `@Cacheable` method fail to capture cache HIT latency?
- What measurements prove caching lowered p99 and DB QPS **without increasing stale reads**?

**Conclusion:** In **Spring Cache**, `@Cacheable` caches method results by cache key so subsequent calls can skip computation and source reads. Yet the annotation **does not determine TTL, capacity, multi-JVM sync, authorization, transactions, or data freshness**. You must configure Caffeine/Redis providers, scope keys properly, understand proxy/self-invocation, respect the limits of `condition`/`unless`/`sync`, invalidate after commit, and apply generation/revision guards when needed. Measure API p95/p99, DB QPS, cache hit/miss, RAM, and freshness together so DATA_CACHING genuinely reduces latency and source load **while protecting correctness, freshness, and capacity**.
