# Capacity Planning and Handling Data Growth

> **Chapter:** Operations  
> **Module:** `DATA_CACHING`

## 1. Problem: Caches Grow Silently Until an Eviction Storm Hits

A product catalog service uses Spring Boot, Caffeine L1, and Redis L2:

```text
Client requests
      ↓
Spring Boot (12 JVMs)
      ↓
Caffeine L1 (each JVM keeps its own copy)
      ↓
Redis L2 (3 primary shards + replicas)
      ↓
PostgreSQL / external APIs
```

In its first quarter, the system holds roughly 1 million cache entries, Redis uses little RAM, and the cache hit ratio sits at 95%. A few months later:

- Product counts and tenants grow, pushing the keyspace to millions of entries.
- Product DTOs add images/variants, inflating average payloads.
- Combinations of `tenant × locale × filter × version` per resource expand.
- Releases introduce `v2` and `v3` namespaces coexisting temporarily.
- Eviction-driven misses climb, sending more reads to the DB.
- Redis replica or primary failovers redistribute cold/hot working sets.
- Caffeine enlarges heap footprints, with GC p99 affecting API latency.
- A hot shard or network connection pool saturates **before total Redis RAM fills**.

A simple proposal is "upgrade Redis from 32 GiB to 64 GiB." Yet adding RAM only helps if **memory is truly the bottleneck**, if the entries are worth keeping in cache, if hit rate improves while honoring TTL/freshness rules, and if replicas, shards, network, and origins also possess adequate headroom.

**Cache capacity planning** forecasts and verifies **entry counts, sizes, access rates, mutation rates, storage/CPU/network resources, and fault tolerance**. The goal is not holding every key forever, but **retaining the useful working set at appropriate cost and reliability** without collapsing the origin when caches fail.

In **DATA_CACHING**, we learned how to cut latency and origin load via cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache. This topic brings those techniques together into **an operational plan backed by measurements, scaling triggers, load-reduction tactics, and procedures for handling data growth**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **logical key count**, **resident entries**, **hot working set**, and **actual memory**.
2. Estimate Redis capacity from **key/value bytes, overhead, replication, allocators, persistence, and headroom**.
3. Estimate Caffeine memory across multiple JVMs, separating `maximumSize` and `maximumWeight` from actual JVM heap.
4. Analyze **key cardinality growth** by tenant, locale, query, version, TTL, and retention.
5. Forecast monthly capacity under **linear/compounding growth, p95/p99 payloads, and burst scenarios**.
6. Compute origin fallback load, network bandwidth, and concurrency when hit rates or replica counts shift.
7. Build **N+1/failover capacity budgets**, shard hot-spot tests, and scale-out plans.
8. Tune TTL, eviction, admission, compression, and invalidation around data usefulness.
9. Set up dashboards/alerts, quotas, and growth runbooks without creating high-cardinality metrics.
10. Verify through load/soak/failure testing and design rollout/rollback plans that avoid freezing caches completely.

## 2. Defining Capacity: Multiple Distinct Resources

No single `cache capacity` figure captures every limit.

| Layer | Unit/Scale | Example Bottleneck |
| --- | --- | --- |
| Logical keyspace | Potential key combinations | `tenant × product × locale` explosion |
| Resident entries | Keys currently in cache | Eviction/expiration |
| Serialized payload | Encoded/compressed value bytes | Large DTOs / search responses |
| Redis memory | Dataset, key overhead, metadata, allocator | `maxmemory`, RSS, fragmentation |
| Redis CPU | Commands/s, serialization/Lua/network | Single hot shard / expensive operations |
| Redis network | MB/s read/write, replication bytes | Bandwidth saturation |
| Caffeine L1 | Objects, entries/weight per JVM | Heap/GC and cache churn |
| JVM process | Heap, direct buffers, thread stacks, RSS | `OOMKilled` even with low heap |
| Origin | DB/API reads/s, connections, query p99 | Miss storms, write contention |
| Operations | Persistence snapshots, failover, backup/restore | Copy-on-write, lag, recovery |
| Monitoring | Active series/ingest, traces/logs | Per-key label explosion |

**Plans must target the real bottleneck**, not reflexively buy RAM. If Redis memory sits at 40% unused yet `GET` p99 spikes from a hot shard, squeezing more entries onto that shard may worsen things.

### 2.1. Distinct Key Count Concepts

Let:

- `K_possible`: total theoretical combinations of cache keys.
- `K_unique(T)`: distinct keys accessed within window `T`.
- `K_resident(t)`: entries currently residing in cache at time `t`.
- `K_hot(T, q)`: subset of keys generating `q%` of reads within `T`.

These numbers are **not equal**. Example:

```text
Possible keys (theoretical):     50,000,000
Distinct read keys / day:         3,000,000
Redis resident keys now:          1,500,000
Top keys producing 90% reads:       120,000
```

A dataset with 50 million possible keys does not force Redis to store 50 million keys if policies keep only the working set under bounded TTL/eviction.

### 2.2. Capacity Objectives Are Not "Keep Every Key"

A sound capacity objective can be:

```text
Keep most useful hot keys
Avoid excessive origin reads
Stay within freshness bounds
Avoid tenant unfairness
Leave failover and growth headroom
```

Caching all 50 million cold keys burns RAM without shielding origin QPS meaningfully. Conversely, sizing caches smaller than the hot set triggers constant **evict → reload → evict** thrashing.

### 2.3. Capacity Plans Must Account for Time and Risk

State explicitly:

- Operating targets **today**.
- Hourly/daily/campaign **peaks**.
- Forecasts at **3 / 6 / 12 months**.
- Losing a **shard / node / AZ**.
- Windows during **rolling upgrades**, schema migrations, or restores.
- Budgets for abnormal data-growth events.

Capacity that barely suffices today without failover headroom for tomorrow is not a safe operations plan.

## 3. Measure a Baseline Before Forecasting

At minimum, establish a measurable baseline with **explicit units and measurement windows**.

### 3.1. Per-Region Inventory

| Field | Example Entry |
| --- | --- |
| `cache_name` | `productViews`, `searchSummary` |
| Backend/tier | Caffeine L1, Redis L2 |
| Key schema | `v3:tenant:product:locale` |
| Serializer | Typed JSON DTO / binary |
| Key cardinality | Distinct/hour, current resident, growth rate |
| Value distribution | p50/p90/p99, mean bytes, max cap |
| Access frequency | Hot share, miss rate, RPS |
| TTL policy | Fixed/jittered TTL, hard freshness |
| Admission/eviction | Size/weight, LRU/LFU/none, provider semantics |
| Invalidation | Commit/event/version/TTL |
| Write/refresh | Writes/s, invalidation lag, warm reads/s |
| Data sensitivity | Authorization, tenant isolation, stale tolerance |
| Ownership | Service/team, SLO, alerts/runbook |

Never derive cache region names per tenant/user dynamically. Setting `cache_name=user-123` spawns **unbounded cache instances** and turns `cache_name` metric labels high-cardinality.

### 3.2. Redis Metrics to Watch

Depending on Redis version/topology/exporters, track:

- `used_memory`, `used_memory_rss`, `maxmemory`, and fragmentation indicators.
- `dbsize`/`INFO keyspace`, TTL/expiry trends, and eviction counts.
- `instantaneous_ops_per_sec`, `INFO commandstats`, client/server latency.
- Network inbound/outbound bandwidth.
- Client connection counts, pool wait, timeouts/reconnects.
- Replication lag, failovers, topology changes, AOF/RDB persistence.
- Per-key memory usage **only via controlled sampled queries**.

Redis `INFO` counters are often **instance-wide**, failing to isolate `productViews` from sessions/locks/rate limiters. Application metrics split by fixed cache regions measure each workload accurately.

### 3.3. Caffeine and JVM Metrics

- Caffeine `estimatedSize()` and stats when `recordStats()` is enabled.
- Cache hits/misses/loads/evictions within the observation window.
- JVM heap used/committed, GC frequency/pauses, allocation rate, RSS.
- Pod counts, warm/cold states, and rolling overlaps.
- Loader queues/in-flight counts, retry/refresh tasks, and origin calls.

`estimatedSize()` estimates entry counts, **not bytes**; `maximumSize` is likewise not a hard heap cap.

### 3.4. Key Popularity and Payload Sizes

Gather **frequency/size distributions** from sampled logs, bounded top-K/sketches, offline analytics, or low-cardinality aggregate metrics. Never stick raw `cache_key`/`user_id`/`tenant_id` into Prometheus labels to count per-key stats.

Collect at least:

```text
window: 15m / 1h / 1d / 7d
distinct keys (estimate + uncertainty)
top 1% and top 5% traffic share
hot-set changes across windows
value bytes p50/p90/p99, mean and max
key bytes p50/p99
request-weighted bytes mean
tenant/service cohort distributions
```

### 3.5. Measure Coherent Windows and Semantics

Never mash together "6 p.m. Redis peak memory," "last month's mean value size," and "2 a.m. hit rate" into one rigid capacity claim. Build a **timestamped baseline** documenting measurement sources, compression, namespace versions, sampling biases, and active pod counts.

## 4. Analyze Why Keyspaces Grow

Suppose a product view key carries these dimensions:

```text
productView:v3:{tenant}:{product}:{locale}:{currency}
```

Theoretical maximum combinations:

\[
K_{\max} \leq T \times P \times L \times C
\]

With `T` tenants, `P` products per tenant, `L` locales, and `C` currencies (`T=1,000`, `P=10,000`, `L=3`, `C=2`):

```text
1,000 × 10,000 × 3 × 2 = 60,000,000 possible keys
```

**This is an illustrative upper bound**; many products do not exist for all tenants and many locale/currency pairs receive zero traffic, keeping resident counts lower.

### 4.1. Legitimate Key Cardinality Growth

Tenant, locale, currency, schema version, and authorization scope may be **mandatory** to prevent mixing records. Never strip them just to save Redis RAM if they enforce correctness or security.

Safer optimizations:

- Skip caching combinations with minimal reuse.
- Canonicalize filters and sort orders.
- Tune TTLs by data class.
- Cache smaller derived projections when appropriate.
- Separate shared immutable data from user-specific fragments when authorization allows.

### 4.2. Accidental Key Cardinality Bloat from Design Bugs

Fields like these cause every request to mint a new key:

```text
timestamp=now()
random UUID
request_id
unnecessary session_id
non-canonicalized filter ordering
non-deterministic query parameter serialization
```

Before buying RAM, verify whether new keys represent **real data differences** or pointless string variations.

### 4.3. Schema Migrations Temporarily Multiply Memory

Rolling out `productView:v3` to `v4` can keep **both copies** resident:

```text
Before: v3 keys retained
During: v3 + v4 overlap
After: v3 expire/reclaim
```

For long-TTL or immutable datasets, peak memory during migration far exceeds steady state. Forecast overlap duration, retained bytes, warm origin load, and cleanup budgets before deploying.

### 4.4. Unbounded Query-Result Caches

Caching full free-text searches, filters, and pagination creates millions of low-reuse keys. Adding Redis RAM rarely boosts hit rates meaningfully. Consider:

- Admitting only normalized queries showing verified reuse.
- Lower TTLs/capacity caps per search region.
- Bounding page/size parameters and cardinality budgets.
- Never caching unauthorized or sensitive queries under shared keys.

### 4.5. TTL Does Not Reclaim Memory Instantaneously

Redis relies on passive/active expiration, so expired keys are not always reclaimed at the exact nanosecond of deadline; `dbsize`/memory metrics can lag transiently. Caffeine also uses lazy/maintenance cleanup depending on accesses and version. Model capacity from **observed resident memory over time**, not just `TTL × write rate`.

## 5. Working Sets and Hot Distributions Determine Effective RAM

Across `N` possible keys, traffic is rarely uniform:

```text
Top 1% keys produce 60% reads
Top 5% keys produce 85% reads
Long tail 95% keys produce 15% reads
```

These are illustrative ratios. Caching the hot set rather than every possible key slashes RAM costs dramatically—provided admission/eviction protects hot keys against tail churn.

### 5.1. Count Distinct Keys per Window

Reading one key 10,000 times/hour occupies **one entry**, whereas reading 10,000 keys once each creates **10,000 entries** if every miss is cached:

```text
Scenario A: 10,000 reads to P42
Scenario B: 10,000 reads to 10,000 keys
```

Identical RPS, vastly different memory, eviction, and origin costs.

### 5.2. Zipf-Like Popularity

For rank `i`:

\[
P(i)=\frac{i^{-s}}{\sum_{j=1}^{N}j^{-s}}
\]

Larger `s` concentrates traffic more tightly onto top ranks. Fit from production analytics rather than assuming `s=1` blindly. Zipf also ignores diurnal hot-set rotation; pair with temporal models when forecasting capacity.

### 5.3. Measure Hot Working Sets in Bytes, Not Just Keys

A 100,000-key hot set averaging 2 KiB differs dramatically from 100,000 entries averaging 100 KiB:

\[
B_{\text{hot}} \approx
\sum_{k\in\text{hotset}} B_k
\]

Here `B_k` includes key + value + tier overhead. If hot keys hold larger payloads than the long tail, never project hot memory using the global keyspace mean.

### 5.4. Reuse Distance and Admission

A key accessed frequently yet spaced hours apart may fall out of a 30-minute TTL cache between reads. Useful metrics:

- Distinct keys accessed between two reads of the same key (reuse/stack distance).
- Inter-arrival distributions.
- TTL/freshness lifetimes.
- Windowed frequencies.
- Churn rates as hot sets shift.

Measuring **reuse within TTL** matters far more than 30-day cumulative top counters.

### 5.5. Deriving Required Capacity from Target Origin Load

Suppose targets require:

```text
Origin source calls <= sustainable 500/s
Cacheable read traffic peak 4,000/s
No coalescing assumption
```

Minimum preliminary hit fraction:

\[
h_{\min}\geq 1-\frac{500}{4{,}000}=87{,}5\%
\]

Yet direct reads, retries, warming/refresh, query fan-out, and safety reserves also draw origin capacity; thus **87.5% alone is not an automatic safe production target**. Set hit goals from actual origin-call metrics and headroom.

## 6. Payloads and Sizes Follow Distributions

### 6.1. Never Rely Solely on p50

Example:

| Serialized Payload Metric | Illustrative Size |
| --- | ---: |
| p50 | 1 KiB |
| p90 | 8 KiB |
| p95 | 24 KiB |
| p99 | 80 KiB |
| p99.9 | 256 KiB |
| mean across resident keys | 4 KiB |

Applying p50 = 1 KiB to 10 million keys underestimates the dataset several-fold. Multiplying p99 = 80 KiB by 10 million overestimates the **mean** hugely. Plan baseline storage using the **resident mean** plus stress cases for heavy tails.

### 6.2. Sizes Grow with Schema Evolution

Product DTO `v4` adds variants, localized descriptions, and embedded recommendations:

```text
v3 mean serialized bytes: 1.5 KiB
v4 mean serialized bytes: 2.4 KiB
Same resident keys: size +60%
```

When capacity plans track only key counts, schema updates blow past memory budgets with zero key-count increase.

### 6.3. Request-Weighted Bytes Differ from Retained Bytes

Suppose 90% of distinct keys are 1 KiB and 10% are 100 KiB:

```text
Mean per key = 0.9×1 + 0.1×100 = 10.9 KiB/key
```

If the 100 KiB keys draw 70% of requests:

```text
Mean per request = 0.3×1 + 0.7×100 = 70.3 KiB/read
```

Capacity models require **key-weighted sizes for retention** and **traffic-weighted bytes for bandwidth/CPU**.

### 6.4. Benchmark Compression on Realistic Payloads

Compressing values from 32 KiB to 8 KiB saves Redis RAM and network bandwidth while adding encode/decode CPU that can raise p99. Never benchmark on repetitive synthetic strings that exaggerate compression ratios. Bound decompressed output sizes to stop decompression bombs.

### 6.5. Count Key Bytes Too

`productView:v4:tenant:product:locale:currency` weighs more than `P42`, especially with opaque tenant/product IDs. Across tens of millions of keys, dozens of extra bytes per key compound into multiple GiB once replicated with metadata overhead.

## 7. Quantitative Redis Memory Budgeting Example

**Important:** Redis `used_memory`, RSS, `maxmemory`, and host physical RAM are distinct metrics. Per-key overhead varies by Redis release, data type, allocator, key/value lengths, and encodings. Formulas below form an **initial planning model** that must be calibrated empirically.

### 7.1. Preliminary Dataset Memory Formula

For a cache region:

\[
M_{\text{logical}}\approx K_{\text{resident}}\times
(\overline{B_{\text{key}}}+\overline{B_{\text{value}}}+\overline{B_{\text{overhead}}})
\]

Across multiple regions:

\[
M_{\text{dataset}}\approx\sum_r
K_r(\overline{B_{k,r}}+\overline{B_{v,r}}+\overline{B_{o,r}})
\]

When sizes correlate with popularity and TTL, use the **mean over retained entries per region**, not arbitrary DB table averages.

### 7.2. 12 Million Resident Keys Scenario

Assumptions:

```text
Resident keys (across primaries):    12,000,000
Mean Redis serialized value:         1,536 bytes
Mean key bytes:                         64 bytes
Approx metadata/allocator overhead:    200 bytes/key
-------------------------------------------------
Planning bytes per key:              1,800 bytes
```

Therefore:

\[
M_{\text{primary dataset}}\approx
12{,}000{,}000\times1{,}800
=21{,}600{,}000{,}000\text{ bytes}
\]

Or approximately:

```text
21.6 GB (decimal)
20.12 GiB (binary, 1024^3 bytes)
```

**200 bytes/key is an illustrative assumption**, not a fixed Redis constant. Across millions of keys, a 50-byte/key shift adds ~0.6 GB; calibrate via representative samples and Redis memory metrics.

### 7.3. Replicas Multiply Total Cluster Memory

With one replica per primary holding a full shard copy:

```text
Primary dataset across all shards: ~20.12 GiB
Replica dataset across all shards: ~20.12 GiB
Total dataset across 6 nodes:      ~40.23 GiB
```

In Redis Cluster shards, each replica mirrors its assigned primary shard rather than the whole cluster; always match topology cleanly.

### 7.4. Allocator/RSS and System Headroom

Applying a preliminary 1.25 planning factor from dataset memory to **estimated RSS**:

```text
40.23 GiB × 1.25 ≈ 50.29 GiB aggregate RSS estimate
```

This is **not** Redis's formal `mem_fragmentation_ratio` definition nor a constant multiplier. Actual RSS depends on allocator retention, fragmentation, client/replica output buffers, AOF/RDB fork copy-on-write, replication backlogs, filesystem caches, and OS overhead.

Never take 50 GiB RSS and blindly configure each Redis node with `maxmemory=50 GiB`; `maxmemory` applies per Redis node using dataset/accounted memory rules where certain buffers are excluded from eviction accounting. Distinguish **host physical RAM, OS reserves, RSS, accounted memory, and `maxmemory`**.

### 7.5. Shard Breakdown Before Selecting Node Sizes

Assuming 3 primary shards, one replica each, and **even byte distribution**:

```text
Primary dataset per shard: 20.12 / 3 ≈ 6.71 GiB
Replica dataset per shard: ~6.71 GiB
6 nodes total aggregate dataset: ~40.23 GiB
```

Budget per node:

```text
Expected accounted memory
 + allocator/fragmentation/OS/headroom
 + persistence/recovery/replication buffers
 + application-specific burst/growth
 <= physical RAM envelope
```

**Never assume uniform distribution when hot shards or skewed value sizes exist.** Hash slots may balance key counts evenly while bytes or QPS lean heavily onto one shard.

### 7.6. `MEMORY USAGE` and Sampling

Redis provides `MEMORY USAGE key` to estimate per-key bytes with optional sampling for nested types. Sample **representative keys/types** in safe environments:

```redis
MEMORY USAGE productView:v4:tenantA:P42
TTL productView:v4:tenantA:P42
TYPE productView:v4:tenantA:P42
```

These are **illustrative commands**, not real output. Never run `MEMORY USAGE` across millions of keys or `KEYS *` in production to build inventories. If traversal is essential, run rate-bounded `SCAN` knowing it is non-atomic—or rely on analytics/counters whenever feasible.

### 7.7. Calibrate via Empirical Deltas

Measurement procedure:

1. Stand up a dedicated test Redis matching target version/config.
2. Record baseline `used_memory`, RSS, and overhead.
3. Seed keys/values matching **realistic size and TTL distributions**.
4. Measure memory deltas per entry cohort/type.
5. Exercise TTL cycles, churn, persistence, and replica attachments.
6. Reconcile against formulas, updating overhead factors and error bounds.

Memory/entry measured at a few thousand keys can misrepresent allocator slab behavior at tens of millions of keys; scale test datasets in stages where feasible.

## 8. Sizing JVM and Caffeine L1

Local Caffeine caches store **Java object graphs/references** per JVM. Sizing heap directly from Redis serialized byte counts usually misses Java object headers, arrays, strings, references, map entries, and GC behavior.

### 8.1. Entry-Count Cap in Caffeine

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(45))
    .recordStats()
    .build();
```

`ProductView` is an application DTO. `maximumSize(20_000)` targets **approximate entry count under eviction**, not 20,000 KiB or a fixed byte ceiling.

### 8.2. Estimating Object Footprint

If profiling reveals a **mean retained footprint** around 3 KiB/entry (including illustrative cache overhead), 20,000 entries take:

```text
20,000 × 3 KiB = 60,000 KiB ≈ 58.6 MiB
```

Yet `60,000 KiB` covers only retained entries—**excluding in-flight allocations, thread stacks, direct buffers, and heap fragmentation**. Because GC requires live-set headroom, never size heap equal to `58.6 MiB`.

### 8.3. Multiple JVMs Multiply Hot-Set Copies

With 12 JVMs each retaining ~58.6 MiB:

```text
Cluster-wide nominal L1 retained footprint:
12 × 58.6 MiB ≈ 703 MiB
```

This is **aggregate distributed footprint**, not pooled memory. Each pod requires independent heap/RSS budgets; pods cannot share local Caffeine memory.

### 8.4. Size-Based vs. Weight-Based Eviction

When payload sizes diverge widely, use weighers:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;

Cache<String, byte[]> cache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, byte[] value) -> {
        // Synthetic cost estimate, not a real heap measurement.
        long bytes = (long) key.getBytes(StandardCharsets.UTF_8).length
            + value.length + 96L;
        return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, bytes));
    })
    .recordStats()
    .build();
```

**Warnings:**

- Example stores `byte[]`, not `ProductView` DTOs; DTO weighers must estimate object graph retained cost accordingly.
- `maximumWeight` caps **total estimated weight** in eviction policy, **not exact JVM RSS/heap**.
- Caffeine typically computes weights at insertion/update; **mutating cached objects in place skips weight tracking**. Prefer immutable payloads.
- Avoid invoking heavy serializers/`ObjectMapper.writeValueAsBytes` inside `weigher` on hot paths; precompute sizes at load time or cache encoded bytes.
- If single values can exceed budgets or `int` limits, enforce **max-single-entry admission limits** rather than overloading `weigher`.

### 8.5. JVM Heap Differs from Container RSS

A single pod can hold:

```text
JVM heap:             1.0 GiB
Direct/native memory: 0.3 GiB
Stacks/metaspace/etc: 0.2 GiB
Total process RSS:    can exceed 1.0 GiB
```

Illustrative numbers. Under a 1.2 GiB Kubernetes limit, a pod can be `OOMKilled` before `-Xmx=1g` throws JVM heap `OutOfMemoryError`. Monitor container RSS, GC, and allocation rates rather than `heap_used` alone.

### 8.6. Scaling Out Cuts Both Ways

Adding JVMs can:

- Increase request-handling CPU capacity.
- **Multiply L1 replicas** of the same hot entries.
- Trigger cold-start L1 misses hammering Redis/origins.
- Expand Redis connection pools and metric series.

Scaling 12→24 pods does not automatically double throughput when Redis or the DB is the bottleneck. Load-test rolling scale-outs with cold L1.

## 9. Network and CPU Throughput: Bottlenecks Can Hit Before RAM Fills

### 9.1. Minimum Read Bandwidth Formula

If Redis serves `R` successful reads/s with traffic-weighted average payload `B` bytes:

\[
BW_{\text{payload}}\approx R\times B
\]

At 15,000 hits/s averaging 12 KiB/hit:

```text
15,000 × 12 KiB = 180,000 KiB/s
≈ 175.8 MiB/s
≈ 1.475 Gbit/s (payload only, 8 bits/byte)
```

Before accounting for key bytes, RESP framing, TCP/TLS overhead, replication streams, writes, resyncs, misses, and retries. **Bandwidth plans must cover server egress and NIC/interface ceilings**, not payload bytes alone.

### 9.2. Request-Weighted Size Drives Bandwidth

If large payloads sit on hot keys, network throughput jumps without key counts changing. Use peak-window request-weighted mean bytes/hit, never random DB record averages.

### 9.3. Redis CPU and Sequential Command Execution

Core Redis command execution processes sequentially along event loops/command semantics, even with modern IO-thread options. One hot shard or expensive command saturates **long before aggregate cluster CPU hits 100%**.

Monitor:

- Commands/s and mix (`GET`/`SET`/`MGET`).
- Command latency p95/p99 and socket queues.
- Lua/script CPU and blocking operations.
- Big keys, slowlog, and latency monitoring.
- Hot hash slots/shards and replication traffic.

Never assume adding RAM lowers latency on heavy Lua scripts or multi-megabyte responses.

### 9.4. Connection Pools and Concurrency

Little's Law at steady state:

\[
L=\lambda W
\]

At `λ=20,000` Redis ops/s and average latency `W=0.003s`:

```text
Average in-flight ≈ 60 operations
```

If latency jumps to 30 ms at the same arrival rate:

```text
Average in-flight ≈ 600 operations
```

This does not automatically mean "allocate 600 physical Redis connections." Client multiplexing, pipelining, and pool mechanics differ; measure actual pool waits and in-flight work alongside bounded queues/deadlines.

### 9.5. Replication and Persistence Consume Extra Bandwidth

A primary ingesting 50 MiB/s of cache writes generates proportional replication streams and AOF disk IO per config, even if clients only read a few MB/s. When sizing, measure:

- Replica replication bandwidth and lag.
- AOF/RDB disk throughput and fork overhead.
- Resync/restore durations.
- Failover burst traffic.

Even though caches store derived data, that **does not grant a free pass to skip persistence or replicas**. Base durability choices on recovery objectives, origin capacity, and whether non-cache state shares Redis.

