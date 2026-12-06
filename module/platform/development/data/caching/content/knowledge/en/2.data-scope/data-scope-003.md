# Evaluating Access Skew and Hot Data Sets

## Learning Objectives

After completing this lesson in the **Data Scope** chapter, you will be able to:

- Explain **access skew**, and distinguish the heavily read key set (**hot set**) from the entire accessible dataset.
- Collect and analyze access frequencies by **cache key**, time window, and user/business context group.
- Calculate the read concentration of **top-K keys** and estimate cache capacity and avoidable origin load.
- Recognize how a hot set shifts over time, and the effects of value size, data updates, TTL, and eviction.
- Make evidence-based decisions on what data to cache in systems using **Caffeine, Redis, or Spring Cache**, and design measurements to verify effectiveness.

## 1. The Problem: Not All Data Is Read Equally

A system may store millions of products, yet most views today concentrate on a handful of promotional items. Conversely, an order-lookup service might receive countless queries for different order IDs, each appearing only once.

Two systems with the same data volume can have **vastly different caching potential**:

- If many requests repeat the same key, keeping a copy of the result can substantially reduce calls to the database/origin API.
- If nearly every request uses a new key, data loaded into the cache may never be reused before it expires or gets evicted.
- If a few keys receive huge traffic in a short burst, caching offers big load-reduction gains while also exposing the system to **hot key** and **cache stampede** risks.

**Access skew** is the degree to which reads are unevenly distributed across keys. The greater the skew, the higher the share of reads accounted for by a small group of keys.

Visual examples:

| Read Distribution | Observation | Initial Implication |
| --- | --- | --- |
| Nearly uniform | 10,000 keys receive roughly equal reads | A small cache struggles to cover many requests; check short-term reuse |
| Heavily skewed | 100 keys receive most reads out of 10,000 keys | Likely has a small hot set, suited for trialing a capacity-bounded cache |
| Time-varying skew | Product A is popular in the morning, B in the evening | Must consider measurement windows and adaptive policies |
| Group-specific skew | Each tenant or region has its own popular keys | Must separate context properly in keys and during analysis |

Skew may approximate a **Zipf** distribution (frequency typically declines with rank), but that is only a reference model. **Do not assume an 80/20 rule or a fixed Zipf exponent** without actual measured data.

## 2. Distinguishing Full Dataset, Working Set, and Hot Set

Before sizing a cache, distinguish three sets of data:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Full dataset** | Every record that can potentially be looked up | 5 million products |
| **Working set** | Keys actually read within a given time window | 60,000 products viewed in one hour |
| **Hot set** | Subset of keys with standout read frequency or cost in that window | 500 products contributing 70% of views |

A hot set is a **concept dependent on the measurement window and selection criteria**, not a static property of the data. The "top 100 by reads in 5 minutes" can differ from the "top 100 over 30 days." A key with high total daily reads may actually have all of them concentrated in a single peak minute.

Also distinguish:

- **Hot key:** A single key receiving very high request volume, which can create a bottleneck or trigger a stampede upon expiration.
- **Hot set:** A group of heavily read keys; the size of this set is an input to cache capacity planning.
- **Reuse:** How many times a value is requested again while still present in the cache. A key "popular all month" may yield few hits if the TTL is only 10 seconds.
- **Freshness:** How closely the cached value reflects origin state. A key read constantly that also changes constantly can be hard to cache safely.

**Goal of data scope evaluation:** Select a dataset where repeat-read benefits are high, size is controllable, and correctness/freshness requirements are met.

## 3. Measuring "One Read" and "One Key" Accurately

### 3.1. Measure Before the Cache Boundary

To find true demand distribution, count **cache-eligible logical read requests** at the entry of the read path, before the application decides hit or miss. If you only count database queries or cache misses, well-cached keys appear less frequently and your analysis becomes skewed.

A minimal measurement event might contain:

| Field | Meaning |
| --- | --- |
| `timestamp` | Time the logical request was executed |
| `operation` | Operation type: product detail read, category read, config lookup, etc. |
| `logical_key` | Normalized identifier of the requested result |
| `scope` | Context affecting the result: tenant, locale, region, version, etc. when applicable |
| `result_type` | Success, not found, error; to filter the right access types |
| `size_bytes` | Serialized/represented size of the value to be cached |
| `origin_latency_ms` | Cost of reading the origin when needed, sampled on misses or pre-cache runs |
| `cache_hit` | Hit/miss after cache deployment, to measure actual effectiveness |

**Normalize keys according to the data that actually determines the result.** For example, `product:v2:tenant-42:SKU-8:vi` and `product:v2:tenant-42:SKU-8:en` must be separated if content differs by language. Never merge two users/tenants into the same cache value when access conditions or outputs differ.

Conversely, if a URL carries tracking parameters that do not affect the output, keeping them in the cache key creates distinct keys for identical data and lowers reuse.

When recording telemetry, **avoid storing raw personal IDs or secret tokens**. Record non-sensitive grouping fields, properly hashed identifiers, or aggregated data. Security and log-retention rules still apply to cache observability systems.

### 3.2. Choose Representative Time Windows

A single measurement easily misses traffic spikes and behavioral shifts. Compare multiple windows, such as:

- **1–5 minutes:** Identify sudden hot-key spikes and concentrated traffic bursts.
- **15–60 minutes:** Find the key set that repeats on timescales close to TTL and operational needs.
- **1–7 days or longer when needed:** Identify day/night cycles, workdays, and recurring events.

Each window should have **clear start/end boundaries**; split traffic by endpoint, tenant, region, or business segment when groups have different distributions or SLAs. Avoid taking a weekly average and concluding the cache can survive a 10-minute flash sale.

### 3.3. Common Measurement Biases

1. **Counting only misses:** Omits requests served by the cache, misranking hot keys.
2. **Counting HTTP requests instead of logical lookups:** One request may trigger multiple reads; conversely, another may perform no lookups.
3. **Merging keys with different semantics:** Mixing locales, tenants, permissions, or result versions produces deceptively high hit expectations that are unsafe.
4. **Using only average traffic:** Masks peak periods and hot-set shifts.
5. **Unrepresentative sampling:** Analyzing one instance, one large tenant, or an off-peak hour and extrapolating system-wide.
6. **Ignoring data mutations:** A key with huge read volume that updates every few seconds causes constant invalidations and misses.

At large scale, you do not need to log every individual lookup forever. You can aggregate per minute, use controlled sampling, or apply probabilistic data structures like **heavy hitters/Top-K**, **Count-Min Sketch**, and **HyperLogLog** to reduce overhead; keep in mind they have error bounds, especially for low-frequency keys.

## 4. Metrics Describing Access Skew

Suppose a window has `N` eligible reads across `U` distinct keys. Key `i` is requested `f_i` times; sort keys from most read to least read.

### 4.1. Frequency, Share, and Top-K Coverage

- **Key frequency:** `f_i` reads within the window.
- **Key share:** `p_i = f_i / N`.
- **Top-K request coverage:**

```text
Coverage(K) = (f_1 + f_2 + ... + f_K) / N
```

For example, `Coverage(100) = 0.70` means the 100 most popular keys contribute **70% of observed reads**. This is very useful for comparing required cache set size against the share of potentially reusable requests.

**Top-K coverage is not the cache hit ratio.** Even if a cache holds only the exact top-K keys, the first read still misses; TTL, invalidation, eviction, hot-set churn, and cache failures further reduce the actual hit ratio.

Useful points to compute include `Coverage(1)`, `Coverage(10)`, `Coverage(100)`, `Coverage(1,000)`, along with the **percentage of keys read exactly once**. Read-once keys put pressure on capacity while offering little value for repeat-read caching.

### 4.2. Origin Load and Cost-Weighted Benefit

Once a cache is deployed, track separately:

- **Request hit ratio:** `hits / (hits + misses)`.
- **Origin read rate:** Actual calls to the database/origin API per second; may drop less or more than expected depending on whether concurrent loads for the same key are coalesced.
- **p50/p95/p99 latency:** Does the cache improve latency at critical percentiles?
- **Capacity, eviction rate, expiration/invalidation counts:** Does the hot set fit in cache and stay resident long enough?
- **Origin cost avoided:** Eliminated lookups multiplied by their corresponding cost, accounting for cache overhead.

