# Comparing Local Cache-Aside vs. Shared Redis Cache

> **Chapter:** Integrated Practice  
> **Module:** DATA_CACHING

A catalog service running 8 Spring Boot instances needs to read product information. The development team wants to reduce database queries and improve p95. The first option is **per-JVM Caffeine cache-aside**: each instance keeps a local copy close to the application. The second option is **shared Redis cache-aside**: all instances access a shared remote cache. Both can reduce source load, yet they differ in how they distribute data, handle invalidation, tolerate faults, use memory, and scale.

When running a single JVM, Caffeine is usually simple, fast, and requires few infrastructure dependencies. With multiple instances, local caches create multiple copies and can return different results across pods. Redis shares entries across instances, but adds a network hop, serialization, operational overhead, and a shared dependency. The choice should not rest on "Redis is faster than a database" or "local is always faster than remote"; you must evaluate **reuse patterns, instance count, data freshness, source MISS cost, network latency, memory budget, and behavior when cache is lost**.

The lesson **"Comparing Local Cache-Aside vs. Shared Redis Cache"** belongs to the **Integrated Practice** chapter of the **DATA_CACHING** module. The module focuses on designing caches to reduce latency and data source load while controlling **correctness, freshness, and capacity**; practicing cache keys, TTL, eviction, invalidation, cache stampede prevention, distributed caching, Caffeine, Redis, Spring Cache, and measuring operational effectiveness.

In this lesson, we build the same product read path in three ways: **Caffeine local cache-aside**, **Redis shared cache-aside**, and **Caffeine L1 + Redis L2**. We then compare them under the same workload to make a requirements-driven decision. Measurements, service names, keys, and configurations are illustrative examples; calibrate them against your database, Spring/Caffeine/Redis versions, topology, and real system SLOs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain cache-aside and the differences between an in-JVM local cache and a shared Redis cache.
2. Choose the right key/value contract, tenant scope, schema version, and TTL for both cache types.
3. Implement cache-aside with Caffeine and Redis using Spring Boot.
4. Compare latency, hit rate, source QPS, memory, serialization, network, and operational cost.
5. Understand invalidation across one JVM, multiple JVMs, and shared Redis after a source commit.
6. Distinguish local single-flight from cross-instance coordination.
7. Design fallbacks for cache timeouts, eviction, failover, or a completely cold keyspace.
8. Build tests with identical fixtures/workloads for local, shared, and hybrid caches.
9. Decide when Caffeine alone suffices, when Redis is needed, and when two tiers make sense.
10. Document trade-offs, consistency boundaries, and guardrails before deployment.

## 2. What Is Cache-Aside?

Cache-aside (lazy loading) puts the application in charge of checking the cache. If a valid entry exists, the application returns the value; otherwise, it loads from the authoritative source, validates the result, and writes to the cache:

~~~mermaid
flowchart TD
    R[Read request K] --> C{Cache lookup}
    C -->|Valid HIT| V[Return cached value]
    C -->|MISS| S[Load authoritative source]
    S -->|FOUND| P[Put value with TTL/version]
    P --> V
    S -->|ABSENT| A[Return not found; optional negative cache]
    S -->|ERROR| E[Return bounded error/fallback]
~~~

**Cache-aside is a pattern**, not a product. Both Caffeine and Redis can be used under this pattern:

- **Local Caffeine:** each application instance maintains a cache in its own JVM heap.
- **Shared Redis:** multiple application instances access the same Redis namespace/database/cluster.
- **Hybrid L1/L2:** each instance checks Caffeine first, then Redis, and finally the source.

A cache miss does not mean the data does not exist. A Redis timeout is not a miss; a source timeout is not a business not-found. The read path must distinguish **HIT, MISS, ABSENT, and ERROR** so infrastructure errors are never cached as empty data.

## 3. Two Main Topologies

### Caffeine Local Cache-Aside

~~~mermaid
flowchart TB
    U[Clients] --> LB[Load balancer]
    LB --> A[App A]
    LB --> B[App B]
    A --> CA[(Caffeine A)]
    B --> CB[(Caffeine B)]
    A --> DB[(Database)]
    B --> DB
~~~

Two JVMs hold two independent heap caches. Warming A does not automatically warm B.

### Redis Shared Cache-Aside

~~~mermaid
flowchart TB
    U[Clients] --> LB[Load balancer]
    LB --> A[App A]
    LB --> B[App B]
    A --> R[(Redis shared)]
    B --> R
    A --> DB[(Database)]
    B --> DB
~~~

All JVMs share the Redis keyspace, but depend on network, Redis topology, and serializers.

### What the Topologies Tell Us

With local Caffeine, a cache hit needs no network call to Redis and no wire serialization. In exchange, a key may be loaded multiple times across JVMs; invalidation must reach every local cache or be gated by versions/TTLs.

With shared Redis, one instance can reuse entries populated by another. Redis also becomes a shared dependency: network latency, connection pools, Redis failover, memory policies, and serialization become part of the request path.

**Neither automatically guarantees consistency.** A local cache does not automatically notice database commits; shared Redis does not automatically invalidate when the source changes. Commit/invalidation/versioning mechanisms must be designed explicitly.

## 4. Quick Comparison Table

| Criterion | Local Caffeine | Shared Redis |
| --- | --- | --- |
| Location | Each JVM's heap | Remote Redis process/cluster |
| HIT latency | Typically very low, no network hop | Network round trip and decode |
| Cross-pod sharing | Not shared automatically | Yes, within the same namespace/topology |
| Memory | Counts against application heap | Uses separate Redis memory |
| Serialization | Typically in-JVM objects | Must serialize/deserialize |
| Eviction | Caffeine size/weight/expiry | Redis maxmemory/TTL/policy |
| Cold start | Each JVM warms independently | Shared entries can be used by other pods |
| Invalidation | Must delete all local copies or gate by version | Delete shared key, though other local copies may remain |
| Failure mode | JVM restart clears L1 | Redis/network outage affects multiple instances |
| Coordination | Local per-key loading | Shared state; lock/lease if built explicitly |
| Operations | Less infra; monitor heap/GC | Operate Redis, replication, memory, network |
| Common use case | Hot, read-heavy data tolerating local staleness | Multiple pods needing to reuse the same entries |

Words like "typically" and "can" matter: latency and throughput depend on hardware, value size, network, serializer, cache provider, load, and measurement methodology.

## 5. Define the Workload Before Choosing

Suppose the catalog service has:

~~~text
Application instances: 8
Read traffic: 4,000 requests/s
Hot product IDs: 20,000
Long-tail product IDs: 2,000,000
Product update rate: 150 updates/s
Product response size: median 2 KiB, p99 20 KiB
Source database: PostgreSQL
Freshness requirement: public catalog view may be stale up to 15 s
Read-your-writes: update API must return committed version
~~~

This is an assumed workload for sizing. Additional questions to ask:

- How much traffic does each instance receive? Does the load balancer distribute evenly?
- Does key popularity exhibit Zipf/hot-key skew?
- Does product detail depend on locale, currency, tenant, permission, or pricing rules?
- Does updating one product affect list/search/aggregate entries?
- Is Redis in the same availability zone or across network zones?
- Can the database survive an all-cold fallback?
- Does Caffeine heap have enough headroom without increasing GC pressure?

**Do not pick Redis merely because there are many application instances**, and do not pick Caffeine merely because a local HIT is faster than a Redis GET. Weigh cross-instance reuse against maintenance and invalidation costs.

## 6. Choosing a Common Key and Value Contract

For a fair comparison, local and shared caches must share the same semantics:

~~~java
public record ProductKey(
    String tenantId,
    long productId,
    String locale
) {}

public record ProductView(
    long productId,
    String sku,
    String displayName,
    BigDecimal price,
    long sourceVersion
) {}
~~~

The key must include every factor that changes the result: tenant, product ID, locale, and potentially currency, pricing policy, authorization scope, and schema version. Never place raw access tokens/emails in the key. If a product view does not depend on user permissions, cache a non-personalized read model and enforce authorization separately at the request boundary.

### Canonical Key for Redis

Never concatenate strings arbitrarily with delimiters if inputs can contain those delimiters. Example length-prefixed factory:

~~~java
@Component
public class ProductCacheKeyFactory {
    public String keyOf(ProductKey key) {
        String tenant = Objects.requireNonNull(key.tenantId());
        String locale = Objects.requireNonNull(key.locale());
        return "catalog:product:v3:"
            + tenant.length() + ":" + tenant + ":"
            + key.productId() + ":"
            + locale.length() + ":" + locale;
    }
}
~~~

