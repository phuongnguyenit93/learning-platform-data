# Identifying Frequently Read and Infrequently Changed Data

> **Chapter:** Data Scope  
> **Topic:** Identifying frequently read and infrequently changed data  
> **Module:** DATA_CACHING

## Learning Objectives

After this lesson, you will be able to:

- Distinguish data with **high read volume** from data with **high cache reusability**.
- Measure read counts, update frequency, distinct accessed keys, query cost, and freshness requirements for a dataset.
- Identify data that is suitable, conditionally suitable, or unsuitable for caching.
- Produce a list of cache candidates backed by evidence and verification criteria before implementing with Caffeine, Redis, or Spring Cache.

A cache reduces latency and hits to the data source, but not every heavily read dataset is worth caching. This lesson focuses on the first step of cache design: **defining the right data scope** before choosing cache keys, TTL, eviction, or invalidation mechanisms.

## 1. When Is a Dataset Worth Considering for Caching?

Imagine an API returning a list of countries: thousands of users request this list every hour, while its content updates very rarely. If every request queries the database and constructs the exact same result, the system repeats unnecessary work. A cache can hold the result for a period of time to serve subsequent requests.

A strong cache candidate typically has four characteristics:

1. **Repeated reads:** The same data key or same result is requested multiple times.
2. **Relatively stable values:** Data changes infrequently compared to how often it is read, or updates can be reliably detected and handled.
3. **Sufficient reusability:** Future reads are likely to hit stored entries, rather than each request using a unique key.
4. **Controllable correctness:** Update lag (staleness), access control, and resource costs stay within acceptable business limits.

The first two factors create the opportunity; the last two determine whether that opportunity is genuinely safe and effective.

**Comparison Examples:**

| Data | Access Characteristics | Initial Assessment |
| --- | --- | --- |
| Country codes, localized display names | Many users read the same set of values, rarely updated | Strong candidate; verify locale and freshness policy |
| Product categories | Read frequently, category tree edited occasionally | Cacheable if scoped keys are invalidated/updated on change |
| Regional shipping rules | Shared across many requests, but policy changes must take effect quickly | Conditional; requires a reliable invalidation mechanism |
| Inventory at order placement time | Heavily read, but also written continuously; inaccuracies have serious impact | Do not use stale cached copies as the final decision source |
| Personalized user feeds | High total reads, but many results are read only once | Measure reuse per user and parameters |
| Account transaction balances | May be heavily read, requires very high correctness | Do not rely on simple TTL caching for financial decisions |

Data that **changes infrequently** can still be unsuitable for caching if a single update must be visible immediately. Conversely, data that changes relatively often can still be partially cached if the system handles invalidation and consistency checks properly.

## 2. Measure "High Read Volume" at the Key Level, Not Just the API Level

Suppose two endpoints each receive 100,000 requests/day:

- Endpoint A accesses only 200 category codes; on average, each code is read 500 times/day.
- Endpoint B accesses 95,000 distinct user/filter combinations; most combinations are read only once.

Total request volume is nearly identical, yet A has far greater cache hit potential than B. Therefore, you must define the **cacheable unit** before measuring.

A unit may be a record by ID, a grouped list, a per-tenant configuration, or a query result for a parameter set. For example:

- `country:{code}:{locale}` for country names by code and locale.
- `categories:{tenantId}:{locale}` for categories by tenant and locale.
- `shipping-rule:{region}:{customerTier}` for shipping rules by region and customer tier.

These patterns only illustrate **key scope**. The final key must include every factor that alters the result, including access-control scope where applicable; the system must still verify permissions before returning data.

### Metrics to Collect

