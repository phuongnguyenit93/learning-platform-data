# Allocating Capacity Across Data Groups

> **Chapter:** Capacity and Eviction  
> **Module:** `DATA_CACHING`

## 1. The Problem: Not All Data Deserves Cache Space Equally

An e-commerce application uses the same Redis instance to cache three groups:

- **Product catalog:** read continuously, moderate entry size, frequently on the critical response path.
- **User display profiles:** read repeatedly within sessions, must isolate tenant and account; sensitive information requires dedicated policies.
- **Product recommendations:** large personalized results, massive key count; most keys may be read only once.

Suppose cache capacity is finite. If recommendations spawn millions of large keys, they can push hot product keys out of cache. Catalog hit ratio drops, the database takes extra queries, and API p95/p99 climbs even though total cache memory stays within limit. This is **capacity contention and cache pollution**.

The issue is not simply picking `LRU` vs. `LFU`. We need to decide **which groups deserve protection, which may use spare capacity, which should be capped or left uncached**, and whether those rules are measurable.

In **DATA_CACHING**, the objective is cutting latency and source load while controlling **correctness, freshness, and capacity**. Memory allocation across groups connects tightly to cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, Spring Cache, and operational metrics.

### Learning Objectives

After this lesson, you can:

1. Group cached data by access behavior, freshness requirements, criticality, and miss cost.
2. Estimate **working sets**, real entry sizes, and memory budgets with headroom.
3. Design **hard quotas**, **soft targets**, and **shared capacity** across groups.
4. Understand the limitations of Caffeine's `maximumWeight` and Redis's `maxmemory` when enforcing per-group quotas.
5. Monitor how reallocation affects hit rate, origin QPS, p95/p99, evictions, freshness, and cost.
6. Validate configurations using hot/cold workloads, bursts, multi-instance deployments, and fault injection.

## 2. Identifying "Data Groups" Properly

A **cache group** is a set of entries sharing similar operational traits and policies so they can share a budget. Do not group merely by shared key prefixes; two result types both starting with `product:` yet differing starkly in size and update rates may need separate budgets.

| Attribute | Questions to Gather | Impact on Allocation |
| --- | --- | --- |
| Access frequency | How many requests/sec, and are there hot keys? | High-read groups yield big gains from higher hit rates |
| Distinct key count | How many keys are re-accessed within a time window? | Determines the working set to retain |
| Entry size | Average, p95/p99 resident size, plus key and metadata? | One big entry displaces many small ones |
| Miss cost | How many source queries, latency, and resources per miss? | Expensive misses deserve stronger protection |
| Update rate | How often does it change, and how costly is invalidation? | Drives TTL, refresh, freshness, and write traffic |
| Business contract | Max tolerable staleness, read-your-writes required? | May require bypassing cache or custom rules |
| Isolation level | Tenant/user/permission separation needed? | Keys must scope accurately; per-tenant quotas may apply |
| Failure blast radius | If mass-evicted, which source overloads? | High-risk groups may need guaranteed minimum budgets |

### 2.1. Example Grouping by Business Priority

| Group | Characteristics | Suggested Policy |
| --- | --- | --- |
| `catalog:product:*` | High reads, high key reuse, moderate payloads | Protect hot working set; post-update invalidation |
| `profile:public:*` | Per-session/tenant reads; cache only allowed fields | Cap per group and tenant; never mix context |
| `recommendation:*` | High key cardinality, large payloads, many single reads | Selective admission, short TTL, cap weight and key count |
| `reference:immutable:*` | Immutable data by version/hash | Long or no TTL if capacity and retention are controlled |

These tables are guidelines. An access-permission API must never share a cache with public profile data if reading the wrong version causes security flaws. Identify the **authoritative source** and correctness contract before caching.

### 2.2. Avoid Overly Broad and Overly Tiny Groups

- **Overly broad** groups hide contention: recommendations can consume catalog's quota if pooled together.
- **Overly tiny** groups inflate metadata, metrics, configuration, and prevent sharing idle capacity.
- Split groups when differences in **size, hotness, miss cost, freshness, or priority** demand meaningfully different capacity policies.
- In multi-tenant systems, data-group allocation alone is insufficient: one large tenant can still consume the entire group budget. Also check **per-tenant fairness**.

