# Choosing Lazy Loading or Preloading Based on Usage Patterns

## 1. Problem: Cache Hits Are Fast, but Who Pays for the Miss?

In the **Lookup and Loading** chapter of the **DATA_CACHING** module, one of the first decisions is **when data enters the cache**. Two common choices exist:

- **Lazy loading (on-demand loading):** load data only when a request needs it and the cache lacks a usable copy.
- **Preloading (cache warming):** proactively load keys predicted to be needed before corresponding requests arrive.

For example, a product lookup API takes roughly 90 ms from the database, 5 ms from Redis, and under 1 ms from an in-JVM Caffeine copy (numbers are illustrative only, not performance guarantees). When a queried product is not yet cached, **which request pays that 90 ms?** Letting the first request load it is simple and avoids wasted work. Loading products before peak hours speeds up the first request, yet risks issuing thousands of unnecessary queries.

The choice must rest on **data access patterns, latency SLOs, loading cost, source load tolerance, correctness requirements, freshness, and capacity**. The DATA_CACHING module aims to reduce latency and source load while controlling keys, TTL, eviction, invalidation, cache stampedes, and distributed caching; Caffeine, Redis, and Spring Cache are tools to realize those choices.

After this lesson, you will be able to:

1. Describe the hit/miss/load/refresh/evict lifecycle under each strategy.
2. Identify strengths, costs, and risks of lazy loading, preloading, refresh-ahead, and hybrid combinations.
3. Select keys to warm based on real traffic and cache capacity.
4. Design rate-limited warmup with error handling, partitioning, and safe invalidation.
5. Apply Caffeine, Redis, and Spring Cache and measure impact via cold/warm latency, source load, and memory usage.

## 2. Properly Distinguishing Loading Mechanisms

| Mechanism | When Does It Load? | Who Triggers It? | Suitable Scenarios |
| --- | --- | --- | --- |
| **Lazy loading / cache-aside** | When a request encounters a miss | Application code | Large or unpredictable keyspace; most keys rarely queried |
| **Read-through** | When cache lookup misses, cache/provider calls loader | Cache abstraction | Decouple loading from business call path; still **on-demand loading** |
| **Eager loading** | At system or object initialization, before use | Initialization routine | Small, known dataset required immediately |
| **Preloading / cache warming** | Before anticipated traffic bursts; scheduled or event-driven | Job, startup hook, operator, or service | Predictable hot keys needing fewer cold misses |
| **Refresh-ahead** | Refreshes actively used keys before or near expiration | Loader/cache/job per policy | Hot values, expensive loads, business accepts designed refresh behavior |
| **Push update / event-driven refresh** | After relevant changes in source of truth | Event or sync system | Reliable change signals and manageable version ordering |

**Two distinct axes:** *Who orchestrates the read?* (application cache-aside vs. read-through) and *when does the read happen?* (on demand vs. proactive). Caffeine `LoadingCache.get` is on-demand read-through; it does not automatically warm all keys at startup. Spring `@Cacheable` likewise usually computes only on misses unless a task proactively invokes the method.

**Preloading does not mean all data must be loaded upfront.** Most production systems preload only a hot subset, leaving remaining keys to lazy load.

## 3. Key Lifecycle: Cold, Warm, Expired, and Invalidated

~~~mermaid
stateDiagram-v2
    [*] --> Absent: No entry yet
    Absent --> Loading: Request miss or warmup
    Loading --> Fresh: Load succeeds, put/SET with TTL
    Loading --> Absent: Load fails, avoid accidental error caching
    Fresh --> Fresh: Cache hit
    Fresh --> Absent: TTL expiration or eviction
    Fresh --> Absent: Post-update invalidation
    Fresh --> Refreshing: Proactive refresh if policy allows
    Refreshing --> Fresh: Publish complete new copy
    Refreshing --> Fresh: Keep old copy if failure policy allows
~~~

States to distinguish:

- **Cold cache:** no data yet, e.g., freshly started JVM or changed key namespace.
- **Warm cache:** frequently accessed keys already have sufficiently fresh copies.
- **Cache miss:** accessing a key without a usable copy; can happen even when most of the cache is warm.
- **TTL expiration:** entry reached its policy lifetime limit.
- **Eviction:** entry removed, potentially **before TTL**, due to capacity limits or replacement policies.
- **Invalidation:** system explicitly removes/invalidates a copy because source data changed.