| Metric | Question to Answer | Notes |
| --- | --- | --- |
| Read requests | How many times is the dataset read per minute/hour/day? | Analyze both peak hours and normal days |
| Distinct read keys | How many truly distinct keys are read? | Many read-once keys lower reusability |
| Reads per key | On average, how many times is each key re-read? | Averages can hide skewed distributions |
| Read/write ratio | How many more reads than changes occur? | Must count writes affecting the **cached result**, including dependent tables |
| Write frequency per key | How often does a specific key change? | Better than total writes across an entire table |
| p50/p95 read latency | How long does reading the origin take, especially at the tail? | Can measure both DB time and application processing time |
| Payload size & key count | Roughly how much memory will the cache consume? | Add overhead, replicas, and size variance |
| Freshness requirement | After the origin changes, how long at most may users see old data? | A business requirement, not derived from write frequency |

The *reads per key* metric can be approximated as:

\[
\text{Reads per key} = \frac{\text{Read count}}{\text{Distinct read keys}}
\]

The *read/write ratio* metric:

\[
\text{Read/write ratio} = \frac{\text{Read count}}{\text{Updates affecting the result}}
\]

If no updates occur during the measurement window, the second ratio is mathematically undefined. You can report "no writes observed" instead of concluding the data is immutable. Both ratios are for **screening** only and do not directly predict hit rate.

### Observe the Distribution, Not Just Averages

A set of 10,000 keys might have 20 "hot" keys accounting for 85% of reads. Caching those 20 hot keys can deliver major benefits even if most remaining keys are rarely re-read. Also inspect:

- Share of reads from the top 10/top 100 keys (hot-key concentration).
- Number of keys read at least 2, 5, or 10 times in the measurement interval.
- Time gap between reads of the same key; if reads are spaced further apart than the planned TTL, hit likelihood is low.
- Distribution shifts by tenant, geography, peak hours, and after campaigns or releases.

Measurement data should cover realistic business cycles—weekdays, weekends, data sync windows, and peak bursts. Do not decide based on a few minutes of abnormal load.

## 3. "Infrequently Changed" Must Account for All Data Dependencies

Counting `UPDATE` statements on the primary table is usually insufficient. A response can change whenever any dependent source changes.

For example, an API returning product information consists of:

```text
product_detail
  ├── product.name          (rarely changes)
  ├── category.display_name (changes occasionally)
  ├── price.current         (may change in batches/campaigns)
  └── inventory.available   (changes continuously)
```

Even if the `product` table is very stable, the **composite response** is not, because it depends on price and inventory. A better scoping approach is to consider caching description/name/category while reading price and inventory via mechanisms suited to their freshness requirements at point of use.

To evaluate candidate stability, document:

1. **Data origin:** DB tables, upstream services, third-party APIs, config files, computations, or aggregations.
2. **Mutation paths:** Admin actions, transactional events, sync jobs, batch imports, external updates.
3. **Blast radius:** Changes a single record, one tenant, all locales, or entire lists.
4. **Allowed lag:** Can it be stale for hours, or must it reflect within seconds? Some cases tolerate zero stale usage.
5. **Change observability:** Does the application have visibility into every write path and can it invalidate after a successful update?

"Only 3 updates per day" does not guarantee safety. Those three updates could be price-table changes that must take effect across the board within seconds; a long TTL alone would violate business rules.

## 4. Gathering Evidence in a Real System

Start from an endpoint or flow that is slow or generating high DB load. Combine multiple observability sources:

- **APM/tracing:** Which endpoints call the DB repeatedly; which queries contribute most to latency and frequency.
- **DB telemetry:** Query shapes, execution counts, query durations, repeated queries. In PostgreSQL, `pg_stat_statements` shows aggregated queries, but **does not tell you** how often the same key value is read.
- **Application logs/metrics:** Map requests to *data groups* and *logical keys* after normalizing parameters; record data mutation paths.
- **Business inventory:** Data owners explain staleness tolerance and the impact of incorrect outputs.

For example, suppose a system has an internal observation table `cache_access_events` with columns `event_at`, `group_name`, `key_token`, `action` (`READ`/`WRITE`), and `duration_ms`. In PostgreSQL, a screening report can be built as:

```sql
WITH activity AS (
    SELECT
        group_name,
        COUNT(*) FILTER (WHERE action = 'READ') AS reads,
        COUNT(*) FILTER (WHERE action = 'WRITE') AS writes,
        COUNT(DISTINCT key_token)
            FILTER (WHERE action = 'READ') AS distinct_read_keys,
        percentile_cont(0.95)
            WITHIN GROUP (ORDER BY duration_ms)
            FILTER (WHERE action = 'READ') AS p95_read_ms
    FROM cache_access_events
    WHERE event_at >= NOW() - INTERVAL '7 days'
    GROUP BY group_name
)
SELECT
    group_name,
    reads,
    writes,
    distinct_read_keys,
    ROUND(
        reads::numeric / GREATEST(distinct_read_keys, 1), 1
    ) AS reads_per_key,
    ROUND(p95_read_ms::numeric, 1) AS p95_read_ms
FROM activity
ORDER BY reads DESC;
```

This example uses a **hypothetical telemetry schema**, not a built-in PostgreSQL or Spring table. When building measurement:

- Use normalized key identifiers or appropriately protected one-way tokens (e.g., HMAC) to avoid storing keys containing raw PII.
- Avoid putting raw user IDs or millions of key values as *labels* in a metrics system; use sampled logs/traces or aggregation tables for high-cardinality analysis.
- Count writes across all update paths affecting the result, including batch updates and external systems; missing write telemetry makes a candidate look artificially stable.
- If sampling is enabled, record the sampling rate and do not interpret sampled counts as actual totals without scaling.

A report aggregated by `group_name` only surfaces candidates. You must analyze further **per key and over time**, because 1,000 writes concentrated on one key behave very differently in a cache than 1,000 writes spread across 1,000 keys.

## 5. Evaluating Candidates with a Numerical Example

Suppose over 24 hours an e-commerce system has the following **illustrative** figures (not measurements from a specific production system):

| Dataset | Reads/day | Writes/day | Distinct Read Keys | Avg Reads/Key | Required Freshness |
| --- | ---: | ---: | ---: | ---: | --- |
| Country names by locale | 80,000 | 2 | 250 | 320 | Can lag up to 24 hours |
| Shipping rules | 60,000 | 60 | 40 | 1,500 | Changes must apply within 5 seconds |
| Product inventory | 90,000 | 60,000 | 8,000 | 11.25 | Must be verified at order placement |
| Personalized feed | 70,000 | 2,000 | 65,000 | 1.08 | Up to 1 minute lag allowed |

**Country names by locale:** Few writes, many reads per key, relatively relaxed freshness. This is a strong candidate to trial caching. With 250 keys at an average payload of 1.5 KiB, payload alone takes roughly `250 × 1.5 = 375 KiB`. Actual memory must also include metadata, storage structures, replicas, JVM/Redis overhead, and deployment topology.

**Shipping rules:** Heavy read repetition gives high potential, but staleness is capped at 5 seconds. You must verify whether every update path can reliably emit invalidation events after a write transaction commits. A long TTL without invalidation will not meet this constraint.

**Product inventory:** High write rate and severe consequences of stale data. You might cache estimated counts for display if the business allows, but do not use it in place of authoritative inventory checks and consistent writes at order confirmation.

**Personalized feed:** High total reads, yet each key is read only ~1.08 times. If nearly every request generates a new key, caching the final output wastes memory for few hits. Check whether shared subcomponents such as recommendation catalogs, configurations, or metadata can be reused instead.

These numbers alone are not enough to choose a TTL or pick Caffeine vs. Redis: you still need origin latency, write paths, payload sizes, hot-key distributions, and sequential access patterns.

## 6. Freshness and Correctness Are Mandatory Conditions

Cache scope must be paired with a **freshness contract**: after the origin changes, how long and in which actions may the system keep returning old data?

Distinguish three cases:

| Case | Example | How to Approach |
| --- | --- | --- |
| Significant staleness acceptable | Country list for display | TTL can be an appropriate tool, depending on tolerance |
| Updates must appear very quickly | Active pricing/promotion policies | Requires reliable invalidation/versioning and propagation-lag testing |
| Cannot decide on stale data | Balance deduction, inventory/order commit | Perform consistent checks and writes at the authoritative source |

