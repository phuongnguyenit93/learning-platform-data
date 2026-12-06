# Sizing Origin Capacity for Cold Caches or Total Cache Loss

## 1. The Problem: Caching Speeds Up Systems While Masking Origin Load

In a cached system, most requests may return results from in-JVM Caffeine or shared Redis. Consequently, downstream databases and APIs handle only a tiny slice of traffic. **Yet the data source's load capacity does not magically grow when cache hit rates rise.**

When deploying a new application cluster, switching namespaces, losing Redis, flushing an entire cache region, or hitting synchronized TTL expirations, traffic previously absorbed by caches suddenly surges onto the source. A database that handles 200 queries/sec at target latency cannot suddenly absorb 5,000 queries/sec just because caches handled earlier traffic.

**Cold-cache origin capacity planning** means estimating, testing, and bounding database/API load when miss rates spike or caches go offline. The goal is not necessarily provisioning a database big enough to absorb **100% of traffic** under every failure. A sound design blends reserve capacity with admission control, single-flight, graceful degradation, batched warm-ups, and recovery throttling.

This lesson belongs to the **Performance and Cost** chapter of the **DATA_CACHING** module: designing caches to cut latency and origin load while controlling correctness, freshness, and capacity. We will use numerical models, Caffeine L1/Redis L2 scenarios, Spring Cache configurations, source limits, and fault tests to define a realistic **capacity budget**.

After this lesson, you should be able to:

1. Translate **requests/sec → cache misses → real load tasks → origin queries/sec**.
2. Distinguish **cold caches**, **wiped caches**, **unreachable caches**, and **single-tier failures**.
3. Approximate concurrency from throughput and service time, and explain why real saturation points must be measured.
4. Budget for live traffic, warm-ups, refreshes, retries, multiple replicas, and unrelated workloads sharing the source.
5. Design fallback strategies when cold-cache demand exceeds safe DB/API capacity.
6. Evaluate effectiveness across SLOs, per-tier hit/miss rates, origin load, cost, recovery time, and reproducible tests.

## 2. "Cold Cache" Has Multiple Forms and Costs

Suppose an API queries through in-app Caffeine L1, distributed Redis L2, and a database:

```mermaid
flowchart LR
    U["Request"] --> LB["Load balancer"]
    LB --> A["App A"]
    LB --> B["App B"]
    A --> L1A["Caffeine L1 A"]
    B --> L1B["Caffeine L1 B"]
    L1A --> R["Redis L2"]
    L1B --> R
    R --> DB["Database / data source"]
    W["Warm-up / refresh"] -. "Also consumes origin budget" .-> DB
```

Scenarios:

| Event | L1 State | L2 State | What Might the Origin Face? |
| --- | --- | --- | --- |
| One new pod boots | That pod's L1 is empty | Redis stays warm | Most L1 misses are absorbed by L2 |
| Scaling out dozens of pods | Many fresh L1s are empty | Redis is warm | Redis takes heavy read bursts; DB lightly impacted if L2 hits well |
| Redis wiped completely | Old pods' L1 may stay warm | L2 is empty | DB must serve misses from both tiers |
| Redis unreachable without data loss | L1 may still hold partial entries | L2 unreadable | DB/fallback demand spikes even though Redis keys still exist |
| Simultaneous app and Redis cold start | All L1s empty | L2 empty | Near-total cold-cache scenario |
| Namespace/schema version bump | Old L1 entries invalid | New keys unpopulated | New logic can trigger system-wide misses |
| Synchronized TTL expiration | Subset expired | Subset expired | Time-windowed origin load spike |
| Single cache region cleared | Other regions intact | One namespace wiped | Targeted load spike on affected data |

**Losing cache data** and **losing cache connectivity** must be distinguished. When Redis is only temporarily unreachable, data may survive and recovery can be fast. If Redis lost its keyspace, recovery requires reloading from the source. Similarly, clearing one pod's L1 differs sharply from wiping all L1s and L2.

Thus, a single "95% overall hit rate" is insufficient for capacity planning. You need hit rates **per tier and per scenario**.

## 3. From Requests to Origin Load: Core Formulas

First, measure or estimate:

- `Q`: incoming request rate per second at **design peak**, not daily averages.
- `p`: fraction of requests whose source path passes through the evaluated cache. Some endpoints never cache or bypass cache for correctness.
- `h1`: L1 hit rate across requests eligible to check L1.
- `h2`: **conditional** L2 hit rate **over requests that missed L1 and actually queried L2**.
- `c`: ratio of **distinct load tasks** remaining after single-flight, over requests missing both L1 and L2. For instance, `c=0.5` means two misses share one loader on average, under defined scope and measurement.
- `f`: average origin operations per loader (SQL queries, downstream calls, shard queries); this is **fan-out**.
- `Q_other`: origin load from non-cached paths sharing the source, including reports, batches, transactions, refreshes, and other services.

In a simple model where all lookups follow L1 → L2 → origin:

```text
Q_miss_L1    = Q × p × (1 - h1)
Q_miss_L2    = Q_miss_L1 × (1 - h2)
Q_loader     ≈ Q_miss_L2 × c
Q_origin_ops ≈ Q_loader × f + Q_other
```

**Apply formulas only when denominators align.** `h2` is hit rate among requests **reaching L2**, not over all requests. When not all L1 misses hit L2 (due to bypass/error policies), model each branch separately.

### 3.1. Numerical Example: Healthy Cache vs. Total Cache Loss

Assumptions:

```text
Relevant peak traffic:           Q = 2,400 requests/s
Cache-eligible share:            p = 100%
Healthy L1 hit rate:             h1 = 75%
L2 conditional hit rate:         h2 = 80%
Normal loader coalescing:        c = 1 (before single-flight credit)
Avg SQL queries per loader:      f = 2.5
Other origin load:               Q_other = 0 (for illustration)

When cache is healthy:
  L1 misses  = 2,400 × 0.25 = 600/s
  L2 misses  = 600 × 0.20   = 120/s
  DB queries = 120 × 2.5    = 300/s

When both L1 and L2 are empty, before refilling:
  L1 misses  ≈ 2,400/s
  L2 misses  ≈ 2,400/s
  DB queries ≈ 2,400 × 2.5 = 6,000/s

DB load amplification factor ≈ 6,000 / 300 = 20x
```

All rates, fan-out, and traffic here are **hypothetical illustrative numbers for calculation practice**, not measurements of a real system. The `h1=h2=0` state approximates only the **initial moment** of total loss; as caches refill, hit rates climb depending on key distribution, concurrency, and load latency.

**Warning:** if many requests miss one hot key together, single-flight can push `c` below 1. Yet if 10 pods only have **local** single-flight, that hot key can still be loaded 10 times across the cluster. Never apply single-JVM coalescing factors cluster-wide.

### 3.2. Another Consideration: Non-Cacheable Traffic

If `p=0.8`, the remaining 20% of requests may hit the DB directly. That load **never disappears** during warm-up or when extrapolating from the 80% cached traffic. Separate explicitly:

```text
Q_total_origin =
    Q_cacheable_origin
    + Q_noncacheable_origin
    + Q_background
    + Q_other_services
```

Totals are accurate only after eliminating **double counting**. One API call can trigger both a non-cacheable op and a cached lookup; practical models track **origin operations per resource type** rather than forcing everything into one request ratio.

## 4. Measure Fan-Out by Read Path and Resource Type

One cache miss does not automatically equal **one** SQL query.

For example, loading product details may run:

```text
loader productDetails:
  1 query reading product
  1 query reading inventory
  1 query reading active promotion
  1 HTTP call to pricing service
```

Tracking only "120 cache misses/s" ignores **360 SQL queries/s and 120 HTTP calls/s** under these assumptions.

| Miss Path | SQL Queries / Load | API Calls / Load | Cost Profile |
| --- | ---: | ---: | --- |
| `productDetails` | 3 | 1 | DB + network, may hold multiple connections |
| `userPreferences` | 1 | 0 | Tiny query, index-dependent |
| `searchResults` | 1 | 0 | Can be CPU/IO-heavy depending on filters |
| `recommendations` | 2 | 2 | Multi-service fan-out; high latency |

**Never pool all queries into one budget as if every query cost the same.** Heavy scans and tiny primary-key lookups consume vastly different CPU/IO; downstream APIs have separate quotas and p99s. Build a **per-source load matrix**:

```text
originDemand[source_j] =
    sum_over_load_types(
        cacheLoads[type] × opsPerLoad[type, source_j]
    )
    + nonCacheTraffic[source_j]
```

This reveals whether the database saturates before Redis, or the pricing API bottlenecks before the database, even when one miss calls both.

## 5. Define "Safe Origin Capacity" Through Measurement

**Safe origin capacity** is not the highest queries/sec ever glimpsed on a dashboard. Measure it where the source still satisfies:

1. **p95/p99 latency** SLOs across both read and transactional paths.
2. Acceptable **error, timeout, deadlock, and retry rates**.
3. **CPU, IOPS, bandwidth, queues, lock waits, and connection pools** free from sustained saturation.
4. **Reserved headroom** for transactional writes, critical batches, and short bursts.
5. **Downstream limits:** API rate limits/quotas, worker counts, connection limits per dependency.

A practical rule:

```text
Q_safe = Q_sustainable_at_SLO × utilization_budget
```

Here `Q_sustainable_at_SLO` is empirically tested throughput **the origin sustains within latency/error targets**, and `utilization_budget` is the chosen risk-headroom fraction.

For example, if load testing shows the DB handles **1,000 queries/s** within target p99 and errors, operations may pick **70%** to preserve headroom:

```text
Q_safe = 1,000 × 0.70 = 700 queries/s
```

**70% is not a mandatory constant.** Bursty workloads, long transactions, shared multi-app databases, or strict SLAs may require larger reserves. Set targets from measured load and real hourly/daily variance.

### 5.1. Comparing Cold-Cache Demand Against Safe Origin Capacity

Returning to our example:

```text
Q_origin_cold  = 6,000 queries/s
Q_safe         =   700 queries/s

Demand / Safe  = 6,000 / 700 ≈ 8.57x
Gap            = 6,000 - 700 = 5,300 queries/s
```

Thus, you **cannot** simultaneously:

- Send every cold-cache request straight to the DB;
- Keep total queries/s at or below 700;
- And serve every request successfully within the same time window,

unless you cut origin call counts (coalescing, batching, hits from another cache), expand origin capacity, or adjust serving semantics (bounded queueing, allowed stale responses, controlled rejections/degradation).

**Queues only shift load in time; they never create capacity.** If demand holds steady at 6,000 queries/s against 700 queries/s capacity, queues grow without bound unless admission drops or cuts demand.

## 6. From QPS to Concurrency and Connection Limits

QPS is **operations per second**, while concurrency is **operations running simultaneously**. By Little's Law in a steady system with matching scope and window:

```text
L ≈ λ × W

L = average tasks inside the system
λ = steady-state completion rate per second
W = average residence time per task (seconds)
```

Suppose the DB receives 700 queries/s averaging 80 ms **including all time within the measured boundary**:

```text
Average concurrency ≈ 700 × 0.080 = 56 queries in the system
```

If latency jumps to 300 ms during overload:

```text
Average concurrency ≈ 700 × 0.300 = 210
```

This is an **average estimate**, not a value to blindly plug into `maximumPoolSize=56`. Required connections also depend on connection hold duration, transactions, query multiplexing, pool waits, p99 variance, and other workloads.

### 6.1. Connections Are Just One of Several Bottlenecks

| Resource | Signs of Saturation | Candidate Actions |
| --- | --- | --- |
| Connection pool | Active near max, wait queues, acquire timeouts | Limit loaders, check long transactions; don't just raise max pool |
| DB CPU | High CPU, rising p99 despite free connections | Tune queries/indexes, lower QPS and per-query cost |
| Disk IOPS / buffers | Rising read IO and storage latency | Optimize working set, indexes, and query shapes |
| Lock contention | Rising lock waits/deadlocks | Shrink conflicting transactions; never let caching excuse extra writers |
| Downstream API | 429/503s, connection limits, rate caps | Caller-side rate limiting and backoff |
| Network | High egress/throughput, retransmissions, TLS overhead | Trim payloads, batch, cache at the right tier |

If each pod opens 40 DB connections across 30 pods, that single app can open **up to 1,200 connections**. The origin can collapse even when each pod's pool looked "modest." Always size against **total pod count and all services sharing the source**.

### 6.2. p95 and p99 Matter More Than Averages

Two workloads with identical 80 ms averages behave differently; one with a fraction of 2-second queries ties up slots far longer and triggers cascading timeouts. Never treat `QPS × p99 latency` as an exact formula for **average** concurrency; use p99 to test bounds and tail load, while Little's Law uses the **corresponding mean time**.

**Never blindly raise timeouts to mask queueing.** Longer timeouts hold more connections and waiters, delaying recovery.

## 7. Why You Cannot Blindly "Scale the DB for 100% Cold Misses"

Some mission-critical systems require full standby headroom to stay 100% functional if caches fail; that carries high cost and demands verifying every downstream link. In most systems, a more economical choice is **staged recovery plus source load limiting**.

Ask before buying extra hardware:

- Is total cache loss frequent or rare?
- Which data regions **must** remain served when caches fail?
- Can an independent L1, replica, or **business-acceptable stale data** carry some load?
- Which requests can receive 503 with retry-after, brief queueing, or degraded responses?
- Can preloading hot keys recover most hit rate with tiny origin load?
- Can source fan-out shrink via batching, SQL tuning, or materialized views?
- Can standby caches, snapshots, or Redis persistence speed up recovery?

**Cacheable read paths and transaction-critical paths should not share an unprioritized budget.** The same database may serve browseable product pages (which can degrade briefly) alongside checkout payments (which must preserve capacity).

## 8. Design an Origin Load Budget Before Losing the Cache

Split budgets by **work type** and **priority**, not one flat number.

Suppose safe origin capacity is `Q_safe=700` queries/s:

| Category | Illustrative Budget | Goal |
| --- | ---: | --- |
| Transactions and uncacheable queries | 250 queries/s | Protect critical business flows |
| Cache misses from live traffic | 300 queries/s | Serve partial traffic while cache is cold |
| Background warm-up/refresh | 100 queries/s | Restore hit rates smoothly |
| Burst/transition reserve | 50 queries/s | Absorb brief fluctuations |
| **Total** | **700 queries/s** | Stay within budget under assumptions |

This is an **illustrative allocation**, not a default ratio. If peak transactions exceed 250, shrink warm-up budgets. When the origin slows down, shed **warm-up** and non-essential paths first rather than letting transactions time out.

### 8.1. Budget by Query Cost, Not Just Request Count

If `productDetails` costs 2.5 SQL queries/loader on average, a 300 SQL query/s budget buys only:

```text
300 / 2.5 = 120 product loaders/sec
```

If another loader runs 10 queries, it cannot share the same "1 cost slot" as a single-query loader. Use **weighted rate limiters**, per-source quotas, or separate adapter pools. Where query costs vary widely, empirical load tests matter far more than idealized ratios.

### 8.2. Concurrency Limits, Rate Limits, and Admission

```mermaid
flowchart TD
    A["Cache miss or warm-up"] --> B{"In-flight exists for same key?"}
    B -->|Yes| W["Join flight; wait under own deadline"]
    B -->|No| C["Create new per-key owner"]
    C --> D{"Within QPS and concurrency quota?"}
    D -->|Yes| E["Run loader with real timeout"]
    D -->|No| F["Bounded queue / valid stale / reject"]
    E --> G{"Result version still valid?"}
    G -->|Yes| H["Publish cache and complete flight"]
    G -->|No| I["Discard stale result, bounded retry"]
    H --> J["Release resources; clean up in-flight"]
    I --> J
    F --> J
```

**Single-flight** merges **same-key** requests; **concurrency limits** cap simultaneous loaders; **rate limits** cap origin call rates; **bounded queues/deadlines** prevent infinite waits. No single mechanism replaces the others.

If a request rejected by the limiter turns around and **bypasses the cache straight to the database** on a fallback branch, protection collapses. Every load path hitting that critical source must respect the shared budget.

