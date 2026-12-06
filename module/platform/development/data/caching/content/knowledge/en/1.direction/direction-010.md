# Learning Roadmap from Simple Caching to Multi-Layer Systems

## 1. Why Learn Caching Layer by Layer?

Caching retains previously computed or fetched results so subsequent accesses are faster and make fewer calls to the data source. In a backend system, a cache can live inside the application process (Caffeine), in a shared service across instances (Redis), or combine into multiple layers. Each layer adds speed, yet raises new questions: is the data still accurate, how stale may it be, when must it be deleted, and what happens if the cache disconnects?

The **DATA_CACHING** module roadmap progresses from an uncached query to **L1 Caffeine → L2 Redis → data source**. The overarching focus is **reducing latency and data-source load within acceptable bounds of correctness, freshness, and capacity**. Learners will practice designing cache keys, TTL, eviction, invalidation, cache stampede prevention, distributed caching, Spring Cache integration, and operational measurement.

We use a running scenario: an API `GET /api/products/{id}/summary` returning `ProductSummary(id, name, category)` from the database. Product names and categories can tolerate brief update lag; **prices, inventory, access permissions, or data with strict consistency requirements** must be evaluated under separate policies rather than blindly applying this example's TTL.

After this lesson, you should know when to use each cache layer, how to choose keys and TTL, describe safe read/write flows, handle concurrent load, and verify a cache setup using real metrics.

## 2. Concept Map Before Starting

| Concept | Operational Meaning | Question to Answer |
| --- | --- | --- |
| **Hit / miss** | Lookup finds / fails to find a usable value in cache | Do hits genuinely reduce response time and DB load? |
| **Cache key** | Exact identifier of a cached data variant | Does it include tenant, ID, locale, data type, or version? |
| **TTL / expiration** | Time or condition after which an entry becomes invalid | After how long is stale data unacceptable? |
| **Eviction** | Cache drops entries to free resources, usually due to capacity limits | When memory fills up, which entries get pushed out? |
| **Invalidation** | Proactively invalidating entries when origin data changes | Who emits the signal, when, and to which instances? |
| **Stampede** | Many concurrent requests reload a newly missed or expired key together | Could one hot key trigger a DB load flood? |
| **L1 / L2** | Cache close to the app / cache shared across instances | Does trading for L1 speed increase stale-data risk? |

Clearly distinguish three easily confused operations:

- **Expiration**: an entry expires automatically per TTL or time policy; memory is not necessarily freed at the exact expiration instant.
- **Eviction**: an entry is dropped due to resource policies, such as hitting entry-count or memory limits.
- **Invalidation**: the application proactively deletes or marks a key invalid due to business changes, even before TTL expires.

**Cache-aside** is our primary learning pattern: the application reads the cache; on a miss, it queries the origin and writes the result back to the cache. On updates, it writes to the data source first, then invalidates the cache under a clear policy. Later you can compare this with read-through, write-through, and write-behind; those patterns differ in who is responsible for loading or writing data. Write-behind writes to the origin asynchronously, so it should not be used casually for data requiring confirmed durable persistence.

## 3. Overall Practice Roadmap

| Stage | Environment, Technique | Practical Deliverable | Gate to Advance |
| --- | --- | --- | --- |
| **0. Baseline** | API reading DB directly | Latency, DB QPS, and error-rate dataset | Know where the system is slow |
| **1. Local cache** | Spring Cache + Caffeine | Cache-aside for `ProductSummary` | Correct hits/misses, bounded memory |
| **2. Freshness & keys** | Context-aware keys, TTL, invalidation | Updates never return stale data beyond bounds | Data contract and update tests exist |
| **3. Distributed cache** | Redis + Spring Cache | Multiple instances share cache | Requests across two instances share L2 |
| **4. Concurrency resilience** | Single-flight, TTL jitter, locks when needed | Origin protected against hot keys | Miss bursts do not cause uncontrolled duplicate queries |
| **5. Multi-layer** | L1 Caffeine + L2 Redis + DB | Read/write flow, invalidation sync | Understand cross-instance consistency risks |
| **6. Operations** | Metrics, fault tests, load tests | Before/after report and runbook | Prove benefit and know when to roll back |

Do not add layers just because Redis or Caffeine is available. Advance to the next stage only after the costs and limits of the previous stage have been measured or observed.