## 10. Origin Capacity: What Makes Caches Fail-Safe

Normally, the origin absorbs a minor share of reads. When Redis times out, L1 starts cold, or schemas mismatch, misses surge abruptly.

### 10.1. From Effective Hit Rate to Potential Misses

With `λ=6,000 reads/s` and hit fraction `h=0.95`:

\[
\lambda_{\text{miss}}\approx6{,}000(1-0{,}95)=300/s
\]

If `h` drops to `0.20` during a Redis outage:

```text
6,000 × (1 - 0.20) = 4,800 potential miss requests/s
```

If the DB handles only 1,000 sustainable reads/s, **you cannot forward all 4,800 origin reads directly**. Enforce admission, load shedding, origin bulkheads, per-key single-flight, and degraded-mode policies.

### 10.2. Miss Requests ≠ Origin Queries

`300 misses/s` can produce:

- Fewer than 300 origin calls/s if coalesced or batched.
- More than 300 SQL queries/s if loaders fan out per miss.
- Extra background warming, refreshes, retries, and direct traffic.

**Measure actual origin calls/s**, tagged by reason and peak, rather than multiplying `(1 - hit_rate)` blindly.

### 10.3. Origin Protection Budget

Suppose:

```text
Origin sustainable read capacity:       1,200/s
Direct/uncached traffic:               -200/s
Foreground cache-miss source loads:    -600/s
Reserve for burst/failure:             -200/s
--------------------------------------------
Preliminary background warm budget:     200/s
```

This is a preliminary ceiling, not permission to run 200/s immediately. Ramp warming `20→60→120/s` against API/origin SLO gates with the cap enforced **cluster-wide**, not per pod.

### 10.4. Single-Flight vs. Global Bulkheads

- Single-flight collapses concurrent loads for **the same key**, typically per cache instance.
- Global bulkheads/rate limits shield the origin across **distinct keys**, retries, and all app pods.
- Distributed coordination adds overhead/failure modes and is not provided globally by Spring `@Cacheable(sync=true)` across JVMs.

### 10.5. Capacity Plans Must Include Graceful Degradation

When caches drop and origins cannot serve full traffic, define explicit contracts:

- Which endpoints degrade/fail open?
- Which data classes permit bounded stale responses within hard ages?
- Which actions (authorization, payment, stock reservation) must fail closed or hit authority?
- How do throttling/`503` + `Retry-After` respect API contracts?
- Who holds kill switches for warming/refreshes?

**Never serve stale permissions or invalid transactional prices just to keep hit rates or p99 pretty.**

## 11. TTL and Eviction Are Resident Capacity Controls

### 11.1. How TTL Shapes Steady-State Resident Keys

Under a simplified arrival model of **new distinct keys** at rate `u` keys/s and TTL `τ` seconds without reuse or eviction:

\[
K_{\text{resident}}\approx u\tau
\]

For `u=50` new keys/s and `TTL=600s`:

```text
50 × 600 = 30,000 nominal resident keys
```

**Limitations:** this ignores reuse, overwrites, capacity evictions, hot-key refreshes, expiration scheduling, and diurnal traffic. Measure actual resident sizes and churn for live workloads.

### 11.2. TTL Does Not Replace Freshness Contracts

Short TTLs trim memory and stale exposure while increasing misses. Long TTLs boost hits while extending stale windows. Choose TTLs from:

- Data classification and hard max age.
- Update/invalidation guarantees.
- Origin capacity and burst tolerance.
- Payload sizes and working-set width.
- Negative caching rules.

Never stretch authorization/price/stock TTLs merely to avoid provisioning RAM.

### 11.3. Eviction Policies Differ from Expiration

- `expireAfterWrite`: expires relative to creation/write timestamp (provider-specific).
- `expireAfterAccess`: slides expiration on access, keeping hot items alive while accessed.
- Redis TTL: key expiration per Redis semantics.
- Redis `maxmemory-policy`: evicts under memory pressure or rejects writes under non-evicting policies.
- Manual invalidation: driven by commits/events/versions.

**Never lump all key disappearances under "eviction"** unless metrics separate expiration, manual deletion, and memory eviction reliably.

### 11.4. TTL Jitter Dampens Synchronized Expiry

Prewarming 100,000 hot keys in 10s with `TTL=300s` risks a massive miss wave 5 minutes later. Jitter:

\[
TTL_{\mathrm{effective}}=TTL_{\max}-J,\quad 0\leq J\leq\Delta
\]

For a 300s hard cap, pick `J` in `0..45s` → effective TTL `255..300s`. **Never add positive jitter (`300..345s`)** if 300s is a strict upper freshness ceiling.

### 11.5. Evaluate Eviction by Data Value

As keyspaces expand, inspect:

- What fraction of keys are read only once?
- What hit share and origin bytes does the hot set actually shield?
- How much does eviction push origin QPS upward?
- Does one oversized cache region hog RAM relative to value delivered?
- Do admission filters block one-hit-wonder scan pollution?

Shortening TTLs does not cure thrashing if it forces more frequent hot-key reloads; measure each change.

## 12. Capacity Budgets for Persistence, Failover, and Rolling Changes

### 12.1. N+1 Headroom Is More Than Node Counts

Fault-tolerant clusters must survive losing a node, primary, or AZ:

```text
Remaining nodes:
  memory for promoted/relocated datasets?
  CPU and commands/s after redistribution?
  network + replication resync bandwidth?
  client connection/retry surge?
  origin loads from lost keys?
```

If nodes run steady at 95% RAM and 90% CPU, **replicas alone provide zero failover headroom**.

### 12.2. Replicas Do Not Reduce Primary RAM

Replicas copy primary datasets rather than sharding them. Adding replicas helps HA and read scaling per policy, yet increases total memory footprint/cost and introduces replication lag. Validate freshness/consistency contracts before routing reads to replicas.

### 12.3. Failover Recovery Must Budget Resync Bytes

Full replica resyncs transfer huge datasets. Ideal lower bound:

\[
T_{\text{sync,ideal}}\approx
\frac{B_{\text{to-transfer}}}{BW_{\text{effective}}}
\]

For 10 GiB over a 100 MiB/s link:

```text
10 × 1024 / 100 ≈ 102.4 seconds (ideal lower bound)
```

Real syncs also incur disk/CPU/serialization/network contention, protocol overhead, and live mutations during sync. Never commit failover RTOs equal to this lower bound.

### 12.4. Fork/COW During RDB/AOF

Redis snapshotting can invoke `fork` with copy-on-write: mutations occurring while the child persists pages allocate duplicate memory and spike peak RSS. Budget **memory headroom for peak write rates**, not steady-state `used_memory` alone.

Exact peaks vary with Redis version, OS, allocator, and persistence settings; verify empirically under representative writes.

### 12.5. Rolling Upgrades Create Overlap Peaks

During staggered upgrades of Redis nodes, clients, and Spring Boot pods:

- Old and new pods coexist with separate Caffeine L1 states.
- `v3` and `v4` namespaces overlap.
- Connection pool counts swell temporarily.
- Warm jobs add origin bursts.
- Client upgrades shift serialization/TTL behavior.

**Size for peak overlap resources**, not purely post-upgrade steady state.

### 12.6. Backups/Restores and Cache Reliability

Derived caches can rebuild from DBs, yet rebuilding 20 million keys may consume hours of origin reads and degrade APIs. Decide RDB/AOF/replication strategy from:

- Recovery-time objectives and availability goals.
- Origin capacity during cold rebuilds.
- Cache correctness/version guarantees.
- Whether non-rebuildable state shares the same Redis.
- RAM/disk/IO costs of persistence.

Never assume caches can simply be wiped anytime without taking the service down.

## 13. Forecasting 3-, 6-, and 12-Month Growth

Forecasts must separate **keys, bytes/entry, read/write traffic, retention, and replicas**. Saying "data grows 10%" hides payload inflation and higher key fan-out per entity.

### 13.1. Compound Percentage Growth Model

Given `K_0` resident keys growing at monthly rate `g`:

\[
K_n=K_0(1+g)^n
\]

For `K_0=5,000,000` and `g=7%`:

| Horizon | Projected Resident Keys (Rounded) |
| --- | ---: |
| Now | 5.00 million |
| 3 months | 6.13 million |
| 6 months | 7.50 million |
| 12 months | 11.26 million |

This fits **relatively steady proportional growth**; it does not capture promotional launches, major tenant onboardings, or TTL policy shifts automatically.

### 13.2. Multiply Payload Growth Too

If mean bytes/entry climbs from 1.8 KiB to 2.4 KiB over 12 months alongside key growth:

```text
Now:  5M × 1.8 KiB ≈ 8.58 GiB serialized values
12m: 11.26M × 2.4 KiB ≈ 25.78 GiB serialized values
```

That covers **serialized values alone**—before keys, overhead, replicas, RSS/headroom, and temporary migration overlap. **Byte growth** often outpaces **key-count growth** steeply.

### 13.3. Full Multiplicative Envelope Model

Let:

- `K_n` = resident keys.
- `b_n` = resident mean bytes/key.
- `o_n` = overhead/key.
- `r_n` = replica copy multiplier (e.g., 1 primary + 1 replica = 2).
- `f_n` = allocator/process/fragmentation envelope factor.

\[
M_n \approx K_n(b_n+o_n)r_n f_n
\]

This is a **simplified capacity envelope**, not an exact Redis RSS equation; model persistence/COW overhead separately. With sharded/multi-region clusters, compute **per shard** then aggregate.

### 13.4. Build Three Scenarios Instead of One Optimistic Curve

| Assumption | Conservative Growth | Base | Stress |
| --- | ---: | ---: | ---: |
| Monthly resident key growth | 3% | 7% | 12% |
| Mean value growth over 12m | +5% | +25% | +60% |
| Migration overlap | 10% | 25% | 80% |
| Peak read traffic | 1.3× | 1.8× | 3× |
| Hot-key skew | Similar to current | Rising | Severe hot shard |

All figures are **planning method placeholders**. Derive scenario probabilities, owners, triggers, and review dates from onboarding pipelines, campaign calendars, product roadmaps, and live telemetry.

### 13.5. Logical Key Growth Can Diverge from Resident Key Growth

Cutting TTL from 1 hour to 15 minutes can shrink resident keys even while logical keyspaces and QPS surge. Conversely, raising TTLs or adding regions grows resident counts with flat user counts. Forecasts must reflect planned **TTL/admission policies**.

### 13.6. Convert Forecasts into Action Lead Times

Suppose a shard sees:

```text
Current peak accounted memory: 60% maxmemory
Growth expected:              +7%/month (dataset bytes)
Required operating ceiling:   75% maxmemory under normal peak
Procurement + migration lead: 8 weeks
```

Ideal time until reaching 75% (all else constant):

\[
n=\frac{\ln(0{,}75/0{,}60)}{\ln(1{,}07)}
\approx3{,}3\text{ months}
\]

With nearly 2 months of lead time, **waiting until 75% hits is already too late**. Still, 75% is an illustrative trigger—factor in persistence/failover headroom and per-shard byte growth.

### 13.7. Re-Calibrate Forecasts Regularly

Review weekly/monthly:

```text
Actual resident bytes vs forecast
Actual key count / bytes per entry growth
Read/write QPS peaks
Hot set / TTL / eviction shifts
Shard imbalance
Replication and recovery headroom
Forecast error and upcoming changes
```

Recalibrate immediately after schema updates or large tenant onboardings rather than waiting for monthly reviews.

## 14. Sharding Redis and Uneven Bottlenecks

Adding shards raises aggregate RAM and throughput, yet never cures single-hot-key bottlenecks automatically or guarantees zero-downtime resharding.

### 14.1. Balance More Than Key Counts

| Per-Shard Metric | Why It Matters |
| --- | --- |
| Resident bytes | Prevents `maxmemory`/evictions |
| Read commands/s | Prevents hot-shard CPU/network limits |
| Write commands/s | Controls contention and replication lag |
| p95/p99 latency | Protects user experience |
| Big keys / top command patterns | Catches head-of-line blocking |
| Client pool / connection counts | Tracks socket pressure |
| Growth forecast | Detects shards filling unevenly early |

A shard holding 10% of keys yet 50% of traffic creates an outage while cluster-wide RAM sits half-empty.

### 14.2. Redis Cluster Hash Slots

Redis Cluster partitions keys across hash slots mapped to primaries. Hash tags intentionally co-locate keys onto one slot:

```text
{tenantA}:product:P42
{tenantA}:product:P43
```

Co-location enables multi-key atomic operations yet can **pin all of `tenantA`'s hot keys onto a single shard**. Use hash tags only when necessary and validated for traffic/byte skew.

### 14.3. Big Keys Do Not Auto-Split Across Shards

A 10 MiB Redis `STRING` still lives in **one key on one shard** regardless of cluster shard count. Sharding distributes keys; it does not shard huge objects. Consider:

- Trimming projections/payloads.
- Paginating or splitting domain content where consistency contracts allow.
- Enforcing single-entry size limits and admission filters.
- Measuring read amplification when splitting objects.

Splitting one object across keys complicates atomicity and invalidation; never split just to mask big-key alerts.

### 14.4. Adding Shards Requires a Resharding Plan

Scaling 3→5 primary shards entails:

- Migrating hash slots and keys.
- Temporary CPU/network/latency pressure.
- Client topology refresh and `MOVED`/`ASK` readiness.
- Full resyncs for new replicas.
- Memory headroom on both source and destination shards.
- Potential hot slots unaddressed by naive slot counts.

