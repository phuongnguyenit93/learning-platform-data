# Measuring Cache Effectiveness and the Cost of Unaccessed Data in Redis

## 1. Why Measure Both Benefits and Idle Data?

Redis lowers latency and database load, yet a fast `GET` reply does not prove a caching strategy works. A Redis cache with a 90% hit rate can still miss p99 latency SLOs if misses are unusually slow; a cache consuming several GiB of RAM may mostly hold keys that are never read again; or a high-hit-rate cache may merely store data the origin already computes cheaply.

In the **Cache Design** chapter, this lesson tackles two linked questions:

1. **What does the cache actually achieve?** How many origin reads, user wait milliseconds, database CPU/I/O, and peak-hour errors did it eliminate?
2. **What does the cache actually cost?** How much RAM holds live keys that are rarely or never accessed, how much useless data evicts hot keys, and what infrastructure cost results?

Unlike durable business records, cached entries can usually be rebuilt from PostgreSQL, HTTP services, or upstream computations. Therefore, **keeping an entry that never gets reused creates zero value on its own**. Still, never blindly delete every infrequently read key: a rare key that is very expensive to rebuild or critical for emergency fallback may earn its keep.

After this lesson, you will be able to build a Redis cache metrics suite, estimate real value, detect *cold keys* using sound telemetry, quantify wasted memory and retention time, and make data-driven decisions on TTLs, prewarming, eviction, and memory budgets. Examples target Java services using Redis String/Hash/Set/Sorted Set as caches; Redis Streams is distinguished separately because workflows and durability needs differ from ordinary caches.

## 2. Distinguishing Four Dimensions of Effectiveness

Proper evaluation requires multiple lenses because each metric captures only one slice:

| Dimension | Question | Typical Metrics |
|---|---|---|
| Lookup efficiency | How many lookups find an entry? | Lookup hit ratio, miss ratio, bypass/error |
| Service efficiency | Are users and apps actually faster? | End-to-end p50/p95/p99, timeout/error rate |
| Offload efficiency | How much origin work was saved? | Origin QPS, CPU, I/O, network, avoided queries |
| Memory / cost efficiency | How much RAM produces real value? | Hot bytes, cold bytes, byte-hours, evictions, cost per useful hit |

For instance, Cache A hits 98% of the time, saving 1 ms per hit using 20 GiB RAM. Cache B hits 80% of the time, avoiding 100 ms queries using 2 GiB RAM. You cannot declare Cache A superior from hit ratio alone.

An entry resident in Redis that receives zero reads during an observation window is a **cold entry for that window**. Cold over 24 hours does not necessarily mean cold over 30 days; a monthly key used for month-end reporting can still deliver value despite quiet weekdays. Align observation windows with business cycles.

### Technical Cache Hits vs. "Useful Hits"

A Redis lookup returning a value can still be wrong or low-value:

- Stale value accepted erroneously by the app.
- Key missing tenant, permission, or schema-version dimensions, returning wrong data.
- Deserialization failure forcing the app to re-query the origin anyway.
- Key present, yet the app must still query the full database row to authorize or commit a transaction.

Separate **technical hits** from **useful hits**: a useful hit returns valid, freshness-compliant data and genuinely avoids designed origin work. Measure both; never equate every `keyspace_hits` increment with a saved DB query.

## 3. Setting Measurement Boundaries and Windows

Before collecting metrics, define a stable **unit of measurement**:

- **Business flow:** e.g., `GET /products/{id}` and `GET /rankings?region=...`.
- **Cache family:** e.g., `product_detail`, `homepage_summary`, `regional_ranking`; never put PII-bearing key names in metric labels.
- **Lookup:** one Redis check for one key; one request may perform multiple lookups.
- **Serving path:** `HIT`, `MISS`, `BYPASS`, `CACHE_ERROR`, and `STALE_SERVED` where applicable.
- **Windows:** 5 minutes for spike alerts, 1 hour for operations, 7 or 28 days for retention/capacity reviews.
- **Traffic regimes:** steady state, peak hours, campaigns, batch jobs, and cold starts.

One endpoint might respond in 20 ms on a hit, 180 ms on a miss, and 800 ms during origin saturation. Reporting only "average Redis latency 2 ms" hides all of that.

Illustrative SLI/SLO table (**numbers for illustration only**):

| SLI | Hypothetical Target | Measurement Point |
|---|---|---|
| Endpoint latency p99 | ≤ 150 ms over 7-day window | API gateway / app tracing |
| 5xx + timeout error rate | ≤ 0.2% | Request metrics |
| `product_detail` lookup hit ratio | ≥ 90% in steady state | Java instrumentation |
| DB reads for same flow | ≥ 70% drop vs. load-normalized baseline | Database + application |
| Freshness violations | 0 for strict-freshness datasets | Business checks / telemetry |
| 7-day cold memory | ≤ team-agreed budget | Access + memory analysis |
| Origin load during cache outage | Within origin capacity limits | Fallback load test |

