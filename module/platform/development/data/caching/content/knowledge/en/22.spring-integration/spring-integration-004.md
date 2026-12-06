# Designing Multiple CacheManagers and Selection via CacheResolver

## 1. Why Would One Spring Application Need Multiple CacheManagers?

In the **DATA_CACHING** module, caching is used to **reduce latency and load on origin data sources** while simultaneously controlling **correctness, freshness, capacity, and operational cost**. In a Spring Boot application, different data types rarely share the same profile:

- Rarely changing display configuration may live in **in-JVM Caffeine** for ultra-fast responses.
- Catalog data shared across multiple instances often fits better in **Redis**, with explicit TTL and invalidation.
- Large search results may not belong in Caffeine because they consume heap, or may need a dedicated cache with a weight budget.
- Tenant-scoped, permission-sensitive, or freshness-critical snapshots demand stricter keys, TTLs, and authoritative sources.
- Multi-region or multi-Redis-cluster deployments may need to select a backend via a **deterministic routing rule**, rather than per-method guesswork.

**`CacheManager`** supplies and manages cache objects by name. An application can define multiple `CacheManager` beans so each cache group uses its own backend, TTL configuration, capacity limits, serializer, or error policy.

**`CacheResolver`** determines the **actual collection of `Cache` instances** used for a cache operation on a given invocation. It can inspect cache names, operation metadata, and method arguments to select the right manager/caches.

> **Key takeaway:** multiple `CacheManager` beans are **multiple selectable cache stores**; `CacheResolver` is the **selection policy**. Having both Caffeine and Redis does not make Spring read Caffeine first and fall back to Redis automatically.

This lesson in the **Spring Integration** chapter covers configuring multiple managers, designing safe routing, handling reads/writes/invalidations, transaction boundaries, concurrency testing, and measuring effectiveness across **Spring Cache, Caffeine, and Redis**.

## 2. Architectural Overview and Responsibility Boundaries

~~~mermaid
flowchart TD
    A["Controller / API"] --> P["Spring cache proxy"]
    P --> O["@Cacheable / @CachePut / @CacheEvict"]
    O --> Q{"CacheResolver"}
    Q -->|"Local group"| L["CaffeineCacheManager"]
    Q -->|"Shared group"| R["RedisCacheManager"]
    L --> C["In-JVM Caffeine cache"]
    R --> D[("Shared Redis cache")]
    O -->|"MISS or method must run"| S["Service / origin source"]
    S --> DB[("Authoritative database")]
~~~

**Boundaries to distinguish:**

| Component | Responsible For | Does Not Automatically Do |
| --- | --- | --- |
| `@Cacheable` | Requests cache lookup; may skip method on HIT | Choose a backend without manager/resolver |
| `@CachePut` | Runs method and writes result per cache operation | Synchronize DB transactions across all caches |
| `@CacheEvict` | Deletes key or full cache per rules | Locate all derived keys or instances holding copies |
| `CacheManager` | Returns a `Cache` instance for a cache name | Coordinate different managers into L1/L2 tiers |
| `CacheResolver` | Selects a collection of `Cache`s for an operation | Create atomic transactions, set TTLs, or generate default keys |
| `KeyGenerator` / SpEL `key` | Determines the key inside the selected cache | Select a backend consistently |
| Caffeine | Stores entries on JVM heap; admission/eviction/expiration | Sync entries across JVMs |
| Redis | Shared network cache across clients | Guarantee copies match current source version |
| Database/origin | Stores and enforces authoritative business state | Know all cached copies requiring eviction |

The Spring proxy layer computes the key and executes the cache operation against the resolved caches. **The resolver picks caches, not keys**; if special keys are needed, configure `key` or `KeyGenerator` consistently across all read, put, and evict paths.

## 3. Business Example: Three Data Groups, Three Distinct Policies

A `ProductService` runs across **8 Spring Boot replicas**. Consider these datasets:

| Dataset | Reuse Level | Tolerable Staleness | Trial Backend | Rationale |
| --- | --- | --- | --- | --- |
| `featureConfigLocal` | Very high per JVM | Event/short TTL | Caffeine | Avoid network hops for display flags |
| `productByIdShared` | High, read across replicas | 60–120s per business rules | Redis | Shared cache entry across instances |
| `productBySkuShared` | High, shared | Per source version/invalidation | Redis | Shared multi-path lookups |
| `searchPreviewLocal` | Medium, variable value sizes | Very short | Weighted Caffeine, or bypass | Protect heap and p99 |
| `checkoutInventory` | Frequently checked, correctness-critical | Zero tolerance for reservation staleness | **Do not rely on cache to commit** | Requires origin transaction |

Cache names are **logical contracts**, not necessarily table names, Redis keys, or bean names. Common read projections can stay in Redis while easily reconstructed local configs live in Caffeine.

Never build a resolver that picks backends based on free CPU or "fall back to Caffeine when Redis is slow" if the two backends **have no data synchronization**. Arbitrarily flipping stores can make one request HIT v7 and the next HIT v8 purely because routing changed.

## 4. When Static Selection Suffices: Use @Cacheable(cacheManager = ...)

The simplest way to use multiple managers is **explicit selection in each annotation**:

~~~java
@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "featureConfigLocal",
        cacheManager = "localCacheManager",
        key = "#p0"
    )
    public FeatureConfig feature(String region) {
        return repository.loadFeatureConfig(region);
    }

    @Cacheable(
        cacheNames = "productByIdShared",
        cacheManager = "sharedCacheManager",
        key = "#p0 + ':' + #p1"
    )
    public ProductSnapshot product(String tenantId, long productId) {
        return repository.loadProduct(tenantId, productId);
    }
}
~~~

Here:

- `cacheManager` names the **Spring bean of the `CacheManager`**, not a Redis hostname.
- `cacheNames` identifies the **logical cache inside the chosen manager**.
- `#p0`, `#p1` avoid relying on whether Java parameter names are preserved at build time; key format must still be verified.
- `FeatureConfig`, `ProductSnapshot`, and `ProductRepository` are illustrative types requiring real implementations.
- **No custom `CacheResolver` is needed** when each method permanently uses one fixed manager.

**Selection rule:** if method A always uses Caffeine and method B always uses Redis, explicit `cacheManager` attributes are easier to review than a sprawling resolver. Add a custom resolver only when **meaningful dynamic selection rules exist** or when centralizing routing policy across many methods.

## 5. Configuring Two CacheManagers in Spring Boot

