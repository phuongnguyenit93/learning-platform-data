# When to Use Caching and When to Avoid It

> **Module:** DATA_CACHING · **Chapter:** Direction
>
> Caching reduces latency and load on data sources by reusing previously computed or fetched results. In return, the system must manage **correctness, freshness, capacity, and refresh mechanisms**. Therefore, the decision to cache must be grounded in business characteristics and real measurements, not merely a desire for speed.

## Learning Objectives

After this lesson, you can:

1. Identify access flows that benefit from caching and explain why.
2. Distinguish data that *can be briefly stale* from data that *must be accurate at decision time*.
3. Select cache key, TTL, eviction, invalidation, and cache stampede strategies appropriate to the risk level.
4. Know when to use local caching (Caffeine), shared caching (Redis), or Spring Cache integration, and know when not to cache.
5. Form hypotheses and measure hit rate, latency, origin load, and memory cost before concluding a cache is effective.

## 1. Understanding Clearly What Caching Solves

Suppose many requests read the description of the same product. If every request queries the database, the system repeats identical work. A cache temporarily stores the result under a key so subsequent reads retrieve it faster:

```mermaid
flowchart LR
    A["Read request"] --> B{"Data in cache?"}
    B -->|Hit| C["Return stored data"]
    B -->|Miss| D["Read or compute from origin"]
    D --> E["Write to cache if appropriate"]
    E --> F["Return result"]
```

A **cache hit** finds usable data in the cache; a **cache miss** requires fetching or recomputing from the origin. Caching typically improves latency and cuts origin accesses when the same result is reused often enough. However, cached data can become stale after the origin changes, and caching also demands CPU, RAM, network, operations, and recovery mechanisms.

Foundational principle: **a cache is a copy with lifetime and refresh policies; the authoritative data source still defines the true value**. If a business operation cannot tolerate a stale copy, it must read or re-verify at the authoritative source before deciding.

## 2. When You Should Use Caching

A good candidate typically has many repeated reads, substantial origin read/compute cost, data changing less often than it is read, and business tolerance for a clearly defined freshness policy.

| Case | Why Caching Helps | Implementation Direction and Conditions |
| --- | --- | --- |
| Frequently viewed catalogs, descriptions, product attributes | Many reads for the same product code; relatively infrequent updates | Cache by ID and context; finite TTL; delete/refresh on publishing changes |
| Rarely changing configuration lists or reference data | Many components look up the same small table | Per-process Caffeine if delayed sync is acceptable; add version or notification on updates |
| Resource-heavy summary reports with repeated identical filters | Avoids repeating expensive aggregation queries or computations | Cache by normalized filters, data scope, and version; TTL matching update cadence |
| High-traffic public content | Many users request the same content; data usually updates in batches | CDN/HTTP cache or Redis; configure lifetime and purge on publish |
| External API results with rate limits or high latency | Cuts network calls and quota exhaustion risk | Cache only if API terms allow; TTL per freshness SLA; include timeouts and origin-error policies |
| Hot-key lookup data | A handful of keys dominate traffic | Consider caching and control concurrency on expiration to avoid stampedes |
| "Not found" results for frequently queried keys | Avoids repeatedly querying non-existent IDs | **Negative caching** with short TTL and safe keys; do not confuse "not found" with "unauthorized" |

### Example: Product Detail Page

A service receives 1,000 reads per second, mostly concentrated on a few thousand active products. Each direct read takes about 40 ms, whereas a cache lookup takes about 2 ms. If 80% of requests are measured as hits, the ideal average latency of the read path is roughly:

```text
L_average ≈ hit_rate × L_hit + (1 − hit_rate) × L_miss
          = 0.8 × 2 ms + 0.2 × 40 ms
          = 9.6 ms
```

Assuming each miss triggers one origin read, origin traffic drops from about 1,000 to 200 reads/second. This is **only an illustrative model**: reality adds serialization, connections, cache writes, concurrent misses, and p95/p99 metrics. Because 20% of requests still take the slow path, p95 may not improve as dramatically as the mean.

A viable decision is to cache product descriptions for a few minutes while deleting or refreshing related keys when content is published. Meanwhile, **checkout-time pricing and stock counts for order confirmation** must be checked with an appropriately consistent process, even if the UI previously displayed cached values.

## 3. When to Avoid Caching or Restrict It Strictly

Caching is not beneficial by default. Some data carries an error cost far outweighing a few saved milliseconds.