A service SLO can pass despite a low lookup hit ratio when the origin is already fast; a high hit-ratio target must never replace user-experience SLOs.

## 4. Computing Hit Ratio Correctly

For an application-instrumented cache family:

```text
lookup_hit_ratio = hits / (hits + misses)
lookup_miss_ratio = misses / (hits + misses)
```

Here `hits` and `misses` count valid Redis lookup outcomes; track `BYPASS` and `CACHE_ERROR` separately rather than hiding them from reliability reports. If measuring hits across **all lookup opportunities**, define `hits / (hits + misses + bypasses + errors)` explicitly under a distinct name so it is never compared apples-to-oranges against `lookup_hit_ratio`.

Example 10-minute totals:

| Lookup Outcome | Count |
|---|---:|
| HIT | 850,000 |
| MISS | 100,000 |
| Intentional BYPASS | 30,000 |
| CACHE_ERROR | 20,000 |

Then `lookup_hit_ratio = 850,000 / (850,000 + 100,000) ≈ 89.47%`. Including bypasses and errors yields `effective_hit_share = 850,000 / 1,000,000 = 85%`. That 4.47-point gap highlights why bypasses and errors matter.

### Lookup Hit Ratio vs. Request-Level Hit Ratio

An API request checking three keys might hit two and miss one. Lookup hit ratio is `2/3`, yet the request still hits the origin for the third key. When SLAs are per-request, also track:

```text
full_hit_request_ratio =
  requests_without_any_required_cache_miss /
  eligible_requests
```

With multi-key `MGET`, pipelines, or multi-tier caches (local cache + Redis + DB), state explicitly **which tier** each lookup and miss belongs to. Never merge hit ratios across tiers into one denominator.

### Redis Server-Side Counters

Redis exposes cumulative counters via `INFO stats`:

```bash
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli INFO commandstats
```

In `INFO stats`, watch `keyspace_hits`, `keyspace_misses`, `expired_keys`, and `evicted_keys`. `INFO keyspace` lists per-`dbN` key counts and expiry summaries. `INFO commandstats` reports call counts and execution times per command.

Sampling counters at timestamps A and B, compute interval **deltas**:

```text
delta_hits = hits_B - hits_A
delta_misses = misses_B - misses_A

redis_server_hit_ratio =
  delta_hits / (delta_hits + delta_misses)
```

Compute only across matching scopes without counter resets; discard or adjust intervals showing negative deltas after restarts or `CONFIG RESETSTAT`. Because server-wide counters blend multiple apps, logical DBs, and key families, they **cannot reveal a single endpoint's effectiveness**, nor prove all hits prevented DB queries.

In Redis Cluster, scrape each node and sum interval **delta counts** before dividing. Never average per-node hit ratios across unevenly loaded shards.

## 5. Measuring Impact on Latency and Origin Load

### 5.1. Measure End-to-End Distributions

A request spans auth, Java logic, Redis I/O, deserialization, DB on miss, serialization, and network. Endpoint latency breaks down as:

```text
L_request =
    L_auth + L_app + L_cache_lookup
  + L_origin_when_miss + L_serialize
  + L_network + L_queueing
```

This adds components inside **one request**; never sum individual stage p99s to predict overall p99. Use end-to-end latency histograms or distributions split by HIT/MISS/ERROR.

Hypothetical example: hit path takes 25 ms, miss path takes 225 ms, hit ratio is 97%.

```text
Mean latency (two-path model) =
    0.97 × 25 + 0.03 × 225
  = 31 ms
```

Even with a 31 ms mean, 3% of requests taking 225 ms breaks a `p99 ≤ 150 ms` SLO in this two-point model. Real p99 depends on the empirical distribution and cannot be derived from two averages and a hit ratio.

### 5.2. Remaining Origin Load

When each request performs one lookup and each miss triggers one origin read:

```text
expected_origin_reads_per_second
  ≈ request_rate × (1 - hit_ratio)
```

At 5,000 requests/s and 92% hit rate, roughly 400 origin reads/s remain—ignoring refreshes, retries, multi-reads, single-flight, or multi-tier caches.

To measure **net savings**, compare equivalent workloads or traffic cohorts:

```text
origin_reads_avoided =
    origin_reads_without_cache_at_comparable_load
  - origin_reads_with_cache_at_comparable_load
```

When traffic varies, normalize as `origin_reads / 1,000 eligible_requests`. Never attribute seasonal traffic drops or unrelated query tuning to Redis alone.