## 9. Total Cache Loss: Not Every Miss Can Be Saved

Comparing `6,000 queries/s` cold-cache demand against `700 queries/s` safe capacity:

```text
Total source capacity suffices for roughly:
  700 / 2.5 = 280 loaders/sec

If reserving 250 queries/s for transactions and 100 for warm-up,
300 queries/s for live cache misses yields only:
  300 / 2.5 = 120 loaders/sec
```

To serve 2,400 requests/sec on a cold cache, **one loader must serve many requests**, or some requests must shed/degrade, or another cache/source must help. In the opening seconds, if requests hit **2,400 distinct keys**, single-flight helps little—overload paths must be designed beforehand.

### Over-Budget Decision Matrix

| Decision | When Applicable? | Risks / Conditions |
| --- | --- | --- |
| Serve stale within hard limit | Catalogs, public content where allowed | Never for permissions/pricing requiring live freshness |
| Per-key single-flight | Many requests hitting the same hot key | Merges only within registry scope; requires deadlines |
| Bounded queue | Brief origin overload spikes | Queues longer than request deadlines waste work |
| Return 429/503 with proper Retry-After | Out of slots or source failing | Clients need backoff/jitter; beware retry herds |
| Graceful degradation | Non-essential page sections | Fallbacks must honor business contracts |
| Batch/multi-get | Multiple items load efficiently together | Batched queries are not always cheaper; measure first |
| Throttled warm-up | Hot keys are predictable | Must not starve live traffic slots |
| Expand origin capacity | Mandatory demand exceeds capacity | Costly, slow to provision, still needs overload guards |

**Never cache timeouts as "nonexistent".** A DB overload error is not proof a product or user does not exist. Negative caching applies only when the source confirms absence per data policy.

## 10. Recover Hit Rate via Hot Keys Instead of Loading the Entire Database

After total cache loss, vast numbers of items may **never be read again**. Loading everything wastes time and can evict hot keys if eviction/`maximumSize` caps are tight.

A sound strategy:

1. Select a **critical hot set** from recent telemetry or known business demand.
2. Cap key counts and byte sizes, avoiding loading wrong tenant or permission scopes.
3. Preload a tiny core before accepting traffic (if readiness demands it), shifting the rest to background tasks.
4. Isolate warm-up under its own quota so it never starves live requests.
5. Track when target hit rates and p95/p99 recover, not just warmed key counts.

### 10.1. Calculating Minimum Time to Warm a Key Set

Suppose:

```text
Hot set to preload:                100,000 keys
Warm-up budget:                    250 loaders/s
One loader per key:                assumed, no duplicates

Ideal time to load all:
  100,000 / 250 = 400 seconds ≈ 6 minutes 40 seconds
```

Reality takes longer due to latency, queues, retries, fan-out, key skew, and live traffic. **250 loaders/s does not equal 250 SQL queries/s** if each loader fires multiple queries. Convert into query/s if the source budget is measured in queries/s.

And you may **not need all 100,000 keys**: if the top 5,000 keys serve 80% of reads, warm those first to blunt the miss spike early. This is a popularity distribution property, not a rigid item-count formula.

### 10.2. Use Readiness to Avoid Flooding Traffic Too Soon

During cluster rollouts:

```mermaid
flowchart TD
    A["New pod boots"] --> B["Check health and required sources"]
    B --> C["Warm critical set under deadline/quota"]
    C --> D{"Readiness threshold met?"}
    D -->|Yes| E["Accept traffic with ramp-up"]
    D -->|No| F["Stay unready or degraded per policy"]
    E --> G["Continue background warm-up within quota"]
    F --> G
    G --> H["Watch hit rate, DB QPS, p99, and memory"]
```

Never tie **liveness** probes to warming every key, which triggers crash-restart loops if the source hiccups. **Readiness** can wait for essential sets, yet needs a timeout and clear degradation fallback. Roll traffic onto pods **in waves** to prevent synchronized spikes.

## 11. Caffeine L1, Redis L2: Compute Load Per Tier

Consider two tiers:

```text
App A Caffeine L1 --+
                    +-- Redis L2 -- Database
App B Caffeine L1 --+
```

**If only App A's L1 is cold**:

- App A sends elevated lookup traffic to Redis.
- If Redis L2 has a high hit rate, the DB sees little extra load.
- Redis still handles network, serialization, and command throughput; **L2 can bottleneck** before the DB.

**If Redis L2 loses data while App A/B L1s remain warm**:

- L1 hits stay fast.
- L1 misses fall through to the DB; do not flush L1 indiscriminately without a correctness reason.
- However, if L1 missed invalidations, keeping it to spare load is not automatically safe for freshness.

**If Redis L2 suffers connectivity errors**:

- Some requests still serve from L1; others take fallback paths.
- Never conflate Redis errors with normal cache misses across endpoints.
- Never allow unbounded DB fallback just because Redis failed; enforce source quotas and stale/fail-closed rules.

### Can Redis Survive a Cold Start?

When many pods boot with empty Caffeine caches, Redis absorbs heavy `GET/MGET` bursts. Size Redis for:

- Ops/sec and request/response byte sizes;
- Network bandwidth and CPU for serialization, TLS, and scripting;
- Hot-key concentration, pipelining, and shard/slot balance;
- Memory, eviction, expiration, and replication overhead;
- p95/p99 latency, client timeouts, and connection pools;
- Failover/recovery: can Redis replicas keep up, and do snapshot restores spike I/O?