## 3. Distinguishing Capacity Budgets from Real Memory Limits

Before assigning "Group A = 1 GiB," define what unit that number measures.

### 3.1. Memory Cost Layers

An entry takes more than JSON value bytes:

```text
Entry cost ≈ key + resident value + metadata + provider structures
Cache cost ≈ sum of entries + manager overhead + buffers/headroom
```

In Caffeine, values can be JVM object graphs; serialized length does not equal resident heap. In Redis, keys/values incur data structure costs, allocators, fragmentation, client buffers, replication/persistence, and elements not shown by a single `MEMORY USAGE key`.

**Three budgets to keep distinct:**

1. **Group entry budget:** target or limit on total weight/size of entries in that group.
2. **Cache provider budget:** limit at the Caffeine cache/JVM or Redis instance/shard level, plus management overhead.
3. **Machine / platform budget:** physical RAM, JVM heap, OS, network, CPU, replication, persistence, and headroom.

Never set total entry quotas equal to total host RAM. In Redis, `maxmemory` is also no guarantee that all process and OS memory stays within `maxmemory`; measure remaining headroom per deployment config.

### 3.2. Planning Equation

Let:

- `B_total`: memory allocated to the cache scope under analysis.
- `B_overhead`: provider overhead, key/metadata excluded from weights, buffers, and related components.
- `B_headroom`: slack for bursts, estimation error, and operational activities.
- `B_groups`: capacity available to allocate across entry groups.

```text
B_groups ≤ B_total − B_overhead − B_headroom

Sum of fixed per-group budgets + shared pool ≤ B_groups
```

This is a planning equation. When quotas use **app-computed weight units** rather than resident bytes, calibrate ratios via testing; never sum weights and treat them as exact RAM.

### 3.3. Headroom Is an Operational Requirement

Headroom must cover cold cache warm-up, key cardinality spikes, payload size changes, background cleaners, GC, rebalances, Redis replica backlogs, or migrations. No single headroom percentage fits every workload.

Keeping roughly **20–30% headroom** can serve as an initial baseline to evaluate, though real targets must rest on peak utilization charts and service requirements. For multi-purpose cache servers, budget Redis's non-keyspace memory as well.

## 4. Estimating Working Sets per Group

The **working set** is the keys accessed frequently enough within a TTL-relevant time window, not total database rows.

Examples:

- The database has 10 million products, yet over the past 10 minutes only 200,000 products were viewed.
- There are 2 million recommendation combinations, yet most are requested once.
- There are 300,000 readable profiles, yet at peak only 80,000 see repeated reads.

Keeping the entire database in cache is usually cost-prohibitive. Measure **distinct keys, frequency distributions, and resident sizes** over the planned TTL window.

### 4.1. Preliminary Capacity Calculation

For group `g`:

```text
Working-set bytes(g) ≈ ∑ residentBytes(entry i) for i in working set g

If sizes are relatively uniform:
Working-set bytes(g) ≈ hot key count(g) × average residentBytes(g)
```

If entry sizes are heavily skewed, do not rely solely on averages. Inspect p50/p95/p99, outlier counts, and maximum value limits.

**Crucially:** measure cardinality using real cache keys, including `tenant`, `locale`, filters, versions, and permission contexts when they alter values. Never strip tenant dimensions just to raise hit rate, as that risks cross-tenant data leaks.

### 4.2. Distinguish Reuse Rate from Key Creation Rate

Two groups both seeing 50,000 requests/sec can have completely different caching needs:

- Group A repeatedly reads 2,000 hot keys: a small cache achieves a high hit rate.
- Group B generates 49,000 new keys/sec rarely repeated: caching large entries yields almost no benefit regardless of memory.

Thus measure **reuse distance**, access frequency within TTL, and single-access ratio. For one-hit-heavy groups, an **admission** strategy (admitting only keys predicted to repeat) can matter more than raising quotas.

## 5. Example: Allocating a 2 GiB Entry Budget

Suppose after measuring provider overhead and reserving system headroom, an architect has **2 GiB target budget for entries and group-allocation reserve**. This is **not total host RAM** and does not mean Redis `maxmemory` equals 2 GiB.

Initial allocation plan:

| Allocation Item | Target Budget | Assumed Resident Size/Entry | Preliminary Max Entries by Space |
| --- | ---: | ---: | ---: |
| Product catalog | 1,024 MiB (50%) | 4 KiB | ~262,144 |
| Display profiles | 512 MiB (25%) | 2 KiB | ~262,144 |
| Recommendations | 256 MiB (12.5%) | 16 KiB | ~16,384 |
| Reserve / controlled lending | 256 MiB (12.5%) | N/A | N/A |
| **Total** | **2,048 MiB = 2 GiB** | | |

**Math:** `1,024 MiB / 4 KiB = 262,144` catalog entries. This figure assumes **hypothetical average sizing**; real systems have overhead and size variance, so never treat it as a guaranteed ceiling. These quotas are **proposed** targets—they do not enforce themselves inside Redis merely by using key prefixes.

### 5.1. Comparing Against Measured Working Sets

Suppose measurements show:

| Group | Working Set to Retain | Estimated Resident Space | Initial Conclusion |
| --- | ---: | ---: | --- |
| Products | 240,000 keys × 4 KiB | ~938 MiB | Near 1,024 MiB quota; monitor headroom |
| Display profiles | 200,000 keys × 2 KiB | ~391 MiB | Spare room under 512 MiB quota |
| Recommendations | 30,000 keys × 16 KiB | ~469 MiB | Exceeds 256 MiB quota; needs eviction or admission |

Do not automatically bump recommendations' quota to 469 MiB. If most keys are read only once, keeping 469 MiB may yield few hits. Instead:

1. Measure the share of recommendation keys getting a second read and identify genuine hot keys.
2. Cap per-entry size/weight so giant results cannot dominate the budget.
3. Test TTLs and admission favoring reusable keys.
4. Only then consider lending spare capacity from other groups, provided priority groups never violate SLOs.

### 5.2. Allocate by Marginal Efficiency, Not Request Share Alone

Operational goal is cutting source calls and latency within budget, not maximizing bytes occupied.

Suppose peak measurements for the three groups show:

| Group | Request RPS | Current Hit Ratio | Miss RPS (1 miss = 1 source read) |
| --- | ---: | ---: | ---: |
| Products | 1,200 | 95% | 60 |
| Profiles | 300 | 90% | 30 |
| Recommendations | 200 | 75% | 50 |
| **Total** | **1,700** | Cannot sum percentages directly | **140** |

```text
Origin QPS ≈ Σ requestRPS(g) × (1 − hitRatio(g)) × sourceCallsPerMiss(g)
```

Here each miss calls the source once; in practice add background refreshes, retries, fan-out, and uncached reads.

Operations tests **moving 128 MiB** from catalog to recommendations. Hypothetical load test result:

- Catalog hit ratio drops from 95% to 90% ⇒ misses rise from 60 to 120 RPS (**+60**).
- Recommendation hit ratio rises from 75% to 90% ⇒ misses fall from 50 to 20 RPS (**−30**).
- Profiles stay at 30 miss RPS.

```text
Origin QPS before = 60 + 30 + 50 = 140
Origin QPS after  = 120 + 30 + 20 = 170
```

In this test, reallocating **added 30 source queries/sec**, even though recommendations achieved higher hits. This is an illustrative example, **not a rule that 128 MiB always shifts hit ratios by those exact amounts**. Measure capacity-vs-hit-rate curves on live workloads.

If each catalog miss runs a slow 100 ms query while recommendation misses cost only 20 ms, swapping capacity hurts tail latency even more. Conversely, if recommendation misses trigger expensive downstream fan-out, the trade-off can flip. Track **per-group miss cost**, not just miss count.

## 6. Choosing Allocation Rules: Hard Quota, Soft Target, or Shared Pool?

### 6.1. Hard Quota

A **hard quota** imposes a strict ceiling per group under defined conditions. For example, recommendations may consume at most 256 MiB of **measured/estimated resident weight** in a dedicated cache.

Pros:

- Shields priority groups from key bursts in other groups.
- Clarifies ownership and budgeting.
- Fits strict **isolation** across data classes or tenants.

Cons:

- Quota sits idle when a group sees low traffic.
- Hot-key-heavy groups cannot borrow unused space without lending rules.
- A **weight-based** hard quota is not necessarily a hard byte cap on RAM or the full process.

### 6.2. Soft Target

A **soft target** is a desired budget that can expand temporarily under explicit conditions. For example, groups hold guaranteed minimums plus shared slack. If profiles use only 350 of 512 MiB, recommendations can temporarily utilize spare space while profiles remain healthy.

To prevent cache thrashing:

- Enforce **protected minimums** for high-priority groups.
- Cap **borrowing ceilings** and maximum borrow duration.
- Reclaim borrowed capacity gradually with **hysteresis** to avoid oscillating quotas on noisy metrics.
- Automate adjustments only with reliable hits/misses, origin QPS, memory, and freshness telemetry.

Soft targets require real enforcement mechanisms in the app or cache provider. Writing "Group A 50%, Group B 25%" in docs while running one shared Redis instance with one global eviction policy **does not enforce those limits**.

### 6.3. Fully Shared Capacity

A single shared eviction pool maximizes utilization of free RAM and works well when groups have similar priorities, miss costs, and correctness needs. However, one high-cardinality group can **starve** others.

Solutions need not hard-quota everything; combine **selective admission**, max entry size caps, per-tenant quotas, and policy tuning.

### 6.4. Recommended Starting Model

```mermaid
flowchart TD
    A[Real memory budget] --> B[Subtract overhead and headroom]
    B --> C[Usable entry budget]
    C --> D[Minimum quota for priority groups]
    C --> E[Ceiling for high-cardinality or cheap-miss groups]
    C --> F[Conditional shared capacity]
    D --> G[Monitor latency, hits, and origin QPS]
    E --> G
    F --> G
    G --> H{All SLOs met?}
    H -- Yes --> I[Maintain and review periodically]
    H -- No --> J[Adjust with testing and rollback]
```

## 7. How Do Eviction, Expiration, and Admission Interact with Budgets?

### 7.1. Eviction Is Not TTL

- **Expiration:** entry becomes invalid because its time limit elapsed.
- **Eviction:** entry is removed to free space per capacity bounds / replacement policy.
- **Invalidation:** entry is deleted or invalidated due to source updates or app commands.
- **Admission:** decision on whether a newly fetched value deserves cache space.

A key with a one-hour TTL can still be evicted in minute one if the cache fills. A key with no TTL can still be evicted if capacity policy permits. Hence, TTL **is not a mechanism for partitioning bytes across groups**.

### 7.2. Eviction Policies

| Policy / Approach | Fits When | Watch Out For |
| --- | --- | --- |
| LRU or approximate LRU | Recency predicts re-reads well | Sequential scans can flush hot keys if admission is weak |
| LFU or approximate LFU | Hot keys see steady repeated reads | Formerly popular entries can linger; needs decay |
| Caffeine W-TinyLFU + window/admission | Protecting working sets from rare keys | Still needs proper size/weight bounds; does not enforce per-group fairness alone |
| TTL + eviction | Both freshness and capacity limits matter | Measure expired vs. evicted keys separately |
| Skip caching large / one-hit results | Low reuse, high storage cost | Monitor origin load and latency impact |

Do not switch LRU to LFU solely because hit rate looks low. First audit cardinality, key normalization, working sets, payload sizes, TTLs, and cold-start traffic.

### 7.3. Large Entries Must Be Weighted

If every entry counts as 1, a 200 KiB recommendation competes equally with a 2 KiB product entry despite taking 100× the memory. When payloads vary widely, **weight-based capacity** tracks budgets far better than entry counts.

However, Caffeine's `weight` is app-computed; misestimating overhead, object graphs, or mutable values still pressures heap. Enforce per-value size caps and consider rejecting oversized payloads from admission.

## 8. Caffeine: Allocating via Separate Per-Group Caches

Caffeine manages caches **inside each JVM**. Creating separate caches for products, profiles, and recommendations gives each group its own capacity, TTL, and stats.

### 8.1. Example Bounding by Weight

The Java snippet below shows two independent caches. `ProductView`, `RecommendationView`, and `estimate...Weight` are application types/functions; weights are assumed calibrated to approximate entry footprints:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> productCache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, ProductView value) ->
        estimateProductWeight(key, value))
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

