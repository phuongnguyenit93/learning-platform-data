# Load Testing with Realistic Access Distributions and Data Sizes

> **Chapter:** Testing  
> **Module:** `DATA_CACHING`

## 1. Why does testing 10,000 identical keys lead to wrong conclusions?

A Spring Boot API uses Caffeine as L1 cache, Redis as L2 cache, and PostgreSQL as the data source:

```text
GET /api/products/{id}
  → Caffeine lookup
  → Redis lookup (if L1 miss)
  → PostgreSQL / external API (if L2 miss)
  → Serialize DTO, populate L2/L1, return response
```

In the first load test, the team generates 10,000 products with uniform 1 KiB JSON payloads, selects keys with `random uniform`, pre-warms the entire cache, and sends 2,000 requests/second. Results:

```text
Cache hit rate:     99.5%
API p99:           12 ms
Redis p99:          2 ms
DB CPU:            low
```

The team concludes `maximumSize(20_000)` and a 300-second Redis TTL are good enough. Real production, however, has:

- A few hundred **extremely hot** products and millions of products in the **long tail**.
- Payloads ranging from a few hundred bytes to hundreds of KiB; large payloads often cluster in specific product groups.
- Query keys scoped by tenant, locale, filters, pagination, and authorization.
- Bursty arrivals whose hot set shifts by hour or promotional campaign.
- Continuous price writes and invalidations; TTL expiry creates periodic waves of misses.
- Uncacheable requests: searches with unique parameters, negative lookups, or authorization checks.
- Cold pods during rollouts, Redis evictions under RAM pressure, and cache stampedes on hot keys.

A uniform test **fails to model production working sets, access skew, memory footprints, or concurrency**. A "99.5% cache hit rate" may merely prove **the dataset is tiny, pre-warmed, and static**, rather than proving the architecture handles real traffic.

Within the **DATA_CACHING** module, the goal is designing caches to lower latency and origin load **while controlling correctness, freshness, and capacity** across cache keys, TTL, eviction, invalidation, Caffeine, Redis, Spring Cache, and distributed caching. This lesson translates those goals into an **evidence-backed workload model and realistic measurement plan**, rather than a benchmark that only looks good under idealized conditions.

### Learning objectives

After this lesson, you will be able to:

1. Collect and classify workloads to model **key frequency, hot sets, long tails, and value sizes**.
2. Distinguish uniform, Zipf-like, hot-spot, lognormal, and empirical distributions, and know when to use each.
3. Preserve correlations among **access frequency, payload size, tenant, TTL, write/invalidation rate, and time**.
4. Estimate working sets, Caffeine heap/eviction, and Redis memory/network demands from empirical data.
5. Design **open-loop arrival loads** and **closed-loop virtual-user loads** while avoiding coordinated omission.
6. Separate **cold start, steady state, rolling restarts, expiry waves, write churn, failures, and recovery**.
7. Measure API p50/p95/p99, origin QPS, per-tier cache hits, Redis p99, JVM GC, memory, and errors.
8. Generate **privacy-safe synthetic datasets** and reproducible k6 load scripts.
9. Verify **cache correctness, tenant isolation, versioning/TTL, and invalidation** under load — not just speed.
10. Read load test reports to make sound decisions on TTL, capacity, concurrency caps, rate limits, and rollouts.

## 2. Define workloads as distributions, not a single RPS number

At a minimum, a realistic workload model describes:

| Dimension | Question | Examples to distinguish |
| --- | --- | --- |
| **Arrival** | When and how fast do requests arrive? | 1,000/s average, 5,000/s burst |
| **Operation mix** | What is the read/write/search/invalidate ratio? | 85% read, 10% search, 5% write |
| **Key popularity** | Which keys are read most often? | Zipf-like, hot-spot, long tail |
| **Key space** | Total keys vs active working set? | 2M keys, 30,000 hot |
| **Value size** | How large is each serialized payload? | p50 1 KiB, p99 90 KiB |
| **Key/value correlation** | Are hot keys larger or smaller than cold keys? | Hot products carry more variants |
| **Scope** | How do tenant, user, locale, role, and query affect traffic? | Enterprise tenants drive high read share |
| **Temporal pattern** | Does the hot set shift over time? | Promotions cause sudden shifts |
| **Freshness** | How do TTL, eviction, and invalidation behave? | 60s TTL, hourly write bursts |
| **Concurrency** | Do many requests hit one key simultaneously? | 300 concurrent readers on P42 |
| **Failures** | How do Redis/DB/network slowdowns, timeouts, and restarts hit? | Failover and cold L1 |
| **Consistency** | Are immediate latest-version reads required? | Authorization vs public catalog |

**RPS and hit rate alone do not describe a workload.** Two systems at 2,000 RPS behave vastly differently if one hits 20 hot keys while the other touches 200,000 unique keys.

### 2.1. Production workloads are conditional distributions

An access event can be modeled as:

\[
P(\text{key},\ \text{size},\ \text{operation},\ \text{tenant},\ t)
\]

These dimensions **are not independent**. For instance:

- Enterprise tenants often hold larger datasets and higher request rates.
- Rare search queries may return larger payloads than common searches.
- Popular products have more variants, making their DTOs larger than the median.
- Write bursts often coincide with heavy read volume on the same resources.
- Different locales exhibit different hit rates and payload sizes.

If a test samples `key` and `size` independently, you may inadvertently turn 100 KiB payloads into cold keys when in reality hot keys carry the largest objects. Measured Redis bandwidth, GC pauses, and p99 latency will diverge significantly.

### 2.2. "Realistic data" does not mean using raw production data

Prefer **aggregated statistics and distributions** extracted from production, then generate synthetic keys and payloads matching those properties. Copying raw Redis snapshots or full logs can expose PII, tokens, authorization decisions, and customer records.

Use real data only with proper legal basis, access authorization, redaction, retention limits, and approved environments. Hashing a user ID **does not guarantee anonymization** if the mapping can be reversed.

## 3. Essential access distributions

### 3.1. Uniform: useful as a baseline, rarely a complete production model

With `N` keys, uniform probability is:

\[
P(K=i)=\frac{1}{N}
\]

Every key has equal probability. It helps measure:

- An upper bound on distinct keys touched within a window.
- Lookup overhead when keys are maximally spread out.
- A neutral baseline without hot-key bias.

However, uniform access eliminates the **cache locality** that typically governs Caffeine and Redis effectiveness; treat it strictly as a **control scenario**, never as production traffic without supporting evidence.

### 3.2. Zipf / Zipf-like: a few keys dominate traffic

With rank `i` ordered from hottest to coldest:

\[
P(K=i)=\frac{i^{-s}}{H_{N,s}},\qquad
H_{N,s}=\sum_{j=1}^{N} j^{-s}
\]

Where:

- `N` is the number of keys in the candidate set.
- `s` is the skew exponent; larger `s` concentrates more traffic into the top ranks.
- `H_{N,s}` normalizes probabilities to sum to 1.

Never assume `s = 1` applies universally: fit `s` against your real access histogram, or use an empirical histogram if Zipf is a poor fit.

**Zipf is a simplified ranking popularity model**; it does not capture session behavior, drifting hot sets, time-of-day curves, or payload-size correlations. Add those dimensions explicitly whenever they impact the system.

### 3.3. Hot-spot mixture: easy to build and reason about

A mixture model assumes:

```text
20% of keys form the hot set
80% of requests target the hot set
20% of requests spread across the long tail
```

Often nicknamed the "80/20 rule", **it is not a universal law**. Real production traffic might be "5% of keys receive 90% of reads" or something else entirely.

Steps:

1. Identify the hot set from real access frequencies over a representative window.
2. Derive hot vs tail probabilities from aggregated logs/metrics.
3. Sample within each group using an appropriate distribution (not necessarily uniform).
4. Introduce hot-key rotation, bursts, and per-tenant cohorts as needed.

### 3.4. Why the long tail matters for cache capacity

Over a few hours, 95% of requests might target 10,000 keys, while the remaining 5% touch hundreds of thousands of distinct keys. Infrequently read keys can still:

- Consume Redis/Caffeine capacity if admitted unconditionally.
- Trigger expensive DB origin loads.
- Evict hot keys prematurely when `maximumSize` is tight.
- Cause query fan-out or negative-caching churn.

Tests must combine **hot re-use** with **cold-key churn**, especially under constrained TTL or eviction budgets.

### 3.5. Hot keys shift over time

```text
09:00–10:00: P42 is the hot product
10:00–11:00: P99 spikes due to a campaign
11:00–12:00: Search "laptop" dominates traffic
```

A 2-hour workload with a static hot set achieves a flattering hit rate while missing **adaptation cost** as popularity rotates: warm-up spikes, evictions, origin surges, and tail latency.

Test both a **stable hot set** and a **shifting hot set**, deriving shift timing and proportions from real data rather than picking numbers to look good.

## 4. Measuring key popularity with privacy- and telemetry-safe methods

Never attach raw `cache_key` values as Prometheus labels just to track popularity. That creates **high-cardinality time series**, inflates ingestion and TSDB memory, and risks leaking user/tenant IDs.

Instead, use:

- **Sampled access logs/traces** with redaction, ACLs, and retention bounds.
- Bounded aggregated event streams scrubbed of sensitive fields.
- Count-Min Sketch / Space-Saving / top-K algorithms tracking hot keys in **bounded state**.
- Offline analytics over pseudonymized data with restricted access.
- Counters grouped by **fixed cache region/tier/operation/outcome**, keeping key popularity in a separate analytics pipeline.

### 4.1. Example popularity summary

```text
Window: 15 minutes
Region: productViews
Eligible cache reads: 1,000,000
Distinct keys (estimated): 120,000
Top 100 keys: 40% reads
Top 5,000 keys: 78% reads
Top 20,000 keys: 92% reads
Tail 100,000 keys: 8% reads
```

These are **illustrative figures**, not a universal benchmark or module dataset. When using sampled logs, document confidence intervals and sampling bias; `distinct keys` can be estimated via HyperLogLog or similar sketches within known error bounds.

### 4.2. Rank keys using exact valid cache keys

A single resource `P42` can span multiple cache entries:

```text
productView:v3:tenantA:P42:locale=vi
productView:v3:tenantA:P42:locale=en
productView:v3:tenantB:P42:locale=vi
```

If real cache keys separate these variants, the popularity model must separate them too. Collapsing differently scoped entries into a single test key inflates hit rates artificially and masks cross-tenant leakage.

### 4.3. Cacheable keys vs uncacheable requests

A search request carrying timestamps or arbitrary filters can yield one-off keys that **should not be cached**. Workloads must classify:

- Cacheable GETs.
- Conditional cacheable GETs (user/tenant/freshness).
- Deliberately uncacheable requests.
- Negative/`NOT_FOUND` lookups.
- Writes and invalidations.

Sending only cacheable GETs underestimates origin QPS. Sending purely random unique keys makes the cache look useless even when real traffic has a strong hot set.

## 5. Value sizes: look at percentiles, not just the average

Example distribution of serialized JSON payloads:

| Percentile | Illustrative size |
| --- | ---: |
| p10 | 0.4 KiB |
| p50 | 1.2 KiB |
| p75 | 4 KiB |
| p90 | 12 KiB |
| p95 | 32 KiB |
| p99 | 96 KiB |
| p99.9 | 256 KiB |

Testing solely with 1 KiB payloads misses:

- CPU and GC pressure from serializing/deserializing large objects.
- Redis network bandwidth and client output buffers.
- JVM heap consumed by Caffeine DTO graphs.
- Variance in origin query row counts and external API payloads.
- Head-of-line blocking when large responses collide with traffic bursts.
- Redis memory fragmentation and `maxmemory` evictions.

### 5.1. Mean differs from median

A modest fraction of large entries can pull **mean bytes/value** far above p50; fixing payloads at 1 KiB near the median misrepresents total byte volume.

For capacity budgeting, capture at least:

```text
count
mean bytes/value
p50/p90/p95/p99 bytes/value
max observed after validated limits
bytes per request (size-weighted traffic)
bytes retained in resident cache
```

Do not use p99 payload size as the **average size of every key** when sizing RAM, and do not use p50 to claim network bandwidth is sufficient.

### 5.2. Count-weighted vs traffic-weighted size

Suppose 90% of unique keys are 1 KiB and 10% are 100 KiB. Mean size per unique key:

\[
\bar{B}_{\text{keys}} =
0{.}9 \times 1 + 0{.}1 \times 100 = 10{.}9\text{ KiB/key}
\]

Yet if that 100 KiB group receives **70% of reads**, mean bytes transferred per request approaches:

\[
\bar{B}_{\text{reads}} =
0{.}3 \times 1 + 0{.}7 \times 100 = 70{.}3\text{ KiB/read}
\]

That is a massive gap. Workload generation must preserve **size ↔ popularity correlation** rather than assigning sizes independently when empirical data shows skew.

### 5.3. Physical bytes differ from serialized JSON bytes

Never equate:

```text
Redis value JSON bytes
= Redis used_memory delta
= JVM Caffeine heap bytes
= HTTP response bytes
```

These diverge due to Redis object headers, jemalloc/allocator fragmentation, key bytes, TTL metadata, I/O buffers, Java object graphs, HTTP headers, compression, and serializer overhead. **Measure each layer with its appropriate tools/metrics** instead of converting mechanically.

### 5.4. Compression alters CPU/network tradeoffs

An 80 KiB payload might compress to 12 KiB on the wire, at the cost of compression/decompression CPU and buffer limits. Test using **real-world compressibility** (never trivially repeating `"aaaa..."` strings) and watch peak allocation.

### 5.5. A few huge entries impact eviction differently than item counts

