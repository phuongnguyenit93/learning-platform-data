# Monitoring and Tuning Policies Under Real Workloads

> **Module:** DATA_CACHING · **Chapter:** Capacity and Eviction
>
> A cache with a 10-minute TTL, a 100,000-key limit, and LRU eviction is not automatically effective. A configuration's value depends on access distribution, value sizes, source update rates, freshness bounds, and traffic behavior when cache data vanishes. This lesson walks through an operational loop—**measure → explain → hypothesize → experiment → evaluate → keep or roll back**—to tune Caffeine, Redis, and Spring Cache without trading correctness for hit rate.

## 1. Learning Objectives

After this lesson, you can:

1. Build a metric suite tracking **hits/misses, expiration, capacity eviction, capacity usage, cached value sizes, latency, and source load** accurately.
2. Distinguish insufficient RAM from overly short TTL, high key cardinality, cold starts, constant invalidations, and cache stampedes.
3. Establish a workflow for baseline measurement, canaries, workload comparisons, single-variable changes, and SLO validation.
4. Tune TTLs, maximum size/weight, Redis `maxmemory-policy`, admission, value caps, and concurrent-miss protections using data.
5. Implement observability for Caffeine, Redis, and Spring Cache with sensitive-data protection and rollback plans.

## 2. Set Targets Before Looking at Hit Rate

The goal of **DATA_CACHING** is **reducing latency and data source load**, yet caches must still satisfy **correctness, freshness, and capacity bounds**. A high hit rate is worthless if the cache serves stale data past contract or consumes more RAM than the benefit it delivers.

For example, a catalog API has:

- Freshness budget: product descriptions may be stale at most 2 minutes; checkout confirmation **must not** rely on cached prices/stock as the decision source.
- Performance target: p95 latency below an agreed threshold for read requests; do not monitor averages alone.
- Source limits: DB has read QPS and connection pool budgets, leaving headroom for uncached queries.
- Resource limits: RAM/heap budgets, Redis bandwidth, encode/decode CPU, and operating costs.
- Recovery requirement: if Redis loses all keys or a Caffeine JVM restarts, miss bursts must not overload the source.

A *policy* is good only when it satisfies these constraints **simultaneously**. Raising TTL can lift hit rate while keeping copies stale longer. Adding RAM can cut evictions without fixing staleness, missing-tenant keys, or misses on never-seen keys.

### Suggested SLO Matrix

| Objective | How to Verify | What Must Not Be Inferred |
| --- | --- | --- |
| Correctness & tenant isolation | Permission, version, invalidation tests, stale incident audits | 99% hit rate does **not** prove correctness |
| Freshness | Copy age distribution, revision gaps, stale budget violations | A 120-second TTL does not prove a newly read source snapshot was fresh |
| Latency | API p50/p95/p99, cache lookup, source read, serialization | Good average latency does not guarantee p99 |
| Source protection | DB/API QPS, CPU, pool usage, timeouts, cold-start load | Lower miss rate does not always cut source load proportionally |
| Capacity | RAM/RSS/heap, entry count, value sizes, evictions | Entry-count caps are not absolute byte limits |
| Recovery cost | Cache warm time, peak misses, concurrent loads/key | Running fine today does not prove restart resilience |

## 3. Interpret Every Event Type Accurately

A value can fail to be served for four very different reasons:

| Event | Characteristic | Appropriate Adjustment |
| --- | --- | --- |
| **Expiration** | TTL/expiry policy elapsed; key is no longer valid | Inspect reuse interval and freshness budget; consider TTL or refresh |
| **Capacity eviction** | Cache needed space; key removed before TTL | Inspect working set, sizing, admission, eviction policy, and payload sizes |
| **Explicit invalidation** | App deleted key on source update, version bump, or admin action | Inspect write frequency, invalidation scope, and event sync paths |
| **Cold miss** | Key never loaded, cache restarted, or query formed new key | Inspect key cardinality, warmup, reusability, and stampedes |

**A single cache miss does not reveal its cause.** Expiration and eviction are **per-key** events, while multiple requests can miss that same key before refresh completes. Conversely, an evicted key never requested again generates zero future misses.

