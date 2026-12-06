# Simulating Redis Failure and Protecting the Database from Overload

## 1. Lab Objective

In **DATA_CACHING**, caching helps **reduce latency and data source load** while controlling **correctness, freshness, and capacity**. This lab simulates a common incident: Redis becomes unable to serve requests, the application switches to reading the database, and the database itself overloads under the traffic previously absorbed by the cache.

You will practice designing and operating an end-to-end scenario covering:

- Recognizing that Redis **ERROR/TIMEOUT** differs from a cache **MISS**.
- Computing database load when cache protection drops and predicting the overload point.
- Protecting the database using **bulkheads, concurrency limits, rate limits, circuit breakers, deadlines, and load shedding**.
- Handling cache stampedes/thundering herds when Redis recovers or keys expire together.
- Preserving **tenant scope, source versions, invalidation, and stale-data budgets** with Caffeine L1 + Redis L2.
- Recovering step-by-step, warming hot keys within budgets, and re-measuring SLOs.
- Practicing fault scenarios using isolated test harnesses/proxies without breaking shared caches.

This is a **guided simulation**. Numbers, thresholds, metric names, Java snippets, and topologies are training fixtures; measure and calibrate against your real system before production deployment.

## 2. Desired Outcomes

After this lesson, you will be able to:

1. Distinguish unresponsive Redis, Redis MISS, and source `NOT_FOUND`.
2. Calculate source QPS from HIT rates, traffic, and retry/coalescing multipliers.
3. Enforce DB concurrency and rate caps during cache outages.
4. Explain why unbounded fallback turns a Redis outage into a DB outage.
5. Choose stale/bypass/fail-fast policies per data class.
6. Use local Caffeine safely while understanding each JVM holds an independent copy.
7. Configure Spring Cache/Redis cache managers with explicit TTLs, error handling, and key scopes.
8. Detect stampedes, hot keys, TTL waves, connection pool exhaustion, and source saturation.
9. Restore Redis and ramp traffic gradually without triggering a cold-cache storm.
10. Define incident exit criteria backed by API, Redis, database, and freshness metrics.

## 3. Simulated System Context

A catalog service runs 8 Spring Boot replicas. APIs read product details and popular lists. Each replica owns Caffeine L1; shared Redis acts as L2; PostgreSQL is the authoritative source.

~~~mermaid
flowchart TD
    U["Clients / API Gateway"] --> A["8 Spring Boot replicas"]
    A --> L1{"Caffeine L1 per JVM"}
    L1 -->|"HIT"| R["Response"]
    L1 -->|"MISS"| L2{"Redis L2 shared"}
    L2 -->|"HIT"| F["Fill L1 with bounded TTL"]
    F --> R
    L2 -->|"MISS"| DB["PostgreSQL source"]
    L2 -->|"ERROR/TIMEOUT"| G{"Fallback policy"}
    G -->|"Permit + deadline"| DB
    G -->|"No permit / unsafe stale"| S["Fail fast / load shed"]
    DB --> P["Version-guarded cache fill"]
    P --> L2
    P --> L1
    W["Product update transaction"] --> DB
    DB --> O["Outbox / after-commit invalidation"]
    O --> L2
    O --> A
~~~

**Role of each layer:**

| Component | Responsibility | Limitation |
| --- | --- | --- |
| Caffeine L1 | Cuts Redis round trips inside the same JVM | Each replica has its own copy and TTL |
| Redis L2 | Shared cache across replicas | Can time out, fail over, evict, or disconnect |
| PostgreSQL | Authoritative data source | Finite connection/QPS/CPU budget |
| API gateway | Inbound deadlines, admission, and rate limits | Does not replace client-side source bulkheads |
| Outbox/event consumer | Emits invalidations after commit | Has delivery lag/retries; non-atomic across L1s |
| Metrics/tracing | Shows impact and recovery progress | Must separate HIT/MISS/ERROR and avoid PII labels |

**Critical assumption:** the cache is a regenerable copy. A Redis outage does not lose authoritative data in PostgreSQL. If the app uses Redis for distributed locks, sessions, queues, or authoritative state, that is a separate incident requiring its own runbook.

## 4. Pre-Incident Workload and Baseline

Use these assumed numbers for calculations:

| Metric | Baseline |
| --- | ---: |
| API read traffic | 8,000 requests/s |
| Caffeine L1 HIT on total requests | 70% |
| Redis L2 HIT on remaining requests reaching L2 | 75% |
| Source DB read QPS | 600 reads/s (approx.) |
| DB safe read budget | 1,200 reads/s |
| DB connection pool for read path | 120 connections |
| Average source query duration | 40 ms |
| API target p95 | 150 ms |
| API target p99 | 300 ms |
| Source read deadline | 120 ms |
| Redis operation budget | 35 ms |
| Cache value TTL | 5 minutes (example) |

Effective combined HIT across both tiers:

\[
h=0.70+(1-0.70)\times0.75=0.925=92.5\%.
\]

Requests reaching the DB in the simple model:

\[
Q_{\mathrm{DB}}=8000\times(1-0.925)=600\ \mathrm{reads/s}.
\]

The 1,200 reads/s DB safe budget leaves room for other workloads, writes, and variance; **it does not mean all 1,200 QPS belong exclusively to cache fallback**.

To prevent confusion, always specify the denominator:
- L1 HIT / all API reads.
- L2 HIT / requests that missed L1 and actually called Redis.
- Effective HIT / all API reads.
- Source load QPS / actual queries executed against the DB.

Never add 70% + 75% to get 145%. Never divide Redis server `keyspace_hits` by total HTTP requests when requests hit L1 or bypass.

## 5. Redis Outage Scenario

At 10:00, the Redis primary drops connections while traffic holds at 8,000 reads/s. The application is misconfigured: Redis timeouts are treated as cache MISSes, sending every request straight to the database.

~~~text
10:00:00 Redis GET latency/error increases.
10:00:05 Cache ERROR misclassified as MISS.
10:00:10 8 replicas fall back to PostgreSQL together.
10:00:20 DB read QPS exceeds safe budget.
10:00:30 Connection pool waits and query latency spike.
10:00:45 API p99/5xx spike; clients/gateway begin retrying.
10:01:00 Retry traffic amplifies DB load further.
~~~

If Caffeine L1 stays up with 70% HIT, only 30% of traffic reaches Redis. If L1 is also cleared, restarted, expired, or bypassed, all 8,000 requests hit fallback. Hence the lab runs at least two variants:

- **Variant A:** Redis fails while L1 keeps hitting at baseline.
- **Variant B:** Redis fails while L1 is cold/disabled/expired.

Never assume both variants generate the same source QPS.

## 6. Distinguishing HIT, MISS, ERROR, and NOT_FOUND

This is the pivotal distinction of the lab:

| Outcome | Meaning | Call Source? | Cache `NOT_FOUND`? |
| --- | --- | --- | --- |
| L1 HIT | Valid local value present | No | No |
| L1 MISS | No valid local entry | May query L2 | No |
| Redis HIT | Redis returned value cleanly | No | Per value policy |
| Redis MISS | Redis queried cleanly, key absent | May query source | Not by default |
| Redis ERROR/TIMEOUT | Cache state unknown | Only per bounded fallback policy | **No** |
| Source `NOT_FOUND` | Source authoritatively confirms absence | No need to re-read | May negative-cache per policy |
| Source ERROR/TIMEOUT | Resource existence unknown | Retry/breaker per policy | **No** |