**Do not size the database alone.** In multi-tier architectures, Redis and the network also require cold-start capacity planning.

## 12. Spring Cache: Annotations Do Not Enforce Origin Budgets

Suppose:

```java
@Cacheable(cacheNames = "productDetails", key = "#sku", sync = true)
public ProductDto getProduct(String sku) {
    return repository.findBySku(sku);
}
```

`@Cacheable(sync = true)` helps coalesce loads for the **same key** where supported by the provider. Yet it **does not**:

- Cap total concurrent loaders across **different keys**;
- Limit QPS to the database/API;
- Coordinate across JVMs if the provider is local-only;
- Bound JDBC/HTTP call completion time;
- Enforce per-tenant quotas or business priorities.

A small example of **protecting the origin directly inside the loader**:

```java
import java.util.concurrent.Semaphore;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class ProductReader {
    private final ProductRepository repository;
    private final Semaphore dbLoadSlots = new Semaphore(30);

    ProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#sku", sync = true)
    public ProductDto getProduct(String sku) {
        if (!dbLoadSlots.tryAcquire()) {
            throw new SourceOverloadedException("No capacity for cache load");
        }
        try {
            return repository.findBySkuWithQueryTimeout(sku);
        } finally {
            dbLoadSlots.release();
        }
    }
}
```

Here `ProductRepository`, `ProductDto`, and `SourceOverloadedException` are application-defined types. Real query timeouts must be configured separately at the source; `Semaphore` does not abort a hung JDBC query.

**Limitations of this pattern:**

1. `30` permits limit tasks **within that bean's JVM only**. Ten pods allow **300 concurrent origin loads**, excluding other services.
2. Under standard Spring proxies, internal `this.getProduct(...)` calls in the same bean bypass the cache interceptor.
3. The `CacheManager`/provider dictates `sync=true` semantics; never assume cluster-wide distributed locking.
4. Origin paths outside this bean **remain uncapped**; enforce quotas at a shared source adapter when needed.
5. `tryAcquire` rejects immediately with zero queueing. Production systems must map rejections to clean responses/fallbacks, emit metrics, and curb retry storms.
6. The code does not prevent invalidation races or stale fills; add versioning/generations where needed.

Even with distributed Redis Spring Cache, `CacheManager` does not automatically schedule misses into a cluster-wide bounded load queue. Verify actual provider behavior and place budgets at the right boundary.

## 13. Manage Retries to Avoid Amplification Multipliers

When the origin slows, callers time out and retry. If each loader retries three times:

```text
Initial demand: 500 loaders/s
Each loader attempts up to 3 origin calls
Worst-case peak load: 500 × 3 = 1,500 origin calls/s
```

This is a **simple assumed upper bound**, not a guarantee of 1,500 calls/s since retries spread over time or abort early. Yet it proves **retry amplification** must sit inside your budget.

Retry design rules:

- Set an **overall request/flight deadline**, never summing unbounded per-layer timeouts.
- Cap retries and apply exponential backoff with jitter to avoid retry herds.
- Retry only eligible transient errors; never retry business rejections or `not found` like network errors.
- Prevent gateways, services, and DB clients from **retrying independently** without tracking cumulative attempts.
- When the origin saturates, throttle/disable warm-up, trip circuit breakers, or fail fast with overload errors instead of retrying endlessly.
- For writes, enforce idempotency so lost replies never duplicate business effects.

**A Redis timeout does not prove the prior command failed to execute**; yet repeated read retries also overload Redis and spread failures.

## 14. Why Queues Cannot Replace Capacity and Admission Control

Example:

```text
Safe origin throughput:     700 queries/s
Cold-cache demand:        6,000 queries/s
Excess spilling to queue: 5,300 queries every second

If sustained for 10 seconds with no load shedding:
  backlog grows by roughly 53,000 queries (simple model)
```

In practice, saturated sources slow down further and drop throughput, making backlogs worse. Raising timeouts from 1s to 10s simply accumulates more waiting threads and connections without raising origin QPS.

Minimum requirements for bounded queues:

1. **Size cap:** reject new work immediately when full.
2. **Wait deadline:** tasks expiring before execution must be dropped or fail cleanly.
3. **Real in-flight loader cap:** never release a source permit just because a caller timed out if the underlying origin I/O is still running.
4. **Intentional prioritization:** live traffic and critical transactions must not be starved by warm-up jobs.
5. **Safe cleanup:** stale flight callbacks must never delete newer flights and trigger duplicate loads.

Consider a queue holding `100` waiting tasks while the source processes `500` tasks/s: backlog ahead already adds roughly `100/500 = 0.2 seconds` of delay **under steady service rate and no priority preemption**. That is not a p99 forecast; always measure real wait times under load.

## 15. Post-Incident Reloading Must Be Prioritized

A viable recovery workflow follows clear phases:

```mermaid
flowchart TD
    A["Detect L2 data loss / cache outage"] --> B["Protect origin: circuits, quotas, rate/concurrency limits"]
    B --> C["Preserve critical transactions; apply valid fallbacks"]
    C --> D["Restore Redis / namespace / connectivity"]
    D --> E["Warm critical hot set under small budget"]
    E --> F["Ramp traffic, watch p95/p99 and miss rate"]
    F --> G{"Origin has headroom and SLO holds?"}
    G -->|Yes| H["Gradually raise warm-up / traffic"]
    G -->|No| I["Throttle back, hold degraded state, locate bottleneck"]
    I --> F
    H --> J["Recovery targets met; clear backlogs/metadata"]
```

