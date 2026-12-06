# Avoiding Per-Key Labels That Cause Excessive Metric Series Cardinality

> **Chapter:** Observability  
> **Module:** `DATA_CACHING`

## 1. Why Can One Metric Line Overload the Entire Monitoring System?

A development team wants to see how effective their Redis cache is. They write:

```java
// ANTI-PATTERN: never use a raw cache key as a metric tag.
counter("cache.lookup", "cache_key", key, "outcome", "hit")
    .increment();
```

With a handful of keys during testing, the charts work fine. In production, the cache holds hundreds of thousands of keys across users, tenants, resource IDs, and query parameters. Every distinct key spawns **a new label combination**. Instead of a few dozen counter series, the monitoring backend must allocate, ingest, index, store, and query an enormous number of series.

Common consequences:

- Memory spikes across the metrics SDK/registry, Prometheus, and remote-write backends.
- CPU and samples ingested per scrape climb.
- Label indexes/cardinality bloat, slowing dashboards and alert queries.
- Storage and ingestion bills surge; metrics get dropped or hit quota limits.
- New keys and TTL-expired keys drive continuous **churn**, making costs hard to reclaim.
- Labels containing user IDs, emails, tokens, or search text accidentally leak sensitive information.
- Useful signals such as hit rate, p99 latency, and source QPS lose visibility right when the cache is having an incident.

The irony is that **a cache exists to offload the data source, yet poorly designed cache observability overloads the metrics system**. Separate what belongs in **aggregate metrics**, what belongs in **sampled logs/traces**, and what belongs in a dedicated **top-K/heavy-hitters** tool.

In the **DATA_CACHING** module, we cover cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, and operating Caffeine, Redis, and Spring Cache. The goal is reducing latency and source load while still measuring freshness, correctness, and capacity. This lesson focuses on **metric label cardinality contracts** so operational cache metrics stay useful and cost-predictable.

### Learning Objectives

After this lesson, you can:

1. Explain **metric name, label/tag, label set, and time-series identity**.
2. Calculate cardinality upper bounds when adding `cache_key`, `tenant_id`, `user_id`, `query_text`, `trace_id`, or `exception_message`.
3. Design **low-cardinality, bounded labels** for lookups, misses, evictions, timeouts, latency, size, and freshness.
4. Read Prometheus/PromQL, Micrometer, and OpenTelemetry accurately regarding cache metrics.
5. Instrument Caffeine, Redis, and Spring Cache by fixed cache region without registering a new meter per key.
6. Measure cache hits/misses/source loads/p99 without confusing hit rate with overall performance or correctness.
7. Distinguish **low-cardinality metrics** from logs/traces/exemplars and top-K estimators.
8. Detect series/cardinality explosions, label churn, histogram multipliers, and pod/region fan-out.
9. Establish budgets, label allow/denylists, integration tests, and SLO alerts that will not crash the metrics backend.
10. Execute a runbook to recover from a series explosion while preserving useful visibility.

## 2. How Is a Time Series Identified?

In Prometheus-style metrics, a time series is typically uniquely identified by:

```text
metric_name + the complete set of (label_name = label_value) pairs
```

Example:

```text
cache_lookup_total{
  cache_name="productViews",
  tier="l1",
  operation="get",
  outcome="hit",
  instance="app-01"
}
```

This is **one time series** whose sample values evolve over time. When `instance` changes to `app-02`, that is a **different series**. When `outcome` changes to `miss`, that is another **different series**.

### 2.1. Metric Name Differs From Label Value

Use:

```text
cache_lookup_total{cache_name="productViews",tier="redis",outcome="hit"}
```

Never generate a metric name per key:

```text
cache_hit_product_P42_total
cache_hit_product_P43_total
...
```

**Turning label cardinality into metric-name cardinality solves nothing.** The monitoring backend still tracks vast numbers of metric families/series, and aggregate querying becomes painful.

### 2.2. A Good Cache Key Has Many Free Variables

Example of a valid data cache key:

```text
productView:v3:tenantA:P42:locale=vi:currency=VND
```

This is a **correct key for isolating data**. Yet putting that exact key into a metric tag is **wrong for observability bounds**.

**Two opposing goals:**

- **Cache key:** must have enough entropy/identity to avoid mixing data, so its cardinality can be huge.
- **Metric label:** must be an aggregatable, low-cardinality, schema-bounded attribute useful for operational decisions.

Never shrink **cache key** cardinality by stripping tenant, user, or query params just to keep metrics tidy. Instead, **keep cache keys out of metric labels**.

### 2.3. Label Cardinality vs. Series Cardinality

**Label cardinality** of `cache_key` is the number of distinct values that single label can take. **Series cardinality** is the number of distinct label-set combinations actually emitted for metric families.

An `outcome` label has only 3 values, yet combined with `cache_name`, `tier`, `operation`, and `instance`, it multiplies the total series count.

### 2.4. Active Series, Historical Series, and Churn

Distinguish:

- **Active/head series:** series currently active in the backend's live ingestion window.
- **Historical series:** series that existed anywhere inside the retention window, even if the cache key was later evicted.
- **Churn:** rate at which new series appear and old series stop updating.

A cache with `expireAfterWrite(30s)` can produce tens of thousands of **new cache keys per minute**. If each key becomes a metric label, Redis key expiration **does not delete the metric series from the registry or TSDB**. Churn still drives indexing and historical storage costs.

## 3. Calculating Cardinality by Multiplying Dimensions

Suppose a metric has these labels:

| Label | Expected distinct values |
| --- | ---: |
| `cache_name` | 8 |
| `tier` | 2 |
| `operation` | 3 |
| `outcome` | 3 |
| `instance` | 10 |

Simple upper bound:

\[
N_{\text{series}} \leq \prod_{i=1}^{k} c_i
\]

Plugging in numbers:

```text
8 × 2 × 3 × 3 × 10 = 1.440 possible label combinations
```

Many combinations never occur in practice (e.g., `put` does not have `outcome="hit"`), so 1,440 is a **rough upper bound**, not the exact active series count.

### 3.1. Adding Just One `cache_key` Label

Suppose over a window there are `200.000` distinct keys:

```text
1.440 × 200.000 = 288.000.000 possible series
```

This is a theoretical upper bound rather than a guarantee production emits every combination. Even a tiny fraction of it, however, can blow past monitoring backend quotas.

### 3.2. One Identifier Label Can Exhaust the Budget

These values are **not low-cardinality** just because they aren't named `cache_key`:

```text
tenant_id="tenant-94176"
user_id="user-740523"
document_id="doc-983728"
resource_path="/products/P42"
query="customer_email=..."
request_id="..."
trace_id="..."
session_id="..."
email="..."
exception_message="Timeout loading P42 for tenantA"
```

**High-cardinality labels include hashed values.** Hashing each user or key produces a new distinct hash per input, leaving cardinality virtually unchanged. Hashing/encoding is not cardinality reduction.

### 3.3. Several Small Labels Can Still Multiply Huge

If you add:

```text
region = 3
status = 4
backend = 2
deployment_revision = 8
```

The upper bound multiplies by:

```text
3 × 4 × 2 × 8 = 192×
```

Not every combination is emitted continuously, yet you must calculate the **combined product** when designing metrics. Individual labels can each look bounded while their product grows expensive.

### 3.4. Counters, Gauges, and Histograms Have Different Costs

A counter produces one series per label set. A classic Prometheus histogram emits multiple `_bucket{le="..."}`, `_sum`, and `_count` series:

```text
12 histogram bucket boundaries
+ 1 _sum
+ 1 _count
= roughly 14 series per label set
```

The exact number depends on bucket count, exporter config, and metric type; **native histograms** use a different representation rather than multiplying classic buckets mechanically.

For example, if 1,440 label combinations each emit a 12-bucket classic histogram:

```text
1.440 × (12 + 2) = 20.160 series
```

Putting `cache_key` on a latency histogram multiplies by key count as well. Therefore, **per-key latency histograms are especially dangerous**.

### 3.5. Do Not Estimate RAM Using a Fixed Bytes-per-Series Rule

Memory per series depends on runtime registry, label lengths, head samples, WAL, index/chunks, scrape interval, retention, compression, remote-write implementation, and query patterns.

To estimate real cost:

1. Measure current **series count** and memory before rollout.
2. Build a test environment with representative cardinality.
3. Measure CPU, RSS, WAL/disk, ingest samples/s, and query p99.
4. Set limits aligned with your specific backend and plan.

Never treat a blog post's "each series costs X KB" as a universal capacity formula.

## 4. Good Labels Answer Operational Questions

Start from the questions:

- Which cache has a rising miss rate?
- Is L1 or Redis L2 slow?
- Which operation type is timing out?
- Are evictions driven by capacity or TTL?
- Which data group's source load is high?
- Which service/route **template** has elevated API p99?

Suggested schema:

```text
cache_lookup_total{
  cache_name="productViews",
  tier="l1",
  operation="get",
  outcome="hit"
}
```

### 4.1. Sample Label Set

| Label | Value source | When useful |
| --- | --- | --- |
| `cache_name` | Fixed enum/config | Locate troubled region |
| `tier` | `l1`, `redis`, `origin` | Separate layers |
| `operation` | `get`, `put`, `evict`, `refresh` | Failures by operation |
| `outcome` | `hit`, `miss`, `error`, `skip` | Hit/miss/error analysis |
| `reason` | Restricted enum: `expired`, `capacity`, `invalid`… | Root-cause diagnosis |
| `data_class` | `catalog`, `session`, `search`… | Differing freshness policies |
| `dependency` | `redis-primary`, `catalog-db`… | Source protection |
| `region` | Config region code, small set | Geographic comparison |

Every label needs an **owner, purpose, allowed value set, and budget**, not just a convenient string passed from code.

### 4.2. Cache Regions Must Never Be Generated Dynamically per User or Tenant

Wrong:

```java
String cacheName = "productViews-" + tenantId;
registry.counter("cache.lookup", "cache_name", cacheName);
```

Even without `cache_key`, `cache_name` now holds tens of thousands of values. To observe safely:

```text
cache_name="productViews"
tenant_tier="free|pro|enterprise"  (only if bounded and needed)
```

**Tenant tier** belongs only when mapped from trusted config into a small set—never use `tenantId` as a substitute. Also factor in total series fan-out when adding tier.

### 4.3. Never Use Exception Messages as `reason`

Wrong:

```java
registry.counter("cache.load.error",
    "reason", exception.getMessage()).increment();
```

Exception messages can embed keys, URLs, IDs, and timeout numbers with unbounded variation. Use an **error enum** such as `TIMEOUT`, `DESERIALIZATION`, `SOURCE_UNAVAILABLE`, `PERMISSION_DENIED`.

If specific failure details are needed, put them into **redacted, sampled structured logs or traces**, never free-form metric labels.

## 5. Metrics, Logs, Traces, and Top-K Do Not Replace Each Other

```mermaid
flowchart TB
    REQ[Cache access: key + context] --> M[Metrics: aggregate bounded labels]
    REQ --> L[Structured logs: sampled, redacted]
    REQ --> T[Traces: selected spans, attributes]
    REQ --> HH[Top-K / heavy hitters: bounded data structure]
    M --> DASH[Dashboards + SLO alerts]
    L --> DEBUG[Investigation / forensic]
    T --> CORR[Request path + latency breakdown]
    HH --> HOT[Hot-key distribution analysis]
    DASH --> OPS[Decide: eviction, stampede, source budget]
    DEBUG --> OPS
    CORR --> OPS
    HOT --> OPS
```

### 5.1. Metrics

Best for aggregate numeric trends: hit rate, miss rate, QPS, p95/p99, errors, evictions, memory, bytes, and queue depth. Require **low-cardinality labels** comparable over time.

### 5.2. Logs

