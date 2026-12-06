# Computed-Result Caching vs. Retrieved-Data Caching

> **Chapter:** Data Scope  
> **Module:** DATA_CACHING  
> **Focus:** Selecting the right target to cache in order to reduce latency and origin load while keeping correctness, freshness, and capacity under control.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **retrieved-data caching** (data/retrieval cache) from **computed-result caching**, including cases where a result exhibits both traits.
2. Analyze the cost source of a call: database/API I/O versus CPU and processing steps.
3. Define cache keys, data dependencies, freshness requirements, and invalidation timing for each approach.
4. Estimate benefits, capacity, cache hit rate, and cache stampede risks before choosing Caffeine, Redis, or Spring Cache.
5. Scope caching for a mixed business workflow instead of caching entire responses by habit.

## 1. What Do the Two Cache Types Store?

**Retrieved-data caching** stores data or read results fetched from another source so subsequent requests avoid hitting that source again. Origins are typically databases, internal services, third-party APIs, or object stores. Examples:

- Product profile read from a database by `tenantId` and `productId`.
- Categories displayed by `locale`.
- Shipping route configuration fetched from a config service.

**Computed-result caching** stores the output of a repeatable computation given an equivalent set of inputs. The primary goal is avoiding redundant processing work. Examples:

- Cost simulation results for the same quantity, shipping zone, and rule version.
- Risk scoring output from the same model on identical inputs.
- Rendered representations generated from the same document content and template version.

The two types do not differ by storage product: both can use Caffeine, Redis, or the Spring Cache abstraction. The core difference lies in **what generates value and what conditions render a cached result invalid**.

```mermaid
flowchart LR
    A["Request by key"] --> B{"Cache hit?"}
    B -- "Yes" --> C["Return stored value"]
    B -- "No: retrieved data" --> D["Read origin DB / API"]
    B -- "No: computed result" --> E["Run algorithm / processing"]
    D --> F["Write to cache"]
    E --> F
    F --> G["Return result"]
```

In practice, a computation may read from a database, while an SQL query may perform complex joins, aggregations, and sorting. Thus these are **two lenses on cost and dependencies**, not mutually exclusive categories.

## 2. Design-Decision Comparison Table

| Criterion | Retrieved-Data Cache | Computed-Result Cache |
| --- | --- | --- |
| Stored target | Records, lists, projections, or responses fetched from an origin | Algorithm outputs, transformations, simulations, or aggregations |
| Work avoided on hit | DB queries, disk reads, API calls, deserialization | CPU, heavy math, rule evaluation, rendering, or transformation pipelines |
| Source of correctness | Current origin state and access permissions | Inputs, algorithm version, and all dependent data used in computation |
| Typical cache key | `tenant + entityId + locale + filter` | Normalized inputs + tenant + algorithm/dataset version |
| Cause of invalidation | Data insert/update/delete, permission change, projection change | Input change, algorithm/rule change, underlying data change |
| Freshness strategy | TTL, update-driven invalidation, version/key namespace | Stable input keys for pure functions; versioned inputs/rules and invalidation when dependencies exist |
| Risk on mass misses | DB/API load spike, connection pool exhaustion, or rate limiting | CPU spike, long queues, timeouts; if dependent on I/O, also spikes DB load |
| Benefit metrics | Source requests, DB CPU/I/O, latency, hit rate | CPU time, algorithm execution count, throughput, latency, hit rate |
| Capacity considerations | Key count, payload, metadata, cache replicas | Input combinations, output size, reusable duration |
| When not to cache | Data needing strong consistency with no way to enforce it; unpartitioned permission-bound results | Inputs always differ, results depend on unmodeled time/randomness, outputs rarely reused |

There is no universal rule that "computed caches are always better" or "data caches must always use short TTLs." The answer depends on work saved, reuse ratio, and required correctness in the specific problem.

## 3. Example A: Retrieved-Data Caching

Consider an API:

```http
GET /tenants/t-42/catalog/categories?locale=vi-VN
```

The application reads categories from the database, maps them to DTOs, and returns them. Many users in the same tenant and locale receive the same list; categories change a few times per day.

Flow on a **cache miss**:

1. Build a key from tenant, locale, and any parameters that genuinely affect the result.
2. Read the data source.
3. Return the DTO and store the eligible copy in the cache.
4. Later reads with an equivalent key can be served directly from cache.

Illustrative logical key:

```text
catalog:categories:{tenantId}:{locale}
```

**Decision points:** Which tenant owns the categories, which locale is displayed, and are there permissions controlling hidden categories? A key containing only `locale` can serve one tenant's data to another. Every request must still enforce authorization; a cache never replaces authorization.

### Dependencies and Invalidation

The response may depend on both `category` and `category_translation` tables. If category names are updated by an import job, that same cached result must be treated as changed even though the read API never modifies tables itself.

Example freshness contract:

> After a category change commits successfully, new requests must receive the updated version within at most 30 seconds.

If the system observes all write paths completely, it can invalidate affected list keys post-commit. If relying solely on TTL, verify that TTL and any stale/refresh features across cache tiers truly honor the 30-second bound. If you cannot guarantee it, do not claim the cache meets this requirement.

**On failure:** A cache miss can still fall back to the DB or origin API; plan for origin pressure if many keys expire simultaneously.

## 4. Example B: Computed-Result Caching

Consider a shipping-fee estimator taking package count, destination zone, and a versioned rule set:

```text
Input:
  tenantId = t-42
  packages = 12
  destinationZone = zone-3
  rulesVersion = shipping-v17

Output:
  estimatedFee = 245000 VND
```

Suppose the algorithm runs multi-step calculations, and the `shipping-v17` rule set is an **immutable** snapshot. When the same inputs arrive again, the application can reuse the result without re-running the algorithm.

Illustrative logical key:

```text
shipping-estimate:{tenantId}:{packages}:{destinationZone}:{rulesVersion}
```

Here, old entries do not necessarily go "stale over time." Results from `shipping-v17` remain valid for **version v17** as long as the algorithm and all dependent data stay unchanged. When the system switches to `shipping-v18`, requests on the new version generate a different key. v17 entries can simply wait for TTL/eviction to free memory.

**Decision points:** If the calculation silently reads current prices, current wall-clock time, user attributes, exchange rates, or random numbers, the inputs listed above are **insufficient** to guarantee repeatability. You must:

- Include those dependencies in the key as appropriate values/versions;
- Or read a fixed versioned snapshot and compute over that snapshot;
- Or invalidate when underlying data changes;
- Or skip caching if correctness cannot be satisfied.

Never assume every Java method is "pure" simply because it is named `calculate()`.

### Canonicalized Inputs

Two requests can be semantically identical while differing in representation: reordered filters, whitespace, units, timezones, or letter casing. Before caching:

1. Define the **business equivalence** criteria for two input sets.
2. Normalize strictly according to those criteria.
3. Build a deterministic key including version, tenant, and permission context if needed.
4. Keep results immutable or copy on read to prevent callers from mutating cached objects.

If the key hashes a large input, hash a canonical representation with a suitable algorithm and evaluate collision odds, data leakage via keys, and reproducibility across application releases.

## 5. One API Can Require Both Cache Types

A product-page API may combine:

- **Product description and images:** Retrieved from storage; infrequently changed.
- **Estimated shipping fee:** Computed from versioned rules.
- **Order-confirmation stock:** Must rely on authoritative data at decision time.
- **Display price:** Depending on pricing policy, requires invalidation or reading current price.

```mermaid
flowchart TD
    A["GET product page"] --> B["Read description / metadata"]
    A --> C["Compute shipping fee"]
    A --> D["Read price and stock status"]
    B --> E["Retrieved-data cache<br/>by tenant + productId + locale"]
    C --> F["Computed-result cache<br/>by inputs + rulesVersion"]
    D --> G["Enforce business freshness"]
    E --> H["Assemble response"]
    F --> H
    G --> H
```

Splitting this way gives each part its own key, TTL, and update rule. Caching the whole response is faster to set up initially, yet forces fast-changing fields to expire the entire response prematurely—or keeps sensitive fields cached longer than allowed.

**Note:** If the user proceeds to place an order, the stock/price used for the commitment must be confirmed via an appropriate consistency mechanism at the authoritative source. A cached display value is not automatically valid for write decisions.