### 15.1. You Do Not Always Need to Cut Traffic to Warm Up

If L1 remains warm or the DB has ample reserve, open traffic under quotas immediately and warm in the background. If the DB tolerates very few misses, hold readiness or ramp in cohorts so initial waves never crush the source.

### 15.2. Never Reload Stale Values Just to Restore Hit Rate

A loader can read an old source snapshot right before a writer commits and then publish it **after invalidation**. Warm-ups are equally vulnerable:

```text
Preloader reads V41 from origin, pauses before PUT.
Writer commits V42, invalidates cache.
Preloader PUTs V41 late and starts a fresh TTL.
```

Enforce versioning/generation or conditional publishes to **block stale fills**. Origin-protection controls do not replace freshness safeguards; shedding load with wrong data can cost more than a retryable error.

## 16. Weighing Cost vs. Benefit via Total Cost of Ownership

Caches have real costs: Caffeine RAM, Redis memory, cluster nodes, replication, network, invalidation, implementation, and operations. Raising cache capacity to boost hits can beat scaling the DB, yet can also fail to pay off when data is rarely reused or payloads are huge.

A cost model:

```text
TotalCost =
    CacheMemoryAndComputeCost
  + CacheNetworkAndOperationsCost
  + SourceComputeStorageAndIOCost
  + RecoveryCapacityReserveCost
  + OperationalCost
```

And traffic-based savings:

```text
AvoidedSourceOpsPerSecond =
    sourceOpsWithoutCache - sourceOpsWithCache

SavedSourceCostPerHour ≈
    AvoidedSourceOpsPerSecond × 3,600 × costPerSourceOp
```

This is a **directional model**. Per-op pricing rarely mirrors cloud bills directly (DBs bill by instance, vCPU, IOPS, storage, replicas, egress), and cutting queries does not lower immediate bills if standby DB capacity must stay provisioned for failures.

### 16.1. Reserve Capacity Cost vs. Degraded Mode

Suppose serving 100% of requests during cache loss requires provisioning a DB several times larger than normal. Options:

- **Large reserve:** higher ongoing spend, full functionality during cache loss.
- **Moderate reserve + degraded mode:** lower spend, partial endpoints return errors/fallbacks during outages.
- **Standby cache / fast recovery:** added cache/replica/ops spend in exchange for brief cold-cache windows.

Select based on **SLOs/SLAs, business impact, and incident frequency**, not merely comparing RAM price to DB price.

### 16.2. Include One-Time Warm-Up Costs Too

If every deploy boots 20 pods and each preloads 5,000 keys from the DB, you generate **100,000 loads** in one burst. When Redis L2 is already warm, most of those DB hits are wasted. Warming L1 from Redis or coordinating one shared L2 job cuts origin load while shifting traffic to Redis—measure both.

## 17. Pre-Deployment Capacity Worksheet

Build a scenario-based worksheet rather than a single "95% cache hit" line.

| Measurement / Assumption | Normal | L1 Cold Only | L2 Data Loss | Both L1/L2 Cold |
| --- | --- | --- | --- | --- |
| Peak incoming requests/s | Measure | Measure | Measure | Measure |
| L1 hit rate | Measure | Near 0 on new pods | May stay warm | Near 0 |
| L2 conditional hit rate | Measure | Likely high | Near 0 initially | Near 0 initially |
| Distinct loaders/s | Measure post-coalescing | Forecast | Forecast | Forecast |
| DB queries / loader | Measure by key type | Same or shifts | Same or shifts | Same or shifts |
| DB queries/s from cache misses | Compute | Compute | Compute | Compute |
| DB queries/s from transactions/other | Measure separately | Measure separately | Measure separately | Measure separately |
| Redis ops/s and bandwidth | Measure | May spike | Shifts with recovery | Spikes during reload |
| Retry amplification | Measure | Forecast | Forecast | Forecast |
| DB safe capacity at SLO | Measure via load test | Same baseline cap | Same baseline cap | Same baseline cap |
| Over-budget gap | Yes/No | Yes/No | Yes/No | Yes/No |
| Stale/fallback/reject per policy | Track | Forecast | Forecast | Forecast |
| Time to hit-rate convergence | N/A | Measure | Measure | Measure |

**Columns are planning templates**, not pre-filled benchmarks. Populate them from traffic replay, load tests, and production-like environments. Under heavy Zipf/hot-key skew, **key skew and replica counts** strongly affect actual loader counts; never rely solely on mean hit rates.

### Every Scenario Needs an Explicit Policy Decision

Example:

```text
Scenario: Total L2 Redis cold loss, 12 active pods
DB safe query budget:          700/s
Reserved for transactions:     250/s
Live cache-miss budget:        300/s
Warm-up budget:                100/s
Remaining headroom:             50/s

If miss demand exceeds live budget:
  serve stale only if business contract permits,
  otherwise rate-limit/bounded-queue/reject or degrade gracefully.

Raise warm-up only while DB latency, errors, and connections
stay below scenario thresholds.
```

This is an **illustrative** policy; enforcing real SQL-query/s quotas may require query-level adapters or cost-unit conversion rather than placing a semaphore on HTTP requests and assuming the DB is protected.

## 18. Testing Cache Loss Without Breaking Production

Never run `FLUSHALL` on a shared Redis to "test cold cache" if doing so wipes sessions, other services' caches, or unrelated data. Use a **test namespace**, an isolated environment, or a deliberately scoped cache region.

### 18.1. Test Scenarios