Java String length here counts UTF-16 code units. If multiple languages/runtimes construct keys, define a versioned canonical byte encoding and test interoperability. Opaque identifiers/HMAC can reduce identity exposure, but do not replace authorization or erasure workflows.

### Values Need Metadata

A shared cache value can be wrapped:

~~~java
public record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant loadedAt,
    Instant hardDeadline,
    int schemaVersion
) {}
~~~

Local caches should use the same contract when version/freshness requirements apply. Never reset `loadedAt` or `hardDeadline` when promoting a Redis value to Caffeine; otherwise an aging entry gets "rejuvenated" across tiers.

## 7. Local Caffeine Read Path

Caffeine provides an in-process cache. Simple cache-aside:

~~~java
@Service
public class LocalProductReader {
    private final Cache<ProductKey, ProductView> cache;
    private final ProductRepository repository;

    public LocalProductReader(
            Cache<ProductKey, ProductView> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    public ProductView get(ProductKey key) {
        ProductView hit = cache.getIfPresent(key);
        if (hit != null) {
            return hit;
        }

        ProductView loaded = repository.findRequired(key);
        cache.put(key, loaded);
        return loaded;
    }
}
~~~

This is a baseline to illustrate the flow. It does not coalesce concurrent MISSes, handle negative caching, version gates, cache errors, or invalidation. Do not use it verbatim in production if those requirements apply.

### Per-Key Loading Within One JVM

To coalesce requests for the same key within a single Caffeine instance, `cache.get(key, mappingFunction)` provides atomic per-key computation semantics inside the cache instance:

~~~java
public ProductView get(ProductKey key) {
    return cache.get(key, repository::findRequired);
}
~~~

This is local coordination. Across 8 JVMs, each JVM can run one computation for the same key; do not conclude there is only one database load cluster-wide. The mapping function must be reasonably fast, avoid invalid recursive cache calls, and propagate loader failures clearly.

## 8. Shared Redis Read Path

With Spring Data Redis, build an explicit adapter to distinguish cache misses from cache errors:

~~~java
@Service
public class RedisProductReader {
    private final StringRedisTemplate redis;
    private final ObjectMapper objectMapper;
    private final ProductCacheKeyFactory keyFactory;
    private final ProductRepository repository;

    public RedisProductReader(
            StringRedisTemplate redis,
            ObjectMapper objectMapper,
            ProductCacheKeyFactory keyFactory,
            ProductRepository repository) {
        this.redis = redis;
        this.objectMapper = objectMapper;
        this.keyFactory = keyFactory;
        this.repository = repository;
    }

    public ProductView get(ProductKey key) {
        String redisKey = keyFactory.keyOf(key);
        String json = redis.opsForValue().get(redisKey);

        if (json != null) {
            return decode(json);
        }

        ProductView loaded = repository.findRequired(key);
        redis.opsForValue().set(
            redisKey, encode(loaded), Duration.ofSeconds(60));
        return loaded;
    }

    private ProductView decode(String json) {
        try {
            return objectMapper.readValue(json, ProductView.class);
        } catch (JsonProcessingException error) {
            throw new CacheValueException("Invalid product cache value", error);
        }
    }

    private String encode(ProductView value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException error) {
            throw new CacheValueException("Cannot encode product cache value", error);
        }
    }
}
~~~

This snippet is a skeleton: it needs imports, ObjectMapper/Redis serializer configuration, exception types, and an appropriate error-handling policy. In practice, avoid repeating encode/decode code in every service; encapsulate it in an adapter/provider. Crucially, a Redis GET timeout **must never be treated as null/MISS**. The skeleton highlights the happy path, so add exception handling and source budgets before production.

### Shared Redis Does Not Turn Every Request into a Cache HIT

Redis shares only entries that have already been written. When a key is absent, one or more instances can still query the database simultaneously. A shared keyspace lets pod B reuse a value loaded by pod A, but does not automatically provide distributed single-flight or exactly-once loading.

## 9. Spring Cache: Same Service, Different Providers

The Spring Cache abstraction lets you annotate a service and configure the provider. Example:

~~~java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "products",
        key = "@productCacheKeyFactory.keyOf(#p0)"
    )
    public ProductView find(ProductKey key) {
        return repository.findRequired(key);
    }
}
~~~

`ProductCacheKeyFactory` must be a Spring bean. The method must be invoked through the Spring-managed proxy so caching advice executes in proxy mode; self-invocation via `this.find(key)` bypasses the proxy. Authorization/tenant checks must execute before the cached method, because a cache HIT skips the method body.

### Caffeine CacheManager

~~~java
@Configuration
@EnableCaching
public class LocalCacheConfiguration {
    @Bean
    public CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("products");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(100_000)
            .expireAfterWrite(Duration.ofSeconds(60))
            .recordStats());
        return manager;
    }
}
~~~

This illustrates a local Caffeine provider configuration. Each JVM creates its own `CacheManager` and its own set of entries. Across 8 pods, total capacity can approach **8 × maximumSize** entries if each pod reaches its limit; `maximumSize(100_000)` is not a cluster-wide quota.

### RedisCacheManager

With Spring Data Redis, a `RedisCacheManager` uses a Redis connection factory and cache configuration:

~~~java
@Configuration
@EnableCaching
public class SharedRedisCacheConfiguration {
    @Bean
    public RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}
~~~

The example demonstrates TTL and disabling null caching; production configuration must choose **key/value serializers**, key prefix/namespace, schema compatibility, Redis topology, error policy, and metrics. Exact API details vary by Spring Data Redis version. Never allow incompatible applications to write to the same namespace/value schema.

### Swapping Providers Does Not Equalize Semantics

Both `CacheManager` implementations above can run `@Cacheable`, but that does not mean:

- Local cache shares data across pods.
- Redis cache achieves local in-process HIT latency.
- `sync=true` always creates a distributed lock.
- Serialization/TTL/eviction/invalidation behave identically.
- Cache errors are handled the same if the provider and `CacheErrorHandler` differ.

Spring integration tests must run against the actual provider, not just a mocked cache manager.

## 10. Comparing a MISS/HIT Request Flow Across Both Providers

### Local Caffeine, Two Instances

~~~text
Request 1 -> App A:
  Caffeine A MISS -> Database FOUND P18 -> PUT Caffeine A.
Request 2 -> App A:
  Caffeine A HIT P18 -> no Redis/database.
Request 3 -> App B:
  Caffeine B MISS -> Database FOUND P18 -> PUT Caffeine B.
Request 4 -> App B:
  Caffeine B HIT P18.
~~~

Two source loads can occur even though requests 1 and 3 ask for the same key. If the load balancer routes sticky traffic to A, you might miss this behavior in single-pod tests.

### Shared Redis, Two Instances

~~~text
Request 1 -> App A:
  Redis MISS -> Database FOUND P18 -> PUT Redis.
Request 2 -> App A:
  Redis HIT P18 -> no database.
Request 3 -> App B:
  Redis HIT P18 -> no database.
Request 4 -> App B:
  Redis HIT P18 -> no database.
~~~

In a sequential flow, shared Redis lets App B reuse the value loaded by A. However, if A and B encounter cold MISSes concurrently, both can still call the source unless appropriate coordination/single-flight exists.

### Conditional Path Latency Comparison

| Path | Local Caffeine | Shared Redis |
| --- | --- | --- |
| Warm HIT | Heap lookup + value return | Network round trip + decode |
| Cold MISS | Source load + local PUT | Redis GET + source load + Redis SET |
| Pod B after A warms | B may still MISS | B can Redis HIT |
| Redis outage | No direct impact on local HITs | Remote cache error; fallback/error |
| JVM restart | Loses local entries | Shared entries may remain |

This describes path structure, not millisecond guarantees. Local HITs can still suffer GC/scheduler contention; Redis HITs can be fast if the network/Redis is close and the serializer is efficient.

## 11. Hybrid: Caffeine L1 + Redis L2

When you need fast local HITs and cross-pod reuse, use two tiers:

~~~mermaid
flowchart TD
    Q[Read request] --> A{Caffeine L1}
    A -->|HIT and fresh| R[Return]
    A -->|MISS or stale| B{Redis L2}
    B -->|HIT and valid| P[Promote to L1 preserving metadata]
    P --> R
    B -->|MISS| S[Authoritative source]
    B -->|ERROR| F[Bounded fallback or explicit error]
    S -->|FOUND| W[Write L2 and L1]
    W --> R
    S -->|ABSENT| N[Not found by domain contract]
    S -->|ERROR| E[Propagate/approved fallback]
~~~

Hybrid reduces Redis GETs for hot keys on each pod while sharing loaded results across pods. Yet it also introduces **more copies and harder invalidation**: Redis DEL does not automatically remove Caffeine entries from every JVM.