A timeout does not mean a key is absent. If `CacheErrorHandler` or an adapter converts Redis exceptions into `null`, callers cannot tell `ERROR` from `MISS` and overload the database.

**Rule:** negative-cache only when the source confirms a valid `NOT_FOUND`, using short TTLs and invalidation on INSERT/restore visibility. Never cache timeouts, 5xx, connection refusals, or deserialization errors as `NOT_FOUND`.

## 7. Computing Database Load When Redis and L1 Fail

Three cases:

**Baseline:** effective HIT 92.5%.

\[
Q_{\mathrm{DB,baseline}}=8000\times0.075=600.
\]

**Redis outage, L1 still hitting 70%:** 30% of requests fall back to DB.

\[
Q_{\mathrm{DB,L1-only}}=8000\times0.30=2400.
\]

This is:

\[
2400/600=4\ \text{times baseline}
\]

and twice the 1,200 reads/s safe budget.

**Redis outage, L1 cold or disabled:** every request can fall back.

\[
Q_{\mathrm{DB,cold}}=8000\ \mathrm{reads/s}.
\]

This is 13.33× baseline and 6.67× safe budget.

This assumes one fallback request equals one source read. Reality can be:
- **Higher** due to retries, multi-query requests, duplicate loaders, and background refreshes.
- **Lower** thanks to request coalescing, local cache hits, rejections, or load shedding.
- **Different by query cost:** 1,000 simple index lookups do not equal 1,000 heavy joins.

In the lab, measure **actual DB QPS** rather than multiplying traffic by an assumed hit ratio alone.

## 8. Little's Law: How Fast Pool Exhaustion Happens

At 40 ms average source query duration and 2,400 reads/s, Little's Law puts average in-flight queries at:

\[
L=\lambda W=2400\times0.040=96.
\]

With a 120-connection DB pool, only ~24 connections remain for spikes, writes, background jobs, and other traffic. When query latency climbs to 100 ms:

\[
L=2400\times0.100=240.
\]

Estimated concurrency exceeds the 120-connection pool; requests queue, exceed deadlines, or time out. Longer pool waits stretch total request duration further, piling up in-flight requests.

At 8,000 reads/s and 40 ms:

\[
L=8000\times0.040=320.
\]

Enlarging the pool to 320 **does not make the database process faster**. It increases concurrent queries, worsening CPU/IO/lock thrashing. Size connection pools for DB capacity, not waiting request queues.

## 9. Safety Targets During Simulation

Illustrative targets:

| Target | Lab Threshold | Action on Breach |
| --- | ---: | --- |
| Source DB read QPS | ≤ 1,000/s for fallback | Shed requests / cut admission |
| Source in-flight reads | ≤ 80 | Bulkhead rejects new permits |
| Source query p95 | ≤ 100 ms | Shed load, inspect DB |
| API p95 | ≤ 150 ms if feasible | Report degraded; no infinite retries |
| API p99 | ≤ 300 ms if feasible | Deadlines / fail fast |
| Redis errors | Separate metric; never count as MISS | Breaker and incident |
| Stale public content | Within approved hard stale budget | Bypass stale once exceeded |
| Permissions/checkout | Never serve stale | Authoritative gate / fail closed |

These figures apply to this lab's workload only. Production budgets must come from load tests, DB capacity, SLOs, and concurrent workloads. **The first priority during an outage is keeping the database inside safe limits**, even if some API requests receive 503s or public data serves bounded stale copies.
## 10. Designing Fallback: Protect the Source Before Calling the DB

Fallbacks need **hard limits** right at the source client. A circuit breaker stops calling a failing backend; it does not limit how many requests flow into the DB instead. Combine:

- **Bulkhead/semaphore:** caps concurrent source loads.
- **Rate limiter:** caps source reads per second.
- **Request deadline:** prevents cache wait + source wait from exceeding the HTTP budget.
- **Circuit breaker:** stops hammering a failing Redis while probing recovery with bounded half-open calls.
- **Load shedding:** rejects early when permits/budgets are gone.
- **Single-flight:** coalesces same-key loads where supported.
- **Bounded retries:** minimal retries with backoff/jitter strictly within remaining deadline.

~~~mermaid
flowchart TD
    A["Incoming read"] --> B{"L1 HIT?"}
    B -->|"Yes"| R["Return"]
    B -->|"No"| C{"Redis breaker permits?"}
    C -->|"Yes"| D["Redis GET within budget"]
    C -->|"No"| E["Treat as cache unavailable"]
    D --> F{"HIT / MISS / ERROR"}
    F -->|"HIT"| R
    F -->|"MISS"| G["Source admission"]
    F -->|"ERROR"| E
    E --> G
    G --> H{"Rate + bulkhead + deadline permit?"}
    H -->|"No"| I["Fail fast / load shed"]
    H -->|"Yes"| J["Authoritative source read"]
    J --> K["Version-guarded fill if safe"]
    K --> R
~~~

**Never open a circuit breaker and let every request bypass straight to the DB.** If 8,000 requests/s jump past an open Redis breaker straight into the DB, the DB still eats 8,000 QPS. Fallback admission is a separate barrier.

## 11. Sizing Permits from Capacity, Not Replica Count

Suppose the lab caps fallback at 80 in-flight source reads and 1,000 reads/s. At 40 ms average query duration:

\[
80/0.040=2000\ \mathrm{reads/s}
\]

is the theoretical concurrency-limited throughput if queries stay at 40 ms; the 1,000/s rate limiter remains the tighter bound. Once query duration climbs to 100 ms, 80 permits drop to 800 reads/s at steady state.

Illustrative configuration:
- Global source budget: 1,000 reads/s.
- Per-instance concurrency: 10 permits × 8 replicas = 80.
- Per-instance rate budget: 125 reads/s × 8 = 1,000.
- Read deadline: 120 ms total across queue/borrow/query.
- DB pool: 120 total, reserving at most 80 permits for cache fallback so writes and other workloads keep headroom.

**Warning:** per-instance limits do not stay constant as global limits. If autoscaling grows from 8 to 20 replicas while each keeps 10 permits and 125 reads/s, the global ceiling jumps to 2,500 reads/s. Mitigate with one of:
- A global distributed rate limiter with clear availability semantics.
- Dynamic per-instance budgets scaled by current replica count and capacity.
- A shared gateway/admission tier in front of the source.
- A DB proxy/pooler or source-side resource quota.

Never rely on Redis as the sole global rate limiter when Redis itself is the failing dependency under test. When coordinators go down, enforce a local emergency ceiling to protect the DB.

## 12. Spring Boot: Bulkheads and Semaphores at the Source Boundary

Place limits close to **where DB queries execute** so every call path shares the same budget. Plain Java semaphore example:

~~~java
public final class BoundedSourceReader {
    private final Semaphore permits = new Semaphore(10);
    private final ProductRepository repository;