## 4. Stage 0 — Measuring the System Without Caching

Keep the initial read path: **request → application → DB → application → response**. Generate a test dataset containing both frequently accessed and rarely accessed products. Replay the exact same load script in later measurements—for example, 1,000 IDs with access skewed toward 20% popular IDs.

Collect at minimum:

1. **End-to-end latency**: API p50, p95, p99, and throughput; do not measure only DB query duration.
2. **Origin load**: DB reads/second, query latency, CPU, and connection pool usage.
3. **Correctness**: results after modifying origin data, and acceptable staleness limits per data type.
4. **Resources**: per-instance RAM, error rate, and timeouts.

Hypothetical example: an API handles 1,000 requests/second and every request calls the DB, so the origin sees roughly 1,000 reads/second. If cache layers later achieve a combined 90% hit ratio, reads from cache misses drop to around 100/second **assuming no background refresh traffic and no stampede effect**. This is an estimate for forming hypotheses, not a substitute for measurement.

**Lab exercise:** save baseline metrics, latency-over-time charts, and load configuration. If p95 stems primarily from another network service or CPU processing, caching DB results may not improve p95 as expected.

## 5. Stage 1 — Mastering Local Caching with Caffeine

Caffeine is an in-memory cache inside **each** JVM process. It typically provides very low read latency, avoids network round trips, and fits read-heavy, infrequently changing data. In return, across multiple deployed instances, each instance keeps a separate copy, and restarts wipe cached data.

To run the Spring Boot example, declare two dependencies in Gradle:

~~~kotlin
implementation("org.springframework.boot:spring-boot-starter-cache")
implementation("com.github.ben-manes.caffeine:caffeine")
~~~

Create a `CacheManager` for a specific cache name:

~~~java
@Configuration
@EnableCaching
public class LocalCacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummary");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats());
        return manager;
    }
}
~~~

The application queries the DB when the result is absent from the cache:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductSummary findSummary(Long id) {
        return repository.findById(id)
            .map(p -> new ProductSummary(
                p.getId(), p.getName(), p.getCategory()))
            .orElse(null);
    }
}
~~~

Imports, entity/repository code, and the `ProductSummary` definition are omitted to focus on caching. `#p0` is the first parameter; `unless` avoids storing `null` for this example. Spring Cache works via proxies: calling `findSummary()` from another method **inside the same object** can bypass the `@Cacheable` interceptor. Call through the Spring-managed bean when testing cache behavior.

What to verify experimentally:

- The first call for an uncached ID is a **miss** and reads the DB; the next call with the same key is a **hit**.
- After `expireAfterWrite(Duration.ofMinutes(2))`, the entry is no longer valid; the next read must reload. `expireAfterAccess` is a different policy: entries are renewed on access and can survive indefinitely while the key stays hot.
- `maximumSize(10_000)` bounds entry count via Caffeine's capacity estimation policy; entry count and byte footprint are not strictly equivalent. Inspect heap, object size, and eviction statistics.
- With three instances, a hit on instance A does not mean instance B will also hit.

**Completion criteria:** prove via a repository query counter that two reads of the same key perform only one DB read while the cache is valid; verify expiration, eviction, and restart behavior.

## 6. Stage 2 — Designing Keys, TTL, and Invalidation

### 6.1. Defining What a Key Represents

For multi-tenant and multi-language APIs, using only `productId` as the key can return another tenant's or language's data. Example logical key:

~~~text
product-summary:v1:tenant:acme:locale:vi-VN:id:42
~~~

Rule: **two requests may share a key only if they can share the exact same result**. Therefore account for tenant, ID, locale, currency, access permissions, and filter parameters whenever they alter the response. Never put access tokens, passwords, or raw personal info into keys. The `v1` prefix enables controlled schema/serialization changes. In Spring Cache, default Redis keys typically take the form `cacheName::key`; using a custom convention requires configuring a key generator or prefix accordingly.

If keys depend on both tenant and ID, the annotation could change to `key = "#p0 + ':' + #p1"` with method signature `findSummary(String tenantId, Long id)`. Keep formatting consistent across both read and invalidation paths.

### 6.2. Defining Freshness by Business Contract