~~~mermaid
flowchart TD
    A["Observe rising miss rate or source QPS"] --> B{"Cache errors or cold start?"}
    B -->|Yes| C["Measure outage, restarts, fallbacks, warmup"]
    B -->|No| D{"Expired removals rising?"}
    D -->|Yes| E["Inspect TTL, reuse interval, allowed staleness"]
    D -->|No| F{"Capacity evictions rising?"}
    F -->|Yes| G["Inspect RAM, working set, value sizes, admission/policy"]
    F -->|No| H["Inspect key cardinality, invalidation, query variants"]
    C --> I["Measure impact on source, p95/p99, and correctness"]
    E --> I
    G --> I
    H --> I
~~~

This diagram is an initial triage aid, **not an absolute root-cause algorithm**. In practice, expiration, eviction, invalidation, and cold misses overlap; correlate against deployment timestamps, key churn rates, and workload changes.

## 4. Design Dashboards Along the Actual Read Path

Measure the **end-to-end API read path** first, then break down costs per cache tier:

~~~text
request
  -> authorize + normalize + build key
  -> L1 Caffeine GET
       hit  -> return
       miss -> L2 Redis GET
                   hit  -> populate L1 (if policy permits) -> return
                   miss -> source GET -> SET L2 -> SET L1 -> return
~~~

Never sum L1 and L2 hit rates and report that as the overall pipeline hit rate. If 100 requests yield 70 L1 hits, and among the 30 L1 misses there are 20 L2 hits:

~~~text
L1 hit rate across all requests  = 70 / 100 = 70%
L2 hit rate on L2 lookups        = 20 / 30  = 66.7%
Source-read avoidance rate       = (70 + 20) / 100 = 90%
Source pass-through rate         = 10 / 100 = 10%
~~~

This simple model assumes one source read per miss; reality includes cache bypasses, negative caching, coalescing, background refreshes, batch queries, and errors.

### 4.1. Core Metrics

| Group | Metrics | Why Measure |
| --- | --- | --- |
| Lookups | Hits, misses, request counts **by cache name/tier**, hit rate | Gauges reuse and cost per tier |
| Lifecycle | Expired removals, size evictions, explicit invalidations, replacements | Separates reasons entries leave cache |
| Capacity | Entry count, value size p50/p95/p99, used bytes, heap/RSS, fragmentation | Checks working sets and real overhead |
| Source queries | QPS, latency, CPU/connection pool, timeouts, hot queries | Proves whether caching actually relieves DB/API load |
| Latency | API p50/p95/p99, cache GET, serialize/decode, source read, cache SET | Diagnoses tail slowdowns from Redis network or large payloads |
| Data quality | Stale age, revision gaps, invalidation lag, scope/tenant errors | Prevents tuning from corrupting data |
| Resilience | Cache unavailable, failovers, cold-start miss bursts, retries, concurrent loaders | Protects sources during cache instability |
| Demand distribution | Per-group key cardinality, **anonymized** top hot keys, payload histograms | Estimates how many keys merit retention |

Specifically, **never attach raw cache keys, user IDs, sensitive queries, or tokens as metric labels**. Cardinality explodes and sensitive data leaks. Stick to bounded labels: cache name, L1/L2 tier, hit/miss outcome, removal cause, API group, and value size bucket. For per-key debugging, use controlled, anonymized logs with restricted access.

### 4.2. Reading Counters Over Time Intervals

Counters like Redis `keyspace_hits`, `keyspace_misses`, `expired_keys`, and `evicted_keys` are cumulative. Compute rates over intervals:

~~~text
delta_hit  = hits(t1) - hits(t0)
delta_miss = misses(t1) - misses(t0)
hit_rate   = delta_hit / (delta_hit + delta_miss)

evictions_per_sec = (evicted(t1) - evicted(t0)) / seconds(t1 - t0)
expired_per_sec   = (expired(t1) - expired(t0)) / seconds(t1 - t0)
~~~

Instance restarts reset counters, so handle resets cleanly instead of producing negative deltas. Separate workload groups with distinct behaviors; never blend catalog cache hit rates with near-unique search query caches.

**Never divide `expired_keys` or `evicted_keys` by `cache misses` and claim that percentage of misses came from each cause.** One expired key can trigger many misses; one eviction may cause zero misses. Attribution requires controlled tests, removal events, or group/time-correlated tracing.

## 5. Estimating Working Sets and Memory Needs

The **working set** is keys accessed closely enough in time that caching them helps. If capacity falls short of reusable keys, the cache churns: newly loaded keys get evicted and immediately reloaded.

A rough estimate:

~~~text
payload_bytes ≈ entries_resident × average_serialized_value_size
real_memory   ≈ payload_bytes + key/metadata + allocator/GC/fragmentation + overhead
~~~