Best for discrete events: `cache invalid JSON`, version mismatches, loader timeouts. Logs can carry an **opaque correlation ID** and hashed/HMACed key fingerprint under policy, while managing retention, access, sampling, PII, and ingestion cost.

**Logs also have cardinality and search/index costs**; never assume "pushing every key to logs is free".

### 5.3. Traces

Best for single requests traversing API → Caffeine → Redis → DB. Trace spans can carry `cache_name`, `tier`, `hit/miss`, and `duration`. Trace IDs are inherently high-cardinality yet stored under a **tracing/sampling model**, never turned into metric labels.

Do not stuff raw cache keys, tokens, or user secrets into trace attributes just because the trace backend accepts arbitrary strings.

### 5.4. Top-K / Heavy Hitters

When you need to know **which keys are hottest** to fix hot-key contention or choose a warm set, use bounded structures such as:

- Top-K counters over a bounded candidate list.
- Space-Saving or Count-Min Sketch paired with candidate tracking.
- Redis statistics or streaming aggregation pipelines with sampling/budgets.
- An offline analytics table with proper ACLs and retention.

**Never create one Prometheus series per key as a substitute for top-K.** Top-K structures also need bounded memory, safe identifiers, and awareness of approximation error.

## 6. Design a Metrics Contract Before Writing Code

A cache metrics contract should specify **metric families, allowed labels, allowed values, metric types, and owners**. Example:

| Logical metric | Type | Bounded labels | Question answered |
| --- | --- | --- | --- |
| `cache.lookup` | Counter | `cache_name`, `tier`, `outcome` | Hit/miss/error rate |
| `cache.load.duration` | Timer/histogram | `cache_name`, `tier`, `result` | Loader p95/p99 |
| `cache.evictions` | Counter | `cache_name`, `cause` | Capacity pressure / TTL |
| `cache.entries` | Gauge | `cache_name`, `tier` | Entry count / estimated size |
| `cache.bytes` | Gauge/summary by source | `cache_name`, `tier` | Memory/capacity trend |
| `cache.source.calls` | Counter | `dependency`, `reason`, `result` | Load hitting source |
| `cache.refresh.inflight` | Gauge | `cache_name` | Are refreshes piling up? |
| `cache.invalidations` | Counter | `cache_name`, `reason` | Evict/invalidation frequency |
| `cache.stale.reject` | Counter | `data_class`, `reason` | Stale values blocked |

This is a **proposed schema**, not guaranteed default names emitted by Micrometer or Spring Actuator. Follow one naming convention matching your exporter so you never emit duplicate series under two names for the same measurement.

### 6.1. Not Every Metric Needs Every Label

`cache.source.calls` may only need `dependency,reason,result`; there is no reason to force `cache_name,operation,tier,region,instance` onto every call. Each extra label multiplies series and can obscure aggregate trends.

### 6.2. Pick Actionable Dimensions

Seeing `cache_name="productViews",tier="redis",outcome="error"` climb tells on-call to inspect Redis, TTLs, or serializers. Seeing `cache_key="productView:tenantA:P42"` reveals only a single key; diagnosing the system still requires querying by region and tier.

**Labels should reflect how operations makes decisions**, not everything in scope at the call site.

### 6.3. Define Outcomes Unambiguously

Example request:

```text
L1 GET       → MISS
Redis GET    → HIT
Source DB    → not called
API response → SUCCESS
```

Per-tier metrics:

```text
cache_lookup_total{tier="l1",outcome="miss"}   +1
cache_lookup_total{tier="redis",outcome="hit"} +1
```

Do not sum both into an "overall hit" using the same denominator. Define a **logical request hit rate** separately if you want the share of requests avoiding the source, since one request can touch multiple tiers.

### 6.4. Miss and Error Are Distinct Outcomes

`Redis GET key absent` is a valid miss; `Redis GET timeout` is an error. Recording both as miss makes dashboards show rising misses during a Redis outage, and falling back to DB can overload the source.

Recommended outcomes:

```text
hit
miss
error
```

Track invalid payload parsing and stale rejections in dedicated metrics or a `reason` enum. Never turn exception messages into outcomes.

### 6.5. Outcome Labels Must Not Contain Dynamic Numbers

Avoid:

```text
outcome="timeout_142ms"
outcome="retries_5_for_P42"
outcome="http_503_at_2026-12-05T10:00:00Z"
```

Use enums and Timers/Histograms for numeric values. Embedding timestamps or durations in labels causes continuous churn.

## 7. Java Micrometer: Pre-Registering Counters With Fixed Labels

This code pattern ensures **no execution path can create a meter per cache key**. It uses Spring Boot's Micrometer `MeterRegistry`; verify dependencies and APIs for your project version.

### 7.1. Type-Safe Labels

```java
package example.metrics;

enum CacheTier {
    L1("l1"), REDIS("redis");
    final String label;
    CacheTier(String label) { this.label = label; }
}

enum LookupOutcome {
    HIT("hit"), MISS("miss"), ERROR("error");
    final String label;
    LookupOutcome(String label) { this.label = label; }
}
```

Never accept a raw `String outcome` directly from exceptions, HTTP parameters, or Redis keys.

### 7.2. Pre-Register All Meters Once

```java
package example.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.EnumMap;
import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public final class CacheLookupMetrics {
    private final Map<CacheTier, Map<LookupOutcome, Counter>> counters =
        new EnumMap<>(CacheTier.class);

    public CacheLookupMetrics(MeterRegistry registry) {
        for (CacheTier tier : CacheTier.values()) {
            Map<LookupOutcome, Counter> byOutcome =
                new EnumMap<>(LookupOutcome.class);

            for (LookupOutcome outcome : LookupOutcome.values()) {
                Counter counter = Counter.builder("cache.lookup")
                    .description("Cache lookup by fixed region and tier")
                    .tag("cache_name", "productViews")
                    .tag("tier", tier.label)
                    .tag("operation", "get")
                    .tag("outcome", outcome.label)
                    .register(registry);
                byOutcome.put(outcome, counter);
            }
            counters.put(tier, byOutcome);
        }
    }

    public void record(CacheTier tier, LookupOutcome outcome) {
        counters.get(tier).get(outcome).increment();
    }
}
```

This creates **2 tiers × 3 outcomes = 6 meter identities** for `productViews`. Whether requests look up `P42` or `P43`, code simply calls `increment()` on the pre-registered counters without creating new meters.

### 7.3. Why Avoid `Counter.builder` With Keys per Request?

Anti-pattern:

```java
void record(String key, boolean hit, MeterRegistry registry) {
    Counter.builder("cache.lookup")
        .tag("cache_key", key) // Unbounded!
        .tag("outcome", hit ? "hit" : "miss")
        .register(registry)
        .increment();
}
```

`MeterRegistry.register` returns an existing meter only when name and tags match identically; **every new key registers a brand-new meter**, driving up JVM registry memory even before scraping.

### 7.4. Never Turn `cacheName` Into Untrusted Input

The sample hardcodes one region to keep cardinality clear. With multiple regions, use a `CacheRegion` enum or config allowlist:

```text
productViews
categoryViews
publicSearch
referenceData
```

Never build `cacheName = "productViews:" + tenantId` and pretend it is a bounded region. Audit any dynamic cache names coming from Spring `CacheResolver` or custom `CacheManager`s.

### 7.5. Check Exporter Naming

A Micrometer `Counter` named `cache.lookup` typically exports to Prometheus as `cache_lookup_total`, depending on registry/exporter version and convention. **Never guess exporter names**: inspect the live metrics endpoint and query using the actual name rather than registering duplicate counters because the expected name didn't show up.

## 8. Caffeine Metrics: Use the Binder and Never Tag per Key

Caffeine records hit/miss/load/eviction stats when enabled:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

`ProductView` is an application DTO. `recordStats()` gathers stats inside Caffeine without creating per-key metrics.

### 8.1. Bind the Whole Cache, Never Individual Entries

In a Micrometer version supporting the Caffeine binder:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;

CaffeineCacheMetrics.monitor(
    registry, cache, "productViews", Tags.of("tier", "l1"));
```

The binder exports **cache-level statistics** tied to a fixed region name and static tags. Verify method signatures, metric names, and whether Spring Boot Actuator auto-binds the same cache in your version—**avoid double-binding** the same cache to the registry.

### 8.2. `estimatedSize()` Is Not Heap Bytes

Caffeine `estimatedSize()` estimates entry count, not Java object graph size in bytes. Never label it `cache_size_bytes`.

If capacity must be weight-based:

- Use `maximumWeight`/`weigher` with a realistic cost model.
- Instrument estimated weight via application mechanisms if reliable.
- Use heap profilers and allocation/GC metrics to verify real memory footprint.

### 8.3. `recordStats` Is Not Enabled Everywhere Automatically

If a cache is built without `recordStats`, expected counters will be absent or zero. Verify:

- Every cache creation site (across multiple beans/caches).
- Spring Boot cache auto-configuration and binder.
- Whether the Caffeine spec string enables stats.
- That post-restart stats are fresh counters, not historical totals.

### 8.4. Per-User Cache Regions Are Dangerous

If `CacheManager.getCache("user-" + userId)` instantiates a Caffeine cache per user and auto-binds each one, **`cache_name` becomes a high-cardinality label**, while also creating thousands of cache objects.

Maintain **one stable cache region**, isolate users inside **cache keys**, and emit metrics by region rather than key.

## 9. Spring Cache: Distinguish Abstraction Metrics From Provider Metrics

Spring Cache is a method-caching API; Caffeine and Redis are **backends/providers**. Observing both is valuable as long as you avoid **double counting**.

### 9.1. One Request Can Produce Multiple Measurement Events

```mermaid
sequenceDiagram
    participant U as API request
    participant SC as Spring Cache proxy
    participant L1 as Caffeine
    participant L2 as Redis
    participant DB as Source
    U->>SC: getProduct(P42)
    SC->>L1: Lookup P42
    L1-->>SC: MISS
    SC->>L2: Lookup P42
    L2-->>SC: HIT
    SC-->>U: Return ProductView
    Note over SC,L2: L1 miss + Redis hit, no source load
```

This diagram illustrates an **explicitly implemented two-tier architecture**, not automatic behavior of every `@Cacheable`. A standard Spring `CacheManager` picks one provider; custom composition must be designed and tested.

### 9.2. Choose Clear Aggregate Definitions

Separate:

- **Per-tier cache access metrics:** every lookup hitting Caffeine or Redis.
- **Logical method caching metrics:** invocations served from cache vs. running the body.
- **Origin load metrics:** actual DB/API fetches.

**Never add** raw L1 and L2 hit counts and divide by request count without checking denominators. One request can issue 2 lookups for 1 response.

### 9.3. Spring Boot Actuator Cache Metrics

Spring Boot Actuator/Micrometer supports binding several cache providers/`CacheManager`s; caches **present at binding time** auto-bind more reliably than dynamic caches created later. Exact auto-binding and metric names vary by Boot/provider version.

Best practices:

1. Inspect real exported metrics on a test endpoint.
2. Confirm `cache_name` values are fixed.
3. Check series counts before and after adding a region.
4. Never inject `userId` or keys inside a custom interceptor.
5. If dynamic cache registration is unavoidable, cap count and enforce an explicit binding policy.

**Do not treat Actuator as automatic cardinality protection**; custom tags and user-named caches can still explode series.

### 9.4. `@Cacheable(sync = true)` Does Not Fix Cardinality

`sync=true` coalesces concurrent cache-miss loads per provider support, without changing metric label design. If code still tags `cache_key="..."`, series still explode.

### 9.5. Separate Cache Name From Key Expression

`@Cacheable(cacheNames="productViews", key="#p0")`:

```text
cache_name  = productViews (small set)
cache_key   = value of #p0 (potentially huge set)
```

Attach `cache_name` to metrics, never the SpEL `key` result. For per-key debugging, use controlled trace/log sampling.

## 10. Redis Observability: Server-Wide Metrics Are Not App Hit Rate

Redis exposes useful server counters, command stats, memory, evictions, client connections, and replication info. However, **Redis server counters do not share the same denominator as Spring application cache metrics**.

### 10.1. `keyspace_hits` and `keyspace_misses`

Redis `INFO stats` includes `keyspace_hits` and `keyspace_misses`. They measure Redis server key lookups per Redis rules, without separating:

- Individual service cache regions.
- Caffeine L1 hits occurring ahead of Redis.
- One business request issuing multiple Redis commands.
- Keys used for sessions, distributed locks, or rate limiting.
- App A's GETs vs. App B's lookups on a shared Redis.

Therefore:

```text
Redis global keyspace hit ratio
  ≠ logical business request cache hit rate
  ≠ productViews Redis tier hit rate alone