Look beyond QPS: one heavy SQL join can burn 100× the CPU of a primary-key lookup. Track DB CPU, buffer-pool misses, I/O, connection pool saturation, latency, and errors too.

### 5.3. Cost-Weighted Effectiveness

Hit ratios treat all keys equally, yet hits vary wildly in saved work. Build an internal weighted metric:

```text
weighted_avoided_origin_work =
  sum over useful hits (estimated_origin_cost_for_that_key_family)
```

For example, 100,000 hits on Group A saving 2 ms each total ~200,000 ms of **notional origin work**; 10,000 hits on Group B saving 80 ms each total ~800,000 ms. This is **not** cumulative end-user time saved (requests run concurrently under varying load); use it solely to rank which datasets justify RAM.

To prove actual user and system gains, run controlled cache-on vs. cache-off comparisons under matching traffic and origin conditions.

## 6. What Does "Unaccessed Data" Mean?

Define an **observation window W** and the set of keys **resident at snapshot time**. Common segments:

| Segment | Definition over W | Interpretation |
|---|---|---|
| Hot | Many useful reads in W | Usually high value; check miss cost too |
| Warm | Some reads in W | Value depends on rebuild cost and footprint |
| Cold | Zero observed reads in W | Investigate why it exists |
| Newly created | Created too recently to span W | Do not prematurely declare useless |
| Protected / rare | Rarely read yet must stay ready or costs heavily to rebuild | May deserve retention despite being cold |
| Expired / evicted | No longer resident | Excluded from current resident memory |

**Cold does not mean TTL-expired.** Keys can stay alive consuming RAM with zero readers; conversely, hot keys can be evicted early under memory pressure. Redis provides no built-in exact per-key access history command.

Break analysis down by **cache family and key age**, not raw key counts alone. A handful of 4 MiB entries wastes far more memory than 100,000 tiny entries.

### 6.1. Cold Ratio by Key Count and Bytes

Let `K` be resident keys at evaluation time, `C_W` be keys with **zero observed useful reads in W**, and `m(k)` be estimated memory bytes of key `k`:

```text
cold_key_ratio(W) =
    count(C_W) / count(K)

cold_byte_ratio(W) =
    sum(m(k) for k in C_W) /
    sum(m(k) for k in K)
```

These two ratios can diverge sharply. Document access tracking and memory estimation methods, as summed `MEMORY USAGE` samples will not match instance `used_memory` identically.

Snapshot example:

| Segment | Key Count | Measured Key Memory | Reads in 7 Days |
|---|---:|---:|---:|
| Hot | 8,000 | 35 MiB | Many |
| Warm | 12,000 | 40 MiB | Some |
| Cold | 80,000 | 165 MiB | None observed |
| **Total** | **100,000** | **240 MiB** | |

Here `cold_key_ratio = 80%` and `cold_byte_ratio = 165/240 = 68.75%`. If cold entries came mostly from unused prewarming, curbing prewarming frees significant capacity—after confirming none support campaigns or monthly cycles longer than 7 days.

### 6.2. Measuring in "Bytes × Time"

A point-in-time snapshot captures instantaneous size. Retention cost over hours should be expressed in **byte-hours / GiB-hours**:

```text
cold_byte_hours(W) =
  integral over W of cold_resident_bytes(t) dt

cold_GiB_hours =
  cold_byte_hours / (1024^3)
```

Holding 165 MiB cold steady for 24 hours:

```text
165 MiB / 1024 × 24 h ≈ 3.87 GiB-hours
```

At an illustrative unit rate of \$0.04/GiB-hour, linear memory cost is ~\$0.155/day **before replicas, overhead, and other infrastructure charges**. Use this for internal comparisons: real Redis instances are billed by node tier/plan, so trimming 165 MiB only cuts bills if it enables downsizing tiers or avoiding scale-out. Distinguish **reclaimable RAM** from **realized dollar savings**.

Secondary benefits are often larger: fewer hot-key evictions, less prewarm network bandwidth, lower serialization CPU, faster startup warm-ups, and greater spike headroom.

## 7. Gathering Cold-Key Evidence with Redis

### 7.1. What Redis Exposes

Helpful inspection commands:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli MEMORY STATS