Cache<String, RecommendationView> recommendationCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, RecommendationView value) ->
        estimateRecommendationWeight(key, value))
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

In this example, 256 MiB and 64 MiB are **illustrative weight budgets**, not exact RAM measurements. `weigher` returns a non-negative `int` per entry; guard against overflow, keep units consistent, and never let mutable values grow silently after insertion. Weights are computed at entry creation/update, not continuously recalculated on in-place mutations.

**Important:** both bounds apply **per JVM hosting those caches**. If four instances keep the same working set, cluster-wide logical weight budgets reach `4 × (256 + 64) MiB = 1,280 MiB`, excluding JVM/GC overhead and other caches. Never treat combined JVM RAM as a shared pool capable of automatic cross-node borrowing.

### 8.2. When a Group Uses `maximumSize` Instead of `maximumWeight`

`maximumSize(10_000)` bounds entry count, not bytes. It fits relatively uniform entries; when sizes vary widely, measure footprint and consider weights.

Never set both `maximumSize` and `maximumWeight` on one Caffeine cache; choose one bounding mechanism. Add TTL separately for freshness.

### 8.3. Using Spring Cache Over Caffeine

`@Cacheable(cacheNames = "products")` and `@Cacheable(cacheNames = "recommendations")` separate cache names, yet **do not assign different quotas** if the `CacheManager` applies one default builder to all names. To enforce distinct bounds and TTLs, register separately configured caches per name in the `CacheManager`, or use dedicated `CacheManager` instances.

```java
@Cacheable(cacheNames = "products", key = "#id")
public ProductView loadProduct(String id) {
    return repository.readProduct(id);
}

@Cacheable(cacheNames = "recommendations", key = "#userKey")
public RecommendationView loadRecommendations(String userKey) {
    return recommendationService.compute(userKey);
}
```

These methods merely illustrate read paths; weight/size bounds **do not live on the annotation**. In standard proxy mode, self-invocation within the same bean bypasses `@Cacheable`, causing unexpected hit/miss and budget discrepancies.

## 9. Redis: Key Prefixes Are Not Hard Quotas

Redis normally enforces `maxmemory` and `maxmemory-policy` **at the Redis instance scope**, without independent per-prefix byte quotas for `products:*` vs. `recommendations:*` on the same instance. Prefix grouping helps organization and measurement, yet **does not stop recommendations from evicting catalog keys** under shared eviction.

### 9.1. Inspecting Instance-Level Policies

In authorized environments:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

- `maxmemory` is the limit Redis uses for configured memory bounds/eviction, not a per-prefix quota.
- `maxmemory-policy` governs eligible targets and eviction rules (e.g., `allkeys-lru`, `allkeys-lfu`, `volatile-lru`, or `noeviction`).
- `volatile-*` treats only keys with expiration as eviction candidates; non-TTL groups stay **outside the candidate set**.
- `noeviction` does not drop keys for space; at the limit, memory-growing commands may fail.

Never run `CONFIG SET` directly in production just to test allocations. Test eviction policy impacts across all groups on representative workloads.

### 9.2. Three Approaches to Managing Groups in Redis

| Approach | Isolation | Costs / Limits |
| --- | --- | --- |
| **Shared Redis instance + key prefixes + stats** | Low: shared eviction | Simple, yet lacks automatic per-prefix hard quotas |
| **Shared instance + app-side admission/quotas** | Medium if all writers comply | Must track atomic size counters and handle concurrent writers, timeouts, expirations; prone to drift |
| **Dedicated instance/cluster or cache service for critical groups** | High: independent limits and policies at infra scope | Costs resources, ops, connections, monitoring; must size each group |

**App-side quotas** rarely behave like true hard limits if built via naive `GET counter` then `SET`: concurrent writers overshoot together, while expirations, evictions, and changing sizes cause counter drift. Tighter enforcement needs atomic accounting and reconciliation, plus real memory monitoring. When strict resource isolation and blast-radius bounds matter, **separating cache infrastructure** is cleaner.

Redis Cluster distributes keys/shards via hash slots, yet **hash slots are not per-group data quotas**. One hot or large-entry group can still skew shard load; monitor memory and QPS per node.

### 9.3. TTLs and Per-Group Eviction Policies

