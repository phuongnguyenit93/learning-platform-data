# Measuring Cache Effectiveness Before Broadly Enabling It

Enabling caching in Hibernate can make some read operations faster, but **having cache enabled does not automatically mean the application is faster**. A region with a 95% hit ratio can still waste RAM, increase GC, add synchronization overhead across nodes, or return stale data. Conversely, a 40% hit ratio can still be worthwhile if those hits eliminate very expensive database queries.

Before enabling caching across all entities or queries, measure with a representative workload:

- Do cache hits actually avoid database round trips?
- How do p50, p95, p99 latency and throughput change?
- How many hits, misses, puts, evictions, and expirations occur in each region?
- How much do heap, off-heap, allocation rate, and GC pauses increase?
- Do write frequency and invalidation cause the cache to be continuously cleared?
- Do application nodes observe changes according to the required consistency policy?
- Can tenants or users see each other's data through the cache?
- Does the cost of cache lookup, serialization, and networking outweigh the benefits?
- When the cache is cold, a node restarts, or the provider loses connectivity, does the application continue operating safely?

**The reliable approach is to measure a baseline with caching off, enable a narrowly scoped cache region, run the same workload, and compare the results.** This lesson focuses on Hibernate second-level cache and query cache, while distinguishing them from the persistence context's first-level cache and database-side caching.

## 1. Four Frequently Confused Cache Layers

A Hibernate application can involve multiple cache layers:

| Layer | Scope | What does it store? | What does it avoid? |
|---|---|---|---|
| First-level cache (L1) | One Session/EntityManager | Entity instances and persistence context state | Reloading the same identity within the context |
| Second-level cache (L2) | Shared across SessionFactory | Entity, collection, and natural-id state | Some SELECTs and hydration from the DB |
| Query cache | Shared by query regions | Query results, usually IDs/scalar values plus metadata | Re-executing some SELECTs |
| Database/OS buffer cache | Database/OS side | Data and index pages | Some physical disk I/O |

```text
Application request
       |
       v
EntityManager / Hibernate Session
       |
       +--> L1 persistence context
       |      (identity map, always present)
       |
       +--> Query cache (if the query is cached)
       |      |
       |      +--> query result keys/values
       |      +--> timestamp/invalidation metadata
       |
       +--> L2 cache
       |      |
       |      +--> entity regions
       |      +--> collection regions
       |      +--> natural-id regions
       |
       v
JDBC / Database
       |
       +--> database buffer cache
       +--> storage
```

A query might not emit SQL because L1 already holds the entity, because the query cache returns the result, or because L2 holds the entity state. Those cases mean different things when measuring.

**Do not conclude that L2 cache is effective from a test that runs repeatedly on the same EntityManager.** The second call may only be an L1 hit while L2 is not used at all.

## 2. First-Level Cache Is the Baseline You Must Control

A Hibernate Session/EntityManager always has a persistence context:

```java
PurchaseOrder first =
    entityManager.find(PurchaseOrder.class, 10L);

PurchaseOrder second =
    entityManager.find(PurchaseOrder.class, 10L);

assert first == second;
```

Within the same persistence context, Hibernate usually returns the same managed instance for the same entity identity. The second `find` may not need a SELECT even when L2 cache is disabled.

To measure L2, create a **new Session/EntityManager** for each read pass or clear the persistence context:

```java
entityManager.clear();

PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 10L);
```

`clear()` removes L1 managed state, but **does not clear L2 cache**. This is useful for checking whether L2 serves the subsequent request.

### Why Not Just Call `find` Twice?

If both calls are in the same transaction and the same EntityManager, you are measuring L1's identity map. Such a benchmark does not prove L2 has value across independent requests.

## 3. What Is the Second-Level Cache?

The L2 cache holds state for entities/collections configured for caching, with a scope wider than a single Session. Different Sessions can reuse that state.

```text
Session A:
  find Customer#42
    -> L2 miss
    -> SELECT database
    -> put Customer#42 into L2

Session B:
  find Customer#42
    -> L1 miss
    -> L2 hit
    -> no entity SELECT needed
```

L2 cache can reside in heap, off-heap, or a remote/distributed cache depending on the provider. Hibernate defines the integration contracts and cache regions; the provider handles storage, eviction, expiry, clustering, and certain consistency semantics.

L2 cache is **not an automatic full copy of the database**. Only entities/collections properly configured participate, and the mapping/cache strategy must be compatible with the workload.

## 4. Query Cache Differs from L2 Entity Cache

Query cache stores the results of a query marked cacheable. For entity queries, the result typically contains identifiers and required metadata; Hibernate still needs entity state from L1/L2 or the database to materialize entity objects.

```text
Query cache hit:
  Query "orders by status=PAID"
       |
       v
  Cached result IDs: [10, 11, 15, 18]
       |
       +--> L2 has entities -> reuse entity state
       |
       +--> L2 misses -> fetch missing entity state from DB
```

Therefore, **a query-cache hit does not necessarily mean zero database access**. If entity state is not in L2, Hibernate may need SELECTs to load them.

The query cache also tracks related query spaces/tables for invalidation when data changes. Queries whose results change constantly can be invalidated frequently and offer little benefit.

## 5. Database-Side Caching Is Not Hibernate L2 Cache

Databases typically have their own buffer cache. A query may still send SQL over JDBC, while the database reads pages from memory instead of storage.

| Scenario | Does Hibernate send SQL? | Does DB execute the query? | Can disk I/O be avoided? |
|---|---:|---:|---:|
| L1 hit | Usually no | No | Not applicable |
| L2 entity hit | May skip entity SELECT | Maybe not | Can avoid DB round trip |
| Query cache hit + L2 entity hit | May skip main SELECT | Maybe not | Can avoid DB work |
| Query cache hit + L2 miss | May run entity SELECT | Yes | Can use DB buffer cache |
| No ORM cache but warm DB buffer | Yes | Yes | Can avoid physical disk I/O |

If you only measure database CPU or physical reads, you may miss L2's benefit of reducing JDBC round trips and Hibernate hydration. Conversely, if you only measure ORM cache hit ratio, you may overlook the DB buffer cache that already makes SELECTs very cheap.

## 6. Choosing Data Worth Considering for Caching

Caching usually helps with data that:

- Is read far more often than written.
- Is accessed repeatedly by many requests.
- Has bounded size and cardinality.
- Can tolerate the consistency semantics of the cache strategy.
- Has clear invalidation when changed.
- Does not contain sensitive data or complex isolation rules.
- Carries substantial database load cost on reads.