**Never assume resharding is free or zero-impact.** Test under mixed traffic with stop thresholds using supported Redis/provider resharding tools.

### 14.5. Cache Prefixes vs. Tenant Isolation

Key structure:

```text
data_caching:v4:productViews:<tenant>:<product>:<locale>
```

organizes schemas, **yet does not enforce security isolation alone**. Pair trusted tenant scoping, Redis ACLs/TLS, and app authorization. Account for memory overlap and invalidation rules whenever prefixes evolve.

### 14.6. Read Replicas Are Not Consistency-Free

Offloading reads to replicas spreads load, yet:

- Replication lag and failover affect freshness.
- Session/permission/stock-critical reads may still require primaries/origins.
- Replication network/CPU overhead climbs.
- Must track `sourceVersion`/lag and read-routing policies.

Never send reads to replicas blindly just to quiet high primary CPU alerts at the cost of correctness.

## 15. Multi-Tenant Capacity, Quotas, and Fairness

One noisy tenant can generate 80% of requests or 70% of resident bytes. Without guardrails on shared caches, large tenants evict other tenants' useful working sets.

### 15.1. Separate Quotas Across Three Cost Dimensions

1. **Data footprint quota:** approximate entries/bytes per tenant or cohort.
2. **Traffic quota:** requests/s, `GET`/`SET`, and origin fallback rates.
3. **Background maintenance quota:** refresh/warm/invalidation work.

Enforce quotas cleanly inside limiters without exporting high-cardinality per-tenant Prometheus labels by default; export metrics grouped by **bounded tier/cohort/outcome**.

### 15.2. Never Treat Key Prefixes as Physical Memory Quotas

A `tenantA:` prefix does not block Redis from accepting unbounded `SET`s. To enforce real memory caps:

- Apply app-side admission, TTL, and quotas.
- Dedicate isolated Redis pools/instances/namespaces when strict isolation is required.
- Cap writes/s and entry sizes.
- Run policy-based per-tenant accounting via events/estimates.
- Cap query-result combinations and negative caching.

In shared Redis Clusters, `maxmemory` does not enforce per-prefix byte quotas automatically.

### 15.3. Fairness and Eviction

Suppose:

```text
tenantE: 60% requests, 70% cache bytes
tenants A-D: combined 40% requests, 30% bytes
```

If `tenantE` churns long-tail keys, tenants A–D suffer rising misses. Track origin loads and API p99 by **bounded cohort**, reserving per-tenant drilldowns for ACL-protected offline analytics.

### 15.4. Isolation Can Justify Its Cost

Tenants carrying ultra-sensitive data or massive workloads may merit dedicated Redis pools/instances, trading off:

- Higher idle headroom cost and operational overhead.
- Independent ACL/backup/failover management.
- Smaller noisy-neighbor blast radius.
- Simpler cross-tenant proof (while keeping app authorization intact).

Base isolation decisions on SLOs, data classification, and operational cost—not raw tenant size alone.

### 15.5. Tenant ID Cardinality in Metrics

`cache_bytes{tenant_id="tenant-123"}` spawns unbounded series per tenant and risks leaking metadata. Better options:

- Export coarse `tenant_tier`/`plan` groups if useful.
- Store per-tenant accounting inside secured analytics stores.
- Drill down via redacted, retention-bounded sampled logs/traces.
- Keep detailed limiter counters internal rather than exposing every key/user as metric labels.

## 16. Optimize Before Buying RAM: Trim Uncacheable Waste

### 16.1. Drop Uncacheable or Low-Reuse Entries

Candidates to exclude:

- Unique free-text queries or random query params.
- Single-use user-specific responses.
- Oversized entries rarely read again.
- Duplicate keys caused by non-canonical serialization.
- Payloads bundling fields unused by the endpoint.
- Origin error fallbacks masquerading as negative `NOT_FOUND` markers.

When adding admission filters to skip wasteful entries, verify **correctness, latency, and origin load** afterward.

### 16.2. Cache Compact Projections, Not Full Domain Graphs

Store immutable endpoint DTOs rather than sprawling JPA entities and lazy graphs:

```java
public record ProductSummary(
    String id,
    String displayName,
    long sourceVersion,
    long updatedAtEpochMillis
) {}
```

Slimming payloads saves RAM, bandwidth, and serialization CPU—just ensure distinct endpoints requiring extra fields never silently consume incomplete projections bypassing origin correctness.

### 16.3. Separate Shared Data from Personalized Data

Public product metadata is shared, whereas pricing/permissions vary per tenant/user. Split public vs. scoped fragments when:

- Key/tenant/locale isolation holds strictly.
- Invalidation/versioning keeps both aligned.
- Composition prevents leaking private fragments.
- Authorization validates every cache hit.

Never use "public catalog data" as an excuse to share prices or permissions across tenants.

### 16.4. Compress Above Tested Thresholds

Compress only entries exceeding size thresholds with worthwhile savings. Measure:

```text
saved Redis bytes
saved network bytes
added CPU encode/decode
added latency p95/p99
decompression max-output safeguards
```

Compression isn't free; never compress tiny 100-byte values where CPU overhead exceeds RAM saved.

### 16.5. Match TTLs to Data Classification

```text
Public reference data: longer TTL if freshness allows
Product summary: medium TTL + event invalidation
User preferences: per-subject scoped TTL
Authorization/revocation: strict policy, source revision
Search result: short TTL, admission only if useful
```

These illustrate patterns, **not universal TTL constants**. Hard freshness and consistency contracts always come from business rules.

### 16.6. Never Wipe All Keys When Hitting Budget

`FLUSHALL` on shared Redis destroys sessions/locks/other regions and sparks DB stampedes. Instead use:

- Time-bounded prefix/namespace migrations.
- Scoped evictions with race guards where needed.
- Stricter admission/TTLs on **new keys**.
- Controlled lower hit rates within origin budgets.
- Planned RAM/shard expansion when working sets genuinely warrant it.

## 17. Per-Layer Scaling Playbooks

Never apply a single "scale cache" hammer to every symptom.

| Symptom | Primary Investigation | Possible Mitigations |
| --- | --- | --- |
| Redis `used_memory` near budget, rising evictions | Retained key/value bytes, TTLs, hot sets | Admission, class-based TTLs, add RAM/shards |
| High Redis p99 with low RAM usage | Hot shards, network, command CPU | Rebalance hot keys, reshard, client tuning |
| High Caffeine GC/RSS | Object sizes, allocations, entry counts | Weight/size budgets, DTO optimization |
| Origin QPS spikes on TTL expiry | Synchronized expiry waves, stampedes, loaders | Jitter, single-flight, global bulkheads |
| Rapid key growth without hit gains | Low-reuse/dynamic keys | Canonicalization, selective admission |
| Skewed per-tenant p99 | Noisy neighbors, hotspots | Cohort quotas / dedicated isolation |
| Replica lag | Write rates, replication links | Network/IO capacity, topology/read rules |
| Failover overloads DB | Origin budgets / cold L1 | Recovery gates, graceful degradation |
| Disk/RDB/AOF peaks | Persistence / COW | More headroom, scheduling/IO tuning |
| Metric series tracking key counts | High-cardinality labels | Fix instrumentation, not cache RAM |

### 17.1. Scale Up vs. Scale Out

**Scale up** node RAM/CPU:

- Preserves sharding topology.
- Hits physical/cost ceilings and larger per-node failure blast radius.
- May require restarts/failovers depending on provider.

**Scale out** Redis shards:

- Spreads keys and command throughput.
- Demands slot migrations, replica balancing, and client topology coordination.
- Single hot keys still bottleneck individual shards.
- Raises networking and operational complexity.

Never scale from one metric alone. Adding RAM fails to help CPU-bound nodes, and low average CPU hides insufficient failover RAM headroom.

### 17.2. Weighing Caffeine Near-Caches

Caffeine L1 trims Redis network trips yet introduces:

- Memory multiplied across all pods.
- Cold-start loads during autoscales/rollouts.
- Cross-pod invalidation complexity.
- Stale windows if L1 TTLs outrun freshness requirements.

Pod autoscaling models must include Redis QPS and origin reloads across rolling/cold pods, not app CPU alone.

### 17.3. Adding Origin Capacity Is Not Infinite

When L2 fills and hit rates drop, expanding DB connection pools temporarily masks issues before saturating DB IO/CPU. Fix key/TTL/eviction/admission root causes first while keeping origin protection intact.

### 17.4. Migration and Rollback Gates

For major capacity changes, define:

```text
Precondition: metrics baseline and source headroom
Canary: limited share / region
Ramp: controlled increment
Stop: p99/eviction/DB pool wait/lag breach
Rollback: old namespace/config compatibility
Postcheck: stable through TTL rotation and failover tests
```

A rollback requiring "wipe the entire cache" amplifies origin stress even further; ensure rollbacks never require full keyspace resets.

## 18. Example Caffeine Configuration per Cache Region

Pin Caffeine budgets where caches are instantiated rather than creating dynamic per-tenant cache names.

```java
package example.cache;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LocalCacheConfig {

    @Bean("localCacheManager")
    CacheManager localCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productViews", "referenceData");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(45))
            .recordStats());

        return manager;
    }
}
```

### 18.1. What This Configuration Does

- Registers two **fixed logical cache regions** instead of spawning caches per key.
- Applies a shared Caffeine policy across regions managed here.
- Enables Caffeine statistics.
- Bounds entries via Caffeine capacity controls.

**It does not automatically create Redis L2**, broadcast cross-JVM invalidations, or guarantee region-level heap ceilings. If regions need separate capacities/TTLs, configure distinct Caffeine caches explicitly or implement custom per-region registration.

### 18.2. Separate App Policy from Hard Freshness Bounds

A 45s TTL is illustrative. If product freshness enforces a 30s hard cap, 45s is **invalid without `sourceVersion`/authoritative freshness checks bounding effective age**. Never tune TTL upward solely for hit ratios.

### 18.3. Per-Cache Config vs. All-Cache Config

A `CaffeineCacheManager` sharing one `Caffeine` builder applies identical capacity/TTL across all registered names. Never assume `productViews` and `referenceData` automatically get tailored budgets; verify per-region registration and lifecycle explicitly.

### 18.4. Profile JVM Memory Directly

During tests, measure:

```text
cache estimatedSize
hits/misses/load/evictions
JVM heap live set
allocation rate
GC pause p99
container RSS
load source calls
```

Never multiply `estimatedSize() × avg JSON bytes` to certify heap adequacy.

## 19. Example `RedisCacheManager` with Per-Data-Class TTL and Namespace

`RedisCacheManager` supports region-specific TTLs and serialization depending on Spring Data Redis version. Typical setup:

```java
package example.cache;

import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class DistributedCacheConfig {

    @Bean("distributedCacheManager")
    CacheManager distributedCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues()
                .computePrefixWith(
                    cacheName -> "data_caching:v4:" + cacheName + "::");

        Map<String, RedisCacheConfiguration> byRegion = Map.of(
            "productViews",
                defaults.entryTtl(Duration.ofSeconds(45)),
            "referenceData",
                defaults.entryTtl(Duration.ofMinutes(10))
        );

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(byRegion)
            .disableCreateOnMissingCache()
            .build();
    }
}
```

### 19.1. Example Scope

Exact builder/method names can vary across Spring Boot/Spring Data Redis versions; compile and integration-test against your real BOM prior to production. This guide makes no claim of having compiled the snippet.

**Crucial note:** `RedisCacheConfiguration.defaultCacheConfig()` uses a **default value serializer determined by Spring Data Redis version/config**, which may default to JDK serialization. This snippet demonstrates **fixed TTLs, prefixes, and regions only**; it is **not a production-safe serializer configuration**. For untrusted or versioned payloads, explicitly configure typed DTO/approved serializers and schema validation (or `RedisTemplate<byte[]>` + typed codecs) before deploying.

### 19.2. TTLs Do Not Make Memory Budgets Exact Automatically

Redis eviction/`maxmemory`, rollout duplicate keys, replica copies, and allocators dictate real RAM usage. A 45s TTL is a **retention policy on new fills**, not an instant purge command or retroactive trim on pre-existing entries.

### 19.3. Fixed Cache Names Prevent Uncontrolled Growth

`disableCreateOnMissingCache()` (where supported) stops arbitrary cache creation at runtime. It blocks patterns like `cacheName = "productViews:" + tenantId` from spawning thousands of cache regions and meters, though individual **keys** inside each region still require explicit tenant/resource scoping.

### 19.4. Per-Region TTLs Do Not Solve Invalidation

If the DB commits product `v8`, a `v7` Redis key can stay alive for up to 45s. Strict freshness requires explicit invalidation, versioned keys, or transaction-aware logic; never assume "has a TTL" means DB-consistent.

### 19.5. Distinguish Key Prefixes from Redis Cluster Hash Slotting

Prefix `data_caching:v4:productViews::` neither balances hash slots nor enforces memory quotas. Design hash tags deliberately around multi-key operations and shard balance rather than blindly wrapping `{tenantId}` into every key.

## 20. Managing Capacity with Feature Flags and Admission

Not every growth challenge requires schema changes or new nodes. Selective admission and hot-set policies handle many cases cleanly.

### 20.1. Admission Filters for Low-Reuse Data

Suppose public search sees:

```text
1 million distinct queries/day
Top 5,000 repeated queries = 70% of requests
Long tail queries rarely repeated
```