| Test | Setup | What to Verify |
| --- | --- | --- |
| Warm cache | L1/L2 hold hot-key set | Baseline hit rate, DB QPS, API p95/p99 |
| L1 cold | Restart pod subset or test cache region | Redis absorbs extra load; DB stays stable |
| L2 cold | Switch to a fresh L2 namespace in test | DB QPS, coalescing, warm speed; does origin breach thresholds? |
| Both tiers cold | Clear test L1/L2 intentionally | Peak origin QPS, latency, overload policy |
| Redis outage | Block Redis access in test environment | Separates cache misses from errors; DB fallback quota holds |
| Synchronized TTL expiry | Expire test key set simultaneously | Single-flight, jitter, stampede protection |
| Multi-pod scale-out | Scale-out / replay load | Aggregate loaders/connections stay within quota |
| Slow or 503 origin | Inject DB/API test-double latency/errors | Retries, circuit breakers, bounded queues, deadlines |
| Redis recovery | Re-enable test connection/namespace | Warm-up triggers no second spike; versions converge |

### 18.2. Test Loads Must Mirror Real Traffic

Testing 100,000 uniformly distributed keys makes single-flight look useless, whereas real traffic often has 20 hot keys driving half of all reads. Conversely, testing a single hot key overstates single-flight benefits when production accesses diverse keys.

Measure and replay:

- Peak requests/s in second and minute windows, not hourly means.
- Key popularity skew, per-tenant/endpoint shares, and unique key counts.
- Read/write mix, fan-out, and query cost.
- Origin p50/p95/p99 latency and error rates.
- Pod count, per-pod traffic split, and region count.
- Concurrent batch/report/transactional workloads sharing the database.

### 18.3. Success Criteria

```text
In chosen cold-cache and outage scenarios:
  - Total origin QPS/IO stays within SLO-safe budget;
  - Active connections and queues remain bounded;
  - API p95/p99 and error rates meet degraded-policy bounds;
  - Warm-up never starves critical transactions;
  - No stale fills publish after version/generation advances;
  - Measured recovery time to target hit rate/SLO;
  - No collateral wipe of data outside the test namespace.
```

**Never call a test passed merely because no server crashed.** If the origin stays alive while p99 explodes tenfold and every transaction times out, the system failed its serving contract.

## 19. Dashboards and Alerts to Have

| Suggested Metric | Signal Observed |
| --- | --- |
| `api_request_rate` by endpoint | Peak traffic entering the system |
| `cache_l1_hit_rate`, `cache_l2_hit_rate` | Which tier is cold/missing and shifts during faults |
| `cache_origin_loads_total` / `inflight` | Real active loaders, not just raw misses |
| `cache_singleflight_join_total` | Work saved by coalescing |
| `cache_origin_admission_rejected_total` | Loaders rejected for exceeding budget |
| `source_query_rate` by query type | Actual operations hitting DB/APIs |
| `db_active_connections` / `pool_wait_ms` | Connection pool saturation |
| `db_cpu`, `db_iops`, `db_lock_wait_ms` | CPU/disk/lock bottlenecks |
| `origin_latency_p95_p99` and `errors_total` | Whether origin sustains SLO under load |
| `retry_attempts_total` | Retry amplification |
| `warmup_loaded_total` / `warmup_queue_depth` | Recovery progress |
| `cache_stale_fallback_total` / `stale_age_ms` | Whether returned staleness honors contracts |
| `redis_memory_bytes` / `evictions` / `ops_per_second` | Whether Redis handles L1/L2 warming load |
| `time_to_recover_hit_rate_seconds` | Time needed to restore target hit rate |
| `business_transaction_error_rate` | Whether cold caches broke critical paths |

These are **suggested metric names**, not default metrics across Redis, Caffeine, or Spring Cache. Never attach individual cache keys or user IDs as labels to avoid cardinality explosions. During outage postmortems, annotate graphs with **cache loss timestamp, namespace swap, warm-up start, readiness reached, and hit-rate recovery** aligned with origin metrics.

### Early Warning Signals

- L2 hit rate drops sharply while origin QPS spikes.
- Redis timeouts or unexpected memory evictions climb.
- DB connection waits / p99 climb alongside retry rates.
- Warm-up queue grows continuously even while the job reports "running."
- Stale fallbacks or overload rejections exceed business thresholds.
- Recovery runs longer than committed targets, or pods flap ready/not-ready.

## 20. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Sizing origin capacity from average hit rate | Misses load amplification during cache loss | Model cold-cache scenarios at peak traffic |
| Equating one miss with one SQL query | Underestimates fan-out | Measure query/API calls per loader |
| Counting misses without counting loaders | Hides single-flight benefits or limits | Measure real in-flight and origin ops |
| Inspecting only per-pod limits | Fleet aggregate connections/load overwhelm DB | Multiply by pods/services against total origin quota |
| Treating historical max QPS as safe QPS | Zero headroom, high p99 | Measure sustainable throughput at SLO with reserves |
| Using concurrency limits alone | Fast loaders can still breach rate quotas | Add rate limits where needed |
| Using single-flight alone | Distinct keys still flood the origin | Bound loaders, queues, and admission |
| Unbounded queues and raised timeouts on overload | Massive backlogs and resource leaks | Enforce bounded queues, deadlines, early rejections |
| Unbounded DB bypass on Redis outage | Cache outage becomes DB outage | Protect all fallback paths uniformly |
| Warm-up reloading the entire DB immediately | Wastes DB QPS, RAM, spikes evictions | Prioritize hot set and rate-limit reloads |
| Uncoordinated multi-layer retries | Multiplies load when origin is weakest | Backoff/jitter and end-to-end retry budgets |
| Serving stale data regardless of domain | Returns wrong prices/permissions | Hard stale limits; fail-closed where required |
| Reloading without version fences | Old values overwrite post-invalidation state | Guard publishes with revision/generation |
| Measuring warmed-item count instead of effect | Wastes budget loading unused keys | Measure cold-start hits, p99, saved origin ops |
| Testing by flushing production Redis | Disrupts multiple services | Use isolated test namespaces and environments |