Clarify two concepts:

- **TTL** governs how long a cache entry lives under its usage policy. TTL does not replace a business commitment if the cache uses async refresh, stale fallback, or multiple cache tiers.
- **Invalidation** is the mechanism that stops an old value from being used after a change. Events published before DB commit, lost events, or missing related keys can all cause stale data.

To decide whether a group qualifies, write a concrete condition: "When an administrator successfully changes a shipping policy, new requests must see the new policy within at most 5 seconds across all instances." That condition is measurable and testable; "data changes rarely so it can be cached" is not.

## 7. Defining Data Boundaries and Cache Keys Before Scoring

Suppose endpoint `GET /catalog/categories?locale=vi-VN` serves multiple tenants. If categories differ by tenant, caching solely by `locale` will return wrong data.

A possible key scope is:

```text
catalog:categories:{tenantId}:{locale}
```

If results also depend on permission levels or publication status, those factors must be protected by proper cache partitioning and authorization checks. Adding a field to a key does not automatically guarantee access safety.

Beyond the *key*, identify the **invalidation unit**:

- Renaming a category can affect both the category detail and lists containing it.
- Editing a translation may affect one locale or multiple locales depending on how translations are managed.
- Changing a tenant-wide rule may require deleting or incrementing the version of all keys for that tenant.

The relationship between data scope and subsequent decisions can be illustrated as:

```mermaid
flowchart TD
    A["Identify dataset and result to cache"] --> B{"Is the same key read repeatedly enough?"}
    B -- "No" --> X["Find shared sub-data or optimize differently"]
    B -- "Yes" --> C{"Are values stable or can changes be handled?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Can freshness, permissions, and correctness be guaranteed?"}
    D -- "No" --> Y["Redesign scope or consistency mechanism"]
    D -- "Yes" --> E{"Is expected benefit sufficiently greater than cost?"}
    E -- "No" --> X
    E -- "Yes" --> F["Add to cache trial list"]
```

**Note:** This diagram is for screening candidates; the final verdict requires before/after metrics from a trial deployment. There is no universal "reads/key > N" threshold valid for all systems.

## 8. Estimating Benefits and Costs Before Implementation

After selecting preliminary candidates, estimate across three categories:

**Origin access benefit.** If a candidate receives `N` reads per day and achieves an actual hit rate `H`, avoided origin reads are roughly `N × H`, before accounting for refreshes, prefetches, concurrent requests, and cache layer topology. **Do not** derive hit rate from the read/write ratio; instead replay time-ordered access traces with the planned key and TTL, or run a trial measuring cache hits/misses.

**Storage cost.** Estimate `active key count × size per value`, then add overhead, metadata structures, replicas, and the number of instances keeping private caches. For instance, local Caffeine across four instances holds multiple copies of the same data; shared Redis has different cost and network-path profiles. Do not pick a technology solely from read frequency.

**Operational cost and risk.** Plan for warm-up, eviction, cross-instance update coordination, cache stampede if many requests miss a hot key simultaneously, behavior when Redis/DB fails, and observability for data staleness. These topics are covered more deeply in cache design and operations lessons; during scoping, they act as feasibility criteria.

A concise decision table should look like:

| Field | Example for Categories |
| --- | --- |
| Group and logical key | `categories:{tenantId}:{locale}` |
| Origin/dependencies | Category and translation tables |
| Read load | 120,000 reads/day; top 100 keys account for 80% |
| Change frequency | ~3 edit batches/day, including batch imports |
| Max staleness | 1 minute after admin saves successfully |
| Invalidation scope | Lists for the affected tenant/locale |
| Estimated capacity | Key count × payload + overhead/replicas |
| Risks | Returning wrong tenant categories, missed update events |
| Verification | Trace replay and load testing, cross-checked against DB |

Every figure should document its measurement source, time range, and assumptions. If freshness requirements or all write paths are unknown, mark the candidate **not ready** rather than arbitrarily assigning a TTL.