Different TTLs across groups shorten retention for lower-priority data, yet create neither hard quotas nor immunity from miss bursts. A recommendation group with a 30-second TTL can still write keys faster than they expire and consume huge space momentarily.

If Redis uses `volatile-*`, non-TTL groups can consume most RAM and leave too few evictable candidates. Thus capacity design must account for **the fraction of keys with expirations**, not just current byte totals.

### 9.4. Redis Replication and Cluster-Wide Memory

Never treat primary-node payload bytes as total Redis memory. Replicas store dataset copies; replication/persistence and network buffers expand resource needs. If a group targets a 1 GiB quota on the primary, budget for replicas and system overhead per architecture. `used_memory` and RSS can diverge due to allocators/fragmentation; never assume RAM is freed solely from expired key counts.

## 10. Allocating Across Multi-Tier Caffeine L1 + Redis L2

```text
Request
  ↓
L1: Caffeine per JVM (groups with per-instance quotas)
  ↓ L1 miss
L2: Shared Redis (budget per node/instance)
  ↓ L2 miss
Data source
```

Evaluate both tiers separately:

- **L1:** keeps ultra-hot keys to avoid network round trips, though memory scales with JVM count. L1 TTL must account for cross-instance invalidation delays.
- **L2:** holds a broader working set shared across instances. Network bandwidth, connections, Redis memory, and eviction policies pose distinct limits.
- **Source:** remaining reads bypassing both tiers; measure directly at the database/source API rather than inferring from one tier's hit rate.

With 1,000 requests:

```text
L1 hits 70%             = 700 requests
L1 misses               = 300 requests → check L2
Among 300 L1 misses:
    L2 hits 80%         = 240 requests
    L2 misses 20%       =  60 requests → read source
Overall origin miss ratio = 60 / 1,000 = 6%
```

**80% L2 hits** here uses **L1 misses as the denominator**, not all 1,000 requests. Confusing denominators skews source-load and cache-budget forecasts.

Growing L1 too big increases application GC and p99 even as L2 load drops. Making L1 too small sends heavy hits to Redis and risks a network bottleneck. Monitor p99, heap/GC, L1/L2 hits, Redis throughput, and source QPS together when sizing.

## 11. Ensuring Fairness Across Tenants and Business Groups

Separating `products` and `recommendations` does not ensure fairness across tenants. A tenant generating 100× another's traffic can create most keys and evict smaller tenants' working sets.

Options:

1. **Per-tenant quotas:** cap weight/count per tenant inside a group, or split caches when strict isolation is required.
2. **Hotness-based admission:** skip admitting every single-use query from large tenants.
3. **Minimum capacity protection:** guarantee smaller tenants retain space for critical workloads.
4. **Tiered service contracts:** paid tiers or business lines may have explicit, measurable SLOs.
5. **Properly scoped keys/roles:** never strip `tenantId` or permission context from keys just to reduce cardinality.

**Security warning:** cache keys and quotas never replace authorization checks. Never let sensitive-data groups share one key merely because requests look similar.

## 12. Adjusting Budgets via Feedback Loops

### 12.1. Never Change Quotas From One Chart Alone

Suppose recommendation evictions spike. That might signal an undersized quota, or a 10× cardinality spike, payload bloat, or caching results never read again.

Before raising a quota, check:

- `distinctKeys` per group and one-hit ratio.
- Entry size distribution and total memory/weight.
- Miss ratio, eviction rate, and expiration rate **per group**.
- Origin QPS, per-miss cost, p95/p99, errors/timeouts.
- Stale-version rate and invalidation lag.
- Whether L1 and L2 share symptoms—is Redis out of memory or is the JVM struggling with GC?

### 12.2. Safe Quota Adjustment Workflow

1. **Establish baseline:** measure RPS, hits/misses, p95/p99, origin QPS, and memory under the same workload.
2. **Propose a small change:** e.g., shift 64 MiB from shared slack to recommendations while protecting catalog's floor.
3. **Test peaks and bursts:** include hot keys, new-key surges, cold starts, and concurrent writes.
4. **Watch cross-effects:** did misses drop for the expanded group without raising DB QPS for other groups?
5. **Verify freshness:** did TTL/admission adjustments push stale copies past bounds?
6. **Check against SLOs:** adopt only when combined goals pass; keep rollback ready.
7. **Document budget and alerts:** record owner, measurement date, assumptions, and thresholds.