## 6. Comparing via Cost Model and Hit Ratio

Actual hit rate depends on the request sequence over time, key set, TTL, eviction, data versioning, and access patterns. **A high read/write ratio does not guarantee a high hit rate.**

For each request, let:

- `T_source`: execution time without a cache.
- `T_hit`: time to fetch result on a cache hit.
- `T_miss`: miss time, including lookup, origin work, and cache write.
- `h`: observed hit ratio, from 0 to 1.

Approximate average time:

\[
E[T_{\text{cache}}] = h \times T_{\text{hit}} + (1-h) \times T_{\text{miss}}
\]

Caching lowers average latency if `E[T_cache] < T_source`. This simple formula omits resource contention, concurrency, network nuances, cache tiers, and tail latency; validate under real load. Specifically, never use this average to directly infer p95 or p99.

### Hypothetical Numerical Example

| Scenario | Uncached | Hit | Miss | Hit Rate | Avg Time with Cache |
| --- | ---: | ---: | ---: | ---: | ---: |
| Read categories from DB | 30 ms | 2 ms | 33 ms | 80% | 8.2 ms |
| Heavy simulation | 250 ms | 3 ms | 258 ms | 80% | 54 ms |

Calculation:

- Retrieval: `0.8 × 2 + 0.2 × 33 = 8.2 ms`.
- Computation: `0.8 × 3 + 0.2 × 258 = 54 ms`.

Both examples share the same hit rate, yet absolute savings differ widely. For categories, the value is typically reducing DB reads and I/O. For simulations, the value may be freeing CPU to increase throughput. These numbers are illustrative only—not benchmarks for Caffeine, Redis, or Spring Cache.

Across 10,000 requests with an 80% hit rate, theoretical executions of the original work drop to ~2,000, *before* factoring in refreshes, cache warming, request races, eviction, and fallback behavior. Measure actual origin accesses and CPU time, not hit rate alone.

## 7. Choosing Cache Keys by Dependency Type

Picking the wrong key causes **wrong results** even when the cache always hits.

| Scenario | Required Key Factors | Easily Missed Dimensions |
| --- | --- | --- |
| Product record read | Tenant, product ID, projection version if format changes | Locale, view-permission scope |
| Category list | Tenant, locale, filters affecting output | Visibility status, access permissions |
| Simulation calculation | Normalized inputs, tenant, algorithm and rule-set versions | Background data, timezone, units, random seed |
| Document conversion | Content/ID + revision, template version, format options | External assets, fonts/locale, engine version |
| Report aggregation | Filters, data range, data snapshot/version | Newly arrived data within window, authorization rules |

For retrieval, keys usually track **origin data identity**. For computation, keys usually track **the identity of the entire computation**: inputs plus the version of everything that changes the output.

Large inputs should not blindly become huge keys containing sensitive data. Use snapshot identifiers or digests of canonical data; ensure all instances produce identical keys without risking collisions between distinct results.

## 8. How Do TTL, Invalidation, and Versioning Differ?

**TTL** limits how long an entry lives under cache policy; **invalidation** proactively removes entries no longer valid; **key versioning** lets new results avoid colliding with old-version entries.

| Mechanism | Retrieved-Data Cache | Computed-Result Cache |
| --- | --- | --- |
| TTL | Bounds retention time of mutable data | Bounds storage footprint of computed outputs, even if still valid |
| Event invalidation | Deletes related keys after origin write commits | Deletes outputs if dependent data/rules change without version in key |
| Versioned keys | Can follow data revision or schema/projection version | Useful for immutable algorithm/ruleset/dataset snapshots |
| Capacity eviction | Drops less-used records to reclaim space | Drops rarely reused input combinations to prevent key explosion |

An immutable formula or algorithm can yield results that remain valid indefinitely. Even so, keys cannot live forever: diverse input combinations can exhaust Caffeine heap or Redis memory. **TTL and eviction are also capacity-control tools**, not just freshness tools.

### Subtle Cases to Consider

**Multi-source write paths:** Data gets updated via REST APIs, batch imports, and external systems. Invalidating in a single controller is insufficient. Ensure all relevant mutation paths are observed.