    public BoundedSourceReader(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductSnapshot read(String tenantId, String productId,
                                Duration waitBudget) {
        boolean acquired;
        try {
            acquired = permits.tryAcquire(
                    waitBudget.toMillis(), TimeUnit.MILLISECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new SourceOverloadedException("Interrupted waiting for source permit", ex);
        }

        if (!acquired) {
            throw new SourceOverloadedException("Source bulkhead is full");
        }

        try {
            return repository.load(tenantId, productId);
        } finally {
            permits.release();
        }
    }
}
~~~

Illustrative details:
- Semaphore is **per instance**; multiply by replica count for max cluster concurrency.
- `waitBudget` must fit inside remaining HTTP deadline; never block long.
- Permits must cover the full duration holding the source resource. If the repository returns a reactive/async handle, release on completion/cancellation rather than when the method returns the publisher.
- Coordinate DB pool size and bulkhead limits. Never set bulkheads to 200 when the pool/DB handles only 80 concurrent reads.
- Map overload exceptions to intentional HTTP responses (typically 503/429 per contract), never `NOT_FOUND`.

Another option is Resilience4j Bulkhead/RateLimiter/CircuitBreaker. Configurations must specify:
- `maxConcurrentCalls`, `maxWaitDuration`.
- Rate limits per period and refresh intervals.
- Failure/slow-call thresholds, open durations, and half-open permitted calls.
- Retry counts, retryable exceptions, and jitter.
- Bounded metric tags by source operation.

**Never wrap retries blindly outside bulkheads**: each retry would grab fresh permits and multiply QPS. Retries usually belong inside the overall deadline and admission policy.

## 13. End-to-End Pseudocode with Remaining Deadlines

~~~java
ReadResult readProduct(ReadRequest request, Deadline deadline) {
    authorize(request);

    ProductSnapshot l1 = localCache.getIfPresent(request.key());
    if (l1 != null && l1.isFreshEnough()) {
        return ReadResult.hit("L1", l1);
    }

    CacheReadResult l2 = redisCache.getWithin(
            request.key(), deadline.remaining());

    if (l2.isHit()) {
        localCache.put(request.key(), l2.value(), boundedL1Ttl());
        return ReadResult.hit("L2", l2.value());
    }

    if (l2.isError()) {
        metrics.cacheError("L2");
        // Never convert ERROR into MISS; proceed only if fallback policy permits.
    }

    if (request.minimumVersion() != null) {
        // Never serve cached entries below caller's requested version.
    }

    if (!sourceRateLimiter.tryAcquire() ||
        !sourceBulkhead.tryAcquire(deadline.remaining())) {
        return failFastOrEligibleStale(request);
    }

    try {
        SourceSnapshot source = repository.loadWithVersion(request);
        cachePublisher.putIfCurrent(request.key(), source);
        return ReadResult.source(source);
    } finally {
        sourceBulkhead.release();
    }
}
~~~

Illustrative pseudocode, not compile-ready Java: `Deadline`, `CacheReadResult`, permit lifetimes, and releases must be implemented consistently. In real code, if a rate permit succeeds while bulkhead fails, rate tokens typically need no release (depending on limiter), whereas reservation-based limiters must revert per API.

**Invariants to preserve:**
- Authorization runs before cache HITs.
- `ERROR` and `MISS` stay separate outcomes.
- Every operation uses **remaining deadline** rather than resetting timeouts per tier.
- Source fallbacks obey rate/concurrency limits.
- Cache fills enforce version guards.
- Permits release precisely when source operations finish.
- `NOT_FOUND` comes solely from authoritative source confirmations.

## 14. Circuit Breaker: Shedding Redis Calls While Still Controlling Fallback

A Redis circuit breaker tracks timeouts and connection errors. When `OPEN`:
- Stop sending every request into guaranteed-failing Redis GETs.
- Route to the source-protected fallback policy.
- Run small half-open probes to test Redis health.
- Close the breaker once enough probes succeed within latency budgets.

Sample policy:

| State | Redis Calls | Source Fallback |
| --- | --- | --- |
| `CLOSED` | Within request budget | Only on Redis MISS/ERROR per policy |
| `OPEN` | Bypass Redis temporarily | Still gated by source rate limiter + bulkhead |
| `HALF_OPEN` | Only N concurrent probes | Other requests follow stale/fail-fast/source policy |
| `RECOVERED` | Traffic ramps gradually | Keep source protection active during warmup |

**Do not treat an OPEN breaker as reason to disable all caching** if Caffeine L1 stays valid. Nor let replicas trip/reset breakers blindly without accounting for aggregate source QPS. Some instances may see Redis healthy while other nodes/slots fail.

## 15. Caffeine L1 During a Redis L2 Outage

Local Caffeine can keep offloading the DB when Redis is down, strictly for entries that:
- Were loaded prior to the outage.
- Remain within TTL/hard stale budgets.
- Match tenant/visibility/locale scopes.
- Have no pending immediate invalidations/revocations.
- Match the running code's schema/version.

**Do not wipe Caffeine L1 immediately when Redis fails** if public entries stay valid; that dumps all traffic onto the source. Nor keep stale values alive indefinitely just to save HIT rates.

Illustrative policy table:

| Data | L1 During Redis Outage | Action |
| --- | --- | --- |
| Public product description | Servable within hard stale budget | Track data age / stale metrics |
| Public catalog | Servable if visibility/version valid | Enforce TTL and generation guards |
| Search pages | Depends on index generation | Never serve g7 under namespace g8 |
| Reference prices | Depends; separate from final price | Display timestamp if required |
| Permissions/entitlements | Never serve stale after revocation | Authoritative check / fail closed |
| Checkout/inventory | Never rely on L1 for commits | DB transactions / reservations |

Caffeine does not receive Redis `DEL` commands from other JVMs automatically. Monitor invalidation fanout lag and reconciliation; whenever L1 correctness cannot be verified, bypass **only the affected region** per policy.

## 16. Cache Stampede: One Cache MISS Can Trigger Thousands of DB Queries

When Redis fails, L1 is cold, or TTLs expire together, concurrent requests race for the same key. Suppose one hot key sees 2,000 requests/s across 8 JVMs; if every request calls the DB, one key fires 2,000 source reads/s when the DB only needed one snapshot.

Combined defenses:
- **Per-JVM single-flight:** at most one loader per key per instance.
- **Bounded global source concurrency:** caps total active loads across instances.
- **TTL jitter:** spreads expirations.
- **Stale-while-revalidate:** strictly for stale-tolerant data.
- **Hot-set prewarm:** low QPS/concurrency in priority order.
- **Admission control:** skip caching long-tail one-off queries.
- **Versioned publish:** block old loaders from overwriting newer generations.

Redis locks reduce duplicate loaders, yet when Redis itself is down you cannot depend on Redis locks to protect the DB. **Source bulkheads remain the last line of defense.**

## 17. Single-Flight and Limits Across Multiple JVMs

Inside one JVM, an in-flight future map or loading cache coalesces same-key calls. Across 8 replicas, up to 8 concurrent loaders can still run for one key (one per replica). To go lower, consider distributed coordination or source-level query coalescing while accounting for failure modes.

~~~mermaid
flowchart TD
    A["Requests for same key"] --> B["JVM A single-flight"]
    A --> C["JVM B single-flight"]
    A --> D["JVM C single-flight"]
    B --> E["At most one loader in A"]
    C --> F["At most one loader in B"]
    D --> G["At most one loader in C"]
    E --> H["Global source bulkhead"]
    F --> H
    G --> H
    H --> I["DB capacity remains bounded"]
~~~

Single-flight cuts duplicate work for the **same key within one process**; bulkheads protect the DB from total keys/loaders across the fleet. They complement each other.

## 18. TTL Jitter and Refresh Scheduling

If 100,000 entries write together with an exact 300s TTL, they expire together. Illustrative jitter:

\[
TTL_{\mathrm{effective}}=TTL_{\mathrm{base}}+U(-j,+j)
\]

where \(U\) is uniform random and \(j\) is chosen so the **shortest lifetime still fits freshness budgets**.

For example, 300s base with ±30s jitter yields 270–330s. Never apply positive jitter that lets entries outlive **hard freshness limits**. For permission/price-sensitive data, TTLs do not replace invalidation or authoritative checks.

Never apply independent random jitter across tiers in a way that lets L1 outlive L2/source budgets. When filling L1 from L2, cap L1 TTL to **remaining freshness age**, not a fresh 30s window.

## 19. Negative Caching and Cache Penetration

Clients can flood non-existent product IDs, forcing repeated Redis MISSes and DB queries. Negative caching helps if you separate:
- Authoritative **`NOT_FOUND`** from source.
- Source timeouts / DB errors.
- Unauthorized requests.
- Newly inserted records or visibility restorations.

Illustrative policy:
- Cache `NOT_FOUND` markers with short TTLs (e.g., 10–20s in the lab).
- Include tenant/scope in keys if existence depends on tenant.
- INSERT/restore must invalidate negative markers.
- Never cache 401/403/5xx/timeouts as `NOT_FOUND`.
- Rate-limit suspicious ID/query patterns at the edge.
- Never log raw user inputs that might contain personal data.

Negative caching cuts penetration yet **never replaces input validation and authorization**. Omitting tenant from keys lets tenant A's `NOT_FOUND` hide tenant B's valid record.
## 20. Configuring Spring Cache/Redis Regions with Explicit TTLs

Spring Cache provides an abstraction for annotations and cache managers; it **does not automatically define Redis outage fallback policies**. Configure region allowlists, TTLs, serializers, and error handlers matching your Spring Boot/Spring Data Redis versions.

Illustrative Spring Data Redis configuration:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean("redisCacheManager")
    CacheManager redisCacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration base =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .computePrefixWith(name -> "dc:prod:catalog:" + name + "::");

        Map<String, RedisCacheConfiguration> regions = Map.of(
            "productDetailV3", base.entryTtl(Duration.ofMinutes(5)),
            "catalogSearchPageV5", base.entryTtl(Duration.ofSeconds(45)),
            "categoryCountV2", base.entryTtl(Duration.ofSeconds(30))
        );

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(regions)
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Notes:
- Region names must come from a **finite allowlist**, never HTTP input.
- Environment/service prefixes must come from validated config; hardcoded `prod` above is illustrative only.
- TTL applies to newly written entries per cache manager; changing config does not retroactively shorten existing entries.
- Configure safe, compatible serializers/schemas; the example omits production serializers.
- `disableCreateOnMissingCache()` depends on Spring Data Redis version; verify your API.
- Key prefixes do not isolate memory quotas in Redis.

In services, name the manager explicitly:

~~~java
@Cacheable(
    cacheNames = "productDetailV3",
    cacheManager = "redisCacheManager",
    key = "@productCacheKeys.forProduct(#p0, #p1)",
    unless = "#result == null"
)
public ProductSnapshot read(String trustedTenant, String productId) {
    return repository.load(trustedTenant, productId);
}
~~~

This snippet expects bean `productCacheKeys` to canonicalize trusted tenant scope and product ID. Authorization must run before the cached method; cache HITs skip the method body.

## 21. Caffeine L1: Keeping Local Policies and Memory Bounded

Illustrative Caffeine configuration:

~~~java
@Bean("caffeineLocalManager")
CacheManager caffeineLocalManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setCacheNames(List.of(
        "productHotLocalV3",
        "publicFeatureLocalV1"
    ));
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats());
    manager.setAllowNullValues(false);
    return manager;
}
~~~