Once an entry is evicted, expired, or invalidated, **the next access** under lazy loading reloads it. With preloading, a job can reload before requests arrive; however, unconditionally refreshing every evicted entry clashes with memory-bounding goals.

## 4. Lazy Loading: Paying the Cost Only When Data Is Truly Needed

### 4.1. Cache-Aside Flow

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant C as Cache
    participant D as Database
    U->>A: GET /products/123
    A->>C: GET key
    alt Hit
        C-->>A: Snapshot
    else Miss
        A->>D: Load product 123
        D-->>A: Product from source of truth
        A->>C: PUT snapshot + TTL
    end
    A-->>U: Response
~~~

Pseudocode:

~~~java
ProductSnapshot findProduct(ProductKey key) {
    ProductSnapshot cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    ProductSnapshot loaded = repository.loadSnapshot(key);
    if (loaded != null) {
        cache.put(key, loaded);
    }
    return loaded;
}
~~~

This is minimal logic. It lacks coalescing for concurrent same-key misses, distinguishing "not found" from database errors, or multi-instance coordination. Real code must handle those cases alongside timeouts and data contracts.

### 4.2. When Is Lazy Loading the Right Default?

Suitable when:

- Total keyspace is huge yet only a **small fraction** is used in any interval.
- Users apply diverse filters, locations, tenants, or unpredictable parameter combinations.
- Each key is accessed once or very rarely; preloading wastes work.
- Miss duration still meets SLOs, or an initial slow request is tolerable.
- Applications must start quickly without waiting to load large datasets.
- Memory is tight; cache only what is genuinely accessed.

**Pros:** simple, low wasted I/O, self-adapts to active keys, no huge "worth preloading" list to maintain. **Cons:** first request suffers source latency, cold starts hurt p95/p99, and concurrent misses can bottleneck the database.

### 4.3. Two Common Lazy Loading Pitfalls

**First: duplicate loads on the same key.** If 1,000 requests ask for a product whose TTL just expired, simple `getIfPresent` then `load` sends many identical queries to the database. You need same-key load coordination; Caffeine `LoadingCache.get` coalesces loaders within one cache instance, though not across JVMs.

**Second: constant misses on non-existent keys.** If `/products/999999` has no data, skipping null caching sends every repeat request to the source. A distinct `NotFound` value with a short TTL (*negative caching*) helps if business-approved; never cache network timeouts as non-existent products and never leak permission state.

## 5. Preloading: Paying the Cost at a Controlled Time

### 5.1. What to Load and When?

Preloading can occur:

1. **Before taking traffic:** during a dedicated startup phase or readiness gate if critical keys must be present.
2. **Before a predicted traffic surge:** e.g., warming a 09:00 flash-sale product list at a bounded rate beforehand.
3. **After publishing new data:** warming critical keys under a new version before shifting traffic routes.
4. **Driven by access signals:** hot keys shift by hour, region, or tenant; warmup reads metrics heatmaps.
5. **On schedule or business triggers:** start of day, lookup-table updates, campaign pricing, or specific configs.

### 5.2. Advantages

- Cuts latency of **initial requests** for accurately predicted keys.
- Reduces miss spikes during deployments or event kickoffs.
- Loads during off-peak hours with controllable rates and observable outcomes.
- For small critical config sets, enables verifying readiness before opening traffic.

### 5.3. Costs and Risks

- **Over-loading:** warmed keys expire or evict before anyone requests them.
- **Startup source spikes:** 20 instances each loading 2,000 keys trigger tens of thousands of simultaneous lookups.
- **RAM/Redis memory waste:** preloaded entries crowd out truly hot keys, increasing evictions.
- **Slow startup or flawed readiness:** blocking startup on warmup slows rollouts; without a readiness gate, background warmup after traffic starts still leaves early requests missing.
- **Early stale snapshots:** preloading before an update commits loads old data; post-update invalidation/revisioning is required.
- **Wrong data slice:** warmup missing tenant, locale, permissions, or key version caches incorrect entries.

Preloading **does not automatically raise hit ratio**. Picking the wrong keys can hurt efficiency by filling the cache and evicting useful keys early.