| Signal | Why Risky or Ineffective? | Better Approach |
| --- | --- | --- |
| Transaction decisions needing latest state: charging, ledger posting, final stock confirmation | Stale copies can lead to wrong decisions or corrupted records | Use transactions, conditional updates/locking, authoritative origin checks; cache display-only data if lag is acceptable |
| Access checks, locked account status, session or token revocation needing immediate effect | Revoked permissions could still be accepted while cache entry stays valid | Verify at origin or use consistent revocation; if cached, prove bounded revocation lag |
| Continuously updated data needing near-instant reflection | Long TTL serves stale data; tiny TTL causes many misses | Consider direct queries, change events, data streams, or suitable consistency models |
| Queries with nearly unique parameters and little repetition | Low hit rate while cache holds many keys | Optimize queries/indexes, narrow scope, cache shared parts instead of full results |
| Origin reads are already cheap, fast, and lightly loaded | Implementation and operational cost may outweigh savings | Measure first; keep architecture simple if there is no problem to solve |
| Oversized objects, unbounded key growth | Consumes RAM, causes heavy eviction, pressures GC or Redis infrastructure | Bound size and cardinality; cache only the small hot subset |
| Personal or confidential content whose key omits user/tenant/permission scope | Risk of returning one user's data to another | Do not cache without guaranteed isolation, access checks, encryption, and retention policies; include security context in keys |
| Transient error results like timeouts, HTTP 500 | Cache can "freeze" errors and prolong incidents | Do not cache by default; negative-cache only clearly classified business outcomes with short TTL |
| Data with immediate deletion obligations where all copies are hard to locate | Copies across layers and nodes make erasure compliance difficult | Query origin directly or design verifiable cross-layer purge/invalidation |

### Commonly Confused Scenario: Inventory and Balances

Do not interpret this as meaning inventory or balance figures can "never be cached." **Quick-view screens** can sometimes use approximate numbers alongside an updated-at timestamp. Yet **approving transactions**, checking sufficient funds, or confirming inventory holds must rely on authoritative data and concurrency protections. Draw the boundary by **the action using the data**, not merely the field name.

Similarly, caching login session metadata can be appropriate if the auth and revocation design allows it; the danger is assuming an arbitrary TTL automatically satisfies an "immediate revocation" requirement.

## 4. Decision Framework: What to Answer Before Adding a Cache?

Do not start with "Redis or Caffeine?". Start with actual needs:

1. **Where does it hurt?** Which read path has high latency, which query creates heavy load, or which external service is throttled? Do you have baseline metrics?
2. **Is there reuse?** Is a value requested repeatedly within a short enough span to benefit from caching? Is the key fragmented by filters, user, locale, or random parameters?
3. **How much staleness is allowed?** How long can users/workflows tolerate old data? Which events require immediate refresh?
4. **Who owns the truth?** Which system is authoritative? After updates, how do you prevent invalid copies from lingering too long?
5. **Can the data be stored safely?** Does the key include tenant, permission scope, language, version, and every factor altering the result?
6. **What about capacity and operations?** Estimate key count, value size, TTL, eviction, network cost, and cache-loss scenarios.
7. **How is success measured?** Set targets for latency, origin load, errors, freshness, and cost before building.

```mermaid
flowchart TD
    A["Is there a measured latency or load issue?"] -->|No| B["Prioritize measurement and origin optimization"]
    A -->|Yes| C{"Are results accessed repeatedly?"}
    C -->|No| D["Optimize origin or change computation"]
    C -->|Yes| E{"Are freshness and staleness risk defined?"}
    E -->|Not yet| F["Clarify data contract first"]
    E -->|Yes| G{"Is there a key, TTL, invalidation, and memory-limit plan?"}
    G -->|Not yet| F
    G -->|Yes| H["Pilot cache, measure impact, and test cache failure"]
```

**Decision rule:** if a critical answer remains unclear, clarify it in the design; slapping on a random TTL does not resolve business risk.

## 5. Technical Conditions for a Cache to Truly Help

### 5.1. Cache Keys Must Accurately Represent the Result

A good key includes every input variable that genuinely alters the output, while avoiding unnecessary factors that hurt hit rate.

Examples:

- `product:981:v3`: suitable for public, viewer-independent data where `v3` represents a defined format/data version.
- `tenant:42:product:981:lang:vi:v3`: suitable if results vary by tenant and language.
- `search:q=<raw-input>`: easily creates millions of distinct keys due to filter order, whitespace, and encoding; normalize queries and assess cardinality.

Never put passwords, access tokens, or raw sensitive data into keys. Ensure partitioning by tenant and access scope wherever results depend on them. For multi-parameter keys, use stable serialization/escaping rules so two distinct parameter sets cannot produce the same key.