Caching every query for 10 minutes fills RAM with cold junk. Alternatives:

- Admit only canonicalized queries showing confirmed reuse.
- Assign shorter TTLs to long-tail tiers where product contracts allow.
- Cap max cached query-result byte sizes.
- Precompute/cache only popular common summaries.
- Isolate search regions/quotas from core catalog regions.

**Test thoroughly**: overly strict admission can push QPS straight onto origins and increase failover fragility.

### 20.2. Never Inflate Admission Hit Rates by Manipulating the Denominator

Bypassing caches for 60% of low-reuse traffic might yield "99% hit rate on cached traffic," yet misrepresents **total API origin avoidance**. Always measure:

```text
total logical requests
cache-eligible reads
cache-bypass reads
cache hit/miss for eligible subset
actual origin loads
```

### 20.3. Enforce Max-Single-Entry Byte Caps

A 5 MiB payload in Redis/Caffeine drags network and GC tails even when hot. Bound entries per data class:

```text
product summary: e.g. 32 KiB serialized
search page: e.g. 256 KiB serialized
reference data: measured limit
```

Numbers are **illustrative**, not universal rules. Above thresholds, either serve directly without caching or redesign compact projections/pagination—never truncate JSON blindly into broken schemas.

### 20.4. Separate Feature Flag Concerns

Useful toggles:

```text
enable_cache_reads
enable_cache_writes
enable_background_warm
cache_admission_policy_version
source_load_budget
```

**Never flip switches blindly** if doing so alters application contracts. Disabling cache reads drives origin QPS steeply upward; confirm origin protection and API guarantees first.

### 20.5. Keep Warmers from Starving Foreground Origins

Cleanup or preload tasks trying to manage memory/cold regions can flood Redis or the DB with reads/writes. Enforce:

- **Cluster-wide** background quotas, not multiplied by pod count.
- Bounded queues, deadlines, and cancellation.
- Auto-pause when origin/Redis p99 rises.
- Capped retries to prevent post-recovery storms.
- Distinct metrics for warm tasks accepted/completed/rejected.

## 21. Capacity Dashboards and Alerting

### 21.1. A Practical Operations Dashboard

| Panel | Metric/Signal | Meaning |
| --- | --- | --- |
| Resident keys | Caffeine `estimatedSize`, Redis keyspace counters | Count growth |
| Value sizes | Sampled bytes/key p50/p95/p99 | Payload schema bloat |
| Redis memory | `used_memory`, RSS, `maxmemory`, evictions | RAM and allocator state |
| Redis per-shard | Bytes, ops/s, latency | Shard imbalance |
| Redis network | Inbound/outbound bytes/s | Bandwidth and replication |
| Redis HA | Replica lag, failover events, sync bytes | Recovery risk |
| Persistence | RDB/AOF durations, IO/errors, COW peaks | Disk/memory spikes |
| Caffeine | Hits/misses/evictions/loads, estimated entries | Local working set |
| JVM | Heap/RSS, GC pauses, allocation rates | Local pod memory |
| Origin | Origin calls/s, DB p99/pool waits | Cache miss impact |
| API | p50/p95/p99, errors, 503/rejections | User SLO |
| Background | Warm/refresh queues, concurrency | Competing background load |
| Correctness | Stale/version mismatches, bad data, auth errors | Data safety |
| Forecast | Actual vs. projected bytes and growth | Procurement/scaling trigger |

**Never use per-key Prometheus labels.** Bound labels to `cache_name`/`tier`/`operation`/`outcome`/`shard`. Analyze hot keys using ACL-protected sampled traces/top-K analytics with retention bounds.

### 21.2. Alert on Growth Velocity and Time-to-Ceiling

Never alert solely on `used_memory > 90%`. Track:

- Daily byte growth rates across multiple windows.
- Time until safe headroom exhausts.
- Correlations between eviction rates and origin miss loads.
- Single-shard saturation even when cluster RAM totals look low.
- Replica lag and persistence/failover reserves.

Linear projection:

\[
T_{\text{until limit}}
\approx\frac{M_{\text{safe limit}}-M_{\text{current}}}
{\text{observed growth bytes/day}}
\]

Valid only during steady positive growth with clean baseline windows; use scenario models for seasonality or planned migrations.

### 21.3. Responsible Alert Triggers

```text
Trigger A:
  Forecast to safe memory ceiling < provisioning lead time + buffer

Trigger B:
  One shard eviction rate sustained and origin QPS trending upward

Trigger C:
  Container RSS + GC p99 exceed SLO during warm/hot shift

Trigger D:
  Replica lag/failover headroom outside tested envelope
```

Derive numeric limits from real hardware, providers, and SLOs rather than blindly turning example 70/80/90% thresholds into rigid mandates.

### 21.4. Never Alert per Cache Key

`cache_memory_bytes{cache_key="..."}` is an anti-pattern spawning millions of series and leaking resource IDs. To hunt big keys, use **authorized, bounded sampling** rather than scanning live Redis continuously.

### 21.5. Telemetry Needs Capacity Too

Caches hold millions of keys, yet metrics only need dozens or hundreds of bounded region/tier combinations. If custom instrumentation embeds tenant or key strings in region names, monitoring backends fail before Redis does. Watch active series counts, scrape/ingest errors, and telemetry backend memory.

## 22. Anchor Metrics to User/Origin Impact, Not Utilization Alone

Running a shard at 75% memory can be totally fine when:

- Evictions stay low.
- Hot working sets stay resident.
- API p99 and origin QPS remain healthy.
- Failover/persistence headroom holds.
- Forecasts allow ample lead time.

Conversely, 50% memory becomes critical if one hot key saturates shard CPU or NIC bandwidth:

```text
Memory utilization
    + Key/value growth rate
    + Miss/eviction impact
    + Origin load and API latency
    + Failover/persistence envelope
    = Actionable capacity signal
```

### 22.1. Utilization vs. Saturation

`used_memory/maxmemory` reflects memory utilization. Saturation shows up through:

- Redis command queues/latency spikes.
- DB pool waits and HTTP timeouts.
- JVM GC p99/allocation pressure.
- Packet drops/network saturation.
- Disk snapshot backlogs.

Never make scaling decisions from memory utilization without inspecting saturation signals.

### 22.2. Error Budgets and Correctness

A capacity plan passes only if:

- API p95/p99/error SLOs hold.
- Origin sustainable QPS preserves headroom.
- TTL/hard freshness rules hold.
- Zero cross-tenant or authorization leaks occur.
- Post-failure recovery stays tested.

High cache hit rates serving stale `ALLOW` grants or wrong checkout prices **never count as success**.

### 22.3. Aggregate Metrics Do Not Replace Per-Region Views

Rising Redis `evicted_keys` alone cannot tell whether `productViews` or `sessions` triggered pressure on a shared server. Separate app-level metrics by fixed region and correlate against per-node Redis metrics.

### 22.4. Keep Metric Labels Bounded

Good:

```text
cache_lookup_total{cache_name="productViews",tier="redis",outcome="miss"}
redis_node_memory_used_bytes{node="redis-03"}
```

Bad:

```text
cache_lookup_total{cache_key="tenantA:P42",user_id="U123",...}
```

Handle tenant-specific diagnostics through secured analytics or coarse cohort tags—never export every user or key as a metric time series.

## 23. Capacity Load Testing: Choose Realistic Workloads

Benchmarking 1,000 pre-warmed 1 KiB hot keys proves almost nothing about 12 million keys with a heavy tail.

### 23.1. Distributions to Simulate

- Empirical/Zipf-like hot keys paired with a realistic long tail.
- Real serialized payload size distributions and size-popularity correlations.
- True keyspace cardinality and tenant/locale/query variants.
- Representative read/write/invalidation/refresh mixes.
- Diurnal bursts and rotating hot sets.
- Cold starts, steady states, rolling restarts, and replica failovers.
- Synchronized TTL expiry waves and memory eviction.

### 23.2. Separate Measurement Windows

Isolate:

```text
Cold start
Warm-up
Steady state
Capacity ramp
Peak burst
Long soak (through multiple TTL cycles)
Failure + recovery
```

Never lump cold-start p99 and steady-state p99 into a single blurred average.

### 23.3. Offered vs. Achieved RPS

Use open-loop arrival generators when measuring capacity under traffic arriving independently of response latency. Record **target/achieved RPS, dropped scheduled requests, timeouts/errors, and generator CPU/network**.

Closed-loop drivers throttle arrival rates automatically as APIs slow down, hiding delays via **coordinated omission**; never certify capacity from successful completions alone.

### 23.4. Avoid 100% Cache-Hit Fixtures

Real growth tests must include:

- Hot-set reuse.
- Cold long-tail churn.
- Continuous new keys/s.
- Heavy-tail large payloads.
- Live writes and invalidations.
- Periodic TTL expirations.
- Injected origin errors.

### 23.5. Test Failover Origin Headroom

Simulate controlled Redis L2 outages and cold L1 starts:

- Origin gates stop overloads.
- APIs fail or degrade strictly per data-class rules.
- Warm/refresh tasks never starve foreground origin traffic.
- Authorization checks never disable themselves to save availability.
- Recovery p99 and origin QPS settle back inside safe bounds.

Never run destructive fault tests against shared production Redis or databases.

## 24. Capacity & Growth Experiment Matrix

| Scenario | Variable Changed | Pass Metrics/Criteria |
| --- | --- | --- |
| Base steady | Current dataset and hot set | API p99 / hit rate / origin QPS |
| +50% distinct keys | Larger long tail | Eviction and origin trends |
| +50% mean value bytes | DTO schema growth | Memory/GC/bandwidth |
| Larger p99 payloads | Heavy-tail values | Redis/client p99, buffers |
| Hot keys grow larger | Size–popularity correlation | Network/heap hotspots |
| 3→5 shards | Redis slot migration | Balance, resharding latency |
| One primary down | Failover | RTO, lag, origin spike |
| One AZ unavailable | Failure-domain topology | Surviving capacity |
| 12→24 JVM pods | Rolling cold L1 | Redis QPS / DB headroom |
| TTL wave | Synchronized expiry | Miss storm/retries/DB load |
| TTL jitter | Staggered expiry | Peak miss QPS drops per policy |
| 2× writes | Invalidation/replication | Redis write CPU / lag |
| Dual namespace | `v3`/`v4` overlap | Peak memory and backfill load |
| Big-key load | Rare oversized payloads | Command latency / p99 |
| Search tail churn | Unique query keys/s | Admission effectiveness |
| Multi-tenant skew | One cohort expands | Fairness and quotas |
| Compression on/off | Network vs. CPU | Bytes saved vs. p99/CPU |
| Warm-up 0→target | Background load ramp | Origin budget stays intact |
| Redis `maxmemory` pressure | Controlled dataset growth | Eviction and origin cost |
| Origin slowdown | Inject DB p99 | Queue/bulkhead/fallback behavior |
| Long soak | Hours/days across multiple TTLs | Leaks and fragmentation |
| Telemetry stress | More keys, fixed metrics | Active series remain bounded |

**Every experiment requires a baseline, reproducible workload seed, SLOs, stop conditions, and rollback plan.** Never alter multiple parameters at once and guess why p99 moved.

## 25. Complete Worked Example: Scaling Redis from 5M to 11.26M Keys

A company forecasts product cache growth:

```text
Current resident entries, all primary shards:  5,000,000
Monthly growth of resident keys:                7%
Expected keys in 12 months:                    ~11,260,000

Current mean value bytes:                       1,536
12-month projected mean value bytes:            2,458
Mean key bytes:                                 64
Assumed Redis entry overhead (planning only):   200

Redis primary shards:                            3
One replica per primary shard:                   yes
Illustrative memory-envelope factor:            1.25
Illustrative v3/v4 migration overlap:            +25%
```

### 25.1. Current State

Bytes per key:

```text
1536 + 64 + 200 = 1,800 bytes/key
```

Total primary dataset:

\[
M_{\text{now,primary}} =
5{,}000{,}000\times1{,}800
=9{,}000{,}000{,}000\text{ bytes}
\]

Or roughly **8.38 GiB**. One replica per primary brings total stored datasets (primaries + replicas) to **~16.76 GiB**. With a 1.25 planning envelope factor for RSS/allocations, estimated total footprint is **20.95 GiB**.

### 25.2. After 12 Months

With mean values climbing to ~2,458 bytes:

```text
Projected bytes/key = 2458 + 64 + 200 = 2,722
Projected primary dataset bytes =
    11,260,000 × 2,722 = 30,649,720,000 bytes
≈ 28.54 GiB primary dataset
```

With one replica per primary:

```text
Across primaries + replicas ≈ 57.09 GiB dataset
Memory-envelope factor ×1.25 ≈ 71.36 GiB
With an additional +25% migration overlap ≈ 89.20 GiB
```

**This is an illustrative calculation**, not a measured live Redis forecast. Calibrate envelope and overlap factors empirically, avoiding double-counting the same overhead; in this scenario they represent **two independent drivers**: allocator/process headroom and schema migration copies.

### 25.3. How Much RAM per Node?

Across 3 primaries + 3 replicas assuming **even byte spread**:

```text
89.20 GiB / 6 nodes ≈ 14.87 GiB per node
```

That estimates total migration-time envelope per node, **not directly a valid `maxmemory` setting or minimum host RAM**. Still add reserves for OS, RDB/AOF COW, replication sync, client buffers, failures/repairs, and bursts aligned with placement topology. Pick host physical RAM from per-node tests and HA rules rather than dividing totals blindly when skew exists.