Caffeine `maximumSize` caps **entry count**, not serialized bytes. Redis `maxmemory` and eviction policies react to memory consumption directly. When entry sizes vary widely, consider Caffeine `maximumWeight` with an explicit cost `weigher`, remembering that **estimated weight does not automatically equal exact JVM heap consumption**.

## 6. Key lengths, namespaces, and tenants belong in the test

Real cache keys can be long:

```text
productView:v3:tenant-A:product-123:locale=vi
search:v4:tenant-X:sha256(query+filters+sort+page)
recommendations:v2:tenant-Y:subject-Z:segment-A
```

In production, key length consumes Redis RAM and network bandwidth. Testing with tiny keys like `K1`, `K2` underestimates real overhead when actual keys embed namespaces, versions, tenants, and context.

### 6.1. Key size distribution

Measure:

- Mean and p99 **key bytes** under actual UTF-8 encoding.
- Number of namespaces / cache regions.
- Key share by tenant and locale.
- Keys carrying hashes, versions, suffixes, and canonicalization markers.
- Risk of hot-key collisions due to buggy key encoding.

**Stripping tenants to shorten keys is not a safe optimization.** Keys must preserve full scope to avoid cross-tenant data or authorization leaks.

### 6.2. Key and value sizes depend on tenant

An enterprise tenant typically owns far more records and generates higher query volume than a free-tier tenant. Generating 100 identical uniform tenants masks real Redis memory pressure, eviction fairness, and shard skew.

Build **cohort-based workloads** matching observed properties (size, frequency, op mix, TTL) without placing raw tenant IDs into metric labels.

### 6.3. Negative keys and invalid requests

Requests like `GET /products/UNKNOWN` can arrive repeatedly or in floods, causing:

- Empty cache misses.
- Short-TTL negative caching if policy allows.
- DB index lookup overhead.
- Cache poisoning if source timeouts get mapped to `NOT_FOUND`.

Track negative lookup rates separately; **never map DB timeouts into cached `NOT_FOUND`**, and prevent random-ID floods from evicting legitimate hot entries.

## 7. Collecting workloads without breaking observability

Workload discovery aims to build a **reproducible statistical summary**, not ship unbounded raw keys onto live monitoring dashboards.

### 7.1. Sources of evidence

| Source | Provides | Limitations |
| --- | --- | --- |
| Application counters | RPS, read/write mix, hit/miss/error | No per-key popularity breakdown |
| Sampled traces | Code path, latency, sampled key cohort | Sampling bias, privacy constraints |
| Sampled access events | Frequency/hot set, distinct keys | Requires quotas, retention caps, anonymization |
| Redis exporter | Commands, memory, evictions, latency | Server-wide; not always scoped per region |
| Caffeine `recordStats()` | Local hits/misses/evictions/loads | No built-in per-key popularity ranking |
| Database query metrics | Origin QPS, p99, pool wait | Not every DB query corresponds 1:1 to a miss |
| Offline payload histograms | Bytes/key, TTL, `schemaVersion` | Random snapshots can under-sample hot keys |
| Business/product events | Write frequencies and burst windows | Lacks read distribution |

Collect metrics across representative windows: normal hours, daily peaks, weekends, promotions, rollouts, source slowdowns, and hourly hot shifts. A 5-minute snapshot cannot represent a whole week with seasonal cycles.

### 7.2. Never put individual keys into Prometheus labels

```text
cache_lookup_total{cache_name="productViews",tier="redis",outcome="hit"}
```

is a proper bounded aggregate metric. The following triggers a cardinality explosion:

```text
cache_lookup_total{cache_key="tenantA:P42:vi",outcome="hit"}
```

Track key frequency via **bounded sketches or offline telemetry**, never by turning every cache key into a time series. Even hashing keys into labels **still leaves cardinality unbounded**.

### 7.3. Protecting personal data

- Never export raw tokens, email addresses, search queries, auth decisions, or secrets into test workloads.
- Bucket tenants into cohorts with stable synthetic IDs instead of production identifiers.
- Aggregate frequencies and sizes; restrict access to workload artifacts.
- Account for pseudonymization reversibility: hashing predictable user IDs is not true anonymization.
- Keep statistical correlations without exposing identities (e.g., "cohort E has large payloads and high QPS").
- Never replay live production traffic directly into a test environment if writes or side effects exist.

### 7.4. Account for sampling bias

If a log sampler captures 1% of random requests, hot-key frequencies remain estimable given enough samples, whereas **tail uniqueness** gets underestimated; error- or latency-biased sampling skews distributions toward slow keys.

Always record:

```text
observation window
sampling method and rate
active traffic scope
included/excluded endpoints
cache hit/miss classification
unique key estimate and uncertainty
payload-size measurement point
```

Never equate a sampled histogram with the true full population without stating its caveats.

### 7.5. Keep raw lookup cardinality out of the metrics pipeline

One approach:

```mermaid
flowchart LR
    REQUEST[Cache lookup] --> METRICS[Aggregate counters: region/tier/result]
    REQUEST --> SAMPLE[Sampling / bounded event collector]
    SAMPLE --> SKETCH[Top-K + distinct counter + size histogram]
    SKETCH --> MODEL[Sanitized workload model]
    MODEL --> SYNTH[Synthetic dataset + load test plan]
```

The `MODEL` stores probabilities, byte distributions, cohorts, and temporal curves — not raw customer payloads.

## 8. Generating realistic yet controlled synthetic test data

An example synthetic dataset:

```text
Product synthetic catalog:
  2,000,000 valid product IDs
  20,000 high-frequency products
  180,000 medium-frequency products
  1,800,000 low-frequency products

Payload byte sizes:
  45% ~0.5 KiB
  35% ~2 KiB
  15% ~10 KiB
   4% ~40 KiB
   1% ~120 KiB

Tenants:
  10% enterprise cohorts generate 55% of read traffic
  remaining cohorts share 45%
```

**This is purely an illustrative dataset.** Percentages vary widely across SaaS applications; derive yours from actual system telemetry.

### 8.1. Records must exist in the origin source

If a load script sends random IDs absent from the DB, you mostly benchmark negative lookups. To test real cache-aside behavior before running load:

1. Seed synthetic origin records with IDs, versions, tenants, and locales.
2. Match production DB indexes and query plans.
3. Build serialized DTOs matching the chosen size distribution.
4. Verify cache misses genuinely query the origin source.
5. Model nonexistent IDs explicitly as their own tracked percentage.

Never seed only Redis without backing DB records and then draw conclusions about cold-cache origin load.

### 8.2. Do not fill payloads with repeated characters

```text
payload = "A" × 100 KiB
```

compresses aggressively and parses trivially, underestimating real network compression ratios, CPU cost, and object parsing overhead.

Better approach:

- Generate JSON matching real **field counts, string lengths, nested arrays, and character diversity**.
- Preserve serialized byte distributions both pre- and post-compression.
- Use synthetic values with realistic entropy and structure, without real PII.
- Measure actual encoded sizes through the real codec/serializer rather than guessing from pre-serialization string lengths.

### 8.3. Payload size distributions should be conditioned on category/tenant

Example:

| Cohort | Popularity | Serialized p50 | Serialized p99 | Notes |
| --- | --- | ---: | ---: | --- |
| Hot catalog | High | 2 KiB | 24 KiB | High reuse |
| Long-tail products | Low | 1 KiB | 96 KiB | Rare huge items |
| Search pages | Medium | 8 KiB | 120 KiB | Multi-item lists |
| User preferences | Per session | 0.8 KiB | 4 KiB | Per-user scope |

Assigning a single global size histogram randomly across all keys destroys correlation. Sample from **conditional distributions** such as `P(size | cohort, popularity, operation)`.

### 8.4. Verify real memory footprints

Measure in the test environment:

- Redis `used_memory`, `used_memory_rss`, `evicted_keys`, and memory fragmentation ratio.
- JVM RSS, used heap, GC pauses, allocation rates, and Caffeine estimated size.
- Key bytes + value bytes + serialization overhead.
- Network throughput during cache fills and `GET`s, not merely bytes on disk.
- Concurrent in-flight buffers and pending futures.

Caffeine `maximumSize(100_000)` bounds entry count per eviction policy — **not 100,000 × mean JSON bytes on the heap**. Java DTO graphs have very different memory overhead than serialized JSON strings.

### 8.5. Cold vs warm scenarios need explicit setup procedures

Using the same dataset and load script:

```text
Scenario A: caches cold, DB seeded
Scenario B: Redis L2 warm, Caffeine L1 cold
Scenario C: both L1/L2 warm
Scenario D: Redis L2 near eviction threshold
Scenario E: newly deployed versioned namespace
```

Define preconditions explicitly and record startup state in the report. Never label a run "cold" if the load generator warmed caches for 10 minutes before measurement began.

## 9. Temporal patterns: average arrival rate is insufficient

### 9.1. Peak-to-average ratio

Example:

```text
Average daytime:      800 requests/s
Lunch peak:         2,200 requests/s
Campaign burst:     6,000 requests/s for 40s
Night baseline:       150 requests/s
```

Holding 800 RPS flat for 10 minutes proves nothing about surviving a 6,000 RPS burst. Conversely, running 6,000 RPS continuously misses **24-hour soak and memory churn** behaviors.

### 9.2. Single-key vs multi-key bursts

Two scenarios at identical total RPS:

```text
Case A: 3,000/s targeting a single key P42
Case B: 3,000/s spread across 3,000 distinct keys
```

Case A stresses per-key single-flight, lock contention, and a single Redis hot shard. Case B stresses origin QPS, loader concurrency caps, and admission control. **Test both**, not just aggregate peak RPS.

### 9.3. Seasonality and workload phases

```mermaid
flowchart LR
    QUIET[Baseline] --> RAMP[Gradual ramp]
    RAMP --> PEAK[Daily peak]
    PEAK --> SHIFT[Hot set shift / campaign]
    SHIFT --> SOAK[Long soak: TTL/eviction]
    SOAK --> REC[Recovery / scaledown]
```

Each phase specifies:

- Arrival rate and duration.
- Read/write/search ratio.
- Popularity, size, and tenant distribution.
- Initial cache state (cold/warm).
- Expected origin headroom and SLOs.

Annotate phase transitions clearly in test timelines; otherwise you cannot tell whether a p99 spike came from a traffic burst, a hot-set shift, or a Redis failover.

### 9.4. Session locality

In personalized features, one user views multiple resources consecutively or repeats queries. Fully independent random draws miss:

- Multiple reads for the same subject.
- Per-user preference cache locality.
- Locale and filter reuse.
- Request correlation and `think time`.
- Logout/session revocation invalidating keys.

Model sessions using **synthetic user cohorts**, never by replaying real session tokens.

### 9.5. Inter-arrival spacing

Interactive web traffic carries think time between clicks; batch jobs or webhook fans burst back-to-back. Ignoring inter-arrival distributions skews queuing, connection pools, and p99 latency.

Avoid artificial uniform 1-second sleeps when real traffic arrives in event-driven bursts. Preserve empirical inter-arrival shapes or document your chosen arrival model explicitly.

## 10. Open-loop vs closed-loop load generation

This is one of the largest sources of distortion when benchmarking cache p99.

### 10.1. Closed-loop virtual users

A closed-loop VU executes:

```text
send request
wait for response
think time
send next request
```

When the API slows down, each VU issues fewer requests per second. **Offered load throttles down automatically as latency rises**, making an overloaded system look deceptively healthy.

Closed-loop models fit interactive users with think time and bounded concurrency, but rarely prove an API can sustain a fixed external arrival rate under stress.

### 10.2. Open-loop arrivals

An open-loop generator aims to dispatch:

```text
R requests/s at scheduled timestamps
```

without waiting for prior responses before launching the next request, provided VUs/connections/generator capacity suffice. It faithfully captures **ingress traffic that refuses to slow down when the server degrades**.

In k6, executors such as `constant-arrival-rate` or `ramping-arrival-rate` model open-loop traffic. Ensure `preAllocatedVUs` and `maxVUs` are sized generously; otherwise scheduled iterations get **dropped** and achieved load falls below offered load.

### 10.3. Coordinated omission

If a load tester only records latencies for requests **that actually started and finished**, ignoring requests that would have arrived while the system stalled, tail latency gets severely underreported. This defect is called **coordinated omission**.

Mitigations:

- Drive arrival schedules independently of server latency when measuring capacity or stress.
- Track **intended vs achieved iterations/RPS**, dropped iterations, and client timeouts.
- Keep latency distributions covering both successes and failures/timeouts — never report p99 solely over HTTP 200 responses.
- Measure from **scheduled arrival timestamps** where supported, not only from actual send time of surviving requests.
- Verify the load generator itself has ample CPU, network, and VU headroom.

**Choosing open-loop does not automatically eliminate bias**: overloaded generators, dropped iterations, connection-pool starvation, and skewed measurement windows still distort data. Always validate **offered vs achieved rate and true latency**.

### 10.4. Little's Law for estimating concurrency

In steady state:

\[
L=\lambda W
\]

With `λ = 2,000 requests/s` and mean latency `W = 0.05s`:

```text
Average in-flight ≈ 2,000 × 0.05 = 100
```

If latency climbs to `0.2s` at constant arrival rate:

```text
Average in-flight ≈ 2,000 × 0.2 = 400
```

This does not mean "open 400 DB connections"; it estimates average concurrent requests in flight under steady-state assumptions. Source bulkheads, bounded queues, and backpressure are essential so congestion does not crush the database.

### 10.5. Never overlook load-generator bottlenecks

The load generator can become the bottleneck itself via:

- Heavy CPU cost encoding HTTP requests and sampling keys.
- Memory consumed holding millions of synthetic payloads.
- File descriptor / ephemeral port exhaustion.
- Unrealistic DNS, TLS handshake rates, or connection-reuse differences vs production.
- Network saturation on the generator host.
- Clock skew or telemetry pipeline stalls on the runner.

**Monitor load-generator health** alongside the API, Redis, and DB. Low throughput caused by a starved generator proves nothing about server resilience.

## 11. Test phases: never blend cold-start latency into steady-state p99

Recommended phase separation:

| Phase | Precondition | Purpose |
| --- | --- | --- |
| Cold startup | Caffeine/Redis empty per scenario | Verify stampede protection and origin budget |
| Warm-up | Hot set partially populated | Measure time to reach useful hit rate |
| Steady state | Working set stabilized | Measure p95/p99, hit rates, evictions |
| Hot shift | Rotate top ranks | Verify adaptation to shifting popularity |
| Churn | Continuous key/value creation, writes, TTLs | Measure capacity and invalidation impact |
| Peak burst | Sharp RPS spike | Observe tail latency, queues, shedding |
| Soak | Multi-hour run across several TTL cycles | Detect memory leaks, fragmentation, GC drift |
| Outage/failover | Controlled Redis/DB latency or loss | Validate fallback vs fail-closed behavior |
| Recovery | Return from cold/fault state | Ensure gradual warm-up within source headroom |

### 11.1. Define warm-up completion via metrics

Never rely on an arbitrary "wait 2 minutes"; require objective criteria:

- Hit rates using proper logical denominators stabilize across consecutive windows.
- Redis/Caffeine sizes and eviction rates reach steady regime.
- Origin QPS and latency stop spiking.
- Cache key versions and freshness checks remain valid.

With heavy long tails, hit rates may never converge to 99%; **do not keep warming endlessly just to hit a flattering percentage**.

### 11.2. Report metrics per phase

In a 10-minute run combining 1 cold minute and 9 warm minutes, reporting a single combined p99 hides:

- Severe cold-start p99 spikes.
- Normal steady-state p99.
- Which factor actually drove tail percentiles.

Report `cold p99`, `steady p99`, and `recovery p99` separately, while also tracking overall end-to-end SLO compliance if business requires it.

### 11.3. Soak tests must span multiple critical TTL cycles

With a 5-minute TTL, a 60-second test finishes before expiry waves even trigger. To expose GC drift, fragmentation, and Redis eviction waves, soak tests must run long enough for working sets, expirations, and evictions to cycle repeatedly. Exact duration depends on the system — there is no universal "10-minute" rule.

### 11.4. Cache warming is part of the test design, not magic

Document explicitly:

```text
who warms (live traffic / background job / preseed)
which keys
how many
source QPS/concurrency caps
TTL at time of measurement
serialization/schema version
whether warm load is included in reported metrics
```

Never report a 99% cache hit rate after silently pre-seeding everything with an admin script and calling it typical cold-deploy behavior.

## 12. Calculating expected origin load and capacity headroom

Initial approximation:

\[
\lambda_{\text{miss req}} =
\lambda_{\text{cacheable reads}} \times (1-h_{\text{effective}})
\]

At `4,000` cacheable reads/s and `90%` effective hit rate:

```text
Miss requests ≈ 4,000 × 0.10 = 400/s
```

Actual origin calls may still differ because:

- 50 simultaneous misses on one key coalesce via single-flight.
- One logical loader executes 3 SQL queries.
- Retries or circuit breakers multiply or shed source calls.
- Background refreshes and warm-ups read from the origin independently of user misses.
- Negative caching and `NOT_FOUND` paths behave differently.

Instrument **actual origin calls/s** tagged by bounded reason:

```text
on_demand
refresh
warmup
retry
uncacheable
```

### 12.1. Capacity budgets must subtract every competing path

```text
Source sustainable capacity      1,200 reads/s
Direct/uncacheable workload       -200 reads/s
Observed cache-miss loads         -600 reads/s
Retry/refresh peak allowance      -100 reads/s
Reserve for bursts/failures       -150 reads/s
-----------------------------------------------
Remaining warm-up budget           150 reads/s
```

This budget is **illustrative**; the 1,200/s origin ceiling itself must be benchmarked and verified via p99 and DB pool wait in an appropriate environment.

### 12.2. A "`hit rate = 95%`" label can mislead

Two scenarios:

```text
Scenario A:  1,000 RPS, 95% hit →   50 misses/s
Scenario B: 20,000 RPS, 95% hit → 1,000 misses/s
```

Identical hit percentages mask a 20× jump in source calls. **Report both ratios and absolute counts**: miss QPS, origin QPS, CPU, and pool wait.

### 12.3. L1/L2 conditional hit rates

Suppose:

```text
10,000 logical reads
L1 Caffeine hits     7,000
L1 misses            3,000
Redis hits           2,400 (out of 3,000 L1 misses)
Redis misses           600
```

Then:

\[
h_{L1}=7{.}000/10{.}000=70\%
\]

\[
h_{L2\mid L1miss}=2{.}400/3{.}000=80\%
\]

\[
h_{\text{effective no-origin}}
=(7{.}000+2{.}400)/10{.}000=94\%
\]

**Never add 70% + 80% = 150%**; their denominators differ. Whenever negative caching, authoritative origin checks, or background refreshes exist, measure actual origin calls directly.

### 12.4. Load testing must evaluate tenant fairness

One noisy enterprise tenant can monopolize cache space, connection pools, and QPS, starving smaller tenants. Measure p99, hit rates, and origin load by **bounded cohorts** where helpful, leaving granular per-tenant drilldowns to access-controlled logs/analytics. **Never put `tenantId` directly into Prometheus metric labels.**

## 13. Write a workload contract before writing the load script

A concise test contract should specify:

```text
Workload name: catalog_hot_tail_v1
Scope: GET /api/products/{id}
Environment: dedicated staging with synthetic dataset
Source fixture: catalog_fixture_v1, 10000 seeded IDs
Hot set: first 200 ranks (2%)
Hot traffic share: 80%
Tail traffic share: 20%
Payload sizes: conditioned on rank/cohort
Arrival rate: 100 → 250 → 400 req/s
Traffic mode: open-loop scheduled arrivals
Read/write mix: read-only scenario; writes separate scenario
Cache states: cold, Redis-only warm, both warm
Expected responses: 200 only for seeded IDs
Seed and rank-to-ID mapping: specified
Metrics: achieved RPS, dropped iterations, p99, errors,
         L1/L2 hit/miss, origin QPS, Redis p99, memory
```

**These figures are completely illustrative.** Replace them with measurements from your real system. The goal is an **auditable test contract** so reviewers understand why a distribution was chosen and where its validity ends.

### 13.1. Fixture IDs must match the request generator

If the script requests `P00001 ... P10000`, the DB must actually contain those exact IDs. Otherwise `http_req_failed` spikes on 404s or you accidentally benchmark negative caching.

To test invalid IDs, declare an explicit 404 ratio separately instead of mixing thousands of unintended 404s into a "healthy cache hit" run.

### 13.2. Measure sizes at multiple points along the pipeline

```text
DB row size
  → ProductCacheDto Java object
  → Serialized Redis payload bytes
  → HTTP response bytes (before compression)
  → HTTP wire bytes (after compression)
```

Each stage incurs distinct overhead. When `gzip`/Brotli is enabled, record compression level/policy, CPU impact, and wire size; **JSON file size on disk does not automatically match Redis payload bytes**.

### 13.3. Add distribution acceptance tests

Before running load against a live stack, generate 100,000 sampled keys **offline with zero network calls** and verify:

- Hot-group share lands near the target (e.g., 80%).
- Distinct hot and tail counts match expectations.
- Every generated ID exists in the fixture.
- Rank 1 and top-10 shares fit the intended curve.
- Payload size distribution after key → fixture lookup matches target stats.
- Popularity–size correlation holds as specified.

**Never call a k6 script "realistic" just because a comment says "Zipf"**; statistically verify the sampler output itself.

## 14. k6: open-loop example with a seeded hot-set and long-tail distribution

The script below uses standard k6 JavaScript APIs. It models a **synthetic GET-only scenario** against a test service pre-seeded with 10,000 products; it does not configure Caffeine/Redis itself and must never run against production.

### 14.1. Access model