### 5.2. TTL, Invalidation, and Freshness Are Three Separate Things

- **TTL (time to live):** limits how long a cached copy is retained under a rule. Short TTLs generally reduce staleness duration but raise misses; long TTLs raise hits but increase stale-read risk.
- **Invalidation:** deleting or marking invalid right when the origin changes, such as upon content publication.
- **Versioned key:** changing the namespace/key version when publishing a dataset or altering representation. Old keys still need TTL/cleanup to avoid memory leaks.
- **Eviction:** dropping entries due to capacity limits or replacement policies; distinct from TTL expiration and post-update invalidation.

Define the **maximum acceptable staleness** by scenario. For instance, informational copy can lag by minutes; promotions starting/ending on schedule require tighter update control; payment decisions must never rely on stale prices just because TTL has not expired.

Note: TTL measured from cache write time **does not prove the freshly read origin was up to date**. If the read source itself is a lagging replica, reloading the cache can still store stale data. For strict requirements, account for the origin's consistency model too.

### 5.3. Bounding Capacity and Cardinality

Never cache unboundedly. Before deployment, estimate:

- Number of distinct keys and rate of new key creation.
- Average and maximum size per value, including object and serializer overhead.
- Maximum size/weight policies, TTL, and eviction behavior when memory is full.
- Behavior after restarts, cold cache starts, cache disconnects, or an overloaded Redis node.

If an API has 10 million filter combinations where each is called once, caching full responses is usually wasteful; caching shared building blocks or optimizing queries can be better.

### 5.4. Preventing Cache Stampedes

A **cache stampede** occurs when many requests miss a hot key together—often right after TTL expiry—and simultaneously load or recompute the same data from the origin. Even a cache with a high hit rate can trigger load spikes at expiration moments.

Mitigations include:

- **Single-flight / request coalescing:** only one thread loads data for the same key within a coordination scope; others wait for the result.
- **TTL jitter:** add slight variation so many keys do not expire at the exact same instant.
- **Refresh ahead:** refresh hot keys before expiration when load permits.
- **Stale-while-revalidate:** return an old copy temporarily and refresh in the background **only when business permits**; never use for decisions needing latest data.
- **Distributed coordination:** when multiple instances race to load a Redis key, a distributed lock/lease or cluster-level coalescing may be needed. Handle coordination timeouts and failures.

Spring Cache's `sync = true` with Caffeine limits concurrent calls loading the same key **within a local cache supporting that mechanism**; it does not automatically become a cross-instance lock.

## 6. Choosing Caffeine, Redis, or Spring Cache

These options operate at different layers; they are not three direct substitutes for one another.

| Option | Suitable When | Points to Note |
| --- | --- | --- |
| **Caffeine** (in-process) | Small/medium dataset, ultra-fast reads, each instance can keep its own copy | Each process has an independent cache; restarts wipe cache; updates on instance A do not automatically invalidate instance B |
| **Redis** (network-shared cache) | Multiple instances need shared copies, centralized TTL/capacity control, or multiple apps read the data | Incurs network, serialization, operations, security, and Redis-failure handling; sharing cache does not mean transactional consistency |
| **Spring Cache** (integration layer) | Spring apps wanting method-level cache behavior via `@Cacheable`, `@CachePut`, `@CacheEvict` | Must configure a provider like Caffeine or Redis; watch out for proxies, same-class self-calls, transactions, and key semantics |

Example **Spring Cache + Caffeine** configuration for product summary data tolerating brief staleness:

```java
@Configuration
@EnableCaching
class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productSummaries");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats());
        return manager;
    }
}

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummaries",
        key = "#tenantId + ':' + #productId",
        sync = true
    )
    public ProductSummaryDto getSummary(String tenantId, long productId) {
        return repository.loadSummary(tenantId, productId);
    }
}
```

The snippet assumes appropriate Spring Cache/Caffeine dependencies and imports, along with the application's `ProductRepository` and `ProductSummaryDto` types. The 10,000-entry cap and two-minute TTL **are illustrative parameters only**, to be tuned against measurements and freshness needs. In a multi-instance setup, copies across instances may differ until expiration without a sync/invalidation mechanism.

If the description is edited, the corresponding key can be removed after the origin update succeeds:

```java
@CacheEvict(
    cacheNames = "productSummaries",
    key = "#tenantId + ':' + #productId"
)
public void invalidateSummary(String tenantId, long productId) {
    // Illustrates evict only; must be invoked at the right time after commit.
}
```