Verify:
- `maximumSize(5_000)` caps entry count per eviction policy, **not 5,000 bytes**.
- `expireAfterWrite(30s)` applies per cache instance per JVM.
- 8 replicas keep 8 local copies; heap footprint scales with replicas and overlapping values.
- When regions need distinct TTLs/capacities, do not share one builder expecting per-region limits; configure separate native caches or managers.
- Export `recordStats()` into metrics; stats alone do not track HTTP p99.
- L1 invalidation needs fanout/reconciliation if required by freshness contracts.

Never turn L1 on for every search query just because Caffeine is present. High query cardinality causes churn, GC pressure, and retention of rarely reused pages.

## 22. Handling `CacheErrorHandler`: Classify Errors Without Swallowing Business Failures

Spring's `CacheErrorHandler` customizes behavior on cache backend failures. Yet **swallowing every exception** and falling straight through to source reads is unsafe without source bulkheads/rate limits and per-operation distinctions.

Conceptual pseudocode:

~~~java
public final class BoundedCacheErrorHandler implements CacheErrorHandler {
    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        metrics.cacheError(cache.getName(), "get");
        if (isExpectedBackendUnavailable(exception)) {
            // Let caller proceed to admission-controlled fallback.
            return;
        }
        throw exception;
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        metrics.cacheError(cache.getName(), "put");
        // Read path can return the source result, while recording put failure.
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        metrics.cacheError(cache.getName(), "evict");
        // Never pretend invalidation succeeded.
        throw new CacheInvalidationUnavailableException(exception);
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        metrics.cacheError(cache.getName(), "clear");
        throw new CacheInvalidationUnavailableException(exception);
    }
}
~~~

Illustrative skeleton; signatures, imports, nullability, and exception policies vary by Spring version. Specifically:
- GET errors may fall back **only while** source admission has permits.
- PUT errors after a successful source read need not fail the API, yet must emit metrics/logs and trigger reconciliation.
- EVICT/CLEAR errors after updates break freshness; enforce version gates, retries/outbox, or bypass affected regions.
- Never return `NOT_FOUND` on Redis GET errors.
- Never let a returning `CacheErrorHandler` disguise cache ERRORs as MISSes without dedicated metrics/outcomes.

## 23. Cache Invalidation After Source Commit

A safe flow typically follows:
1. Write DB within a transaction.
2. Write outbox event in the **same transaction**.
3. Commit.
4. Consumers process events idempotently, invalidating Redis or advancing generations.
5. Fan out to L1 instances, or enforce L1 versions/short TTLs/reconciliation.
6. Probes verify all read paths converge per consistency contract.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant O as Outbox
    participant R as Redis
    participant L as Caffeine L1 fleet
    W->>DB: UPDATE + INSERT outbox event
    DB-->>W: COMMIT
    O->>R: Invalidate / advance generation
    R-->>O: ACK
    O->>L: Fanout invalidation/version
    Note over L: Offline JVMs need reconciliation on return