The most frequently requested key is not always the most valuable to cache. Hypothetical example: group A has 40,000 reads costing 5 ms at the origin each; group B has 15,000 reads, but each origin read takes 100 ms. If all reads could be avoided, estimated origin processing time saved is **200 seconds** for A versus **1,500 seconds** for B. Thus, alongside frequency, measure processing cost, update rate, and operation criticality.

## 5. Worked Example: A Small Set of Keys Drives Most Reads

Suppose over **one hour**, a product-read service records:

- **100,000** cache-eligible logical reads.
- **10,000** distinct keys.
- Each cached value takes an average of **4 KiB** of raw payload, excluding keys, index structures, metadata, and memory management overhead.

Results sorted by read frequency:

| Key Group | Key Count | Reads in One Hour | Read Share | Cumulative Coverage |
| --- | ---: | ---: | ---: | ---: |
| Top 1–20 | 20 | 45,000 | 45% | **45%** |
| Ranks 21–200 | 180 | 30,000 | 30% | **75%** |
| Remaining 9,800 keys | 9,800 | 25,000 | 25% | **100%** |
| **Total** | **10,000** | **100,000** | **100%** | |

What do these numbers tell us?

1. Just **0.2% of keys** (20/10,000) generate **45% of reads**.
2. **2% of keys** (200/10,000) generate **75% of reads**. This is a hot set worth trialing.
3. If you select only the 200 popular keys and can keep them cached, **75% is the read-demand coverage of that group**, not a guaranteed hit rate.
4. Raw payload size for 200 keys is `200 × 4 KiB = 800 KiB ≈ 0.78 MiB`; holding all 10,000 keys takes about `39.1 MiB`. Actual memory usage will be higher due to overhead, value size variance, and copies across nodes.

In another idealized scenario without prewarming, if each of the 200 hot keys is read at least once, loaded once, and never expires or gets evicted during the window, this group yields at most `75,000 - 200 = 74,800` hits. Out of 100,000 reads, total hit rate is **74.8%**. This is an **upper bound under very specific assumptions** in this example, before real cache mechanics are factored in.

If a trial measures a **60% hit ratio**, origin lookups drop by roughly `100,000 × 0.60 = 60,000` in that hour, assuming each hit replaces one origin call. Remaining origin lookups are around **40,000**, before counting background refreshes, retries, or secondary accesses.

Note: A top-K table **only measures frequency**. To know whether caching those 200 keys is viable, you still need to check whether the data changes too quickly, how long hot keys stay hot, and how much memory each entry actually consumes.

## 6. How Does a Hot Set Change Over Time?

A key trending due to a promotional campaign can drop in views very quickly. Using an entire month's statistics to choose today's hot set may keep previously popular keys that are no longer read.

Compare top-K lists across consecutive windows:

| Window | Observed Top Keys | What to Check |
| --- | --- | --- |
| 09:00–09:15 | Morning promotion products | Are these keys still read after 09:15? |
| 09:15–09:30 | Products promoted via push notification | Does the hot set shift with campaigns? |
| 09:30–09:45 | Everyday bestsellers | Has the cache evicted old keys and admitted the new set? |

One way to describe stability is comparing the **intersection** and **union** of two top-K lists:

```text
Jaccard(A, B) = |A ∩ B| / |A ∪ B|
```

If two top-20 lists share only **5 keys**, similarity is `5 / (20 + 20 - 5) ≈ 14.3%`. A low value indicates rapid top-20 turnover. However, this metric does not distinguish top-ranked from bottom-ranked keys in the list; when needed, also track individual key request volume and persistence duration.

**Recency and frequency** offer two perspectives:

- **Recency:** Is a recently accessed key likely to be accessed again soon?
- **Frequency:** Will a key frequently accessed over the observation period remain popular?

For bursty traffic that shifts rapidly, **LRU** (favoring recently accessed entries) can adapt usefully. For relatively stable hot sets, frequency-based policies like **LFU**, especially with historical decay, can retain repeatedly used keys. No single eviction algorithm is always best; validate with real workloads or access replay.