### Do Not Assume CompositeCacheManager Is L1/L2

`CompositeCacheManager` picks a matching cache from a list of cache managers; it does not automatically execute a cascade "Caffeine MISS → Redis HIT → promote Caffeine". To build a two-tier pipeline, you need an adapter/cache implementation that explicitly defines:

1. L1 lookup.
2. L1 MISS → L2 lookup.
3. L2 HIT → verify version/freshness, then promote to L1.
4. L2 MISS → source load.
5. Source FOUND → write L2 and L1 per policy.
6. Invalidation/reconciliation across all tiers.

Tests must invoke the **actual production adapter**, rather than documenting a two-tier design while deploying only a single cache manager.

## 12. When Does Local Caffeine Fit?

Caffeine is usually a good fit when:

- Data is read-heavy and hot keys repeat within the **same instance**.
- Values are small/medium, immutable, and can tolerate bounded staleness.
- Pods do not need to observe the exact same cache entry immediately.
- Redis network/operational costs outweigh cross-pod sharing benefits.
- Local invalidation can be handled via events/versions or accepted within TTL bounds.
- Heap/GC budgets are measured and capacity/weight limits are enforced.

### Good Fit Examples

Rarely changing public feature flags, per-locale product metadata, or reference catalogs can be cached locally short-term if policy allows. Requests to pod A enjoy L1; pod B warms separately, while source queries are cheap and bounded.

### Signs Local Caffeine Does Not Fit

- Every pod loads the same large value set, wasting heap.
- A write requires all pods to stop using the old value almost immediately.
- The dataset exceeds heap headroom or triggers GC pauses.
- Repeated cold starts overload the database.
- Traffic is heavily skewed: one pod is hot while others stay cold.

You can still use Caffeine with version gates/event invalidation, but you must account for that added cost and complexity.

## 13. When Does Shared Redis Fit?

Shared Redis is worth considering when:

- Multiple instances need to reuse the same hot dataset.
- App restarts/autoscales should not wipe the cache across all pods simultaneously.
- Object graphs are large or unsuitable for duplicating in every JVM's heap.
- Multiple services/workers need a shared keyspace with an explicit schema contract.
- The team can operate Redis: memory, replication, failover, networking, ACL/TLS, and backup/persistence if needed.
- Redis/network latency fits within the request budget.

### Good Fit Examples

A catalog running across many pods reading 20,000 popular product keys. Once shared Redis is warm, a newly launched pod can use existing entries without re-querying the entire database.

### Signs Shared Redis Does Not Fit

- The service has only one instance, very small data, and local hits already suffice.
- Redis round trip exceeds the cost of the source query.
- Large cache values spend excessive CPU and bandwidth on serialization/network.
- Redis has lower availability or higher operational difficulty than the source.
- Source fallback lacks a budget, so a Redis outage could take down the database.

Redis is not a default "second database" for every read model. If you need durable state, transaction semantics, or strong consistency, evaluate an appropriate data store rather than stretching the cache's role ad hoc.

## 14. TTL and Expiration: Local vs. Redis

Both providers support expiration, but clocks and lifecycles differ:

| Aspect | Caffeine | Redis |
| --- | --- | --- |
| Time source | Process monotonic ticker | TTL managed by Redis server |
| Expire after write | Measured from put/write | Measured from set/expire |
| Expire after access | Refreshes idle deadline | Must be configured/refreshed manually if desired |
| Testing | Inject Ticker for deterministic tests | Server-side TTL needs integration/polling |
| Process loss | Entries lost with the JVM | Keys can survive app restarts |
| Cleanup | Maintenance/lazy visibility | Server-driven expiration and memory reclamation |

A 60-second TTL only caps how long an entry may remain per cache policy. If data is revoked/updated without invalidation, requests can still read stale values for most of the TTL. When requests require a newer source version, check version/generation rather than trusting TTL.

### Different TTLs per Data Class

| Data | Example Policy | Considerations |
| --- | --- | --- |
| Public product description | 30–120 s TTL | Update events and stale grace |
| Inventory/availability | Short TTL or version gate | Never oversell stock per contract |
| Payment/order status | Stronger freshness/read-your-writes | Avoid stale status after commit |
| Negative lookup | Shorter TTL than positive | INSERT must invalidate |
| Static reference data | Longer TTL | Version/schema rollout |

These ranges are examples only; policies must come from business requirements.

### Jitter to Prevent Synchronized Expiration

If multiple pods load the same key at the same time with a fixed TTL, entries can expire almost simultaneously. TTL jitter spreads expirations:

~~~java
Duration ttlWithJitter(
        Duration base,
        int jitterPercent,
        RandomGenerator random) {
    long baseMillis = base.toMillis();
    long spread = baseMillis * jitterPercent / 100;
    long offset = random.nextLong(-spread, spread + 1);
    return Duration.ofMillis(Math.max(1, baseMillis + offset));
}
~~~

This is an illustrative helper; bound jitter so it **never exceeds the hard freshness deadline**. With Caffeine, you can implement per-entry/custom expiry; with Redis, set TTL per write. Never use jitter to extend sensitive data past its deadline.

## 15. Eviction and Capacity: Local Heap or Shared Memory?

### Caffeine

- `maximumSize` bounds entry count, not exact heap bytes.
- `maximumWeight` paired with `weigher` estimates differing entry costs.
- Java object graphs carry overhead beyond serialized payload size.
- GC pauses/retained heap must be measured in the real application.
- Each JVM has its own capacity; total cache footprint scales with instance count.

Example configuration:

~~~java
Cache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((ProductKey key, ProductView value) ->
            estimateWeight(value))
        .expireAfterWrite(Duration.ofSeconds(60))
        .recordStats()
        .build();
~~~

`estimateWeight` must be implemented and verified by the application. Weight is not an exact heap measurement; heap/JFR profiling and GC monitoring remain necessary.

### Redis

Redis provides `maxmemory` and eviction policies such as `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`, `noeviction` (details and support vary by version/configuration). Under memory pressure, keys may be evicted per policy. Under `noeviction`, writes can be rejected rather than evicting keys.

Measure:

- `used_memory`, memory headroom, fragmentation, and replication overhead.
- `evicted_keys`, expired keys, rejected writes/OOM errors.
- Key cardinality, average/p95 value size, serialized bytes.
- TTL distribution and churn from PUT/DELETE.
- Redis memory during rolling deployments when v2/v3 namespaces coexist.

### Capacity Does Not Equal Cache Hit Rate

A local cache with 95% hit rate consuming 2 GiB of heap per pod and lengthening GC pauses can perform worse overall than shared Redis with a 90% hit rate. Compare **total cost**: memory, CPU, network, database load, operations, and correctness.

## 16. Invalidation When Source Changes

Cache-aside does not synchronize with the source automatically. A write can render cached values stale:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    R->>C: GET product:42
    C-->>R: P18
    W->>DB: UPDATE product to P19
    DB-->>W: COMMIT
    W->>C: EVICT or publish version 19
    R->>C: GET product:42
    C-->>R: MISS
    R->>DB: Load current snapshot
    DB-->>R: P19
    R->>C: PUT P19
~~~

**Invalidate after commit** is a core rule: deleting cache before commit allows a concurrent read to load the old source value if the transaction rolls back or hasn't committed yet; depending on timing, it may get re-cached. Still, calling Redis DEL alone after commit is insufficient for Caffeine L1 across other pods.

### Local Caffeine Invalidation

Within one JVM, you can call `cache.invalidate(key)` after commit. However, a writer on App A clears only A's local cache; App B/C/D keep their copies. Options:

1. Short TTL sufficient for the eventual consistency window.
2. Broadcast invalidation events to every JVM.
3. Durable events/outbox with consumer checkpoints/reconciliation.
4. Version/generation gates to reject old entries even if events arrive late.

Fire-and-forget Pub/Sub can drop messages when subscribers are offline; never rely on volatile events as the sole guarantee under strict freshness contracts.

### Shared Redis Invalidation

A shared Redis keyspace lets one DEL affect the shared entry, yet:

- Caffeine L1 in individual JVMs can still hold the old value.
- An in-flight loader can overwrite with the old value after DEL.
- Redis Cluster/replica/read routing can affect when writes/invalidations become visible.
- Derived query/search/list caches do not necessarily live under the same key.

For hybrid caches, invalidate both L1 and L2 or enforce a shared version gate.

## 17. Race: Stale Loader Writes Old Value After Invalidation

A common bug:

~~~text
T1 App A reads source P18 on cache miss.
T2 App B commits P19.
T3 App B invalidates Redis key.
T4 App A finishes late and SETs P18.
T5 Next request gets stale P18.
~~~

Naive `GET → load → SET` cache-aside does not prevent this race. One solution is versioned immutable keys:

~~~text
product:42:v18 -> P18
product:42:v19 -> P19
product:42:current -> version 19
~~~

Alternatively, use conditional publication/fencing that checks generation before writing. Client-side GET generation followed by SET value is two separate operations that can race; use atomic compare-and-set/Lua/transactions suited to your topology or a safe versioned-key design.

### Deterministic Testing

1. Pause loader A **after reading P18**, before cache PUT.
2. App B commits P19 and publishes generation 19.
3. Release loader A to attempt writing P18.
4. A request with `minVersion=19` must never receive P18.
5. Verify the current pointer/version remains 19 and the stale value cannot be selected.

Never use `Thread.sleep` hoping a race occurs. Use barriers/latches and deadlines; the test must prove the loader actually read P18 before commit.

## 18. Cache Stampede Protection: Local and Distributed Scope

### Local Single-Flight with Caffeine

`cache.get(key, mappingFunction)` coalesces computation for the same key within **one Caffeine cache instance**. If 100 requests on pod A miss simultaneously, the loader runs once for that key per API semantics. Pod B has a separate Caffeine instance and can run its own loader concurrently.

### Shared Redis Does Not Coalesce Loaders Automatically

If App A and B observe a Redis MISS simultaneously, both can query the database and SET the result. Shared Redis shares values only after they are written; it does not create distributed single-flight automatically.

### Distributed Coordination Options

- Tolerate duplicate loads if the source is cheap enough and protected by a global source budget.
- Distributed lease/lock with owner token, TTL, bounded wait, renewal, and fencing.
- Shared in-flight result/future with clear lifecycle and cleanup.
- Stale-while-revalidate when business policy allows, always with a hard deadline.

Do not build distributed locks just to save a few duplicate queries if lock overhead/operational risk is higher. A lock expiring while a slow loader is still running can leave two owners active; **fencing/version checks** must block the old owner from publishing late.

### Hot Keys vs. Wide-Key Storms

| Type | Symptom | Mechanism |
| --- | --- | --- |
| Hot-key stampede | Many concurrent requests miss the same key | Per-key single-flight/lease |
| Wide-key miss storm | Many distinct keys are cold simultaneously | Global source rate/concurrency limit |
| TTL wave | Many keys expire simultaneously | TTL jitter, refresh-ahead, staged warm |
| Retry storm | Cache/source errors multiply retries | Overall deadline, backoff, circuit/bulkhead |

Local single-flight does not protect the database when tens of thousands of unique keys miss together. You need a cluster-wide budget or conservative per-instance quotas scaled by max instance count.

## 19. Failure Handling: Local vs. Shared Differences

| Failure | Local Caffeine | Shared Redis |
| --- | --- | --- |
| App JVM restart | L1 lost | Redis entries may persist |
| Redis/network down | No direct effect on local-only path | GET/PUT can fail |
| Heap pressure | GC/eviction in JVM | Does not directly grow Redis memory |
| Redis memory full | Not applicable | Eviction or write error per policy |
| One pod cold | Only that pod source-loads | Pod can HIT shared Redis |
| All pods cold | Many local misses | Shared entries may remain warm |
| Corrupt cache value | Local entry must be evicted | Deserialize/error/quarantine |

### Cache GET Failure Policy

For best-effort data caches, the application can ignore Redis GET errors and load from the source **only if source permits/deadline remain**. When the DB is already overloaded, returning a controlled error is better than flooding the source. Never turn a Redis timeout into `null` and return 404.

### Cache PUT Failure Policy

Source load succeeds but Redis SET fails: you can return the source value if the cache is best-effort and authorization/consistency succeeded. Record PUT failure metrics; do not retry indefinitely.

### Invalidation Failure Policy

DB committed P19, yet Redis DEL or L1 invalidation fails, risking stale reads. Never treat this like a PUT failure. You need durable retries/outbox, version gates, alerts, and reconciliation.

### Can Local Cache Still Serve When Redis Is Down?

In a hybrid setup, a Caffeine L1 HIT may be served only if the value remains valid against hard deadline/sourceVersion/authorization. A Redis outage does not make stale L1 fresh. For payments/permissions/inventory, you may need to fail closed or verify at the source; for public catalogs, stale grace may be acceptable per policy.

## 20. Consistency: Choose the Contract Before the Provider

| Requirement | Local Caffeine | Shared Redis | Additional Design Potentially Needed |
| --- | --- | --- | --- |
| Eventual freshness (tens of seconds) | Appropriate TTL/version | Appropriate TTL/version | Best-effort invalidation/reconcile |
| Pods quickly observe updates | Broadcast/event/version | Shared key update | L1 invalidation, generation gate |
| Read-your-writes | Local stale may remain | Redis stale/read route may remain | minVersion/source watermark |
| Never serve revoked permissions | L1 ALLOW is very risky | Stale Redis/replica values also risky | Authoritative auth gate/fail closed |
| Transactional state | Unsuitable as source | Unsuitable as source | Database/transactional store |

**Shared Redis does not automatically make a cache strongly consistent.** If the app hits replica lag, uses local L1, or drops events, stale data can still appear. For immediate requirements, define the linearization point and authoritative check path.

### Version Gate

A request with `minVersion=19` must not receive version 18 just because TTL has not expired. Envelopes carrying `sourceVersion` allow rejecting stale cache entries and loading from primary/sufficient watermark or returning a temporary error if unverified.

### Access Permissions

Never cache `ALLOW` and skip authorization on cache HIT if permissions can be revoked. Place the auth check in a facade running before cache lookup or use a sufficiently fresh policy epoch/version; fail closed when verification fails per contract. Shared Redis does not prevent stale permissions if the entry has not been deleted.

## 21. Invalidation Complexity Scales with Tier Count

| Design | Primary Copies | Invalidation Work |
| --- | --- | --- |
| Local only, 1 JVM | One heap | Invalidate locally |
| Local only, N JVMs | N heaps | Broadcast to N instances or version/TTL |
| Redis only | Shared Redis | Invalidate shared keys and derived entries |
| Caffeine + Redis | N heaps + shared Redis | Shared invalidation + all L1s + late loaders |

If using local caches across pods, you must know which pods receive events. If using shared Redis, you must know which Redis keys/namespaces are affected. Hybrid requires both. For query results depending on multiple records, invalidating by single entity ID may miss cached lists/aggregates containing that record; use dependency indexes, group generations, or bounded TTLs.

### Post-Commit Outbox

When writing to the database and publishing invalidation events, a durable pattern writes an outbox event in the same transaction as the source change, then relays with retries to Redis/L1 consumers. Events carry IDs/versions so consumers stay idempotent and handle out-of-order arrivals. Plain Pub/Sub does not replay missed events; use durable logs/checkpoints or reconciliation.

## 22. Source Load Model and Conditional Hit Rates

Let:

- \(Q\): requests/s arriving at the read adapter.
- \(h_1\): Caffeine L1 hit probability.
- \(h_2\): Redis L2 hit probability **among requests that missed L1 and actually queried L2**.
- \(m\): average source loader executions per L2 miss, before considering multi-statement fan-out.

For hybrid L1 → L2 → source:

\[
Q_{\mathrm{Redis\ lookup}}\approx Q(1-h_1)
\]

\[
Q_{\mathrm{source}}\approx Q(1-h_1)(1-h_2)m
\]

Both formulas ignore cache errors, bypasses, retries, and per-request mandatory checks (e.g., authorization). When those branches exist, compute load from actual traces/metrics.

### Calculation Example

~~~text
Q = 4,000 requests/s
L1 Caffeine hit h1 = 0.75
L2 Redis conditional hit h2 = 0.80
Average source loader executions per miss m = 1

Redis lookups = 4,000 * (1 - 0.75) = 1,000/s
Source loads = 1,000 * (1 - 0.80) = 200/s
~~~

With local-only Caffeine at the same \(h_1=0.75\), source loads would be near 1,000/s in the simple model. Shared Redis lowers this to 200/s because other pods warmed entries, at the cost of extra Redis lookups and L2 operations.

If Redis L2 is cold (\(h_2=0\)), source loads return to roughly 1,000/s while L1 stays warm. If L1 is also cold, potential source loads approach 4,000/s prior to coalescing and admission. **This is why you must benchmark cold caches**, not just warm hits.

## 23. Comparing Execution-Path Latency

Let \(t_1\) be L1 lookup time, \(t_2\) Redis lookup/decode, \(t_s\) source load, and \(t_p\) cache put. For a simple sequential path:

\[
\mathbb{E}[T_{\mathrm{hybrid}}]\approx
t_1+(1-h_1)t_2+(1-h_1)(1-h_2)(t_s+t_p)
\]

For local-only:

\[
\mathbb{E}[T_{\mathrm{local}}]\approx
t_1+(1-h_1)(t_s+t_{p1})
\]

For Redis-only:

\[
\mathbb{E}[T_{\mathrm{redis}}]\approx
t_2+(1-h_2)(t_s+t_{p2})
\]

This is an average-case sequential model and does not predict p95/p99, queueing, or overlap. In practice, measure latency distributions separately for **L1 HIT, Redis HIT, source MISS, cache ERROR, and fallback**.

### Illustrative Numbers

~~~text
L1 lookup/decode: 0.2 ms
Redis GET + decode: 2.5 ms
Source load: 40 ms
L1 hit: 75%
L2 conditional hit: 80%

Local-only average lookup component:
  0.2 + 0.25 * 40 = 10.2 ms

Redis-only average lookup component (h2=0.80):
  2.5 + 0.20 * 40 = 10.5 ms

Hybrid average lookup component:
  0.2 + 0.25 * 2.5 + 0.25 * 0.20 * 40
  = 2.825 ms
~~~

The example assumes identical source paths, omits PUT/serialization details, and omits queueing. **Do not use this arithmetic to claim hybrid is always faster**: actual local hit ratio, Redis network RTT, source latency, and conditional L2 hit ratio determine the outcome.

### p99 Cannot Be Derived from Averages

If 95% of requests hit L1 in 0.2 ms while 5% miss and wait 400 ms on the database, p95 can touch the MISS branch depending on the exact quantile and distribution. Measure p95/p99 per path and across the whole endpoint. Never compute overall p99 as a weighted average of per-tier p99s.

## 24. Measuring Caffeine, Redis, and Source Under the Same Workload

A fair benchmark requires at least four configurations:

| Run | Cache | Topology | Question Answered |
| --- | --- | --- | --- |
| A | Off | Source only | Baseline query cost and DB capacity |
| B | Caffeine | Local per JVM | Local reuse and heap cost |
| C | Redis | Shared L2 | Cross-pod reuse and network cost |
| D | Caffeine + Redis | L1/L2 | Incremental benefit and invalidation cost |

### Equivalent Workloads

- Same dataset, query shape, DB indexes, and connection pool.
- Same request rate, concurrency, tenant/key popularity, and payload size.
- Same auth/version checks and response semantics.
- Document warm-up duration, measurement window, and background tasks.
- Test hot-key, long-tail, empty/negative keys, and high-cardinality queries.
- Separate warm cache, cold cache, L1 cold/L2 warm, and Redis-unavailable runs.
- Never feed only hot traffic to one run while another gets all cold traffic.

### Required Metrics

| Metric | Local Caffeine | Shared Redis | Source |
| --- | --- | --- | --- |
| Hits/misses/errors | Per JVM | Shared/provider/client | N/A |
| Lookup latency | Heap lookup | Network + server + decode | N/A |
| Load count | Per JVM | Per app/aggregate | Actual source executions |
| Entry count/size | Per JVM heap estimate | Redis keys/memory | N/A |
| Evictions/expiry | Caffeine stats | Redis evicted/expired | N/A |
| CPU/GC | App JVM | Redis + app serializer | DB CPU/IO |
| Network bytes | Minimal cache wire traffic | Redis request/response | DB traffic |
| p50/p95/p99 | By path | By path | Query/pool spans |
| Stale/version rejects | Local values | Shared values | Source watermark |

Never attach raw keys, tenant IDs, or PII to metric labels. Use bounded cache region, result type, operation, provider, outcome, and query shape.

## 25. Instrumenting the Source Path Separately to Avoid "Hit Rate Hiding Queries"

With Spring Cache, the method body is skipped on HIT. Therefore you need two metric groups:

1. **Cache lookup:** hit/miss/error, provider, key namespace/region.
2. **Source loader:** invocations, duration, exception category, query count, and DB resources.

Micrometer example:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";
try {
    return repository.findRequired(key);
} catch (RuntimeException error) {
    outcome = "error";
    throw error;
} finally {
    sample.stop(registry.timer(
        "product.source.load",
        "outcome", outcome,
        "queryShape", "product_by_tenant_id"));
}
~~~

The snippet requires imports and an injected `MeterRegistry`. Tags must have small value sets; never put product IDs or customer IDs into metric labels.

### Repository Method Calls Do Not Equal SQL Statements

A `findRequired` method might execute N+1 queries, multi-table joins, or external API calls. Combine:

- JDBC/DataSource instrumentation to count statements.
- DB query statistics/fingerprints to measure total execution.
- Pool acquisition time to separate connection wait from query execution.
- Trace spans linking request → cache → source → mapping → response.

A 99% cache hit rate can hide a source path running 51 SQL statements on every MISS. Measure both **cost per MISS** and **MISS frequency**.

## 26. Memory, Network, and Total Cost

### Local Caffeine Cost

Each pod holds its own Java object graph. If 8 pods each hold 100,000 entries, total footprint can approach 8× a single instance when caches reach capacity. Heap pressure/GC can grow even without Redis.

### Shared Redis Cost

Redis holds one shared entry copy (aside from replication/cluster copies), yet every HIT costs network, server processing, and application deserialization. Account for key/value overhead, allocator fragmentation, replication buffers, persistence, and egress.

### Hybrid Cost

Hybrid keeps both local object graphs and Redis serialized copies, plus invalidation/event traffic. It can lower Redis GETs and source loads at the expense of higher total memory footprint and consistency complexity.

### Total Cost Scorecard

| Category | Local Caffeine | Shared Redis | Hybrid |
| --- | --- | --- | --- |
| App heap | Higher with many keys | Lower | Has L1 footprint |
| Redis memory | None | Yes | Yes |
| Network | No Redis hop | Every remote HIT | L2 MISS/refresh |
| Serialization | Minimal/no wire codec | Codec on every read/write | Codec on L2 read/write |
| Invalidation | N instances | Shared keyspace | Shared + L1 |
| Operational burden | App heap/GC | Redis operations | Both |
| Cold-start load | Each JVM warms independently | Shared entries may stay warm | L1 warms via L2 |

Never choose on entry count or hit rate alone; translate everything into memory/CPU/DB QPS/latency and real operational cost.

## 27. Unit Testing Local Caffeine

Tests should verify both result and source load count:

~~~java
@Test
void localCacheMissThenHit_loadsSourceOnce() {
    ProductRepository repository = mock(ProductRepository.class);
    Cache<ProductKey, ProductView> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42, "vi");
    ProductView expected = new ProductView(
        42, "SKU-42", "Sản phẩm 42",
        new BigDecimal("99000"), 18L);
    when(repository.findRequired(key)).thenReturn(expected);

    LocalProductReader reader =
        new LocalProductReader(cache, repository);

    assertEquals(expected, reader.get(key)); // MISS
    assertEquals(expected, reader.get(key)); // HIT

    verify(repository, times(1)).findRequired(key);
}
~~~

This test proves two sequential calls in **one cache instance** invoke the loader once. It does not prove multi-JVM coordination, Redis serialization, invalidation, or source error handling.

### Testing a HIT Starting from a Warm Cache

~~~java
@Test
void localHit_doesNotCallRepository() {
    ProductRepository repository = mock(ProductRepository.class);
    Cache<ProductKey, ProductView> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42, "vi");
    ProductView expected = fixtureProduct(42, 18L);
    cache.put(key, expected);

    LocalProductReader reader =
        new LocalProductReader(cache, repository);

    assertEquals(expected, reader.get(key));
    verifyNoInteractions(repository);
}
~~~

In production tests, if authorization/source watermarks still query on every request, assert zero calls only on the **expensive product loader**; never strip out security/freshness checks just to make a hit test pass cleanly.

## 28. Testing Caffeine TTL Using Ticker Instead of Sleep

~~~java
@Test
void localCacheEntryExpiresAtConfiguredDeadline() {
    AtomicLong nanos = new AtomicLong();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(nanos::get)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build();

    cache.put("K", "value");
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(9));
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
    assertNull(cache.getIfPresent("K"));
}
~~~

This tests lookup visibility, not physical cleanup at the exact nanosecond. With `expireAfterAccess`, the deadline shifts on each access. Redis TTL uses the server clock; a Java fake Ticker does not advance Redis time.

## 29. Redis Integration Tests Must Use Real Redis