Avoid chasing short-term noise with constant quota shifts. Use sufficiently long windows, hysteresis thresholds, and rate-of-change caps so groups do not oscillate against each other.

### 12.3. Essential Alerting Table

| Indicator | Risk Signal | Investigation Action |
| --- | --- | --- |
| Per-group memory/weight surging | Cardinality or payload growth | Inspect new keys, value sizes, admission, and retention |
| Group A evictions rising with Group A origin QPS | Group A's working set is being displaced | Check competing groups, quotas, policy, and access distribution |
| Good overall hit rate yet bad API p99 | Expensive misses in one group masked by high hits in another | Measure hits/misses and tail latency per endpoint/group |
| Redis `evicted_keys` rising | Memory shortage or ill-fitting eviction policy | Check `maxmemory`, `used_memory`, policy, and TTLs |
| Caffeine heap / GC pauses elevated | Local cache or object graphs too large | Inspect weights, live heap, JVM copy counts, and max values |
| Origin QPS spikes on cold cache | Insufficient prewarm, stampede, or shrunken quota | Single-flight, rate limits, staged rollouts, TTL jitter checks |
| High stale-version rate | TTL/invalidation failing contract | Check versions, event lag, and reload paths |

Maintain dashboards both **per group and system-wide**. Total Redis memory alone hides which group consumes space. Group-only charts can miss total memory/CPU pressure and replication cost.

## 13. Practice Lab: Three Groups, One Source Limit

**Context:** Product API (1,200 RPS), display profiles (300 RPS), recommendations (200 RPS); 2 GiB entry budget split 1,024 / 512 / 256 MiB plus 256 MiB reserve as above. The downstream DB/API allows at most **180 source reads/sec** across all three flows under test conditions.

### 13.1. Preparation

- Build workloads generating keys under distinct distributions: hot catalog, session-based profiles, and one-hit-heavy recommendations.
- Measure approximate entry sizes per group (for Caffeine, not just JSON bytes; for Redis, include server memory).
- Construct load tests distinguishing **warm**, **cold**, **peak**, and **burst**.
- Instrument per-group metrics: hits/misses, evictions, size/weight, loader duration, origin QPS, and stale reads.

### 13.2. Execution

1. Run direct-to-source baseline for latency and QPS.
2. Run a single shared eviction pool without group admission; measure whether recommendations pollute catalog.
3. Run separate Caffeine group caches with size/weight bounds; collect metrics per JVM.
4. If sharing Redis, **do not assume key prefixes act as quotas**: use admission/throttling loaders or isolated cache environments to test needed isolation.
5. Shift 64 or 128 MiB between groups per hypothesis; compare origin QPS and p99, not just hit ratio.
6. Trigger a 10× recommendation burst briefly, alongside concurrent requests to a newly evicted catalog hot key.
7. Shrink available memory in test; inspect evictions, loader concurrency, DB connection pools, and cache errors.
8. Repeat with Caffeine L1 + Redis L2 if production uses two tiers.

### 13.3. Acceptance Criteria

| Criterion | How to Verify |
| --- | --- |
| Stays within approved resource budget | Measure resident memory, heap/GC, Redis RSS, and per-group quotas/weights |
| Source load stays within 180 QPS under acceptance load | Measure at source, including refreshes/retries/fan-out |
| Critical APIs meet target p95/p99 | Measure end-to-end requests, separating hit/miss and cold/warm |
| Recommendations do not uncontrollably displace hot catalog | Observe catalog evictions and hit ratio during recommendation bursts |
| Freshness/consistency meet business rules | Compare `servedVersion` vs. `sourceVersion` after source updates |
| Failure states have safe fallbacks | Test cache timeouts, slow DB, rate limits, and connection pool protection |

If the budget cannot satisfy every criterion at once, document the **trade-off**: shrink payloads, adjust admission, scale cache capacity, skip caching low-value queries, revise SLOs with stakeholders, or optimize the source. Never silently stretch TTL past freshness bounds just for hit rate.

## 14. Common Mistakes