An illustrative configuration declaring **local Caffeine** and **shared Redis** with clearly named beans:

~~~java
@Configuration
@EnableCaching
public class MultiCacheConfiguration {
    @Bean("localCacheManager")
    public CacheManager localCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager(
                        "featureConfigLocal", "searchPreviewLocal");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(5_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats());
        return manager;
    }

    @Bean("sharedCacheManager")
    public CacheManager sharedCacheManager(
            RedisConnectionFactory redisConnectionFactory) {

        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(90))
                        .disableCachingNullValues();

        return RedisCacheManager.builder(redisConnectionFactory)
                .cacheDefaults(defaults)
                .withInitialCacheConfigurations(Map.of(
                        "productByIdShared", defaults,
                        "productBySkuShared",
                        defaults.entryTtl(Duration.ofSeconds(120))))
                .disableCreateOnMissingCache()
                .build();
    }
}
~~~

This example requires corresponding imports from Spring Context/Spring Cache, `org.springframework.cache.caffeine.CaffeineCacheManager`, `org.springframework.data.redis.cache.*`, `org.springframework.data.redis.connection.RedisConnectionFactory`, Caffeine, `java.time.Duration`, and `java.util.Map`. Credential/connection factory config and serializers are omitted to focus on multiple managers.

**Production notes:**

- `CaffeineCacheManager` declares fixed cache names to avoid accidentally creating caches on typos.
- The Redis manager binds per-name cache configurations and can forbid creating undeclared caches. Verify APIs against your Spring Data Redis version.
- `RedisCacheConfiguration.defaultCacheConfig()` supplies version-dependent default prefixes/serialization. **Explicitly configure serializers, prefixes, value schemas, and TTLs per application contract**, rather than letting default Java serialization leak into shared multi-version environments.
- The shared Caffeine builder applies the same `maximumSize`/TTL to both local caches; if `searchPreviewLocal` needs **`maximumWeight`**, configure each cache individually or use a dedicated manager/backend instead of one ambiguous builder.
- Two beans do not tell Spring which manager a method without `cacheManager` should use. Provide an **explicit default** or specify it per annotation.

Do not copy this snippet expecting HA Redis connectivity automatically; standalone, Sentinel, and Cluster have distinct topologies and driver settings.

## 6. Multiple CacheManager Beans: Choosing a Default Without Ambiguity

When Spring Cache sees **multiple managers**, a method written simply as:

~~~java
@Cacheable("productByIdShared")
public ProductSnapshot product(String tenantId, long productId) {
    return repository.loadProduct(tenantId, productId);
}
~~~

can fail with an ambiguous default cache manager/resolver or pick the wrong default manager, depending on application and framework auto-configuration.

Explicit options:

1. **Specify `cacheManager="sharedCacheManager"`** directly on each operation.
2. Mark one manager **`@Primary`** as the default when a sensible general policy exists; override explicitly on exceptions.
3. Configure a **default `CacheResolver`** via `CachingConfigurer` to select caches deterministically.
4. Use class-level `@CacheConfig(cacheManager="...")` for a cohesive group while allowing explicit method overrides.

Never silence ambiguity by randomly renaming beans until errors disappear. A wrong default can route freshness-sensitive data into local Caffeine instead of shared Redis, or dump large objects onto the heap without a weight budget.

### @CacheConfig Reduces Repetition for Uniform Classes

~~~java
@Service
@CacheConfig(
    cacheNames = "productByIdShared",
    cacheManager = "sharedCacheManager"
)
public class ProductQueryService {
    @Cacheable(key = "#p0 + ':' + #p1")
    public ProductSnapshot find(String tenantId, long id) {
        return repository.loadProduct(tenantId, id);
    }
}
~~~

`@CacheConfig` supplies **class-level defaults** for cache names, manager, and key generator; it does not execute GET/PUT/EVICT itself. When methods override settings, consult Spring precedence rules. Do not confuse `@CacheConfig` with `@Caching`: one shares defaults, the other groups multiple cache operations.

## 7. Identical Cache Names Do Not Mean Shared Data

Two managers can each return a cache named `productById`:

~~~text
localCacheManager.getCache("productById")
    -> Caffeine map in JVM A's heap

sharedCacheManager.getCache("productById")
    -> Redis keys under prefix productById:: (per config)
~~~

**Two `Cache` objects with the same name hold completely independent datasets.** If the read method resolves to local while the evict method resolves to shared, a successful Redis eviction **does not remove the Caffeine entry** still being read.

With independent backends, distinct names like `productByIdLocal` and `productByIdShared` make code reviews clearer. If intentionally sharing a logical name across tiers, build a **unified multi-tier adapter** and test it rather than merely reusing the same string.

Questions to answer before sharing names:

- Which manager does the reader resolve? Do writers and invalidators resolve **the exact same manager**?
- If the cache name exists in both managers, which rule picks the right cache?
- Do cache keys share identical serialization, tenant, and version dimensions?
- If Redis updates, can Caffeine L1 still serve stale hits?
- When a new node restarts, how does its local cache state compare to older nodes?

## 8. CompositeCacheManager Is Not an L1 → L2 Cache

Spring offers `CompositeCacheManager` to **try multiple `CacheManager` beans in order** when looking up a cache by name.

~~~java
@Bean("compositeCacheManager")
public CacheManager compositeCacheManager(
        @Qualifier("localCacheManager") CacheManager local,
        @Qualifier("sharedCacheManager") CacheManager shared) {

    return new CompositeCacheManager(local, shared);
}
~~~

Conceptually:

~~~mermaid
flowchart TD
    R["CompositeCacheManager.getCache(name)"] --> A{"Local manager returns a Cache?"}
    A -->|"Yes"| L["Pick local Cache; stop"]
    A -->|"No"| B{"Redis manager returns a Cache?"}
    B -->|"Yes"| S["Pick Redis Cache"]
    B -->|"No"| N["Cache not found (or fallback if enabled)"]
~~~

**This is `Cache`-object selection**, not the algorithm:

~~~text
GET key in Caffeine L1
  -> on MISS, GET Redis L2
  -> on MISS, load DB
  -> populate Redis then Caffeine
~~~

If the Caffeine manager **dynamically creates caches for unknown names**, it returns a `Cache` immediately on the first step for `productByIdShared`, meaning the Redis manager **is never reached**. Consequently, Composite requires managers with **explicit static cache lists** or strict lookup policies, and still does not provide multi-tier read-through.