~~~

`@CacheEvict(beforeInvocation=false)` controls timing relative to method return only; it **does not guarantee execution after DB commit**. Outbox reduces post-crash event loss yet never merges Redis and all Caffeine instances into one atomic transaction.

When invalidation fails during an outage:
- For bounded-stale public data, apply stale policies inside hard budgets.
- For permissions/checkout, bypass caches or fail closed/read authoritatively.
- Never wipe caches broadly while the DB is struggling.
- Never mark outbox rows delivered before required processing finishes.

## 24. Observability: Dashboards Must Answer "Is the DB Protected?"

Lab dashboards need these panels:

| Layer | Metrics |
| --- | --- |
| API | request rate, 5xx, p95/p99, timeouts, rejected/load-shed |
| Caffeine L1 | HIT/MISS/eviction/load latency, estimated size, JVM heap/GC |
| Redis L2 | GET/SET/DEL rate, HIT/MISS/ERROR, command p95/p99, reconnect/pool wait |
| Source admission | permits in use, rejected permits, rate limiter remaining/denied |
| PostgreSQL | reads/s, active queries, pool wait, query p95/p99, CPU/IO, lock waits |
| Invalidation | outbox pending, oldest event age, consumer lag, failures/retries |
| Freshness | source/cache version mismatches, stale serve count/age, index generation |
| Rollout | app version, cache schema/region version, breaker state |

Illustrative metric names:

~~~text
app.cache.read.total{cache,layer,outcome}
app.cache.read.duration{cache,layer,outcome}
app.cache.error.total{cache,layer,operation,error_class}
app.source.read.total{source,outcome}
app.source.inflight{source}
app.source.admission.denied{source,reason}
app.source.rate_limited{source}
app.db.pool.pending
app.db.query.duration{query_family}
app.cache.stale_serve.total{cache,policy}
app.cache.invalidation.lag{cache}
app.cache.outbox.pending{event_family}
app.breaker.state{dependency}
~~~

Keep labels bounded (`cache`, `layer`, `operation`, `outcome`, `error_class`, `query_family`). **Never put raw keys, tenant IDs, user IDs, emails, or query strings** in labels. Investigate hot keys with controlled sampling/diagnostics instead of creating millions of time series.

For histograms, aggregate buckets across the fleet before computing p95/p99. Never average per-replica p99s. Always view **DB QPS and saturation beside cache ERROR/MISS**; if the breaker opens while DB QPS climbs unboundedly, source protection is failing.

## 25. Illustrative Prometheus Queries

Assuming the app exports counter `app_source_read_total` with label `outcome`:

**Source read rate:**

~~~promql
sum(rate(app_source_read_total[1m]))
~~~

**Source admission denial ratio:**

~~~promql
sum(rate(app_source_admission_denied_total[5m]))
/
clamp_min(sum(rate(app_source_admission_attempt_total[5m])), 0.001)
~~~

**p99 source query duration (classic histogram):**

~~~promql
histogram_quantile(
  0.99,
  sum by (le, query_family) (
    rate(app_db_query_duration_seconds_bucket[5m])
  )
)
~~~

**Cache ERROR rate by layer:**

~~~promql
sum by (cache, layer) (
  rate(app_cache_error_total[5m])
)
~~~

Actual series names depend on Micrometer naming conventions and exporters. Queries work only when matching counters/histogram labels are exported; verify via `/actuator/prometheus` in the lab.
## 26. Preparing a Safe Lab Environment

Practice in an **isolated local or staging environment** using synthetic data. Never drop connections on production Redis, load-test shared DBs, or use real customer data.

Minimum setup:
- A Spring Boot service with product/list read endpoints.
- Caffeine L1 toggleable via a lab feature flag.
- Redis L2 fronted by a test proxy able to inject latency/connection failures.
- Isolated Redis via Docker Compose or Testcontainers; never connect to shared Redis.
- PostgreSQL with a synthetic dataset and observable connection pool.
- Load generator with rate/concurrency caps.
- Dashboards/metrics API and redacted logs.
- Controls to trigger simulated outage/recovery.

Before running:
1. Verify all endpoints target local/staging only.
2. Record baseline: HTTP rate/p95/p99/5xx, L1/L2 outcomes, DB QPS/pool wait/CPU.
3. Define **source safe budget** and stop thresholds.
4. Ready rollback flags and generator kill switches.
5. Verify datasets contain no PII and use no production secrets.
6. Enforce DB connection limits and hard load-test ceilings.

### Dataset and Key Design

Generate synthetic data:
- 100,000 product records.
- 10 synthetic tenant scopes.
- 20% hot products receiving 80% of traffic (Zipf-like distribution).
- 70% product detail requests, 30% search/category pages.
- A group of non-existent IDs to test penetration/negative caching.

Entry keys must include trusted tenant scope and business dimensions affecting outputs. Example:

~~~text
productDetailV3:
  HMAC(trustedTenant + visibilityVersion + productId)

catalogSearchPageV5:
  HMAC(trustedTenant + filter + sort + page + indexGeneration)
~~~

Never trust client-sent raw tenant headers for authorization. Key fingerprints reduce metadata exposure, yet source methods must still verify permissions.

## 27. Load Generator: Fixed Workload for Fair Comparison

Illustrative constant-rate k6 script:

~~~javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    catalog_read: {
      executor: "constant-arrival-rate",
      rate: 800,
      timeUnit: "1s",
      duration: "3m",
      preAllocatedVUs: 100,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<150", "p(99)<300"],
  },
};

// 429/503 from admission/load shedding are expected lab responses.
http.setResponseCallback(http.expectedStatuses(200, 404, 429, 503));

export default function () {
  const tenant = "tenant-lab-03";
  const productId = chooseHotOrColdProduct();
  const url = "http://localhost:8080/api/tenants/" + tenant + "/products/" + productId;
  const response = http.get(url);
  check(response, {
    "response is expected": (r) => [200, 404, 429, 503].includes(r.status),
  });
}
~~~

Skeleton script: implement `chooseHotOrColdProduct()` for your target workload distribution. Endpoints are examples; use safe test auth and track 429/503 rates separately because load shedding is not successful business throughput. `http.expectedStatuses` merely keeps k6 from marking shed statuses inside `http_req_failed`; track shed counts separately. Adjust k6 thresholds per lab.

The 800 req/s rate is a **1/10 scale-down** from the 8,000 req/s theoretical baseline. When scaling the lab, ramp gradually while enforcing source stop thresholds rather than jumping straight to heavy load.

To maintain identical overload proportions at 800 req/s, scale all budgets by 1/10: DB safe budget ~**120 reads/s**, cache fallback cap ~**100 reads/s**, max source in-flight **8**, lab DB pool ~**12 connections** reserving 4 for other work. Across 8 replicas, configure 1 permit and ~12 reads/s per instance (8 permits, 96 reads/s total), or equivalent global admission. Expected baseline source is ~60 reads/s; Redis outage/L1 warm hits ~240 reads/s; L1 cold hits ~800 reads/s. Load shedding activates cleanly without blasting 8,000 req/s into a small lab DB.