| Data | Initial suitability | Why |
|---|---|---|
| Rarely changing country/province lists | High | Read-heavy, rare invalidation |
| Product category/reference data | Potentially high | Many requests read the same IDs |
| Rarely changing tenant configuration | Potentially high | Repeated lookups, requires tenant isolation |
| Frequently updated user profile | Needs measurement | Complex invalidation and privacy |
| Continuously updated shopping cart | Usually low for default L2 | Write-heavy, consistency matters |
| Real-time inventory/stock | Caution | Stale values can cause business errors |
| Large audit history | Query-dependent | Complex retention and access control |
| Random one-time records | Usually low | Little reuse, consumes capacity |

These are initial hypotheses. Final decisions must rest on hits/misses, latency, memory, update rate, and consistency requirements.

## 7. Configuring an Entity for L2 Cache

Hibernate must have second-level caching configured, and the entity must be marked/mapped appropriately for caching.

Hibernate annotation example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Table(name = "product_categories")
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.product-category"
)
public class ProductCategory {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected ProductCategory() {}
}
```

`READ_ONLY` fits when data is practically immutable over its cache lifetime. If the application needs to update this entity, choose another strategy or omit caching.

You can combine JPA `@Cacheable` depending on shared cache mode configuration, though Hibernate's `@Cache` annotation is commonly used to specify a particular concurrency strategy and region. Do not confuse `jakarta.persistence.Cacheable` with `org.hibernate.annotations.Cache`.

### SessionFactory-Level L2 Configuration

A common property:

```properties
hibernate.cache.use_second_level_cache=true
```

An appropriate cache region factory/provider is also required. Hibernate ORM core does not automatically ship a production-ready distributed cache; provider integration and version-compatible dependencies must be installed separately.

## 8. Configuring the Cache Provider

Hibernate uses `RegionFactory` to integrate with a cache provider. Ecosystem options may include JCache integration, Infinispan, or a version-compatible provider.

Conceptual configuration example:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=<provider-region-factory-class>
```

Exact class names depend on the Hibernate version and provider artifact. For example, JCache integration in some Hibernate lines uses a class similar to `org.hibernate.cache.jcache.internal.JCacheRegionFactory`; verify the exact module/version and actual provider.

For Spring Boot:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.region.factory_class=<provider-class>
```

Do not copy a provider class name from Hibernate 5 documentation into a Hibernate 6/7 application without confirming compatibility. Check startup logs to ensure Hibernate actually initializes the intended RegionFactory and regions.

## 9. Enabling Hibernate Statistics for Measurement

To collect ORM metrics:

```properties
hibernate.generate_statistics=true
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Accessing Statistics:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

statistics.setStatisticsEnabled(true);
```

If already enabled via bootstrap config, calling `setStatisticsEnabled(true)` again is unnecessary. Verify the API and runtime toggling support for your Hibernate version.

Statistics are typically **aggregated counters scoped to SessionFactory**, not isolated per request by default. When multiple requests run concurrently, counter deltas across a measurement window may include activity from other requests.

## 10. Key L2 Cache Counters

Commonly observed counters:

```java
long hits = statistics.getSecondLevelCacheHitCount();
long misses = statistics.getSecondLevelCacheMissCount();
long puts = statistics.getSecondLevelCachePutCount();
```

Meaning:

- **Hit:** the ORM found the entry in the second-level cache for the tracked operation.
- **Miss:** the lookup did not find a matching entry.
- **Put:** state was placed into L2 according to the caching mechanism.

Hit/miss/put are useful counters, but exact semantics can vary by cache access type, provider, and Hibernate version. Read the version-matched Javadocs when comparing figures across environments.

### Basic Hit Ratio

\[
\text{Hit Ratio} =
\frac{\text{Hits}}{\text{Hits}+\text{Misses}}
\times 100\%
\]

For example, with 8,000 Hits and 2,000 Misses, hit ratio = 80%. Do not compute the ratio if the denominator is 0. Do not lump query cache hits together with L2 entity hits and call it the "L2 hit ratio".

### Why Hit Ratio Alone Is Not Enough

- A hit might serve a lookup that was already cheap.
- A miss might trigger a very expensive query.
- A query-cache hit might still require SELECTing entity state.
- A high hit ratio might coincide with heavy eviction/invalidation.
- One hot region can mask a cold region.
- A global ratio does not tell you which region should be enabled.

## 11. Measuring Query-Cache Counters Separately

Hibernate Statistics typically provides these counters:

```java
long queryHits = statistics.getQueryCacheHitCount();
long queryMisses = statistics.getQueryCacheMissCount();
long queryPuts = statistics.getQueryCachePutCount();
```

These are **query cache** metrics, separate from L2 entity/collection cache.

A query cache hit only indicates that cached query results were used according to provider semantics. If the result holds entity identifiers and L2 lacks some entities, the database may still be queried to materialize state.

Track query cache hits/misses/puts, L2 hits/misses/puts, JDBC statement count, database query count, entity load/fetch count, and latency together. If query cache hits increase while database SELECT count barely drops, entity state may still be loading or the query cache is not the main bottleneck.

## 12. Region-Level Statistics

L2 cache is divided into regions:

```text
reference.product-category
reference.country
entity.Customer
entity.PurchaseOrder
collection.PurchaseOrder.lines
natural-id.Customer
```

Modern Hibernate Statistics APIs can expose region-specific details, for example via `getDomainDataRegionStatistics(regionName)` or corresponding statistics interfaces.

Illustrative example:

```java
var regionStats =
    statistics.getDomainDataRegionStatistics(
        "reference.product-category"
    );