Mockito on RedisTemplate only checks method calls, not networking, Redis TTL, key serializers, or value codecs. Integration tests can use Testcontainers:

~~~java
@Testcontainers
@SpringBootTest
class RedisProductReaderIntegrationTest {
    @Container
    static GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    // Autowire Spring-managed Redis reader and source mock/spy.
    // Verify MISS -> source -> SET, then HIT -> no source.
}
~~~

The snippet requires dependencies/imports matching your Spring Boot/Testcontainers version; pin the Redis image to match your deployment target. Tests must use dedicated namespaces and clean up test-owned keys; never run `FLUSHALL` on a shared Redis.

### Assertions for Redis

- Key prefix/namespace is accurate and collision-free across tenants/services.
- Values deserialize with exact fields, schema, and sourceVersion.
- TTL is positive and within configured bounds; do not assert exact milliseconds.
- Second call HITs without invoking the expensive source loader.
- Redis GET timeout is distinct from Redis NIL/MISS.
- SET/DEL failures follow dedicated policies/metrics.
- Outdated value schemas are rejected/reloaded per compatibility policy, never returning fake null/404.

## 30. Testing Two JVMs to Prove Shared Caching

A Spring Boot test with two threads still shares the same heap and Caffeine instance. To prove Redis sharing across pods, run two independent application processes:

~~~mermaid
flowchart TB
    H[Test harness] --> A[Spring Boot A JVM]
    H --> B[Spring Boot B JVM]
    A --> CA[(Caffeine A if enabled)]
    B --> CB[(Caffeine B if enabled)]
    A --> R[(Redis test)]
    B --> R
    A --> DB[(Database test)]
    B --> DB
~~~

### Shared Reuse Test

~~~text
1. Verify App A and App B have different instance IDs.
2. Clear the owned Redis test namespace; both L1 caches cold.
3. GET K through App A -> Redis MISS -> source load -> Redis SET.
4. GET K through App B -> Redis HIT -> no source load.
5. Restart App A only.
6. GET K through App A -> Redis HIT if key remains valid.
~~~

For Redis-only caches, omit the Caffeine checks. For hybrid, verify App B has a cold L1 and hits shared L2. Route HTTP directly to each app; never let a load balancer silently send both calls to A.

### Do Not Infer Exactly-Once from Sequential Tests

The test above proves **reuse after a key is written**. It does not prove that concurrent MISSes on A and B trigger only one loader. Separate concurrency tests are required.

## 31. Testing Local, Shared Redis, and Hybrid Invalidation

| Scenario | Local-Only | Redis-Only | Hybrid |
| --- | --- | --- | --- |
| Writer A commits P19 | Invalidate local A | DEL shared key | DEL L2 + invalidate all L1 |
| Reader B after commit | May still hold P18 | MISS/load P19 if DEL succeeded | May still hold L1 P18 |
| B offline during event | Local entry unchanged | Redis key updated if DEL succeeded | B L1 may be stale |
| Old loader finishes late | Can put P18 into A | Can SET P18 into Redis | Can stale-fill both tiers |
| Out-of-order events | Local watermark must be monotonic | Shared generation must be monotonic | Both tiers gated together |

### Barrier Test

1. App A reads source P18 and pauses before cache PUT.
2. App B commits P19 and invalidates per design.
3. Release A so it attempts PUT P18.
4. A request with `minVersion=19` must not return P18.
5. Check version/current pointer, Redis, and L1 state per topology.

A test that only checks Redis DEL returned 1 does not prove all local copies vanished or that late loaders cannot overwrite.

## 32. Testing Concurrency and Stampedes

### Local Caffeine

Use `cache.get(key, loader)` and barriers to run concurrent callers for the same key within **one JVM**. Verify loader count per Caffeine semantics, verify all callers receive the same version, and verify loader errors fan out properly. Add tests with multiple distinct keys to catch accidental global locking.

### Shared Redis

Two JVMs missing the same Redis key simultaneously can both load from the source. Test:

~~~text
Given Redis key K is absent.
Start 20 concurrent callers across App A and B.
Block source loader with a barrier.
Release source once.
Measure total loader executions across both JVMs.
Assert result/version and source load budget.
~~~

If cluster-wide single-loader execution is required, add dedicated distributed coordination. Otherwise, accept bounded duplicate loads within budget and verify source capacity. Never claim `sync=true` or Caffeine single-flight acts as a distributed lock.

### Wide-Key Miss Storm

A thousand distinct keys do not coalesce with one another. You need global source QPS/concurrency limiters, bounded queues, deadlines, and load shedding. Test total source loads across all instances, not just one pod's limiter.

## 33. Failure Matrix Testing

| Fault | Local Caffeine | Shared Redis | Hybrid |
| --- | --- | --- | --- |
| App restart | L1 cold, source load | Redis may stay warm | L1 cold, L2 may HIT |
| Redis timeout | N/A if local-only | Cache ERROR | Valid L1 HIT usable; L1 MISS sees L2 ERROR |
| Redis data loss | N/A | Cold shared cache | L2 cold, local L1 partially warm |
| Heap pressure | Caffeine eviction/GC | No direct heap-cache impact | L1 eviction/GC |
| Redis memory full | N/A | Eviction or write error | L2 PUT fails; L1 policy must be explicit |
| Source timeout | MISS with no value | MISS with no value | Both tiers miss |
| Lost invalidation event | Local stale | Shared DEL may have run | L1 stale despite fresh L2 |
| Serializer mismatch | No wire codec | Decode failure | L2 decode failure |

For each fault, assert:

- Cache errors never turn into business ABSENT/404.
- Stale values below required minVersion/hardDeadline are never served.
- Source fallback respects rate/concurrency/deadline budgets.
- Cache PUT/EVICT errors are classified separately.
- Recovery avoids retry storms or stale repopulation.
- Metrics accurately reflect L1/L2/source paths.

## 34. Controlled Benchmarking

A practical benchmark should run multiple trials with documented configurations:

~~~text
Warm-up: 2 minutes
Measurement: 5 minutes per configuration
Traffic: fixed 4,000 requests/s, same key distribution
Concurrency: bounded and recorded
Dataset: fixed synthetic snapshot
Runs: A source-only, B Caffeine, C Redis, D hybrid
Variants: warm, cold, L1 cold/L2 warm, Redis unavailable
~~~

This is an illustrative protocol; adjust durations and traffic safely. Benchmarks must not compare a run with cold JIT/DB against a warmed run. Use identical request replay/seeds and report medians across multiple runs alongside variance.

### Required Results

- API p50/p95/p99, throughput, and errors.
- L1/L2 hits/misses/errors, source loader calls, and SQL statements.
- DB CPU/IO/pool wait/locks and source concurrency.
- Caffeine heap/GC/evictions; Redis memory/evictions/command latency.
- Network bytes, serialization CPU, value size distribution.
- Stale/version rejects and read-your-writes correctness.
- Recovery behavior under cold cache or unavailable provider.

Never use JMH microbenchmarks to draw end-to-end conclusions about Redis networking or databases. JMH measures isolated in-process operations; system/load tests measure the full path.

## 35. Spring Cache Error Handling Must Be Per Operation

Spring Cache provides `CacheErrorHandler` for GET/PUT/EVICT/CLEAR failures. Policies should not swallow all exceptions uniformly:

| Operation | Example Error | Behavior to Evaluate |
| --- | --- | --- |
| GET | Redis timeout | Bounded source fallback or 503; classify CACHE_ERROR |
| GET | Deserialization failure | Reject entry/schema, reload or fail |
| PUT | Redis SET timeout | May return source value if best-effort |
| EVICT | Redis DEL timeout after DB commit | Durable retry/version gate/alert |
| CLEAR | Partial failure | Never report full clear succeeded |

### Why PUT and EVICT Differ

A successful source load with a failed cache PUT merely makes the next request reload; that is a performance concern. Conversely, a source commit of P19 with a failed cache EVICT can cause the next request to serve P18; that is a consistency risk. An "ignore all Redis exceptions" handler can mask stale reads.

### Fallback Guardrails

- Cluster-wide source rate/concurrency budget.
- Overall request deadline and retry budget.
- Bounded queues and load shedding.
- Separate metrics for GET/PUT/EVICT/CLEAR errors.
- Never turn network/serializer errors into ABSENT.
- Never serve stale values past hard deadline/minVersion.

For local-only Caffeine, Redis errors are absent from the path, though source failures and local evictions still need policies.

## 36. Architecture Decision Matrix by Requirements