## 6. Decision Matrix: Choose by Access Pattern, Not Tool Preference

| Criterion | Favors Lazy Loading | Favors Preloading | Hybrid Approach |
| --- | --- | --- | --- |
| **Keyspace** | Huge or unknown ahead of time | Small and well-defined | Warm only a curated hot-key list |
| **Access pattern** | Scattered, many one-off keys | Clear, repeated hot set | Warm top-N, lazy-load the rest |
| **Miss latency** | Acceptable within SLO | Misses are costly and break SLO | Prewarm mandatory keys, coalesce misses elsewhere |
| **Source capacity** | Source withstands cold misses | Warmup can be shifted off-peak | QPS and concurrency budgets for both paths |
| **Predictability** | Low, user-driven choices | High, event- or schedule-driven | Update hot list continuously from metrics |
| **Memory limits** | Tight; keep only used keys | Enough room for working set | Calculate bytes/key, cap top-N, TTL, and eviction |
| **Freshness** | Frequently updated, unpredictable | Versioned/infrequently changing snapshots | Versioning + invalidation; preload only cacheable data |
| **Startup stability** | Needs fast startup | Data mandatory before traffic | Async warmup gated only for critical keys |
| **Instance count** | Each instance loads on demand | Redis warmed centrally | Prewarm L2 once, populate L1 within bounds |

**Quick rule of thumb:** start with rate-bounded lazy loading and metrics; add preloading only for **keys proven hot, expensive to miss, or required ready early**. For workloads combining hot keys and long tails, a **hybrid** approach usually beats "load everything" or "never preload".

### Selection Flowchart

~~~mermaid
flowchart TD
    A["A dataset to cache"] --> B{"Allowed to serve cached<br/>under correctness rules?"}
    B -->|No| Z["Read source of truth / custom sync design"]
    B -->|Yes| C{"Is there a key set almost<br/>certain to be used?"}
    C -->|No| D["Lazy load + single-flight + load bounds"]
    C -->|Yes| E{"Are initial misses costly<br/>or breaking SLO?"}
    E -->|No| D
    E -->|Yes| F{"Does warmup fit source<br/>and memory budgets?"}
    F -->|No| G["Shrink key count, batch warm, or critical keys only"]
    F -->|Yes| H["Prewarm hot keys + lazy-load remainder"]
    G --> H
    H --> I["Measure and tune top-N, TTL, concurrency"]
    D --> I
~~~

## 7. Quantifying Costs Before Preloading

### 7.1. Four Variables to Estimate

Over an observation window (say 15 minutes), let:

- `K`: total possible keys.
- `H`: keys predicted to be accessed and preloaded, with `H <= K`.
- `p_used`: fraction of warmed keys actually accessed before expiring or being evicted.
- `C_load`: cost to load one key (source requests, time, CPU/I/O).

Total preloading work is roughly `H * C_load` if each key loads once without shared-state hits. Wasted warmed keys are roughly `H * (1 - p_used)`. These are rough estimates; real systems also see multi-tier hits, retries, invalidations, transactions, and evictions.

If a key will be requested once, preloading only **shifts** the expensive read earlier rather than reducing total source reads. Its main benefit is removing the miss from the request path. If a key is reused multiple times within its TTL, **both lazy loading and preloading** cut source load after the initial load.

### 7.2. Quantitative Example

Suppose:

- Catalog has **50,000 keys**, averaging **3 KiB** per serialized value.
- In the first 15 minutes, roughly **300 keys** appear in most requests.
- Reading directly from the database takes ~**80 ms** and 1 query per key.
- Redis is empty; no invalidations occur during the window.

Rough comparison:

| Approach | Proactive Loads | Cold-Request Loads (if forecast holds) | Payload Memory Cost |
| --- | ---: | ---: | ---: |
| Full lazy | 0 | ~300 unique keys encountered | ~300 × 3 KiB = 900 KiB once loaded |
| Full preload | 50,000 | 0 if loaded cleanly and un-evicted | 50,000 × 3 KiB ≈ 146.5 MiB |
| Preload exact 300 hot keys | 300 | 0 for those keys | 900 KiB |
| Preload top 200 hot keys | 200 | Up to 100 unique un-preloaded keys if forecast holds | 600 KiB post-warmup, before lazy additions |