### 25.4. Traffic Growth Matters Equally

Suppose in 12 months:

```text
Cacheable read requests/s at peak: 8,000
Effective source avoidance:       92%
Direct source requests/s:         120
Reserved headroom:               120
```

Potential misses:

\[
8{,}000(1-0{,}92)=640/s
\]

Assuming one unbatched origin read per miss:

```text
Expected origin demand including direct = 640 + 120 = 760/s
Sustainable origin capacity needed with reserve = 760 + 120 = 880/s
```

Yet during a Redis outage dropping effective hits to 50%:

```text
8,000 × (1 - 0.50) = 4,000 potential miss reads/s
```

Hence capacity plans require origin protection and degraded policies—**never buy Redis RAM and assume the origin is safe automatically**.

### 25.5. Executing the Plan

Actionable roadmap:

1. **Measure baseline**: sample memory per entry, real size distributions, growth rates, and hot-set byte shares.
2. **Eliminate accidental bloat**: canonicalize keys, block low-reuse query pollution, isolate cache regions.
3. **Set action triggers**: initiate scaling once forecasts breach safe ceilings within `lead time + buffer`.
4. **Stress-test memory pressure** on realistic datasets/topologies to calibrate the 1.25 envelope factor.
5. **Rehearse 3→5 shards** with replicas in staging, capturing resharding traffic and API p99.
6. **Budget schema migration overlap**; never roll out dual namespaces blind to peak RAM.
7. **Run failure drills**: lost primary/node, replica lag, cold Caffeine pods, DB origin gates.
8. **Cap warm/retry loads** and design rollbacks avoiding full cache wipes.
9. **Compare actuals vs. forecasts weekly**, updating models whenever schemas or tenant mixes shift.

### 25.6. Pick the Right Optimization Point

If the high-value hot set is only 150,000 keys and the rest rarely hits again, buying RAM for 11 million keys **may not be cost-effective**. Admission/TTL/working-set tuning can cut resident sizes sharply with minimal origin QPS rise. Validate via measurement and A/B experiments.

## 26. Express Capacity Estimators as Testable Code

Never bury capacity math inside unreviewed spreadsheets. Encoding models in tests surfaces every assumption transparently.

### 26.1. Java Record Capturing Assumptions

```java
package example.capacity;

public record CapacityInputs(
    long residentKeys,
    long meanValueBytes,
    long meanKeyBytes,
    long overheadBytesPerKey,
    int numberOfCopies,
    double processEnvelopeFactor,
    double migrationOverlapFraction
) {
    public CapacityInputs {
        if (residentKeys < 0 || meanValueBytes < 0
                || meanKeyBytes < 0 || overheadBytesPerKey < 0
                || numberOfCopies < 1
                || !Double.isFinite(processEnvelopeFactor)
                || processEnvelopeFactor < 1.0
                || !Double.isFinite(migrationOverlapFraction)
                || migrationOverlapFraction < 0.0) {
            throw new IllegalArgumentException("invalid capacity inputs");
        }
    }
}
```

### 26.2. Bytes/GiB Estimator

```java
package example.capacity;

public final class CapacityEstimator {
    private static final double BYTES_PER_GIB = 1024.0 * 1024 * 1024;

    private CapacityEstimator() {}

    public static double estimatedClusterBytes(CapacityInputs in) {
        double bytesPerKey =
            (double) in.meanValueBytes()
            + in.meanKeyBytes()
            + in.overheadBytesPerKey();

        double estimate = (double) in.residentKeys()
            * bytesPerKey
            * in.numberOfCopies()
            * in.processEnvelopeFactor()
            * (1.0 + in.migrationOverlapFraction());

        if (!Double.isFinite(estimate)) {
            throw new IllegalArgumentException("capacity estimate overflow");
        }
        return estimate;
    }

    public static double estimatedClusterGiB(CapacityInputs in) {
        return estimatedClusterBytes(in) / BYTES_PER_GIB;
    }

    public static double projectedResidentKeys(
            long now, double monthlyGrowth, int months) {
        if (now < 0 || months < 0
                || !Double.isFinite(monthlyGrowth)
                || monthlyGrowth <= -1.0) {
            throw new IllegalArgumentException("invalid growth inputs");
        }
        double result = now * Math.pow(1.0 + monthlyGrowth, months);
        if (!Double.isFinite(result)) {
            throw new IllegalArgumentException("forecast overflow");
        }
        return result;
    }
}
```

The model uses `double` for **estimation** rather than exact byte accounting. For huge integers or billing math, choose exact arithmetic and rounding; never mistake extra decimal places for real-world certainty.

### 26.3. JUnit Tests Verifying Math and Assumptions

```java
package example.capacity;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CapacityEstimatorTest {
    @Test
    void estimatesTodayClusterEnvelope() {
        var inputs = new CapacityInputs(
            5_000_000L, 1536L, 64L, 200L,
            2, 1.25, 0.0
        );

        // 5M * 1800 bytes * 2 copies * 1.25
        assertEquals(22_500_000_000.0,
            CapacityEstimator.estimatedClusterBytes(inputs),
            1.0);
    }

    @Test
    void estimatesMigrationPeakAsSeparateFactor() {
        var inputs = new CapacityInputs(
            11_260_000L, 2458L, 64L, 200L,
            2, 1.25, 0.25
        );

        assertEquals(89.2,
            CapacityEstimator.estimatedClusterGiB(inputs),
            0.2);
    }

    @Test
    void projectsKeyGrowthWithMonthCount() {
        double result = CapacityEstimator.projectedResidentKeys(
            5_000_000L, 0.07, 12);
        assertEquals(11_260_000.0, result, 20_000.0);
    }

    @Test
    void rejectsInvalidFactor() {
        assertThrows(IllegalArgumentException.class,
            () -> new CapacityInputs(
                1, 1, 1, 1, 2, Double.NaN, 0));
    }
}
```

**Do not run tests while authoring this documentation.** Code serves as a learning example to compile/run against the project's Java/JUnit versions; STEP 4 authors content only without replacing the Build/QA pipeline.

### 26.4. What Estimators Miss

- p99/huge-key tails and per-shard skew.
- Workload-driven allocator/COW/replication buffers.
- Exact `maxmemory` and persistence semantics.
- Network/command rates and hot-key contention.
- Caffeine JVM allocations, GC, and rolling pods.
- Origin fallback capacity and hard freshness contracts.

Pair estimators with **empirical measurements and scenario tests** rather than trusting one GiB figure as final truth.

## 27. Phased Operations Plan Across Growth Stages

### 27.1. Green Stage: Ample Headroom

Operations team:

- Captures baselines and historical growth curves.
- Standardizes keys, serialization, and TTLs.
- Enables bounded metrics and validates dashboards.
- Periodically tests capacity and origin budgets.
- Maintains 3/6/12-month forecasts and lead times.

Never wait for an outage before discovering how many bytes a Redis value consumes.

### 27.2. Watch Stage: Forecast Approaching Safe Envelope

- Pinpoint tenant/content/schema drivers.
- Measure latest p95/p99 and mean resident bytes.
- A/B test admission/TTL or compact projection optimizations.
- Plan memory/shard upgrades and failover headroom.
- Schedule resharding/migration canaries.

**Watch thresholds rely on lead time to act**, not a naive blanket 70% RAM threshold.

### 27.3. Critical Stage: Evictions, Origin QPS, or p99 Impacted

- Throttle/pause background warming and refreshes.
- Engage origin bulkheads/throttling per API contracts.
- Toggle feature flags curbing unbounded low-reuse key creation.
- Execute pre-tested scaling/resharding plans.
- Keep freshness and authorization checks intact.
- Document incident timelines and step-by-step effects.

Never hit `FLUSHALL` or relax hard TTLs to "buy time" if doing so breaks correctness or triggers stampedes.

### 27.4. Recovery Stage: Capacity Expanded

- Verify updated per-shard key and byte balance.
- Confirm Redis p99, evictions, and origin calls stabilize down.
- Observe through full TTL rotations and representative traffic peaks.
- Re-verify replica lag, persistence, and failover budgets.
- Update cost models, dashboards, and forecast assumptions.

Every capacity change requires **explicit exit criteria**, not simply "deploy succeeded."

## 28. 15-Step Runbook When Cache Growth Exceeds Forecasts

**Step 1 — Confirm the symptom.** Are memory/RSS/evictions rising, Redis p99 spiking, origin calls climbing, or only a metric shifting? Inspect API SLOs to check user impact.

**Step 2 — Isolate region and shard.** Compare memory/traffic per shard/node, cache region, and tenant cohort; avoid assuming the whole cluster is full when one hot shard bottlenecks.

**Step 3 — Check baselines and recent changes.** Was there a serializer release, `v4` schema, longer TTL, new query parameters, tenant onboarding, or promo campaign?

**Step 4 — Classify the growth driver.** Rising `resident keys`, `mean bytes/key`, `bytes/request`, replication copies, allocator RSS, or COW/persistence peaks? Each demands a distinct fix.

**Step 5 — Check origin health.** Origin sustainable reads/s, pool wait, p99, direct load, and burst headroom. Rising cache evictions can soon overwhelm the origin.

**Step 6 — Protect correctness and security.** Never disable tenant isolation or authz; never stretch hard TTLs on sensitive data. Inspect `sourceVersion`/invalidations if staleness complaints appear.

**Step 7 — Stop amplification.** Pause/cut warming/refreshes, check retries, origin bulkheads, and stampedes. Confirm background quotas apply cluster-wide.

**Step 8 — Check abnormal key cardinality.** Uncanonicalized query params, timestamps/randomness in keys, dynamic region names, or lingering `v3`/`v4` overlap.

**Step 9 — Sample big keys and sizes.** With authorization and frequency/concurrency limits—avoid `KEYS *` or continuous full Redis scans. Measure serialized bytes and real memory.

**Step 10 — Apply safe load reductions.** Low-reuse admission/TTLs, compact projections, max-entry caps, or isolating noisy tenants; model impacts on origin load and freshness.

**Step 11 — Expand capacity if justified.** Scale node RAM/CPU, scale out shards, or isolate workloads by blast radius; plan resharding/failover and replicas carefully.

**Step 12 — Canary with guards.** Watch per-shard memory, Redis p99, origin QPS, API p99, replica lag, and errors behind kill switches and stop thresholds.

**Step 13 — Watch temporary memory peaks.** Dual-namespace migrations, persistence forks/COW, full resyncs, and rolling pods can peak after the canary appears settled.

**Step 14 — Verify across TTL cycles and peak traffic.** Did evictions fall? Did origin calls and API p99 recover? Does failover headroom hold? Are values correct?

**Step 15 — Update forecasts and run postmortems.** Adjust bytes/key, growth curves, lead times, budgets, ownership, alerts, and tests. Never leave flawed forecasting models untouched.

### 28.1. When Capacity Cannot Be Added Immediately

While awaiting provisioning:

- Halt low-priority background preloads/refreshes.
- Curb admission into low-value/heavy-tail caches if origin headroom permits.
- Throttle runaway traffic endpoints or apply business-policy quotas.
- Shed load / return controlled errors to protect the DB if misses exceed capacity.
- Leverage valid Caffeine hot entries within TTL/hard freshness contracts.
- Never wipe all Redis keys or refresh everything simultaneously.

**Pick actions grounded in traffic and correctness**, rather than blindly disabling cache reads and dumping 100% load onto the DB.

### 28.2. When RSS Exceeds `used_memory`

Inspect:

- Allocator fragmentation/retention.
- RDB/AOF/COW peaks.
- Replication backlogs and output buffers.
- Client/network buffers.
- OS/kernel memory and container limits.

Do not declare a "memory leak" solely because RSS fails to shrink instantly post-eviction—nor ignore persistent RSS climbing; investigate via profilers, Redis memory reports, and long soaks.

### 28.3. When One Hot Shard Hits 100% CPU While Others Sit Idle

- Inspect command mixes, big keys, hash tags, and key popularity.
- Check whether data modeling pins a hot tenant's keys onto one slot.
- Shield clients with deadlines and backpressure.
- Evaluate key/model splits or resharding without breaking atomicity/consistency.

**Adding shards without redistributing hot keys/slots** rarely cures hot-shard CPU bottlenecks.

### 28.4. When Memory Jumps Right After a Schema Rollout

- Inspect `v3`/`v4` namespace overlap.
- Compare byte distributions/JSON fields across schemas.
- Check Caffeine L1 duplication and app GC.
- Confirm `v3` TTLs and cleanup schedules.
- Roll back using compatible namespaces/configs—never `FLUSHALL` shared Redis.

### 28.5. When Should You Escalate to a Security Incident?

If sudden keyspace/big-key expansion stems from compromised Redis accounts, cross-tenant probing, payload poisoning, or data exfiltration, hand over to the security incident process alongside logs/audits and containment. Never assume every memory spike is an attack either; gather evidence first.

## 29. Capacity Planning Checklists Before Production and Growth Events

### 29.1. Data & Workload

- [ ] Possible/unique/resident/hot keys quantified per time window?
- [ ] Serializers, key schemas, and tenant/locale/version scopes locked?
- [ ] Mean/p50/p90/p99/p99.9 key/value bytes measured from real samples, not a single point?
- [ ] Popularity–size–tenant correlations preserved in benchmarks?
- [ ] One-hit-wonder ratio and admission rules determined?
- [ ] Query-parameter and schema-migration overlap growth accounted for?
- [ ] TTL, invalidation, negative caching, and hard freshness defined?
- [ ] 3/6/12-month optimistic/base/stress forecasts documented?