### 6.1. Heavy Reads Alongside Heavy Updates

Also measure **origin update frequency per key** and acceptable staleness. A news feed with 2,000 reads/minute that refreshes every 10 minutes can be a good candidate. An inventory count also getting 2,000 reads/minute while changing continuously may require exact invalidation or be unsuitable for serving from stale copies.

Therefore, the request-based hot set must be intersected with the **subset eligible for correctness, TTL, and freshness bounds**. Selecting purely on frequency can create a very fast cache that serves wrong data.

### 6.2. Do Not Let Large Tenants Mask Small Tenants

Suppose tenant A generates 90% of requests and tenant B generates 10%. System-wide top-K will mainly reflect tenant A. If each tenant has a separate cache quota, or tenant B's cache performance also matters, analyze **per-tenant coverage** alongside total load for resource allocation. The same applies to regions, locales, API operations, and permission groups.

## 7. Translating Observations into Cache Design Decisions

After measuring distributions and hot sets, proceed step by step:

### Step 1. Choose the Right Cache Unit

Identify what is stored: a single product, a filtered product list, configuration, or a computation result. A key must contain parameters **that affect the result**, including representation version, tenant, or locale where applicable.

For example, caching an entire list by `category=phone` may have a small key space; caching every combination of `category + search + sort + page + user` can explode the key space with little overlap. "Same endpoint" does not mean "same cache key."

### Step 2. Estimate Retention Needs in **Bytes**, Not Just Key Count

Use the actual value size distribution, inspecting mean and p95/p99. Include keys, metadata, allocator overhead, serialization, replication, and safety headroom for traffic fluctuations.

```text
Raw hot-set size ≈ sum of selected value sizes

Allocated capacity > raw size
                   + keys/metadata
                   + provider overhead
                   + operational headroom
```

A few multi-megabyte values can consume more budget than thousands of small keys. If the cache is too small for the working set, constant eviction reduces hit potential.

### Step 3. Match Reuse Against TTL and Update Policy

TTL should be derived from freshness requirements and update behavior, not directly from top-K rank. If a key is read 20 times/day but TTL is 5 seconds and reads are hours apart, the cache may yield almost zero hits. Conversely, a key read 20 times/second for 5 minutes has strong reuse even with a short TTL.

When data changes, consider **invalidation** or controlled refresh. When a hot key expires and many requests miss together, prevent **cache stampede** via request coalescing for the same key, early reload, or jittered expiration depending on the application.

### Step 4. Pick the Cache Layer Matching the Read Scope

| Situation | Option to Consider | Notes |
| --- | --- | --- |
| Single Java app, hot set fits per-instance memory | **Caffeine** local cache | Very fast, but each instance has separate stats and copies; analyze per-instance requests if routing is skewed |
| Multiple instances need to share the key set | **Redis** distributed cache | Avoids duplicating data across instances, but adds a network hop and infrastructure cost; watch hot-key load concentration |
| Spring app wanting to separate business logic from cache ops | **Spring Cache** with Caffeine or Redis | `@Cacheable` declares method caching; TTL, capacity, and eviction still depend on the provider |
| Local L1 plus shared L2 | **Caffeine + Redis** when truly beneficial | Must measure hits per tier and keep invalidation sufficiently consistent |

These options are **candidates to trial**, not conclusions drawn from top-K coverage alone. Cache architecture also depends on freshness, network cost, failure modes, and load characteristics.

### Step 5. Validate on a Representative Workload

You can replay an anonymized key stream or run a canary on a traffic slice, ensuring identical request counting and load conditions. Monitor **hit ratio**, origin read count, **p95/p99**, evictions, RAM usage, value sizes, refresh counts, and errors/stale data together. Analyze both cold start and warmed-up steady state.

In particular, looking only at hit ratio without measuring origin load and correctness can optimize for the wrong target.

## 8. Example Top-K Telemetry Query

Suppose the analytics system has an event table `logical_read_events`; each row is **one logical lookup before checking the cache** with a safely normalized `logical_key`. Example query using PostgreSQL-like syntax:

~~~sql
WITH frequency AS (
    SELECT
        logical_key,
        COUNT(*) AS read_count
    FROM logical_read_events
    WHERE event_time >= :from_time
      AND event_time <  :to_time
      AND operation = 'READ'
      AND cache_eligible = TRUE
    GROUP BY logical_key
),
ranked AS (
    SELECT
        logical_key,
        read_count,
        ROW_NUMBER() OVER (
            ORDER BY read_count DESC, logical_key
        ) AS key_rank,
        SUM(read_count) OVER (
            ORDER BY read_count DESC, logical_key
            ROWS UNBOUNDED PRECEDING
        ) AS cumulative_reads,
        SUM(read_count) OVER () AS total_reads
    FROM frequency
)
SELECT
    key_rank,
    logical_key,
    read_count,
    ROUND(
        100.0 * cumulative_reads / NULLIF(total_reads, 0),
        2
    ) AS cumulative_coverage_percent
FROM ranked
WHERE key_rank <= 100
ORDER BY key_rank;
~~~

The query returns rank, read count, and **cumulative coverage** of the top 100 keys. `:from_time` and `:to_time` are parameters supplied by the analytics application. Even before a cache exists, you can emit events at the logical read point, provided it does not alter business behavior.

Practical notes:

- Query events from an analytics system or appropriate aggregation tables; avoid running heavy queries on the transactional database during peak hours.
- Decide whether "not found" results count as cache-eligible based on whether **negative caching** is used; do not mix technical errors with valid data.
- Join value size statistics, update timestamps, cache hit/miss, and latency using the same privacy-safe logical identifier.
- Run the same query across multiple windows and traffic segments, then plot the **coverage vs. K** curve to see marginal returns of increasing capacity.

A useful chart puts **K = retained keys** on the horizontal axis and **Coverage(K)** on the vertical axis. If the curve climbs steeply over the first few dozen keys and then flattens out, a small cache can capture most of the opportunity. If it rises slowly and steadily, test more carefully before allocating large amounts of RAM.

## 9. Case Study Exercise

A store-configuration read service records **200,000 reads** in one hour across **8,000 distinct keys**. Breakdown:

| Group | Key Count | Reads |
| --- | ---: | ---: |
| Top 1–50 | 50 | 120,000 |
| Ranks 51–500 | 450 | 50,000 |
| Remaining 7,500 keys | 7,500 | 30,000 |

Each cached value has an average raw payload size of **3 KiB**; some configurations change once a day, while others change multiple times per minute.

**Questions:**

1. Calculate `Coverage(50)` and `Coverage(500)`. What makes these two percentages differ from the actual hit ratio?
2. Considering raw data only, roughly how much memory do 500 keys occupy? What costs are missing when sizing total RAM?
3. Why shouldn't you automatically cache all 500 keys if a subset of them updates continuously?
4. If the top-50 turns over almost completely every 5 minutes, what additional metrics should you inspect before choosing eviction and TTL?
5. If the service runs on four instances, give one reason to choose Caffeine and one reason to choose Redis; what needs to be measured to compare them?

**Reference Answers:**

- `Coverage(50) = 120,000 / 200,000 = 60%`; `Coverage(500) = 170,000 / 200,000 = 85%`. Actual hit rate depends on warm-up, TTL, invalidation, eviction, and traffic over time.
- `500 × 3 KiB = 1,500 KiB ≈ 1.46 MiB` of raw data; must add keys, metadata, overhead, and headroom.
- Data must be classified by **allowed staleness** and update frequency; exclude unsafe keys from caching or actively invalidate them.
- Check the overlap between top-50 sets across windows, inter-arrival time between reads of the same key, eviction rate, and hit rate over short windows.
- Caffeine offers very fast in-process access; Redis shares data across instances. Measure latency, hits, origin load, memory, and network impact, while confirming consistency requirements.

## Key Takeaway

**A large dataset does not mean the cache must be large.** What matters is which key subset attracts the bulk of requests, **how stable that subset is and how long it stays reusable**, its actual byte footprint, and whether cached values remain valid. Use top-K coverage to spot the opportunity; use timing, update, capacity, and origin-cost statistics to select candidates; then use real operational metrics to decide whether Caffeine, Redis, or Spring Cache delivers the desired benefit.