- Top 2% ranks (200 keys) receive ~80% of requests.
- Bottom 98% ranks (9,800 keys) receive ~20%.
- Each rank maps deterministically to a unique ID with no collisions.
- Key selection depends on the **test iteration index**, keeping choices reproducible for a given index (rather than depending directly on each VU's `Math.random()`).
- Payload size is **never randomized per request**; it lives in the pre-seeded origin fixture for each ID.

### 14.2. k6 script with thresholds and dropped-iteration tracking

```javascript
import http from "k6/http";
import exec from "k6/execution";
import { check } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8080";
const PRODUCT_COUNT = 10_000;
const HOT_COUNT = 200;
const HOT_PROBABILITY = 0.80;
const SEED = 20261205;

export const options = {
  scenarios: {
    product_reads: {
      executor: "ramping-arrival-rate",
      startRate: 100,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 600,
      stages: [
        { target: 100, duration: "2m" },
        { target: 250, duration: "3m" },
        { target: 400, duration: "4m" },
        { target: 100, duration: "2m" },
      ],
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(99)<300"],
    dropped_iterations: ["count==0"],
  },
  discardResponseBodies: false,
};

// Simple PRNG strictly for reproducible synthetic fixture selection,
// never for security/cryptography.
function nextRandom(state) {
  state.value = (Math.imul(state.value, 1664525) + 1013904223) >>> 0;
  return state.value / 4294967296;
}

function chooseProductRank(iterationNumber) {
  // k6 scenario iterationInTest is indexed per scenario.
  // Same iteration index + SEED -> same key within this test.
  const state = {
    value: ((iterationNumber >>> 0) ^ SEED) >>> 0,
  };
  const hot = nextRandom(state) < HOT_PROBABILITY;
  const withinGroup = nextRandom(state);

  if (hot) {
    return Math.floor(withinGroup * HOT_COUNT);
  }
  return HOT_COUNT +
      Math.floor(withinGroup * (PRODUCT_COUNT - HOT_COUNT));
}

function rankToProductId(rank) {
  // 7919 is coprime with 10000:
  // maps ranks 0..9999 -> unique IDs 1..10000.
  // DB fixture must use the exact same mapping.
  const id = ((rank * 7919) % PRODUCT_COUNT) + 1;
  return "P" + String(id).padStart(5, "0");
}

export default function () {
  const iteration = exec.scenario.iterationInTest;
  const rank = chooseProductRank(iteration);
  const productId = rankToProductId(rank);

  const response = http.get(
    BASE_URL + "/api/products/" + encodeURIComponent(productId),
    {
      tags: {
        // Bounded metric tags; never tag productId, rank, or cache key.
        route: "/api/products/{id}",
        traffic_class: "product_read",
      },
      timeout: "3s",
    },
  );

  check(response, {
    "seeded product returns 200": (r) => r.status === 200,
  });
}
```

### 14.3. Limitations of this example to understand

1. `Math.imul`/PRNG provides **reproducible** synthetic ID selection; it is neither a cryptographic RNG nor a continuous Zipf sampler. This is a simple **hot-tail mixture**.
2. `iterationInTest` follows k6 scenario semantics; arrival ordering and **iteration index → wall-clock time** alignment can shift if k6 delays or drops VUs. The seed reproduces the per-index sequence, **not an identical wall-clock execution schedule across runs**.
3. `rankToProductId` guarantees 10,000 collision-free IDs because 7919 is coprime with 10,000; **the DB fixture must enforce the exact same mapping**.
4. `ramping-arrival-rate` sets target arrivals; **if `dropped_iterations > 0` or achieved RPS trails offered RPS**, the run failed to deliver the committed load.
5. The `300ms` p99 and 1% failure thresholds are **illustrative assumptions**, not universal SLOs. Adjust them if production demands 100ms or zero stale results on sensitive actions.
6. Target **only synthetic test endpoints**; this script includes no user auth and does not represent authenticated multi-tenant workloads. For authenticated endpoints, supply cohort test credentials without hardcoding secrets.
7. `check()` tracks logical checks separately; 404 status handling in `http_req_failed` obeys k6's expected-response configuration. Inspect both **check failures** and status breakdowns rather than relying on one threshold.
8. `discardResponseBodies=false` enables payload verification at extra client memory/CPU cost; discard bodies if measuring pure latency without body checks, and never enable discard while claiming response content was validated.
9. JS executes inside every VU; large keyspaces require watching generator CPU and memory closely.

### 14.4. Important notes on PRNG design

Using `iterationNumber >>> 0` applies a 32-bit unsigned integer input; after \(2^{32}\) iterations it wraps around, potentially repeating cycles in massive soak tests. Multi-billion-iteration runs need a longer-period PRNG and richer seeding. Moreover, choosing a deterministic PRNG **does not automatically make the access distribution match production**.

### 14.5. How to run in an authorized environment

```bash
BASE_URL=http://localhost:8080 k6 run product-hot-tail.js
```

This shows POSIX shell syntax. In PowerShell, set `$env:BASE_URL` before invoking `k6`; always verify you target a controlled test endpoint and never an external or production URL.

**This lesson provides code and methodology; it makes no claim that the script has been executed here, produced benchmark numbers, or matches pre-installed tooling versions on your machine.**

## 15. Simulating true Zipf: CDF or alias sampling

A hot-tail mixture is intuitive, yet lacks the smooth rank decay of Zipf. When production measurements indicate Zipf-like `P(rank = i)`, build a **CDF sampler**:

```text
Given: N, s
weights[i] = 1 / (i + 1)^s    for i in 0..N-1
Z = sum(weights)
CDF[i] = sum(weights[0..i]) / Z

Sample u uniform(0,1)
Find first index i where CDF[i] >= u
Return rank i
```

### 15.1. Why not linearly scan the CDF on every request?

At `N = 1,000,000`, linear search costs `O(N)` per request, pinning load-generator CPUs and depressing achieved RPS. Use binary search `O(log N)` or the alias method (`O(1)` sampling after `O(N)` setup) for high-throughput traffic.

### 15.2. Never duplicate millions of raw keys in each VU's RAM

Giving every k6 VU its own million-element array causes load-generator OOM across hundreds of VUs. Instead:

- Use a deterministic rank → ID formula backed by seeded DB fixtures.
- Use `SharedArray` or shared read-only structures appropriate to your k6 runtime.
- Size `N` to represent the measured active working set.
- Partition by cohort rather than cloning full raw payloads.

### 15.3. Validate the fitted distribution

Compare against production metrics:

- Traffic share of top 1, top 10, top 100, and top 1%.
- Rank CDF and distinct keys per time window.
- Cache reuse distance / stack distance where available.
- Observed hit rate under identical cache capacity and TTL.
- Temporal hot-key shifts.

A Zipf exponent `s` that matches top ranks yet mismodels the long tail skews **cold misses and eviction pressure**. Whenever Zipf diverges from empirical data, stick to the **empirical distribution**, mixture models, or Markov/session models.

### 15.4. Non-stationary Zipf

Suppose promotions flip top rankings mid-run:

```text
Phase 1: Rank(P42)=1
Phase 2: Rank(P99)=1
```

Tests must **permute the rank mapping across phases** while keeping underlying IDs, sizes, and versions realistic. Changing only RPS without rotating hot identities misses warm-up cost during hot-set shifts.

## 16. Combining popularity and size without breaking correlation

### 16.1. Conditional fixture generation

Never pick `size = random(p50..p99)` independently after drawing a rank while ignoring cohort. Instead:

```text
For each synthetic key ID:
  rank group = hot | medium | tail
  tenant cohort = enterprise | standard
  data class = product | search | preference
  sample size from measured P(size | group, cohort, class)
  create valid DTO with approximately that encoded byte size
  seed authoritative source
```

Store the **fixture seed and generated dataset checksum** in every report for reproducibility, without pushing dataset identifiers into metric labels.

### 16.2. Tie size to the key, not to each request

Wrong:

```text
Request 1 for P42 → size = 1 KiB
Request 2 for P42 → size = 96 KiB
```

Unless a write/version bump happened between those two requests, `P42` must not spontaneously change size. Bind payload size to the synthetic resource snapshot and change it only during **intentional write events**.

### 16.3. Testing payload size changes after writes

```text
t1 Product P42 v7 = 2 KiB
t2 User reads P42 v7 from cache
t3 Writer updates P42 v8 = 40 KiB
t4 DB commit + invalidation event
t5 Reader must see v8 within freshness contract
t6 Cache fills bigger value; memory/eviction may change
```

Track correctness/versioning, DB QPS, Redis bytes written, and Caffeine memory/evictions simultaneously. Measuring only throughput hides stale-fill races and cache thrashing triggered by payload growth.

### 16.4. Size correlation also drives network tail latency

If hot keys carry large payloads, frequent Redis reads can saturate network I/O or serialization CPU even at a 99% hit rate. If hot keys are tiny, per-request CPU and key lookup overhead dominate instead.

Realistic benchmarks watch **request-weighted response bytes** and **retained cache memory**, not merely unweighted mean key size.

## 17. Adding writes and invalidation to load tests

Read-only tests may suit immutable catalog snapshots, yet fail for product pricing, inventory views, sessions, and ACLs.

### 17.1. Example write mix

```text
GET product view:           80%
Search/list query:         12%
Update product metadata:    5%
Delete/disable products:    1%
Other uncached reads:       2%
```

Test sensitive mutations only in authorized synthetic environments. Never capture production writes and replay them into a live system.

### 17.2. Write distributions are rarely uniform

Hot products often attract both heavy read volume **and** frequent writes (e.g., price updates). Repeated updates constantly invalidate hot keys, lowering achievable hit rates below read-only assumptions.

Model writes conditionally:

\[
P(\text{write to key}\mid \text{read popularity},\ \text{tenant},\ t)
\]

Account for clustered batch updates rather than assuming uniformly spaced mutations.

### 17.3. Invalidation strategy shapes load behavior

| Strategy | Load characteristic | What to verify |
| --- | --- | --- |
| Evict after DB commit | Post-write miss triggers origin reload | Concurrent read/write & stale-fill guard |
| Versioned key/generation | Old key stops matching new revision lookup | Metadata & namespace churn |
| Write-through | Source and cache update together | Dual-write / commit failures |
| Write-behind | Delayed flush and buffering | Data loss, ordering, backpressure |
| TTL-only | Staleness bounded by TTL | Hard freshness bound & expiry waves |

Never switch strategies mid-comparison and compare raw hit rates as if conditions stayed equal. Document both behavior and failure modes.

### 17.4. Testing write-after-read races

```mermaid
sequenceDiagram
    participant R as Reader/loader
    participant DB as Authoritative DB
    participant W as Writer
    participant C as Cache
    R->>DB: Load product v7
    DB-->>R: v7 (slow response)
    W->>DB: Commit product v8
    W->>C: Evict / bump revision
    R->>C: Put v7 after evict
    Note over R,C: Stale resurrection risk
```

Use deterministic latch/barrier tests to verify whether an old loader can resurrect `v7`. **Random load alone rarely proves race absence**; pair statistical load tests with deterministic fault-injection race tests.

### 17.5. Negative caching must never mask origin errors

If a DB timeout during a load test produces 404s that get cached as `NOT_FOUND`, apparent hit rates rise while API correctness collapses. Separate outcomes clearly:

```text
VALID_NOT_FOUND
SOURCE_TIMEOUT
CACHE_MISS
UNAUTHORIZED
```

Never mistake cached 404s from an origin outage for "effective caching".

## 18. TTL, eviction, and working-set churn belong together

A cache is never properly stress-tested if keys sit statically pre-warmed without writes or expirations.

### 18.1. TTL drives both miss waves and freshness

Suppose:

```text
Hot-key TTL = 60s
Write rate = 5 updates/s
Redis maxmemory near ceiling
```

Misses arise from multiple causes:

- First access / cold start.
- TTL expiration.
- Capacity eviction.
- Explicit post-write invalidation.
- Schema/version migration.
- Redis transport errors or corrupt payloads.

Never lump every miss into one uncategorized bucket when analyzing results. Report per-cause counters **only when the cache provider supplies reliable metrics** — never invent eviction reasons from guesswork.

### 18.2. TTL jitter and expiry waves

Pre-warming 100,000 keys over a few seconds with a flat 300s TTL causes all of them to expire together 5 minutes later. Tests must run **past the expiration boundary**, rather than stopping immediately after warm-up.

TTL jitter:

\[
TTL_{\text{key}}=TTL_{\max}-J,\qquad 0\leq J\leq \Delta
\]

With a 300s hard freshness limit and `Δ = 40s`, effective TTL spans 260..300s without breaching the upper bound. Per-key jitter spreads expirations smoothly, yet **never replaces version/invalidation consistency**.

### 18.3. Eviction policy and working set

A `maximumSize(20,000)` cache might face an 8,000-key hot set alongside 100,000 distinct tail keys per hour. Actual hit rate depends on Caffeine's admission/eviction policy and arrival sequence; `20,000 > 8,000` alone never guarantees hot keys stay resident.

Tests should:

- Monitor Caffeine `estimatedSize` and eviction counters.
- Monitor Redis `evicted_keys`, `used_memory`, and server CPU.
- Run identical workloads across multiple capacity budgets.
- Compare origin QPS and p99 before and after adjusting memory caps.
- Watch tail latency when key churn stresses GC and memory allocation.

### 18.4. Testing quotas and cache thrashing

Example:

```text
hot working set total: 40,000 distinct keys
Caffeine local max:     5,000 keys
Redis capacity:        smaller than retained bytes of hot set
```

The system continuously evicts and reloads entries. A short benchmark warming only 5,000 keys completely misses thrashing. Run workloads long and wide enough that **working sets exceed both L1 and L2 capacities** within safe source budgets, without DoSing shared environments.

## 19. Cache stampedes under real load: single-key vs multi-key

A cache-aside path can run smoothly in steady state yet collapse upon Redis restart or synchronized TTL expiration.

### 19.1. Hot-key thundering herd scenario

```text
t0 Redis P42 TTL expires
t1 500 requests for P42 arrive within 50ms
t2 All Caffeine L1 instances miss or were invalidated
t3 Apps hit Redis → miss
t4 Without single-flight, multiple DB/API loads trigger for P42
```

In load tests, instrument beyond plain `cache hits`:

```text
source calls for P42 (via test fixture/audit, never production metric labels)
total origin calls/s
loader in-flight
cache load duration p99
DB connection pool wait
timeout/retry count
```

**Never create a `product_id=P42` Prometheus label in production** just to track one key; rely on test-fixture counters or tightly scoped trace sampling.

### 19.2. Per-key single-flight and global bulkheads

- `Caffeine.get(key, loader)` coalesces concurrent loads **for the same key inside a single cache instance**.
- Across 12 JVMs talking to Redis, each JVM may still fire its own origin fetch without cross-pod coordination.
- 2,000 distinct cold keys derive zero protection from per-key single-flight.
- You still need a **global origin concurrency/rate budget**, bounded queues, and strict retry caps.

Test independently:

1. 1 hot key at 1,000 RPS.
2. 1,000 distinct cold keys at 1,000 RPS.
3. 100 hot keys expiring simultaneously.
4. Redis L2 outage combined with cold L1.
5. Tenant-wide version invalidation retiring old keys cleanly.

### 19.3. Never inflate TTL arbitrarily to mask origin overload

Longer TTLs raise hit rates at the expense of wider staleness windows; price, stock, and permission boundaries must enforce freshness and transaction invariants per contract. Verify **post-update freshness**, not just lower QPS.

### 19.4. Loader recovery still demands data correctness

A loader reading `v7` prior to a `v8` commit that populates after eviction can resurrect `v7`. Even with `sync=true` or distributed locks, domain-critical paths still require source versions, generations, or fencing tokens. Assert output versions relative to commit timestamps in your experiments.

## 20. Comparing Caffeine L1, Redis L2, and Spring Cache properly

### 20.1. Classifying cache lookups

Every request takes one path:

```text
L1 hit                           → touches neither Redis nor DB
L1 miss, Redis hit               → touches Redis, skips DB
L1 miss, Redis miss, source load → hits DB/API
L1 miss, Redis error             → fallback or controlled error
Invalid Redis value              → never counted as business HIT_VALID
```

This classification isolates **true origin avoidance** rather than adding tier metrics with mismatched denominators.

### 20.2. Never assume Spring Cache automatically chains L1 → L2

Declaring `@Cacheable` and multiple `CacheManager` beans does not create a coherent hierarchical cache. When testing "Caffeine + Redis", verify the real runtime architecture:

- Is Caffeine acting as a near-cache or an unrelated region cache?
- Where does Redis lookup occur after an L1 miss?
- Does an L2 hit populate L1?
- Does Redis eviction fan out to invalidate all L1 nodes?
- Which TTL enforces the hard freshness bound?
- Does Spring proxy self-invocation accidentally bypass `@Cacheable`?

**Inspect actual execution paths and instrumentation** rather than trusting bean names or build dependencies.

### 20.3. Caffeine stats

With Caffeine:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

com.github.benmanes.caffeine.cache.Cache<String, ProductView> cache =
    Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();
```

`ProductView` is an application-defined DTO. `recordStats()` exposes provider-level hit, miss, load, and eviction counters — **it does not create per-key time series**.

Compute `cache.stats().hitRate()` over a test phase using counter deltas between phase start and end, since cumulative stats from creation include pre-test warm-up.

### 20.4. Redis latency and memory

Redis server-wide `keyspace_hits`/`keyspace_misses` mix all clients, sessions, and locks together, distorting app-region behavior. Instrument application-side Redis lookup hits, misses, and errors separately alongside command latency.

Watch:

- Client Redis `GET`/`SET` latency p95/p99.
- Server CPU, memory/RSS, evictions, and connected clients.
- Network bytes in/out, command queues, and replica lag.
- Redis timeouts, reconnects, and failovers.
- Application serialization/deserialization CPU and payload byte sizes.

### 20.5. Spring Cache annotations and authorization paths

`@Cacheable` skips the method body on hits; putting authorization checks solely inside the cached method means "fast cache hits" silently bypass security. Enforce permission guards at a boundary invoked on every call, and verify both hot/cold hits across authorized and revoked users.

### 20.6. Prevent instrumentation overhead from skewing benchmarks

High-cardinality labels like `cache_key` or `user_id` add heavy serialization and ingestion overhead that can degrade CPU and memory mid-test. Emit metrics by **bounded region/tier/outcome**, keeping key-level hot lists in restricted traces or test artifacts.

## 21. Minimum metrics suite for a load test report

| Layer | Metrics | Interpretation |
| --- | --- | --- |
| Generator | Target RPS, achieved RPS, `dropped_iterations` | Did offered load actually reach the target? |
| HTTP/API | p50/p95/p99, errors, timeouts, status breakdown | End-to-end client experience |
| Spring application | RPS by bounded route, thread pools, GC, CPU | Did the app saturate before Redis? |
| Caffeine L1 | Hits/misses, loads, evictions, estimated size | Does local memory fit the working set? |
| Redis client | GET/SET p99, timeouts, pool wait, retries | L2 network and connection health |
| Redis server | CPU, `used_memory`/RSS, evicted keys, replica lag | Server/cluster resource bottleneck |
| Origin | Source calls/s, p99, DB active queries, pool wait | Miss storm or SQL fan-out? |
| Warm/refresh | In-flight, queues, accepted/rejected tasks | Is background work starving foreground calls? |
| Correctness | `sourceVersion` mismatch, stale served, invalid payloads | Fast but serving bad data? |
| Security | Unauthorized cache hits served, cross-tenant leaks | Any scope/auth bypass? |
| Resources | JVM heap/RSS, allocation rates, GC pauses | Payload/object-graph pressure? |
| Telemetry | Scrape/ingest errors, active series count | Are the measurements intact and trustworthy? |

### 21.1. Measure SLOs end-to-end

`Redis p99 = 2ms` does not mean `API p99 = 2ms`; auth, JVM scheduling, serialization, thread queues, origin fallbacks, and network serialization often dominate latency.

### 21.2. A metric means nothing without an exact definition

"`cache hit rate`" might refer to:

- Caffeine local hit fraction.
- Redis conditional hit fraction.
- Logical requests avoiding the origin source.
- Calls returned from the Spring Cache interceptor.

**Never compare ratios with mismatched denominators.** Similarly, distinguish one logical origin load from the number of underlying SQL statements it issues.

### 21.3. p99 and sample size

p99 estimates the 99th percentile of **observed samples**. Short phases with too few requests make p99 noisy; collect adequate sample counts and note uncertainty.

Never cite:

```text
p99 = 10ms, sample count = 20
```

as proof of capacity compliance. Inspect timeouts, dropped/failed calls, confidence intervals, and aggregate histograms properly.

### 21.4. Prometheus classic histograms

With histogram buckets, `histogram_quantile` estimates quantiles from configured boundaries:

```promql
histogram_quantile(
  0.99,
  sum by (le, cache_name) (
    rate(cache_load_duration_seconds_bucket[5m])
  )
)
```

This illustrates a **custom histogram name**; verify actual exporter names and classic histogram bucket semantics. Never **average per-pod p99 values** and report the result as cluster-wide p99.

### 21.5. Never multiply metric labels per key

Good:

```text
cache_lookup_total{cache_name="productViews",tier="l1",outcome="miss"}
```

Bad:

```text
cache_lookup_total{cache_key="tenantA:P42",tier="l1",outcome="miss"}
```

Across 1 million keys, per-key labels create massive time-series cardinality that crashes telemetry or distorts the benchmark itself. Log hot IDs to a separate test output file — **never emit them as Prometheus labels**.

## 22. Throughput, latency, and queueing: don't just plot a single RPS curve

### 22.1. Saturation regimes

As arrival rates climb:

```text
Low load:    p99 stays nearly flat, errors low
Near limit:  p99 begins climbing, pool waits/queues build
Over limit:  timeouts, 503s, shedding, achieved RPS < offered RPS
```

Do not chase a "1-second peak RPS record". Valid capacity claims require:

- Sustained RPS.
- Compliance with latency SLOs and error budgets.
- Sufficient headroom on source, Redis, and heap.
- Stability across multiple TTL cycles.
- Verified data and authorization correctness.

### 22.2. Queue wait time vs service execution time

A 10ms SQL query waiting 200ms for a connection pool slot creates a 210ms loader latency; SQL execution dashboards alone miss queue time. Measure every segment:

```text
HTTP request duration
application queue/thread wait
Redis pool wait + command duration
DB connection pool wait
SQL execution duration
serialization/deserialization duration
```

Merely enlarging the DB connection pool rarely increases sustainable capacity; too many concurrent queries often slow the database further.

### 22.3. Account for timeouts and failures in latency distributions

If client timeout is 3 seconds and you report p99 exclusively over HTTP 200 completions, **the slowest requests disappear from the metric**. Always report:

- p99 of completed HTTP calls.
- Timeout and error counts and rates.
- Dropped scheduled iterations.
- Target vs achieved load.
- Server-side request latency histograms where instrumented.

Never mix capped `3s` timeout spikes blindly into an unannotated average/histogram without explaining the tool's measurement semantics.

### 22.4. Step load incrementally

```text
100/s → 250/s → 400/s → 600/s ...
```

Hold each plateau long enough for queues, TTLs, and cache working sets to stabilize. Advance steps against explicit **stop criteria**; abort before origin headroom collapses, 5xx surges, or Redis triggers failover.

### 22.5. Passing steady state does not prove burst resilience

A cluster handling 1,000 steady RPS can fall over under a 10-second 6,000 RPS spike due to:

- Connection pool limits and rate limiters.
- Cold entries or aligned key expirations.
- JVM allocation spikes and GC pauses.
- Redis command queues and NIC saturation.
- Hot-key lock contention.
- Retry amplification.

Test bursts explicitly with scheduled open-loop arrivals instead of extrapolating from steady averages.

## 23. Fair A/B comparisons between cache configurations

Suppose you compare:

```text
A: Caffeine maximumSize=20,000, TTL=60s
B: Caffeine maximumSize=50,000, TTL=120s
```

**B doubles TTL and may violate the freshness contract if hard TTL is 60s.** Never select B solely on higher hit rate if it breaches domain correctness. Evaluate both performance and correctness together.

### 23.1. Keep these variables invariant

- **Exact same workload trace/distribution** and PRNG seed.
- Same origin dataset and key/value size distribution.
- Same hardware, pod replicas, and Redis topology.
- Same arrival schedule and read/write operation mix.
- Same starting cache state (cold vs warm).
- Same background jobs, JVM heap/GC flags, and telemetry.
- Same schema, compression, auth, and DB indexes.
- Comparable network conditions, repeated across trials to smooth noise.

If run B inherits a warm Redis instance from run A, B receives an unfair advantage. Reset state consistently inside your isolated test environment without `FLUSHALL`ing shared instances.

### 23.2. Vary one major axis per experiment

Changing TTL, size, eviction policy, serializer, key format, and concurrency simultaneously makes causal attribution impossible. Structure a clear experiment matrix:

| Run | L1 size | L1 TTL | Redis TTL | Workload |
| --- | ---: | ---: | ---: | --- |
| A | 20,000 | 60s | 120s | Baseline fixture |
| B | 50,000 | 60s | 120s | Same fixture |
| C | 20,000 | 45s | 120s | Same fixture |
| D | 20,000 | 60s | 90s | Same fixture |

Values are **illustrative**; test only combinations complying with data freshness policy. A longer L1 TTL than L2 is safe only if `sourceVersion`/authoritative validation enforces freshness end-to-end — and you prove that path works.

### 23.3. Never optimize solely for hit rate

Example comparison:

| Run | Hit rate | API p99 | Origin QPS | JVM heap | Data correctness |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 88% | 110ms | 600/s | 1.4 GiB | PASS |
| B | 93% | 96ms | 350/s | 2.2 GiB | PASS |
| C | 98% | 80ms | 130/s | 1.5 GiB | FAIL: stale price |

These numbers are **hypothetical**. Run C looks fastest yet **fails correctness**, disqualifying it immediately. Run B might strain JVM heap/GC budgets on smaller pods. Decisions must weigh multiple criteria.

### 23.4. Repeat trials and inspect variance

Single runs suffer noise from JIT compilation, GC cycles, OS page cache, Redis `BGSAVE`, DB checkpoints, and noisy neighbors. Therefore:

- Warm JIT and connection pools consistently before steady-state measurement.
- Repeat identical independent trials.
- Report variance and distributions, not one cherry-picked p99.
- Randomize trial order when possible to detect environmental drift.
- For cold-start tests, **never pre-warm caches or JIT in ways that erase the cold condition under test**.

Every A/B conclusion must disclose environment details, trial count, variance, and potential sources of bias.

## 24. Cache cost model: measure net benefit instead of raw hit counts

Caching saves origin calls at the expense of:

- Caffeine JVM heap and GC pressure.
- Redis RAM, CPU, network bandwidth, and replication traffic.
- Serialization/deserialization overhead.
- Extra invalidation messaging.
- Added code complexity and staleness risk.
- Metrics, tracing, and operational monitoring.

### 24.1. Request-weighted latency approximation

Suppose:

```text
P(L1 hit)                      70%
P(L1 miss & Redis hit)         24%
P(go source)                    6%

Latency L1 hit                  0.2 ms
Latency Redis hit path          2 ms
Latency source path            35 ms
```

Simple expected latency (assuming fixed per-path times):

\[
E[T] = 0{.}70(0{.}2) + 0{.}24(2) + 0{.}06(35)
= 2{.}72\text{ ms}
\]

**This approximates the mean, not p99.** Real workloads exhibit queuing, GC pauses, timeouts, and skewed sizes; that 6% origin miss slice frequently dominates p99.

### 24.2. Source calls saved

With `10,000 logical reads` and `600 requests` hitting the origin:

```text
Request-level source avoidance = (10000 - 600) / 10000 = 94%
```

If single-flight coalesces those 600 misses into 250 loader calls, or if each loader runs multiple SQL statements, one avoided request does not map 1:1 to one saved SQL query. Report all of:

- Logical reads.
- Source-needing requests.
- Unique origin load invocations.
- Actual SQL/external API calls.
- Origin bytes transferred and CPU used.

### 24.3. Cost of warming

Pre-warming 20,000 keys consumes 20,000 origin reads and Redis writes. If only 5,000 of those keys get read over the next hour, much of that warm work went wasted; if hot keys avoided 1 million origin reads, warming paid off.

Measure **warm usefulness**:

```text
verified warm fills
warm entries actually read before expiry
estimated origin reads avoided by warm
additional source/Redis CPU/network
warm-induced API p99 change
```

Never enable "pre-warm all keys" simply to inflate hit rates at the start of a benchmark.

### 24.4. Memory vs throughput tradeoffs

Expanding Caffeine reduces Redis `GET`s and DB reads while consuming heap and raising GC overhead. Enabling compression shrinks Redis network volume at the expense of CPU. Test across **varied workload mixes and payload sizes** so you do not overfit to one point.

### 24.5. Infrastructure and financial cost modeling

If evaluating cloud spend, ground estimates in observed telemetry:

```text
Redis RAM provisioned
JVM RSS × replicas
DB CPU/IO saved
Network egress
SLO/reliability incidents prevented
```

**Never invent dollar savings** without real billing rates, cloud pricing, and production traffic data. Performance numbers alone do not form an economic model.

## 25. Unit-testing access distributions: validate samplers before running load

Before executing k6, unit-test sampler behavior in Java. The snippet below demonstrates a seeded hot/tail sampler; **it is not the k6 script**, but verifies statistical behavior in isolation.

### 25.1. Hot-tail mixture sampler

```java
package example.loadmodel;

import java.util.SplittableRandom;

public final class HotTailSampler {
    private final int totalKeys;
    private final int hotKeys;
    private final double hotProbability;
    private final SplittableRandom random;

    public HotTailSampler(
            int totalKeys,
            int hotKeys,
            double hotProbability,
            long seed) {
        if (totalKeys < 2
                || hotKeys <= 0 || hotKeys >= totalKeys
                || !Double.isFinite(hotProbability)
                || hotProbability <= 0.0 || hotProbability >= 1.0) {
            throw new IllegalArgumentException("invalid workload model");
        }
        this.totalKeys = totalKeys;
        this.hotKeys = hotKeys;
        this.hotProbability = hotProbability;
        this.random = new SplittableRandom(seed);
    }

    public int sampleRank() {
        if (random.nextDouble() < hotProbability) {
            return random.nextInt(hotKeys);   // [0, hotKeys)
        }
        return hotKeys + random.nextInt(totalKeys - hotKeys);
    }
}
```

With `totalKeys = 10,000`, `hotKeys = 200`, and `hotProbability = 0.80`, this samples uniformly **within the hot group** and **within the tail group**, rather than modeling a smooth Zipf rank gradient. It exhibits clear locality skew without modeling rank decay inside the top set.

### 25.2. JUnit test checking group share and rank bounds

```java
package example.loadmodel;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class HotTailSamplerTest {
    @Test
    void hotShareAndRankBoundsAreCloseToTheModel() {
        var sampler = new HotTailSampler(10_000, 200, 0.80, 42L);
        int draws = 100_000;
        int hot = 0;

        for (int i = 0; i < draws; i++) {
            int rank = sampler.sampleRank();
            assertTrue(rank >= 0 && rank < 10_000);
            if (rank < 200) {
                hot++;
            }
        }

        double observedHotShare = (double) hot / draws;
        assertEquals(0.80, observedHotShare, 0.015);
    }

    @Test
    void sameSeedProducesSameSequence() {
        var a = new HotTailSampler(10_000, 200, 0.80, 42L);
        var b = new HotTailSampler(10_000, 200, 0.80, 42L);

        for (int i = 0; i < 10_000; i++) {
            assertEquals(a.sampleRank(), b.sampleRank());
        }
    }
}
```

**Note:** A ±1.5 percentage-point tolerance is fairly wide at `n = 100,000` for Bernoulli `p = 0.8`; this unit test guards primarily against major regressions rather than proving full goodness-of-fit. To validate detailed empirical or Zipf curves, compare CDFs, quantiles, confidence intervals, or run K-S / chi-square tests under valid statistical assumptions.

### 25.3. Test distinct keys and temporal shifts

A buggy sampler hitting an 80% hot share might still pick only **one single hot key** repeatedly. Check:

- Distinct hot ranks observed after N draws.
- Distribution across hot ranks.
- Top-rank hit shares.
- Tail unique key count.
- Reuse distance.
- Shifts across phase boundaries.

**Never declare a workload realistic from a single group-share check.**

### 25.4. Test size ↔ popularity

When seeding fixtures, every `rank` maps to a fixed `expectedSize`. Verify:

```text
Generate 100,000 requests
Look up sizeByRank[rank]
Compute:
  mean bytes per unique key
  mean bytes per request
  p50/p90/p95/p99 payload bytes per request
  top 200 traffic share and total bytes share
Compare with target distribution and source measurements
```

If key frequencies match while request-weighted byte sizes drift, Redis network, CPU, and JVM GC predictions will be wrong.

### 25.5. Test that the generator leaks zero keys into metrics

In k6, restrict `tags` to bounded route templates, traffic classes, and cohorts — never `id`, rank, or query strings. On the server side, run 1,000 distinct keys against a Micrometer `SimpleMeterRegistry` and assert meter counts stay flat. **A load test that blows up telemetry cannot produce trustworthy metrics.**

## 26. Integration test environment: matching production on critical axes

### 26.1. Topology

A representative setup:

```text
Load generators
    ↓
Ingress / API gateway / auth test
    ↓
N Spring Boot JVMs with Caffeine L1
    ↓
Redis Cluster / Sentinel / production-like topology
    ↓
PostgreSQL primary + read replicas (if used in production)
```

Even if budget limits scaling to **100% of production pod counts**, recognize how topology shortcuts skew results:

- A single JVM misses multi-JVM cold-start duplicate origin fetches.
- Standalone Redis misses Cluster hash slots, hot shards, and failovers.
- A PostgreSQL mock hides real query plans, indexes, and connection pools.
- An in-memory Redis fake skips serialization, network I/O, and eviction behavior.

### 26.2. Mocks have value, but cannot replace integration load tests

Unit tests with fake repositories shine for checking:

- TTL, cache key, version guard, and invalidation logic.
- Deterministic concurrency races.
- Error fallbacks.
- Source concurrency gate enforcement.

Measuring throughput, capacity, and Redis p99, however, demands real components or high-fidelity equivalents. A 1ms mock hides a 40ms p99 SQL query.

### 26.3. Seed DB indexes and statistics realistically

Inserting 2 million rows is not enough. The query planner needs realistic indexes and table statistics; skewed key popularity affects buffer-cache residency and disk I/O. Shrinking the DB until the entire table fits in RAM understates origin miss costs.

Record DB version, schema/indexes, data volume, connection pool size, replica lag, and concurrent background load.

### 26.4. Redis persistence and eviction settings

Document for test Redis:

```text
Redis version / mode
maxmemory / maxmemory-policy
RDB/AOF persistence settings
replication/read preference
network latency/bandwidth
TLS/compression/serializer
connection pool
```

If production runs `allkeys-lru` under tight memory, testing with `noeviction` and abundant RAM distorts memory and hit-rate measurements. **Never claim one eviction policy outperforms another without running both under the same workload.**

### 26.5. Clock and time semantics

Redis and Caffeine measure time differently; clock skew, replica lag, and refresh cycles influence freshness. Inject controllable clocks/tickers in deterministic unit tests, and track system clocks and phase boundaries carefully during live load runs.

### 26.6. Network topology and TLS

Localhost Redis has far lower p99 than cross-AZ traffic. Account for:

- Same-AZ vs cross-AZ RTT.
- TLS handshakes and connection reuse.
- Packet loss and network jitter.
- Serialization CPU and payload compression.
- Proxy and load-balancer queueing.

Throughput recorded against a local Redis container never transfers directly to cross-region production.

## 27. Load and fault scenario matrix

| Scenario | Construction | What to prove |
| --- | --- | --- |
| Uniform baseline | Uniform IDs, identical value sizes | Control baseline for comparison |
| Realistic hot-tail | 2% hot keys receive 80% requests | Locality hits and Redis/origin load |
| Zipf-like | Fit rank curve from telemetry | Top-rank gradient and long-tail pressure |
| Hot-set shift | Rotate ranks for campaign event | Cache adaptation and miss surge |
| Size heterogeneity | Payloads 0.5–120 KiB by cohort | Memory, bandwidth, and p99 impact |
| Popularity–size skew | Distinct size curves for hot keys | Request-weighted bytes |
| Multi-tenant skew | One cohort drives bulk of RPS | Fairness, isolation, eviction impact |
| Cold L1 / warm Redis | Roll fresh JVMs while preserving L2 | Local warm cost and Redis QPS |
| Cold L1 / cold Redis | Reset test caches cleanly | Origin stampede protection / bulkheads |
| Redis near `maxmemory` | Fill to operational ceiling | Eviction churn and thrashing |
| TTL wave | Warm many keys together | Expiration storm and jitter effect |
| Write churn | Continuous updates and version bumps | Invalidation accuracy and hit impact |
| Negative lookups | Explicit share of nonexistent IDs | Negative-cache policy enforcement |
| Distinct-key burst | 5,000 concurrent cold keys | Global origin gate protection |
| Single hot-key burst | 500 concurrent readers on P42 | Per-key single-flight effectiveness |
| Redis transport timeout | Drop/delay network in test env | Fallback, circuit breaker, retry budget |
| Source slowdown | Inject DB/query latency | Queue wait, p99, backpressure |
| Redis failover | Controlled primary promotion | Client recovery and replica freshness |
| Invalidation lag | Delay message bus delivery | Stale reads and reconciliation |
| Loader/writer race | Latches around v7/v8 transitions | Zero stale resurrection |
| Mixed-schema deploy | v2 and v3 serializers running together | Decode errors and versioned warm-up |
| 1→N JVM rollout | Staggered pod restarts | Cold pods do not amplify DB load |
| Long soak | Span many TTL cycles | Memory/GC/fragmentation leaks |
| Overload ramp | Push offered rate past saturation | Admission control / 503 vs meltdown |
| Permission revoke | Revoke synthetic ACL mid-run | Zero stale `ALLOW` responses |
| Recovery warm-up | Redis restored, staged preload | Origin headroom and stabilizing p99 |

### 27.1. Never inject destructive faults indiscriminately

Redis failovers, DB stalls, and cache flushes can impact sibling services. Run them strictly inside **dedicated test/staging topologies** or tightly bounded synthetic canaries with pre-approved blast radius, rollback steps, quotas, and audits. Never `FLUSHALL` a shared Redis to simulate a "cold start".

### 27.2. Every scenario must assert correctness

Never mark a run "PASS" just because `target RPS held`. Verify:

- Data version / `sourceUpdatedAt` adheres to contract.
- Tenant identity and authorization boundaries hold.
- Status codes and payloads match, with zero unauthorized `ALLOW`s.
- Origin errors never get cached as `NOT_FOUND`.
- No stale fills follow invalidation.
- Latency and error budgets stay compliant per phase.
- Redis, DB, and JVM heap stay within limits.

### 27.3. Deterministic tests and statistical load tests complement each other

Latches deterministically prove specific race conditions; statistical load tests validate throughput, hot sets, and memory at scale. **Keep both layers** wherever reliability and correctness matter.

## 28. Multi-tenant load workloads: avoid cross-key and cross-result contamination

Product `P42` under tenant A and tenant B represents two separate resources despite sharing an ID.

### 28.1. Isolation test

```text
tenantA / P42 → price 100 / version 8
tenantB / P42 → price 200 / version 3
```

Drive concurrently:

- Read `P42` with trusted tenant A credentials.
- Read `P42` with trusted tenant B credentials.
- Invalidate tenant A's product.
- Read tenant B and confirm it remains unaffected per contract.

Never trust raw unauthenticated `X-Tenant-ID` headers in production to "switch tenants"; use properly fixture-backed credentials and trusted auth contexts in tests.

### 28.2. Authorization differs from cached data hits

Even when Redis holds a valid cached body, a revoked user must never read it solely due to a `@Cacheable` hit. Measure:

```text
authorization check on first read
authorization check on cache hit
revocation effective delay according to contract
unauthorized body returned = 0
```

### 28.3. Keep raw `tenantId` out of metric labels

`tenant_id` drives high cardinality and may expose sensitive metadata. Track tenant fairness via **bounded cohorts** in Prometheus and use access-controlled analytics for deep dives — never attach raw dynamic `tenantId` labels by default.

### 28.4. One huge tenant can starve capacity

Suppose one enterprise tenant drives 60% of requests alongside large payloads. Uniform multi-tenant tests hide:

- Hot Redis shards.
- Cache evictions hurting smaller tenants.
- Origin pool saturation.
- Unfair rate limiting.
- Cohort-specific timeout patterns.

Model cohort tiers and payload sizes inside your fixtures and report hit rates, p99, and source loads per bounded cohort. When strict per-tenant SLOs apply, inspect access-controlled analytics rather than creating unbounded metric series.

## 29. Multi-axis configuration testing: avoid combinatorial explosion

Suppose you want to evaluate:

```text
Caffeine size:    5k, 20k, 50k        (3)
Redis TTL:        30s, 60s, 120s      (3)
Traffic skew:     low, medium, high   (3)
Value size:       small, real, large  (3)
Pod count:        4, 12, 24           (3)
```

A full factorial design requires:

\[
3^5=243\text{ runs}
\]

At 30 minutes per run, that equals 121.5 hours **before setup and reset overhead**. You rarely need every single permutation upfront.

### 29.1. Pick a smart experimental strategy

- Start with a **representative baseline run**.
- Use **one-factor-at-a-time** sweeps for initial understanding (keeping in mind they miss interaction effects).
- Use **pairwise / fractional factorial** designs across many axes.
- Run **focused interaction tests** on known risks: size × skew × memory, TTL × write rate, pod count × cold start.
- Validate the **stress envelope** against worst credible bursts.
- Run **long soaks** on top candidate configurations.

Select combinations driven by production telemetry and risk matrices rather than trimming extremes arbitrarily.

### 29.2. Document fixed vs independent variables

When testing Caffeine `maximumSize`:

```text
Independent: maximumSize=5k/20k/50k
Fixed: TTL=60s, Redis TTL=120s,
       workload fixture=hot_tail_v1, target RPS=400,
       pods=12, DB seed/version identical
Measured: hit by tier, origin QPS, p99, heap, GC, evictions
```

If TTL changes alongside `maximumSize`, you can no longer attribute outcomes cleanly to capacity.

### 29.3. Great steady-state p99 with zero origin headroom

If DB CPU/pool headroom sits at only 5%, current p99 might look great until a single Redis blip knocks the system over. Include failure and recovery phases in capacity decisions, not solely warm steady-state runs.

## 30. Interpreting results on long-tail workloads

Consider a hypothetical synthetic load test across 12 JVMs:

| Metric | Small uniform | Realistic hot-tail | Long-tail stress |
| --- | ---: | ---: | ---: |
| Distinct keys | 10,000 | 200,000 | 1,000,000 |
| Payload p99 | 1 KiB | 96 KiB | 120 KiB |
| L1 hit | 96% | 72% | 28% |
| Redis conditional hit | 90% | 78% | 40% |
| Origin calls/s | 12 | 240 | 1,500 |
| API p99 | 18ms | 95ms | 480ms |
| Redis evictions/s | 0 | 400 | 2,500 |
| JVM GC p99 pause | 3ms | 12ms | 65ms |

**This is an illustrative table for practicing interpretation**, not executed benchmark output or values strictly derived from one formula. Complete RPS, traffic mixes, and SQL fan-out ratios are intentionally omitted; the columns illustrate typical structural divergences.

### 30.1. Why is L1 hit so high under small uniform tests?

The working set fits inside Caffeine, stays warm, and experiences minimal churn. That result proves nothing about whether `maximumSize` suffices for 200,000 distinct keys in production.

### 30.2. Why do origin loads spike even with decent Redis hit rates?

When many requests miss L1 and hit Redis only 78% of the time, the remaining 22% hit the origin. **Hit percentages always require absolute miss QPS.** Under long-tail stress driving 1,500 origin calls/s against an 800/s DB limit, add backpressure and admission controls instead of endlessly stretching TTLs.

### 30.3. Why do large p99 payloads matter?

When big payloads correlate with hot reads or origin fallbacks:

- Redis client network bandwidth surges.
- Deserialization and JSON encoding consume CPU and trigger GC.
- In-flight requests pin buffers longer.
- Resident cache memory fills faster than item counts predict.

Inspect **bytes per request** and size–popularity correlation before blaming Redis server latency.

### 30.4. Should you raise Caffeine `maximumSize`?

It helps if heap/GC headroom permits and capacity evictions are driving excess origin QPS. However, enlarging `maximumSize` raises JVM RSS and GC pause times, especially for heavy DTOs. Test multiple sizes under the exact same workload and freshness bounds.

### 30.5. Should you replace or scale Redis?

Do not jump to conclusions solely from high Redis p99. Separate:

- Redis server CPU, memory, and NIC limits.
- Client connection-pool wait.
- Hot-shard / cluster slot routing.
- Payload size and serializer overhead.
- Application thread starvation and JVM GC pauses.
- Origin DB fallback p99.

Each root cause requires a different fix; layered telemetry pinpoints where latency actually accumulates.

## 31. Test report template: capture enough context for reproduction

A complete report includes:

```text
RUN ID:
  test-id: ...
  date/time (UTC): ...
  owner: ...
  git commit / binary version: ...
  config hash: ...

ENVIRONMENT:
  JVM/CPU/RAM/heap: ...
  replicas / autoscaling: ...
  Redis topology/version/memory policy: ...
  DB version/index/data volume: ...
  network topology/TLS: ...
  load generators and resources: ...

WORKLOAD:
  measurement window: ...
  source of distribution observations: ...
  keyspace count: ...
  popularity model: Zipf(s=...) / empirical / hot-tail(...)
  hot-set share: ...
  unique keys per window: ...
  value bytes p50/p90/p95/p99 and weighted mean: ...
  key bytes distribution: ...
  tenant cohorts and read/write/negative ratio: ...
  TTL/invalidation/write rate: ...
  time-of-day/burst/hot-set shift: ...
  seed and fixture checksum: ...

LOAD:
  closed-loop/open-loop: ...
  offered schedule: ...
  achieved RPS: ...
  dropped scheduled iterations: ...
  clients/VUs: ...
  generator CPU/network: ...

PHASE RESULTS:
  cold p50/p95/p99: ...
  warming p50/p95/p99: ...
  steady p50/p95/p99: ...
  peak/soak/failure/recovery p99: ...
  HTTP statuses and timeouts: ...
  L1 hit/miss by phase: ...
  L2 conditional hit/miss by phase: ...
  logical source avoidance: ...
  source calls/s and DB p99/pool wait: ...
  Redis p99/memory/evictions: ...
  JVM heap/RSS/GC: ...
  stale/version/security assertions: ...

COMPARISON:
  baseline run: ...
  variant: ...
  repeated trials: ...
  variability/uncertainty: ...
  observed bottleneck: ...
  config tradeoffs: ...
  limitations: ...
  go/no-go recommendation: ...
```

### 31.1. Never summarize distinct phases with one p99 number

Across 3 cold minutes, 10 steady minutes, and 2 failover minutes, one aggregated p99 represents none of those operating regimes accurately. Report p99 **per phase**, adding full-run metrics only where end-to-end SLO visibility requires them.

### 31.2. Cite the exact data source for every metric

Specify whether `API p99` came from the load generator or server histograms, `source QPS` from app wrappers or DB exporters, and `cache hit` from Caffeine stats or Spring counters. Differing sampling rules and windows diverge; never mix sources unannotated.

### 31.3. Fixture checksums must never leak credentials

Saving synthetic fixture checksums detects dataset drift and aids reproducibility. Keep secret keys and auth tokens out of reports, and never attach raw customer-bearing Redis dumps as evidence.

### 31.4. Disclose assumptions and limitations explicitly

Example:

```text
Limitations:
  - Production has 1000 tenants, fixture has 50 synthetic cohorts.
  - Redis test cluster has fewer shards than production.
  - Write pattern simulated at 5% based on one sampled day.
  - This run did not include region failover.
  - Distribution of payload sizes was estimated from sample.
```

**Explicit caveats beat overclaiming.** Test reports exist to support sound cache capacity and reliability engineering decisions.

## 32. Runbook when a load test overloads the origin data source

**Step 1 — Enforce stop criteria.** If DB latency, pool wait, error rate, or Redis queues cross limits, throttle or stop offered load in the test environment; never force target RPS at all costs.

**Step 2 — Check the generator.** Compare target vs achieved RPS, inspect `dropped_iterations`, client timeouts, and generator NIC saturation.

**Step 3 — Audit the script.** Did the sampler draw too many unique IDs and under-deliver hot share? Were DB fixtures under-seeded causing unexpected 404 storms?

**Step 4 — Inspect each cache layer.** Compare L1 hits, Redis hits, miss causes, origin QPS, and serializer failure counts.

**Step 5 — Measure origin headroom.** Check DB active queries, pool wait, CPU/IO, max connections, replicas, and SQL execution plans.

**Step 6 — Hunt retry amplification.** Are Redis timeouts triggering cache-miss DB retries, or are gateway/client/loader retries compounding?

**Step 7 — Check memory and payload sizes.** Inspect Redis `maxmemory`/evictions, Caffeine heap/GC, p99 payload bytes, and network buffers.

**Step 8 — Check TTL and invalidation waves.** Are keys expiring simultaneously or thrashing after writes? Are loader/writer races causing duplicate origin loads?

**Step 9 — Protect correctness.** Never serve stale `ALLOW`, pricing, or inventory responses just to keep throughput up; enforce authoritative source/transaction gates per data class.

**Step 10 — Shed or throttle cleanly.** Use warm-up kill switches, origin bulkheads, bounded queues, admission control, and controlled `503` responses where contract permits.

**Step 11 — Capture clean evidence.** Log run ID, generator offered/achieved rates, errors, metrics, and configs without dumping raw cache keys or PII.

**Step 12 — Re-test after fixing the cause.** Re-run with the exact same fixture, seed, and phases to verify deltas against the saved baseline.

### 32.1. Never "fix" a load test by pre-warming the entire keyspace

Pre-seeding every key cuts initial misses yet hides cold behavior and outage recovery risk. Report pre-warming as **its own distinct phase**, never disguised as baseline steady-state behavior.

### 32.2. Never `FLUSHALL` a shared Redis to simulate cold start

Use an exclusive test Redis instance or scoped test namespace cleaned per policy. `FLUSHALL` on a shared cluster breaks sibling services, triggers outages, and violates isolation ownership.

### 32.3. Healthy source yet dropped iterations on the generator

Look at client VU pools, generator CPU/NIC limits, or heavy sampling code. Never blame server capacity for failing 400 RPS if the generator maxed out at 250 RPS; track generator resources alongside server telemetry.

### 32.4. Very high hit rate paired with bad p99

Investigate slow 1% origin misses, huge hot payloads, Redis connection-pool waits, JVM GC pauses, per-key lock contention, and network jitter. A tiny slow minority frequently governs the 99th percentile even when 99% of calls hit L1.

## 33. Pre-, during-, and post-load-test checklist

### 33.1. Before testing

- [ ] **Scope:** Target service/module, authorized test environment, and blast radius approved?
- [ ] **Workload evidence:** Observation window, sampling method, and distribution fits documented?
- [ ] **Keys:** Keyspace cardinality, hot/tail splits, tenant/locale/version scopes accurate?
- [ ] **Payloads:** Byte p50/p90/p95/p99 and request-weighted means grounded in data?
- [ ] **Correlations:** Popularity–size–tenant–write–time correlations preserved as needed?
- [ ] **Fixtures:** Origin rows seeded with production-like DB indexes and statistics?
- [ ] **Samplers:** Fixed-seed unit tests pass for hot share, distinct counts, and payload CDF?
- [ ] **Arrivals:** Open/closed loop matches test goal with ample VU/generator capacity?
- [ ] **Cache state:** Cold/warm/reset steps explicit with zero hidden pre-warming?
- [ ] **Topology:** Multi-JVM counts, Redis topology, network hops, serializers, and TTLs representative?
- [ ] **Instrumentation:** Bounded-label API, origin, Redis, and GC metrics active?
- [ ] **Correctness:** Authorization, tenant isolation, stale/version, and negative-cache assertions wired?
- [ ] **Origin safety:** Rate/concurrency/queue/deadline caps and stop thresholds active?
- [ ] **Privacy:** Strictly synthetic fixtures without raw customer secrets?

### 33.2. During testing

- [ ] Compare offered vs achieved RPS, `dropped_iterations`, and generator saturation.
- [ ] Track p50/p95/p99 per phase alongside errors, timeouts, and status distributions.
- [ ] Separate L1 hits, Redis conditional hits, and origin calls.
- [ ] Monitor Redis memory/evictions/client p99, JVM GC, and DB pool waits.
- [ ] Verify behavior across TTL waves, hot shifts, payload-size changes, and writes.
- [ ] Enforce correctness, scope, and authorization invariants — not solely latency.
- [ ] Keep logs/trace sampling bounded without per-key metric labels.
- [ ] Abort promptly if origin budgets or safety/correctness gates trip.

### 33.3. After testing

- [ ] Recompute the exact popularity and size histograms generated during the run.
- [ ] Record dataset seeds, fixture checksums, and initial cache state.
- [ ] Compare A/B variants under matched conditions across repeated trials with variance.
- [ ] Break down p99 tail causes and bottlenecks per phase.
- [ ] Report hit rates alongside absolute miss QPS and origin load, never `%` alone.
- [ ] Confirm zero stale, cross-tenant, or unauthorized responses occurred.
- [ ] Clean up test state strictly within authorized scopes without touching shared caches.
- [ ] Archive the full report with limitations and refine the workload model from live telemetry.

## 34. Final capstone exercise: designing a complete API cache load test

### 34.1. Scenario

A multi-tenant SaaS catalog:

```text
Spring Boot: 12 JVMs, autoscaling up to 24 at peak
Caffeine L1 per JVM
Shared Redis L2 Cluster
PostgreSQL origin

Keys:
  2M products across many tenants
  product ID, locale, tenant, version embedded in keys
  public search result keys include filters and pagination

Traffic:
  4,000 reads/s peak
  5% updates/invalidations
  hot keys rotate per promotional campaigns
  payload sizes spanning 0.4 KiB to 256 KiB
```

### 34.2. Tasks

1. Gather read/write RPS and key popularity via sampled telemetry or bounded sketches; avoid per-key Prometheus labels.
2. Estimate distinct keys over 15-minute, 1-hour, and 1-day windows alongside hot-set share.
3. Derive `P(size | key group, tenant cohort, operation)` from authorized measurements.
4. Generate a synthetic fixture with realistic schemas, tenants, locales, versions, and DB indexes.
5. Verify fixture checksums and sampler seeds against target CDF hot shares and byte distributions.
6. Run a uniform baseline, followed by hot-tail/Zipf-like workloads, and compare results.
7. Run cold L1 / warm L2, both cold, and both warm scenarios against consistent origin budgets.
8. Drive open-loop k6 ramps, peaks, and bursts while verifying zero `dropped_iterations`.
9. Track per-tier hit rates, origin QPS, query p99, and pool waits.
10. Test popularity–size skew (large vs small hot keys) for network and GC impact.
11. Test past the 5-minute TTL expiry wave, comparing jitter on vs off within freshness limits.
12. Run single hot-key bursts and distinct cold-key bursts to validate single-flight and global bulkheads.
13. Run write/invalidate phases and assert `sourceVersion`, tenant isolation, and authorization.
14. Perform staggered JVM restarts and controlled Redis failover tests.
15. Execute multi-TTL-cycle soak runs tracking memory, evictions, and GC pauses.
16. Compare at least two capacity setups on the exact same workload without confounding TTL shifts.
17. Synthesize tradeoffs across p99, throughput, error rates, memory, origin QPS, stale rejections, and cost.
18. Deliver a complete report with seeds, fixtures, environment specs, and limitations for full reproducibility.

### 34.3. Acceptance criteria matrix

| Criterion | Passing bar |
| --- | --- |
| Workload realism | Popularity, sizes, operations, tenants, and time patterns match sampled telemetry |
| Reproducibility | Seed, config, and fixture checksum recorded |
| Generator health | Achieved RPS matches offered rate within tolerance; any drops explained |
| Key correctness | Keys encode full scope with zero collisions |
| Source fixture | All expected-200 IDs exist; negative IDs injected at explicit controlled rate |
| Latency | Phase-specific p95/p99 and HTTP failure counts reported |
| Caffeine L1 | Hits/misses/evictions/heap stay within budget |
| Redis L2 | Conditional hits, p99, memory, network, and error rates within budget |
| Origin | Source reads/s, DB pool wait/CPU, and retry rates remain protected |
| TTL | Runs cross expiry waves without violating hard freshness |
| Writes | Invalidation and version bounds hold under concurrent reads |
| Single-flight | Hot-key bursts keep duplicate origin loads within policy |
| Multi-JVM | Cold rollouts avoid overloading the origin |
| Security | Zero cross-tenant leaks or stale `ALLOW` responses |
| Telemetry | Zero raw IDs/keys attached to high-cardinality metrics |
| Comparison | A/B runs matched across controls with variance and caveats disclosed |
| Reporting | Explicit go/no-go recommendation and unverified risks documented |

### 34.4. Never base go/no-go on a single metric

Approve a configuration only when:

1. Latency and error SLOs pass under required realistic and peak workloads.
2. Origin capacity keeps safe headroom and clean fault recovery.
3. Redis and Caffeine memory, GC, and eviction stay inside budget.
4. Data freshness, invalidation, and security invariants hold under test.
5. Cost and operational complexity remain acceptable.

**A pretty hit rate is a signal, never a verdict.** A cache hitting 99% that occasionally leaks authorization or melts down the DB on Redis failover is a failed design.

## 35. Common mistakes

**Mistake 1: "Uniform random key selection is realistic."** Real traffic exhibits hot keys and long tails; fit or measure real distributions instead of defaulting to uniform.

**Mistake 2: "Testing 10,000 keys represents 2 million production keys."** Working sets, distinct counts, and eviction pressures change completely at scale.

**Mistake 3: "Pre-warming the entire dataset makes benchmarks cleaner."** It conceals cold misses, warm-up costs, and recovery stampedes.

**Mistake 4: "Firing random nonexistent UUIDs properly stress-tests caching."** Mostly stresses origin negative lookups rather than measuring real-entry caching.

**Mistake 5: "p50 value size estimates memory and network needs."** Long p99 payload tails and request-weighted byte averages frequently dominate cost.

**Mistake 6: "Size and popularity are always independent."** Popular products often carry large payloads, altering bandwidth and GC tails dramatically.

**Mistake 7: "Testing average RPS is enough."** Bursts, peak-to-average swings, diurnal cycles, and event clustering drive concurrency and p99.

**Mistake 8: "Static hot sets keep steady hit rates forever."** Campaign and rank shifts cool parts of the cache while hammering new entries.

**Mistake 9: "Zipf `s = 1` applies to every system."** Measure and validate skew against empirical telemetry rather than assuming a universal constant.

**Mistake 10: "A mathematically correct CDF sampler automatically runs fast enough."** Scanning 1 million ranks linearly per request turns the generator into a CPU bottleneck.

**Mistake 11: "A fixed seed guarantees identical wall-clock timings."** Parallel VUs, drops, arrival scheduling, and network jitter shift execution; seeds mainly guarantee key-choice reproducibility.

**Mistake 12: "Identical resource IDs can be shared across tenants/locales in tests."** Creates artificial hit rates and misses cross-tenant isolation bugs.

**Mistake 13: "A 100 KiB payload of repeated `'A'`s behaves like 100 KiB production JSON."** Compression ratios and parser structures diverge starkly.

**Mistake 14: "Serialized Redis bytes equal Caffeine JVM heap bytes."** Java object graphs, GC overhead, and Redis allocators behave differently.

**Mistake 15: "`maximumSize(20k)` caps heap at `20k × payload size`."** Caffeine `maximumSize` bounds entry counts; object graph footprints vary widely.

**Mistake 16: "Arbitrary HTTP query parameters don't hurt caching."** Unique parameters often bypass caches or pollute admission budgets.

**Mistake 17: "Read-only runs suffice for mutable prices or inventory."** Writes, invalidations, and `sourceVersion` checks fundamentally alter hit rate and correctness.

**Mistake 18: "Cache eviction guarantees zero stale fills."** Without a version guard, a slow `v7` loader can overwrite after `v8` evicts.

**Mistake 19: "Longer TTL always wins because hit rates rise."** Extending TTL can violate domain freshness and security boundaries.

**Mistake 20: "`expireAfterAccess` enforces a hard freshness cap."** Frequent hits keep extending sliding entries indefinitely unless paired with a hard cap.

**Mistake 21: "Spring Cache auto-wires Caffeine L1 and Redis L2 together."** Lookups, fills, and cross-pod invalidations require explicit implementation and testing.

**Mistake 22: "`@Cacheable(sync=true)` coordinates single-flight across all JVMs."** Coordination applies per local provider instance; cross-pod stampedes still occur.

**Mistake 23: "Per-key single-flight protects the DB against 10,000 cold keys."** Distinct keys require a global origin concurrency bulkhead.

**Mistake 24: "Origin QPS equals cache miss count."** Request coalescing, SQL fan-out, retries, refreshes, and warming separate the two.

**Mistake 25: "A 95% hit rate is always plenty regardless of RPS."** At 20,000 RPS, 5% misses still drive 1,000 requests/s toward the origin.

**Mistake 26: "Add L1 hit % + Redis hit % for overall cache hit rate."** Their conditional denominators differ; normalize both to logical requests.

**Mistake 27: "Redis `keyspace_hits` captures the app's total cache hit rate."** It mixes unrelated keys and excludes Caffeine L1 completely.

**Mistake 28: "HTTP 404 from a DB timeout belongs in negative cache."** Timeouts never prove absence; poisoning negative caches causes correctness outages.

**Mistake 29: "A cache hit proves data is valid and the caller is authorized."** Cached entries can be stale, cross-tenant, or belong to a revoked user.

**Mistake 30: "Closed-loop VUs maintain offered RPS when the server slows."** VUs block waiting on responses, reducing arrival rate; always inspect achieved RPS.

**Mistake 31: "Open-loop generators are immune to coordinated omission."** Dropped iterations, delayed arrivals, and filtered latency reports still skew results.

**Mistake 32: "Track p99 only for HTTP 200 responses."** Timeouts, 5xx failures, and dropped requests are essential parts of tail behavior.

**Mistake 33: "Low mean latency implies safe p99."** A tiny fraction of slow misses or GC pauses can push p99 sky-high.

**Mistake 34: "Averaging per-pod p99s gives cluster p99."** Percentiles cannot be aggregated linearly.

**Mistake 35: "Load generators never bottleneck benchmarks."** VU limits, CPU, NIC bandwidth, and JSON parsing frequently cap offered traffic early.

**Mistake 36: "A 60-second benchmark validates a 300-second TTL."** Runs must cross multiple expiry cycles and soak waves.

**Mistake 37: "Redis warming is just `SET`s, so origin reads don't count."** Pre-warming consumes origin QPS, CPU, and network bandwidth.

**Mistake 38: "Restarting one JVM models a 24-JVM rolling deploy."** Multi-instance duplicate fills, hot shards, and connection surges scale nonlinearly.

**Mistake 39: "Local standalone Redis predicts cross-AZ Redis Cluster throughput."** Network RTT, failovers, hash slots, and replication differ fundamentally.

**Mistake 40: "Raising DB connection pools always raises throughput."** Oversized pools thrash the origin; use bulkheads, bounded queues, and admission control.

**Mistake 41: "Target RPS is enough — no need to check achieved RPS."** Drops and client bottlenecks mask capacity failures.

**Mistake 42: "A single A/B trial settles configuration choices."** JIT warm-up, GC, DB checkpoints, and noise require repeated trials and controls.

**Mistake 43: "No need to reset caches between A/B runs."** Leftover warm keys invalidates any comparison.

**Mistake 44: "Change TTL, size, serializer, and autoscaling at once and interpret results."** Confounded parameters prevent root-cause attribution.

**Mistake 45: "Top-K per-key Prometheus labels are cheap."** Every distinct key creates and ingests its own time series prior to querying.

**Mistake 46: "Hashing `userId`/keys into labels removes cardinality and PII issues."** Near-injective hashes preserve cardinality and risk re-identification.

**Mistake 47: "Production snapshots can be loaded anywhere for tests."** They carry PII, tokens, and permissions subject to strict compliance rules.

**Mistake 48: "Imported stale data with a fresh TTL counts as fresh."** Load time differs from source modification time; preserve explicit version/age checks.

**Mistake 49: "Boosting hit rate wins even if prices go stale or revoked users pass."** Data correctness and authorization remain non-negotiable gates.

**Mistake 50: "Report one blended p99 across cold, steady, and recovery phases."** Phases behave differently and require separate analysis.

## 36. Self-check questions

**Q1.** Why can uniform key selection produce benchmarks unrepresentative of production?

*Suggested answer:* It ignores locality, hot sets, and long-tail skew, distorting hit rates, evictions, and origin load.

**Q2.** What does a Zipf-like distribution describe?

*Suggested answer:* Normalized rank probability proportional to `i^{-s}`; top ranks receive heavy traffic while a skew parameter `s` governs concentration.

**Q3.** Is an "80/20 workload" a universal system law?

*Suggested answer:* No; always measure actual hot-traffic shares and hot-set size in production.

**Q4.** Why should hot sets rotate over time in certain benchmarks?

*Suggested answer:* Campaigns and seasonality shift popular items; caches incur warming, miss, and eviction costs while adapting.

**Q5.** If 90% of unique keys are 1 KiB and 10% are 100 KiB, what is the unweighted mean size per key?

*Suggested answer:* 10.9 KiB/key.

**Q6.** If 70% of reads target the 100 KiB keys, what is the request-weighted mean payload size in that example?

*Suggested answer:* 70.3 KiB/read — far higher than the unweighted per-key average.

**Q7.** Why bind payload size to each resource key instead of sampling sizes randomly per request?

*Suggested answer:* A cached resource does not spontaneously change byte size without a write/version bump; randomizing per request breaks cache and payload semantics.

**Q8.** Why doesn't a 100 KiB JSON string of repeated `'A'`s represent a real 100 KiB payload?

*Suggested answer:* Compression ratios, nesting complexity, field counts/encoding, and parser allocations differ substantially.

**Q9.** Does `Caffeine.maximumSize` enforce an exact byte cap on memory?

*Suggested answer:* No; it caps entry counts per eviction policy, whereas actual JVM heap depends on Java object graphs and overhead.

**Q10.** Are Redis serialized bytes equal to JVM heap bytes?

*Suggested answer:* No; Redis metadata/allocators, key bytes, and Java object overhead differ significantly.

**Q11.** How does open-loop load differ from closed-loop load?

*Suggested answer:* Open-loop dispatches requests on an independent arrival schedule; closed-loop VUs wait for prior responses, slowing offered load when latency rises.

**Q12.** What error does coordinated omission introduce?

*Suggested answer:* Requests that would have arrived while the system blocked go unmeasured, underreporting tail latency and overload severity.

**Q13.** Why watch `dropped_iterations` under k6 arrival-rate executors?

*Suggested answer:* When VUs or generator resources run dry, scheduled arrivals get dropped and achieved load falls below target.

**Q14.** What does a fixed random seed guarantee, and what does it not guarantee?

*Suggested answer:* It reproduces dataset generation and key selection sequences, not identical wall-clock scheduling, network jitter, or OS execution order across runs.

**Q15.** Why monitor CPU and network metrics on the load generator too?

*Suggested answer:* The generator can saturate before the SUT, creating false-low throughput results.

**Q16.** At 4,000 cacheable reads/s and a 90% effective hit rate, roughly how many miss requests/s occur?

*Suggested answer:* Roughly 400/s; true origin calls must still be measured directly due to coalescing, fan-out, and retries.

**Q17.** With 7,000/10,000 L1 hits and 2,400 Redis hits out of 3,000 L1 misses, what is the effective source avoidance?

*Suggested answer:* (7,000 + 2,400) / 10,000 = 94%, assuming the remaining requests require origin loads.

**Q18.** Should you sum a 70% L1 hit rate and an 80% Redis conditional hit rate?

*Suggested answer:* No; Redis conditional hits use L1 misses as their denominator and must be normalized against total logical requests.

**Q19.** Why can origin QPS exceed cache miss count?

*Suggested answer:* Query fan-out, retries, background refresh/warm-up, and uncacheable requests can raise origin QPS (while single-flight coalescing can lower it).

**Q20.** What should you monitor when pre-warmed TTLs expire simultaneously?

*Suggested answer:* Expiry/miss counts, origin QPS, loader concurrency, DB pool waits, Redis p99, and API p99/errors.

**Q21.** Does per-key single-flight protect the origin if 10,000 distinct keys miss at once?

*Suggested answer:* No; a global concurrency/rate limit, bounded queues, and retry budgets are needed.

**Q22.** Which kinds of data must never go stale merely to boost hit rates?

*Suggested answer:* Strictly bound data such as revoked `ALLOW` permissions, checkout pricing, inventory commits, and security-sensitive checks lacking authoritative gates.

**Q23.** Why include cache version and tenant checks inside load correctness assertions?

*Suggested answer:* High hit rates can conceal cross-tenant leakage or stale revisions; raw speed does not prove safety.

**Q24.** Why is a single-JVM benchmark inadequate for multi-instance Caffeine + Redis deployments?

*Suggested answer:* Separate local L1 caches create duplicate origin loads, rolling cold-start surges, cross-pod invalidation fan-out, and shared Redis contention.

**Q25.** Which factors must remain constant during cache A/B comparisons?

*Suggested answer:* Dataset/seed, workload profile, origin/Redis topology, starting cache state, auth/serializers, arrival schedule, phases, and hardware environment across repeated trials.

**Q26.** Hit rate is 99%, yet API p99 sits at 500ms. What should you inspect?

*Suggested answer:* Slow 1% misses, DB/pool waits, Redis client latency, huge payloads, GC pauses, network bottlenecks, timeouts, and retries.

**Q27.** Why is a 60-second run inadequate for a 300-second TTL?

*Suggested answer:* It stops before expiry waves hit; tests must span multiple TTL cycles and soak intervals.

**Q28.** Why avoid putting `cache_key` into Prometheus labels to rank top hot keys?

*Suggested answer:* It triggers high-cardinality time-series explosions and privacy risks; use bounded sketches or access-controlled analytics/traces instead.

**Q29.** If a load test misses target RPS while API p99 stays low, what should you conclude?

*Suggested answer:* Target capacity remains unproven; check generator drops, VU caps, CPU/NIC limits, and actual ingress rates.

**Q30.** What criteria must a realistic cache load test satisfy simultaneously?

*Suggested answer:* A workload model matching popularity/size/correlations/time/tenants, verified offered load delivery, latency/error/origin/memory budgets met, correctness/freshness/authorization passing, and a reproducible report.

## Key Takeaways

**Cache load testing only yields valid insights when the synthetic workload mirrors the dimensions driving cache behavior.** Go beyond flat RPS tests over 10,000 uniform pre-warmed keys: measure **popularity skew (hot sets, long tails, Zipf-like fits), distinct key counts, hot-set shifts, read/write mixes, TTL/eviction dynamics, tenant/session scopes, and payload size distributions**. Per-key average size differs sharply from **per-request weighted size**; correlations between payload size and popularity heavily govern Redis bandwidth, Caffeine heap, GC pauses, and p99 tail latency.

**Engineer tests for reproducibility:** collect telemetry safely, seed realistic origin fixtures with accurate versions and sizes, unit-test samplers, and archive seeds and checksums. Use **open-loop** generation whenever offered rates must hold steady regardless of server slowdowns, verify **achieved RPS, dropped iterations, generator health**, and coordinated omission guards, and isolate **cold, warm, steady, burst, soak, failover, and recovery phases** rather than hiding distinct behaviors inside one blended p99. Combine statistical load runs with deterministic concurrency and fault tests.

Within **DATA_CACHING**, measure **L1 Caffeine hits, Redis conditional hits, logical source avoidance, and actual origin calls** using matching denominators alongside API p95/p99, Redis/DB p99, memory, evictions, payload bytes, source headroom, and refresh/warm overhead. **Never trade freshness contracts or tenant/authorization isolation for higher hit percentages.** Keep metric labels bounded to region/tier/outcome while analyzing hot keys via constrained sketches, logs, or traces. A caching design succeeds only when it is **faster with verified data, preserves safe headroom, and recovers cleanly under real production traffic**.