`CompositeCacheManager` can enable fallback to `NoOpCacheManager` when a name is missing. Enable that only intentionally: a cache name typo can silently degrade caching into a **no-op**, spiking origin QPS without obvious errors.

**You cannot use `CompositeCacheManager` to say "evict a key from both Caffeine and Redis"** if the composite returns only the first matching `Cache`.

## 9. What Does CacheResolver Solve Beyond Annotation-Level cacheManager?

`@Cacheable(cacheManager="sharedCacheManager")` hardcodes **one manager** on the annotation. `CacheResolver` is more flexible: inspecting invocation context, it can select **one or more `Cache` objects** across different managers.

Basic interface:

~~~java
public interface CacheResolver {
    Collection<? extends Cache> resolveCaches(
            CacheOperationInvocationContext<?> context);
}
~~~

`CacheOperationInvocationContext` exposes:

- The current **cache operation**, including its `cacheNames`.
- The **target object** and **method** being intercepted.
- The **method arguments** of the call, if routing rules genuinely need them.

This context helps when:

- Routing to local/shared backends by **logical cache name** under one cross-module policy.
- Selecting regional Redis clusters or shards by tenant under a stable rule with a migration plan.
- Picking managers by operation type if reads/writes need special policies, **provided every path still locates and invalidates all copies**.
- Returning multiple `Cache` objects when an operation intentionally targets multiple caches with verified semantics.

**A resolver does not manage TTLs, serialize objects, or wrap multiple PUT/DEL calls into a transaction.** Those belong to `Cache` implementations, backends, and business protocols.

## 10. Choosing Configuration Complexity Proportional to Need

| Requirement | Recommended Starting Point | Why |
| --- | --- | --- |
| Single cache backend | One `CacheManager` | Simplest to operate |
| Some services local, others shared | `@Cacheable(cacheManager=...)` | Explicit at the call site |
| One default manager per class | `@CacheConfig(cacheManager=...)` | Less boilerplate, still readable |
| Cache names split across two managers by name | `CompositeCacheManager` with static names **or** allowlisted resolver | Prevents accidental dynamic capture |
| Routing by method arguments / tenant tier | Custom `CacheResolver` | Invocation-aware routing |
| One logical cache needing real Caffeine L1 → Redis L2 | Multi-tier `Cache` adapter or cache-aside service | Must define get/put/evict across tiers |
| Coalescing same-key loads across JVMs | Local single-flight + distributed coordination if needed | Resolvers are not locks |
| Syncing origin transactions and versioned cache updates | Transactions/outbox/versioned publishing | Resolvers do not provide distributed atomicity |

**Complexity guideline:** do not write a custom resolver for two methods with fixed managers. Conversely, do not copy-paste `cacheManager="..."` across hundreds of methods if region routing has become a central contract requiring monitoring and testing.

## 11. CacheResolver with Explicit Routing Rules

When multiple `CacheManager` beans coexist, the resolver must select the right `Cache` per operation; never treat switching backends as an automatic consistency fix.

A verifiable approach is building a `CacheResolver` with a **cache-name allowlist**. Local names route to Caffeine; shared names route to Redis; unknown names fail fast instead of auto-creating caches.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Set;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.cache.interceptor.CacheOperationInvocationContext;
import org.springframework.cache.interceptor.CacheResolver;

public final class NamedRoutingCacheResolver implements CacheResolver {
    private static final Set<String> LOCAL =
            Set.of("featureConfigLocal", "searchPreviewLocal");
    private static final Set<String> SHARED =
            Set.of("productByIdShared", "productBySkuShared");

    private final CacheManager local;
    private final CacheManager shared;

    public NamedRoutingCacheResolver(
            CacheManager local, CacheManager shared) {
        this.local = local;
        this.shared = shared;
    }

    @Override
    public Collection<? extends Cache> resolveCaches(
            CacheOperationInvocationContext<?> context) {
        Collection<String> names =
                context.getOperation().getCacheNames();
        if (names.isEmpty()) {
            throw new IllegalStateException("No cache names specified");
        }

        List<Cache> result = new ArrayList<>(names.size());
        for (String name : names) {
            CacheManager manager;
            if (LOCAL.contains(name)) {
                manager = local;
            } else if (SHARED.contains(name)) {
                manager = shared;
            } else {
                throw new IllegalArgumentException(
                        "Unknown cache name: " + name);
            }

            Cache cache = manager.getCache(name);
            if (cache == null) {
                throw new IllegalStateException(
                        "Cache not configured: " + name);
            }
            result.add(cache);
        }
        return result;
    }
}
~~~

Register it with the two declared managers:

~~~java
@Bean("routingCacheResolver")
public CacheResolver routingCacheResolver(
        @Qualifier("localCacheManager") CacheManager local,
        @Qualifier("sharedCacheManager") CacheManager shared) {
    return new NamedRoutingCacheResolver(local, shared);
}
~~~

Place the `@Bean` method in a `@Configuration` class with `org.springframework.context.annotation.Bean` and `org.springframework.beans.factory.annotation.Qualifier`.

This resolver only **returns `Cache` objects** to the Spring cache interceptor. It does not perform GET/PUT/EVICT, alter TTLs, or combine operations into Redis `MULTI/EXEC`. If a cache name is missing from the allowlist or unconfigured on the manager, it **fails fast** rather than silently falling back to another backend.

## 12. Using the Resolver in Spring Cache Annotations

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1"
    )
    public ProductSnapshot find(String tenantId, long id) {
        return repository.loadProduct(tenantId, id);
    }

    @CachePut(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSnapshot forceRefresh(String tenantId, long id) {
        return repository.loadProduct(tenantId, id);
    }

    @CacheEvict(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1"
    )
    public void invalidate(String tenantId, long id) {
    }
}
~~~

All three methods target Redis because the resolver maps `productByIdShared` to `sharedCacheManager`. Crucially, **read, write, and delete paths must resolve to the exact same store**.

- `cacheResolver` is the **`CacheResolver` bean name**, not a hostname or Redis node.
- `cacheManager` and `cacheResolver` on the **same cache operation are mutually exclusive**; never specify both.
- `@CachePut` still runs the method synchronously; it is not an asynchronous refresh.
- `unless` inspects the result after method execution; **the resolver does not receive `#result`** to route before GET.
- `@CacheEvict` runs after normal method completion by default, which does not automatically mean **after DB commit** across transaction setups.
- Internal `this.invalidate(...)` calls within the same bean can bypass the Spring proxy in standard proxy mode.

When a method always uses one fixed manager, declaring `cacheManager` directly remains more readable than a custom resolver.