### 29.2. Redis

- [ ] Real per-shard accounted memory, RSS, and `maxmemory` measured?
- [ ] Primary dataset separated from replica copies?
- [ ] Allocator/fragmentation, persistence COW, and buffers budgeted?
- [ ] Node/AZ loss and full-resync headroom calculated?
- [ ] Redis p99, command rates, network bandwidth, and replica lag monitored alongside RAM?
- [ ] Hot shards, big keys, and Redis Cluster hash tags audited?
- [ ] `maxmemory` eviction and TTL semantics verified against target Redis version?
- [ ] Resharding/scale-out canary and rollback plans ready?
- [ ] Redis ACLs, key namespaces, and credentials restricted?

### 29.3. Caffeine & JVM

- [ ] Cache regions fixed to a bounded set?
- [ ] `maximumSize`/`maximumWeight` aligned to operational goals?
- [ ] Real retained object footprints and container RSS measured?
- [ ] Stats enabled and hits/evictions/GC tracked?
- [ ] Hot-set shifts, churn, and long soaks tested?
- [ ] Cold L1 × replica count modeled for autoscale/rollout events?
- [ ] Cross-node invalidation and freshness policies verified?

### 29.4. Origin & Reliability

- [ ] Sustainable origin calls/s, DB pool waits, and query p99 measured?
- [ ] Direct reads, retries, refresh/warm budgets, and reserves included?
- [ ] Global origin bulkhead/rate budgets and bounded queues enforced?
- [ ] Redis outages and multi-JVM cold starts tested?
- [ ] TTL waves, versioned stale-fill races, and replica lag tested?
- [ ] Fail-open/stale/fail-closed rules defined per data class?
- [ ] Kill switches and staged recovery ready?

### 29.5. Operations & Observability

- [ ] Per-region/shard and origin-impact dashboards/alerts configured?
- [ ] High-cardinality per-key/user/tenant Prometheus labels blocked?
- [ ] Alert triggers tied to forecast time-to-ceiling and lead time?
- [ ] Dual namespaces, persistence, and rollout overlap peaks budgeted?
- [ ] Runbooks, owners, canary gates, stop conditions, and rollbacks documented?
- [ ] Reproducible test reports capture workload seeds, fixtures, and environments?
- [ ] Scheduled forecast updates post-release, schema change, or large onboarding?

All-green checklists still **cannot substitute for representative load tests**. Replace every illustrative size, spec, TTL, and threshold with empirical measurements from your real system.

## 30. Practice Exercise: Designing a 12-Month Plan for a SaaS Catalog

### 30.1. Prompt

An application runs:

```text
Spring Boot: 12 JVMs, peak autoscale to 24
Caffeine L1: maximumSize=20k productViews per JVM
Redis L2: 3 primaries, 1 replica per primary
PostgreSQL source: sustainable 1,200 reads/s

Resident Redis keys now: 5,000,000
Monthly key growth: 7%
Current value mean: 1536 bytes
Mean key bytes: 64
Overhead assumption: 200 bytes/key
Value mean 12m: 2458 bytes

Current cacheable traffic: 4,000 reads/s
Projected peak traffic 12m: 8,000 reads/s
Effective source avoidance target: 92%
Expected schema v3→v4 migration with overlap
```

These figures represent a **hypothetical problem statement**, not a recommended production setup.

### 30.2. Tasks

1. List cache regions, key schemas, TTLs, and tenant/data-class scopes.
2. Forecast `K_3`, `K_6`, and `K_12`, noting model assumptions and uncertainty.
3. Calculate current and 12-month primary dataset memory in bytes → GiB.
4. Compute replicas, allocator envelopes, independent migration overlap, and per-node estimates.
5. Demonstrate why setting Redis `maxmemory` merely to `aggregate bytes / 6` fails.
6. Propose per-shard headroom, OS/persistence/failover budgets with explicit assumptions.
7. Project peak origin loads at 92% hits and if hits fall to 50%.
8. Build conservative/base/stress scenarios covering payload growth and traffic skew.
9. Size request-weighted bytes/hit and peak network bandwidth.
10. Test Caffeine heap/GC across 12→24 cold-L1 JVMs.
11. Design a canary resharding/scale-up plan with metrics and stop conditions.
12. Propose admission rules for low-reuse searches and oversized DTOs.
13. Enforce hard freshness and origin version guards for prices/permissions.
14. Establish a **cluster-wide** origin warm quota rather than per-pod quotas.
15. Specify dashboards with bounded labels and time-to-ceiling alerts.
16. Run synthetic workloads featuring realistic hot sets, long tails, sizes, and write churn.
17. Test Redis failover, TTL waves, long soaks, and `v3`/`v4` dual-namespace peaks.
18. Deliver an evidence-backed decision: optimize, scale up, scale out, or isolate workloads.

### 30.3. Operations Proposal Template

```text
Decision record: Cache capacity DATA_CACHING / 12 months

Observed baseline:
  resident keys:
  bytes/entry mean and p99:
  Redis used_memory/RSS and per-shard max:
  Caffeine entries/heap/GC per pod:
  API p99, Redis p99, origin calls/s:

Growth assumptions:
  key monthly growth + confidence:
  value-size growth by schema:
  tenant/cohort growth:
  burst and hot-shard skew:
  migration overlap:

Scenarios:
  conservative:
  base:
  stress:
  per-node safe RAM and headroom:
  time to capacity ceiling:

Choices:
  reduce low-reuse cache entries:
  optimize DTO/value size:
  alter TTL within freshness contract:
  scale memory or shards:
  isolate tenant/region:

Availability/correctness:
  one-node failure:
  Redis L2 outage + cold L1:
  max origin calls/s:
  source load gate:
  stale/version/permission guarantees:

Execution:
  canary:
  owner:
  trigger:
  stop criteria:
  rollback:
  verification through TTL cycle:
```

### 30.4. Acceptance Criteria

| Criterion | PASS Condition |
| --- | --- |
| Units | Never mix GB/GiB or bytes/entries/RSS |
| Forecasts | Covers 3/6/12m with scenarios and lead times |
| Data sizes | Mean and tail percentiles from valid samples |
| Resident working set | Separates hot set from low-reuse tail |
| Redis | Clear dataset/replicas/fragmentation/per-shard budgets |
| Caffeine | Weight/size distinguished from JVM heap/RSS |
| Traffic | Throughput/bandwidth/concurrency sized |
| Origin | Miss storms bounded within sustainable origin budgets |
| Failover | Recovery/replica lag/cold L1 tested |
| TTL | Hard freshness never violated |
| Security | Tenant/authz never traded for RAM savings |
| Scaling | Canary/reshard/rollback without shared `FLUSHALL` |
| Observability | Bounded metric labels; alerts tied to origin impact |
| Verification | Load/soak/chaos suites pass across multiple TTL cycles |

### 30.5. A Vital Counter-Question

A learner might conclude "just buy another 80 GiB of Redis." Challenge that conclusion with:

> Out of those 11.26 million resident keys, how many are **actually read again before their TTL expires**, and how many origin reads does expanding capacity truly prevent?

If only a small subset sees reuse, smaller capacity paired with admission/payload tuning wins on cost and efficiency. Yet if the genuine hot working set is huge, origins are costly, and failover headroom demands space, scaling memory/shards is warranted. **Ground decisions in cache effectiveness and SLOs**, not raw key counts.

## 31. Common Operational Mistakes

**Mistake 1: "Redis still has 30% free RAM so everything is safe."** Hot-shard CPU/network, client pools, replica lag, or origin budgets may already be saturated.

**Mistake 2: "`used_memory` equals Redis process RSS."** Allocator fragmentation/retention, COW, and buffers separate the two.

**Mistake 3: "Setting `maxmemory` equal to node RAM is reasonable."** OS reserves, RSS overhead, replication/persistence, and buffer peaks need headroom.

**Mistake 4: "Every Redis key always carries 200 bytes of overhead."** Real overhead depends on version, encoding, key/value lengths, types, and allocator; measure it.

**Mistake 5: "Redis value bytes account for total per-key memory."** Key bytes, Redis objects, TTL metadata, and allocator overheads add up.

**Mistake 6: "Adding a replica halves memory per primary."** Replicas duplicate data rather than sharding it, increasing total memory.

**Mistake 7: "Six cluster nodes hold 1/6 of keys and traffic evenly."** Slot skew, value sizes, and hash tags skew distribution.

**Mistake 8: "Adding primary shards splits a 10 MiB key automatically."** Each Redis key resides on one shard; redesign data modeling instead.

**Mistake 9: "Per-tenant hash tags always help multi-tenancy."** They can pin a massive hot tenant onto one slot, triggering hotspots.

**Mistake 10: "Adding shards always fixes a single hot key."** Not if all traffic hits that single key/slot.

**Mistake 11: "Checking aggregate cluster RAM is enough."** One shard can fill first, causing evictions and tail latency.

**Mistake 12: "Shrink key lengths by dropping tenant IDs from keys."** Causes cross-tenant leaks; correctness beats saving a few bytes.

**Mistake 13: "50 million logical keys require storing 50 million entries in cache."** Resident hot sets and reuse determine true cache utility.

**Mistake 14: "`SET` every long-tail query into Redis."** Churning low-reuse keys evicts hot items and wastes RAM.

**Mistake 15: "99% cache hits prove optimal sizing."** Origins may still struggle, payloads may be bloated, data may be stale, or RAM may be wasted.

**Mistake 16: "Multiply p50 payload by key count to budget total RAM."** Heavy tails, resident means, and key/allocator overheads drive real totals higher.

**Mistake 17: "Multiply p99 payload by all keys blindly."** That gives an extreme upper bound rather than a realistic dataset mean; use full distributions.

**Mistake 18: "Mean bytes/key equals mean bytes/request."** Size–popularity correlation shifts network bandwidth sharply.

**Mistake 19: "Caffeine `maximumSize=20k` caps memory at 20 MiB."** It bounds entry count per policy, not byte size.

**Mistake 20: "Caffeine `maximumWeight` acts as a hard JVM heap limit."** Weights are estimates ignoring full object/native/GC memory.

**Mistake 21: "Caching immutable DTOs eliminates memory profiling needs."** Objects, strings, and references carry overhead multiplied per pod.

**Mistake 22: "Scaling 12→24 JVMs only boosts serving capacity."** It duplicates Caffeine copies and sends cold misses to Redis/origins.

**Mistake 23: "A successful Redis read guarantees valid data."** Serializers, schemas, tenants, versions, or permissions may still fail.

**Mistake 24: "Longer TTLs always reduce memory pressure."** Longer TTLs **increase** resident counts/bytes and widen stale windows.

**Mistake 25: "Short TTLs are always better because caches stay slim."** Higher misses/DB queries can crush origins.

**Mistake 26: "`expireAfterAccess` enforces hard data age."** Hot items stay alive indefinitely while accessed; enforce separate hard freshness bounds.

**Mistake 27: "Expired Redis TTLs reclaim RAM instantaneously on the exact millisecond."** Expiration runs via passive/active semantics.

**Mistake 28: "Rising eviction rates are good because RAM gets freed."** Often signals thrashing, surging origin misses, and higher p99.

**Mistake 29: "When caches fill up, `FLUSHALL` and re-warm."** Destroys co-located state/regions and unleashes stampedes and outages.

**Mistake 30: "Measuring Redis memory continuously via `KEYS *` is harmless."** Full-keyspace scans stall Redis; use bounded sampling/`SCAN`.

**Mistake 31: "Doubling primary memory covers every failover."** Ignores per-node placement, COW, resync streams, network, CPU, and burst peaks.

**Mistake 32: "Having replicas guarantees failover won't raise origin QPS."** Client retries, lost/stale keys, cold L1s, and lag still drive misses up.

**Mistake 33: "Syncing 10 GiB at 100 MiB/s takes exactly 102 seconds."** That lower bound omits IO contention, protocol framing, and concurrent mutations.

**Mistake 34: "RDB/AOF snapshots require zero memory overhead."** Fork/COW pages and buffers spike peak RSS.

**Mistake 35: "Migrating schemas `v3→v4` on the same prefix makes rollback effortless."** Mixed readers misdecode bytes; verify versioned namespaces/compatibility plans.

**Mistake 36: "Unused `v3` keys vanish the instant `v4` deploys."** Old TTLs and lingering writers keep both copies alive temporarily.

**Mistake 37: "Redis read replicas stay as fresh as primaries instantaneously."** Replication lag and failovers undermine freshness.

**Mistake 38: "Buying more RAM cures Redis CPU/network hotspots."** Rarely helps unless memory was the bottleneck; diagnose first.

**Mistake 39: "Increasing DB connections cures miss storms."** Often worsens DB lock/IO saturation; use global bulkheads and admission caps.

**Mistake 40: "Per-key single-flight stops all cold-key bursts."** Distinct keys still fire separate origin loads; enforce cluster budgets.

**Mistake 41: "Each pod warms at 100/s so cluster warm rate is 100/s."** 24 pods deliver 2,400/s; budgets must be global.

**Mistake 42: "95% hits is always enough regardless of QPS."** 6,000 RPS gives 300 misses/s; 20,000 RPS pushes 1,000 misses/s.