**Race between miss and invalidation:** Request A reads old data on a cache miss; Request B commits a new version and deletes the cache; then A writes the old data into the cache. A single cache delete does not necessarily prevent this race. Under strict requirements, consider monotonic versions/tokens to reject stale writes, sequence coordination, or alternative consistency mechanisms, and test actual concurrency races.

**Two algorithm versions:** If App A runs algorithm v17 and App B runs v18 while sharing the same key, outputs get mixed. Calculation version must be in the key or cache namespace whenever differences alter output.

**System clock:** A computation calling `now()` without a timestamp parameter produces time-dependent output. Only cache if staleness is acceptable or freeze the timestamp inside the key/snapshot.

## 9. Spring Cache Patterns for Both Cases

Spring Cache provides annotations like `@Cacheable` to apply lookup–compute/load–put semantics around a method call. Whether entries live on the application heap or in a shared cache depends on the configured `CacheManager` and backing store.

Illustrative Java example showing two methods with immutable keys:

```java
import org.springframework.cache.annotation.Cacheable;

record ProductKey(String tenantId, String productId, String locale) {}

record EstimateInput(
    String tenantId,
    int packages,
    String destinationZone,
    String rulesVersion
) {}

public class CatalogAndEstimateService {
    private final ProductRepository repository;
    private final RulesRepository rules;
    private final ShippingCalculator calculator;

    public CatalogAndEstimateService(
        ProductRepository repository,
        RulesRepository rules,
        ShippingCalculator calculator
    ) {
        this.repository = repository;
        this.rules = rules;
        this.calculator = calculator;
    }

    // Retrieved-data cache: avoid repeated origin reads.
    @Cacheable(cacheNames = "product-details", key = "#key")
    public ProductDto getProduct(ProductKey key) {
        return repository.fetch(key.tenantId(), key.productId(), key.locale());
    }

    // Computed-result cache: avoid repeated calculations.
    @Cacheable(cacheNames = "shipping-estimate", key = "#input")
    public Money estimate(EstimateInput input) {
        // rulesVersion points to an immutable rule-set snapshot.
        RuleSet snapshot = rules.byVersion(input.rulesVersion());
        return calculator.calculate(
            input.packages(), input.destinationZone(), snapshot
        );
    }
}
```

This is **illustrative code**: types `ProductRepository`, `ProductDto`, `RulesRepository`, `RuleSet`, `ShippingCalculator`, and `Money` are hypothetical application types, not a standalone buildable example.

Mandatory assumptions:

1. `ProductKey`, `EstimateInput`, outputs, and snapshots are treated as immutable; if data changes, a new version must be generated or the proper key invalidated.
2. Price/rule updates must never silently alter `estimate()` output while `rulesVersion` remains unchanged.
3. Cache provider setup must ensure deterministic keys and compatible serialization. With Redis, define key representations compatible across instances and releases; do not assume default Java serialization is suitable.
4. Under standard proxy-based AOP, `@Cacheable` applies to calls passing through the Spring proxy; self-invocation within the same bean can bypass caching. Design call boundaries, tests, and cache configuration accordingly.
5. `product-details` invalidation must follow data update events and freshness constraints; that wiring is not shown in the snippet above.

Do not rely on annotations alone to claim the cache satisfies data policy. Expiry, eviction, serialization, topology, and update rules still need explicit configuration and testing.

## 10. What Problem Classes Do Caffeine, Redis, and Spring Cache Solve?

| Tool | Typical Role | Considerations |
| --- | --- | --- |
| **Caffeine** | Local in-JVM cache, very fast access; usable for both data and computed results | Separate data per instance; duplicates consume heap; cross-instance invalidation needs a separate mechanism |
| **Redis** | Shared cache across instances, with TTL and server-side data management | Network latency, serialization, capacity, eviction policy, network/node failures, and load on Redis |
| **Spring Cache** | Abstracts cache operations inside Spring applications | Does not automatically handle event invalidation, consistency, or picking the right data to cache |

**Selection pointers by problem:**