## 13. When Is Routing by Method Arguments Reasonable?

`CacheOperationInvocationContext` gives the resolver access to:

~~~java
Method method = context.getMethod();
Object[] args = context.getArgs();
Object target = context.getTarget();
Collection<String> names =
        context.getOperation().getCacheNames();
~~~

A multi-tenant app may deploy two regional Redis instances. A resolver can extract `tenantId` from `args` and consult a mapping table to pick the regional Redis manager:

~~~text
tenant t7 -> RedisCacheManagerEast
tenant t8 -> RedisCacheManagerWest

@Cacheable(cacheNames="tenantProducts",
           cacheResolver="tenantRegionResolver",
           key="#p0 + ':' + #p1")
getProduct(tenantId, productId)
~~~

This works safely only when the **routing policy is treated as a data contract**:

| Requirement | How to Enforce |
| --- | --- |
| Stability | A tenant consistently maps to the same region within a policy version |
| Cross-instance agreement | All JVMs share the same routing table/version |
| Migration support | When moving a tenant, handle keys and invalidations across old and new regions |
| Performance | Never issue HTTP/DB lookups per cache lookup just to pick a backend |
| Tenant isolation | Cache keys still include tenant; separate backends do not replace authorization |
| Explicit errors | Do not auto-route Redis East timeouts to an unsynchronized West instance |
| Telemetry | Count routes, HIT/MISS, and errors per region without user-ID labels |

**Resolvers do not replace Redis Sentinel or Redis Cluster drivers.** Sentinel/Cluster handle failover/topology inside one backend; routing requests to a different cache store requires consistency engineering, not just swapping endpoints.

## 14. Why Resolvers Should Not Route Based on #result

Suppose you want to cache VIP products separately based on `ProductSnapshot.priority()`. If you had to call `repository.loadProduct(id)` first to learn the priority before knowing which cache to check, `@Cacheable`'s lookup savings would vanish.

`CacheResolver` picks caches **before the cache lookup and before any result exists**. `#result` in `unless` or post-method `@CachePut` SpEL keys applies only after the method runs; it cannot empower `CacheResolver` to route on results.

Pick the right tool:

1. Route using cache name, method arguments, region, or tenant tier known before invocation.
2. When two datasets truly follow different policies, split the methods and cache names.
3. To skip caching a specific result after loading, use `unless`.
4. If routing metadata evolves over time, version the policy and manage transitions carefully.
5. Correctness-critical data may need to **bypass caching** altogether rather than routing to a cache labeled "fresh".

## 15. Returning Multiple Caches Does Not Create Transactions or L1 → L2

A custom resolver can return two objects:

~~~text
Cache(productByIdLocal, backend=Caffeine)
Cache(productByIdShared, backend=Redis)
~~~

Yet **a collection of `Cache`s is not a multi-tier cache**:

- Spring's interceptor executes operations per framework/provider contracts; it does not form an atomic transaction across two `CacheManager`s.
- Caffeine may hold v7 while Redis holds v8; switching lookup targets can make observed data change without any business write.
- `@CachePut` may succeed on Caffeine while timing out on Redis, with no rollback across backends.
- `@CacheEvict` on JVM A does not clear the same-named Caffeine cache on JVM B.
- `@Cacheable(sync=true)` has strict limits: it normally requires a single cache, does not coordinate across multiple cache operations, and does not provide distributed single-flight.
- Collection order is not an HA contract or an "auto-use local if Redis fails" mechanism.

If the true requirement is **GET L1 → MISS GET L2 → MISS load origin → write L2 and L1**, implement a tested multi-tier `Cache` adapter or cache-aside service. That adapter must handle TTLs, versions, invalidations, origin failures, and late loaders. `CompositeCacheManager` does not supply this algorithm either.

## 16. Distinguishing @Caching, @CacheConfig, and CacheResolver

Similar names, different scopes:

| Tool | Question It Answers | Example |
| --- | --- | --- |
| `@Caching` | Which **multiple cache operations** does one method need? | Evict by ID and by SKU |
| `@CacheConfig` | What are the **class-level defaults** for name/manager/keyGen? | `ProductQueryService` uses shared |
| `CacheResolver` | **Which `Cache` objects** are picked for **this operation/invocation**? | Pick Redis by cache name/tenant |
| `KeyGenerator` or SpEL `key` | **Which entry** inside the selected cache? | `tenantId + productId` |
| `CacheManager` | How to obtain a logical cache by name? | `CaffeineCacheManager`, `RedisCacheManager` |

Example when one command must evict two views:

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1"),
    @CacheEvict(
        cacheNames = "productBySkuShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p2")
})
public void invalidate(
        String tenantId, long productId, String sku) {
}
~~~

`@Caching` groups **two cache operations**; each uses the resolver to pick its Redis cache and computes its own key. Two `DEL`s do not become Redis `MULTI/EXEC`, pipelined, or an all-or-nothing transaction just by sharing an annotation container.

When two views use different keys, putting `@CacheEvict(cacheNames={"a","b"}, key="...")` with a single key expression deletes the wrong entries. Grouping decisions must start from the **key contract**, not annotation count.

## 17. Setting a Default via CachingConfigurer

When most code shares a unified resolver, define a **default `CacheResolver`**:

~~~java
@Configuration
public class DefaultCachingPolicy implements CachingConfigurer {
    private final CacheResolver resolver;

    public DefaultCachingPolicy(
            @Qualifier("routingCacheResolver") CacheResolver resolver) {
        this.resolver = resolver;
    }

    @Override
    public CacheResolver cacheResolver() {
        return resolver;
    }
}
~~~

Assuming `@EnableCaching` is active in another `@Configuration`, `CachingConfigurer` exposes hooks for default cache manager/resolver, key generator, and error handler; this method sets the default resolver. Operations without explicit overrides use that default:

~~~java
@Cacheable(
    cacheNames = "productByIdShared",
    key = "#p0 + ':' + #p1"
)
public ProductSnapshot find(String tenantId, long id) {
    return repository.loadProduct(tenantId, id);
}
~~~

Annotation-level `cacheManager` or `cacheResolver` can override the default. Avoid overlapping `CachingConfigurer` beans that create ambiguity; centralize policy in one reviewed configuration.

**Practical tip:** even with multiple managers and one `@Primary` default, explicitly verify which manager receives calls at runtime rather than relying on bean naming accidents. Integration tests should assert which backend actually handles GET/PUT/EVICT.

## 18. Caffeine and Redis Have Separate TTL, Eviction, and Serialization