```

Global ratios remain valuable for **Redis instance/cluster health and trends**, not as the KPI for a single `@Cacheable` method.

### 10.2. Instrument Cache Access at the Client

A client wrapper can emit:

```text
cache_name="productViews"
tier="redis"
operation="get"
outcome="hit|miss|error"
```

This stays closer to application logic. Over the network, include serialization failures and retry behavior, measuring **wall-clock client duration** separately from server metrics.

### 10.3. Read-Path Example With Fixed Outcomes

```java
package example.metrics;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.RedisTemplate;

public final class MeasuredRedisLookup {
    private final RedisTemplate<String, byte[]> redis;
    private final CacheLookupMetrics metrics;

    public MeasuredRedisLookup(
            RedisTemplate<String, byte[]> redis,
            CacheLookupMetrics metrics) {
        this.redis = redis;
        this.metrics = metrics;
    }

    public byte[] getRaw(String cacheKey) {
        // cacheKey is used for data access, NEVER passed to metrics.
        try {
            byte[] result = redis.opsForValue().get(cacheKey);
            metrics.record(CacheTier.REDIS,
                result == null ? LookupOutcome.MISS : LookupOutcome.HIT);
            return result;
        } catch (DataAccessException ex) {
            metrics.record(CacheTier.REDIS, LookupOutcome.ERROR);
            throw ex;
        }
    }
}
```

This illustrates **Redis GET transport + presence**. It does not validate JSON/schema/version; if bytes exist yet fail validation, emit a separate `cache_payload_invalid_total{reason=...}` or logical invalid outcome. **Never equate `result != null` with business `HIT_VALID`** when deserialization and validation follow.

### 10.4. Metrics for Redis Clusters

Track at minimum:

- Command throughput/p95/p99 and timeouts.
- Connections/pool wait, reconnects, command queues.
- CPU, memory/RSS, evictions, used memory vs. configured limit.
- Replication lag, failover/topology events.
- Network bytes in/out, blocked clients, hot shards.
- Error rates by small operation group, **never raw Redis command arguments**.

Exporter metric names vary by Redis exporter and version. **Verify actual metric names** instead of alerting on guessed series. In Redis Cluster, faults can isolate to a single node/shard; a `node`/`cluster` label helps once budgeted.

### 10.5. Never Create Labels From Redis Key Names

Anti-pattern:

```text
redis_command_duration_seconds{
  command="GET",
  key="productView:v3:tenantA:P42"
}
```

APM agents may auto-instrument Redis command spans. Configure **command argument sanitization**: capture `GET` and service/cache region, never full keys, raw queries, or credentials in metric/span labels.

## 11. Micrometer `MeterFilter`: Stopping Cardinality Bugs Before They Spread

The best defense is **never emitting dangerous labels in code**. Meter filters and SDK views act as a **secondary guardrail** if instrumentation slips past code review.

### 11.1. Denying High-Cardinality Tags on Cache Metrics

In Spring Boot with Micrometer:

```java
package example.metrics;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CacheMetricGuardConfiguration {

    @Bean
    MeterFilter rejectPerKeyMetricTags() {
        return MeterFilter.deny(id -> {
            if (!id.getName().startsWith("cache.")) {
                return false;
            }
            return id.getTag("cache_key") != null
                || id.getTag("user_id") != null
                || id.getTag("tenant_id") != null
                || id.getTag("trace_id") != null
                || id.getTag("request_id") != null
                || id.getTag("exception_message") != null;
        });
    }
}
```

**Semantics:** the filter **rejects registration of meters carrying forbidden tags**; it does not collapse them into a healthy aggregate series. Teams still have to fix the instrumentation so it stops passing bad tags, because a denied meter vanishes from dashboards.

### 11.2. Capping Observable Cache Names

Micrometer provides a filter capping distinct tag values seen:

```java
@Bean
MeterFilter boundCacheRegionNames() {
    return MeterFilter.maximumAllowableTags(
        "cache.", "cache_name", 12, MeterFilter.deny());
}
```

This is an **example**: at most 12 `cache_name` values for meters starting with `cache.`; choose the right ceiling for your system. Beyond the limit, new meters are denied; **it does not fold excess values into `"other"`**, nor does it delete already-registered meters.

**Important limitations:**

- Filters intercept **meter registration** per registry behavior, not objects already registered beforehand.
- Installing a filter after meters exist cannot be assumed to retroactively purge them.
- A prefix-scoped filter does not guard metrics outside that prefix (e.g., `http.server.requests` tagged with `userId`).
- Denied meters make metrics disappear—test, alert, and log **instrumentation contract violations**.

### 11.3. Allowlists Beat Denylists

A denylist easily misses `account_id`, `key_hash`, `resource_path`, or `sku`. For core metrics, enforce an **explicit allowlist of permitted tags**:

```text
cache.lookup:
  cache_name: [productViews, categoryViews, publicSearch]
  tier: [l1, redis]
  operation: [get]
  outcome: [hit, miss, error]
```

This acts as an **enforceable contract** via wrappers/enums or registration validation. Never let an unreviewed tag name ship to production.

### 11.4. Why Not Just Map Every Key to `other` and Call It Done?

Mapping every `cache_key` to `other` controls cardinality **if done before registration/ingestion and all other attributes remain bounded**. Still ask:

- Can we **drop** that tag completely?
- Do counters merge cleanly under the metric's definition?
- Does another label still carry the same identifier?
- Does transforming the label break metric semantics?

**Do not drop a label downstream after millions of series were already registered in the app registry** and assume client overhead disappeared. Stop bad tags at the source or SDK view as early as possible.

### 11.5. Dynamic Meter Removal Is Not a Default Strategy

Micrometer supports removing meters via API/provider hooks, yet registering and deleting meters per key on every TTL cycle still causes churn, races, lock contention, and data loss. **Never try to rescue per-key labels with scheduled meter cleanup**; design aggregate metrics from the start.

## 12. Histograms and Percentiles Need Dedicated Budgets

Latency is the most important signal when caches slow down, yet choosing the wrong aggregation multiplies series faster than counters.

### 12.1. Timers by Region and Tier

Micrometer example:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

Timer timer = Timer.builder("cache.load.duration")
    .description("Latency of cache source loads")
    .tag("cache_name", "productViews")
    .tag("tier", "origin")
    .tag("result", "success")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(5),
        Duration.ofMillis(20),
        Duration.ofMillis(100))
    .register(registry);

// After an actual load:
timer.record(Duration.ofMillis(12));
```

Exact bucket counts and exported series depend on Micrometer/Prometheus settings and SLO bounds. Notice the code intentionally **omits** `productId` or `cacheKey`.

### 12.2. Classic Histograms Auto-Generate the `le` Label

Prometheus classic histograms export as:

```text
cache_load_duration_seconds_bucket{le="0.005",...}
cache_load_duration_seconds_bucket{le="0.02",...}
...
cache_load_duration_seconds_sum{...}
cache_load_duration_seconds_count{...}
```

`le` is bounded by **bucket configuration**, not user input. Still, buckets × label combinations multiply series counts quickly. Keep bucket boundaries tight and enable histograms only where latency SLOs/alerts require them—never on thousands of dynamic meters.

### 12.3. Client-Side Percentiles vs. Aggregatable Histograms

With 12 pods, each pod could compute its own p99. **The average of 12 per-pod p99s is not the cluster p99.** Classic Prometheus histograms let you sum buckets across `le` and apply `histogram_quantile`, with accuracy governed by bucket spacing.

Client-side summary percentiles usually **cannot be aggregated accurately across pods**. Pick histograms suited to your SLO and storage budget rather than chasing locally convenient summaries.

### 12.4. Native Histograms Require Backend Review

Native histograms can reduce certain bucket overhead and represent distributions differently than classic buckets, yet availability, schema, remote-write support, and cost vary across Prometheus/OTel/backend versions. **Do not apply classic bucket multipliers blindly to native histograms**, and never switch to native histograms just to keep `cache_key` labels.

### 12.5. When Histograms Are Unnecessary

Hit/miss/eviction counters and queue-depth gauges are often enough for diagnostics. Enable histograms selectively on latency paths with explicit SLOs/alerts:

```text
cache load latency (origin DB): histogram
cache API logical latency: histogram
total cache keys (estimated): gauge
cache hits/misses: counters
```

Recording a histogram per **individual key on every lookup** carries cost wildly out of proportion to its benefit.

## 13. PromQL: Reading Cache Metrics Without Per-Key Labels

These queries assume our **custom-instrumented** metrics export to Prometheus as:

```text
cache_lookup_total{cache_name,tier,operation,outcome}
cache_source_calls_total{dependency,reason,result}
cache_load_duration_seconds_bucket{cache_name,tier,result,le}
cache_load_duration_seconds_sum{cache_name,tier,result}
cache_load_duration_seconds_count{cache_name,tier,result}
```

**Verify real metric names and labels** on your system; exporter/Micrometer naming conventions, unit scaling, and auto-bindings can vary.

### 13.1. Cache Lookup Hit Rate by Tier and Region

```promql
sum by (cache_name, tier) (
  rate(cache_lookup_total{operation="get",outcome="hit"}[5m])
)
/
clamp_min(
  sum by (cache_name, tier) (
    rate(cache_lookup_total{operation="get",outcome=~"hit|miss"}[5m])
  ),
  1e-9
)
```

Numerator is hit lookups/s; denominator is **hit+miss lookups/s**, excluding errors from misses. Track availability errors separately. Without traffic, rates can be empty or near zero—**never interpret 0% with no traffic as a broken cache**. Display lookup RPS alongside ratios.

### 13.2. Cache Miss QPS

```promql
sum by (cache_name, tier) (
  rate(cache_lookup_total{operation="get",outcome="miss"}[5m])
)
```

This is **lookup miss QPS**, not automatically source DB QPS. L1 misses may hit Redis L2; requests may coalesce, batch, or fan out inside loaders.

### 13.3. Redis Lookup Error Rate

```promql
sum by (cache_name) (
  rate(cache_lookup_total{tier="redis",outcome="error"}[5m])
)
```

Display alongside client command latency and origin errors. A Redis timeout happens before key presence is known, so **never fold timeouts into hits or misses**.

### 13.4. Origin Load Calls/s

```promql
sum by (dependency, reason) (
  rate(cache_source_calls_total{result="success"}[5m])
)
```

Measures **actual source load**. If miss rate jumps while origin QPS stays flat, single-flight or Redis L2 is absorbing it; if origin QPS jumps faster than misses, check retries, refreshes, and query fan-out.

### 13.5. p99 Source Load Latency (Classic Histogram)

```promql
histogram_quantile(
  0.99,
  sum by (le, cache_name, tier) (
    rate(cache_load_duration_seconds_bucket[5m])
  )
)
```

**Notes:**