- CPU-heavy calculations with small outputs and high per-instance repetition can fit Caffeine if heap and sharing needs are manageable.
- Retrieved data shared across multiple replicas can fit Redis once sharing and invalidation are properly designed.
- If multiple instances compute an expensive result, Redis lets them share the stored outcome; however, **Redis alone does not stop instances from computing the same key simultaneously on a miss**.
- You can combine tiers (L1 Caffeine, L2 Redis) once cross-tier invalidation is understood and benefits are measured; extra layers increase staleness risk and operational complexity.

The decision criterion is never "Caffeine for computed, Redis for retrieved." Both cache types can use either tool; base the choice on latency, reuse, freshness, resources, and sharing scope.

## 11. Cache Stampede and Cache Miss Scenarios

Suppose an algorithm consumes 500 ms of CPU for key `report:tenant-42:period-2026-11`. When the entry expires, 200 concurrent requests miss at once. Without coordination, the application may execute 200 identical calculations, saturating CPU. For retrieved-data caches, the equivalent triggers 200 DB queries or upstream API calls.

Mitigations to evaluate based on system support:

- **Single-flight / request coalescing:** For the same key within one instance, only one request runs the work while others share the result. Usually protects only within a single instance.
- **Distributed coordination:** When needed, guard heavy multi-instance work using time-bounded synchronization with proper error handling and semantics. Distributed locks do not guarantee correctness if a worker loses its lock or times out.
- **TTL jitter and staggered refresh:** Reduces the chance of many keys expiring together; does not eliminate stampede on a single hot key.
- **Early refresh or `stale-while-revalidate`:** Smooths load **only when** the business permits stale outputs. Never use stale fallback where immediate correctness is required.
- **Concurrency limits and origin protection:** Prevents cache misses from dumping full load onto DB or CPU pools.

For computed-result caches, measure CPU time and queueing on misses; for retrieved-data caches, measure connection pool pressure, query latency, rate limits, and upstream errors.

## 12. Capacity and Access Patterns: Same Hit Rate, Very Different Cost

Suppose both groups receive 100,000 reads/day:

- **Retrieval group A:** 400 keys, ~5 KiB payload each, heavily repeated reads.
- **Computation group B:** 80,000 input combinations, ~200 KiB output each, mostly read once.

Estimated raw payload if retaining everything:

- A: `400 × 5 KiB = 2,000 KiB`, roughly 1.95 MiB.
- B: `80,000 × 200 KiB = 16,000,000 KiB`, roughly 15.26 GiB.

This excludes overhead, serialization, replication, and multiple JVMs. If B is rarely re-read before eviction, caching the final output raises cost while saving little CPU.

To choose the scope, examine:

1. **Key reuse within the TTL window:** How many keys receive a second or subsequent read?
2. **Working set:** Number of keys actively used over a short enough span.
3. **Value size:** Should you cache the whole output or only the expensive sub-result?
4. **Key size:** Avoid keys embedding entire documents, long filters, or secret info.
5. **Capacity sensitivity:** Under heavy eviction, how sharply does hit rate drop?
6. **Miss cost:** A 2 ms miss versus a 2-second miss may merit different retention priorities.

Some computed results are better served by **precomputing** popular input sets on a schedule or after change events, instead of caching arbitrary input combinations on demand. That is a distinct architectural choice requiring measurement and validation.

## 13. Workflow for Choosing Cache Type on a Specific Call

Take a concrete call, e.g., `getInvoicePreview(tenant, invoiceId, templateVersion)`:

1. **Trace the execution path:** Fetch invoice from DB, load template, format numbers, render content.
2. **Locate the expensive segment:** If DB fetch takes 80 ms and render takes 5 ms, consider retrieved-data caching. If DB takes 5 ms and render takes 300 ms, consider computed/rendered-result caching.
3. **Measure reusability:** How often are the same invoice revision and template version read again? Render caching performs poorly if every preview differs.
4. **List dependencies:** Invoice revision, tenant, template version, locale, view permissions, external data.
5. **Write the freshness contract:** After editing an invoice, must the preview change immediately or is lag allowed? This governs invalidation and revision usage.
6. **Design key and invalidation scope:** E.g., cache rendered preview by `tenant + invoiceId + invoiceRevision + templateVersion + locale`; check permissions on every access.
7. **Estimate costs:** Hit/miss, CPU, DB calls, payload, key count, and memory.
8. **Load test and verify correctness:** Measure latency/load reductions and actively test updates, deletes, races, and multiple instances.