`CacheResolver` chooses the cache, **not per-entry TTLs**. TTL and capacity are enforced by each backend:

| Property | In-JVM Caffeine | Shared Redis |
| --- | --- | --- |
| Memory | JVM heap, per replica | Redis data nodes, over network |
| TTL | `expireAfterWrite`, `expireAfterAccess` | Redis expiration, entry TTL |
| Capacity | `maximumSize`, `maximumWeight` + weigher | `maxmemory`, eviction policy |
| HIT cost | Very low, zero network hops | Network, deserialization, Redis server work |
| Freshness | Each JVM has independent copies/TTLs | Shared keyspace, yet subject to replication/failover lag |
| Invalidation | `invalidate` inside each JVM | `DEL`/cache evict in Redis |
| Serialization | Can retain Java objects directly | Key/value serializers must remain compatible |
| On node failure | Node's L1 vanishes with process | Redis timeouts/failovers can cause miss bursts |

Caffeine's `maximumWeight(64 MiB)` does not cap Java heap usage at 64 MiB; weights are application-defined and do not automatically recompute if values are mutated. Redis `maxmemory` does not share weight budgets with JVMs either.

Routing a `@Cacheable` method from Caffeine to Redis lowers JVM heap usage while raising Redis QPS and latency. Choose backends by measuring **p95/p99, hit rates, origin QPS, GC, Redis memory, and network traffic**, not merely whether annotations compile and run.

## 19. Keys/Serializers and Stale Data When Switching CacheManagers

Identical cache names do not guarantee backends share the same **key schema**, **serializer**, or **value version**:

~~~text
cacheName: productByIdShared
Spring SpEL key: tenant:t7:id:42
Redis physical key: productByIdShared::tenant:t7:id:42
value: serialized ProductSnapshot v3
~~~

The physical Redis prefix comes from `RedisCacheConfiguration`, not necessarily the raw SpEL key. Caffeine can keep Java `String` keys and object references directly. When refactoring resolvers, check:

- Do READ, PUT, and EVICT **resolve to the same manager** and build identical keys?
- Do keys include schema version, `tenantId`, `productId`, `locale`, and permission dimensions where needed?
- Are Redis serializers compatible across running app versions without type confusion or unreadable payloads?
- Is Caffeine holding mutable values modified in place?
- Is `NOT_FOUND` distinguished from MISS, backend errors, and authorization denials?
- If an older loader ran before a transaction, can it PUT an old version after invalidation?

Reference contract:

~~~yaml
# Design specification, not runnable Spring Boot configuration.
cacheName: productByIdShared
backendRoute: sharedCacheManager
keyDimensions: [schemaVersion, tenantId, productId, locale]
value: immutable-snapshot-with-source-version
serializer: versioned-compatible-format
ttl: based-on-freshness-budget
invalidation: after-source-commit
staleLoader: version-aware-conditional-publish
~~~

Never put raw tokens, passwords, or sensitive PII into keys or logs. Resolving the right cache store never replaces authorization checks when returning data.

## 20. @Transactional and @CacheEvict: Manager Selection Does Not Give After-Commit

A common method:

~~~java
@Transactional
@CacheEvict(
    cacheNames = "productByIdShared",
    cacheResolver = "routingCacheResolver",
    key = "#p0 + ':' + #p1"
)
public void rename(String tenantId, long id, String name) {
    repository.rename(tenantId, id, name);
}
~~~

`@CacheEvict` runs after the **method body** finishes normally by default, which does not automatically mean Redis eviction happens **after database commit**. AOP advice ordering, transaction managers, and transaction-aware cache config govern actual timing.

~~~mermaid
sequenceDiagram
    participant A as Writer / transaction
    participant DB as Database
    participant R as Redis
    participant B as Reader
    A->>DB: UPDATE product=v8, uncommitted
    A->>R: DEL K too early
    B->>R: GET K -> MISS
    B->>DB: SELECT K -> v7
    DB-->>B: v7
    B->>R: SET K=v7
    A->>DB: COMMIT v8
    Note over R: Cache holds v7 after commit
~~~

Design for **after-commit invalidation**. One way is publishing an event inside the transaction and handling it in `@TransactionalEventListener(phase=AFTER_COMMIT)`. Still, in-memory events can be lost if the process crashes after DB commit; for durability, use a **transactional outbox**, idempotent retries, and reconciliation.

`TransactionAwareCacheManagerProxy` or transaction-aware cache configuration can defer supported put/evict/clear calls until after commit, yet **does not make DB and Redis/Caffeine an atomic distributed transaction**. If the DB commits and Redis eviction fails, stale data remains and needs separate recovery.

## 21. Late-Arriving Loaders: Right Backend, Wrong Source Version

A classic race:

~~~text
T0: JVM A Redis GET K -> MISS; SELECT origin.
T1: A receives snapshot version 7, pauses before Redis SET.
T2: JVM B commits source version 8.
T3: B evicts Redis K and invalidates Caffeine L1.
T4: A resumes and executes Redis SET K=version 7.
T5: JVM C GET Redis K -> HIT v7.
~~~

This is **stale resurrection**: a slow loader publishes an outdated value after invalidation. Multiple `CacheManager`s, accurate `CacheResolver` routing, or `@Cacheable(sync=true)` **do not prevent** this race.

If business rules only require eventual consistency, bounded staleness via TTL/invalidation and stale-window monitoring may suffice. For stronger correctness:

1. Use source versions and **conditional publish** performing atomic version checks at the sink.
2. For bulk dataset warmups, use staged generations and monotonically advancing active pointers.
3. Guard critical decisions directly against the authoritative database/service.
4. Account for read replica lag and Redis failover: a newly promoted primary may lack acknowledged writes.
5. Use bounded backoff/retries so v7 workers never overwrite v8 after timeouts.

**Adding a `version` field to a DTO is useless** unless read and write paths enforce version checks at the right boundaries.

## 22. Cache Stampede and Limits of sync=true Across Backends

Suppose 200 requests hit a hot key right after TTL expiry. If each hits Caffeine L1 on one of eight JVMs, all eight can miss simultaneously, loading the same product from Redis L2 or the database repeatedly.

~~~mermaid
flowchart TD
    U["200 requests for key K"] --> A{"L1 HIT?"}
    A -->|"HIT"| R["Fast return from Caffeine"]
    A -->|"MISS"| C["Per-key single-flight in each JVM"]
    C --> S["Shared Redis L2"]
    S -->|"MISS"| D["QPS-bounded origin"]
    D --> P["Cache-fill with TTL/version"]