# Inspect metadata for a single representative key (on sandbox/authorized clusters):
redis-cli TYPE 'cache:catalog:v2:item:123'
redis-cli TTL 'cache:catalog:v2:item:123'
redis-cli MEMORY USAGE 'cache:catalog:v2:item:123'
```

Key fields in `INFO memory`:

- `used_memory`: bytes allocated by Redis for data and tracked overhead.
- `used_memory_dataset` and `used_memory_overhead` (when provided): Redis's estimated breakdown.
- `used_memory_rss`: OS-reported resident RAM, which can diverge from `used_memory`.
- `maxmemory`: configured Redis eviction cap, not necessarily host RAM.
- `mem_fragmentation_ratio` and allocator stats (if available): reveal memory pressure; **never equate RSS gaps with cold keys**.

`MEMORY USAGE key` estimates bytes used by a key, value, and overhead. For nested structures it samples elements; `MEMORY USAGE key SAMPLES 0` scans all elements and can be expensive. In production, limit volume and prefer staging or sampled keys.

### 7.2. LRU Idle Time and LFU Frequency Are Approximations

Under LRU or non-LFU policies, Redis exposes:

```bash
redis-cli OBJECT IDLETIME 'cache:catalog:v2:item:123'
```

`OBJECT IDLETIME` gives approximate seconds since last access, **not** an exact per-key access log. Behavior depends on Redis metadata encoding and eviction settings; never declare a key "never read" from one sample alone—it may have been recently rewritten or existed for less than window W.

When using **LFU** policies (`allkeys-lfu` or `volatile-lfu`), Redis exposes:

```bash
redis-cli OBJECT FREQ 'cache:catalog:v2:item:123'
```

`OBJECT FREQ` is an **approximated, decaying logarithmic frequency counter**, not an exact 7-day read count. `OBJECT IDLETIME` behaves differently under LFU metadata, and `OBJECT FREQ` is unavailable without an LFU policy enabled.

You can scan hot keys with `redis-cli --hotkeys` under LFU policies, or large structures with `redis-cli --bigkeys`. Both scan the keyspace with real CPU cost; schedule carefully on production and never treat them as proof a key sat untouched all month.

### 7.3. SCAN + MEMORY USAGE Is Sampling, Not Free Inventory

To profile a key family, a diagnostic script can step through `SCAN` and sample `MEMORY USAGE`. Run **only in test environments or approved maintenance windows** on non-sensitive keys:

```bash
redis-cli --scan --pattern 'cache:catalog:v2:*' |
  head -n 20
```

Caveats:

1. `SCAN` runs incrementally and may return duplicates; concurrent writes alter results. `COUNT` is a work hint, not a strict per-call limit.
2. `KEYS cache:*` blocks Redis on large keyspaces; never run it for production inventories.
3. Each `MEMORY USAGE` adds round trips and CPU; sample, rate-limit, and filter by key family.
4. In Redis Cluster, scan **all primary shards**; one node does not represent the cluster.
5. Per-key sizes exclude global Redis overhead, and idle/frequency approximations never replace accurate access logs.

**The best evidence for "unaccessed during W" lives in application telemetry or anonymized aggregate access logs**, recording creation time, last useful hit, reuse count, and business family. Never emit raw user IDs, tokens, or sensitive key names into high-cardinality metric labels.

## 8. Designing Telemetry to Quantify Waste

### 8.1. Level 1: Per-Family Instrumentation

In the Java service, increment low-cardinality counters on every cache lookup:

```text
cache_lookup_total{family="product_detail", outcome="HIT"}
cache_lookup_total{family="product_detail", outcome="MISS"}
cache_lookup_total{family="product_detail", outcome="ERROR"}