**Mistake 43: "Origin requests equal cache misses."** Coalescing, query fan-out, retries, refreshes, and direct reads diverge widely.

**Mistake 44: "Skip testing Redis outages because caches are best-effort."** Origins often buckle under full traffic; verify graceful degradation.

**Mistake 45: "During Redis errors, serve stale `ALLOW` for availability."** Permits revoked access, creating severe security breaches.

**Mistake 46: "Growth holds one constant rate all 12 months."** Launches, schema shifts, TTL edits, and new cohorts bend curves.

**Mistake 47: "12-month forecasts don't need per-shard splits."** Individual shards hit ceilings ahead of cluster totals.

**Mistake 48: "Forecast key counts alone."** Value sizes, key lengths, replicas, QPS, writes, and recovery bandwidth grow too.

**Mistake 49: "Scale only once RAM reaches 90%."** Lead times, persistence/failover reserves, and SLOs often mandate acting much sooner.

**Mistake 50: "RAM is the sole cost of caching."** CPU, bandwidth, replication, snapshots, GC, ops effort, and origin risk all carry cost.

**Mistake 51: "Top-K dashboards using raw key metric labels cost zero extra storage."** Per-key series are ingested before aggregation, exploding cardinality.

**Mistake 52: "Hashing tenant IDs in metric tags reduces cardinality."** 1-to-1 hashes still spawn just as many series and permit correlation.

**Mistake 53: "Testing 1,000 hot 1-KiB keys covers real growth."** Hides long tails, size skew, evictions, and multi-JVM cold starts.

**Mistake 54: "Achieving target RPS happened because the generator was set to it."** Dropped iterations/client caps distort reality; inspect achieved throughput.

**Mistake 55: "Comparing configs across unaligned cache states is fair."** Confounded baselines invalidate A/B conclusions.

**Mistake 56: "Losing one node is safe whenever aggregate RAM looks free."** Placement, failovers, resync traffic, and hot shards still fail clusters.

**Mistake 57: "Adding Caffeine auto-creates Redis L2 and cross-JVM invalidation."** Spring Cache does not assemble multi-tier coherent caches implicitly.

**Mistake 58: "Shrink cache footprints by skipping validation/authorization."** Saving bytes never justifies cross-tenant leaks or stale permissions.

**Mistake 59: "Flat cache RAM means zero growth."** Tight TTLs/admission can flatten memory while QPS, network, and origin load climb.

**Mistake 60: "Scaling Redis completes the job."** Verify stability across TTL cycles, failovers, origin loads, API SLOs, and refresh forecasts/alerts.

## 32. Self-Check Questions

**Q1.** Why isn't the theoretical logical keyspace equal to resident keys required in Redis?

*Suggested answer:* Many combinations go unread or fail admission; TTLs/admission/eviction keep a smaller working set.

**Q2.** Distinguish `K_possible`, `K_unique(T)`, and `K_resident(t)`.

*Suggested answer:* `K_possible` is all theoretical combinations; `unique(T)` counts distinct keys read in window `T`; `resident(t)` counts keys stored at instant `t`.

**Q3.** Tenant/locale/currency key components enlarge RAM; should you drop them?

*Suggested answer:* No, when needed for correctness or security. Optimize admission, projections, TTLs, and canonicalization instead of causing collisions.

**Q4.** Why is serialized p50 payload insufficient for Redis memory planning?

*Suggested answer:* Resident means and heavy tails push averages higher, alongside key bytes, metadata, allocators, and replicas.

**Q5.** Given 12M keys, 64-byte mean key, 1,536-byte value, and 200-byte assumed overhead/key, roughly how big is the primary dataset?

*Suggested answer:* `12,000,000 × 1,800 = 21.6B bytes ≈ 20.12 GiB` (overhead stays an empirical assumption to measure).

**Q6.** How does adding one replica per primary change total cluster memory?

*Suggested answer:* Mirrors each primary shard, roughly doubling stored dataset bytes (before overhead/lag/persistence) without shrinking primary RAM.

**Q7.** Why does Redis `used_memory` differ from process `RSS`?

*Suggested answer:* Allocator fragmentation/retention, buffers, persistence COW, and native overhead separate them depending on time and config.

**Q8.** Should Redis `maxmemory` equal host physical RAM?

*Suggested answer:* No; reserve headroom for OS, non-evictable buffers, RSS overhead, persistence, failovers, and bursts.

**Q9.** How can `MEMORY USAGE key` support sizing safely?

*Suggested answer:* Sample representative keys/types/TTLs in bounded batches under safe load, never sweeping the whole live keyspace continuously.

**Q10.** A 5-primary Redis Cluster pins all hot keys to one hash slot. Will adding primaries cure the hotspot?

*Suggested answer:* No; redistribute hot slots/models while checking multi-key atomicity, traffic/byte spread, and resharding impact.

**Q11.** What does Caffeine `maximumSize(20_000)` bound?

*Suggested answer:* Approximate entry count under eviction policy—not a hard heap or RSS byte cap.

**Q12.** Is `maximumWeight` an exact JVM heap ceiling?

*Suggested answer:* No; it relies on weigher estimates at insertion/update and excludes total object/native/GC footprints.

**Q13.** Scaling from 12 to 24 JVMs affects Caffeine L1 how?

*Suggested answer:* Multiplies distributed local copies/memory, triggers initial cold misses, and raises Redis/origin QPS and connection counts unless controlled.

**Q14.** At 15,000 Redis hits/s and 12 KiB/hit, roughly what is payload bandwidth?

*Suggested answer:* `175.8 MiB/s ≈ 1.475 Gbit/s` payload only—before protocol, TLS, replication, and writes.

**Q15.** By Little's Law at 20,000 Redis ops/s and 3 ms mean latency, what is mean concurrency?

*Suggested answer:* Roughly `60` in-flight operations at steady state—not directly the required physical Redis socket count.

**Q16.** If Redis mean latency jumps 3 ms → 30 ms at flat arrival rate, what happens to mean concurrency?

*Suggested answer:* Rises from `60` to `~600` in-flight operations under steady-state assumptions, flagging queue/bulkhead strain.

**Q17.** At 6,000 cacheable reads/s and 95% effective hit rate, how many potential misses/s occur?

*Suggested answer:* `300/s` before coalescing, query fan-out, retries, or background warming.

**Q18.** When effective hits plunge to 20% at the same traffic, what are potential misses/s?

*Suggested answer:* `4,800/s`, demanding origin admission, bulkheads, and degraded modes if the DB cannot absorb it.

**Q19.** Why can't per-key single-flight alone shield a DB against 10,000 distinct misses?

*Suggested answer:* Single-flight collapses concurrent waits per key, without capping aggregate loaders across distinct keys; global origin budgets are mandatory.

**Q20.** What limits apply to `K ≈ new_unique_keys_per_sec × TTL`?

*Suggested answer:* Holds only in simple steady arrival models without reuse, evictions, maintenance sweeps, or refreshes; live resident counts diverge.

**Q21.** Why must TTL jitter never push past hard freshness deadlines?

*Suggested answer:* Setting `300..345s` violates a 300s hard cap; subtract negative jitter within allowed bounds instead.

**Q22.** How do `v3`/`v4` dual reads/writes expand capacity needs?

*Suggested answer:* Simultaneous retention of old and new copies increases peak RAM alongside extra reads, writes, warming, and backfill loads.

**Q23.** Name three indicators exposing cache thrashing.

*Suggested answer:* Surging evictions, climbing misses/origin QPS, worsening API/Redis p99, resident memory pinned near caps, and hot entries reloading repeatedly.

**Q24.** If Redis p99 climbs while 40% of memory sits empty, what should you investigate?

*Suggested answer:* Hot shards/keys, CPU/command mixes, network saturation, pool waits, big keys/Lua scripts, retries, and replication/persistence.

**Q25.** Starting from 5M keys at 7%/month over 12 months yields roughly how many keys?

*Suggested answer:* \(5{,}000{,}000(1{,}07)^{12}\approx11{,}26\) million keys assuming steady compounding growth.

**Q26.** Why isn't "+7%/month keys" sufficient to forecast Redis RAM?

*Suggested answer:* Mean payload/key bytes, replica multipliers, allocators, namespace overlaps, TTL/admission tweaks, and workload skew shift totals dramatically.

**Q27.** Does an ~89.2 GiB cluster envelope across 6 nodes mean each node needs only 14.9 GiB RAM?

*Suggested answer:* No; that spreads averages uniformly without accounting for `maxmemory` margins, OS, COW, resyncs, or skewed shard placement.

**Q28.** How do Redis RDB/AOF snapshots elevate peak RSS?

*Suggested answer:* `fork` copy-on-write page duplications under writes plus IO/replication buffers lift memory temporarily.

**Q29.** Why must replica reads undergo freshness checks?

*Suggested answer:* Replication lag and failovers return older versions; sensitive data classes still need primaries or origin checks.

**Q30.** How can a tenant with few keys still trigger a Redis hotspot?

*Suggested answer:* Ultra-high read rates or massive payloads/expensive commands co-located on one hash slot saturate shard CPU/NIC despite low key counts.

**Q31.** Can Redis key prefixes enforce per-tenant memory quotas alone?

*Suggested answer:* No; prefixes never cap Redis writes; enforce admission/accounting/quotas or dedicated pools/instances.

**Q32.** Is dropping authorization scope to shorten keys valid?

*Suggested answer:* No; mixes unauthorized data and leaks records. Trim non-essential verbosity while keeping security/correctness scopes intact.

**Q33.** Contrast memory utilization with saturation.

*Suggested answer:* Utilization measures consumed RAM vs. capacity; saturation manifests in latency, queues, CPU, bandwidth, or pool waits—even at low RAM utilization.

**Q34.** Why avoid `cache_key` or `tenant_id` as Prometheus metric labels?

*Suggested answer:* Explodes time-series cardinality, bloats TSDB costs, and leaks metadata; stick to fixed regions/cohorts and ACL-protected logs/traces/top-K.

**Q35.** When caches fill up while few entries see reuse, what comes before buying hardware?

*Suggested answer:* Quantify the low-reuse tail; test selective admission, canonicalization, data-class TTLs, slimmer DTOs, and origin QPS impacts.

**Q36.** Should scale triggers rely on current utilization or time-to-ceiling?

*Suggested answer:* Combine live saturation/headroom checks with forecasted time-to-ceiling measured against procurement/migration lead times and HA reserves.

**Q37.** What must you inspect when adding Redis shards?

*Suggested answer:* Resharding load, per-shard byte/traffic balance, client topology updates, replica syncs, RAM/rollback margins, and hot-slot distribution.

**Q38.** Why shouldn't you restart all Spring Boot pods simultaneously during Redis scaling?

*Suggested answer:* Wiping all L1 caches at once sparks Redis/origin miss storms and p99 spikes; perform staggered rollouts with origin gates.

**Q39.** What confirms a capacity expansion succeeded?

*Suggested answer:* Stable API SLOs, intact origin headroom, healthy Redis/JVM memory/p99, balanced shards, low evictions, verified replica recovery, and data correctness across peaks/TTLs/faults.

**Q40.** What is the ultimate goal of capacity planning in `DATA_CACHING`?

*Suggested answer:* Keep useful cached sets at predictable cost, cut latency and origin load, enforce correctness/freshness/authz, and retain growth and recovery headroom.

## Key Takeaways

**Cache capacity is never just RAM.** Measure **logical keyspaces, distinct/resident keys, hot working sets, value size distributions, bytes per request, Redis memory/RSS/replicas/shards, Caffeine retained objects/JVM heap/GC, network throughput, commands/s, and origin fallback capacity**. Rising key counts rarely scale memory linearly; payload schemas, tenant/locale/query fan-out, TTLs, `v3`/`v4` overlaps, and popularity skew frequently drive cost faster than raw RPS.

**Forecast multiple scenarios and act ahead of headroom exhaustion.** For Redis, track primary datasets, replicas, allocator/process envelopes, persistence COW, and failover/resharding peaks per shard rather than averaging cluster totals. For Caffeine, `maximumSize` bounds entry count and `maximumWeight` estimates weight—neither enforces hard heap limits. Build 3/6/12-month forecasts from real baselines alongside provisioning lead times, hot-shard bottlenecks, and payload/traffic growth; validate assumptions through load, soak, and failover drills.

**Optimize working-set efficiency before simply adding capacity.** Enforce canonical tenant/locale-scoped keys, selective admission for low-reuse tails, slim projection DTOs, data-class TTLs/eviction, and compression when gains outweigh CPU. Never wipe shared Redis with `FLUSHALL` or stretch hard freshness rules to mask miss storms; rely on **origin bulkheads, bounded warming/retries, single-flight, and graceful degradation** when Redis fails. Spring Cache, Redis, and Caffeine never guarantee multi-tier consistency or authorization automatically; verify keys, versions, invalidation, and permissions across every read path.

In **DATA_CACHING**, a capacity plan succeeds when **API p95/p99 and error SLOs hold, origins retain headroom, Redis and Caffeine avoid thrashing, responses stay accurate, and systems recover cleanly from failures**. Keep metrics bounded to regions/tiers/outcomes rather than raw keys; maintain dashboards, forecast triggers, canary gates, rollbacks, runbooks, and reproducible test baselines. **Adding RAM or shards is merely one lever inside a sustainable strategy balancing performance, freshness, correctness, and cost.**