~~~

`@Cacheable(sync=true)` asks the provider to synchronize loads per key. With Caffeine, it coalesces concurrent misses within one cache instance. However:

- Eight JVMs still maintain eight independent Caffeine caches; each JVM may load K once.
- With Redis providers, verify version-specific semantics; never treat `sync=true` as an absolute distributed lease/fencing lock.
- When a resolver returns multiple `Cache` objects, `sync=true` hits Spring restrictions (typically supporting only **one cache**).
- If an unstable resolver routes the same key to two different backends, **two separate loader groups** run.
- Undersized capacity causes constant eviction churn: single-flight cuts duplicate loads but cannot fix insufficient memory.

Protect the origin with TTL jitter across keys, local single-flight, rate limiters, bounded concurrency, and distributed coordination **when justified by measurement**. For pricing, inventory reservations, and revoked permissions, authoritative origin checks matter far more than minimizing misses.

## 23. CacheErrorHandler and Per-Backend Failures

When a resolver selects Redis, distinguish at least three outcomes:

~~~text
CACHE_HIT(value)           -> copy present; apply freshness policy
CACHE_MISS                 -> safe to load origin and populate
CACHE_FAILURE/TIMEOUT      -> backend failed; not equivalent to NOT_FOUND
~~~

In Spring Cache, `CacheErrorHandler` handles get/put/evict/clear exceptions per provider and config. Yet it is **not an automatic manager-failover hook** unless a consistent fallback was explicitly designed.

| Scenario | Approach to Consider | Mistake to Avoid |
| --- | --- | --- |
| Redis GET timeout | Circuit breaker, bounded origin fallback | Treating timeout as `NOT_FOUND` |
| Redis SET ambiguous outcome | Idempotent/versioned retry or reconciliation | Retrying snapshot v7 over v8 |
| Redis DEL/evict failure | Outbox retry, invalidation lag metric | Claiming the cache is consistent |
| Redis failover returns `READONLY` | Sentinel/Cluster-aware driver reconnect, bounded retries | Sticking to the stale primary endpoint forever |
| High Caffeine heap/GC | Lower `maximumSize` or use weighted admission | Shoving everything into L1 heap |
| Unknown cache name | Resolver fails fast, test config | Silently falling back to no-op and spiking DB QPS |
| Routing mismatch across JVMs | Halt/repair rollout, align policy version | Auto-routing to another backend holding stale data |

**Never let a cache outage become an origin outage.** When Redis is temporarily unavailable, hundreds of misses need DB QPS bounds rather than blind `catch -> query DB` on every request. When caching is mandatory for an endpoint, returning controlled errors beats faking cache MISSes.

## 24. Redis L2 and Caffeine L1 Need a Dedicated Invalidation Protocol

With two tiers across multiple instances, an update on JVM A may delete Redis L2 while JVM B continues serving stale Caffeine L1 hits:

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Origin
    participant R as Redis L2
    participant L as JVM B Caffeine L1
    W->>DB: COMMIT product v8
    W->>R: DEL K
    W-->>L: Invalidation event (may lag or drop)
    L->>L: Until invalidated, GET still HITs v7
~~~

Options for maintaining freshness:

1. **Short L1 TTL** as a fallback convergence window when brief staleness is acceptable.
2. **After-commit invalidation fan-out** to JVMs holding local keys; if events are non-durable, pair with reconciliation/lifecycle guards.
3. **Source version/generation** when stale loaders must never resurrect old values.
4. **Read-your-writes** using minimum versions or authoritative reads for recent writers.
5. **Omit L1** for freshness-critical data where sync cost outweighs latency gains.
6. During Redis failovers, account for **replication lag and lost writes**; cache hits do not prove origin state.

`CompositeCacheManager`, `@Caching`, `@CacheConfig`, and `CacheResolver` do not emit cross-JVM invalidation events. They are distinct Spring building blocks that must be wired into a cohesive consistency protocol.

## 25. Measuring Performance and Cost of Routing Policies

Adding a `CacheResolver` can tidy code, yet only adds value if runtime behavior improves. Measure per manager/cache group instead of letting one aggregate hit rate mask distinct read paths.

| Metric | Breakdown Dimensions | Meaning |
| --- | --- | --- |
| L1 HIT/MISS | Cache name, JVM, endpoint | Is Caffeine actually saving Redis round trips? |
| Redis HIT/MISS | Cache name, node/region | Is shared caching cutting origin QPS? |
| Route count | Resolver policy version, local/shared/region | Is traffic hitting the intended backend? |
| Unknown route/error | Controlled cache-name/type errors | Are typos or undeclared caches occurring? |
| Cache put/evict failure | Provider and operation | Are partial invalidations happening? |
| Origin QPS | Query type and endpoint | Are cache misses overloading the origin? |
| Caffeine heap/GC/evictions | JVM/`CacheManager` | Is L1 consuming excessive heap? |
| Redis p95/p99, memory | Redis topology | Is shared caching becoming a bottleneck? |
| Invalidation lag | Source commit → stale cleared | How wide is the stale window? |
| Version mismatch | Read by ID/SKU/L1/L2 | Are different representations converging on version? |
| API p95/p99 and 5xx | Endpoint and rollout version | Are users seeing faster or failed requests? |

Quick load model: let \(\lambda\) be requests/s, \(h_1\) be overall Caffeine hit rate, and \(h_2\) be Redis hit rate **conditional on L1 MISSes**:

\[
Q_{\mathrm{Redis}}\approx\lambda(1-h_1),\qquad
Q_{\mathrm{DB}}\approx\lambda(1-h_1)(1-h_2).
\]

Suppose **10,000 requests/s**, \(h_1=80\%\), \(h_2=90\%\): roughly **2,000 Redis lookups/s** and **200 origin lookups/s** in a simplified model ignoring retries, prefetch, negative caching, and coalescing.

Misrouting a hot cache from local to shared spikes Redis GET QPS; misrouting from shared to local cuts Redis QPS at the cost of **worse cross-JVM freshness**. Evaluate both latency **and** stale reads.

**Avoid metric labels per product ID, user ID, token, or arbitrary tenant ID** due to high cardinality and data-leak risks. Use cache name, backend class, region, policy version, and coarse request/tenant classes.

## 26. Test Suite Specifically for Multiple CacheManagers and CacheResolver

### A. Static Routing to the Right Manager