- Meaningful only if the metric is genuinely a classic histogram with `_bucket` and those labels.
- Buckets must be compatible across pods before summing.
- p99 is an estimate from bucket boundaries, not an exact percentile.
- Never sum per-pod p99s.
- If `data_class` groups carry distinct SLOs, separate them via **bounded** labels or distinct metric families.

### 13.6. Loader Error Budget

```promql
sum by (dependency) (
  rate(cache_source_calls_total{result="error"}[5m])
)
/
clamp_min(
  sum by (dependency) (
    rate(cache_source_calls_total{result=~"success|error"}[5m])
  ),
  1e-9
)
```

Alerts need a **minimum traffic threshold** so 1 error out of 2 requests does not page. Gate on sufficient source RPS tuned to your SLO and workload.

## 14. PromQL: Measuring Metric Cardinality Itself

To catch a sudden series explosion, do not look only at hit-rate charts. Monitor series counts and their sources.

### 14.1. Count Cache Series

```promql
count({__name__=~"cache_.*"})
```

This returns active series present at evaluation time, **not total historical series in retention**. Adjust the regex if recording rules, renamed metrics, or other prefixes are used.

### 14.2. Find Largest Metric Families

```promql
topk(
  10,
  count by (__name__) ({__name__=~"cache_.*"})
)
```

Shows which metric family contributes the most series. It does not identify the offending label directly; drill down by label/instance using controlled queries, metadata APIs, or the backend's cardinality explorer.

### 14.3. Count Series by Cache Region

```promql
count by (cache_name, tier) (cache_lookup_total)
```

With 3 outcomes × 1 operation × a handful of instances, counts stay below a predictable upper bound. If `cache_name` shows thousands of values, instrumentation is creating dynamic regions.

### 14.4. Series by Instance and Rollout

```promql
count by (instance) ({__name__=~"cache_.*"})
```

Finds pods emitting unusually high series counts. In Kubernetes, `pod`/`instance`/`container` labels come from service discovery/scraping, so series still multiply by replica count even if Java code omits them. Pod restarts also drive **historical churn**.

### 14.5. Prometheus TSDB Metrics

Self-managed Prometheus often exposes:

```promql
prometheus_tsdb_head_series
```

along with head/ingest/scrape metrics. These reflect the **entire Prometheus TSDB head**, not just cache metrics; managed backends or different versions expose different names. When head series climb, inspect **metric contributors and ingestion rates** before blaming one service.

### 14.6. Scrape Samples After Relabeling

Prometheus typically exposes scrape diagnostics like:

```text
scrape_samples_scraped
scrape_samples_post_metric_relabeling
```

Useful for catching noisy targets and measuring metric relabeling impact. Remember that **post-scrape relabeling** shrinks TSDB writes yet **does not shrink meters allocated inside the JVM** or `/actuator/prometheus` response sizes prior to filtering.

## 15. Why `topk` Queries Never Fix Cardinality at the Source

A common fallacy:

> "Just wrap the per-key metric in `topk(10,...)`, so the dashboard draws only 10 lines; then cost is tiny."

False because of execution order:

```text
Application creates 200.000 per-key meters
  → SDK/registry stores meters
  → Prometheus scrapes samples
  → Backend ingests/indexes series
  → PromQL topk(10) selects 10 for display
```

`topk` restricts only **query output**, not creation or ingestion. To cut cost, **aggregate before meter registration** or run bounded-state heavy-hitter tracking and export aggregates.

### 15.1. Even Top-K Labels Churn

Exporting:

```text
cache_hot_key_hits{key="P42"}  12345
cache_hot_key_hits{key="P43"}  11901
...
```

when the top-K rotates every minute keeps changing the `key` label, causing unbounded historical series growth and risking customer ID exposure.

Emit Top-K lists to an **access-controlled, retention-bounded artifact, log, or analytics table**—or if exported as metrics, use a **rank bucket/index with very clear semantics**, noting rank 1 across two minutes need not refer to the same key.

### 15.2. Sampled Events and Sketches

At 1 million requests/minute, you can:

- Sample a fraction of requests to inspect key distributions.
- Use Count-Min Sketch for bounded-memory frequency estimates.
- Use Space-Saving/Top-K to retain heavy-hitter candidates.
- Refresh a bounded offline/streaming table for an ACL-protected dashboard.

**Never use approximate sketches as authoritative rate limits or authorization enforcement** when business rules demand strict guarantees. Sketches excel at distribution visibility and heavy-hitter detection, not access control.

### 15.3. Limit Logging Every Key Access

Logging every Redis GET with raw keys generates terabytes of logs and leaks metadata. Mitigate via:

- Fixed-rate or trace-based sampling.
- Higher sampling strictly for **bounded error classes**.
- Hash/HMAC fingerprints when correlation is needed.
- Strict TTL/retention and RBAC on log stores.
- Zero credentials, raw queries, or PII in logs.

Logging and tracing also have **cardinality and ingestion budgets**, managed under a different model than metric TSDBs.

## 16. OpenTelemetry: Attribute Cardinality Starts in the SDK

OpenTelemetry calls metric labels **attributes**. The exact same problem applies: a metric stream is keyed by instrument, resource/scope, and attribute set in the SDK/backend. Attaching unbounded `cache.key` or `user.id` explodes data points and series even without Prometheus.

### 16.1. Principle

```text
metric attributes:
  cache.name = "productViews"
  cache.tier = "redis"
  cache.operation = "get"
  cache.result = "hit"

Do NOT attach:
  cache.key = "productView:v3:tenantA:P42"
  enduser.id = "..."
  trace_id = "..."
```

In OTel, semantic convention names and cardinality-limit APIs evolve across versions; **never assume an attribute name is standard** without checking your active SDK/semconv release.

### 16.2. Views and Attribute Filtering

OTel SDKs commonly support **Views** or config rules to drop/transform attributes, aggregations, and cardinality limits per instrument:

```text
Before SDK aggregation/export:
  keep [cache.name,cache.tier,cache.operation,cache.result]
  drop [cache.key,user.id,request.id]
```

This is **policy pseudocode**, not copy-paste Java API across every SDK version. Apply filtering as close to the source as possible: dropping attributes only at the final backend still leaves upstream processors burning memory and CPU.

### 16.3. Cardinality Limits Can Reduce Resolution

SDKs or backends enforcing cardinality caps may bucket overflow combinations into an overflow aggregate or drop points depending on implementation. That **protects infrastructure**, yet metrics lose exact consistency with request totals. Never rely on overflow limits as a substitute for proper instrumentation labels.

When overflow/limits exist, monitor and alert on **dropped or overflowed series** per your SDK/exporter capabilities.

### 16.4. Resource Attributes Also Multiply Series

`service.name`, `service.instance.id`, `k8s.pod.name`, and `deployment.environment` come from OTel Resources or collectors rather than cache code, yet still fragment backend series. High pod counts and pod churn expand historical storage.

**Do not attach every resource attribute to every metric query unnecessarily.** Backends can aggregate by service/region, while real billing/load follows what is actually emitted.

### 16.5. Traces Differ From Metric Attributes

A trace span carries unique IDs to tie a request together; that is no reason to put `trace_id` into **metric attributes**. Where backends/exporters support exemplars linking histogram buckets to trace IDs, you can drill from p99 metrics into traces **without creating a time series per trace**.

## 17. How to Investigate a Tenant or User Without Putting IDs in Metrics

A common question:

> "Without a `tenant_id` label, how do we tell if tenant A is causing cache misses?"

You can observe at multiple layers **without turning every tenant into a permanent time series**.

### 17.1. Layer One: Small-Cohort Metrics

```text
tenant_plan = free|business|enterprise
workload   = interactive|batch
data_class = catalog|search|profile
```

Include these only when values are **controlled**, total combinations stay within budget, and they guide decisions. Plan tiers do not replace per-tenant authorization or rate limits; they are **cohorts** for trend visibility.

### 17.2. Layer Two: Sampled Logs and Traces

When a region shows high misses, on-call can inspect a sampled trace/log carrying:

```text
cache_name=productViews
tier=redis
outcome=miss
duration_ms=25
trace_id=<opaque correlation ID>
tenant_fingerprint=<HMAC fingerprint if needed>
```

Never promote tenant fingerprints into metric labels. Logs/traces still require access controls, sampling, and retention because HMAC fingerprints allow correlating events for the same tenant.

### 17.3. Layer Three: Targeted, Time-Bounded Analysis

When investigating a specific tenant is genuinely required:

- Run an **ad-hoc query** on an appropriately permissioned audit/analytics store.
- Enable targeted sampling/tracing for a strictly bounded time window with approval and guardrails.
- Collect top-N tenants/keys into a **bounded table** or secured report—never persist individual IDs as metrics.
- Revert/turn off heightened sampling once investigation finishes.

Never leave a `tenant_id` label enabled permanently just for rare debugging cases.

### 17.4. Per-Tenant Rate Limiting Differs From Per-Tenant Metrics

A rate limiter may track **per-tenant state** to enforce quotas accurately—that is operational limiter state with business-driven cardinality. Limiter metrics can still stay aggregated:

```text
limit_decision_total{plan="business",result="rejected"}
```

Exact per-tenant enforcement lives in the limiter store, not as a Prometheus time series per tenant.

### 17.5. Separate Access Controls for Telemetry Data

A raw cache key can reveal:

- Account IDs, emails, phone numbers.
- Sensitive search queries.
- Document IDs and resource relationships.
- Session identifiers or token fragments.
- Tenant existence and activity levels.

Someone permitted to view infrastructure dashboards is not automatically authorized to view this data. Keeping identifiers out of metric labels enforces a **privacy and security boundary**.

## 18. Multi-Tier Caching: Choosing Hit-Rate Denominators

Suppose in 60 seconds:

```text
1.000 logical product reads
L1 hits:                   700
L1 misses:                300
Among the 300 L1 misses:
  Redis L2 hits:           240
  Redis L2 misses:          60
Among the 60 L2 misses:
  Single-flight:            20 unique source loads
```

Ratios:

\[
h_{L1} = \frac{700}{1000} = 70\%
\]

\[
h_{L2\mid L1miss} = \frac{240}{300} = 80\%
\]

\[
h_{\text{effective no-origin}} =
\frac{700+240}{1000} = 94\%
\]

Unique source loads equal `20`, not `60`, thanks to miss coalescing. **If each of the 20 loads queries multiple DB tables, actual SQL count can still exceed 20.**

### 18.1. Do Not Mis-Add Percentages

`70% + 80% = 150%` makes no sense because denominators differ. Compute conditionally or use raw event counts.

### 18.2. Separate Request Cache Lookups From Refresh Loads

A background refresher may run 100 source reads in the same minute without any user-request misses. Tracking only `cache.miss` leaves origin QPS spikes unexplained. Record:

```text
cache_source_calls_total{reason="on_demand",result="success"}
cache_source_calls_total{reason="warmup",result="success"}
cache_source_calls_total{reason="refresh",result="success"}
```

`reason` must be a fixed enum; never include `jobId` or `productId`.

### 18.3. A Hit Does Not Guarantee Correctness

A cached entry may:

- Be past hard freshness.
- Have the wrong tenant or locale.
- Carry an old serializer schema.
- Reflect revoked permissions.
- Have a `sourceVersion` behind the DB.

Include dedicated metrics:

```text
cache_payload_invalid_total{cache_name,reason}
cache_stale_reject_total{data_class,reason}
cache_authorization_recheck_total{result}
```

All `reason`/`result` labels must be **bounded enums**. Never attach raw `sourceVersion` as a label: versions climb continuously per resource and write—use histograms, gauges, or mismatch totals by class instead.

### 18.4. Request p99 Differs From Cache GET p99

A 1 ms Redis GET does not mean the API responds in 1 ms. The API still runs auth, serialization, DB fallback, business logic, JSON encoding, and network I/O. Track:

- API latency p95/p99.
- L1/Redis lookup latency.
- Origin load latency.
- Queue/connection wait.
- Deserialize/serialization errors.
- GC/CPU.

Only then can you tell whether the cache lowers end-to-end latency.

## 19. Eviction and Capacity: Measure the Right Thing at the Right Scale

### 19.1. Distinguish Eviction From Expiration

Caffeine and Redis have provider-specific eviction/expiration semantics. An entry can disappear due to TTL, size/weight limits, manual invalidation, or Redis memory policy.

If recording reasons, define a small set:

```text
reason = capacity|expired|manual|replaced|unknown
```

Never **fabricate reasons** the provider does not expose. If Caffeine stats expose aggregate eviction counts in a given context, do not guess `cause` labels.

### 19.2. Redis Server Evictions Span Beyond One App Cache

Redis `evicted_keys` can climb due to all keyspaces/tenants sharing a server and `maxmemory` policy—it does not isolate `productViews`. Combine:

- Redis server memory and eviction trends.
- Reliable app-level namespace stats (if needed).
- Caffeine local eviction metrics per fixed cache region.
- Miss spikes correlated with origin QPS and latency.

Never `SCAN` millions of keys every 10 seconds to count prefixes and turn keys into labels; observation itself would overload Redis.

### 19.3. Entry-Count Gauges

An aggregate gauge:

```text
cache_entries{cache_name="productViews",tier="l1"}  18000
```

is completely different from:

```text
cache_entry_exists{cache_key="P42"} 1
cache_entry_exists{cache_key="P43"} 1
...
```

Entry counts can come from `estimatedSize()` or provider stats. If a Redis region lacks a cheap per-namespace count, **never run a full-region Redis SCAN on every scrape**; use sampled or offline inventory instead.

### 19.4. Gauge Lifecycle

Micrometer gauges can hold weak references to target objects depending on the binder/overload. Registering a gauge on a short-lived temporary object lets GC collect it and turn readings into `NaN`. Bind gauges once per lifecycle to a **long-lived state object** matching the service or cache—never per request or key.

### 19.5. TTL Expiration Does Not Shrink Meter Series Automatically

Once a per-key metric is registered, evicting the key from Caffeine or Redis does not tell Micrometer to delete the time series. The meter keeps consuming registry and TSDB resources. **Cache eviction policies are not metric retention policies.**

## 20. Budgeting Cardinality per Metric Family

Teams can enforce ceilings before merging instrumentation:

| Family | Label budget | Illustrative upper bound |
| --- | --- | ---: |
| `cache.lookup` | 8 names × 2 tiers × 3 outcomes × 10 instances | 480 |
| `cache.load.duration` | 8 names × 2 tiers × 2 results × 10 instances × 14 classic series | 4.480 |
| `cache.source.calls` | 4 deps × 3 reasons × 2 outcomes × 10 instances | 240 |
| `cache.entries` | 8 names × 2 tiers × 10 instances | 160 |
| `cache.evictions` | 8 names × 3 causes × 10 instances | 240 |

Total illustrative upper bound:

```text
480 + 4480 + 240 + 160 + 240 = 5.600 series
```

**This is not a universal quota.** Bucket counts, pods, exporter labels, environments/regions, unused combinations, and rollout churn all change real totals. Omit unused tiers or causes when semantics do not apply.

### 20.1. Budgets Must Account for Future Growth

Scaling from 10 to 40 replicas nearly quadruples active series. Adding a third region, a ninth cache region, or extra histogram buckets shifts the budget too.

Account for:

- Peak replica counts, autoscaling, and rolling-deploy overlap.
- Disaster recovery/failover running two regions concurrently.
- Retention and series churn from pod restarts.
- Histogram/summary config changes.
- Remote-write backend ingestion and egress quotas.

### 20.2. Per-Key Metrics Blow Budgets Regardless of Provider

With 50,000 simultaneous unique keys on top of 480 bounded series:

```text
480 × 50.000 = 24.000.000 potential series
```

Even if only 1% of combinations occur, `240.000` new series dwarfs the family's 480 target. That is why **banning cache-key labels upfront** works far better than trying to optimize queries after an outage.

### 20.3. Estimating Ingestion Rate

With `10.000 active series` scraped every 15 seconds and all series exporting every scrape:

\[
\text{samples/s} \approx \frac{10.000}{15} \approx 667
\]

Accidentally jumping to `1.000.000 series`:

```text
1.000.000 / 15 ≈ 66.667 samples/s
```

Nearly a 100× increase. **This is an idealized estimate** ignoring sparse metrics, failed scrapes, histogram encodings, compression, remote-write retries, and backend specifics. Use it for order-of-magnitude checks, not exact invoice prediction.

### 20.4. A Global Series Cap Alone Is Not Enough

Maintain:

- Per-service budgets.
- Per-metric-family budgets.
- Maximum cache-region counts.
- Allow/denylists for high-cardinality labels.
- Alerts on series-count growth and samples/s spikes.
- Review gates for histogram configs and OTel Views.
- Designated owners for exceptions/overrides.

A coarse global cap lets one runaway service eat the entire quota and silently drop metrics from healthy services.

## 21. Governance: Review Labels Like an API Contract

Every PR adding cache metrics should answer:

1. Which **operational decision** does this metric support?
2. Which metric type is it (Counter, Gauge, Timer, Histogram)?
3. What is the **full label list** after combining app code, SDK, and scrape resource labels?
4. What is the **maximum expected cardinality** of each label?
5. Can users, keys, exceptions, or URLs influence any label value freely?
6. Does a new value appear on every deploy, replica, or tenant?
7. How many histogram buckets/series exist per label set?
8. Will adding a namespace or cluster breach budget?
9. Could sensitive data leak into observability?
10. If you drop that tag, can dashboards still answer the core question?

### 21.1. Metric Ownership

Every useful metric needs:

- An **Owner** (service/team).
- Purpose and dashboard/alert consumers.
- Expected max label values.
- Retention and backend/ingestion quota.
- Rename/schema-evolution and deprecation rules.
- Tests proving label cardinality stays within budget.

If nobody consumes a metric while every scrape emits tons of series, **deleting the instrumentation** is a smart optimization.

### 21.2. Static Label Enums vs. Dynamic Strings

Good:

```java
enum LoadFailureClass {
    TIMEOUT,
    DESERIALIZATION,
    SOURCE_UNAVAILABLE,
    SOURCE_REJECTED,
    OTHER
}
```

Bad:

```java
String label = exception.getMessage()
    + " for " + productId + " tenant " + tenantId;
```

An enum constrains values only if **every writer** uses it. If another caller emits `reason=Exception.toString()` into the same metric family, cardinality still explodes.

### 21.3. Never Build Metric Names via String Concatenation on Hot Paths

```java
// ANTI-PATTERN:
String metric = "cache.hit." + cacheKey;
registry.counter(metric).increment();
```

Every new metric name creates a distinct time series. Use fixed metric names with bounded tags, or pre-registered aggregate counters created at bean startup.

### 21.4. Common Infrastructure Labels Are Not Free

`service.name` and `deployment.environment` are usually good labels. Adding:

```text
git_sha=<per build>
pod_uid=<per restart>
image_digest=<per rollout>
instance_id=<per pod>
```

creates substantial churn. Not all are wrong—`instance` helps debug single pods—what matters is **calculating total series/retention and keeping only dimensions you truly use**.

### 21.5. Scope Version Labels Carefully

`cache_schema_version` (`v2|v3` during rollouts) helps track decode errors. Conversely, a `record_source_version` label incrementing on every write explodes cardinality. Distinguish:

- **Schema version**: bounded, clear lifecycle.
- **Source/entity revision**: per-resource dynamic; never use as a metric label.
- **Deployment version**: churns across releases; consider dashboards/traces instead of every metric.

### 21.6. Watch for Multiple Sources Feeding One Dashboard

When Actuator already binds Caffeine stats, a custom wrapper tracking the same lookups will **double count** if dashboards sum both. Keep distinct names and semantics:

```text
caffeine_cache_gets_total  → provider lookup stats
app_cache_lookup_total     → application wrapper
app_origin_load_total      → actual source reads
```

Exact names depend on your exporter. Document every metric's denominator and boundary so incompatible families are never summed into one KPI.

## 22. Micrometer Unit Tests: Many Cache Keys Must Not Create Many Meters

Regression tests catch explosions in CI **before high-cardinality labels reach Prometheus**.

### 22.1. Testing a Bounded Metrics Class

```java
package example.metrics;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CacheLookupMetricsTest {
    @Test
    void manyKeysMustNotCreatePerKeyMeters() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CacheLookupMetrics metrics = new CacheLookupMetrics(registry);
            int before = registry.getMeters().size();

            for (int i = 0; i < 1_000; i++) {
                String simulatedCacheKey = "productView:P" + i;
                // Key is used in cache logic, NEVER passed to metrics.
                assertNotNull(simulatedCacheKey);
                metrics.record(CacheTier.L1, LookupOutcome.MISS);
            }

            int after = registry.getMeters().size();
            assertEquals(before, after);
            assertEquals(6, after); // 2 tiers × 3 outcomes in this example.
        }
    }
}
```

This test requires no Redis or DB. It proves `CacheLookupMetrics` registers meters once at construction and reuses them; **it does not prove all other code paths in the app are safe**.

### 22.2. Testing Filters That Reject Key Tags

```java
import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

@Test
void registryRejectsRawCacheKeyTag() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        registry.config().meterFilter(
            MeterFilter.deny(id ->
                id.getName().startsWith("cache.")
                    && id.getTag("cache_key") != null));

        registry.counter("cache.lookup",
            "cache_key", "productView:P42").increment();

        assertNull(registry.find("cache.lookup")
            .tag("cache_key", "productView:P42").counter());
    }
}
```

Put this test method inside an appropriate JUnit test class. **A denied meter turns into a no-op, so seeing no series does not mean instrumentation logic was fixed.** Pair filter tests with assertions that expected aggregate counters still record.

### 22.3. Testing Expected Tags Still Exist

```java
@Test
void expectedAggregateCounterIsStillAvailable() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        CacheLookupMetrics metrics = new CacheLookupMetrics(registry);
        metrics.record(CacheTier.REDIS, LookupOutcome.HIT);

        var counter = registry.find("cache.lookup")
            .tag("cache_name", "productViews")
            .tag("tier", "redis")
            .tag("outcome", "hit")
            .counter();

        assertNotNull(counter);
        assertEquals(1.0, counter.count(), 0.00001);
    }
}
```

This prevents overly aggressive filters from **dropping essential metrics too**.

### 22.4. Testing Against User/Tenant/Key Leaks in Meter IDs

```java
@Test
void meterIdsDoNotContainDynamicIdentifiers() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        CacheLookupMetrics metrics = new CacheLookupMetrics(registry);
        metrics.record(CacheTier.L1, LookupOutcome.HIT);

        registry.getMeters().forEach(meter -> {
            var id = meter.getId();
            assertNull(id.getTag("cache_key"));
            assertNull(id.getTag("user_id"));
            assertNull(id.getTag("tenant_id"));
            assertNull(id.getTag("trace_id"));
            assertFalse(id.getName().contains("P42"));
        });
    }
}
```

**Caution:** this checks only known forbidden tag names. Do not let someone bypass it by renaming `cache_key` to `cache_key_hash`; enforce an allowlist contract and code review.

### 22.5. Bounding Dynamic Cache Regions

If a region factory derives names from tenants, test:

```text
Generate 1.000 tenant IDs
Invoke cache manager lookup / metrics emission
Assert:
  cache region names remain within allowlist
  metric series <= budget
  1.000 native cache instances were NOT created
```

Test **`CacheManager` lifecycle** as well as the registry: dynamic cache regions leak memory even when metrics are denied.