To compare runs cleanly:
- Keep request rate, dataset, hot-key distribution, and duration identical.
- Annotate timestamps for L1 toggles, Redis faults, breaker trips, and fallback caps.
- Record DB QPS and query durations in parallel.
- Avoid changing TTL, cache size, and concurrency together; vary one variable group per run.
- Abort tests immediately if source hits stop thresholds or stability degrades.

## 28. Scenario 0 — Healthy-Cache Baseline

1. Enable both L1 and Redis L2.
2. Clear/warm caches **strictly in the lab environment** per scenario.
3. Run the fixed workload for 3 minutes.
4. Wait through warmup, then capture a dedicated steady-state window.
5. Collect:
   - Effective HIT, L1 HIT, Redis HIT/MISS/ERROR.
   - DB read QPS and active query concurrency.
   - HTTP p50/p95/p99/5xx.
   - Redis GET p95/p99, memory, and evictions.
   - Caffeine stats and heap/GC.
6. Confirm total source reads approximate the projected model without demanding exact equality.

Results table:

| Metric | Baseline Observed | Expected / Note |
| --- | --- | --- |
| API request rate | Enter measurement | 800 req/s in lab |
| L1 HIT ratio | Enter measurement | Depends on hot set |
| Redis HIT ratio on L1 MISSes | Enter measurement | Never use total API as denominator |
| Effective HIT | Enter measurement | Illustrative target ~90%+ |
| DB source reads/s | Enter measurement | Compare against estimate |
| DB active queries | Enter measurement | Must stay below source budget |
| API p95/p99 | Enter measurement | Compare against lab SLO |
| Redis GET p99 | Enter measurement | Compare against op budget |

Never fill projected estimates into the observed column. Unexpected gaps are data to investigate, not measurement bugs to hide.

## 29. Case Study — Redis Fails While L1 Still HITs

**Objective:** verify fallback stays inside DB budgets while Caffeine absorbs part of the traffic.

Lab steps:
1. Keep L1 warm within valid TTLs.
2. Block or time out Redis connections via the test proxy; never disable shared Redis.
3. Keep request rate constant.
4. Watch Redis ERROR, L1 HIT, source QPS, source permits, and HTTP outcomes.
5. Verify ERROR is never counted as MISS.
6. Verify source reads cap at budget even as requests above budget continue arriving.
7. Restore Redis without immediately unleashing full traffic.

Expected results:
- L1 HITs keep serving entries passing freshness/authorization checks.
- L1 MISSes enter fallback **under admission control**.
- Once permits run out, requests fail fast or return stale if policy permits.
- DB QPS never breaches the stop threshold.
- Zero fake `NOT_FOUND` responses from Redis timeouts.

## 30. Scenario 2 — Redis Fails While L1 Is Cold

**Objective:** test the worst case where all replicas restart or L1s expired simultaneously.

1. Keep Redis unavailable via proxy.
2. Disable L1 or restart replicas with empty local caches.
3. Run the same load profile with DB stop thresholds active.
4. Watch bulkhead/rate-limiter denials, source QPS, pool wait, and HTTP 503/429.
5. If DB touches the stop threshold, halt the generator immediately rather than pushing on "for more data."
6. Compare against the L1-warm scenario to quantify L1's protective value.

Expectations:
- Source QPS clamps at the fallback budget instead of tracking full request rate.
- A slice of traffic is shed; that is intentional self-protection.
- Zero retry amplification.
- API p99 worsens or 503 rates climb while the DB stays safe.
- Dashboards separate admission rejections from real source failures.

**Question:** If 8 replicas each hold 10 permits, what is max total concurrency? If autoscaling scales to 16 replicas unchanged, what does max concurrency become? Answer by multiplying, then propose how to hold the global budget steady.

## 31. Scenario 3 — Retry Storms and Lingering Timeouts

**Objective:** prove timeouts/retries pin threads and worsen outages.

Run two tests in the test proxy:
- A: Redis refuses connections immediately.
- B: TCP accepts yet responses stall past deadline (silent blackhole/slow response).

Compare:
- Connection error rate vs. command timeouts.
- Pool borrow waits and pending commands.
- HTTP threads / in-flight requests.
- Attempts per logical request.
- Source QPS after the breaker opens.

Never enable unbounded retries. Compare retry policies:
- Retry count = 0.
- One retry with backoff+jitter inside remaining deadline.
- Multi-tier retries (modeled mathematically or via approved test configs).

When retries run at gateway, service, and Redis driver together, attempts multiply across layers. Map the call graph and compute **maximum attempts per logical request** before enabling retries.

## 32. Scenario 4 — Hot Keys and Cache Stampede on Redis Recovery

**Objective:** observe a cold key post-outage with multiple replicas refreshing concurrently.

1. Pick one synthetic hot product.
2. Force the key to miss/expire in the lab.
3. Send concurrent requests across all 8 replicas.
4. Test sequentially:
   - No coalescing.
   - Per-JVM single-flight.
   - Single-flight + source bulkhead.
   - With TTL jitter / bounded prewarm.
5. Measure loader executions, DB QPS, p95/p99, waiter counts, and rejected stale publishes.

Expected observations:
- Local single-flight cuts duplicate loads inside each JVM without merging fleet-wide into one loader.
- Bulkheads cap aggregate DB concurrency.
- Jitter softens synchronized expirations without guaranteeing zero stampedes.
- Prewarm respects source budgets.
- Version guards block stale loaders from publishing after source updates.

If Redis locks also fail during an outage, never depend on distributed locks to protect the DB. Source-side bulkheads/rate limits must stand on their own.

## 33. Scenario 5 — Stale Data and Invalidation During Outages

**Objective:** verify cache correctness when DB updates commit while Redis invalidation is stalled.

1. Product P42 sits at source version 7 and cache version 7.
2. Pause the invalidation consumer in the lab.
3. Commit update version 8 and write the outbox event.
4. Read through L1/L2; note which paths still return v7.
5. Enforce per-data-class policies:
   - Public description: serve stale only within hard budget if contract permits.
   - Permissions/checkout: authoritative reads or fail closed.
6. Unpause the consumer; confirm Redis and all L1 instances converge.
7. Trigger a late-loader race: pause a v7 loader, commit v8/invalidate, then resume the loader.
8. Verify version/generation guards reject the v7 fill.

**Never equate `DEL` ACK with fleet-wide freshness.** Probes must test multiple application instances and check returned versions.

## 34. Scenario 6 — Redis Recovery and Gradual Traffic Ramp

Redis reconnecting does not mean caches are warm or the DB is ready for sudden full load. Recover step-by-step:

1. Verify Redis primary/Cluster topology, client reconnects, and command latency.
2. Keep source fallback budgets active while validating Redis.
3. Run bounded half-open probes.
4. Re-enable L2 traffic for a slice of requests/replicas.
5. Watch Redis errors, GET p99, source QPS, and DB pool wait.
6. Warm top hot keys from measured manifests under strict concurrency/rate limits.
7. Ramp traffic in steps—e.g., 5% → 25% → 50% → 100%—advancing only when each step stabilizes.
8. Confirm TTL jitter/admission prevent immediate post-warmup expiry waves.
9. Verify outbox lag, source versions, Caffeine L1 staleness, and Redis memory.
10. Relax source protections only after cache and DB hold steady over an observation window.