| Data | Illustrative Decision | Reason |
| --- | --- | --- |
| Public product name/category | 2-minute TTL, evict on edit | Tolerates brief staleness if cache misses or event is lost |
| Rarely changing recommendation lists | 10-minute TTL, capacity limit | Optimizes heavy reads, tolerates slower refreshes |
| Promotional price, stock count | Very short TTL or skip cache, dedicated update mechanism | Wrong data easily leads to faulty business decisions |
| Resource access permissions | Check at trusted origin per security rules | Delayed permission revocation can leak data |

These TTLs are **inputs for experimentation**, not universal standards for every product. Long TTLs increase hit rate but extend stale serving windows; short TTLs shrink stale windows but increase misses.

### 6.3. When Origin Data Changes

With cache-aside, the desired workflow is:

1. Write origin data inside a transaction.
2. After the transaction **commits successfully**, publish a `ProductChanged(id)` event.
3. The listener invalidates the corresponding key; the next request loads fresh data.

Inside one JVM, you can use `@TransactionalEventListener(phase = AFTER_COMMIT)` and `Cache.evict(id)`. This only handles the cache of the specific instance receiving the event. Beware of races: request R reads an old version from the DB, transaction U updates and evicts, and then R writes the old value into the cache. **Post-commit eviction does not eliminate this race on its own**; when high accuracy is required, combine data versioning, version checks when writing to cache, or choose not to cache that field.

**Completion criteria:** write tests for create, update, delete, tenant-scoped keys, TTL expiration, and concurrent read/write requests; clearly state the maximum acceptable staleness in the design.

## 7. Stage 3 — Moving Cache to Redis Across Multiple Instances

When running multiple application replicas, Redis provides a **shared** cache so instance A can warm an entry and instance B can reuse it. In return, every Redis hit incurs a network round trip, serialization, timeouts, and Redis resource bounds.

Switch Spring Cache to Redis with the dependency:

~~~kotlin
implementation("org.springframework.boot:spring-boot-starter-data-redis")
~~~

Example Spring Boot config (applies once the custom Caffeine `CacheManager` bean from Stage 1 is removed or isolated by profile):

~~~yaml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 120s
      cache-null-values: false
  data:
    redis:
      host: localhost
      port: 6379
~~~

Keep `@EnableCaching` and `@Cacheable` on the service. With this config, Spring Boot auto-configures `RedisCacheManager` so instances share Redis. In production systems, configure an appropriate **serializer** instead of relying on default serialization, add environment/app prefixes, protect connections, and plan value format upgrades.

Mandatory experiments:

- Run two instances sharing Redis. Read a key on A, then on B; observe whether B avoids querying the DB.
- Measure Redis hit p50/p95 and compare against Caffeine hits. Redis is a network hop; do not assume local-RAM speed.
- Shut down Redis in a controlled test to verify timeouts, circuit breakers, and **rate-limited fallback to the DB**. If every request floods the DB when Redis fails, the cache becomes an outage amplifier.
- Set Redis RAM limits and `maxmemory-policy` to fit the use case. For pure caching, eviction can make sense; for Redis holding data that must not be lost, do not pick eviction casually.

Redis shares data better than local caching, yet **TTL does not guarantee accuracy between updates**. You still need invalidation/versioning and access controls over what instances share.

## 8. Stage 4 — Preventing Cache Stampedes

Suppose a very hot product's TTL just expired. 500 concurrent requests all miss; if all 500 query the DB and rewrite the same key, origin load surges. In distributed caches, this can occur across multiple instances.

Apply mitigations in order from simple to complex:

1. **Per-key single-flight within an instance**: only one thread loads the value; other threads wait for the result. `@Cacheable(sync = true)` can help depending on the `Cache` implementation, yet **must not be assumed to act as a cluster-wide lock**. Spring Cache's `sync = true` also cannot be combined with `unless` on the same annotation; adjust the Stage 1 example when testing.
2. **TTL jitter**: add small random variation to each key's TTL so batches of keys do not expire simultaneously. For instance, target a 120-second TTL varying around that mark per policy; the static cache-wide TTL in Stage 3 does not do this automatically.
3. **Bound origin load**: timeouts, bulkheads, rate limits, and appropriate fallbacks. Where staleness is tolerable, consider returning the old value while one worker refreshes (stale-while-revalidate), while blocking stale usage past business limits.
4. **Distributed coordination only when truly needed**: elect one instance to load data using a per-key lock/lease, such as Redis `SET key token NX PX ttl`. The lock must have a TTL, an owner token, and atomic token-checking release; never blindly `DEL` a lock without verifying ownership. A lock expiring while work still runs can let two loaders run concurrently; if correctness depends on the lock, add versioning/fencing.