## 23. Integration Tests: Inspecting Series After Exporters Attach Labels

`SimpleMeterRegistry` does not capture transformations added by Prometheus registries, Spring Actuator, OTel Collectors, and Kubernetes scrape labels.

### 23.1. Testing With Spring Boot Actuator

In integration tests:

1. Boot the Spring context with real cache configuration.
2. Configure a fixed cache region.
3. Run 1,000 distinct keys through Spring Cache/Redis/Caffeine.
4. Scrape the metrics endpoint (if enabled in test).
5. Count lines/series in `/actuator/prometheus` per cache metric family.
6. Assert no `cache_key`, `tenant_id`, raw URI, or dynamic exception messages appear.
7. Assert expected hit/miss/latency metrics are present.
8. Compare against the single-JVM budget and project fan-out across pods.

Do not expose unnecessary management endpoints to the internet just for tests; run in an access-controlled environment.

### 23.2. Testing a Rolling Deployment

```text
Old app version:
  cache regions = productViews,categoryViews
New app version:
  cache regions = productViews,categoryViews,publicSearch

Old+new pods run 2 versions concurrently
→ active series may climb due to two deployments/pod labels
→ must NOT generate 100.000 regions per resource ID
```

Active series during rollouts scale with pod count, not just cache regions. Do not page on normal rollouts; budget for rollout concurrency overlap upfront.

### 23.3. Testing Histogram Multipliers

For a bounded-label Timer/Histogram:

- Capture the exact `_bucket`, `_count`, and `_sum` lines emitted.
- Multiply by peak replica count.
- Modify bucket configs and measure the delta.
- Verify PromQL `histogram_quantile` does not break across version rollouts.

Never assume 12 configured buckets emit exactly 12 lines; extra infinity buckets or exporter encodings may differ.

### 23.4. Testing Label Churn

Run a multi-window test:

```text
Time window 1: create cache keys K1..K10.000
Time window 2: expire/evict them
Time window 3: create keys K10.001..K20.000
```

Expected:

- Metric registry size stays virtually constant.
- Cache entry count and eviction counters move per semantics.
- Zero 20,000 new series created from keys.
- Source QPS stays instrumented by region and reason.

**Cache TTL/eviction never shrinks metric series**, making churn tests effective at catching hidden `Counter.builder(...key...)` calls.

### 23.5. Never Run Unbounded Cardinality Load Tests in Production

Creating 1 million keys/meter tags can crash the registry or monitoring stack in production. Use a smaller proof-scale test (e.g., 1,000 keys) to assert the flat series-count invariant, and run capacity benchmarks only in isolated, budgeted test environments.

## 24. Catching High Cardinality in Code Review and Static Checks

### 24.1. Code Anti-Patterns to Flag

Watch for:

```java
registry.counter(name, "key", key);
registry.timer(name, "userId", userId);
registry.gauge("cache.entry", Tags.of("cacheKey", key), entry);

span.setAttribute("cache.key", rawKey);
logger.info("Redis key={}", rawKey);
```