## 9. Practical Workflow: Building an Evidence-Backed Candidate List

Apply this workflow to a read-heavy service:

1. **Choose a meaningful scope:** Identify the endpoint, returned data, and origin sources; separate stable parts from fast-changing parts in mixed responses.
2. **Collect real access patterns:** Measure requests, keys, top-key distribution, p95 latency, and value sizes over a representative window.
3. **Inventory all write paths:** Direct mutations, jobs, batch updates, upstream systems, and dependent tables.
4. **Clarify the freshness contract:** Ask business owners how long stale data is tolerable and which actions require authoritative reads.
5. **Define keys and invalidation scope:** List tenant, locale, filters, permissions, and every field that alters output.
6. **Estimate benefit vs. cost:** Simulate cache hits from traces; estimate DB query reduction, memory, invalidation cost, and risks.
7. **Classify candidates:** *priority for trial*, *trial only with appropriate update mechanism*, or *not suitable yet*; document reasons.
8. **Measure post-trial:** Hits/misses, evictions, DB calls at equivalent load, p50/p95 latency, memory usage, and update propagation lag.

### Applied Example: Per-Tenant Categories

A category API is read thousands of times per minute. Trace analysis shows few active tenants, with many users in the same tenant/locale reading the same list. Admins edit categories only a few times per day.

This group shows strong signals for **reuse and stability**, but the conclusion holds only after confirming:

- Does the query differ based on permissions to view hidden categories?
- Do category updates via admin UI, import APIs, and batch jobs share the same change-notification mechanism?
- What is the allowed freshness after edits, and can it be measured from transaction commit?
- When a category is deleted or renamed, which list/detail keys are affected?

Once these questions are answered, the group can enter a trial using Spring Cache backed by Caffeine or Redis depending on cross-instance sharing and operational needs. Compare DB calls and p95 latency at equivalent load, and test that updated categories appear for the right tenant/locale within the committed deadline.

## 10. Common Identification Mistakes

- **"High reads means cache it":** Forgetting to check distinct key count and repeat access ratio.
- **"Few writes means safe data":** Ignoring that a single critical change must take effect immediately.
- **Counting writes only on the primary table:** Missing dependencies, out-of-band edits, or batch jobs.
- **Caching the entire mixed response:** Combining stable attributes with rapidly changing prices/stock.
- **Omitting tenant/locale/permission from keys:** Causing wrong-data bugs or information leaks.
- **Treating TTL as an absolute guarantee:** Ignoring refresh, stale fallback, invalidation, and multi-tier caches.
- **Looking only at hit rate:** Failing to verify total origin load, actual latency, memory, and data staleness.

## 11. Self-Check Exercise

Given three datasets with hypothetical details:

- **A — Payment method list:** 40,000 reads/day, 10 keys, changes once a week; displayed to users and allowed to be up to 30 minutes stale.
- **B — Live price quotes:** 75,000 reads/day, 300 keys; changes every few seconds, orders must use the current price.
- **C — Per-tenant/locale UI label config:** 20,000 reads/day, 150 keys; changes a few times a month, but once saved the new version must appear within 10 seconds.

For each group, note: (1) average reads/key, (2) freshness risk, (3) whether to trial caching, (4) required update mechanism or verification step.

**Reference Answers:**

- A has ~4,000 reads/key/day and a wide freshness window; typically a strong candidate after confirming key scope and data size.
- B has ~250 reads/key/day but changes rapidly; cached data may assist display in some designs, while order confirmation must verify the price at the authoritative source.
- C has ~133.3 reads/key/day and rare changes, but the 10-second propagation requirement demands proper invalidation or versioning. Only choose it if all update paths can be verified.

### Expected Outcome

By the end of the discovery step, the engineering team should have a **list of cache candidates with measured data, key boundaries, origins/dependencies, freshness requirements, planned update mechanisms, and verification criteria**. This serves as the input to design TTL, eviction, invalidation, stampede protection, and evidence-based selection of Caffeine, Redis, or Spring Cache.