Example of 150,000 values averaging 8 KiB:

~~~text
150,000 × 8,192 bytes = 1,228,800,000 bytes
                      ≈ 1.145 GiB for payload alone
~~~

Actual RAM can be markedly higher due to keys, Redis data structures, allocators, fragmentation, Java object headers, and heap overhead. In Caffeine, JVM heap object sizes do not match JSON/Protobuf bytes. In Redis, `used_memory` is not actual RSS and can differ from total Redis process RAM.

Do not size capacity purely from **average** size: a few 5 MiB values can consume most RAM even when p50 is 1 KiB. Track p95/p99 sizes, per-group payload shares, entry overhead, and variation over time.

### 5.1. Query Parameters Driving Key Explosion

With 100 tenants, 3 locales, 50 filter combinations, 20 pages, and 2 sort modes, there are up to:

~~~text
100 × 3 × 50 × 20 × 2 = 600,000 possible key combinations
~~~

Not all 600,000 keys sit in RAM simultaneously; resident count depends on traffic, TTL, and eviction. Still, if most combinations are queried strictly once, raising `maxmemory` barely boosts hit rate. Prioritize key canonicalization, page/filter limits, caching only popular query groups, or caching shared sub-computations/projections.

### 5.2. TTL Also Drives Occupancy

For low-reuse keys, longer TTLs keep values alive longer and grow resident count. A very simple model for **new keys written once each**:

~~~text
resident_keys ≈ unique_key_arrival_rate × TTL_seconds
~~~

For instance, 50 distinct keys/sec × 600s TTL ≈ 30,000 resident keys without eviction. This is solely a quick estimate; it breaks down for updated hot keys, expire-after-access, refreshes, variable arrival rates, or multi-tier caches.

Raising TTL from 60 to 600 seconds to boost hit rate can multiply entry count dramatically. Always assess **both freshness and capacity** before changing TTL.

## 6. Monitoring Caffeine in Java Applications

Caffeine supports in-JVM caching with statistics, size/weight limits, TTLs, and removal listeners.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.time.Duration;

// ProductCard is an immutable DTO/cache value of the application.
Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(3))
    .recordStats()
    .removalListener((String key, ProductCard value, RemovalCause cause) -> {
        if (cause == RemovalCause.EXPIRED) {
            metrics.increment("cache.removal", "cause", "expired");
        } else if (cause == RemovalCause.SIZE) {
            metrics.increment("cache.removal", "cause", "size");
        } else if (cause == RemovalCause.EXPLICIT) {
            metrics.increment("cache.removal", "cause", "explicit");
        }
    })
    .build();
~~~

In this example, `metrics` is a hypothetical observability facade, not a built-in Caffeine class; substitute your application's Micrometer/observability client. Real Caffeine dependencies and DTOs are required. The snippet will not run without `metrics` and should be read as an integration template.

**Key points on statistics:**

- `recordStats()` enables aggregate hit, miss, load, and eviction counters via Caffeine's API.
- `RemovalCause.EXPIRED` and `RemovalCause.SIZE` distinguish time expiration from capacity eviction; `EXPLICIT` indicates app-triggered deletion, and `REPLACED` indicates value overwrite.
- Removal callbacks are not for critical business logic or slow network calls. They can run asynchronously depending on library mechanics; never expect callbacks at the exact microsecond TTL expires.
- `estimatedSize()` estimates entry count and may temporarily include expired items awaiting maintenance; it is not heap bytes.

When choosing capacity:

- `maximumSize` suits uniformly sized values.
- `maximumWeight` with `weigher` estimates weights for widely varying sizes; weight is not automatic heap measurement and normally runs at entry creation/update.
- Caffeine uses frequency- and recency-aware admission/eviction; never describe it as pure LRU.

Never change TTL, `maximumSize`, and value structure in the same experiment, or you will not know which change moved hit rate. Across multiple JVMs, each Caffeine cache holds separate memory and state: monitor per instance alongside aggregated metrics, and scale total RAM by replica count.

## 7. Redis: Measuring Hits/Misses, Expiration, Eviction, and Memory

Redis usually acts as a network-shared cache, adding **network round trips**, serialization, bandwidth, memory fragmentation, Redis CPU load, and connection limits on top of hit rates.

Diagnostic read commands (run via authorized administrative channels):