Numbers reflect **raw payloads only**, excluding metadata, indexes, allocator overhead, key versions, multiple JVM copies, or serializer overhead. If the 50,000 values vary widely in size, use actual value-size distributions, especially p95/p99.

Loading 50,000 keys capped at **100 keys/sec** takes at least ~**500 seconds** just for loads (excluding retries and overhead). Loading 200 keys at the same cap takes at least ~2 seconds. That explains why **picking the right key set** matters more than simply "turning on preloading".

**Note:** running warmup while the source is already overloaded—even if it prevents later misses—can worsen an ongoing outage. Costs, durations, and source headroom must be measured in a production-like environment.

## 8. Selecting Keys for Warmup

Do not rely blindly on "last month's top keys". Access frequencies shift by hour, user segment, promotion, and region.

Useful signal sources:

1. **Access metrics:** top-N by read counts during the matching time-of-day or recent window.
2. **Business calendar:** keys for upcoming promoted products, categories, configs, or reports.
3. **Critical lists:** configuration/lookup keys with high miss penalties or readiness impact.
4. **Change signals:** "new catalog version published" events to warm only affected keys.
5. **Deployment scope:** region, tenant, locale, currency, feature revision, key schema version.

A simple selection algorithm:

~~~text
candidate_keys = recently_hot_keys
               ∪ upcoming_campaign_keys
               ∪ critical_reference_keys

for each key:
    verify authorization/scope and current key schema
    estimate expected use before expiration
    estimate load cost and serialized size
    score = expected latency benefit / estimated load and memory cost

select keys by score subject to:
    max_keys, max_bytes, max_source_QPS, max_concurrency, max_duration
~~~

This is a conceptual heuristic, not a universal optimizer. Refresh it as workloads shift and measure the **warmed-but-never-hit** rate. Never store or prewarm private user data merely because an endpoint was hot; permission partitioning and security rules must govern key selection.

### When Should Everything Be Preloaded?

Full preloading makes sense for country code tables, small config sets, bounded geographic catalogs, or reference sets **genuinely needed by most requests**. Even then:

- Set size limits and measure memory.
- Use explicit data snapshots/versions, publishing only once validated.
- Decide whether startup may proceed before preloading finishes.
- Handle single-key load errors, partial snapshots, or temporary source unavailability.

Never turn the cache into a mirror of the entire database just because "RAM is faster than disk". Database buffer pools, indexes, and query design can handle general access without maintaining a hard-to-sync duplicate store.

## 9. Designing Safe Multi-Instance Warmup

### 9.1. Two-Tier Flow: L1 Caffeine and L2 Redis

~~~mermaid
sequenceDiagram
    participant W as Warmup coordinator
    participant R as Redis L2
    participant D as Database
    participant A as API instance
    participant L as Caffeine L1
    W->>R: GET hot key
    alt Redis miss
        W->>D: Load snapshot
        D-->>W: Versioned snapshot
        W->>R: SET key TTL
    end
    A->>L: GET hot key
    alt L1 miss
        A->>R: GET hot key
        R-->>A: Snapshot
        A->>L: Put immutable snapshot
    end
~~~

An architecture can **warm Redis centrally** and let each instance lazy-load Caffeine from Redis. That stops every instance from hitting the database. Still, if many instances warm the same Redis keys simultaneously without coordination, Redis traffic and DB misses can spike.

**Scope distinctions:**

- **L1 Caffeine:** JVM-local; warming 100 keys on one instance does not give another instance those 100 keys.
- **L2 Redis:** multiple instances see the same keys in Redis; L1 misses still pay network and serialization/deserialization costs.
- **Spring Cache:** a caching abstraction; it does not build two tiers, select warmup keys, or coordinate cluster-wide automatically.

### 9.2. Avoiding a "Warmup Stampede"

When 30 new pods roll out, never let all 30 scan the same 5,000-key list into the database simultaneously.

Controls:

- Run **one coordinator/job** to warm shared Redis keys, or partition keys deterministically across workers.
- When warming per-instance L1, use small batches, jittered start times, and bounded concurrency, reading preferably from already-populated Redis.
- Cap **source query rate** with backpressure; pause preloading when source health/load exceeds budget.
- Coalesce same-key queries (*single-flight*) within scope; across nodes, use leases/fencing or versions appropriately to avoid deadlocks and stale overwrites.
- Set proper TTLs and key versions, plus timeouts and backoff/jitter retries for transient errors.
- If the DB or Redis degrades, warmup must not take down serving if degraded operation is permitted.

**Distributed locks alone are not enough.** A lock can expire while a slow loader is still running; an older load finishing after a newer write can overwrite it. Where strict consistency matters, verify revision/version at cache write time or adjust read design.

### 9.3. Readiness and Startup

Two distinct policies must be stated explicitly:

**Mandatory warmup:** the instance is marked *ready* only after loading a minimum dataset and validating integrity. Must include timeouts, failure reporting, and rollback; keep critical keys minimal if warmup could drag out.

**Best-effort warmup:** the instance becomes *ready* immediately and warms in the background under rate limits; requests for un-warmed keys lazy-load. Avoids slowing deployments, at the cost of cold latency on initial requests.

In Spring Boot, post-startup hooks such as `ApplicationReadyEvent` **do not automatically create a readiness gate before traffic arrives**. If readiness depends on warmup, wire an explicit verifiable readiness indicator (or execute warmup prior to admitting traffic) rather than assuming an event firing means "all keys are ready".

## 10. Java Example with Caffeine: Lazy Read-Through and Selective Warmup

The snippet below illustrates Caffeine in a Java service. Assume `ProductKey` is an immutable record holding tenant and product ID, and `ProductSnapshot` is an immutable DTO returned by the source or L2 cache:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.List;

record ProductKey(String tenantId, String productId) {}

final class ProductCache {
    private final LoadingCache<ProductKey, ProductSnapshot> local;

    ProductCache(ProductLoader loader) {
        this.local = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build(key -> loader.loadSnapshot(key));
    }

    ProductSnapshot get(ProductKey key) {
        return local.get(key); // lazy: loads if no valid entry exists
    }

    void warm(List<ProductKey> hotKeys) {
        for (ProductKey key : hotKeys) {
            // Same loader and same cache; loads only absent keys.
            local.get(key);
        }
    }
}

interface ProductLoader {
    ProductSnapshot loadSnapshot(ProductKey key);
}
~~~

**Key behaviors:**

- `get(key)` reads local cache if present; on miss, the loader runs and Caffeine coordinates concurrent same-key loads within **one cache instance**. If the loader fails or returns invalid data, handle explicitly rather than silently caching errors.
- `warm(hotKeys)` invokes the exact same read path proactively, avoiding diverging result-construction logic.
- `maximumSize` and TTL bound capacity and age; preloaded keys can still be evicted or expire.
- `warm` is **sequential** here for illustration; for larger lists, run inside a job with max keys, max duration, concurrency limits, timeouts, retry/backoff, and per-key reporting. Never run unbounded lists on request threads.
- If `loader` reads Redis before DB, Caffeine acts as L1 in a two-tier setup; if it hits DB directly, it is a single local tier.

**Technical note:** Caffeine `LoadingCache.get` does not replace cross-JVM synchronization. Across multiple instances, each keeps its own `LoadingCache`.

### Caffeine Refresh-Ahead Differs from Scheduled Preload

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofMinutes(2))
        .expireAfterWrite(Duration.ofMinutes(10))
        .build(key -> loader.loadSnapshot(key));
~~~

`refreshAfterWrite` marks entries **eligible** for refresh after two minutes; it **does not create a periodic background job refreshing all keys**. When an eligible key is accessed, Caffeine can trigger an asynchronous refresh while continuing to serve the stale copy during reload. Use this only when brief staleness during refresh is acceptable and timeouts/failure handling are designed. Unaccessed entries still expire; scheduled preloading is a distinct policy.

If the business prohibits stale data, never enable refresh-ahead assuming it guarantees freshness. Version checks or source-of-truth reads at decision time may be required.

## 11. Spring Cache: Warmup Must Go Through the Real Cache Path

A `@Cacheable` method normally loads only when invoked and missed:

~~~java
@Service
class CatalogQueryService {
    private final CatalogRepository repository;