long regionHits = regionStats.getHitCount();
long regionMisses = regionStats.getMissCount();
long regionPuts = regionStats.getPutCount();
```

Method names, region APIs, and metric availability depend on the Hibernate major/minor version. Some providers also expose their own metrics for size, eviction, expiry, off-heap, and network operations.

### Why Region-Level Visibility Matters

| Region | Hits | Misses | Hit ratio |
|---|---:|---:|---:|
| ProductCategory | 90,000 | 10,000 | 90% |
| CustomerProfile | 2,000 | 18,000 | 10% |
| PurchaseOrder | 15,000 | 5,000 | 75% |

The global ratio may look fairly good, yet CustomerProfile is missing heavily. That region may not be worth caching, or its capacity/TTL/invalidation may need adjustment.

Never enable caching broadly just because the global hit ratio meets a nice threshold.

## 13. Collecting Metrics from the Cache Provider

Hibernate Statistics does not necessarily provide every metric needed. The cache provider may measure:

- Current entries.
- Heap/off-heap/disk usage.
- Evictions.
- Expirations.
- Load time and load failures.
- Put/update/remove latency.
- Serialization/deserialization time.
- Network traffic.
- Cluster replication/invalidation delay.
- Lock contention.
- Queues/backlogs in a distributed cache.

| Category | Metric | Question |
|---|---|---|
| Utilization | Entries/size | Does the cache fit in RAM? |
| Effectiveness | Hit/miss | Is data actually being reused? |
| Churn | Put/eviction/expiry | Are entries constantly rotating? |
| Latency | Get/put time | Is the cache faster than the DB? |
| Reliability | Errors/timeouts | Is the provider causing request failures? |
| Cluster | Replication/invalidation delay | Do other nodes see updates in time? |
| JVM | Heap, allocation, GC pause | Is caching causing memory pressure? |

Exact metric names and APIs depend on the provider. Wire provider metrics into monitoring by region and instance so you can pinpoint where costs arise.

## 14. Taking Counter Snapshots Before and After a Workload

Example counter-measurement snippet:

```java
record CacheSnapshot(
    long l2Hits,
    long l2Misses,
    long l2Puts,
    long queryHits,
    long queryMisses,
    long statements,
    long entityLoads
) {}

static CacheSnapshot snapshot(Statistics s) {
    return new CacheSnapshot(
        s.getSecondLevelCacheHitCount(),
        s.getSecondLevelCacheMissCount(),
        s.getSecondLevelCachePutCount(),
        s.getQueryCacheHitCount(),
        s.getQueryCacheMissCount(),
        s.getPrepareStatementCount(),
        s.getEntityLoadCount()
    );
}
```

Measuring the delta:

```java
Statistics stats = sessionFactory.getStatistics();

CacheSnapshot before = snapshot(stats);

runRepresentativeWorkload();

CacheSnapshot after = snapshot(stats);

long l2HitsDelta = after.l2Hits() - before.l2Hits();
long l2MissesDelta = after.l2Misses() - before.l2Misses();
long statementsDelta =
    after.statements() - before.statements();
```

This example uses Java records/Statistics APIs that may require adjustment for your Java/Hibernate version.

**Never call `statistics.clear()` amid production traffic** just to capture counters for one request. Statistics are aggregated; resetting discards monitoring data for concurrent requests. In an isolated benchmark, resetting before each run can be appropriate.

## 15. Why Measure SQL Count Alongside Cache Hits?

A test showing 10,000 L2 hits and 1,000 misses looks great. Yet if the workload still emits 2,000 statements, caching might only help a few entity lookups while other queries continue running.

Measure simultaneously:

- `prepareStatementCount` delta.
- Database-side statement count or query logs.
- Query execution count.
- Entity loads/fetches.
- Latency by query shape.
- End-to-end request latency.

Illustrative hypothetical figures:

| Case | L2 hits | JDBC statements | p95 latency |
|---|---:|---:|---:|
| Without L2 | 0 | 1,200 | 480 ms |
| With L2 | 9,000 | 250 | 180 ms |

These are illustrative numbers, not an actual benchmark. They show cache hits paired with fewer statements and lower latency, though you must still validate workload, concurrency, and data freshness.

If hits rise while statements/latency stay flat, inspect which region and query produced the hits and whether real work was actually avoided.

## 16. Measuring Cold Cache and Warm Cache Separately

A cache has two operating states:

- **Cold:** node just started, cache is empty, or most entries have not yet been loaded.
- **Warm:** workload has accessed enough data for the cache to hold the working set.

Benchmarks running only on a warm cache hide cold-start costs. Benchmarks running only on a cold cache conceal steady-state benefits.

```text
Run A: cold cache
  -> clear isolated test cache / restart test provider
  -> execute workload
  -> record misses, puts, latency, DB load

Run B: warm cache
  -> run warm-up workload
  -> execute same workload again
  -> record hits, statements, latency, memory

Run C: steady-state mixed workload
  -> reads + writes + concurrency
  -> observe invalidations, evictions, tail latency
```

Do not clear caches in production to stage a cold run. Use a separate test environment/cluster or an isolated test dataset.

## 17. Controlling L1 in Benchmarks

Each L2 benchmark pass should open a fresh persistence context:

```java
PurchaseOrder loadInFreshSession(Long id) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            PurchaseOrder order =
                session.find(PurchaseOrder.class, id);

            tx.commit();
            return order;
        } catch (RuntimeException e) {
            tx.rollback();
            throw e;
        }
    }
}
```

This is pseudocode illustrating the lifecycle; returning an entity outside the session can leave lazy associations unusable. Benchmarks should read scalars/DTOs or collect metrics inside the session rather than serializing a detached graph.

For each read pass:

- Use a fresh Session to avoid L1 hits.
- Keep L2 intact to measure reuse across sessions.
- Avoid accidentally enabling query cache if your goal is measuring entity L2 alone.
- Record DB statements and region counters.
- Ensure transaction/connection setup matches production.

## 18. Enabling Query Cache Separately

L2 entity cache and query cache are distinct features. A common property:

```properties
hibernate.cache.use_query_cache=true
```

Then the query itself must be marked cacheable.

Hibernate Query API example:

```java
List<PurchaseOrder> orders = session
    .createSelectionQuery(
        "from PurchaseOrder o where o.status = :status",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .setCacheable(true)
    .setCacheRegion("query.orders-by-status")
    .getResultList();
```

`createSelectionQuery` fits certain Hibernate 6 versions; other versions may use `createQuery`. JPA queries can also use a Hibernate-specific hint:

```java
query.setHint("org.hibernate.cacheable", true);
```

Verify hint names and overloads for your version. Enabling global query cache alone does not automatically cache every query; each query must be configured as cacheable.

## 19. Measuring Query Cache Independently from Entity L2 Cache

If the goal is to verify whether query cache avoids SQL, design tests that separate the two:

1. Disable L2 entity cache or use a non-cached entity type to isolate query-cache behavior if appropriate.
2. Enable query cache.
3. Run the query the first time to populate the result cache.
4. Re-run the query in a fresh Session.
5. Observe query cache hit/miss and database statement count.
6. Repeat with entity state present vs. absent in L2.
7. Update a related query space and verify invalidation.

Query cache can hit while entity loads still happen if L2 does not hold the entity state. Do not combine counters and declare that the query cache eliminated database access.

## 20. Query Cache Does Not Fit Every Query

Good candidates are typically queries that:

- Are called repeatedly with the same parameters.
- Change results relatively infrequently.
- Touch query spaces that are rarely updated.
- Return small, bounded result sets.
- Carry enough DB cost to justify caching.
- Have straightforward invalidation semantics.

Poor candidates are typically:

- Queries containing current timestamps or random parameters.
- Queries returning hundreds of thousands of IDs.
- Queries updated continuously.
- One-off queries.
- Queries with very high parameter cardinality.
- Queries depending on user permissions without a cache key/security context designed accordingly.

A query with a high hit ratio but huge cached results can still consume excessive memory and serialization time.

## 21. Query Cache Invalidation and the Timestamp Region

The ORM query cache needs to know which query spaces/tables have changed so it does not serve stale results. Hibernate uses metadata timestamps / an invalidation region for the query cache mechanism.

When a related table is written to, query result cache entries can become stale/invalidated. If a table changes constantly, query caches for queries depending on that table may be invalidated frequently.

Measure:

- Query cache puts/hits/misses.
- Provider invalidations/evictions if observable.
- Write rate of query spaces.
- How often entries live long enough to be hit again.
- Cost of updating timestamp/invalidation metadata.
- Cluster replication/invalidation latency.

Do not look solely at hit ratio; understand **how long a cache entry survives before being invalidated**.

## 22. Cache Concurrency Strategies

Hibernate supports common concurrency strategies via `CacheConcurrencyStrategy`:

| Strategy | Idea | When appropriate |
|---|---|---|
| `READ_ONLY` | Immutable data / never updated via ORM | Rarely or never changing reference data |
| `READ_WRITE` | Coordinates updates with cache via locks/soft-locks per provider | Mutable data needing stronger consistency |
| `NONSTRICT_READ_WRITE` | Allows a brief stale window | Data that tolerates staleness per policy |
| `TRANSACTIONAL` | Transactional cache with compatible provider/infrastructure | Strong transaction semantics needed and provider supports it |

This is not purely a performance choice. Strategy governs correctness, invalidation, and multi-node coordination. Exact guarantees depend on Hibernate version, cache provider, and transaction integration.

### Do Not Choose NONSTRICT Just Because It Is Faster

If the value represents inventory, credit limits, or payment status, stale data can cause business errors. Caching must not weaken a consistency contract required by the business.

## 23. READ_ONLY for Reference Data

Example:

```java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.country"
)
public class Country {
    @Id
    private String code;