~~~redis
INFO stats
INFO memory
INFO keyspace
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Never run full-scan commands like `KEYS *` in production to "count cache keys" under heavy loads; they can severely impact latency. To inspect distributions, rely on collected metrics, sampling, or bounded `SCAN` while watching overhead. Avoid leaving `MONITOR` running on loaded production systems.

### 7.1. Reading INFO Fields Accurately

| Field | Interpretation | Caveats |
| --- | --- | --- |
| `keyspace_hits`, `keyspace_misses` | Total Redis lookup outcomes | Reflects Redis only, not all API requests or L1 cache hits |
| `expired_keys` | Keys removed by expiration | Does not equal request misses caused by TTL |
| `evicted_keys` | Keys removed under memory pressure per policy | An evicted key might never be requested again |
| `used_memory` | Memory allocated by Redis allocator per Redis accounting | Not equivalent to physical RSS or raw payload bytes |
| `used_memory_rss` | OS-reported RSS for Redis | Can exceed `used_memory` due to fragmentation and overhead |
| `mem_fragmentation_ratio` | Ratio comparing observed memory metrics | Evaluate with memory components and workload, never from one number alone |
| `maxmemory` | Configured memory cap for eviction / write limits | Not a hard upper bound on full process RSS |
| `maxmemory-policy` | How Redis reacts when freeing memory | Governs which keys get evicted or whether writes fail |
| `dbN:keys`, `dbN:expires` in `INFO keyspace` | Approximate key count and TTL-enabled keys per logical DB | Does not isolate cache namespaces if multiple apps share a DB |

Compute **deltas** for `expired_keys` and `evicted_keys` between intervals, plotting memory, QPS, cache misses, and DB load on **the same timeline**. Inspecting a single snapshot right after Redis frees RAM can show low `used_memory` despite thousands of recent evictions.

### 7.2. Eviction Policies Should Match Redis's Role

| Policy | Eligible Victims Under RAM Pressure | When to Test and Caveats |
| --- | --- | --- |
| `noeviction` | Evicts no keys for `maxmemory` | Memory-growing writes may be rejected; never assume cache PUT always succeeds |
| `allkeys-lru` | Any key | Test when access recency predicts reuse well; Redis LRU is approximate |
| `allkeys-lfu` | Any key | Test with durable hot sets; Redis uses approximate LFU |
| `allkeys-random` | Any key | Simple, yet can evict hot keys |
| `volatile-lru` / `volatile-lfu` | Only keys with expiration | If many keys lack TTL, small candidate sets can cause write failures |
| `volatile-ttl` | Keys with expiration, favoring soonest to expire | Evicts **before** expiry due to RAM pressure, not expiration |

Volatile policies do **not** exempt non-TTL keys from all data loss (e.g., restarts, `DEL`). They only restrict eviction candidates **under `maxmemory` eviction**. Lacking eligible keys, Redis can reject memory-allocating writes.

Never change `maxmemory-policy` cluster-wide arbitrarily when multiple services share Redis. A policy great for search caches can break another group. Evaluate instance/cluster separation, namespaces, quotas, and compatibility before broad rollout.

### 7.3. Writing and Checking TTLs Correctly

~~~redis
SET catalog:card:v2:tenant:42:id:982 "{...json...}" EX 180
TTL catalog:card:v2:tenant:42:id:982
~~~

`TTL` outcomes:

- Positive integer: remaining seconds at measurement time.
- `-1`: key exists with no expiration set.
- `-2`: key does not exist at measurement time; **do not infer with certainty** whether it expired or was evicted.

A new `SET` without expiration normally clears any previous TTL unless options like `KEEPTTL` are deliberately used. Therefore cache update code should write value and TTL **in one atomic operation**. If many keys expected to expire report TTL `-1`, audit write paths before rushing to raise `maxmemory`.

**TTL sampling:** Probe TTLs across a small, scoped sample of authorized keys. Never scan every key just to build per-second dashboards. Log chosen TTLs as metrics at write time along with policy config changes to diagnose issues without hammering Redis.

## 8. Spring Cache: An Annotation Is Not an Operational Policy

Spring Cache is an abstraction declaring lookups and writes. TTL, size, weight, serialization, and eviction policies belong to the `CacheManager` and provider.

Java/Spring example with Caffeine:

~~~java
// CatalogCacheConfig.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("catalogCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats());
        return manager;
    }
}
~~~

~~~java
// CatalogCardService.java
@Service
public class CatalogCardService {
    private final CatalogRepository repository;

    public CatalogCardService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard getCard(String tenantId, long productId) {
        return repository.loadCard(tenantId, productId);
    }
}
~~~