    CatalogQueryService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSnapshots",
        key = "'v3:tenant:' + #p0 + ':product:' + #p1",
        sync = true
    )
    public ProductSnapshot find(String tenantId, String productId) {
        return repository.loadSnapshot(tenantId, productId);
    }
}
~~~

Assume `@EnableCaching` and a `CacheManager` (Caffeine or Redis) are configured. `sync = true` asks the framework/provider to coordinate concurrent same-key loads if supported; it is **not a cluster-wide distributed lock across JVMs**.

A separate warmup component can invoke the method **through the Spring proxy**:

~~~java
@Component
class CatalogWarmup {
    private final CatalogQueryService query;

    CatalogWarmup(CatalogQueryService query) {
        this.query = query;
    }

    void warmSelected(List<ProductKey> keys) {
        for (ProductKey key : keys) {
            query.find(key.tenantId(), key.productId());
        }
    }
}
~~~

In this example, `warmSelected` is invoked by a coordinator/scheduler enforcing **key count and rate limits**; it is not an unthrottled startup hook. If `CatalogQueryService` calls `this.find(...)` internally within the same bean, the call usually bypasses the Spring proxy and skips `@Cacheable` interception.

With a Redis provider, warming from one instance lets other instances share the snapshot. With a Caffeine provider, calls warm only the executing process's cache. Coordinating Caffeine + Redis requires explicit two-tier wiring, because registering two `CacheManager` beans side by side does not create L1/L2 automatically.

**Never preload by firing random requests from an external script at production HTTP endpoints** without understanding rate limits, authorization, side effects, and circuit breakers. Use a dedicated warmup path with explicit contracts, metrics, and load bounds, encoding keys identically to live queries.

## 12. Redis: Preloading Shared Cache Without "Warm but Wrong" Data

Example Redis operations for one key:

~~~redis
SET catalog:v3:tenant:42:product:123 "{...serialized snapshot...}" EX 120
GET catalog:v3:tenant:42:product:123
TTL catalog:v3:tenant:42:product:123
~~~

`EX 120` sets a 120-second TTL. Real applications use defined serializers and validated snapshot payloads; the commands simply illustrate key lifecycle. Redis does not know which keys will be requested; an application or warmup job decides **which keys to fetch from the source to populate Redis**.

When warming Redis:

1. Construct keys using the exact same normalization as reads: tenant, locale, segment, schema/logic version, and result-affecting parameters.
2. Check whether a valid entry already exists. Avoid re-reading the DB unconditionally when Redis already holds a fresh copy.
3. Attach appropriate TTL and revision/`updatedAt` metadata; avoid publishing snapshots read from uncommitted transactions.
4. Cap key count, `GET`/`SET` rate, bytes/sec, DB request rate, and per-batch duration.
5. When rolling out new logic, consider a new namespace version; old keys still need TTLs/cleanup and sufficient RAM during migration.
6. Monitor hit ratio, expirations, evictions, memory, and **warmup-driven** source queries separately from request-driven queries.

Never unconditionally `SET` after a slow load if a newer update might have committed concurrently. If records carry reliable revisions or `updatedAt`, verify versions before publishing; under stricter requirements use atomic compare/update operations or suitable coordination.

### L1/L2 Ordering and TTL

Suppose L1 Caffeine TTL is 20 seconds and L2 Redis TTL is 120 seconds. If an instance populates L1 from Redis right before Redis expires, the newly populated L1 entry can survive past L2's expiration. Thus **a 20-second L1 TTL does not guarantee data is at most 20 seconds older than the source**. Avoid granting a full fresh TTL to already-aged entries if strict freshness bounds apply; carry absolute expiration timestamps or revisions and validate on reuse.

## 13. Freshness, Correctness, and Update Paths

Both lazy loading and preloading capture a **snapshot** at a point in time. A warm cache does not mean fresh data. When source data changes frequently, preloading can even make entries **go stale sooner** than an on-demand lazy miss triggered when the user arrives.

| Data Characteristics | Suggested Loading Policy | Correctness Conditions |
| --- | --- | --- |
| Content-hashed static assets | Browser/CDN on demand, preload critical assets if needed | URL changes when content changes; proper cache key |
| Small, rarely changing code tables | Versioned full preload; lazy fallback | Event/version switch when new config publishes |
| High-read product catalog | Warm top-N + lazy tail | TTL, invalidation, tenant/locale, revision |
| Low-reuse personal data | Isolated-key lazy load; or skip caching | Permissions, privacy, avoid shared-cache responses |
| Displayed inventory | Short-TTL lazy/refresh if business permits | Reservation/deduction must verify source of truth |
| Transaction balances or limits | Consider bypassing cache at decision point | Transactions, consistency, and live verification |