**Test exercise:** delete a hot key, concurrently send 200 requests across three instances, and measure actual DB calls. Compare before/after single-flight, then test slow Redis and a failing refresh worker. Success means DB queries for a miss wave drop sharply and load limits hold when coordination fails.

## 9. Stage 5 — Combining L1 Caffeine and L2 Redis

Once measurements show that a large share of requests repeat on the same instance, L1 can trim both latency and Redis traffic. Read flow:

~~~mermaid
flowchart LR
    Client[Client] --> API[Application]
    API --> L1[L1: Per-instance Caffeine]
    L1 -- "miss" --> L2[L2: Shared Redis]
    L2 -- "miss" --> DB[(DB: Data source)]
    DB -- "populate" --> L2
    L2 -- "populate" --> L1
~~~

Multi-layer cache-aside pseudocode:

~~~text
getProduct(key):
    value = L1.getIfPresent(key)
    if value exists: return value

    value = L2.get(key)
    if value exists:
        L1.put(key, value, ttl <= L2.remainingTtl(key))
        return value

    value = DB.load(key)
    if value exists:
        L2.put(key, value, ttl = 120s)
        L1.put(key, value, ttl = 15s)
    return value
~~~

This snippet is **pseudocode**, omitting atomic operations and error handling to highlight read order. When L1 receives a value from L2, do not grant L1 a new lifetime longer than L2's **remaining TTL** when freshness rules require it. If L2 expires while L1 keeps the value, the app can extend stale usage unexpectedly. Real implementations must explicitly handle `null` data, serialization, per-layer failures, and concurrent loads.

Suggested starting configuration **for experimentation**: L1 max 10,000 entries, 15-second TTL; L2 120-second TTL with measured RAM/eviction limits. Choose TTLs based on each data type's stale tolerance rather than assuming 15/120 seconds suits every environment.

### Multi-Layer Consistency Challenge

Suppose both A and B hold `product:42` in L1. After A updates the DB and deletes the Redis key, **B's L1 still holds the old value**. Deleting L2 does not automatically clear every L1.

Handling approaches, from fewest to strictest requirements:

- **Very short L1 TTL with bounded stale acceptance**: simple, fits data allowed to lag a few seconds.
- **Broadcast invalidation events to all instances** after commit: each instance clears its L1 key; L2 is also evicted. Redis Pub/Sub delivers fast, yet drops messages when subscribers are offline, so fallback TTL is required. For replay or guaranteed delivery, use durable events and idempotent handlers.
- **Embed data version/revision** in the key or cached value and verify before using or rewriting; resolves stale reads finishing after an invalidation. Must identify where versions live and fetch/verify them without erasing caching benefits.
- **Skip L1 for critical data** if freshness and invalidation guarantees cannot be proven.

Spring's `CompositeCacheManager` picks whichever cache manager owns a cache name; **by itself it does not build an L1 → L2 → DB read-through mechanism**. For true multi-layer caching, build a cache adapter/service coordinating both layers, or use a supporting library and explicitly verify invalidation, TTL, and error behavior. Do not assume registering two `CacheManager` beans creates a two-tier architecture.

### Write Path Sketch

~~~text
updateProduct(id, newValue):
    DB.commit(newValue)
    publish ProductChanged(id, revision)
    L2.invalidate(key)
    each L1.invalidate(key) on event
~~~

This sequence expresses business intent, **not an atomic transaction across DB, Redis, and all JVMs**. Account for dropped events, L2 delete failures, delayed listeners, in-flight stale reads, and stale writes overwriting after events. One solution combines a durable outbox/event with revisioned keys and TTL bounds; if strict read-after-write is required, read from the trusted source rather than relying on pure cache-aside.

## 10. Stage 6 — Measuring, Fault Testing, and Deciding Whether to Keep Multiple Layers