The example requires `@Service`, `@Cacheable`, repository, and DTO imports plus Caffeine and Spring Cache dependencies. Place the two `public` classes in separate files per the comments. In production, take `tenantId` from an authenticated context; if keys embed free-form delimiter strings, use an unambiguous encoder.

Notes:

- `recordStats()` is a provider setting, **not** an automatic feature of Spring annotations. Exporting stats to Micrometer/Spring Boot Actuator requires compatible binders/metrics configured.
- `sync=true` depends on the cache implementation; with Caffeine it reduces duplicate per-key loads within one instance, **not** a multi-node distributed lock.
- Proxy-based caching triggers only on calls going through the Spring proxy; self-invocation inside the same bean bypasses the cache.
- For **Redis `CacheManager`**, configure per-cache TTL and serializers in Spring alongside `maxmemory-policy` in Redis; Spring does not carve out dedicated Redis RAM budgets solely from `@Cacheable`.

When running both Caffeine L1 and Redis L2, keep **per-tier dashboards**. A well-sized L1 can improve latency even with low L2 lookup volume; yet an L1 holding stale entries too long returns stale data even after Redis updates.

## 9. Diagnostic Matrix Before Tuning Parameters

There is no universal rule like "low hit rate means raise TTL." Common observed patterns:

| Symptom | Primary Hypothesis | Additional Evidence Needed | Experiment Direction |
| --- | --- | --- | --- |
| Expirations rise, RAM has plenty of space, keys re-queried right after TTL | TTL shorter than reuse interval | Reuse interval, max allowed staleness | Raise TTL cautiously or add refresh-ahead within freshness SLO |
| Evictions rise, cache near memory budget, hot keys vanish | Working set exceeds capacity or weak admission | Key size histogram, cohort misses, hot-key patterns | Trim values/cardinality, justify capacity boost, test LFU/LRU |
| Low hit rate while expired and evicted counts are both low | Keys rarely repeat, or frequent invalidations/cold misses | Unique key rate, request params, deploy timeline | Canonicalize keys, cache better-suited groups, measure invalidation rate |
| RAM climbs steadily, many TTL `-1` keys | Write paths omit TTL or overwrite drops TTL | Trace `SET`/expire, key namespaces | Always write TTL atomically with values; clean stale permanent keys |
| Miss bursts every minute on the dot, DB QPS spikes | Synchronized key expirations or cache stampede | Expiry timestamp histogram, concurrent loaders/key | TTL jitter, single-flight, refresh-ahead, and source load caps |
| Evictions spike after an uncommon scan | Scan workload polluted cache | Hot-key hits before/after scan, admission stats | Skip caching single-read queries; group-level admission/size limits |
| Hit rate climbs yet p99 worsens | Redis round trips / deserialization / giant values or GC | p99 split by hit/miss, value sizes, CPU/GC | Shrink payloads, batch, consider L1, or profile codecs |
| DB QPS drops yet stale violations climb | TTL too long or missing invalidation | Source revision, cache age, event lag | Fix consistency/invalidation first; never chase hits via TTL |
| Hit rate plunges right after deploy/restart | Cold start, namespace/schema bump, no warmup | Deployment timestamps, keyspace size, source QPS | Selective warmup, staged rollout, cap miss concurrency |
| One tenant causes most evictions across everyone | Shared capacity lacks fairness | Safely aggregated per-tenant workload stats | Isolate pools, quotas, or fair admission policies |

Each row is a **hypothesis**, not an automatic conclusion. For instance, rising expired keys alongside rising DB QPS does not prove DB QPS rose **solely** due to TTL; a deploy, source lag, or invalidations could coincide.

## 10. Data-Driven Safe Tuning Workflow

### Step 1 — Capture a Baseline Over a Representative Load Cycle

Cover at least:

- Normal hours, peak hours, nightly batches, and post-deploy windows.
- Hot/cold key distributions, read/write ratios, new-key rates, filtered/localized requests.
- Active TTLs, eviction policies, node counts, sizes/weights, payload p95/p99, used memory/RSS/heap.
- API latency, source QPS, stale age, invalidation lag, timeouts, and errors.

Baselines must be representative before tuning. Laptop benchmarks cannot reproduce Redis networking, multi-JVM GC, real tenant mixes, or hourly traffic swings.

### Step 2 — Write a Falsifiable Hypothesis

Example:

> "Capacity evictions spike during nightly batches. One-time scan results fill entries and displace hot catalog keys. Skipping cache on scan queries will raise catalog hit rate and improve p95 without adding RAM."

This hypothesis predicts concrete outcomes and **can be disproven**. It beats "Redis feels slow, double the RAM."

### Step 3 — Pick the Lowest-Risk Intervention

A typical ordering:

1. Fix abnormal **key cardinality and value sizes**.
2. Exclude low-reuse queries or oversized values.
3. Tune TTLs **within** the freshness budget; avoid excessive copy age.
4. Adjust `maximumSize`/weight or memory budgets if the working set genuinely demands it.
5. Compare LRU/LFU/admission policies against access traces rather than guessing from algorithm names.
6. Add refresh-ahead/coalescing and source protection for miss bursts.

You do not have to follow this exact sequence everywhere; prioritize correctness risks, blast radius, and measured bottlenecks.

### Step 4 — Run Controlled Experiments

Where feasible, test one change on a clean traffic slice or instance cohort while watching a control group. With shared Redis caches, **changing Redis `maxmemory-policy` affects every app sharing that instance**; never treat it as a per-request canary. For policy A/B tests, use dedicated pools, staging with replayed traces, or isolated deployments.

Never change TTL, size, serializer, key format, and instance count all at once. If multiple changes must bundle together, treat them explicitly as one bundle without attributing gains to any single variable.

### Step 5 — Evaluate Both Gains and Stop Conditions

Measurements must cover:

- Per-cache hits/misses, evictions/expirations, and source QPS.
- API p50/p95/p99, cache read latency, CPU/RAM/GC, and network bandwidth.
- Copy age, access permissions, revision skew, and stale violations.
- Recovery resilience from cold cache, outages, or hot-key miss bursts.

Set **rollback triggers** before rollout: e.g., p99 breaches SLO, used memory nears danger limits, cache errors rise, or stale age exceeds budget. If a guardrail trips, revert to the proven config instead of stretching TTL further for pretty hit rates.

### Step 6 — Document Decisions and Monitor Long-Term

Record before/after settings, rollout date, workload window, hypothesis, measurements, conclusion, and owner. Re-verify over several days or a full business cycle, as cache behavior varies with seasonality and user habits.

~~~mermaid
flowchart LR
    A["Baseline + SLOs"] --> B["Metric-based hypothesis"]
    B --> C["Single-variable change / canary"]
    C --> D["Measure hits, staleness, p99, RAM, QPS"]
    D --> E{"Meets goals and guardrails?"}
    E -->|Yes| F["Keep, document, keep monitoring"]
    E -->|No| G["Roll back / revise hypothesis"]
    G --> B
~~~

## 11. Trade-Offs That Cannot Be Optimized by One Number

### 11.1. Raising TTL

**Potential benefit:** retains keys long enough for reuse, cutting misses and DB QPS. **Risks:** extended staleness, higher resident key count, extra eviction pressure, and prolonged retention of bad/stale versions. Raise TTL only if freshness contracts allow and metrics verify safety.

For fast-changing yet heavily read sources, consider post-commit invalidation or revision-tagged cached values. Never rely on unbounded expire-after-access where snapshot age must be capped: hot keys will keep renewing indefinitely.

### 11.2. Increasing Capacity

**Potential benefit:** fits a larger working set, cutting size evictions. **Risks:** higher RAM cost, JVM GC or Redis RSS pressure, and still no fix for single-use keys. First decide "which values truly deserve RAM" before buying more memory.

If value sizes vary widely, entry-count caps mislead on memory. Use weighted capacity where appropriate and calibrate weights against real bytes.

### 11.3. Switching LRU to LFU

**Potential benefit:** protects high-frequency hot keys against rare-key scans. **Risks:** "formerly hot" entries can linger if traffic shifts fast; approximation and aging mechanics vary across implementations. Benchmark with representative workloads, spanning peak hours and batch jobs.

### 11.4. Stale-While-Revalidate

Serving slightly stale snapshots inside a bounded window while refreshing asynchronously can lower p99 and curb stampedes. Yet **this is a consistency choice**, not a pure performance trick. For checkout prices/stock, immediate permission revocations, or sensitive data, serving stale copies may be **strictly disallowed**.

### 11.5. Multi-Tier L1/L2

Caffeine L1 cuts Redis round trips; Redis L2 shares state across instances. Yet memory scales with JVM count, invalidation must reach both tiers, and pipeline hit rate is not L1 + L2 hit rates summed. Measure cost and copy age across both layers; an L1 holding stale copies too long prevents fresh L2 updates from being seen.