| Primary Requirement | Local Caffeine | Shared Redis | Hybrid |
| --- | --- | --- | --- |
| Minimal HIT latency | Great fit | Network-dependent | L1 serves hot hits |
| Cross-pod sharing | Needs broadcast/reload | Good fit | L2 shares, L1 needs invalidation |
| Limited app heap | Can be tight | Reduces local object copies | Keeps L1 subset |
| Survive app restarts warm | L1 lost | L2 stays warm | L2 re-warms L1 |
| Strong freshness | Needs gates/invalidation | Needs gates/invalidation | Most complex |
| Source load protection | Per-pod local single-flight | Shared values, concurrent misses still possible | Needs local + distributed/global budget |
| Low infra overhead | Simpler | Needs Redis ops | Needs both |
| Complex value schemas | No wire serialization | Needs serializer/versioning | Needs serializer for L2 |

### Pragmatic Selection Rules

- Choose **Caffeine-only** when single-pod reuse is high, heap suffices, local staleness is acceptable, and source load across cold pods stays within budget.
- Choose **Redis-only** when cross-pod reuse matters, Redis network cost is acceptable, and the team operates Redis reliably.
- Choose **hybrid** when measurable L1 hot-hit gains and L2 cold-miss reductions outweigh invalidation complexity.
- Choose **no cache** when the source query is already cheap, reuse is low, freshness is too strict, or cache maintenance outweighs gains.

## 37. Case Study: 8-Pod Catalog

Assumed workload:

~~~text
Requests: 4,000/s
Instances: 8
Source query duration: 40ms
Database safe budget: 500 source loads/s
Caffeine L1 hit: 75%
Redis conditional hit: 80%
Product freshness window: 15s
~~~

### Local-Only

With \(h_1=0.75\):

\[
Q_{\mathrm{source,local}}
=4000(1-0.75)=1000\ \mathrm{loads/s}
\]

1,000/s exceeds the assumed 500/s safe budget if the full request distribution yields that hit ratio. Local-only may fail if pods receive distinct cold keys or warm the same keys independently.

### Redis-Only

Assuming Redis conditional hit \(h_2=0.80\):

\[
Q_{\mathrm{source,redis}}
=4000(1-0.80)=800\ \mathrm{loads/s}
\]

Still above the 500/s safe budget. Shared cache cuts source load, yet not enough; you need higher effective hits, source optimization, admission control, or workload adjustments.

### Hybrid

With \(h_1=0.75\), \(h_2=0.80\):

\[
Q_{\mathrm{source,hybrid}}
=4000(1-0.75)(1-0.80)=200\ \mathrm{loads/s}
\]

The model puts hybrid inside the assumed safe budget. Still, verify:

- Are L1/L2 hit rates measured with the right denominators?
- Does the 80% conditional Redis hit rate hold during pod restarts/traffic shifts?
- Are 200 source loads/s actual loader calls, or does each loader fan out multiple SQL statements?
- Does L1 invalidation guarantee the 15s stale window?
- Would a Redis outage or cold L2 push source loads above 500/s?
- Are memory/serialization/network costs justified?

### Never Decide on Multiplication Alone

Hybrid can work if benefits are measured and invalidation/reconciliation exist. Yet if real L1 hit rates are low or Redis latency is already small, Redis-only with optimized queries and a source budget can be simpler. Run all four benchmarks (A–D) plus cold/failure variants before committing.

## 38. Common Design Mistakes When Comparing

1. **Comparing warm local vs. cold Redis:** non-equivalent workloads.
2. **Measuring only one pod:** hides local cache duplication or cross-pod reuse.
3. **Treating CompositeCacheManager as L1/L2:** the abstraction does not build a cascading adapter automatically.
4. **Assuming shared Redis gives distributed single-flight:** simultaneous cold MISSes still load concurrently.
5. **Tracking only averages/hit rates:** hides p99 source misses.
6. **Ignoring serialization:** Redis HITs still spend CPU and bytes.
7. **Skipping invalidation:** long TTLs mask stale values.
8. **Caching null on every error:** turns timeouts into fake 404s.
9. **Omitting tenant/filter from keys:** fast HITs returning wrong data.
10. **Unbounded source fallback:** Redis outage cascades into DB collapse.
11. **Assuming Redis DEL clears all L1s:** local copies survive.
12. **Stale loader overwriting after DEL:** old data returns to cache.
13. **Sizing capacity by key count without payload size:** memory/GC/evictions overrun budgets.
14. **Ignoring rolling deployments:** two schemas/namespaces coexist.
15. **Treating cache as source of truth:** losing cache must remain recoverable from source.

## 39. Practice Exercises

### Exercise A — Compute Source Loads

Q=4,000 requests/s, Caffeine L1 hit 75%, Redis conditional hit 80%. Roughly how many source loads/s occur without retries/coalescing?

**Hint:** \(4000(1-.75)(1-.80)=200\) loads/s.

### Exercise B — Local Caffeine Across 8 Pods

App A warms key K; App B receives a request for K but B's cache is cold. Is Caffeine broken?

**Hint:** No. Two JVMs own two cache instances; B must load separately or use a shared L2.

### Exercise C — Shared Redis

App A wrote P18 to Redis. App B has a cold L1 and reads K. What happens?

**Hint:** A Redis HIT can return P18 without querying the source if key/value/version are valid.

### Exercise D — Two Pods MISS Simultaneously

A and B both encounter a Redis MISS at the exact same moment. Can two source loads occur?

**Hint:** Yes. A shared keyspace does not automatically enforce distributed single-flight.

### Exercise E — Redis Outage and Local HIT

Hybrid App A holds Caffeine P18 within its hard deadline; Redis is down; a request asks for minVersion=19. Should P18 be returned?

**Hint:** No. The version contract overrides cache availability.

### Exercise F — Local Invalidation

A writer on App A calls `cache.invalidate(K)`. App B has its own Caffeine cache. Does B lose the key automatically?

**Hint:** No; you need broadcast/reconciliation/version gates or TTL bounds.

### Exercise G — Redis DEL

Redis DEL succeeds. Does this prove every pod's Caffeine L1 dropped the key?

**Hint:** No. Redis cannot directly modify another JVM's heap.

### Exercise H — CompositeCacheManager

A CompositeCacheManager configures Caffeine followed by Redis. Does a Caffeine MISS automatically fall through to Redis?

**Hint:** No. An explicit adapter must perform cascading lookup/promotion.

### Exercise I — TTLs

Do Caffeine `expireAfterWrite` 60s and Redis TTL 60s expire at the exact same instant?

**Hint:** No. Each tier has its own clock/lifecycle; use freshness metadata/generations and never reset age on promotion.

### Exercise J — Negative Cache

A Redis GET timeout is mapped to `Optional.empty()` and cached for 30s. What is wrong?

**Hint:** A timeout is a CACHE_ERROR, not a source-confirmed ABSENT.

### Exercise K — Source Read Succeeds, Redis SET Fails

Can the source value still be returned?

**Hint:** Yes for a best-effort cache if policy allows; track PUT errors and avoid infinite retries.

### Exercise L — Source Commits, Redis DEL Fails

Can this be ignored like a SET failure?

**Hint:** Not by default. Stale values may continue to be served; use outbox/version gates/reconciliation.

### Exercise M — Caffeine Single-Flight

100 requests for the same key on App A coalesce. Does that guarantee App B won't call the source?

**Hint:** No. Single-flight applies only inside App A's cache instance.

### Exercise N — Wide-Key Storm

1,000 distinct keys MISS concurrently; per-key single-flight is active. Can the DB still overload?

**Hint:** Yes. A global source QPS/concurrency budget is required.

### Exercise O — Source Version

Cache holds P18 within TTL; a request requires minVersion=19. Can P18 be returned because it is a cache HIT?

**Hint:** No. The version gate rejects the stale entry.

### Exercise P — Mutable Cached Value

A caller modifies an object returned from Caffeine; the next caller sees the mutated object. What must be done?

**Hint:** Cache immutable DTOs, perform defensive copies, or enforce serialization boundaries; test mutation isolation.

### Exercise Q — Key Encoding

A key concatenates tenant and locale with a delimiter that inputs can also contain. What is the risk?

**Hint:** Delimiter collision; use versioned canonical length-prefixed encoding and test uniqueness.

### Exercise R — Redis Serializer

Redis GET returns bytes, but deserialization fails. Should it be treated as a MISS and return 404?

**Hint:** No. That is a cache value/schema error; reject/reload per policy, not domain ABSENT.

### Exercise S — Caffeine Capacity

Each pod retains 100,000 entries across 8 pods. Can the total quota be considered 100,000?

**Hint:** No. Each JVM has its own capacity; aggregate footprint can approach 8×.

### Exercise T — Redis Memory

Shared Redis shows a 90% hit rate, yet evictions and OOMs are rising. Can you declare the cache healthy?