### When the Database Changes During Warmup

A race can occur:

1. Warmup job reads product revision 10 from database.
2. Another transaction commits revision 11; the system evicts the key.
3. The slow warmup job finishes and writes revision 10 into Redis **after the eviction**.

Result: the key reappears with a stale snapshot right after invalidation. Solutions depend on requirements: compare revisions at publish time, versioned keys, post-commit events via outbox, or bounded staleness with short TTLs. **Post-commit eviction alone does not prevent every race.**

Never preload uncommitted data. When loading via ORM, map to immutable DTOs rather than caching managed entities/proxies in Caffeine. If multi-field snapshots must be consistent, read from the source at an isolation level yielding valid snapshots.

### Preload and Cache Stampedes

Warmup reduces some cold misses **if** keys finish warming before traffic hits. Yet hot keys can still miss due to TTL expiry, eviction, cache outages, or new namespace versions. Maintain a dedicated stampede plan:

- Per-key single-flight/coalescing within an instance, and distributed coordination when needed.
- TTL jitter so keys do not expire in lockstep; avoid uncontrolled jitter when freshness bounds are tight.
- Bounded concurrency, timeouts, bulkheads/circuit breakers, and defined fallbacks.
- Use *stale-while-revalidate* only under an explicit stale-tolerance contract.
- Short-lived negative caching for confirmed not-found results, never conflated with transient errors.

## 14. Measuring Correctly: Distinguish Cold, Warm, and Warmup Cost

Do not judge solely by aggregate hit ratio. A preloading setup can hit 99% in demos while overloading resources during rollouts or underperforming at peak.

| Metric | How to Measure | Meaning |
| --- | --- | --- |
| **Cold-hit / warm-hit latency** (p50/p95/p99) | Split post-deploy requests, unwarmed keys, warmed keys | Did preloading actually eliminate user-facing misses? |
| **Hit ratio per L1/L2 and endpoint** | Separate Caffeine hits, Redis hits, DB misses | Shows which tier delivers value; avoid summing hit ratios blindly |
| **DB QPS, CPU, read I/O** | Split request-driven vs. warmup-driven load | Catches source load spikes during warmup windows |
| **Preload coverage** | Predicted hot keys warmed / target warmup keys | Measures completion ahead of events |
| **Wasted warmup rate** | Warmed keys never hit before expiry/eviction | Signals inaccurate predictions or mismatched TTL |
| **Warmup duration and failure rate** | Per batch, per instance, per source | Avoids slow deploys and unbounded retry storms |
| **Key count, bytes, eviction, heap/GC** | L1 and Redis separately | Is preloading crowding out active keys? |
| **Stale serves / revision mismatches** | Sampled comparison against source or version metadata | Hits do not automatically mean accurate and fresh |
| **Errors/timeouts/fallbacks** | During Redis/DB errors or concurrent misses | Does cache warming impede system recovery? |

### A/B or Canary Evaluation

One evaluation workflow:

1. Pick an endpoint and key set; record a **lazy loading** baseline across multiple traffic cycles.
2. Enable bounded **top-N preloading** on canary instances or an equivalent test window.
3. Track **first-request latency per key**, overall p95/p99, total DB QPS, and warmup-triggered queries.
4. Measure warmed-but-unused keys, post-warmup evictions, and time-to-ready.
5. Test cold caches, simultaneous multi-instance rollouts, temporary Redis outages, unreachable sources, and mid-run data updates.
6. Increase top-N or warmup frequency only when latency gains are clear while staying within source, memory, and freshness budgets.

If preloading fails to improve p99, do not blindly load more keys. Check whether p99 stems from another downstream call, uncacheable personalized requests, or Redis CPU/GC/network latency itself.

## 15. Three Complete Design Scenarios

### Scenario A: Low-Churn Reference Lookup

An application has a configuration table of ~80 entries; every order-processing request reads several entries.