## 12. Load Testing, Cold Starts, and Cache Stampedes

A policy looking healthy when warm can collapse when empty. Test these cases separately:

| Test Scenario | How to Reproduce | Metrics to Measure |
| --- | --- | --- |
| **Warm cache** | Replay realistic access patterns after steady warm-up | Hit rate, p95/p99, Redis QPS, heap, and source load |
| **Cold start** | Start empty JVM or Redis caches in test environment | Peak DB QPS, connection pool, warmup duration, errors/timeouts |
| **Hot key expires at TTL** | Burst concurrent requests right as key expires | Concurrent loaders per key, queue waits, DB spikes, p99 |
| **Hot key evicted** | Pump larger working set while keeping size cap tight | Whether hot keys survive or churn, hit rate, and latency |
| **Infrequent batch/scan** | Mix many single-read keys with hot keys | Cache pollution, admission/LRU/LFU effectiveness |
| **Hourly load shifts** | Replay off-peak/peak traces or canary traffic | Does policy track new demand without clinging to cold keys? |
| **Source update events** | Write DB, emit invalidation, read across tiers | Stale age, invalidation lag, read-your-writes |
| **Redis unavailable** | Inject controlled timeouts / disconnects | Fallbacks, retry budgets, circuit breakers, source protection |

### Cache Stampedes Are Not Caused by TTL Alone

If a key serving 5,000 requests/sec expires, waves of requests miss before one loader finishes. Capacity eviction causes the exact same effect if a hot key gets pushed out prematurely. Never just add RAM or lengthen TTL while ignoring concurrent loaders.

Mitigations to consider:

- **Single-flight / coalescing:** merge duplicate loads for the same key per instance; across multi-instance Redis deployments, account for coordination scope.
- **TTL jitter:** spreads out expirations across different keys; **does not** stop concurrent requests from missing the same single key.
- **Refresh-ahead:** pre-refreshes hot keys before TTL ends if sources handle the refresh load.
- **Stale-while-revalidate:** use only when stale data is explicitly permitted within a bounded window.
- **Timeouts, concurrency caps, and retry budgets:** shield sources when caches fail or remain unpopulated.

Testing aims not just for "no Java/Redis exceptions," but ensuring the DB/API source never suffers cascading overload.

## 13. Practice Lab: Tuning a Cache From Metrics

Suppose a product info API receives 1,000 requests/sec; dashboard shows:

| Baseline Metric | Hypothetical Value |
| --- | --- |
| Pipeline cache hit rate | 80% |
| Source reads from read path | 200/sec (one source load per miss) |
| Redis `evicted_keys` | Rising 70 keys/sec under peak load |
| Redis `expired_keys` | Rising 5 keys/sec in the same window |
| Used memory vs. budget | Consistently near `maxmemory` |
| Value p99 | Far larger than p50; includes some large reports |
| Allowed staleness | Product descriptions may lag at most two minutes |

**Analysis:** Eviction and memory pressure are stronger signals than expiration in this window. Do not conclude 70 evicted keys caused exactly 70 misses/sec; yet check capacity, oversized values, and hot keys before raising TTL.

**Test hypothesis:** Stop caching oversized paginated search results called only once; cache only compact catalog DTOs and popular queries.

**Intervention:** In an isolated test pool or matching cohort, hold TTL and RAM budget fixed while changing only admission / value size limits. Re-measure catalog API hit rate, memory, evictions, DB QPS, and p95/p99.

**Hypothetical outcome:** Hit rate rises from 80% to 88%. Holding request rate and 1-miss-equals-1-load constant, source reads fall from ~200 to 120/sec: saving roughly **80 reads/sec**, or **40% of source load from this branch**. This is an illustrative calculation, not a live benchmark.

**Acceptance criteria:** Stale violations do not rise, p95/p99 improves or stays within SLO, Redis memory stays in budget, and excluded queries do not exceed allowed source load. If any check fails, revisit the hypothesis even if hit rate looks nicer.

### Tuning Log Template

~~~text
Target: catalogCards / API GET product card
Baseline: 7 days covering peaks and nightly batches
Problem: rising capacity evictions, rising DB QPS, poor p99
Hypothesis: cache polluted by one-off queries and oversized values
Change: admission/size limit only; keep TTL and key version fixed
Scope: resource-isolated canary pool
Guardrails: stale <= SLO, no error increase, DB QPS <= budget
Before/After: hit rate, evictions, expired, memory, p99, source QPS
Rollback: revert to prior admission rule if any guardrail breaches
Conclusion: record observed data, not expectations
~~~