cache_write_total{family="product_detail"}
cache_invalidation_total{family="product_detail", reason="source_update"}
cache_entry_bytes{family="product_detail"}                 # histogram
api_request_duration_seconds{route="/products/{id}", cache="HIT"} # histogram
```

These metric names are design examples, not Redis built-ins; configure Prometheus/Micrometer or your observability stack accordingly. Labels like `family`, `route`, and `outcome` stay bounded. **Never attach `key`, `email`, `user_id`, or `product_id` as metric labels.**

With Micrometer in Java, record lookup telemetry cleanly:

```java
// Simplified recording example assuming MeterRegistry injection.
void recordLookup(MeterRegistry registry,
                  String family,
                  String outcome,
                  long durationNanos) {
    registry.counter("cache.lookup.total",
                     "family", family,
                     "outcome", outcome).increment();

    Timer.builder("cache.lookup.duration")
         .tag("family", family)
         .tag("outcome", outcome)
         .publishPercentileHistogram()
         .register(registry)
         .record(durationNanos, TimeUnit.NANOSECONDS);
}
```

Measure end-to-end endpoint latency separately in a filter/interceptor covering hits, misses, bypasses, and errors. `cache.lookup.duration` captures only the cache lookup, excluding DB fallback time. On Redis failures, increment `ERROR` and trace the fallback origin call.

### 8.2. Level 2: Sampled Entry Lifecycle Tracking

Quantifying cold keys requires knowing **how long entries live and whether they receive useful reads**. Use *sampling* or async event logs:

| Field | Purpose |
|---|---|
| `family` | Grouping without per-ID metric labels |
| `entry_sample_id` | Hashed/pseudonymized identifier for offline analysis where allowed |
| `created_at` / `last_refresh_at` | Tracks entry age and refreshes |
| `last_useful_hit_at` | Classifies entry as cold relative to W |
| `useful_hit_count` | Identifies value-generating entries |
| `size_bytes_estimate` | Computes cold byte footprint |
| `ttl_at_write` | Checks whether TTLs are overly long |
| `invalidation_reason` | Separates source updates, TTL expiry, and eviction |

Never create a companion Redis key tracking access history for **every** cached key: that can double RAM and command volume, defeating the cache. Sample 1% (or an appropriate rate), weight aggregates properly, and note sampling error. If entry sizes are heavily skewed, stratify sampling by size/family instead of extrapolating from tiny unrepresentative samples.

**Inference warning:** zero recorded hits could mean dropped telemetry, another uninstrumented service accessing Redis, or a key written minutes ago. "Unaccessed" holds only when telemetry covers all relevant clients over the full window W.

## 9. Modeling Net Cache Benefit Transparently

Express a cache family's net value as an explicit quantitative model:

```text
Net benefit ≈
    source_work_saved
  + end_user_latency_value
  - Redis_infrastructure_cost
  - cache_population_and_refresh_cost
  - extra_operational_cost
  - incorrect_or_stale_data_risk_cost
```

Avoid forcing everything into dollar figures without hard data. Keep resource results (ms/CPU, QPS, GiB-hours) separate from business valuations, and document assumptions clearly.

### 9.1. Memory Efficiency per Useful Hit

Compare key families via:

```text
useful_hits_per_GiB_hour =
    number_of_useful_hits_in_window /
    occupied_GiB_hours_in_window
```

Use **measured occupied GiB-hours** in the denominator, not `maxmemory × hours` if memory is underutilized. This is not the sole yardstick: a low-hit family where each hit prevents an expensive query also needs **avoided origin CPU per GiB-hour** or **avoided source cost per GiB-hour**.

Example comparison:

| Family | Useful Hits/Day | Occupied GiB-Hours/Day | Useful Hits/GiB-Hour |
|---|---:|---:|---:|
| A: public catalog | 900,000 | 6 | 150,000 |
| B: complex reports | 40,000 | 2 | 20,000 |
| C: low-repeat search results | 10,000 | 20 | 500 |

C looks worst at 500. Before dropping it, check C's origin query latency/CPU and how critical keeping B is. When misses on C are extremely expensive, raw hit counts alone undervalue it.

### 9.2. The Cost of "Storing What Nobody Reads"

Suppose a family holds 100,000 keys totaling 240 MiB via `MEMORY USAGE`; over 7 days, 80,000 keys had zero useful hits and occupy 165 MiB.

Keeping those 165 MiB resident for 30 days consumes:

```text
monthly_cold_GiB_hours
    = (165 MiB / 1024) × (30 × 24 h)
    ≈ 116.0 GiB-hours
