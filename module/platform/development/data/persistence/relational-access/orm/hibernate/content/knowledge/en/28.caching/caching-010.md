# Measuring Hits, Misses, Puts, and Query Costs After Enabling Caching

## 1. Enabling caching does not automatically make an application faster

Hibernate offers multiple caching mechanisms to cut database reads, yet **cache utilization and real-world effectiveness are two different questions**. A system with a high hit ratio can still respond slowly due to uncached queries, N+1 issues, database locks, or heavy serialization overhead. Conversely, a cache with fewer hits can still be valuable if those hits avoid very expensive queries.

When enabling caching, answer four groups of questions:

1. **Hits:** How many times did the application find valid data in the cache?
2. **Misses:** How many times did a cache lookup fail to find usable data?
3. **Puts:** How many times was data inserted into the cache?
4. **Real costs:** After enabling caching, how did SQL statement counts, database round trips, query durations, heap, GC, CPU, and application latency change?

In Hibernate, hit/miss/put metrics can come from both the **second-level cache** and the **query cache**. Measure these two separately; never merge counters of different natures into a single "hit rate".

Two contrasting results:

```text
Experiment A:
  Second-level cache hit ratio = 95%
  API p95 latency unchanged
  90% of request time sits in one uncached SQL aggregate

Experiment B:
  Second-level cache hit ratio = 55%
  Loads of Product by ID drop sharply
  API p95 latency improves significantly
```

This example merely illustrates interpretation. Deployment conclusions must rest on measurements from your project's workload, not a standalone hit ratio.

## 2. Three cache layers in a Hibernate application

Before reading statistics, distinguish the layers:

| Layer | Scope | Typical contents | Metrics to observe |
|---|---|---|---|
| First-level cache | One `Session`/`EntityManager` | Managed entities by identity | SELECT counts, entity loads, persistence context scope |
| Second-level cache (L2) | Multiple sessions within one `SessionFactory`, or cluster per provider | Entity state, collection state, natural-id data per region | L2 hits/misses/puts, region memory/evictions |
| Query cache | Cache region for results of cacheable queries | Query results by query key/parameters, per Hibernate version and result layout | Query cache hits/misses/puts, avoided SQL, and hydration costs |

High-level diagram:

```text
Application
    |
    v
Session / EntityManager
    |
    +--> First-level cache (persistence context)
    |        |
    |        +-- hit --> existing managed entity
    |        |
    |        +-- miss --> Hibernate load path
    |                        |
    |                        v
    |                 Second-level cache?
    |                    /        \
    |                 hit         miss
    |                  |            |
    |                  v            v
    |            cached state     DB SELECT
    |                  |            |
    |                  +------------+
    |                        |
    |                        v
    |                  managed entity
    |
    +--> Cacheable query
               |
               +-- Query cache hit --> cached result handling
               |
               +-- Query cache miss --> execute SQL
                                            |
                                            v
                                        cache result
```

This diagram is an explanatory model, not a strict sequence for every query/fetch plan. A query can hit the query cache and then consult L2 to materialize entities, and a cache hit does not guarantee zero SQL across the rest of the request.

## 3. First-level cache often masks L2 measurement

The first-level cache is part of the persistence context and requires no separate toggle. If the same session calls:

```java
Product a = entityManager.find(Product.class, 10L);
Product b = entityManager.find(Product.class, 10L);
```

the second call typically retrieves the same managed instance from the persistence context without querying the database or asking the second-level cache. Result:

```text
Call 1: Session does not yet have Product #10
        -> L2 lookup or database SELECT

Call 2: Session already holds Product #10
        -> returns managed instance directly inside Session
        -> does not necessarily trigger an L2 hit
```

If a benchmark loops `find()` 100 times in the same `EntityManager` and sees no SQL, that **does not prove L2 is working**.

To measure L2, create independent sessions/persistence contexts between reads, or clear the persistence context in a controlled way. In production, never clear a live business session just to bump hit counters.

## 4. What kinds of data does the second-level cache store?

Hibernate's second-level cache is configured by cache provider and region. Common data types:

- State of an entity marked cacheable.
- State of a collection association if the collection is configured for caching.
- Natural ID mappings in appropriate configurations.
- Metadata supporting cache strategy and invalidation.

Crucially: **entity caches and collection caches are two different things**.

Example:

```java
@Entity
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {
    @Id
    private Long id;

    private String sku;
    private String name;
}
```

L2 entity caching cuts reads of `Product` state by identity. With:

```java
@OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE)
private Set<ProductImage> images = new HashSet<>();
```

the collection cache can retain element/identifier references belonging to the collection. If elements are entities that are not themselves cached, Hibernate may still emit SQL to load each element's entity state. Hence a hit in the collection region does not guarantee all inner entities enjoy cache hits.

## 5. Enabling cache properties is only the first step