**Hint:** No. Hit rate must be weighed against memory, write failures, networking, source fallback, and correctness.

### Exercise U — Benchmarking

Local runs warm for 5 minutes; Redis runs cold for 5 minutes. Is the comparison valid?

**Hint:** No; use identical warm/cold states, datasets, traffic mixes, and measurement windows.

### Exercise V — Hybrid Trade-Off

Redis-only p95 is 4ms; hybrid p95 is 1ms, yet stale invalidation bugs rise and GC pauses spike. Should hybrid be chosen automatically?

**Hint:** No. Evaluate correctness, total cost, p99, memory/GC, and invalidation complexity.

### Exercise W — Read-Your-Writes

An update returns version 19; the immediately following request hits pod B and reads Caffeine P18. What contract is needed?

**Hint:** minVersion/source watermark or strong invalidation/reconciliation; never rely solely on TTL.

### Exercise X — Redis Across Restarts

App A/B restart while Redis stays warm. How does this differ from Caffeine-only?

**Hint:** Shared Redis entries can be reused after app restarts; local-only must re-warm each JVM.

### Exercise Y — Final Decision

Source query takes 5ms, single pod, data needs immediate freshness, expected hit rate is 20%. Should Redis be added?

**Hint:** Usually unjustified; evaluate total cost and complexity first—keeping the source path simple may be better.

### Exercise Z — Complete Cache Loss

Redis keyspace is cold while 8 pods receive 4,000 requests/s. What must be in place before production?

**Hint:** Measured source capacity, global rate/concurrency budget, bounded queues/deadlines, load shedding, selective warm-up, observability, and correctness tests.

## 40. Pre-Production Architecture Review Checklist

### Workload and Goals

- [ ] Request rate, concurrency, hot/cold key distribution, and tenant skew documented.
- [ ] Source query cost, DB QPS budget, and query fan-out/statement counts documented.
- [ ] Freshness window, read-your-writes, and authorization requirements defined.
- [ ] API p50/p95/p99 SLOs and source fallback/degraded-mode contracts defined.
- [ ] Source-only baseline measured on a representative dataset.

### Local Caffeine

- [ ] Cache keys include required tenant/filter/locale/version fields.
- [ ] Values are immutable or defensively copied.
- [ ] TTL/expiry and maximumSize/maximumWeight fit the heap budget.
- [ ] Retained heap, allocation rate, GC pauses, and evictions measured.
- [ ] Team recognizes each JVM owns a separate cache instance/capacity.
- [ ] Invalidation/version strategy handles writes from other pods.
- [ ] Local single-flight is not mistaken for distributed coordination.
- [ ] Cold starts/rolling restarts stay within the source budget.

### Shared Redis

- [ ] Key namespace/schema version is explicit and collision-free across apps/tenants.
- [ ] Key/value serializers are compatible with a migration/rolling-deploy plan.
- [ ] TTL, maxmemory, eviction policy, and memory headroom verified.
- [ ] Network latency, connection pools, timeouts/retries, and Redis failover measured.
- [ ] GET MISS distinguished from GET ERROR/deserialization error.
- [ ] PUT failures and EVICT failures have separate policies.
- [ ] Source fallback enforces a global rate/concurrency/queue budget.
- [ ] Redis is not treated as source of truth when used purely as cache.

### Hybrid L1/L2

- [ ] An explicit adapter executes Caffeine → Redis → source; no reliance on CompositeCacheManager assumptions.
- [ ] L2 promotion preserves loadedAt/sourceVersion/hardDeadline.
- [ ] Redis DEL is not assumed to invalidate all Caffeine L1s automatically.
- [ ] Broadcast/outbox/reconciliation or version gates protect L1.
- [ ] Tests cover late loaders publishing after invalidation.
- [ ] L1 hit, L2 conditional hit, and source loads measured with exact denominators.
- [ ] Combined L1 and Redis L2 memory/GC stay within budget.

### Correctness and Resilience

- [ ] Source timeouts are never cached as ABSENT/empty results.
- [ ] Negative caching applies only when the source confirms absence.
- [ ] Read-your-writes/minVersion never returns older versions.
- [ ] Authorization executes before cache HIT when required.
- [ ] Both hot-key and wide-key miss storms tested.
- [ ] Redis unavailable/cold and JVM restarts have bounded fallbacks.
- [ ] Out-of-order/lost invalidation events have reconciliation.
- [ ] Cache loss cannot overload the DB; warm-ups have rate/priority/deadline limits.
- [ ] Rollback/disabling cache does not cause an unbounded all-MISS storm.

### Measurement and Decision

- [ ] Identical workload run across source-only, Caffeine, Redis, and hybrid.
- [ ] Identical warm/cold states, dataset, concurrency, and measurement windows.
- [ ] Measured p50/p95/p99 by path, source QPS, DB CPU/IO/pool waits.
- [ ] Measured serialization/network, memory, GC, Redis evictions, and invalidation traffic.
- [ ] Two independent JVMs used to verify shared cache/cross-pod behavior.
- [ ] Real Redis integration tests; failover tests included if production uses Sentinel/Cluster.
- [ ] Canary, source-budget guardrails, and rollback path ready.
- [ ] ADR records provider rationale, alternatives, risks, and review triggers.

## 41. Runbook When Cache Misses Expectations

### If Caffeine Hit Rate Is Low

1. Check key cardinality and per-pod traffic distribution.
2. Check whether load balancing skews traffic or keys to certain instances.
3. Check TTL/eviction/capacity and value weights.
4. Measure source query cost; if cheap, caching may be unnecessary.
5. If cross-pod reuse is needed, benchmark shared Redis before adding tiers.

### If Redis Hit Rate Is Low

1. Separate Redis MISS from GET ERROR/serializer errors.
2. Check key canonicalization, namespace, TTL, and evictions.
3. Check whether all app instances share the exact same key/value schema.
4. Check whether the workload has real reuse or mostly unique keys.
5. Measure source fallback and Redis command latency.

### If Stale Reads Appear

1. Record value sourceVersion/loadedAt and request minVersion.
2. Identify whether staleness came from L1, L2, replica lag, or an old loader.
3. Check after-commit invalidation/outbox delivery and consumer lag.
4. Check generation/fencing and races between source reads and cache PUTs.
5. Temporarily fail closed or bypass cache per contract; never merely raise TTLs.

### If a Redis Outage Overloads the DB

1. Activate source bulkheads/rate limits and bounded queues.
2. Pause non-essential warm jobs/retries.
3. Use L1 stale entries only if hardDeadline/permissions/freshness allow.
4. Return bounded 503s for traffic exceeding capacity.
5. Recover Redis, warm hot keys within budget, and watch p99/source QPS until stable.

## 42. Summary

**Local cache-aside with Caffeine** and **shared Redis cache** implement the same pattern of checking cache before loading from the source on MISS, yet differ in where values live and how broadly they are shared. Caffeine delivers in-process HITs with minimal networking/serialization and simplicity for a single JVM; in exchange, each pod maintains an independent heap cache, warms separately, and needs cross-instance invalidation or version gates. Redis shares entries across pods and avoids repeated source loads once one pod warms; in exchange, every remote HIT pays network/codec costs and depends on Redis memory, availability, topology, and operations.

**Hybrid Caffeine L1 + Redis L2** combines local latency with shared reuse, yet creates more copies and raises invalidation, versioning, capacity, and failure-handling complexity. `CompositeCacheManager` does not automatically build an L1/L2 pipeline; an explicit adapter is needed. Nor is local single-flight distributed single-flight; shared Redis does not stop multiple pods from loading a cold key concurrently.

Base your decision on **workloads and apples-to-apples measurements**: source-only, Caffeine, Redis, hybrid; warm/cold; p50/p95/p99; L1/L2 conditional hits; actual source executions; DB QPS/pool/CPU/IO; heap/GC; Redis memory/network/serialization; invalidation lag and stale reads. At the same time, verify the source budget when Redis is lost or all pods are cold, because a high hit rate can disguise an unsustainable fallback path.

Choose Caffeine when local reuse and heap budgets fit; choose Redis when cross-pod reuse justifies operational cost; choose hybrid when measurable L1 gains outweigh consistency and operational complexity; and skip caching when the source is already fast or reuse is low. Regardless of choice, **the source remains authoritative**, and the cache is only a copy bounded by age and version.

**Final principle:** a good cache does more than make HITs fast; it returns correct values, provides safe MISS/ERROR paths, offers verifiable invalidation, keeps memory within budget, and keeps the system alive when the cache is cold or lost. Pick the provider after understanding those constraints, not by technology hype.