    private String displayName;
}
```

If the country catalog is only updated during controlled deployments/migrations, `READ_ONLY` can be reasonable.

If the application still allows updating `displayName`, this strategy can cause inappropriate update behavior or errors per provider contract. Do not use `READ_ONLY` just because data "rarely changes"; clarify who is allowed to write and how invalidation works.

## 24. READ_WRITE for Mutable Data

Example:

```java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "entity.customer-profile"
)
public class CustomerProfile {
    @Id
    private Long id;

    private String displayName;

    @Version
    private long version;
}
```

`READ_WRITE` is usually more suitable when entities are updated through Hibernate and require provider-appropriate consistency. However, it still incurs lock/soft-lock, cache coordination, and invalidation overhead.

You must test:

- Two transactions updating the same entity.
- Concurrent reads while an update is committing.
- Rollback after a cache entry has been marked.
- Multiple application nodes.
- External SQL updates outside Hibernate.
- Provider restart / network partition.

Do not treat `READ_WRITE` as a distributed serializable database. Read the specific guarantees of your provider.

## 25. NONSTRICT_READ_WRITE and the Stale Window

`NONSTRICT_READ_WRITE` can fit data where a short stale window is acceptable, such as descriptive content or display info that does not govern critical transactional decisions.

State the policy explicitly:

- Maximum tolerable staleness?
- When does invalidation occur?
- Is there cross-node replication?
- Does read-after-write require seeing the new value immediately?
- If the cache provider fails, is database fallback safe?

If you cannot answer these, do not enable the strategy for mutable data yet.

## 26. Collection Caching Differs from Entity Caching

An entity can hold a collection:

```java
@OneToMany(mappedBy = "order")
private Set<OrderLine> lines;
```

A collection cache can store collection membership/state separately:

```java
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "collection.order-lines"
)
@OneToMany(mappedBy = "order")
private Set<OrderLine> lines;
```

A collection cache typically stores information about the associated elements; each `OrderLine`'s entity state may require its own entity L2 cache if you want to avoid loads.

Measure separately: collection region hits/misses, child entity region hits/misses, SELECTs to load the collection, SELECTs to load child states, entry sizes, and invalidation when adding/removing lines.

A collection with thousands of members that changes frequently may not be worth caching even if the parent entity is very hot.

## 27. Natural-ID Cache

If looking up an entity by a stable business key:

```java
@Entity
@NaturalIdCache
public class Currency {

    @Id
    private Long id;

    @NaturalId
    @Column(unique = true)
    private String code;
}
```

Hibernate can cache the mapping from natural ID to entity identifier via the natural-id cache under the appropriate configuration/version.

Example:

```java
Currency currency = session
    .byNaturalId(Currency.class)
    .using("code", "USD")
    .load();