Example properties in a Hibernate app:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.use_query_cache=true
hibernate.generate_statistics=true
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.use_query_cache=true
spring.jpa.properties.hibernate.generate_statistics=true
```

These are merely **feature/statistics switches**, not a complete cache backend setup. You still need:

1. A cache provider compatible with your Hibernate version (e.g., JCache-based where appropriate).
2. A configured region factory matching the provider and required libraries.
3. Configured region capacity, TTL/expiry, eviction policies, and concurrency strategies.
4. Eligible entities/collections explicitly marked for caching.
5. Specific queries marked cacheable if using the query cache.

Never mark every entity cacheable simply because L2 is enabled. High-churn or massive entities cause churn, inconsistency, and memory pressure.

### 5.1. Be cautious with statistics in production

`hibernate.generate_statistics=true` is valuable during measurement and testing. Collecting statistics adds overhead; deciding whether to keep it continuously enabled in production should rely on real observation and your metrics pipeline. You can enable statistics temporarily for investigations or export selected metrics via your observability stack.

Do not let excessive SQL logging, bind parameter logging, or verbose statistic dumps skew benchmark results or leak sensitive data.

## 6. `CacheConcurrencyStrategy` affects both semantics and cost

Hibernate defines cache concurrency strategies such as:

| Strategy | General meaning | Considerations |
|---|---|---|
| `READ_ONLY` | Data essentially never updates through Hibernate | Great for immutable reference data; writes are unsuitable |
| `READ_WRITE` | Coordinates cache with writes to prevent many stale-read cases | Common for mutable entities; incurs coordination overhead |
| `NONSTRICT_READ_WRITE` | Accepts an inconsistency window in some cases | Use only when business permits slightly stale data |
| `TRANSACTIONAL` | Relies on a provider supporting transactional caches | Depends on provider and transaction platform |

Strategies are not "go-fast buttons". A strategy delivering great hit rates while causing stale reads can be functionally broken. Benchmarks must preserve consistency requirements and test read-write concurrency.

For example, a rarely changing country list fits `READ_ONLY`; continuously transacted inventory is usually not a simple cache target. Never use caching to replace optimistic locking or database constraints.

## 7. Exact meanings of hit, miss, and put

### 7.1. Hit

A **cache hit** is recorded when a cache lookup finds a valid entry able to serve the lookup at that layer.

L2 example:

```text
Session A -> find(Product #10)
             -> DB load -> L2 put

Session B -> find(Product #10)
             -> L2 hit -> no DB load needed for Product state
```

L2 hits here exclude lookups served from the first-level cache. Nor do they guarantee the request emits zero SQL for other associations.

### 7.2. Miss

A **cache miss** is recorded when a lookup finds no usable entry. A miss can lead to a DB read, though you must not equate **every miss to exactly one SELECT**:

- One SQL query can load multiple entities.
- Batch fetching or join fetching can consolidate multiple loads.
- Cache lookups may follow other load decisions.
- A query cache miss can trigger multiple entity loads.
- Lookups for uncached data types do not increment that counter.

### 7.3. Put

A **cache put** writes an entry into the cache/region per Hibernate and provider logic. It does not necessarily correspond to a database INSERT/UPDATE.

Sources of puts:

- Reading from DB and storing entity state in L2.
- Writing an entity and updating/placing the entry per strategy.
- Running a cacheable query and storing results in the query cache.
- Reloading after eviction/expiration.

Do not expect `puts = misses`. Some misses produce no puts, write paths or refreshes can generate extra puts, and put conditions depend on concurrency strategy and provider.

## 8. Two statistics groups that must not be mixed

| Counter | Cache type | What it measures |
|---|---|---|
| `secondLevelCacheHitCount` | L2 | Successful L2 lookups |
| `secondLevelCacheMissCount` | L2 | L2 lookups finding no usable data |
| `secondLevelCachePutCount` | L2 | Entries placed into L2 |
| `queryCacheHitCount` | Query cache | Cacheable queries finding cached results |
| `queryCacheMissCount` | Query cache | Cacheable queries finding no valid cached results |
| `queryCachePutCount` | Query cache | Results placed into the query cache |

Do not sum L2 hits and query cache hits into one combined ratio and call it "95% cache efficiency". The query cache can hit while entity hydration still misses L2, or vice versa.

Furthermore, do not assume `queryCacheMissCount` reflects all uncached queries. Queries **not marked cacheable** go straight to the database without counting as query cache misses.

## 9. Reading Hibernate Statistics in Java

Hibernate exposes `org.hibernate.stat.Statistics` at the `SessionFactory` level:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long l2Hits = stats.getSecondLevelCacheHitCount();
long l2Misses = stats.getSecondLevelCacheMissCount();
long l2Puts = stats.getSecondLevelCachePutCount();

long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();
```

These summary methods appear in Hibernate versions supporting `Statistics`. When upgrading Hibernate, verify API signatures and counter definitions for your target version, especially regarding regions or query cache layouts.

### 9.1. `Statistics` is `SessionFactory`-scoped

Global counters accumulate across the entire `SessionFactory`. If a server handles 1,000 concurrent requests, a single-request delta is polluted by concurrent activity.

In single-threaded integration tests with dedicated fixtures, measuring before/after a workload works cleanly. In production, measure **over time intervals and per instance**, exporting metrics to your monitoring system and correlating with endpoints via traffic segmentation or tracing.

## 10. Taking before/after metric snapshots for a workload

To avoid resetting global statistics, capture snapshots:

```java
public record CacheCounters(
    long l2Hit,
    long l2Miss,
    long l2Put,
    long queryHit,
    long queryMiss,
    long queryPut
) {
    public static CacheCounters from(Statistics s) {
        return new CacheCounters(
            s.getSecondLevelCacheHitCount(),
            s.getSecondLevelCacheMissCount(),
            s.getSecondLevelCachePutCount(),
            s.getQueryCacheHitCount(),
            s.getQueryCacheMissCount(),
            s.getQueryCachePutCount());
    }

    public CacheCounters minus(CacheCounters prior) {
        return new CacheCounters(
            l2Hit - prior.l2Hit,
            l2Miss - prior.l2Miss,
            l2Put - prior.l2Put,
            queryHit - prior.queryHit,
            queryMiss - prior.queryMiss,
            queryPut - prior.queryPut);
    }
}
```

Usage:

```java
Statistics stats = sessionFactory.getStatistics();
CacheCounters before = CacheCounters.from(stats);

runReadWorkload();

CacheCounters delta =
    CacheCounters.from(stats).minus(before);

System.out.println(delta);
```

Advantage: avoids calling `stats.clear()` on live traffic. Limitation: when multiple threads share the `SessionFactory`, the delta still aggregates activity across those threads.

In isolated integration tests, you can call `Statistics.clear()` before each scenario for cleaner comparisons; **never reset global Statistics in production just to measure one request**.

## 11. Calculating hit ratio and miss ratio properly

For a single cache type over an observation window:

```text
lookups = hits + misses

hitRatio = hits / lookups
missRatio = misses / lookups
```

If there are zero lookups (`hits + misses = 0`), the hit ratio is **undefined**; never automatically report 100% or 0% as if evidence existed.

In Java:

```java
static OptionalDouble hitRatio(long hits, long misses) {
    long lookups = hits + misses;
    return lookups == 0
        ? OptionalDouble.empty()
        : OptionalDouble.of((double) hits / lookups);
}
```

Example:

```text
Measurement window:
  L2 hits   = 800
  L2 misses = 200
  L2 puts   = 180

L2 hit ratio = 800 / (800 + 200) = 80%
L2 miss ratio = 20%
```

Puts do not enter the denominator of hit ratio. If you observe 10,000 puts from constantly changing data alongside only 800 hits, investigate cache churn and overhead rather than stopping at the hit ratio.

### 11.1. Measure over time windows

In production, cumulative counters since startup hide recent regressions. Measure deltas over windows:

- 1-minute or 5-minute windows to catch short-term swings.
- 1-hour windows to assess steady traffic.
- Compare peak vs. off-peak hours.
- Separate per instance when scaling horizontally.

A high cumulative hit ratio from last week says very little about cache behavior after today's deployment or data update.

## 12. High hit ratio does not prove high performance

Suppose:

```text
Endpoint A:
  1,000 L2 hits for a tiny lookup table
  1 uncached aggregate query taking 300 ms

Endpoint B:
  200 L2 hits for expensive entities
  100 SQL joins avoided
```

Endpoint A can boast a higher hit ratio yet worse latency. Always examine:

- **Avoided SQL count:** did SQL actually drop?
- **Saved SQL duration:** were the avoided queries expensive or trivial?
- **Cache lookup time:** how much cheaper is reading from cache than DB?
- **Write/invalidation overhead:** is the cache constantly putting/evicting?
- **Memory overhead:** heap/off-heap, GC, serialization.
- **End-to-end latency:** p50/p95/p99 for APIs and batch jobs.

Hit/miss/put counts **explain cache mechanics**; they are not the final business outcome of optimization.

## 13. How does the query cache differ from the L2 entity cache?

A query:

```hql
select p
from Product p
where p.category.id = :categoryId
order by p.id
```

does not automatically cache its result just because `Product` is L2-cached. Hibernate still must find matching Product IDs via SQL unless the query result itself is cached via the separate query cache mechanism.

The query cache applies to queries marked cacheable when query caching is enabled:

```java
List<Product> products = session.createSelectionQuery("""
    select p
    from Product p
    where p.category.id = :categoryId
    order by p.id
    """, Product.class)
    .setParameter("categoryId", categoryId)
    .setCacheable(true)
    .getResultList();
```

The first execution can miss the query cache, execute SQL, and put the result. Subsequent runs with matching query keys and still-valid data can hit. Details of stored query cache data, entity hydration, and L2 dependency vary by Hibernate version and result layout; **a query cache hit does not guarantee zero SQL across the request**.

### 13.1. Query keys depend on many factors

A cached query result is generally differentiated by:

- Query text and relevant query options.
- Bound parameter values.
- Pagination/limits and result-shaping settings.
- Filters/tenant context included in keys by Hibernate.

If every request passes unique filters, timestamps, or cursor parameters, key repetition is low. The query cache will suffer many misses/puts and few hits.

Thus query caching suits repetitive queries with high reuse and low volatility, not arbitrary search APIs by default.

## 14. A query cache hit does not guarantee zero emitted SQL

Suppose the query cache holds a list of `Product` results, while `Product` entities lack L2 state or were evicted:

```text
Cacheable query: category=15
      |
      v
Query cache hit
      |
      v
Need to build Product entities
      |
      +-- L2 available? --> cache hits
      |
      +-- L2 unavailable --> may need SELECTs for entity state
```

This behavior depends on the Hibernate version's result cache layout and projection type. For certain scalar/DTO projections, the query cache can store values directly. Never generalize one version's behavior across all versions.

When measuring the query cache:

1. Check `queryCacheHitCount`.
2. Check total SQL statements and database time.
3. Check L2 hits/misses if results return entities.
4. Check hydration/transformation time.
5. Check memory and invalidation cost.

A worthwhile query cache hit lowers **end-to-end flow cost**, not just increments a counter.

## 15. Intentionally configuring a cacheable query

Example:

```java
List<CategoryView> rows = session.createSelectionQuery("""
    select new com.example.read.CategoryView(
        c.id, c.name)
    from Category c
    where c.enabled = true
    order by c.name, c.id
    """, CategoryView.class)
    .setCacheable(true)
    .setCacheRegion("reference-category-query")
    .getResultList();
```

This is an HQL constructor projection, assuming `CategoryView` has a matching constructor. Queries with low parameter variance over rarely changing category data are strong candidates to evaluate.

By contrast, a search query with rapidly varying parameters:

```java
session.createSelectionQuery("""
    select p
    from Product p
    where lower(p.name) like :pattern
    order by p.updatedAt desc, p.id desc
    """, Product.class)
    .setParameter("pattern", pattern)
    .setCacheable(true)
    .getResultList();
```

can suffer low reuse and frequent invalidations. Marking it cacheable requires measurement rather than reflex.

### 15.1. Name regions by use case

Clear region names like `reference-category-query` separate high-reuse reference caches from volatile search caches. Even though Hibernate APIs for per-region stats vary across versions, cache providers generally expose size, eviction, expiration, and memory metrics per region.

Never dump all queries into a single unseparated region where diagnosing which query drives churn becomes impossible.

## 16. Measuring by region matters more than one grand total

Suppose a system has three entity regions:

```text
ReferenceCountry:
  hits   = 900, misses = 10, puts = 10

Product:
  hits   = 100, misses = 300, puts = 290

ShoppingCart:
  hits   = 5,   misses = 80, puts = 75
```

The overall L2 hit ratio might look decent thanks to `ReferenceCountry`, while `ShoppingCart` churns heavily and probably shouldn't be cached.

When measuring, build a per-region table:

| Region | Hits | Misses | Puts | Hit ratio | Evictions | Memory | Notes |
|---|---|---|---|---|---|---|---|
| `Product` | Measure | Measure | Measure | Compute | Provider metric | Provider metric | Read by ID |
| `Category` | Measure | Measure | Measure | Compute | Provider metric | Provider metric | Rarely changes |
| `OrderLine` collection | Measure | Measure | Measure | Compute | Provider metric | Provider metric | Large collection |
| Query region | Measure | Measure | Measure | Compute | Provider metric | Provider metric | Query reuse |

Hibernate APIs for region-level statistics vary across major versions; for instance, Hibernate 6 exposes domain-data/query region stats differently from older Hibernate 5 classes/methods. Use the API of your deployed version rather than copying Hibernate 5 code into Hibernate 6 without checking compilation.

## 17. Many puts and few hits: sign of cache churn

**Cache churn** happens when data is continually inserted into the cache yet rarely reused before being updated, evicted, or expired.

Example:

```text
Over 5 minutes:
  puts   = 10,000
  hits   = 100
  misses = 9,900
```

Numbers alone do not prove a bug since puts and misses have different semantics, yet they signal areas to investigate:

- Is there real read-after-write reuse?
- Are entries evicted because the region is too small?
- Is TTL too short?
- Are many keys read only once?
- Are query cache keys fragmented by filters/pagination?
- Does every write invalidate a broad region?
- Do multiple app nodes maintain separate local caches, diluting locality?

A put that burns CPU, serialization, and memory with zero subsequent hits is net overhead. If loading data is cheap and reuse is rare, dropping caching for that region is often better.

## 18. High misses do not automatically mean raising TTL or capacity

When miss rates are high, classify the cause first:

| Cause | Symptom | Intervention to test |
|---|---|---|
| Cold start | High misses right after deploy/start | Bounded warm-up or accept cold phase |
| Working set exceeds capacity | Continuous evictions | Increase capacity (monitoring memory) or adjust caching policy |
| TTL too short | Entries expire before next read | Tune TTL within freshness SLO |
| High key uniqueness | Each key read only once | Do not cache that workload |
| Frequent writers | Entries invalidated constantly | Separate read models or drop L2 on volatile entities |
| Overly varied query parameters | High query cache misses/puts | Cache only the stable query subset |
| Multiple nodes with local caches | Each node warms independently | Pick suitable topology, measure coherence cost |
| Query not cacheable | SQL runs while query miss counter stays low | Distinguish query cache off/bypass from misses |

Never tune configuration off a single aggregate ratio. Examine regions, time windows, working sets, evictions, request patterns, and consistency requirements.

## 19. Designing cache experiments with a baseline

A reliable experiment has at least three phases:

1. **Baseline, cache disabled:** measure queries/latency with L2/query caching off.
2. **Cold cache:** enable caching with empty regions; measure lookup, miss, and put costs.
3. **Warm cache:** repeat the workload with identical key/query distributions while entries stay valid; measure hits and SQL saved.

```text
Experiment A                Experiment B
Cache disabled              Cache enabled
      |                           |
      v                           v
Same dataset                Cold pass
Same DBMS/version                 |
Same input                        v
Same concurrency            Warm pass
      |                           |
      +-------------+-------------+
                    |
                    v
            Compare end-to-end:
            SQL, latency, CPU,
            memory, hits/misses/puts,
            DB load, correctness
```

If baseline runs without cache while warm testing uses different request counts or tenants, the comparison is invalid.

### 19.1. Do not mix cold and warm unintentionally

A benchmark looping 100 times over the same 10 IDs inside one Session only measures the first-level cache. A benchmark using new Sessions on constantly mutating data only measures cold misses.

Define the workload explicitly:

- Ratio of hot keys vs. long-tail keys.
- Interleaved writes/invalidations?
- Number of Sessions/requests?
- How often query parameters repeat?
- Cache warm-up prior to starting the timer?

There is no ideal cache configuration independent of real traffic.

## 20. L2 experiment with two independent Sessions

Suppose `Product` is marked cacheable and a cache backend is configured:

```java
SessionFactory sf = entityManagerFactory
        .unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

// Isolated test only; never clear stats in production.
stats.clear();

try (Session s1 = sf.openSession()) {
    Product first = s1.find(Product.class, 10L);
    assert first != null;
}

CacheCounters afterFirst = CacheCounters.from(stats);

try (Session s2 = sf.openSession()) {
    Product second = s2.find(Product.class, 10L);
    assert second != null;
}

CacheCounters afterSecond = CacheCounters.from(stats);
CacheCounters secondRead =
        afterSecond.minus(afterFirst);
```

If L2 already held `Product #10`, the first read might also hit. To measure cold reads cleanly, use an isolated test environment or evict the entry beforehand via the Cache API of your version.

JPA Cache example:

```java
entityManagerFactory.getCache()
    .evict(Product.class, 10L);
```

This eviction is for **isolated testing**; never evict shared production caches just to measure a single request.

Expected outcome when `Product` is cached properly with no intervening mutations:

```text
First independent Session:
    L2 miss (or bypass per test setup)
    DB SELECT
    L2 put if cache provider accepts it

Second independent Session:
    L2 hit
    no SELECT needed to read Product #10 state
```

Exact outcomes still depend on cache mode, transaction/strategy, provider, and loading paths.

## 21. Query cache experiment across separate Sessions

A cacheable query:

```java
List<Long> findActiveCategoryIds(Session session) {
    return session.createSelectionQuery("""
        select c.id
        from Category c
        where c.active = true
        order by c.id
        """, Long.class)
        .setCacheable(true)
        .setCacheRegion("active-category-ids")
        .getResultList();
}
```

In an integration test:

```java
Statistics stats = sessionFactory.getStatistics();
stats.clear();

try (Session first = sessionFactory.openSession()) {
    findActiveCategoryIds(first);
}
CacheCounters afterFirst = CacheCounters.from(stats);

try (Session second = sessionFactory.openSession()) {
    findActiveCategoryIds(second);
}
CacheCounters delta =
    CacheCounters.from(stats).minus(afterFirst);
```

If query results are cached and remain valid, the second pass increments query cache hits. This scalar projection isolates query result caching from entity state loading; if a query returns entities, also measure L2 and entity-hydration SQL counts.

Do not judge production performance from timings of two tiny iterations. Run repeated trials with warm-up, minimal heavy logging/bind tracing, and representative workloads.

## 22. Measuring SQL statements and round trips alongside cache counters

Other helpful Hibernate counters:

```java
long preparedStatements =
    stats.getPrepareStatementCount();

long entityLoads =
    stats.getEntityLoadCount();

long entityFetches =
    stats.getEntityFetchCount();

long queryExecutions =
    stats.getQueryExecutionCount();

long collectionFetches =
    stats.getCollectionFetchCount();
```

Exact counter meanings depend on Hibernate version, query type, and load path; do not treat prepared statement count as exact network round trips. JDBC batching, statement reuse, and provider behavior can decouple them.

For higher precision:

- JDBC/data-source instrumentation counting `executeQuery`, `executeUpdate`, and `executeBatch`.
- Database metrics measuring executed statements, rows scanned, buffer hits, and I/O.
- Distributed tracing capturing JDBC spans and call graphs.
- Controlled SQL logs to spot N+1 queries, though not as your sole metric.

An L2 hit might eliminate an entity fetch SELECT while the endpoint still executes 20 unrelated SQL statements. Avoided SQL is what explains latency shifts.

## 23. `queryExecutionCount` is not the same as query cache misses

Hibernate tracks separate counters for query execution and query caching. Do not interpret them as complements of a single sum:

```text
Query A: cacheable disabled
    -> SQL executes
    -> does not increment query cache misses

Query B: cacheable, no cached result yet
    -> query cache miss
    -> executes SQL, then puts

Query C: cacheable, valid cached result
    -> query cache hit
    -> skips primary query SQL
```

Hence, to evaluate **cache coverage**, measure what share of requests/query types are marked cacheable—not just hit/miss counters. A system boasting a 99% query cache hit ratio where only 1% of queries opt into caching barely lowers total DB load.

## 24. Normalizing query costs per unit of work

Aggregate counts like "dropped from 10,000 SQL to 8,000 SQL" lack context if traffic also fell. Normalize metrics:

```text
SQL statements per request
Database time per request
Cache lookups per request
Cache puts per 1,000 requests
Cache memory bytes per active key
Latency p50/p95/p99 per endpoint
```

Example:

```text
Before cache:
  5 SQL statements / product-detail request
  p95 response = 180 ms

After cache:
  2 SQL statements / product-detail request
  p95 response = 110 ms
  L2 hit ratio = 75%
```

These numbers illustrate reporting format, not guaranteed improvements. Real reports should state time window, traffic, sample size, and environment; improvements can be attributed to caching only under identical workloads.

## 25. Measuring latency distributions, not just averages

Caching can improve the median while hurting tail latency:

- Cold misses add a cache lookup before DB reads.
- Remote cache backends incur network timeouts.
- Eviction and cache serialization trigger GC pauses.
- Simultaneous query cache invalidation triggers stampedes.
- Requests hydrate huge graphs after query cache hits.

Measure:

| Metric | What it evaluates |
|---|---|
| p50 | Typical request experience |
| p95 | Impact on slower user requests |
| p99 | Tail latency, timeouts, and rare cache misses |
| Max/timeout rate | Stability during provider/cache backend incidents |
| DB p95 | Did caching genuinely offload the database? |
| JVM GC pause | Does memory overhead worsen tail latency? |

A cache improving p50 while pushing p99 past SLO may fail product requirements.

## 26. Interpreting hit ratios by data access frequency

Suppose `Product` falls into two groups:

```text
Top 100 products:
    70% of total reads

Long-tail 900,000 products:
    30% of total reads
```

If the cache holds the hot keys, hit ratios can stay high even though most Product IDs are never cached. That can be highly effective because most traffic concentrates on hot keys.

Conversely, if a batch job sequentially scans every `Product` once, L2 records massive puts with zero reuse. An application-wide hit ratio report looks bad because of the batch scan even if main endpoints perform wonderfully.

Separate metrics for:

- Online requests vs. background batches.
- Read-heavy vs. write-heavy features.
- Reference data vs. transactional data.
- Large tenants vs. small tenants where valid.
- Hot-key vs. scan workloads.

Never chase a higher global hit ratio by caching read-once data.

## 27. Entity updates and cache invalidation

When a `Product` updates via Hibernate:

```java
@Transactional
public void renameProduct(long id, String name) {
    Product product = em.find(Product.class, id);
    product.rename(name);
}
```

Hibernate coordinates L2 state per concurrency strategy. However:

- The same session holds its managed state.
- L2 updates/invalidations depend on provider/strategy.
- Query caches must invalidate cached results referencing modified tables/query spaces.
- Writers outside Hibernate are not automatically visible to Hibernate.

Therefore, benchmark **mixed reads and writes**, not just 100% read workloads. A cache achieving great hit ratios with zero writes can degrade sharply under realistic write traffic.

### 27.1. Bulk HQL and native SQL

```java
em.createQuery("""
    update Product p
    set p.active = false
    where p.discontinued = true
    """).executeUpdate();
```

Bulk mutations do not update individual managed instances in the persistence context. Hibernate handles affected cache/query spaces, yet the first-level cache can remain stale; flush/clear or refresh as appropriate.

With direct JDBC, out-of-ORM SQL, or external DB jobs, L2/query cache regions may not invalidate automatically. Design synchronization, eviction, TTL, or provider/cluster mechanisms accordingly.

### 27.2. A cache hit serving stale data is not a win

If a cache returns an unlocked `Account` status after the DB locked the account, a high hit rate causes a security/business failure. When testing, verify:

1. Cached data meets freshness requirements.
2. Updates/deletes propagate within contract timing.
3. The concurrency strategy fits the use case.
4. External writers are accounted for.

**Correctness is a prerequisite before performance.**

## 28. Query cache invalidation changes realized benefits

The query cache must verify whether results remain valid after related modifications. Hibernate uses query spaces/timestamps and version-specific invalidation logic to validate cached results.

A common pattern:

```text
Query: select products where active=true

Timeline:
    T0: query miss -> SQL -> put result
    T1: query hit
    T2: multiple Products updated
    T3: result invalidated
    T4: query miss -> SQL -> put again
```

If `Product` changes very frequently, a cacheable query on that table gets invalidated too often for results to be reused.

When evaluating query cache hits/misses/puts, view them alongside:

- Write rates per table/entity.
- Query invalidation / region eviction metrics.
- Time elapsed between puts and subsequent hits.
- Number of distinct query keys.
- Parameter reuse rates.

Never extend query cache TTL solely to hide misses if doing so violates data freshness policies.

## 29. Query cache and collection N+1

Suppose an endpoint fetches `Order` and accesses `Customer` and `OrderLines`:

```java
List<Order> orders = session.createSelectionQuery("""
    select o
    from Order o
    order by o.id
    """, Order.class)
    .setCacheable(true)
    .getResultList();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
    System.out.println(order.getLines().size());
}
```

Even when the `Order` query hits cache, accessing lazy associations can trigger many SQL queries. Query caching does not fix N+1 automatically.

Before enabling caching on a list screen, inspect the fetch plan:

- Need only a few fields? Use a DTO projection.
- Always need `Customer`? Consider a to-one join fetch or entity graph.
- Large `OrderLines`? Query separately with pagination/counts instead of loading entire collections.
- Many lazy entities of one type? Consider batch fetching.
- Can good joins and indexes solve it directly?

A clean fetch plan usually delivers more durable wins than caching over redundant queries.

## 30. Distinguishing the database buffer cache from Hibernate caches

A SQL query that misses Hibernate L2 can still be fast because the database already holds index/data pages in its buffer cache. Conversely, a Hibernate cache hit saves a network round trip yet saves little DB CPU if the query itself was trivial.

```text
Hibernate L2 / Query cache   <-- application side
           |
           v
       JDBC / Network
           |
           v
Database buffer/page cache  <-- database side
           |
           v
      Disk / storage
```

Never confuse:

- "Hibernate cache miss" with "database read from disk".
- "Database buffer cache hit" with "Hibernate second-level cache hit".
- "SQL query ran" with "query did physical disk I/O".

Examine both Hibernate cache statistics and DB buffer/IO metrics. Ask whether application-layer caching reduces total cost enough to justify consistency and memory complexity.

## 31. Memory and serialization costs

An L2 entry is not free:

- Objects or serialized bytes consume on-heap/off-heap RAM.
- Providers store metadata for expiry/eviction/versioning.
- Clustered caches add network and serialization overhead.
- Query cache entries can retain large result sets.
- Garbage collection can rise when caches live on the JVM heap.

Caching 100,000 entities with large serialized payloads can create memory pressure exceeding SQL savings. Measure cache entry counts/sizes, heap usage, GC pauses, and evictions.

A disciplined approach:

1. Cache only read-mostly entities with proven reuse.
2. Avoid caching huge graphs/collections just because mappings permit it.
3. Size region capacity to the active working set.
4. Re-measure hit ratios after tuning capacity.
5. Track evictions/expirations to understand why misses happen.

Growing cache capacity toward a 100% hit ratio can destabilize the app with heap exhaustion.

## 32. Multi-node setups and cache topology

In multi-instance applications:

```text
Node A                     Node B
SessionFactory A           SessionFactory B
L2 cache A                 L2 cache B
       \                      /
        \                    /
         \-- Shared Database-/
```

When each node runs a local cache:

- Warming Node A's cache does not warm Node B.
- Updates on Node A need an invalidation/consistency strategy for Node B.
- Scaling out can dilute cache locality and lower hit ratios.
- Deployments/restarts can cause simultaneous cold starts.

With distributed/clustered caches, also measure network latency, replication/invalidation traffic, serialization, and failure modes.

Two systems both showing a 90% hit ratio can exhibit drastically different latencies if one cache is in-process while the other sits across a network hop.

## 33. Cache stampedes and expiration timing

When a popular key expires, hundreds of requests query simultaneously:

```text
Time T: hot cache key expires
        |
        +-- Request 1 -> miss -> DB
        +-- Request 2 -> miss -> DB
        +-- Request 3 -> miss -> DB
        +-- ...
        +-- Request N -> miss -> DB
```

This is a *cache stampede*. Counters show miss/put spikes, though 1-hour averages may hide the p99 latency spike at that moment.

Depending on provider/architecture, consider:

- Per-key load coordination / single-flight at an appropriate layer.
- Pre-warming ultra-hot data before opening traffic.
- Staggered expiry/jitter in caches where the application controls TTL.
- Ensuring the database survives miss bursts.
- Rate limiting or graceful degradation on non-critical read paths.

Do not assume Hibernate L2 or the query cache handles all stampedes automatically; capabilities depend on provider and topology.

## 34. Stale data, TTL, and freshness SLOs

High hit ratios can coexist with stale data. Before turning caching on, answer:

| Data type | Staleness tolerance | Guidance |
|---|---|---|
| Rarely changing country list | Can be long | `READ_ONLY` or long-lived cache with explicit refresh workflow |
| Product marketing info | May tolerate brief delay per business | L2 `READ_WRITE` or tailored TTL |
| Changing selling prices | Usually needs high accuracy | Explicit invalidation/transaction rules |
| Inventory counts | Usually needs strict accuracy at checkout/order | Never rely on cache as final decision source |
| Access permissions, account locks | Sensitive to stale state | Strict sync mechanisms or avoid inappropriate caching |

TTL does not replace transaction isolation or version checks. Cache strategies must satisfy business correctness; if they cannot, avoid caching that data.

## 35. Measuring caching in production

If using Micrometer/Prometheus or another metrics stack, you can expose counters:

```text
hibernate_l2_hits_total
hibernate_l2_misses_total
hibernate_l2_puts_total

hibernate_query_cache_hits_total
hibernate_query_cache_misses_total
hibernate_query_cache_puts_total
```

These are **illustrative metric names**, not guaranteed defaults across every Hibernate/Micrometer version. In deployment, use exact metric names from your instrumentation and avoid duplicate counter registrations.

Attach low-cardinality labels:

- Service/instance.
- Cache type.
- Region if the region count is bounded.
- Environment.

Never put entity IDs, user IDs, or raw query parameters into metric labels: this causes cardinality explosions and leaks sensitive values.

### 35.1. Alert on cost, not hit ratio alone

Examples of correlated alert signals:

- L2 hit ratio drops suddenly **and** DB SELECT QPS climbs.
- Query cache misses/puts surge **and** p95 latency rises.
- Evictions climb **and** heap/GC pressure spikes.
- Cache backend timeouts **and** DB read latency rise.
- Cache hits look great while API p99 worsens due to an uncached query.

These are alert design guidelines; no single threshold fits every application.

## 36. Sample before/after caching report

| Metric | Before cache | After cache (cold) | After cache (warm) | Conclusion |
|---|---:|---:|---:|---|
| Requests/sec | Measure | Measure | Measure | Same load level? |
| L2 hits/misses/puts | N/A | Measure | Measure | Cache lookup pattern |
| Query hits/misses/puts | N/A | Measure | Measure | Query reuse |
| JDBC SQL/request | Measure | Measure | Measure | How much SQL avoided? |
| DB time/request | Measure | Measure | Measure | Lower DB cost? |
| API p50/p95/p99 | Measure | Measure | Measure | Do users benefit? |
| DB CPU/IO | Measure | Measure | Measure | Lower DB load? |
| JVM heap/GC | Measure | Measure | Measure | How much memory used? |
| Cache evictions | N/A | Measure | Measure | Right capacity? |
| Correctness/freshness | Verified | Verified | Verified | Zero out-of-policy staleness |

Never report hit ratios alone. A successful rollout cuts SQL, improves latency, or lowers DB load **while preserving correctness**.

## 37. Testing cache updates

An integration test should:

1. Create `Product` and commit.
2. In Session A, read `Product #10` to warm L2.
3. In Session B, read again and observe hits.
4. In another transaction, update `Product #10` and commit.
5. In a new Session C, read again and assert the new state per concurrency strategy.
6. Record SQL/L2 hit/miss/put stats to verify the invalidation path.

Never hold Session A open end-to-end expecting it to see new state: the first-level cache keeps its identity map and can retain older state per transaction isolation.

Test skeleton:

```java
@Test
void cacheDoesNotHideCommittedProductUpdate() {
    // prepareProductAndCommit(productId, "Old");
    //
    // inNewSession(() -> load(productId));
    // inNewSession(() -> load(productId)); // warm L2
    //
    // inNewTransaction(() -> rename(productId, "New"));
    //
    // String observed = inNewSession(
    //     () -> load(productId).getName());
    // assertEquals("New", observed);
}
```

This is a test-design skeleton; helpers and transaction boundaries must be implemented concretely. For distributed caches, test reads/writes across separate nodes.

## 38. Testing query cache invalidation

Suppose a cacheable query:

```hql
select p.id
from Product p
where p.active = true
order by p.id
```

Scenario:

1. Run query from Session A to cache the list.
2. Run query from Session B to confirm reuse.
3. Update one `Product` from `active=true` to `active=false` and commit.
4. Run query from Session C with the same parameters.
5. Assert the deactivated `Product` no longer appears in results.

Test across:

- Updates via Hibernate managed entities.
- Bulk HQL mutations.
- Native SQL/JDBC/out-of-band writers if your architecture uses them.

Out-of-Hibernate write paths may require explicit invalidation or prohibition against editing cached datasets. If out-of-band writes exist, make them part of your cache consistency design.

## 39. Testing region capacity and eviction

Cache providers bound entries/memory. When the working set exceeds capacity:

```text
Read key 1 --> put
Read key 2 --> put
...
Read key N --> cache full
Read key N+1 --> evicts one or more entries
Read key 1 again --> may miss
```

To evaluate:

- Run workloads with working sets smaller than, near, and larger than capacity.
- Measure hits/misses/puts and eviction metrics.
- Measure heap/off-heap memory and GC.
- Measure latency across cold/warm states and under cache pressure.
- Confirm the provider's eviction policy works as configured.

Never automatically increase cache capacity when evictions rise: if keys have low reuse, adding RAM may barely help.

## 40. A/B or canary testing when enabling caching

In high-traffic systems, flipping L2/query caching on across all nodes at once can cause:

- Cold-start spikes.
- Memory pressure.
- p99 latency shifts.
- Multi-node cache consistency issues.
- Unexpected invalidation load.

Canarying helps:

```text
Baseline group: current cache configuration
Canary group:   new cache configuration
                under equivalent workload
                      |
                      v
         Compare request latency, DB QPS,
         error rate, cache metrics, memory
                      |
                      v
             Rollout / rollback decision
```

Canaries are only meaningful when traffic allocation and data locality match. A canary node receiving sparse traffic or different hot-key ratios from baseline produces misleading conclusions.

## 41. Common cache measurement pitfalls

| Observation | Why it is wrong or incomplete | Fix |
|---|---|---|
| Calling `find` repeatedly in one Session and claiming L2 hit | First-level cache served the entity | Use independent sessions when measuring L2 |
| Cache hit ratio = 100% with hits=0, misses=0 | Zero lookups occurred | Report N/A, check whether cache is actually invoked |
| Summing query hits and L2 hits | Two different lookup layers | Report metrics separately |
| Putting `puts` in hit ratio denominator | Puts are not lookups | `hits / (hits + misses)` |
| SQL dropped yet API isn't faster | Bottleneck sits elsewhere | Measure end-to-end latency and DB time |
| Query cache hits yet SQL remains | Entity hydration, lazy associations, or other queries | Inspect SQL trace, L2, and fetch plans |
| Query cache misses low yet DB QPS high | Uncacheable queries still hit DB | Measure cache coverage |
| Many puts, few hits | Churn or cold scans | Inspect reuse, TTL, capacity |
| High hits yet wrong data returned | Stale cache / invalidation gap | Test read-after-write correctness |
| Resetting Statistics amid production traffic | Wipes counters and skews reports | Take delta snapshots over time |
| Hibernate stats show no evictions | Evictions happen inside cache provider | Collect provider-level metrics too |
| Benchmarking on H2 instead of target DB | Different SQL and optimizer | Benchmark on target DBMS/version |
| Single-run benchmark | JIT/cache/warm-up bias | Multiple iterations, full latency distribution |
| Query-caching every search query | High key cardinality, invalidation | Cache only use cases with real reuse |
| Raising TTL to inflate hits | Can violate freshness | Honor correctness policies |
| Caching huge objects | Memory/GC/serialization overhead | Cap regions and cache hot data only |
| Missing tenant isolation | Cached results leak across tenants | Test tenant keys/filters/RLS |

## 42. Evidence-based optimization workflow

**Step 1 — Pick one clear use case.** For example, Product detail, category lookup, or top-selling products; avoid starting by "enabling cache everywhere".

**Step 2 — Identify access pattern.** Read by ID or query? Repeated keys? Read/write ratio? Data size? Required freshness?

**Step 3 — Choose the right cache type.** L2 entity/collection for identity access; query cache when query keys repeat and invalidation is manageable.

**Step 4 — Configure provider/regions.** Concurrency strategy, TTL, capacity, eviction, multi-node topology, and monitoring.

**Step 5 — Measure baseline.** SQL/request, DB time, API p50/p95/p99, heap/GC, CPU, error rate.

**Step 6 — Measure cold and warm.** Use independent Sessions so first-level caching does not mask L2; track query cache hits/misses/puts separately.

**Step 7 — Analyze by region.** Track hits/misses/puts over time, puts/evictions, and reload costs. Distinguish cache coverage from miss ratio.

**Step 8 — Measure system impact.** SQL/round trips avoided, DB CPU/IO, JVM memory/GC, locks, and tail latency.

**Step 9 — Verify consistency.** Test updates/deletes, bulk mutations, out-of-band writes, tenant isolation, and distributed-cache behavior.

**Step 10 — Decide.** Keep caching if latency/DB cost savings are clear and correctness/overhead meet SLOs; otherwise narrow regions, adjust policies, or turn caching off.

## 43. Selection and interpretation flowchart

```text
                Slow requests / high DB load
                           |
                           v
           Repeated queries or entity reads?
                    /              \
                   NO              YES
                   |                |
                   v                v
            Optimize SQL/fetch   Accessed by ID?
            /indexes first        /          \
                                YES           NO
                                 |             |
                                 v             v
                           Try L2 cache    Query keys repeat?
                                              /      \
                                            YES       NO
                                             |         |
                                             v         v
                                     Try query cache  Optimize query
                                             |        /fetch plan
                                             |
                        +--------------------+
                        |
                        v
                 Measure hits / misses / puts
                        |
                        v
               Measure SQL + latency + memory
                        |
                        v
               Verify stale/read-after-write
                        |
                        v
                Benefits > costs & risks?
                   /              \
                 YES               NO
                  |                 |
                  v                 v
               Rollout       Adjust policy / drop cache
```

## 44. Summary

Measuring caching in Hibernate starts at **the right cache layer**. The first-level cache belongs to a single Session and can trick tests into thinking L2 hit. The second-level cache enables reusing entity/collection state across Sessions. The query cache applies only to queries marked cacheable and carries its own query-key and invalidation mechanics.

The three core counters are **hit**, **miss**, and **put**. Hits and misses determine the hit ratio for a single cache type over an observation window; puts indicate writes into the cache and do not belong in the hit ratio denominator. Read L2 and query cache separately, then break down by region and traffic pattern. A high hit ratio guarantees neither low latency nor accurate data.

A valid evaluation compares **baseline, cold cache, and warm cache** on the same DBMS and workload, using multiple Sessions to exclude first-level effects while measuring SQL/request, DB time, p50/p95/p99, CPU, heap/GC, and cache-provider evictions. Then verify updates, deletes, bulk HQL/JDBC, multi-node consistency, and tenant isolation.

**The goal is not a 100% hit ratio, but lower query costs and better user experience while preserving data correctness.** Keep caching only when clear evidence shows the benefits outweigh memory, invalidation, complexity, and operational risks.