1. Configure independent `localCacheManager` and `sharedCacheManager` in an integration test.
2. Call `@Cacheable(cacheManager="localCacheManager")`; verify local gets GET/PUT and Redis is untouched.
3. Call shared methods; verify Redis receives expected operations.
4. Verify undeclared cache names are rejected rather than silently auto-created.

### B. Allowlisted Resolver Testing

1. Use fake `CacheManager`/`Cache` instances recording resolved cache names.
2. Invoke `resolveCaches` with local, shared, and unknown names.
3. Verify the right manager is queried and unknown names raise clear errors.
4. When a manager returns `null` for an unconfigured name, verify the resolver fails fast.
5. Verify the resolver performs zero network or repository I/O on hot paths.

### C. Reads and Evictions Must Target the Same Store

1. Populate product v7 via `@Cacheable(cacheResolver=...)` into Redis.
2. Call an invalidation method using the same resolver and key contract.
3. Verify the next GET misses and loads the new source version.
4. Deliberately misroute the invalidator to Caffeine to verify Redis retains the stale entry and proves the hazard.
5. Include another tenant's key to verify isolation.

### D. CompositeCacheManager and Overlapping Names

1. Configure Caffeine with dynamic cache names and Redis with `productByIdShared`.
2. Place Caffeine first in `CompositeCacheManager`; inspect which manager returns the `Cache`.
3. Switch Caffeine to static names matching only local caches; verify routing changes as intended.
4. Do not assert only `getCache(name) != null`; verify **which backend actually receives GET/PUT/EVICT**.

### E. Transaction Commit/Rollback and Late Loaders

1. Warm cache with v7, run an update transaction, then roll back.
2. Under after-commit policy, verify no invalidation fires on rollback.
3. Commit successfully and observe invalidation reaching Redis/L1.
4. Pause loader A holding v7 before PUT; commit v8 and evict; release A.
5. Verify version/generation guards block stale resurrection if required by contract.

### F. Multiple JVMs, Tenant Routing, and Policy Changes

1. Start two Spring Boot JVMs with identical routing table versions.
2. Verify tenant `t7` hits the same Redis region from both JVMs.
3. Change mapping on one JVM only; observe divergent hit/miss and stale-read behavior.
4. Test versioned rollout/migration plans with dual invalidation or namespace switching.
5. Simulate one regional Redis outage; verify traffic does not silently route to an unsynchronized region.

### G. Redis Outage and Origin Amplification

1. Warm Caffeine/Redis, then inject controlled Redis timeouts.
2. Send concurrent cache-missing requests; measure DB QPS and connection pool usage.
3. Apply rate limits, circuit breakers, and retry budgets; compare p95/p99 and 5xx rates.
4. Distinguish `CACHE_FAILURE` from `MISS` and `NOT_FOUND`.
5. Verify `CacheErrorHandler` does not swallow critical eviction failures without telemetry.

### H. Self-Invocation and Default Selection

1. Call `@Cacheable` through the Spring proxy; verify cache HIT.
2. Call `this.method()` inside the same bean; verify advice is bypassed.
3. Declare two `CacheManager` beans without a default; verify startup/selection failure or fix explicitly.
4. Enable `CachingConfigurer`; verify unannotated-manager methods use the configured default resolver.

**Every test must verify three layers:** the right cache name and backend are chosen, the right entry is stored and evicted, and the system meets SLO/consistency under concurrency and failures. Unit tests merely checking a `Cache` return value are insufficient for multi-replica deployments.

## 27. Case Study: Multi-Replica Catalog Using Caffeine and Redis

An e-commerce platform runs **8 Spring Boot replicas**, shared Redis, and a product database. Endpoints:

~~~text
GET /features/region/vi-VN       -> featureConfigLocal (Caffeine)
GET /products/id/42              -> productByIdShared (Redis)
GET /products/sku/P-42           -> productBySkuShared (Redis)
POST /products/42/change-sku     -> origin transaction, then invalidate
~~~

When a product changes SKU from `P-42` to `P-42-B`, both ID and SKU cached views must converge on the new source version. Any category/locale lists also need dedicated invalidation plans.

**Backend selection design:**

1. Define `localCacheManager` for `featureConfigLocal` with per-JVM TTL and capacity; never use local config for sensitive permission decisions.
2. Define `sharedCacheManager` for `productByIdShared` and `productBySkuShared` with consistent Redis serializers, prefixes, and TTLs.
3. Use `NamedRoutingCacheResolver` with an allowlist; `@Cacheable`, `@CachePut`, and `@CacheEvict` route identically per cache name.
4. On commands, read both **`oldSku`** and **`newSku`** inside the origin transaction and emit an after-commit event carrying `sourceVersion`.
5. Consumers handle after-commit/outbox events by calling a proxied bean using `@Caching(evict=...)` to remove keys for ID, `oldSku`, and `newSku`.
6. Invalidate any Caffeine L1 holding products, or omit products from L1 to simplify coherence.
7. When a slow loader reads v7 and tries to PUT after v8 commits, version-aware publication or authoritative reads enforce the freshness contract.
8. Test across 8 JVMs reading concurrently, Redis failover, DB rollback, late loaders, duplicate events, and tenant-scoped keys.
9. Monitor cache hit rates, Redis GET/DEL QPS, origin QPS, API p99, and version skew between ID and SKU views.
10. If one Redis region saturates, scale capacity/routing/migration cleanly; never "fail over" to local Caffeine and call it HA.

Illustrative event record:

~~~java
public record ProductSkuChanged(
        String tenantId,
        long productId,
        String oldSku,
        String newSku,
        long sourceVersion) {}
~~~

Invalidation bean using the **same resolver**:

~~~java
@Service
public class ProductCacheInvalidator {
    @Caching(evict = {
        @CacheEvict(
            cacheNames = "productByIdShared",
            cacheResolver = "routingCacheResolver",
            key = "#p0.tenantId() + ':' + #p0.productId()"),
        @CacheEvict(
            cacheNames = "productBySkuShared",
            cacheResolver = "routingCacheResolver",
            key = "#p0.tenantId() + ':' + #p0.oldSku()"),
        @CacheEvict(
            cacheNames = "productBySkuShared",
            cacheResolver = "routingCacheResolver",
            key = "#p0.tenantId() + ':' + #p0.newSku()")
    })
    public void invalidate(ProductSkuChanged event) {
    }
}
~~~

This snippet **does not guarantee consumers run after commit, does not durably persist events, and does not execute DELs atomically**. Production code still needs outbox/event delivery, bounded retries, version guards, and invalidation of derived caches beyond these three keys.