```

Natural-id cache helps when key lookups repeat and the key rarely changes. Measure its region metrics separately; do not assume entity cache hit ratio reflects natural-id lookup performance.

## 28. Naming Regions for Observability and Operations

You can separate regions by domain/usage:

```java
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.product-category"
)
```

```java
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "entity.customer-profile"
)
```

```java
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "collection.purchase-order-lines"
)
```

Clear region names make it easier to measure hit/miss by data type, set distinct capacity/TTL if supported by the provider, evict a specific area, bound blast radius, and split dashboards.

Do not create thousands of regions simply because each tenant has its own ID if the provider is not built for that cardinality.

## 29. Cache Size and Eviction

Low hit ratios can stem from:

- Capacity too small for the working set.
- TTL too short.
- Entries too large.
- Many keys never accessed again.
- High write/invalidation rate.
- Long-tail workload distribution.
- Multiple regions competing for the same memory pool.

Needed metrics: current entries, configured max entries, heap/off-heap bytes, eviction count/rate, expiration count, average entry size if supported by the provider, load/put latency, memory pressure, and GC pauses.

### Increasing Capacity Is Not Always Better

Growing cache from 1 GB to 8 GB may raise the hit ratio while also increasing heap GC pauses, worsening p99. If the provider uses off-heap, serialization/deserialization and allocation still have costs.

Measure latency, memory, and GC together.

## 30. Measuring Hit Ratio Over Time

An aggregate 90% hit ratio over 24 hours can mask a 20% hit rate during peak hours, a cold cache after deployment, an eviction spike after a batch import, or one hot region flattering the overall numbers.

Example time windows:

```text
Time window   Hits   Misses   Evictions   p95
10:00-10:05    900      100        2       35ms
10:05-10:10    500      500      250       90ms
10:10-10:15    850      150       20       40ms
```

These numbers are illustrative only. Use time-window counter deltas instead of only cumulative counters since JVM startup.

## 31. Comparing Baseline vs. Cache-Enabled

A minimal experiment has two configurations:

**A — Baseline:** L2/query cache off, same DB and schema.

**B — Candidate:** enable exactly the single cache type/region being tested, using the planned production provider and capacity.

Hold constant:

- Database version and data volume.
- Hibernate version, Dialect, JDBC driver.
- SQL/mapping/query shape.
- Connection pool size.
- Request mix and concurrency.
- Bind parameters/selectivity.
- JVM heap/CPU.
- DB statistics/indexes.
- Transaction isolation and read/write ratios.

Do not change cache, indexes, fetch plans, and query logic simultaneously. Changing multiple factors prevents isolating how much the cache contributed.

## 32. Workloads Must Resemble Reality

Suppose production has 70% reads, 20% updates, and 10% inserts/deletes; 60% of traffic targets 5% of entity IDs, with the rest following a long-tail distribution.

A benchmark repeating the same single ID 10,000 times makes caching look great without representing the real workload.

Include in the workload:

1. Repeatedly accessed hot keys.
2. Cold/long-tail keys.
3. Read-after-write.
4. Concurrent reads and writes to the same entity.
5. Bulk updates/imports if the system runs them.
6. Small and large tenants.
7. Common and rare query parameters.
8. Post-deploy cache warm-up.
9. Node restarts / cache provider reconnects.

**Access distribution matters just as much as total request count.**

## 33. Cold-Start and Post-Deployment Warm-Up

Empty caches after restart can trigger a database load spike:

```text
Deploy/restart
   |
Cache cold
   |
Many requests miss
   |
DB load spike
   |
Entries warm gradually
   |
Hit ratio stabilizes
```

Options:

- Accept natural warm-up if DB capacity is sufficient.
- Preload a bounded set of reference data.
- Stagger application nodes during rollout.
- Use cache provider persistence if appropriate.
- Cap concurrency during warm-up.
- Monitor miss rates and DB load after deployment.

Do not preload the entire database when the working set is small or the dataset is huge. Warm-up must also respect tenant/security boundaries.

## 34. Measuring Latency Across Layers

A request may spend time across:

```text
HTTP/request handling
  + service/domain logic
  + EntityManager/Session work
  + JDBC connection acquisition
  + DB execution
  + row transfer
  + Hibernate hydration
  + mapping/serialization
  + network response
```

L2 cache can cut DB round trips and hydration, yet cache provider network latency can add overhead at the ORM tier.

| Metric | Why it is needed |
|---|---|
| p50 latency | Typical experience |
| p95/p99 latency | Tail latency during contention/eviction |
| Throughput | Requests/transactions per second |
| DB statements/request | Does caching reduce SQL? |
| DB CPU/IO | Does it relieve database load? |
| Cache get/put latency | Is the cache layer fast? |
| Hit/miss/eviction | Reuse and churn |
| JVM heap/off-heap | Memory cost |
| GC pause/allocation | Impact on application latency |
| Error/timeout rate | Reliability |

A cache can lower mean latency while hurting p99 due to remote cache timeouts. Never look only at averages.

## 35. Example Benchmark Using Realistic Workload

JMH works well for controlled microbenchmarks of isolated logic, while database/cache integration usually requires a more production-like environment. For request paths, use appropriate integration/load testing tools.

Pseudo-workload:

```java
for (int i = 0; i < iterations; i++) {
    Long id = keyDistribution.nextId();

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        ProductCategory category =
            session.find(ProductCategory.class, id);

        consume(category.getName());

        tx.commit();
    }
}
```

`keyDistribution` and `consume` are benchmark helpers. Do not wrap every single item in its own transaction/session if production processes multiple operations in one transaction; mirror the true transaction boundary of the real workload.

Benchmarks must meaningfully consume results without injecting unrelated heavy work into the critical section.

## 36. Comparing Illustrative Metrics

Suppose a 10-minute test runs the same workload:

| Metric | L2 off | L2 on | Change |
|---|---:|---:|---:|
| Requests/sec | 1,000 | 1,250 | +25% |
| p50 | 42 ms | 31 ms | -26% |
| p95 | 140 ms | 88 ms | -37% |
| DB SELECT/sec | 8,000 | 3,100 | -61% |
| L2 hit ratio | — | 82% | — |
| Heap used | 2.1 GB | 2.8 GB | +0.7 GB |
| GC pause p99 | 12 ms | 16 ms | +4 ms |
| Evictions/min | — | 120 | Needs investigation |

These are **hypothetical numbers for illustration**, not an actual benchmark.

The reasonable conclusion is not yet "enable everywhere". Ask:

- Do throughput and p95 improvements meet the goal?
- Does heap still have enough headroom?
- Does increased GC hurt p99?
- Is the eviction rate stable or growing with traffic?
- Which region consumes the most memory for the fewest hits?
- Did update workloads slow down?
- Has cross-node consistency been tested?

## 37. High Hit Ratio Without Lower Latency

Possible causes:

1. Hits occur on small entities whose original SELECT was already fast.
2. Requests still execute many other SQL queries.
3. Query cache hits while L2 entity lookups miss.
4. The cache provider is a remote service and each get is slow.
5. Entity hydration/DTO serialization remains the main cost.
6. Database queries were already served from the buffer cache.
7. The connection pool or thread pool is the bottleneck.
8. Cache invalidation introduces lock/contention overhead.
9. Global hit ratio masks an important region.
10. Benchmarks are skewed by L1 hits.

Do not immediately increase cache capacity. First measure cost avoided per hit and identify the actual bottleneck.

## 38. Low Hit Ratio That Can Still Be Worthwhile

For example, misses are 90%, yet each miss is an expensive 300 ms query; the 10% hits occur on the highest-latency endpoint; or cache hits ease connection pool contention and improve p99.

A practical metric is **DB cost avoided**:

```text
Estimated DB time avoided
  ~= cache hits that avoided DB load
     × representative DB lookup cost