In production code, tie invalidation to **committed write outcomes** and define how other nodes are notified if using local caching. Calling evict in one method does not guarantee other processes have cleared their copies. Also note Spring proxies: invoking an annotated method directly from another method in the same bean generally bypasses the proxy and skips caching.

With Redis, a similar pattern can use tenant- and version-tagged keys like `cache:tenant:42:product:981:v3`, finite lifetimes, and post-update delete/refresh operations. Redis enables sharing entries across instances, yet you still must design keys, TTL, invalidation, capacity bounds, access control, and Redis-unavailability handling. When stacking layers (Caffeine in front of Redis in front of the database), each layer needs an explicit refresh plan.

## 7. Evaluate by Measurement Instead of Gut Feeling

State a hypothesis before testing: *"Caching product details will cut database read load, keep stale-data rates within business limits, and not raise error rates."* Collect before-and-after metrics under representative traffic.

| Measurement Group | Metrics to Track | How to Interpret Results |
| --- | --- | --- |
| Performance | API p50, p95, p99 latency; hit/miss times | Lower averages are insufficient if tail latencies remain slow for users |
| Utility | Hit rate, miss rate per cache/key group | High hit rate signals reuse, does not prove net benefit |
| Origin protection | Origin DB/API QPS, CPU, connection pool, query duration | Check whether load actually dropped or merely shifted elsewhere |
| Capacity | RAM, entry count, entry size, evictions, Redis memory pressure | High hit rate at excessive memory/cost can still be a poor choice |
| Freshness & correctness | Data age at return, stale cases past threshold, post-update bugs | Measure against business contract, not merely configured TTL |
| Operational resilience | Redis errors, timeouts, cold starts, concurrent misses, recovery load | System must behave safely when cache is lost or unresponsive |

A solid test covers **steady state** (warm cache), **cold start** (empty cache), **mass key expiration moments**, and **write operations mutating data**. If the cache fails, deciding whether to fall back to origin reads, return errors, or serve stale data must reflect data criticality; avoid letting concurrent fallbacks overwhelm the origin.

Do not merely report "95% hit rate." Pair it with numbers such as: how much p95 dropped, how much origin QPS fell, how much RAM/cost increased, how long stale copies remained visible, and how the system recovered from an empty cache.

## 8. Three Decision-Making Exercises

### Scenario A — Course Catalog

A course landing page receives 20,000 reads/day; content changes only a few times a week. Admins want edits visible within about a minute of publishing.

**Recommendation:** Cache the public content. Key by course, language, and version if results vary by those factors. Use an appropriate TTL plus publish-event invalidation to meet the one-minute goal. Test invalidation failures and multi-node serving. Caffeine works if a sync mechanism exists or TTL staleness is acceptable; Redis works if multiple instances should share cached entries.

### Scenario B — Final Order Confirmation

Only one unit of a product remains. Two customers click buy simultaneously. The product page caches stock counts for 30 seconds.

**Recommendation:** Caching may display an estimate, yet order finalization must verify and update stock at the origin using appropriate atomic/transactional operations. Never treat a cached "1 left" value as proof allowing both orders to succeed. A short TTL does not replace race-condition controls.

### Scenario C — Custom Search API

Each request carries a distinct filter combination; 95% of keys are queried only once. Database queries already take just a few milliseconds, while the number of cache keys keeps growing.

**Recommendation:** Do not cache full search responses at the response level. Optimize queries/indexes, normalize filters, and consider caching only aggregations or underlying reference data actually reused. Re-measure cost and hit rate before expanding.

## 9. Pre-Launch Checklist

Approve a cache deployment only when the team can clearly check off:

- [ ] Confirmed bottleneck with measurements before adding caching.
- [ ] Estimated reuse rate and hot-key/cardinality distribution.
- [ ] Defined acceptable staleness **per business flow**.
- [ ] Separated display-support data from data used for transactional/permission decisions.
- [ ] Designed safe keys isolating tenants and context dimensions that alter results.
- [ ] Configured TTL, post-update invalidation, eviction, and memory limits.
- [ ] Planned for cache stampedes, cold starts, and cache or origin failures.
- [ ] Chosen Caffeine/Redis/Spring Cache based on data-sharing scope and operational needs.
- [ ] Prepared latency, origin load, freshness, cost metrics, and post-deploy test scenarios.

**Key takeaway:** Use caching when there is substantial repeated work and result staleness can be controlled. Avoid letting a cache decide in place of the authoritative source on operations requiring immediate accuracy. A good cache must prove both its benefits **and** its risk bounds through measurement.