In the snippet above, the last two lines are tracing/logging (they don't create metric time series directly), yet still carry privacy and ingestion risks. Govern them with dedicated policies rather than lumping them into TSDB cardinality.

### 24.2. Look Beyond the Variable Name `key`

A cache key might be disguised as:

```text
id, sku, search, account, path, filter,
requestHash, tokenHash, partition,
user, objectId, resourceId
```

Review **data origin and value domain**, not just `grep` for `cache_key`. Even `reason=exception.getClass().getSimpleName()` can vary widely across complex plugin classpaths; map exceptions to an application-defined enum to stay bounded.

### 24.3. Checking Against a Metric Contract Manifest

Teams can maintain a contract in docs or config:

```yaml
metric: cache.lookup
type: counter
labels:
  cache_name: [productViews, categoryViews, publicSearch]
  tier: [l1, redis]
  operation: [get]
  outcome: [hit, miss, error]
forbidden:
  - cache_key
  - tenant_id
  - user_id
  - trace_id
  - exception_message
```

This is an **illustrative contract layout in the lesson**, not a file to create or a mandatory Micrometer schema. CI can diff exported metric IDs against the allowlist and fail on unapproved labels.

### 24.4. When a Metric Has No Owner

Unused metrics burn storage for nothing. Periodically audit:

- Series and ingestion cost per service and metric name.
- Which metrics dashboards and alerts actually query.
- Newly added high-cardinality labels.
- Denied/overflowed metrics and missing data.
- Retention aligned with SLO query needs.

Pruning unused metric families works alongside label standardization.

## 25. Designing a Dashboard Just Right for Cache Incidents

A good dashboard needs zero individual Redis keys. Focus on **request → L1 → Redis → source → response**, combined with data-quality metrics.

### 25.1. Core Dashboard Groups

| Group | Metrics | What to inspect when abnormal |
| --- | --- | --- |
| Traffic | Request RPS, p50/p95/p99, error rate | Are users affected? |
| Cache effectiveness | L1 hit %, Redis conditional hit %, overall source avoidance | Which tier is missing? |
| Cache dependency | Redis command latency/timeouts/reconnects | Is L2 available? |
| Source protection | Origin reads/s, pool wait, query p99, rejections | Are misses overwhelming the source? |
| Capacity | Caffeine estimated entries, Redis memory/evictions | Eviction or thrashing? |
| Freshness | Stale rejections, invalidation lag, version mismatches | Are values accurate? |
| Refresh/warm | Queue depth, inflight, rejected tasks, warm progress | Is background work overloading? |
| Telemetry health | Active cache series, samples/s, scrape duration/errors | Is observability itself failing? |

**Prioritize** panels that drive concrete actions: adjusting bounded source quotas, tuning TTL/eviction, rolling back a serializer, throttling warm-up, or disabling an offending high-cardinality tag.

### 25.2. Never Plot One Line per Key

A chart with 100,000 keys is unreadable and heavy. Plot instead:

- One line per **cache region**.
- One line per **tier**.
- Bounded outcome/error groups.
- Top-N cache regions by origin load or evictions.
- Drill-down links to sampled traces/logs or protected heavy-hitter reports when needed.

### 25.3. SLO Alerts Should Not Rely on Hit Rate Alone

A hit-rate dip is not an incident if the source is healthy and API latency stays within SLO. Conversely, a 99% hit rate can still mask a few expensive misses driving up p99.

A practical alert combines:

```text
API p99 > target
AND
(origin_read_calls rising OR Redis timeouts rising)
AND
traffic large enough for the metric to be meaningful
```

This is **illustrative logic**, not a copy-paste production alert expression. Apply error-budget/burn-rate policy, windows, and thresholds per API.

### 25.4. Dedicated Cardinality Alerts

Illustrative rule when a service job has a stable identifier:

```promql
count({job="data-caching",__name__=~"cache_.*"}) > 6000
```

The `6000` threshold is an **example tied to the Section 20 budget**, not universal across deployments. Account for pod/region growth and scrape scope, and match your real job/selector labels.

Beyond absolute thresholds, alert on **series growth rate** or **samples/s**. Rapidly climbing series per minute after a rollout warns early before hard quotas snap.

### 25.5. Telemetry Health Alerts Differ From Cache Health Alerts

`up == 0` or scraper errors can empty cache dashboards. **Never infer "no cache error metrics" means the API is healthy** when the metrics pipeline itself is down. Add heartbeats, independent service checks, and telemetry ingestion alerts.

## 26. When a Cardinality Explosion Happens: 12-Step Runbook

**Step 1 — Confirm symptoms.** Are metrics/backend CPU, memory, active series, scrape samples, query latency, and remote-write queues spiking? Is the cache API affected or only telemetry?

**Step 2 — Isolate the metric family.** Query counts by `__name__`, cache region, tier, and instance. Spot which family surged after a release or feature flag.

**Step 3 — Find the offending label.** Inspect for `cache_key`, `user_id`, `tenant_id`, raw URI, `request_id`, `exception_message`, dynamic `cache_name`, or per-key metric names.

**Step 4 — Assess sensitive data exposure.** Did tokens, PII, or resource IDs enter the metrics backend? If so, engage security/privacy incident handling and restrict access immediately.

**Step 5 — Stop generating new labels at the source.** Toggle off custom instrumentation via feature flag if available, or fix/roll back **only the instrumentation**—never `FLUSHALL` Redis or strip needed fields from data cache keys.

**Step 6 — Protect the observability backend.** For emergency relief, use metric relabeling/filters to **drop offending families before ingestion**, understanding that this is a downstream stopgap losing those metrics. Never confuse bulk `labeldrop` with fixing instrumentation.

**Step 7 — Preserve minimal essential metrics.** Protect API availability/latency, Redis errors, and source QPS; dropping all cache metrics blinds you during concurrent cache outages.

**Step 8 — Check application memory.** Micrometer registries that already allocated millions of meters keep holding heap even if Prometheus drops them at scrape time; ship the code fix and perform **controlled** pod restarts/rollouts rather than cooling all Caffeine caches simultaneously.

**Step 9 — Verify series count stabilizes.** Confirm new meters stop growing with keys, and scrape samples, TSDB head, and remote-write buffers settle per backend behavior.

**Step 10 — Understand retention.** Already-ingested series persist in historical storage until retention/compaction expires them; fixing the source **does not delete past data immediately**. Never delete TSDB/WAL files manually to "clean metrics" without a backed-up runbook and impact review.

**Step 11 — Add tests and budgets.** Pre-register bounded meters, enforce label allowlists/denylists, add a 1,000-key CI test, and alert on per-service series growth.

**Step 12 — Postmortem.** Record the release/metric owner, peak series/ingest rates, cost, cache error visibility during the incident, and follow-up actions.

### 26.1. Bounded Emergency Metric Drops

In Prometheus, `metric_relabel_configs` can drop samples matching a metric family before writing to TSDB. However:

- Targets still get scraped (network and app CPU cost remain).
- The JVM still allocated the meters/labels in memory.
- Dropping aggregate families blinds dashboards.
- Regex drops must be reviewed carefully so critical health metrics aren't dropped too.
- On managed collectors, filtering may occur after chargeable ingestion stages.

**The durable fix is stopping bad labels before meters are created**, not filtering solely at the end of the pipeline.

### 26.2. Why Not Restart All Pods Immediately?

Mass-restarting all pods can:

- Shrink the registry briefly while old code immediately recreates per-key series.
- Wipe Caffeine L1 cold across every pod.
- Spike Redis/DB QPS and trigger a cache stampede.
- Hurt user uptime worse than the metrics incident itself.

Hotfix/disable the high-cardinality instrumentation first, then roll out staggered by source capacity.

### 26.3. When High Cardinality Originates Elsewhere

App cache code might avoid `cache_key` while a global HTTP interceptor attaches raw URIs, or a trace-to-metrics processor promotes dynamic `span.name` values. Inspect the **entire pipeline**:

```text
Application instrumentation
  → Micrometer/OTel SDK
  → exporter
  → Collector/processors
  → Prometheus scrape/remote write
  → TSDB and dashboards
```

Fix labels at the layer creating them rather than auditing only the Redis wrapper while series keep climbing.

## 27. Quantitative Scenario: 20 JVMs and Per-Key Labels

Suppose a service has:

```text
20 JVMs (pods)
6 fixed cache regions
2 cache tiers
3 outcomes
Unique keys observed per pod in 1 hour = 50.000
Scrape interval = 15 seconds
```

### 27.1. Good Metric: Without Key Label

Upper bound for one counter family:

```text
20 × 6 × 2 × 3 = 720 series
```

In steady state, if every series emits a sample every scrape:

```text
720 / 15 ≈ 48 samples/s
```

### 27.2. Bad Metric: Adding `cache_key`

Rough upper bound:

```text
20 × 6 × 2 × 3 × 50.000
= 36.000.000 potential series
```

In practice, keys split across regions, tiers, outcomes, and pods rather than hitting every combination. Thus **36 million is a risk upper bound, not an exact measurement**. Even 1% (360,000 series) dwarfs 720.

If it is a 14-series classic histogram across the same combinations, the upper bound multiplies by another 14. Never run per-key histograms just because your monitoring backend has spare headroom.

### 27.3. Churn Over Time

Suppose each pod sees 50,000 mostly new unique keys per hour. Redis TTL is 5 minutes, yet metric series outlive keys. Over 24 hours:

```text
50.000 × 24 = 1.200.000 unique key-observations/pod
```

This assumes **non-repeating keys**; real workloads have overlap. Still, it shows why seeing only a few thousand current Redis keys never implies historical metric cardinality stays in the thousands.

### 27.4. Proper Fix

Instead of:

```text
cache_lookup_total{cache_key="productView:v3:tenantA:P42"}
```

Use:

```text
cache_lookup_total{
  cache_name="productViews",
  tier="redis",
  outcome="miss"
}
```

To learn whether `P42` is hot, use **budgeted, access-controlled sampled logs, traces, or top-K**—never turn every lookup of `P42` into a long-lived time series.

### 27.5. Distributed Cache Behavior

Redis L2 may be a shared cluster while Caffeine L1 is per-pod. One ultra-hot key can:

- Hit Caffeine across 20 pods and barely touch Redis.
- Miss L1 across pods simultaneously during a cold rollout and hit Redis.
- Miss across all pods during a Redis failover and hit the DB.

**Per-tier** metrics and source QPS capture these transitions far better than per-key metrics. Bounded top-K reports help isolate a specific hot key when needed.

## 28. Hands-On Exercise: Designing Observability for a Three-Tier Cache

### 28.1. Context

A Spring Boot API serves:

```text
GET /products/{productId}
GET /search?query=...&page=...
GET /users/me/preferences
```

Architecture:

```text
Spring Security / controllers
  → Spring Cache / application service
  → Caffeine L1 in each JVM
  → Shared Redis L2
  → PostgreSQL / external source API
```

Cluster starts at 10 pods, autoscaling up to 40 pods. Product IDs and search queries have huge cardinality. `tenantId` and `userId` are sensitive and prohibited from metric labels.

Requirements:

- Measure hit/miss/error per tier without tagging per key.
- Measure source loads and p99.
- Measure Caffeine estimated entries and Redis server memory.
- Detect evictions, timeouts, invalidation lag, and stale rejections.
- Support PromQL queries aggregating cleanly across pods.
- Keep active series within an agreed budget.

### 28.2. Partitioning Cache Regions

Keep region names fixed:

```text
productViews
publicSearch
userPreferences
```

Each region uses distinct key structures:

```text
productViews:
  tenant|product|locale|schema_version

publicSearch:
  tenant|canonical_query_hash|filters|page

userPreferences:
  trusted_subject_id|preference_version
```

Keys hold everything needed for cache isolation, yet **the key string must never become a metric label**. For `userPreferences`, enforce authorization/user scope even on cache hits.

### 28.3. Label Contract

Learners should design:

```text
cache.lookup
  cache_name = {productViews, publicSearch, userPreferences}
  tier       = {l1, redis}
  operation  = {get}
  outcome    = {hit, miss, error}

cache.source.calls
  dependency = {catalog-db, preferences-db, search-service}
  reason     = {on_demand, refresh, warmup}
  result     = {success, error}

cache.stale.reject
  data_class = {catalog, search, preferences}
  reason     = {expired, version, scope}
```

This is a **contract exercise**; not every region necessarily uses both tiers or every reason. Exclude unused combinations when budgeting real series.

### 28.4. Exercise Steps

1. Create three fixed `CacheRegion` enum values; never create regions per tenant.
2. Instrument cache lookups with Micrometer counters registered once.
3. Enable Caffeine `recordStats()` and verify provider metrics bind cleanly.
4. Instrument Redis GET hit/miss/error without raw keys in labels.
5. Add a `Timer` for origin loads with fixed cache region/dependency labels.
6. Add a `MeterFilter` denying `cache_key`, `tenant_id`, `user_id`, and `exception_message` on cache metric families.
7. Write a unit test proving 1,000 unique keys keep meter count constant.
8. Run a Spring context integration test measuring exported series count.
9. Inject a Redis timeout: verify cache error increments while source fallback and API p99 are measured separately.
10. Simulate Caffeine expiry: verify L1 misses rise while Redis L2 hits.
11. Run a Redis warm-up job: verify origin `reason="warmup"` increments without counting as user misses.
12. Enable histograms by cache region and measure the real series multiplier.
13. Test scaling 10 → 40 pods in a controlled environment and check against budget.
14. Write PromQL for per-tier hit rates and source load p99.
15. Capture a sample trace for `P42` proving the cache key stays out of metric labels.
16. Produce a bounded top-K synthetic key report without exporting per-key counters.
17. Build a dashboard with alerts for source QPS, Redis errors, and cardinality.
18. Write a runbook to disable an offending instrumentation tag without restarting all pods at once.

### 28.5. Acceptance Criteria

| Criterion | Expected result |
| --- | --- |
| Cache key correctness | Carries exact tenant/resource/query context |
| Metric identity | No dynamic `cache_key`/`user_id`/`tenant_id` |
| Fixed regions | Series do not grow across 1,000 users/keys |
| L1 vs. L2 | Hits/misses separated by tier |
| Logical reads | Separate denominator for user requests |
| Source calls | Distinguishes on-demand, refresh, and warmup |
| Timers | p99 aggregatable over bounded labels |
| Caffeine metrics | Valid stats without duplicate auto-binding |
| Redis metrics | Server-wide hits not mistaken for app hits |
| Cardinality | Within budget across cold starts, churn, and rollouts |
| Fault injection | Redis timeout logs error, never fake miss |
| Privacy | No tokens, PII, or raw keys in unauthorized metrics/logs |
| Top-K | Bounded memory/retention without per-key series |
| Kill switch | Clean way to halt bad instrumentation |
| Dashboards | Includes SLOs and data-correctness indicators |

### 28.6. Report Template

```text
Service: DATA_CACHING / product service
Metrics backend: ...
Scrape interval: ... seconds
Replicas min/max: ... / ...

Metric family budget:
  cache.lookup: ... series
  cache.load.duration: ... series
  cache.source.calls: ... series
  cache.entries: ... series
  total expected peak: ...

Observed with 1.000 different keys:
  before meters: ...
  after meters: ...
  unexpected labels: ...

Observed 10 -> 40 replicas:
  series count: ...
  ingest samples/s: ...
  TSDB head memory / collector memory: ...

Cache behavior:
  L1 hit rate: ...
  Redis conditional hit rate: ...
  effective source avoidance: ...
  origin reads/s: ...
  API p99: ...

Security & correctness:
  stale reject rate: ...
  authorization check on cache hit: ...
  raw key/PII label leak: ...
```

Never fill in production reports with guesses. Measure under real instrumentation and representative workloads. Note that a 1,000-key test is a regression check for bounded metrics, not a full capacity plan for bytes or series at scale.

## 29. Cardinality and Metric Correctness Test Matrix

| Test | Input / operation | Expected outcome |
| --- | --- | --- |
| Repeated same key | 10,000 cache hits on `P42` | Counter rises; series count unchanged |
| Many distinct keys | 10,000 unique product keys | Series count does not scale with keys |
| 1,000 tenants | 1,000 tenant-scoped keys | No `tenantId` in metric labels |
| User-specific cache | Per-user preference keys | Cache region stays fixed |
| Dynamic region attempt | `cacheName=user-123` | Caught by contract/filter/test |
| Search queries | Free-form query text | No raw query text in labels |
| Exception detail | Message embeds key/URL | Mapped to bounded reason enum |
| Redis timeout | Client GET throws | Outcome error, not miss |
| L1 miss / L2 hit | Two lookups, zero source | Tiers separated, no double counting |
| L1 miss / L2 miss | Source single-flight | Origin calls fewer than misses |
| Warm-up | Background source read | Reason `warmup`, not logical user miss |
| Caffeine eviction | `maximumSize` pressure | Eviction counts per provider semantics |
| Redis memory pressure | Server `evicted_keys` rises | Not blamed solely on one app region |
| Invalid serializer | Corrupt payload | Bounded invalid counter, not tagged by offending key |
| TTL churn | Key expiry & refill | Cache stats update, meter count flat |
| `sourceVersion` updates | Resources gain new revisions | Never create labels per `sourceVersion` |
| Cache schema v2/v3 | Mixed rollout | Bounded version label if used |
| User logs | One offending key | Redacted/retained logs, never metric key |
| Rotating Top-K | Hot keys shift every minute | No historical per-key series churn |
| 40-pod autoscale | Service instances scale up | Series stay within replica budget |
| Pod restart | Instance IDs rotate | Historical churn accounted for |
| Histogram buckets | Boundary config changed | Series budget recalculated |
| Key-derived metric name | Dynamic metric names | Caught by tests / static review |
| Per-key gauge | Registered per entry | Rejected by registry cap / test |
| Overbroad filter | Denies all cache metrics | Aggregate metric test fails |
| `MeterFilter` ceiling | 13th region breaches cap | Denied / alerted per contract |
| OTel Views | Drop dynamic attributes | Post-SDK aggregation emits zero per-key points |
| Scrape relabel | Drop family downstream | Verified JVM registry still holds meters |
| Untrusted tag input | Exception/query string | No unbounded label values |
| Sensitive IDs | User ID/token in cache key | Kept out of unauthorized metrics/traces |
| Exporter upgrade | Metric names/buckets shift | Dashboards and PromQL validated |
| Backend outage | Scrape/remote-write fails | Dedicated telemetry-health alert fires |

### 29.1. Cutting Series Count Is Not Enough If You Measure Wrong

You can slash series from 100,000 to 100 by deleting all labels, yet lose visibility into whether Redis or Caffeine failed. Keep the genuinely useful dimensions:

```text
cache region
tier
operation
outcome/error class
dependency
```

**The goal is predictable cardinality, not minimal labels at the expense of insight.**

### 29.2. Telemetry Optimization Must Never Corrupt Business Cache Keys

Keeping labels coarse never means removing tenant/resource scope from cache keys. Dropping tenant from keys saves Redis RAM and metrics while causing **catastrophic cross-tenant leaks**. Keep full domain isolation in cache keys; aggregate only metric dimensions.

### 29.3. Metric Failures Must Not Break Business APIs

If the metrics SDK refuses a meter over budget, `GET /product` must not fail just because instrumentation was denied. Instrumentation must remain a bounded side effect that never alters business outcomes—while emitting **telemetry health signals** whenever measurement data drops.

## 30. Common Mistakes

**Mistake 1: "Putting the cache key in a label helps debug the cache so it's always good."** Every key spawns a new label value and blows series budgets.

**Mistake 2: "Prometheus displays only the top 10 series, so ingestion is only 10."** `topk` runs after all series were created and ingested.

**Mistake 3: "Giving each key its own metric name beats per-key tags."** That is just high-cardinality metrics in another guise.

**Mistake 4: "Hashing the cache key cuts cardinality."** A 1:1 hash produces virtually the same unique label values, only obfuscated.

**Mistake 5: "User IDs are fewer than cache keys, so they're safe."** Hundreds of thousands of user IDs still explode series and expose sensitive identifiers.

**Mistake 6: "`tenant_id` is always bounded."** Tenant counts grow continually; use controlled cohorts/tiers if useful.

**Mistake 7: "`cache_name` is never high-cardinality."** If generated per user, tenant, or query, it becomes unbounded too.

**Mistake 8: "Key TTL is 30 seconds, so per-key metrics expire in 30 seconds."** Cache eviction never removes meters from the registry or historical TSDB series.

**Mistake 9: "Calling `Counter.builder(...).register` per request always reuses one series."** It reuses only when metric name and all labels match; every new key allocates a new meter.

**Mistake 10: "Caffeine `recordStats` returns per-key stats for easy per-key charts."** Provider stats are cache-level aggregates, not per-key metrics.

**Mistake 11: "Caffeine `estimatedSize` is memory bytes."** It estimates entry counts; measure bytes elsewhere.

**Mistake 12: "Redis server hits equal logical app hits."** Redis keyspace counters are server-wide and miss Caffeine L1.

**Mistake 13: "If L1 misses 300 and L2 hits 240, overall hit rate is adding both percentages."** Use logical request denominators and conditional hits.

**Mistake 14: "Redis timeouts should count as misses."** Timeouts are errors that trigger fallbacks, retries, and source overload.

**Mistake 15: "One source load equals one cache miss."** Single-flight, batching, and refreshes decouple source calls from misses.

**Mistake 16: "`exception.getMessage()` makes a great error reason."** Messages embed keys, URLs, and IDs with unbounded values; use an enum.

**Mistake 17: "Raw HTTP URIs make useful labels."** Raw paths contain IDs and query parameters; use route templates or bounded route classes.

**Mistake 18: "Add `trace_id` to metrics for drill-down."** Trace IDs are unique per request and create a series per request; use traces or exemplars where supported.

**Mistake 19: "A `deny` MeterFilter automatically converts per-key tags into an aggregate."** The filter drops the meter completely, leaving empty charts.

**Mistake 20: "Capping `cache_name` at 12 values deletes 12,000 existing meters."** Future registration caps do not purge existing registry meters or historical TSDB series.

**Mistake 21: "Dropping labels via Prometheus scrape relabeling fixes all costs."** The JVM and scrape payload still pay the overhead, and remaining dimensions can collide.

**Mistake 22: "Using `labeldrop` per key at the end of the pipeline is safe."** It can cause series collisions and duplicate samples without cutting upstream cost; fix at the instrumentation source.

**Mistake 23: "Histograms emit one series per label set."** Classic histograms emit buckets, `_sum`, and `_count`; factor in the multiplier.

**Mistake 24: "Average of 20 pods' p99s equals cluster p99."** Percentiles do not aggregate linearly; use aggregatable histograms instead.

**Mistake 25: "Native histograms emit the exact same series count as classic buckets."** Representation and backend support differ; measure directly.

**Mistake 26: "My metrics omit `instance`, so autoscaling won't increase series."** Scrape/infrastructure resource labels still multiply series across pods.

**Mistake 27: "Restarting pods wipes historical series immediately."** Historical series persist through retention, and restarts create pod-ID churn.

**Mistake 28: "Restarting all pods is a good way to fix a metrics explosion."** Unfixed code immediately recreates meters while cold Caffeine caches stampede the source.

**Mistake 29: "One global series cap eliminates the need for owners."** A single runaway service can exhaust the quota and blind every other service.

**Mistake 30: "Zero cache error metrics means the system is healthy."** The metrics pipeline may be dropping data or failing scrapes; monitor telemetry health.

**Mistake 31: "Adding `sourceVersion` to labels is negligible."** Versions increment per entity/write across millions of values.

**Mistake 32: "Putting cache keys into traces/logs is always harmless since it isn't Prometheus."** Raw keys can leak PII/tokens, and logs/traces still have ingestion and storage costs.

**Mistake 33: "Top-K keys in metric labels are bounded at 10."** Rotating top-10 keys over time creates continuous historical churn and leaks metadata.

**Mistake 34: "Using `rank=1,2,3` for Top-K metrics is always clear."** When keys swap ranks every minute, one series represents different keys over time, muddying semantics.

**Mistake 35: "No need to test cardinality since dev only has a few keys."** Production sees high cardinality from users, tenants, queries, and rollouts; test with many unique keys.

**Mistake 36: "One `MeterFilter` guards every backend instrumentation."** OTel SDKs/collectors, auto-instrumentation, external exporters, and resource labels all contribute.

**Mistake 37: "Adding lots of small tags keeps series low."** Multiplying many bounded dimensions still yields huge products.

**Mistake 38: "One chart per tenant makes administration easier."** Unreadable at scale and risks privacy leaks; controlled cohorts/analytics work better.

**Mistake 39: "99% hit rate means cache data is accurate."** Stale ALLOWs, wrong tenants/versions, and schema mismatches are separate correctness dimensions.

**Mistake 40: "Optimize metrics by dropping tenant from the cache key."** Data cache keys must keep full scope; aggregate only metric labels.

## 31. Self-Check Questions

**Q1.** What uniquely identifies a Prometheus time series?

*Suggested answer:* Metric name plus the full set of label names/values; every distinct combination forms a distinct series.

**Q2.** Why does `cache_key` typically have high cardinality?

*Suggested answer:* It embeds IDs, query params, and tenant/user/resource contexts spanning huge, continuously changing combinations.

**Q3.** How do the goals of a cache key and a metric label differ?

*Suggested answer:* Cache keys isolate data accurately; metric labels aggregate across bounded operational dimensions.

**Q4.** With 8 regions, 2 tiers, 3 operations, 3 outcomes, and 10 pods, what is the upper bound on label combinations?

*Suggested answer:* 8×2×3×3×10 = 1,440; an upper bound, not guaranteed active series.

**Q5.** Adding 200,000 unique cache keys to Q4 pushes the upper bound to what?

*Suggested answer:* 288 million potential series, illustrating the danger of per-key labels.

**Q6.** Why doesn't hashing raw keys fix cardinality?

*Suggested answer:* A 1:1 hash still produces nearly as many distinct hashes as input keys; unique label values barely shrink.

**Q7.** Which labels should be excluded from cache metrics?

*Suggested answer:* Raw `cache_key`, `user_id`, `tenant_id`, session/trace/request IDs, query text, resource IDs, and dynamic exception messages.

**Q8.** What is a clean label set for cache lookups?

*Suggested answer:* Fixed `cache_name`, plus bounded `tier`, `operation`, and `outcome` enums.

**Q9.** What happens if `cache_name` concatenates `tenantId`?

*Suggested answer:* `cache_name` itself becomes a high-cardinality label and can spawn thousands of native cache instances.

**Q10.** How do `cache.lookup` outcomes `miss` and `error` differ?

*Suggested answer:* `miss` means the key is absent/ineligible; `error` means network/provider/decoder failure (classify separately).

**Q11.** L1 hit=700/1,000, L1 miss=300, and L2 hit=240/300. What is effective source avoidance?

*Suggested answer:* (700+240)/1,000 = 94%, assuming the 60 L2 misses need the source and no other paths apply.

**Q12.** Why not add 70% L1 hit + 80% L2 hit = 150%?

*Suggested answer:* The two percentages have different denominators: all requests vs. L1 misses.

**Q13.** Why shouldn't Caffeine `estimatedSize` be labeled memory bytes?

*Suggested answer:* It estimates entry count; actual heap depends on object graphs, overhead, and GC.

**Q14.** Does Redis `keyspace_hits` measure Spring Cache's hit rate for `productViews`?

*Suggested answer:* No; it is server-wide across all clients/commands and blind to Caffeine L1.

**Q15.** Why doesn't PromQL `topk(10)` cut TSDB ingestion?

*Suggested answer:* Metrics are instrumented, scraped, and ingested before `topk` selects 10 series for display.

**Q16.** If you need hot keys, what should replace per-key metric labels?

*Suggested answer:* Bounded top-K/heavy-hitter sketches, sampled logs/traces, or ACL/retention-controlled offline analytics.

**Q17.** Why do logs and traces also need redaction and sampling?

*Suggested answer:* Raw IDs/keys can contain PII/secrets, and ingestion/indexing/storage still carry real costs and limits.

**Q18.** Roughly how many series per label set does a 12-bucket classic histogram plus `_sum` and `_count` create?

*Suggested answer:* Around 14 if the exporter emits 12 bucket series plus 2 series, depending on config/version.

**Q19.** Why shouldn't you average per-pod p99 across 12 pods?

*Suggested answer:* Quantiles do not aggregate linearly; aggregate histogram buckets/sums aligned with SLOs.

**Q20.** What does `MeterFilter.deny` help with, and what does it not fix?

*Suggested answer:* It blocks registering meters carrying forbidden tags; it does not build aggregate counters or delete already-registered series.

**Q21.** Is `maximumAllowableTags` enough to fix dynamic cache region creation?

*Suggested answer:* No; it can reject new metrics, yet leaves dynamic memory/cache instances growing, drops metrics, and retains historical churn.

**Q22.** Why doesn't dropping metrics via Prometheus scrape relabeling eliminate all cost?

*Suggested answer:* The JVM registry and scrape payloads are still constructed; it trims only downstream costs.

**Q23.** A service with 10,000 series scraped every 15s emits roughly how many samples/s if all series export steadily?

*Suggested answer:* About 667 samples/s; real rates depend on sparsity and exporter/backend specifics.

**Q24.** Why budget against peak replica count?

*Suggested answer:* Instance/pod/resource labels multiply series during autoscaling and overlapping rollouts.

**Q25.** Which metrics verify whether a cache outage actually impacts users?

*Suggested answer:* API p95/p99/errors, Redis timeouts, origin QPS/pool wait, per-tier misses, and source-load latency.

**Q26.** If cache hit rate is high yet stale rejections climb, what should you conclude?

*Suggested answer:* Hits may fail freshness contracts; hit rate alone never proves correctness.

**Q27.** When series counts jump after a rollout, which three places should you inspect?

*Suggested answer:* Code/SDK instrumentation, exporter/collector transforms, and Prometheus scrape/remote-write backend plus pod/resource labels.

**Q28.** Why must a 1,000-key unit test assert registry meter count does not grow?

*Suggested answer:* To catch per-key meter allocation patterns in CI before millions of keys reach production.

**Q29.** When high-cardinality labels containing user IDs have already been ingested, what matters besides performance?

*Suggested answer:* Access controls, retention, and security/privacy incident handling, since metrics may hold sensitive metadata.

**Q30.** What is the ultimate goal of cache observability in `DATA_CACHING`?

*Suggested answer:* Measuring latency, load, hits/misses, evictions, freshness, and correctness with predictable cardinality/ingestion/memory without turning telemetry into a new outage vector.*

## Key Takeaways

**A time series is identified by its metric name and complete label-value set.** Attaching raw `cache_key`, `tenant_id`, `user_id`, query text, trace IDs, or exception messages multiplies series by the **product** of all dimensions and causes continuous churn. **Cache keys must remain exact, while metric labels must remain bounded**; never sacrifice tenant isolation or correctness just to trim metric labels.

**Use metrics for trends, not to store every key as a time series.** Instrument by **fixed cache region, tier, operation, outcome, and dependency**. Measure logical requests and source loads separately from Caffeine/Redis provider counters; use histograms selectively with bucket budgets; and rely on **sampled logs/traces/exemplars and bounded top-K** when hunting specific keys. Hashing keys, applying `topk` in PromQL, or encoding keys in metric names **does not cut ingested series** if the source keeps emitting per-key meters.

In **DATA_CACHING**, establish **cardinality budgets and label contracts** from design time. With Micrometer/OTel, pre-register meters using enums, configure defensive filters/views, test 1,000 keys without growing registry size, and inspect real exporter/scrape outputs. Watch **hits/misses, origin QPS, p95/p99, evictions, stale rejections, active series, and samples/s** together. When telemetry overloads, fix the label source and roll out safely—never restart every JVM simultaneously to freeze Caffeine or run `FLUSHALL` on Redis. Observability is valuable only when it **diagnoses caching without becoming an outage or data-leak vector itself**.