## 21. Self-Check Exercises

**Question 1.** An API receives 2,400 requests/s, all cache-eligible, with 75% L1 hit rate, 80% conditional L2 hit rate **on L1 misses**, and 2.5 SQL queries per loader on average. Prior to coalescing credit, how many queries/s hit the origin when caches are healthy?

**Question 2.** Under the same assumptions, if L1/L2 are completely empty prior to refilling, what is the theoretical queries/s? What is the amplification factor over normal operation?

**Question 3.** Database load testing sustains 1,000 queries/s within target latency/errors. Ops sets a 70% utilization budget. What is `Q_safe`? If cold-cache demand is 6,000 queries/s, can queueing alone solve it?

**Question 4.** The origin serves 700 queries/s with an 80 ms average residence time. By Little's Law, roughly how many average tasks are inside the system? Can you set max DB connections equal to that number without measuring anything else?

**Question 5.** There are 10 pods, each with a 30-permit loader semaphore. Without shared quotas, how many concurrent loaders can the cluster launch? What else must be checked?

**Question 6.** Redis L2 loses connectivity while older pods still have warm Caffeine L1 entries. Must every request query the database? What rules govern using L1?

**Question 7.** Warming 100,000 keys at a max rate of 250 loaders/s: what is the ideal time to load them all? Why might loading all of them be unnecessary?

**Question 8.** One cache miss executes 3 SQL queries and 1 HTTP call. At 200 distinct loaders/s, how much load hits each source under these assumptions?

**Question 9.** A preloader reads `V41`, a writer commits `V42` and invalidates, then the preloader belatedly PUTs `V41`. Can adding origin CPU/RAM or raising TTL fix this correctness bug?

**Question 10.** A Redis outage test shows high L1 hit rate and low DB CPU, yet 20% of transactions time out. Can the test pass merely because the DB didn't crash?

### Suggested Answers

1. `2,400 × (1 − 0.75) × (1 − 0.80) × 2.5 = 300 SQL queries/s`.
2. `2,400 × 2.5 = 6,000 queries/s`; ~**20x** amplification.
3. `Q_safe = 1,000 × 0.70 = 700 queries/s`. Queues do not add capacity; sustained 6,000 arrivals against 700 capacity grows backlogs endlessly unless demand drops.
4. `700 × 0.080 = 56` concurrent tasks on average. Never treat 56 as an absolute connection cap; measure connection hold times, p99, pool waits, and other workloads.
5. Up to ~`10 × 30 = 300` loaders per local config, excluding other services. Size the DB, cluster quotas, rate limits, and unthrottled paths.
6. No. L1 can serve requests whose entries remain valid under TTL, version, tenant/permission, and stale rules; verification-critical paths may fail closed.
7. `100,000 / 250 = 400 seconds` ideally. Warming just the hot subset captures most benefit earlier.
8. `200 × 3 = 600 SQL queries/s` and `200 × 1 = 200 HTTP calls/s`.
9. No. This is a **stale fill**; it needs version/generation fencing or controlled publishes, not extra hardware or longer TTLs.
10. No. Business SLOs and success rates define acceptance; "not crashing" is an inadequate bar.

## 22. Implementation Checklist

- [ ] Built load tables by **peak requests/s**, region, endpoint, and pod count—not averages.
- [ ] Measured **L1**, **conditional L2** hit rates, distinct loaders, and fan-out per origin.
- [ ] Modeled at least **L1 cold, L2 loss, both cold, Redis outage, and synchronized TTL expiry**.
- [ ] Measured **sustainable throughput at target p95/p99/error SLO** for origin DBs/APIs.
- [ ] Reserved headroom for transactions, critical batches, background jobs, and bursts.
- [ ] Bounded **concurrency**, **QPS**, queues, deadlines, and retries across all source load paths.
- [ ] Scoped single-flight per key accurately; never mistook per-JVM for cluster-wide.
- [ ] Defined domain-specific stale fallback vs. fail-closed policies.
- [ ] Implemented quota-bounded hot-set warm-up, readiness gates, and staged traffic ramps.
- [ ] Added version/invalidation guards blocking stale fills during recovery.
- [ ] Monitored DB/Redis/downstream HTTP beyond cache hit rates; set cold-cache alerts.
- [ ] Rehearsed cache loss/outage in safe test namespaces and recorded **recovery time**.
- [ ] Quantified reserve DB, Redis/L1 memory, and operational costs against SLOs.

**Conclusion:** In **DATA_CACHING**, you cannot size origin capacity from warm-cache performance. Compute **how many distinct loaders and per-source operations arrive every second** when L1, L2, or all caches fail. Starting from SLO-tested origin capacity, reserve headroom, partition budgets, cap loads, prioritize hot-set recovery, and enforce fallbacks or rejections when demand exceeds capacity. That balances **performance, cost, and correctness** rather than chasing ideal-case hit rates.