If you evict only by ID and forget `oldSku`, users can still read stale v7 via the old SKU URL while the ID endpoint returns v8. That is a cache-dependency modeling bug, **not a Spring routing policy bug**.

## 28. Pre-Release Design Checklist

~~~yaml
# Illustrative architecture contract, not runnable configuration.
service: DATA_CACHING
framework: spring-cache
managers:
  localCacheManager:
    backend: caffeine-per-jvm
    cacheNames: [featureConfigLocal, searchPreviewLocal]
    capacity: bounded
    ttl: freshness-and-cost-budget
  sharedCacheManager:
    backend: redis
    cacheNames: [productByIdShared, productBySkuShared]
    serialization: explicitly-versioned
    ttl: explicitly-configured
resolver:
  beanName: routingCacheResolver
  inputs: cacheNames-and-stable-arguments
  policy: allowlist-with-fail-fast
  unknownCache: error
  tenantRoute: versioned-if-sharded
cacheKey:
  dimensions: [schemaVersion, tenantId, entityId, locale]
  readPutEvictAgreement: required
consistency:
  sourceOfTruth: database
  invalidation: after-source-commit
  events: durable-when-required
  lateLoader: conditional-publish-when-required
  multiJVM: explicit-l1-invalidation-policy
resilience:
  cacheFailure: distinct-from-cacheMiss
  fallback: bounded-by-source-budget
  stampede: local-coalescing-and-conditional-distributed-coordination
observe:
  - per-backend-hit-miss
  - resolver-routing
  - source-qps
  - redis-latency-and-errors
  - jvm-heap-and-gc
  - invalidation-lag
  - source-version-mismatch
  - api-p95-p99
~~~

**Pre-deployment checks:**

1. How many `CacheManager` beans exist, and which is the **default**?
2. Which methods route via `cacheManager` vs. `cacheResolver`? Do any accidentally declare both?
3. Does `CacheResolver` return expected `Cache` objects and fail on unknown cache names?
4. If using `CompositeCacheManager`, can any manager dynamically create cache names and hijack requests?
5. Do READ, PUT, and EVICT paths use the same manager, key, version, and serializer for a given data contract?
6. Across how many JVMs are local caches deployed? Is heap budgeted per replica, and is multi-instance invalidation handled?
7. Do shared caches specify TTL, `maxmemory`, replica lag handling, failover, and error policies?
8. When a tenant moves regions, are migration, dual invalidation, and generation updates handled?
9. Does `@Transactional` truly keep invalidation after commit, or is an outbox needed?
10. Can a slow loader PUT v7 after a writer commits v8? If so, is the stale window acceptable?
11. Does `@Cacheable(sync=true)` target the right cache count/provider without being mistaken for a distributed lock?
12. On Redis errors, do rate limiters protect the DB, and are cache misses distinguished from timeouts?
13. Do keys isolate tenant/locale/permissions, and are values immutable with compatible serializers?
14. Have multi-JVM reads, rollbacks, late loaders, failovers, and partial writes/evictions been tested?
15. Have p99, hit rates, origin QPS, memory, GC, invalidation lag, and staleness been measured before and after changes?

## 29. Self-Check Questions

1. Why might a Spring Boot application need multiple `CacheManager` beans?
2. How do `CacheManager` and `CacheResolver` differ in responsibility and invocation timing?
3. When is `@Cacheable(cacheManager="localCacheManager")` better than a custom `CacheResolver`?
4. Do two managers both containing a cache named `productById` share values?
5. What does `CompositeCacheManager` do once the first manager returns a `Cache`? Does it call Redis on Caffeine MISS?
6. Why can a manager with dynamic cache creation placed first in `CompositeCacheManager` block managers behind it?
7. How do `@CacheConfig`, `@Caching`, and `CacheResolver` differ?
8. When implementing a custom `CacheResolver`, which method must be implemented and what context does it receive?
9. Why should a resolver reject unknown cache names instead of auto-creating a Caffeine cache?
10. Can `cacheManager` and `cacheResolver` be set simultaneously on one `@Cacheable`?
11. Should a resolver pick Redis vs. Caffeine using `#result` from the `@Cacheable` method itself? Why or why not?
12. When a tenant migrates cache regions, what is needed to avoid splitting tenant data across two inconsistent backends?
13. Does returning two `Cache` objects from a resolver guarantee atomic put/evict or L1→L2 read-through?
14. If Redis `DEL` succeeds yet JVM B still HITs Caffeine, which boundary caused the issue?
15. Why does `@CacheEvict` after a method not automatically mean after database commit?
16. How do `AFTER_COMMIT` events and transactional outboxes differ in reliability on process crash?
17. If a loader reads v7 and PUTs after v8 commits, can `CacheResolver` prevent it?
18. Does `sync=true` guarantee a single load across eight JVMs?
19. How does a Redis GET timeout differ from a cache MISS and from `NOT_FOUND`?
20. Given \(\lambda=10{,}000\), 80% L1 HIT, and 90% conditional Redis HIT on L1 MISS, estimate Redis GET and origin QPS.
21. Why can switching routing from Caffeine to Redis raise p99 even while JVM memory drops?
22. Propose a test proving reads and invalidations resolve to the exact same backend.

## 30. Conclusion: Transparent and Consistent Backend Selection

**Multiple `CacheManager` beans** let Spring applications separate local caches, shared caches, and distinct policies for TTL, eviction, serialization, and resource budgets. **`CacheResolver`** determines which `Cache` objects handle each cache operation based on cache name, method, and arguments—especially useful when enforcing a unified routing policy.

However, **picking the right cache does not guarantee data is always accurate**: `CompositeCacheManager` does not create L1→L2 automatically; resolvers provide no multi-manager transactions; and `@Cacheable`, `@CachePut`, and `@CacheEvict` remain subject to Spring proxies, transaction boundaries, cache keys, and provider limits. **Stale loaders, replication lag, cache stampedes, and cross-JVM invalidation** must still be solved at the data-contract level.

In **DATA_CACHING**, keep selection simple when static, use a resolver when routing policy genuinely warrants it, fail fast on invalid routes, and measure **p95/p99, hit/miss, origin QPS, heap/GC, Redis latency, and staleness**. For critical business decisions, the authoritative origin remains responsible for enforcing invariants.

**Designing multiple `CacheManager`s well is not merely pointing methods to the right beans: it means ensuring all read, write, and delete paths adhere to a single routing, freshness, and recovery contract verified by tests and operational telemetry.**