```

With one replica holding the same dataset, cold footprint multiplies across **replicated data capacity** alongside per-node overhead. Good candidate selection therefore lowers primary RAM, replica cost, HA overhead, and scaling pressure.

Still, **never convert 116 GiB-hours straight into guaranteed bill savings** when cloud providers charge by instance tier. Real savings require proving lower memory lets you drop an instance tier, cut replica size, or defer scale-out while keeping SLOs and safety headroom.

### 9.3. Opportunity Cost Note

Cold keys can push hot keys out of cache, driving up misses. Comparing two configurations under a 512 MiB cap:

- Option A prewarms 400 MiB, mostly unread; incoming hot keys compete for space, raising `evicted_keys` and hurting p99.
- Option B prewarms only 100 MiB of proven hot items, leaving room for live hot traffic and lowering miss and eviction pressure.

Treat this as a **hypothesis to test**, because eviction policy, TTL, key distribution, and workload shape determine outcomes. Never see rising `evicted_keys` and declare "all evictions are bad": in a deliberately bounded cache, healthy eviction is part of the design.

## 10. Reading Memory, TTL, and Eviction Signals Together

| Signal Group | Command / Source | Proper Interpretation |
|---|---|---|
| Allocated memory | `INFO memory`, `MEMORY STATS` | RAM usage and overhead trends |
| Capacity limits | `maxmemory`, `maxmemory-policy` | Headroom and eviction behavior |
| Key count & TTL | `INFO keyspace`, `TTL`, `PTTL` | Fraction of expiring keys and lifetimes |
| Evictions | `evicted_keys` delta | Memory pressure and policy efficiency |
| Expirations | `expired_keys` delta | Keys expired via TTL, not "useless keys" |
| Hits / misses | `keyspace_hits`, `keyspace_misses` delta | Overall Redis-level efficiency |
| Origin resources | DB QPS, CPU, pool, I/O | Real offload achieved |
| Tail latency | API p95/p99 histograms | User-facing impact |

### Common Misreadings

- Rising `expired_keys` may simply show TTL working properly. A key expiring **after serving thousands of hits** delivered great value.
- Rising `evicted_keys` means Redis is reclaiming memory per policy; treat it as an issue only when miss costs, latency, or availability breach budgets.
- `DBSIZE` counts keys in the selected logical DB only; it excludes memory bytes and other Cluster shards.
- High `used_memory_rss / used_memory` points to fragmentation, overhead, or OS allocator behavior, not necessarily cold data.
- `maxmemory=0` disables Redis's configured eviction ceiling; it does not mean host RAM is infinite.
- `TTL=-1` means persistent key without expiration; `TTL=-2` means missing key. Non-expiring keys are not automatically useless, though unbounded growth must be governed deliberately.

### What LRU and LFU Solve—and Don't Solve

`allkeys-lru` and `allkeys-lfu` help Redis retain recently or frequently accessed keys during eviction. Because both use **approximated sampling**, neither guarantees retaining the exact working set over window W.

If keys lack TTLs and memory stays below `maxmemory`, cold keys remain resident indefinitely even with LRU/LFU enabled. Eviction policies cannot substitute for choosing cacheable datasets and setting sound TTL/freshness limits.

For evictable caches, `allkeys-lfu` suits stable hot sets while `allkeys-lru` suits shifting temporal locality; validate experimentally. Never apply broad eviction policies to Redis instances holding **critical non-recreatable state** such as irreplaceable sessions or durable event streams.

## 11. Step-by-Step Production Measurement Workflow

### Step 1 — Establish Baseline and Target Families

Pick 1–3 high-RAM cache families or families tied to slow endpoints. Record pre-change baselines: p50/p95/p99, request rate, DB QPS/CPU, cache hit/miss/error, memory, evictions, and stale-serving metrics.

Span at least one peak cycle and major business swings. For weekly/monthly cycles, extend window W accordingly or scope conclusions strictly to short windows.

### Step 2 — Classify Cache by Value and Risk

For each family, answer: what recreates it, miss cost, max allowed staleness, user/tenant/role dependency, lifetime, and invalidation triggers? Rule out designs risking wrong data or permission leaks before optimizing RAM.

### Step 3 — Sample Access and Footprint

Collect Java hit/miss counts, entry counts, and `MEMORY USAGE` per family. On a representative sample, track last useful access, age, and size, separating newly written keys from keys cold across full W. Check that sampling covers oversized values and burst traffic.

Never run unbounded full-keyspace scans in production. Throttle surveys, schedule off-peak, and lean on application-side aggregate metrics.

### Step 4 — Estimate What Dropping Cold Cache Costs

If a family shows 70% cold bytes, do not purge production blindly. Test one adjustment: stop prewarming a subset, shorten TTLs on rarely read keys, or add frequency/cost-based admission rules. Weigh projected extra misses against expected RAM savings.

### Step 5 — Run Controlled Experiments

Use feature flags, cohorts, or controlled workload replay matching time of day and traffic mix. Measure:

- Warm steady state, cold starts, and peak traffic.
- Concurrent hot-key misses (cache stampede).
- Redis timeouts/disconnects: can the DB absorb bounded fallback?
- p99 latency and error rate, not just RAM and averages.
- Freshness, correctness, and authorization parity.

Natural traffic dips lower both RAM and DB QPS together; never credit cache changes for traffic drops.

### Step 6 — Decide and Keep Monitoring

Roll out only when SLOs pass, memory headroom stays safe, and correctness violations stay zero. Define quantitative stop-gates upfront; roll back via feature flag or retune TTL/admission if missed. Log deployment timestamps, Redis versions, eviction policies, and per-family outcomes for future reviews.

```mermaid
flowchart TD
    A["Identify cache family and SLO"] --> B["Measure hit/miss + latency + origin + RAM"]
    B --> C["Identify cold keys over window W"]
    C --> D{"Large cold bytes with low miss cost?"}
    D -->|No| E["Keep or tune with verification"]
    D -->|Yes| F["Test new TTL / admission / prewarm"]
    F --> G["Compare against matched traffic cohort"]
    G --> H{"SLO, freshness, and origin capacity met?"}
    H -->|No| I["Rollback / adjust"]
    I --> B
    H -->|Yes| J["Roll out gradually, continue monitoring"]