**Design:** preload the entire **immutable, versioned snapshot** before serving traffic if it is a hard dependency. Caffeine alone can suffice if every instance needs the small table; Redis is unnecessary just because it is a cache. When configuration updates, publish a new version and swap the snapshot atomically at a clean consistency boundary, with clear startup/rollback timeouts.

**Why:** small, highly predictable working set where almost every entry is used; preloading avoids costly initial requests. Define explicitly whether running with a previously verified snapshot is allowed when the source is unreachable.

### Scenario B: 1-Million-Product Catalog with 500 Ultra-Hot Products

**Design:** one job warms Redis with the top 500 public keys across popular tenants/locales at a bounded DB read rate; pods lazy-load Caffeine from Redis, and all other keys lazy-load on demand. Track warmup hit coverage, wasted warmup, and evictions, plus post-update catalog invalidation.

**Why:** preloading 1 million keys wastes memory and chokes the source. Warming the top 500 removes high-probability cold misses from the user path.

### Scenario C: Search API with Dozens of Arbitrary Filters

**Design:** use lazy loading or skip caching high-cardinality queries; normalize keys and cache only genuinely repeated queries. If dashboards feature stable default filters that are hot, warm those specific defaults only.

**Why:** impossible to predict all query combinations; full preloading is pure waste. For permission- or user-scoped queries, partition caches properly or avoid shared caching.

## 16. Practice Exercise: Choosing a Loading Strategy for an E-Commerce System

Suppose a Spring Boot service has:

- **Caffeine L1** in each API instance: `maximumSize=20_000`, target TTL 30 seconds.
- Shared **Redis L2**: target TTL 180 seconds.
- **Database** as source of truth; product detail query takes ~60–120 ms.
- 12 API instances; 100,000 total products, of which ~250 products drive 70% of views between 12:00 and 13:00.
- One daily deployment near peak hours, plus price edits right before 12:00.

**Tasks:**

1. Classify keys into **hot set**, **long tail**, and **strong-consistency keys**. Decide which lazy-load, which preload, and which skip cache at decision points.
2. Diagram the L1 → L2 → DB flow; mark who absorbs misses, who builds snapshots, and where TTL and invalidation apply.
3. Design a warmup job loading the top 250 into Redis before peak with configurable **max keys, QPS, concurrency, timeout, and retry budget**.
4. Let API instances lazy-load from Redis to avoid 12 instances reading the DB redundantly. Prewarm L1 only if measured demand justifies it and under load limits.
5. Handle price updates happening during warmup: use revisions, versioned keys, or version checks so stale prices never overwrite newer ones.
6. Propose stampede prevention if Redis evicts/expires all 250 keys at 12:00.
7. Compare before/after p95/p99 and DB QPS, including warmup cost, wasted keys, memory, eviction, and post-update freshness.

### Design Check Hints

Suppose Redis holds all 250 warmed keys yet post-deploy each Caffeine instance starts cold: **the first access on each instance still misses L1** while hitting L2, so avoiding DB latency does not eliminate all network latency. If all 12 instances warm L1 together, Redis can receive a sharp GET burst; verify load headroom.

If a product's price updates in the database after Redis was warmed but before 12:00, **invalidation/versioning** is mandatory. Saying "preload completed" never proves data is fresh enough.

### Self-Check Questions

1. Why is lazy loading usually better when the keyspace is huge yet most keys are queried only once?
2. Why can preloading all keys sometimes **lower** hit ratio rather than raise it?
3. Does Caffeine's `refreshAfterWrite` run a periodic timer refreshing every key even when unaccessed?
4. Does warming Redis from one pod simultaneously warm Caffeine on all pods? Does Spring Cache build a two-tier cache automatically?
5. What error can warming before database commit cause? Does TTL eliminate races between warmup and invalidation completely?
6. Which metrics prove warming the top 200 is worth keeping over warming the top 2,000?

**Completion criteria:** you can explain **when and who pays the loading cost**, pick warmup key sets with explicit load and memory caps, design safe fallbacks and invalidation, and verify through percentile latency, source QPS, per-tier hit ratios, wasted warmup rate, and data freshness. That is the foundation for using **Caffeine, Redis, and Spring Cache** effectively in the **DATA_CACHING** module.