Outcomes might be:

- Cache the source invoice by ID/revision.
- Cache the rendered preview by revision/template.
- Cache both if each tier shows clear independent benefit.
- Do not cache if reads do not repeat or correctness cannot be guaranteed.

## 14. Post-Trial Verification Metrics

| Metric Group | Measure for Retrieval Cache | Measure for Computed-Result Cache |
| --- | --- | --- |
| Performance | API p50/p95/p99, DB/API duration, cache lookup time | API p50/p95/p99, CPU time per computation, queue and cache lookup time |
| Cache effectiveness | Hits, misses, loads, evictions, avoided DB/upstream calls | Hits, misses, avoided algorithm runs, CPU time saved |
| Capacity | Entry count, payload sizes, heap/Redis memory | Input combinations, output sizes, heap/Redis memory |
| Correctness & freshness | Lag from commit to new data, wrong-version count | Do identical input+version produce consistent outputs? Does version change generate new output? |
| Resilience under load | DB connection saturation, API rate limits, upstream errors | CPU saturation, wait time, duplicate computations during stampede |

Never attach full raw cache keys or PII to metric labels: high cardinality overloads observability systems. Use data group, cache name, hit/miss outcome, and controlled logs/tracing to investigate specific keys.

Always compare against an **equivalent baseline** in traffic, data, instance count, and warm-up behavior. Only after collecting metrics should you finalize TTL, eviction, invalidation, and storage placement.

## 15. Practice Exercise and Suggested Answers

A reporting system has three steps:

- **A — Read dashboard config:** 50,000 times/day, 100 tenant/locale combinations; changes a few times/week, up to 5 minutes staleness allowed.
- **B — Compute ranking score:** 30,000 times/day; full input includes filters and model version, producing 25,000 distinct combinations; one calculation takes 400 ms CPU.
- **C — Export summary PDF:** 15,000 times/day, only 300 combinations of `reportId + revision + templateVersion`; each render takes 800 ms; when the report revision changes, the new version must appear immediately after commit succeeds.

**Questions:**

1. Which parts are candidates for retrieved-data caching, and which for computed-result caching?
2. Why is "400 ms CPU per calculation" insufficient justification to cache B?
3. What components should C's key contain, and what must be controlled when data changes?
4. If C uses Redis across multiple replicas, how do you avoid too many requests rendering concurrently on a cache miss?
5. What must be measured to conclude the cache actually delivered a net benefit?

**Reference Answers:**

- **A:** Suitable to trial retrieved-data caching; minimal key needs tenant, locale, and any content-affecting conditions. Verify TTL or invalidation satisfies the 5-minute limit.
- **B:** A computed result, yet most keys may be read only once. Measure repeat-read distribution; consider caching only hot inputs, decomposing the computation, precomputing, or optimizing the algorithm.
- **C:** Strong candidate for rendered-result caching due to high reuse, high render cost, and explicit revisions. Key can include tenant, reportId, revision, templateVersion, locale, and content-affecting attributes. Check view permissions, dependencies external to the report, and fetching the latest revision post-commit.
- **Stampede protection:** Use per-instance request coalescing and, if cross-replica coordination is needed, distributed synchronization with proper timeout/error handling; verify revision-keyed renders are never mixed.
- **Verification:** Compare latency, CPU, render counts, DB/upstream load, hits/misses, evictions, capacity, and post-update correctness under equivalent load.

## Conclusion

**Retrieved-data caching** mainly saves the work of fetching data from an origin; **computed-result caching** mainly saves re-executing processing logic. In both cases, the decisive design questions are: *is the same key reused often enough, which dependencies invalidate a result, and does caching yield measurable gains within freshness, access-control, and capacity bounds?*

Answering those questions sets the right cache scope before diving into cache key design, TTL, eviction, invalidation, stampede prevention, and implementation with Caffeine, Redis, and Spring Cache.