Never reset all L1s at once; never call `FLUSHALL` to "clean the cache" post-outage. If namespaces/serializers are incompatible, switch to a versioned namespace with controlled cutover.
## 35. Results Matrix to Compare

After running scenarios, fill the table with observed metrics:

| Scenario | L1 HIT | Redis State | Source QPS | Source In-Flight | API p99 | 5xx/429/503 | Correctness |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Baseline | Warm | Healthy | Observed | Observed | Observed | Observed | PASS/FAIL |
| Redis outage | Warm | ERROR | Observed | Observed | Observed | Observed | PASS/FAIL |
| Redis + L1 cold | Cold | ERROR | Observed | Observed | Observed | Observed | PASS/FAIL |
| Retry storm | Warm/Cold | Slow/ERROR | Observed | Observed | Observed | Observed | PASS/FAIL |
| Hot key expiry | Partial | Healthy | Observed | Observed | Observed | Observed | PASS/FAIL |
| Invalidation paused | Warm | Healthy | Observed | Observed | Observed | Observed | PASS/FAIL |
| Recovery ramp | Warming | Recovering | Observed | Observed | Observed | Observed | PASS/FAIL |

**Never evaluate a single metric in isolation.** Lower API p99 alongside DB QPS breaching safe budget fails source protection. Higher HITs alongside stale reads fail correctness. Rising 503s may reflect proper load shedding keeping the source alive; document exact rates and user impact.

## 36. Calculation Exercises and Reference Answers

Using Section 4's baseline:

- Traffic \(R=8000\) requests/s.
- L1 HIT \(h_1=0.70\).
- Conditional L2 HIT on L1 misses \(h_2=0.75\).
- Source safe budget \(B=1200\) reads/s.

**Exercise 1 — Compute effective HIT and source QPS.**

\[
h=h_1+(1-h_1)h_2=0.70+0.30\times0.75=0.925.
\]

\[
Q_{\mathrm{DB}}=R(1-h)=8000\times0.075=600.
\]

**Answer:** 92.5% effective HIT; roughly 600 source reads/s assuming one source read per MISS.

**Exercise 2 — Redis outage, L1 still hitting.**

\[
Q_{\mathrm{DB}}=8000(1-0.70)=2400.
\]

**Answer:** 2,400 reads/s—4× baseline and 2× safe budget. You must shed/cap at least the excess rather than forwarding everything to the DB.

**Exercise 3 — Redis outage, L1 cold.**

\[
Q_{\mathrm{DB}}=8000.
\]

**Answer:** 8,000 reads/s—13.33× baseline and 6.67× safe budget.

**Exercise 4 — 8 replicas with 10 permits each.**

\[
C_{\mathrm{fleet}}=8\times10=80.
\]

If autoscaled to 16 replicas with unchanged local config:

\[
C_{\mathrm{fleet}}=16\times10=160.
\]

**Answer:** global concurrency doubles. Divide budgets by replica count or use a shared admission layer / source-side quota.

**Exercise 5 — Little's Law at 100 ms query duration.**

\[
L=\lambda W=1000\times0.1=100.
\]

**Answer:** 1,000 reads/s at 100 ms needs ~100 average in-flight queries. With only 80 permits, sustained throughput drops or queuing/rejections rise.

**Exercise 6 — Retry amplification.**

One logical request attempting Redis twice at the driver, twice at the service, and twice at the gateway under nested retries generates up to \(2\times2\times2=8\) attempts when each layer makes two total attempts. Distinguish "2 retries" from "2 attempts": with 2 retries plus 1 initial attempt per layer, the upper bound jumps to \(3^3=27\) attempts. Evaluate across the full call graph and deadline rather than reading one layer's retry count alone.

## 37. Stop Conditions: When to Halt the Lab

Coordinators must halt or throttle load immediately if any of these occur:
- DB read QPS breaches the configured hard stop threshold.
- DB CPU/IO, active connections, pool wait, or lock waits exceed lab limits.
- In-flight HTTP requests climb steadily without draining.
- The test generator exceeds target rates due to VU ramp/iteration quirks.
- Proxy/network faults accidentally hit endpoints outside the isolated environment.
- Real data/secrets/PII appear in logs or dashboards.
- Source of truth or rollback feature flags cannot be identified.
- Stale data crosses hard budgets or cross-tenant/unauthorized results appear.
- Operators lose control or visibility of the load generator.

**Stopping is not failure.** Halting on time proves admission controls and incident leadership are protecting the system. Record metrics at abort time, root cause, and prerequisites before re-running at lower load.

## 38. Quick Reference Runbook for On-Call

~~~text
TRIGGER:
  Redis GET ERROR/TIMEOUT spikes, HTTP p99/5xx rises, or DB QPS exceeds baseline.

1. CONFIRM IMPACT
  - Identify APIs, cache regions, replicas, tenants (using redacted telemetry).
  - Compare HTTP rate/p95/p99/5xx, Redis errors, and DB QPS/pool waits.
  - Separate Redis ERROR from cache MISS and source NOT_FOUND.

2. PROTECT THE DATABASE
  - Enforce source bulkheads and global/local rate ceilings.
  - Open Redis breaker if needed without dropping source admission.
  - Pause non-essential prewarms/refreshes.
  - Cut retries; honor absolute request deadlines.
  - Shed load when permits run dry.

3. PROTECT CORRECTNESS
  - Never serve stale for permissions/checkout/balances.
  - Serve public stale only inside approved hard budgets.
  - Check source versions, invalidation lag, and L1 replicas.
  - Never convert timeouts into NOT_FOUND.

4. RECOVER
  - Confirm Redis topology/driver reconnects.
  - Run bounded half-open probes.
  - Ramp traffic gradually and warm hot sets within budget.
  - Watch source QPS, cache HIT/MISS/ERROR, and freshness.

5. CLOSE INCIDENT
  - API SLO steady across observation window.
  - DB/source comfortably below safe budget.
  - Redis errors/retries/pool waits stable.
  - Outbox/L1/version probes converged.
  - Temporary flags assigned owners and expiry dates.
~~~

In real incidents, follow your organization's official runbooks, permissions, and escalation paths. This summary is a drill card.

## 39. Definition of Recovered Criteria

Never close an incident merely because `PING` returns `PONG`. Verify simultaneously:

| Area | Recovery Condition |
| --- | --- |
| API | p95/p99, 5xx, and timeouts back within SLO over a stable window |
| Redis | Topology stable, clients reconnected, GET/SET latency and errors inside budget |
| Caffeine | L1 instances operating per policy; no stale serves past contract |
| PostgreSQL | QPS, active queries, pool wait, CPU/IO below safe budget |
| Admission | Bulkheads/rate limiters unbypassed; rejections returned to baseline |
| Correctness | Zero cross-tenant HITs; source versions/generations accurate |
| Invalidation | Outbox lag/retries drained; events do not regress generations |
| Recovery | Traffic ramp finished; prewarm/refreshes bounded |
| Operations | Temporary flags carry explicit owners, revert times, and expiry |

If any criterion went unmeasured, mark it **unverified** rather than assuming "looks fine."

## 40. Game Day Role Assignments

Suggested drill roles:

| Role | Responsibility |
| --- | --- |
| Incident commander | Directs severity, stop/ramp decisions, and checkpoints |
| Application on-call | Reads HTTP/cache metrics, toggles prepared feature flags |
| Redis operator | Checks topology, client errors, memory, and recovery |
| Database operator | Watches QPS, active sessions, pool/CPU/IO, and stop thresholds |
| Data owner | Verifies source versions, freshness, and invalidation correctness |
| Observer/scribe | Logs timeline, metric snapshots, decisions, and lessons learned |

Facilitators should inject faults progressively rather than revealing the whole script upfront. Participants should state **action, rationale, safety limit, and verification metric** before every change.

## 41. Anti-Patterns During Redis Outages

| Anti-Pattern | Why Dangerous? | Remedy |
| --- | --- | --- |
| Treating Redis ERROR as MISS | All traffic falls back; source QPS explodes | Separate outcome; bounded fallback |
| Bypassing cache without bulkheads | DB receives full request rate | Source admission and load shedding |
| Raising DB pool size mid-overload | Increases concurrent queries and thrashing | Cap concurrency to DB capacity |
| Unbounded retries | Amplifies load and pins threads | Deadlines, bounded retries + jitter |
| Open Redis breaker with unlimited fallback | DB still gets flooded | Breaker + source bulkheads/rate limits |
| Clearing all L1/L2 on Redis errors | Causes cold caches and stampedes | Keep valid entries; scoped bypasses |
| Serving stale for permissions/checkout | Wrong permissions or financial commits | Authoritative reads / fail closed |
| Treating Redis PING as API recovery | Ignores drivers, DB, and freshness | Multi-tier Definition of Recovered |
| Prewarming full dataset post-outage | Triggers second DB overload | Hot set + budget + gradual ramp |
| Averaging per-replica p99s | Produces mathematically invalid percentiles | Merge histogram buckets |
| Putting raw keys/tenants in metric labels | Leaks PII and explodes cardinality | Bounded labels / sampling |
| Raising TTL to hide broken invalidation | Stretches stale windows | Fix event/version protocols |
| Using Redis locks as sole DB guard | Lock outages re-open stampedes | Independent source-side limits |

## 42. Lab Completion Checklist

~~~yaml
# Lab outcome checklist; not a production configuration.
service: DATA_CACHING
chapter: Integrated Practice
topic: Simulating Redis Failure and Protecting the Database from Overload
environment:
  isolated: true
  syntheticData: true
  stopThresholds: configured
  loadGenerator: bounded
baseline:
  l1L2HitRatios: measured
  sourceQps: measured
  dbPoolAndQueryLatency: measured
  apiP95P99AndErrors: measured
outage:
  redisErrorDistinctFromMiss: verified
  l1WarmScenario: completed
  l1ColdScenario: completed
  retryAmplification: measured
protection:
  sourceBulkhead: enforced
  rateLimit: enforced
  absoluteDeadline: enforced
  circuitBreaker: tested
  loadShed: tested
  globalBudgetAcrossReplicas: reviewed
correctness:
  tenantScope: checked
  stalePolicyByDataClass: checked
  sourceVersionAndGeneration: checked
  invalidationAndOutboxLag: checked
  lateLoaderRace: tested
recovery:
  halfOpenProbe: bounded
  gradualTrafficRamp: measured
  hotKeyWarmup: bounded
  dbCapacity: stable
  definitionOfRecovered: verified
evidence:
  dashboardSnapshots: saved
  incidentTimeline: recorded
  stopConditions: respected
  followUpOwners: assigned
~~~

## 43. Self-Check Questions and Quiz

1. Why is Redis `ERROR/TIMEOUT` not a cache `MISS`?
2. Distinguish cache `MISS`, source `NOT_FOUND`, and source `ERROR`.
3. With 70% L1 HIT and 75% Redis HIT on L1 misses, what is effective HIT?
4. At 8,000 requests/s and 92.5% effective HIT, roughly how many source reads/s occur?
5. When Redis fails while L1 still hits 70%, how high can DB QPS climb?
6. If both L1 and L2 are cold, what is the theoretical peak source QPS?
7. Why can simple QPS formulas underestimate actual SQL query counts?
8. Use Little's Law to compute concurrency at 2,400 reads/s and 40 ms latency.
9. Why can enlarging the DB connection pool worsen an overload incident?
10. How does a bulkhead differ from a rate limiter?
11. Does an `OPEN` circuit breaker automatically cap source fallback?
12. Why must per-instance permits account for replica counts and autoscaling?
13. Why use absolute deadlines instead of independent per-layer timeouts?
14. How do retries at gateway, service, and driver multiply attempts?
15. How does Caffeine L1 still help during a Redis L2 outage?
16. When must stale entries never be returned from L1?
17. Why doesn't Redis `DEL` clear Caffeine across all JVMs?
18. What is the limit of single-JVM single-flight across 8 replicas?
19. What does TTL jitter mitigate, and can it push staleness past hard budgets?
20. Which source result alone warrants creating a negative cache entry?
21. What confusion arises when `CacheErrorHandler` returns normally without tracking errors?
22. Why do PUT failures and EVICT failures carry different correctness impacts?
23. Which risk does an outbox eliminate, and why doesn't it make cache tiers atomic?
24. Which denominator measures two-tier effective HIT?
25. Why shouldn't you average per-replica p99s?
26. When should a load test abort even before its timer finishes?
27. Is a successful Redis `PING` sufficient to close an incident?
28. Which metrics must be watched during gradual recovery?
29. With 8 replicas holding 10 permits each, what is fleet concurrency?
30. If autoscaling reaches 16 replicas keeping 10 permits/instance, what happens to the global ceiling?
31. Distinguish a hot key from a wide thundering herd.
32. Why should you never rely on Redis distributed locks when Redis itself is down?
33. How do you verify late loaders cannot write back older source versions?
34. Why must a search index's source generation be queryable/visible before cache fill?
35. Write a Definition of Recovered covering API, Redis, DB, and correctness.
36. Explain why returning 503 can be the right system-protecting behavior during an outage.

## 44. Conclusion: Protecting the Data Source Is Part of Cache Design

**Simulating Redis failure and protecting the database from overload** ties together cache keys, TTL, Caffeine, Redis, Spring Cache, stampede protection, invalidation, observability, and operations. When Redis goes down, applications must never treat every request as a MISS and dump full traffic onto the database. **Source admission, bulkheads, rate limits, deadlines, circuit breakers, and load shedding** must keep source load inside budget.

Caffeine L1 can continue serving valid entries, yet each JVM holds an independent copy governed by freshness and authorization policies. When Redis comes back, cold caches and TTL waves can spark another stampede; rely on gradual ramps, budgeted hot-set warmups, and version-guarded publishes. For sensitive or strict-freshness data, authoritative reads and failing closed outweigh HIT rates.

A drill succeeds when learners **measure the baseline, forecast source QPS, stage a controlled Redis outage, prove the DB stays inside safe budgets, preserve data correctness, and verify recovery with evidence**. Never declare victory just because Redis answers `PONG` or cache HITs rebound; verify API SLOs, DB capacity, invalidation lag, zero stale leaks, and consistent behavior across every replica.