```

This is only an approximation. Do not multiply total hit count by a single average query latency when hits come from diverse query types/regions. Measure per query/region and confirm actual statement counts.

## 39. Cache Invalidation and Write-Heavy Workloads

A `Product` updated 100 times/minute while cached with a 30-minute TTL may be invalidated and re-put repeatedly, rarely staying reusable for long.

Metrics:

- Put rate.
- Remove/eviction/expiry rate.
- Update frequency.
- Read-after-write frequency.
- Cross-node invalidation latency.
- Cache lock/contention.
- DB statement count.
- Stale reads.

An entity that is read-heavy system-wide can still be write-heavy for a specific tenant, leading to different effectiveness per tenant. Evaluate across appropriate workload partitions.

## 40. Multi-Node Cache and Consistency

With two application nodes:

```text
Node A ---- Cache cluster ---- Node B
  |                              |
  +---- Database ----------------+
```

An update on Node A must ensure Node B does not keep using stale entries beyond policy. Mechanisms may include invalidation, replication, transactional integration, or provider-specific protocols.

Test scenarios:

1. Node A loads the entity and warms the cache.
2. Node B updates the entity and commits.
3. Node A re-reads in a new Session.
4. Determine how quickly Node A observes the new value.
5. Repeat with rollback and provider network partition.
6. Restart one node and read again.
7. Check cache eviction when a node leaves the cluster.

A local in-memory cache per JVM does not automatically synchronize with other nodes. When using a local provider, understand how Hibernate/provider handles cross-node invalidation or restrict caching to immutable/reference data.

## 41. Transaction Rollback and Cache State

An update can go through:

```text
Transaction:
  modify Product
  flush
  database UPDATE attempted
  cache entry may be locked/invalidated
  exception
  rollback
```

The cache concurrency strategy and provider must handle transaction outcomes per contract. Do not manually manipulate the cache provider from business code before transaction commit and assume rollback will restore everything.

If native SQL or external writers are used, Hibernate may not know which cache entries need invalidation. Explicit eviction may be required, or L2 caching should be avoided for entities modified outside the ORM.

**Cache correctness must be tested with rollbacks, concurrent updates, and out-of-band writes**, not only happy-path commits.

## 42. Measuring Entity Cache Across Two Sessions

A test can:

1. Enable L2.
2. Clear Statistics in an isolated test.
3. Open Session A, load entity ID 10, commit/close.
4. Capture L2 puts/misses.
5. Open a new Session B, load the same ID 10.
6. Capture L2 hits and JDBC statement delta.
7. Verify resulting state.
8. Disable L2 and re-run baseline.

Example:

```java
Statistics stats = sessionFactory.getStatistics();
stats.clear();

try (Session first = sessionFactory.openSession()) {
    Transaction tx = first.beginTransaction();
    first.find(ProductCategory.class, 10L);
    tx.commit();
}

long missesAfterFirst =
    stats.getSecondLevelCacheMissCount();

long statementsAfterFirst =
    stats.getPrepareStatementCount();

try (Session second = sessionFactory.openSession()) {
    Transaction tx = second.beginTransaction();
    second.find(ProductCategory.class, 10L);
    tx.commit();
}

long hitsAfterSecond =
    stats.getSecondLevelCacheHitCount();

long statementsAfterSecond =
    stats.getPrepareStatementCount();
```

This is a test outline. The first `find` may populate an L2 entry, though exact cache put timing/provider behavior must be verified after transaction commit. Snapshot counters after each phase and inspect DB statement logs to confirm phase two emits no SELECT.

## 43. CacheMode and Controlling Caching in Benchmarks

Hibernate Session offers cache modes such as NORMAL, GET, PUT, REFRESH, and IGNORE depending on API/version. They control get/put behavior in specific workflows.

Example:

```java
session.setCacheMode(CacheMode.GET);
```

Useful for:

- Reading from cache without populating every imported record into cache.
- Controlled cache warming.
- Bypassing cache during batch scans.
- Refreshing data after special operations.

Do not use `CacheMode` to "patch" consistency bugs or replace a proper concurrency strategy. Confirm APIs and semantics in your project's Hibernate version.

## 44. Evicting Cache Within Scope During Tests

Hibernate exposes a Cache API via SessionFactory:

```java
SessionFactory sessionFactory = ...;

sessionFactory.getCache().evictEntityData(
    ProductCategory.class,
    10L
);
```

Other eviction operations may target entity regions, collection regions, natural-id regions, and query regions depending on API version.

In an isolated benchmark, eviction can set up a cold-cache run. However:

- Never evict the entire production cache just to measure.
- Eviction can impact other requests.
- Evicting L2 does not necessarily reset the database buffer cache.
- Query cache and entity cache must be handled separately.
- Providers may take time to propagate invalidations across a cluster.

Document exactly what was evicted in cold-cache tests.

## 45. Avoid Caching Oversized Entities or Unbounded Graphs

An entity with dozens of fields, large blobs/text columns, or huge collections can create heavyweight cache entries.

Evaluate serialized/heap size, which fields are actually re-read, separate association/collection caches, eviction cost, memory duplication, GC pressure, and inter-node network transfer.

Do not cache large BLOBs, file contents, or whole graphs merely because an entity is accessed often. Consider caching smaller reference/metadata DTOs or using a dedicated cache.

## 46. Cache and DTO/Query Result Size

A query cache result containing hundreds of thousands of IDs can be large and hard to invalidate. If a query is paginated, each page/parameter combination can create a distinct entry.

Measure:

- Distinct query key count.
- Entry count and average result size.
- Query cache put rate.
- Evictions/expirations.
- Hit ratio by region.
- Serialization/deserialization time.
- Query space invalidation rate.

Query caching usually suits small, repetitive, infrequently changing query results. Flexible search queries with arbitrary text terms and filter combinations can have huge cardinality, making full result caching unsuitable.

## 47. Natural ID and Cache Lookup Paths

A lookup like:

```java
Currency currency = session.byNaturalId(Currency.class)
    .using("code", "USD")
    .load();