**Mistake 1: "Whichever group has the most requests gets the most RAM."** Account for key reuse, entry size, miss cost, correctness rules, and working set releasability.

**Mistake 2: "Different Redis prefixes create isolated quotas."** Prefixes do not isolate eviction. Standard Redis `maxmemory` and `maxmemory-policy` operate instance-wide.

**Mistake 3: "`maximumSize(10000)` means at most 10 MiB."** It limits entry count; to track bytes, measure and apply weights, recognizing weights remain estimates.

**Mistake 4: "Raising quota for a high-miss group always lowers total DB load."** It can push evictions onto another group; measure marginal benefits and total origin QPS.

**Mistake 5: "TTL suffices to protect memory and partition caches."** TTL is not a hard quota; vast numbers of keys can still appear within one TTL window.

**Mistake 6: "Multi-tier caches share one single memory budget."** Caffeine L1 multiplies per JVM; Redis L2 has its own budget, overhead, and replicas.

**Mistake 7: "A good overall hit rate means every endpoint is fast."** One low-traffic group with costly misses can dominate p99 and overload sources.

**Mistake 8: "High evictions mean just add memory."** Root causes could be cache pollution, oversized values, broken keys, ill-fitted TTL/admission, or traffic spikes.

**Mistake 9: "JSON bytes give exact entry memory."** Object graphs, metadata, allocators, GC, and replication add overhead that must be measured on the real provider.

**Mistake 10: "Lower cardinality by dropping tenant from cache keys."** That risks data leaks; never trade security for memory savings.

## 15. Self-Check Questions

**Question 1.** Two groups both run at 1,000 RPS. Group A re-reads 1,000 hot keys; Group B generates nearly 1,000 new keys/sec. Should they get equal quotas based purely on RPS?

*Hint:* No. Check working set and reuse rate; Group B may not warrant caching entirely.

**Question 2.** An application uses `products:` and `recommendations:` prefixes in Redis under `allkeys-lru`. What stops recommendations from evicting hot products?

*Hint:* Prefixes impose no hard quota; real admission/quotas, separate caches, or verified isolation mechanisms are needed.

**Question 3.** Product budget is 1,024 MiB with average resident entry size 4 KiB. Assuming zero extra overhead, what is the preliminary entry count?

*Hint:* `1,024 × 1,024 / 4 = 262,144` entries. This is not guaranteed if sizes vary.

**Question 4.** After shifting quotas, catalog misses rise by 60 RPS while recommendation misses drop by 30 RPS (1 source call per miss). How does total origin QPS change?

*Hint:* Rises by 30 QPS, even before factoring different per-miss costs.

**Question 5.** Why is Caffeine `maximumWeight` not an absolute RAM byte limit?

*Hint:* `weigher` computes estimates that omit full object graphs, GC, and JVM heap overhead. Limits apply per cache instance.

**Question 6.** If L1 hits 70% of all requests and L2 hits 80% **of L1 misses**, what percentage of requests hit the source in the simple model?

*Hint:* `(1 − 0.70) × (1 − 0.80) = 0.06`, i.e., 6%.

**Question 7.** Why can `volatile-lru` on a Redis holding many non-TTL keys cause write errors even while idle keys exist?

*Hint:* Keys without TTL are outside the `volatile-*` eviction candidate set.

**Question 8.** A large tenant fills most of the recommendation cache, starving small tenants. Which measures avoid cross-tenant data mixing risks?

*Hint:* Per-tenant quotas/admission, protected floors, or separate infrastructure; **never** drop tenant from the cache key.

## Remember

**Cache capacity allocation is a resource optimization problem constrained by latency, source load, freshness, and correctness.** Start from data groups, key reuse, working sets, entry sizes, and miss costs; subtract overhead and headroom before granting budgets; pick hard quotas, soft targets, or shared capacity per required isolation. Caffeine supports per-group caches with `maximumSize`/`maximumWeight` **per JVM**, whereas Redis `maxmemory`/eviction operates at the **instance level** without per-prefix quotas. Spring Cache is an abstraction requiring provider config per cache. Finally, validate via **per-group hits/misses, origin QPS, p95/p99, evictions, heap/Redis memory, and freshness**, tuning incrementally with rollback capability.