```

## 12. A/B Evaluation Example: Lower RAM, Better p99?

A Java catalog API uses Redis. Two cohorts see identical traffic rates, app versions, and resource caps:

| Metric | Baseline A: Prewarm Full Catalog | Experiment B: Prewarm Top Keys + Shorter TTL |
|---|---:|---:|
| Eligible requests/s | 2,000 | 2,000 |
| Lookup hit ratio | 96% | 93% |
| API latency p95 | 55 ms | 58 ms |
| API latency p99 | 170 ms | 125 ms |
| Origin reads/s | 210 | 245 |
| DB CPU | 55% | 58% |
| Redis `used_memory` | 900 MiB | 450 MiB |
| Estimated 7-day cold bytes | 580 MiB | 140 MiB |
| 5xx / timeouts | 0.1% | 0.1% |

Suppose targets are **p99 ≤ 150 ms**, error rate ≤ 0.2%, DB CPU < 70%, and staleness ≤ 5 minutes. B shows a lower hit ratio yet better p99 and half the RAM—perhaps from lower memory/eviction pressure or request-mix shifts; inspect distributed traces before claiming causality. B **meets the table targets** assuming freshness passes and results hold over a sufficient duration.

These numbers illustrate a **hypothetical scenario**, not a Redis benchmark. Notice B raises origin reads/s from 210 to 245; confirm the DB retains headroom during Redis outages or traffic surges. If empty-cache DB CPU spikes above 95%, the setup is unsafe despite healthy normal p99.

Evaluate **net benefit against SLOs and capacity**, rather than blindly maximizing hit ratio or minimizing RAM.

## 13. Technical Recommendations When Cold Bytes Are High

### 13.1. Evidence-Based TTLs

Shorten TTLs when keys consistently go unread across their lifetimes, especially for low-miss-cost entries. Conversely, if entries wait for periodic access cycles, cutting TTL too aggressively hurts useful hits. Measure *time-to-first-hit* and *inter-arrival time* across full business windows.

### 13.2. Cache Admission Policies

Not every miss belongs in Redis. Caching one-hit wonders wastes RAM and network without yielding hits. Test admission rules: cache only eligible datasets, keys seen at least twice recently, or keys with high recomputation cost.

Track access frequency **without building tracking structures larger than the cache savings**. Probabilistic sketches or sampled counters can help, provided false positives and overhead are measured.

### 13.3. Selective Prewarming

Prewarming everything makes sense only when reuse probability or miss cost justifies it. Prioritize top-K keys by access rate and miss cost, rate-limit warm-up writes, skip fast-mutating data, and measure how many prewarmed keys actually get read afterward.

### 13.4. Compact Object Packing and Encodings

For tiny entries, per-key overhead dominates. Redis Hashes can pack fields of an entity under one key, or small entities can share bounded buckets. Over-packing causes read amplification, loses per-item TTL, bloats updates, and creates hotspots. Benchmark encodings using `MEMORY USAGE`, latency, and real access patterns rather than optimizing bytes/key blindly.

### 13.5. Enforcing Caps and Watching Evictions

For disposable caches, configure `maxmemory` and a suitable policy after testing. `allkeys-lfu` or `allkeys-lru` helps shed cold keys under pressure, though neither prevents pointless writes when RAM is plentiful. Alert on climbing `used_memory`, unusual eviction surges, and hit-ratio/p99 regressions.

### 13.6. Stampedes, Negative Caching, and Fallbacks

Evicting or expiring cold keys can still cause miss bursts if a subset surges together. Combine single-flight/coalescing, TTL jitter, bounded fallback concurrency, short negative caching, and circuit breakers to protect origin capacity. Verify business conditions and permissions before caching "not found."

## 14. A Cache Effectiveness Review Template

Maintain one record per cache family:

| Field | Required Details |
|---|---|
| Cache family | Short name, free of PII |
| Authoritative source | Database / service / recomputation |
| Cache semantics | Recreatability and freshness requirements |
| Window | UTC start–end, load regime, and cohort |
| Hits / misses | Lookup hit, full-hit request, bypass, and error rates |
| Offload impact | Normalized before/after origin QPS/CPU/I/O |
| Latency | API p50/p95/p99 and error/timeout rates |
| Memory | `used_memory`, `maxmemory`, per-family size |
| Cold set | Window W definition, cold keys, cold bytes, sample rate, error margin |
| Cost | GiB-hours, replica count, achievable infrastructure savings |
| Correctness | Freshness / tenant / schema violation counts |
| Experiment | Control vs. treatment, duration, single isolated change |
| Decision | Keep, shorten TTL, change admission, drop prewarm, remove cache |
| Rollback | Feature flag and automated abort thresholds |

Tie decisions to quantitative gates, e.g., "Cut family RAM ≥ 25% without degrading p99 past SLO, keeping DB CPU < 70%, zero freshness violations, and sufficient cache-failure headroom." Adapt gates to your system rather than treating these numbers as universal standards.

## 15. Hands-On Exercises

### Exercise 1 — Computing Lookup Efficiency and Origin Load

In one hour, an app records 1,400,000 HITs, 400,000 MISSes, 100,000 BYPASSes, and 100,000 CACHE_ERRORs. Each eligible request executes one lookup, and each normal miss triggers one origin read.

Calculate:

1. Lookup hit ratio over HIT + MISS.
2. HIT share across all 2,000,000 cache/bypass attempts.
3. **Minimum** origin reads driven by MISSes that hour, assuming one read per miss.
4. Why you cannot immediately conclude 1,400,000 DB reads were saved.

Check answers: `1,400,000 / 1,800,000 ≈ 77.78%`; overall HIT share = `70%`; MISS-driven origin reads = `400,000`. Actual DB reads saved must be verified against baseline/origin telemetry because HITs, bypasses, and errors do not map 1:1 to origin queries.

### Exercise 2 — Measuring Cold Bytes

A cache holds 120,000 keys totaling ~360 MiB via `MEMORY USAGE`. Keys with at least one useful hit over 14 days total 105 MiB; the remaining 255 MiB recorded zero hits.

Compute `cold_byte_ratio` and GiB-hours for that 255 MiB held steady over 14 days. List three reasons why concluding "70.83% of memory is wasted" could be wrong.

Hints: `255/360 ≈ 70.83%`, and `255/1024 × 14 × 24 ≈ 83.67 GiB-hours`. The conclusion fails if uninstrumented clients exist, rare-but-critical data lives there, or 14 days misses longer business cycles.

### Exercise 3 — Optimizing Under SLO Constraints

A Redis cache holds 700 MiB, 60% unused over 7 days. Reducing prewarming drops RAM to 300 MiB, yet hit ratio falls from 98% to 90%, API p99 climbs from 130 ms to 210 ms against a `p99 ≤ 160 ms` SLO, and DB CPU jumps from 45% to 85%.

Should you keep the new config or roll back? Propose two follow-up experiments to cut cold bytes **while** meeting latency and origin capacity. List metrics and windows to monitor.

### Exercise 4 — Building a Redis + Java Dashboard

Design a dashboard with at least four panel groups: request latency, per-family hits/misses, origin load, and memory/evictions. Specify each metric's definition, unit, observation window, and counter-reset handling. Explain when per-tenant analysis is mandatory *without using tenant ID as an unbounded metric label*.

## 16. Self-Check Questions

1. Why can a 95% hit ratio still violate a p99 latency SLO?
2. Why cannot `INFO stats` measure the hit ratio of a single Java endpoint?
3. What separates **cold_key_ratio** from **cold_byte_ratio**?
4. Is a key unread for 24 hours definitely useless? What extra evidence do you need?
5. Why does `OBJECT FREQ` not replace exact weekly read counts?
6. Why does `used_memory` not equal the exact sum of every `MEMORY USAGE key`?
7. How do you compare DB origin load before and after when user traffic shifts?
8. When does shortening TTL increase total cost instead of saving resources?
9. Does cutting 200 MiB of cold bytes automatically reduce your Redis bill?
10. Why test fallback behavior when huge numbers of keys miss simultaneously?
11. Why must metrics avoid raw Redis keys or user IDs as labels?
12. When Redis Streams holds mandatory business events, why shouldn't you blindly apply cold-cache deletion rules?

## References

- Redis documentation, *INFO*: https://redis.io/docs/latest/commands/info/
- Redis documentation, *MEMORY USAGE*: https://redis.io/docs/latest/commands/memory-usage/
- Redis documentation, *MEMORY STATS*: https://redis.io/docs/latest/commands/memory-stats/
- Redis documentation, *OBJECT IDLETIME*: https://redis.io/docs/latest/commands/object-idletime/
- Redis documentation, *OBJECT FREQ*: https://redis.io/docs/latest/commands/object-freq/
- Redis documentation, *SCAN*: https://redis.io/docs/latest/commands/scan/
- Redis documentation, *Key eviction*: https://redis.io/docs/latest/develop/reference/eviction/
- Redis documentation, *Redis latency diagnostics*: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/

> **Key takeaway:** A cache succeeds when valid hits make users faster or offload origin work at acceptable RAM, freshness, and operational cost. To evaluate unaccessed data, measure by **family, observation window, byte size, and rebuild cost**—never drop data from a single idle snapshot, hit-ratio figure, or RAM percentage alone.