```

may involve both the natural-id cache and entity cache. When measuring, distinguish natural-id cache hits/misses, L2 entity state hits/misses, SQL lookups by natural key, and entity hydration.

A natural-id hit may return the entity ID, while entity state still must be fetched from L2 or the DB. Do not equate one hit counter with the entire lookup avoiding SQL.

## 48. Cache Isolation in Multi-Tenancy

If two tenants share the same entity ID:

```text
Tenant A: Product#10 = "Tea"
Tenant B: Product#10 = "Coffee"
```

Cache keys must distinguish tenant identity. Hibernate supports tenant-aware cache behavior in appropriate multi-tenancy configurations, though this must be verified against your Hibernate version, cache provider, and custom cache integrations.

Test:

1. Read ID 10 in tenant A.
2. Read ID 10 in tenant B.
3. Re-read A and B via fresh Sessions.
4. Enable L2/query cache.
5. Verify results do not mix.
6. Test that invalidation/updates in A do not corrupt B's state.
7. Check native SQL and custom cache keys.

If the application builds custom caches outside Hibernate, keys minimally require tenant ID alongside entity identity:

```java
record TenantEntityKey(
    String tenantId,
    String entityName,
    Object id
) {}
```

Non-tenant-aware caching is a severe data leakage risk.

## 49. Cache and Security/Authorization Context

An entity may appear differently depending on user permissions or data masking policies. If permission-filtered DTOs are cached under a key lacking security context, user A could receive a response built for user B.

Distinguish:

- Caching entity state by identity.
- Caching query results by predicates/parameters.
- Caching DTO/API responses by user/tenant/authorization scope.

Do not cache permission-filtered application results under a key containing only entity ID. When permissions change, cached entries could continue leaking data.

For sensitive data, consider disabling shared caching or defining strict key/eviction/security boundaries.

## 50. External SQL Writers and Invalidation

If a DBA script or ETL job updates `product_categories` directly, Hibernate L2 cache may not receive the corresponding event.

```text
Hibernate L2:
  ProductCategory#10 = "Old Name"

External SQL:
  UPDATE product_categories SET name='New Name'

Next Hibernate Session:
  L2 hit -> "Old Name"
```

Solutions:

- Route all writes through Hibernate or services honoring an eviction contract.
- Explicitly evict affected regions/entities after external updates.
- Use provider/database integrations with proper invalidation.
- Avoid caching entities subject to frequent external writes.
- Choose an appropriate TTL/staleness policy if immediate sync is impossible.

TTL only bounds staleness duration; it does not guarantee immediate read-after-write consistency.

## 51. Cache Eviction and Operational Control

Production operations need ways to evict an entity by ID, evict a region, evict a query cache region, perform controlled global cache clears, and monitor eviction rates/reasons.

Hibernate's Cache API can expose methods such as:

```java
sessionFactory.getCache()
    .evictEntityData(ProductCategory.class, 10L);

sessionFactory.getCache()
    .evictEntityData(ProductCategory.class);

sessionFactory.getCache()
    .evictQueryRegion("query.orders-by-status");
```

Method names may differ across Hibernate versions. Never expose a public endpoint allowing arbitrary tenants/users to clear the entire cache; this is an administrative capability requiring authorization, auditing, and rate limiting.

## 52. Dashboard for Cache Experiments

A useful dashboard includes panels for:

**ORM effectiveness**
- L2 hits/misses/puts by region.
- Query cache hits/misses/puts by query region.
- Entity load/fetch counts.
- Prepared statements/request.

**Database effectiveness**
- SELECT/sec.
- DB CPU.
- Buffer/cache hits.
- I/O reads.
- Lock waits.
- Connection pool active/pending.

**Cache cost**
- Entries/size by region.
- Evictions/expirations.
- Get/put latency.
- Provider errors/timeouts.
- Cluster invalidation/replication.

**JVM cost**
- Heap used/committed.
- Off-heap if applicable.
- Allocation rate.
- GC pause p95/p99.
- Thread count.
- Request p50/p95/p99.

Avoid attaching raw tenant IDs as metric labels across tens of thousands of tenants, as metric cardinality can explode. Aggregate by tier/cluster and use logs/correlation IDs for detailed tracing.

## 53. A/B or Canary Rollout

Once staging benchmarks meet goals, you do not have to enable caching across all of production at once.

1. Pick one low-risk region/entity.
2. Enable in staging with a production-like workload.
3. Enable for a canary node or controlled traffic slice.
4. Compare canary vs. baseline nodes.
5. Monitor DB load, p95/p99, memory, GC, cache errors, and staleness.
6. Expand scope incrementally.
7. Stop/rollback upon regressions or correctness issues.

If the cache provider is a distributed cluster, canary rollouts must respect cluster semantics. One node with caching/mapping enabled while peers have different configurations can create inconsistent behavior. Hibernate mappings/provider configuration generally need to stay consistent within the same deployment group.

## 54. Rollback When Caching Causes Incidents

A cache rollout needs a safe kill switch:

- Disable query cache / entity cache via deployable configuration.
- Keep the database as the authoritative source of truth.
- Never let the application rely on a cache entry as the sole copy of data.
- Maintain DB capacity to absorb load if cache is bypassed.
- Know how to drain/evict regions.
- Avoid wiping an entire cache cluster if doing so triggers a stampede.
- Monitor connection pool and DB CPU when cache is off.
- Maintain per-region rollback plans where architecture permits.

**Caching must be an optimization, never the sole store of valuable data.** If losing the cache loses business data, the design misuses the cache's role.

## 55. Cache Stampede and Thundering Herd

When a hot key hits TTL or gets evicted, many requests can miss simultaneously and query the database:

```text
Hot key expires
     |
100 requests arrive
     |
100 cache misses
     |