A good cache setup is judged by **whole-system results**, not just hit rate. Run identical key distributions, concurrency, dataset size, and long enough durations (both cold and warm) across four scenarios: **no cache**, **Caffeine only**, **Redis only**, and **L1 + L2**.

| Measurement Group | Metrics to Watch | Interpretation |
| --- | --- | --- |
| User performance | API p50/p95/p99, throughput | Did caching actually make real requests faster? |
| Cache efficiency | L1 hit/miss, L2 hit/miss **over requests reaching L2**, load time | Separate per-layer hit rates and miss costs |
| Origin load | DB read QPS, query latency, connection pool | Did origin queries drop or merely bunch into bursts? |
| Resources | JVM heap/GC, Redis memory, evictions, network | Is the cost of maintaining the cache acceptable? |
| Freshness & correctness | Returned value age, post-update stale reads, permission bugs | Do TTL and invalidation honor the data contract? |
| Fault tolerance | Redis timeouts, fallback QPS, cold/restart errors | Can a cache outage take down the data source? |

Hit rate for a single layer:

~~~text
hit_rate = hits / (hits + misses)
~~~

In a two-layer system, if the API receives 1,000 requests/second with **60% L1 hits** and **75% L2 hits on the remaining 400 requests**, the DB receives about `1,000 × (1 − 0.60) × (1 − 0.75) = 100` reads/second, excluding concurrency, background refreshes, and retries. Never add 60% and 75% directly to report an aggregate hit rate; in this example, the DB avoidance rate is 90%.

**Capstone lab:** run load tests from 1 to 3 instances; grow the key set and update rate; track p95/p99, DB QPS, heap, Redis memory, stale reads, and duplicate queries on hot-key expiration. Inject one Redis outage and one dropped invalidation listener. Write a report stating configs, results, acceptance thresholds, and the decision to keep or drop L1.

## 11. Common Design Pitfalls

| Symptom | Cause to Check | How to Proceed |
| --- | --- | --- |
| Cached data leaks across users | Key lacks tenant/permission/context | Redefine data-sharing boundaries; test isolation |
| High hit rate yet slow p95 | Remaining misses or other heavy processing steps | Split hit/miss latency and inspect end-to-end traces |
| DB overloaded whenever TTL expires | Hot-key stampede, synchronized TTLs | Single-flight, jitter, throttle origin queries |
| Data changes yet other instances stay stale | Invalidation only affects local L1 | Design multi-instance events/fallback TTL and test updates |
| Redis RAM keeps growing | Missing TTL/budget or high-cardinality keys | Bound keys, TTL, capacity, eviction, and monitor memory |
| DB also fails after Redis outage | Unbounded fallback of all requests | Short timeouts, bulkheads, circuit breakers, controlled load shedding |
| Cache overwrites fresh data with old data | Race between miss load and update | Versioning/fencing or skip cache for strict consistency |
| Local cache hits never occur | Self-invocation, unproxied bean | Verify `@Cacheable` call sites go through Spring proxy |

## 12. Mini Capstone and Self-Evaluation Criteria

Build a product service with **two APIs**: `GET /products/{id}/summary` and `PATCH /products/{id}/name`; run at least two instances. Deliverables should include:

1. **Data contract**: which fields are cacheable, key components, max staleness, TTL, and invalidation rules.
2. **Three toggleable configs**: Caffeine, Redis, two-layer; tested with the same hit/miss, update, and delete suite.
3. **Concurrency scenarios**: hot-key expiration, update during a miss, multiple instances, Redis disconnect, and cold cache after restart.
4. **Measurement report**: baseline vs. each option; p50/p95/p99, DB QPS, memory, stale rate, and concurrent reloads per key.
5. **Architecture decision**: explain why the chosen layer count is necessary, added costs, and conditions to disable caching if correctness can no longer be guaranteed.

Self-check with four questions: **Does the cache key capture full context? How much staleness is acceptable at most? Who removes old values after updates? If 100 requests miss simultaneously or Redis breaks, how does the DB handle the load?** If you cannot answer these through design and testing, do not treat the caching system as complete.

**Next steps:** begin with Stages 0 and 1 to grasp hit/miss fundamentals; add TTL/invalidation and then Redis only when business scenarios and data demand it. Only later combine layers, verify consistency, and use metrics to decide the production approach.