Keeping logs prevents future teams from repeating ineffective tweaks—especially critical as services, cache names, and operators grow.

## 14. Scenario Questions and Solution Hints

### Scenario A — Increased maxmemory Yet Misses Stay High

The team raised Redis `maxmemory` from 1 GiB to 2 GiB. `evicted_keys` dropped sharply, yet the search API hit rate stays below 15%; new key counts grow at the same rate as requests.

**Hint:** Audit key cardinality, query variants, and reuse rates. If keys include request IDs/timestamps or rarely repeated filter combinations, adding RAM does not address the cause. Canonicalize keys semantically, skip caching one-off queries, and compare real source load.

### Scenario B — Zero Evictions, Yet Data Remains Too Stale

Caffeine cache is spacious with near-zero evictions; configured with 30-minute expire-after-access. A product key is accessed every second while the source updates three times/hour.

**Hint:** Do not judge by hit rate or evictions. Inspect read-extended TTLs, revision gaps, and freshness rules. Consider expire-after-write, post-commit invalidation, or revision-aware caching. Increasing size will not help.

### Scenario C — Normal p95 Yet p99 Spikes After Batches

Overnight, the system loads thousands of large reports into Redis, evicting hot catalog keys. Early morning requests hit the DB to reload them, spiking p99.

**Hint:** Correlate batch timing, value size p99, evictions, hot-key hits, and DB QPS on one timeline. Isolate report caches, cap value sizes and admission, or test memory policies against workload traces. Never merely raise catalog TTL.

### Scenario D — Low Redis Hit Metric Yet API Stays Very Fast

The app sees 95% Caffeine L1 hits. Only 5% of requests query Redis L2, so Redis `keyspace_hits` grows slowly while most requests skip the DB.

**Hint:** Redis hit rate uses requests hitting Redis as its denominator, not total API requests. Inspect **per-tier** hit rates and source pass-through rate. Adding or comparing two independent hit ratios directly is wrong.

### Scenario E — Redis Restarted; Raising TTL Did Not Save the DB

Redis restarted and lost all keys. At 4,000 requests/sec, the DB overloaded during recovery even though TTL was raised from 2 to 20 minutes.

**Hint:** Longer TTLs do nothing when the cache is empty. Use selective warmup, single-flight for hot keys, rate limits, bounded fallbacks, and circuit breakers/coordination where suitable. Measure peak source QPS and recovery time.

## 15. Operational Checklist Under Real Workloads

- [ ] Defined correctness, freshness, p95/p99, source capacity, and RAM budgets **before** optimizing hit rate.
- [ ] Tracked hits/misses per cache name and per L1/L2 tier; never summed ratios with different denominators.
- [ ] Monitored expiration, capacity eviction, invalidation, and cold misses as distinct signals.
- [ ] Read counters via deltas/rates, handled restart resets, and never inferred miss causes directly from expired/evicted key counts.
- [ ] Measured key cardinality, working sets, value size p50/p95/p99, RAM/heap/RSS, and actual overhead.
- [ ] Enabled proper Caffeine stats and removal-cause tracking where needed; paired explicit size/weight caps with TTL.
- [ ] Checked Redis `maxmemory-policy`, `maxmemory`, `INFO stats/memory/keyspace`, and TTL-setting `SET` paths.
- [ ] Verified Spring Cache uses the right `CacheManager`/provider, consistent proxies/serializers, and live metrics in deployment.
- [ ] Tested hypotheses individually for raising TTL, shrinking values, changing admission, resizing capacity, and LRU/LFU policies.
- [ ] Maintained canary or representative load environments, guardrails, rollbacks, and change logs; avoided altering shared Redis policies blindly.
- [ ] Tested cold starts, cache stampedes, source overloads, batch/scans, and cache disconnects.
- [ ] Never sacrificed tenant isolation, permissions, freshness, or source transactions for higher hit rates.
- [ ] Verified post-rollout performance across peak traffic and real usage cycles.

**Remember:** A good policy is not the one with the longest TTL, largest cache, or highest hit rate. It is the policy that **keeps the values worth keeping**, evicts cleanly on time, and recovers safely on misses—while proving through metrics that latency, source load, freshness, and capacity all stay within budget.