100 database SELECTs
```

Mitigations depending on provider/application:

- TTL jitter to avoid synchronized expirations.
- Per-key request coalescing / single-flight at an appropriate cache tier.
- Bounded pre-warming for hot keys.
- Stale-while-revalidate if consistency policy permits.
- Concurrency limits on expensive loads.
- DB connection capacity and rate limiting.

Do not roll custom cache-stampede locks outside Hibernate that ignore transaction/cache concurrency semantics. Your provider may already offer built-in mechanisms; measure before adding custom layers.

## 56. Cache Provider Failure and Fallback

Remote caches can time out, drop node connections, or suffer cluster partitions. Decide upfront:

- Fail the request or fall back to DB?
- Could fallback overload the DB?
- Are cache exceptions swallowed or propagated?
- Can stale entries be served?
- When the provider recovers, how is the cache re-warmed?
- Can a cache region be disabled independently?

A blanket "query DB on every cache error" fallback can trigger cascading outages when a cache cluster goes down and all traffic slams the database. Load-test failure modes with concurrency/rate controls and adequate database headroom.

## 57. Differences Across Hibernate Versions

Details to confirm when upgrading:

- Cache provider integration and `RegionFactory` class.
- Hibernate 5/6/7 package/API changes.
- JCache module/provider compatibility.
- Query cache implementation and timestamp region behavior.
- Statistics API and region metrics.
- Multi-tenancy cache key semantics.
- Soft delete, natural-id, and collection cache behavior.
- Default region naming and implicit cache region behavior.
- Query cache invalidation with native SQL/query spaces.
- Second-level cache defaults and provider startup settings.

Do not rely on old blog posts to copy provider configs verbatim into a new major version. Check migration guides, Javadocs, and integration tests.

## 58. Cache Enablement Decision Table

| Measurement result | Interpretation | Recommended action |
|---|---|---|
| High hits, lower SQL, lower p95, stable memory | Clear benefit | Expand incrementally |
| High hits, unchanged SQL/latency | Hits are not eliminating the main bottleneck | Check N+1, hydration, remote cache latency |
| Low hits, high eviction | Working set does not fit or high churn | Narrow scope, tune capacity/TTL, or drop region |
| Low hits, very expensive misses | Potentially still beneficial | Measure DB cost avoided per query/region |
| Good p50, worse p99 | Contention, networking, GC, or stampede | Investigate tail latency / failure modes |
| Lower DB load, sharp GC rise | Cost shifted from DB to JVM | Measure heap/off-heap, serialization, region size |
| Stale reads appear | Unsuitable consistency strategy | Disable region / change strategy / invalidation |
| Cross-tenant mismatch | Broken cache isolation | Roll back immediately, fix key/tenant boundary |
| External updates cause staleness | Missing invalidation | Add eviction/CDC or do not cache |
| Cold-start DB spike | Uncontrolled warm-up/rollout | Stagger rollout, bounded prewarm, rate control |

Do not set a universal hit-ratio threshold like "enable if over 80%". Targets must derive from latency, DB capacity, memory budget, and correctness.

## 59. Measurement Process Before Broad Enablement

```mermaid
flowchart TD
    A["Select entity/query candidate"] --> B["Define consistency + security policy"]
    B --> C["Measure baseline with cache off"]
    C --> D["Enable one region/cache type"]
    D --> E["Warm up with representative workload"]
    E --> F["Measure hits/misses/puts/evictions"]
    F --> G["Measure SQL, DB load, latency, memory, GC"]
    G --> H{"Do benefits exceed costs and risks?"}
    H -->|No| I["Narrow scope or disable cache"]
    H -->|Yes| J["Canary rollout"]
    J --> K["Monitor stale reads, cluster, failure modes"]
    K --> L{"Stable?"}
    L -->|No| I
    L -->|Yes| M["Expand region by region"]
```

Every step needs evidence. If you do not know how stale an entity is allowed to be, you cannot choose a concurrency strategy from benchmarks alone.

## 60. Experiment Report Template

A report for each cache region can follow this structure:

```text
Region:
  reference.product-category

Data:
  25,000 entries
  90% reads / 10% updates
  hot-key + long-tail distribution

Configuration:
  provider:
  concurrency strategy:
  capacity:
  TTL/expiry:
  cluster mode:

Baseline (L2 off):
  throughput:
  p50 / p95 / p99:
  DB statements:
  DB CPU / I/O:

Candidate (L2 on):
  hits / misses / puts:
  evictions / expirations:
  cache get latency:
  throughput:
  p50 / p95 / p99:
  DB statements:
  heap / off-heap:
  GC pauses:

Correctness:
  read-after-write:
  rollback:
  concurrent update:
  multi-node invalidation:
  tenant isolation:
  external SQL write:

Decision:
  enable / narrow / reject
  rollout scope:
  rollback condition:
```

This report shows reviewers which costs the cache reduced and which tradeoffs were accepted.

## 61. Pre-Expansion Checklist

### Correctness and Consistency

- Is the entity/query genuinely reusable?
- Was the right concurrency strategy chosen?
- Does read-after-write require immediate visibility?
- Have rollbacks and concurrent updates been tested?
- Do external SQL writers trigger invalidation?
- Has cross-node behavior been verified?
- Are tenant/security cache keys accurate?
- Are PII/retention policies satisfied?

### Performance

- Do baseline and candidate share the same workload/data/DBMS?
- Was L1 excluded from L2 measurements?
- Were both cold and warm caches measured?
- Are region-level hits/misses/puts/evictions tracked?
- Did JDBC statements and DB-side queries decrease?
- Did p50/p95/p99 and throughput improve?
- Is cache get/put latency lower than the avoided cost?
- Do query cache hits actually reduce SQL?
- Were collection/entity regions measured separately?

### Resources and Operations

- Is heap/off-heap capacity sufficient?
- Are GC pauses/allocations free of regressions?
- Are cache provider error/timeout metrics present?
- Is cluster invalidation/replication monitored?
- Is post-deploy warm-up planned?
- Were cache stampedes and provider outages tested?
- Can regions be disabled/evicted in a controlled way?
- Are dashboards/alerts organized by region?
- Is a rollback plan ready?

### Deployment

- Are Hibernate/provider versions compatible?
- Is configuration uniform across nodes?
- Is the canary rollout scoped?
- Are entities/queries enabled selectively rather than everywhere simply because annotations are easy to add?
- Are expansion/narrowing criteria grounded in metrics?
- Does the cache avoid becoming the sole authoritative data source?

## 62. Summary: Only Expand Caching When Metrics Prove Benefit

Measuring caching in Hibernate requires cleanly separating L1, L2, query cache, and database buffer cache. L1 lives inside one persistence context; L2 is shared across `SessionFactory`; query cache stores query results and may still require entity state from L2/database; DB buffer cache only affects database-side page reading costs.

To measure effectiveness before broadly enabling cache:

1. **Establish a no-cache baseline** on an appropriate DBMS and data distribution.
2. **Open fresh Sessions/EntityManagers** so L1 hits are not mistaken for L2 hits.
3. **Enable Hibernate Statistics** and collect L2 and query cache counters separately.
4. **Measure per region** for hits, misses, puts, evictions, and expiry.
5. **Measure SQL/JDBC/database statements** to prove cache hits truly avoid database work.
6. **Compare p50/p95/p99, throughput, and DB CPU/I/O**, not just hit ratio.
7. **Measure heap/off-heap, allocation, and GC**, because caching shifts cost from the database into memory/provider overhead.
8. **Run cold, warm, and mixed read/write workloads** with hot keys and long-tail keys.
9. **Verify invalidation, rollback, clustering, tenant isolation, and external writers**.
10. **Roll out canary per region**, with dashboards, stop criteria, and a rollback path.
11. **Do not apply one hit-ratio threshold universally**; decide based on cost avoided, consistency, and resource budget.
12. **Keep the database as the authoritative source of truth**; caching must remain a removable optimization.

A good cache is not simply one with many hits. It is a cache that **eliminates expensive work on the right workload, preserves correctness under business policy, incurs an acceptable memory cost, and does not degrade p95/p99**. Prove all four with baseline and candidate measurements before expanding caching across the application.
