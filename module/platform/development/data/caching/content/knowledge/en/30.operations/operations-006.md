# Controlled Prewarming Before Increasing Traffic

> **Module:** DATA_CACHING · **Chapter:** Operations
>
> A cache with a 98% hit ratio in steady state can become a liability during new releases, pod scale-outs, region failovers, Redis failovers, or namespace switches. When the cache **lacks frequently accessed keys**, every request turns into a source read and can trigger a *cache stampede*: HikariCP/JDBC pools saturate, database p99 spikes, Redis gets flooded with SETs, CPU/GC climb, and client retries amplify the incident. **Controlled cache warmup / prewarming** is the process of loading **the right useful dataset** within **total load limits** and **verified freshness**, and only then **ramping traffic in steps**. The goal is not a 100% hit rate, but higher availability and lower latency without violating source, memory, or freshness budgets.
>
> This lesson uses Caffeine (JVM-local cache), Redis (distributed cache), Spring Cache, and Java to analyze each scenario. Durations, capacities, and traffic percentages are illustrative numbers only: production must measure capacity, SLOs, tenant scopes, and failure behavior before applying them.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **proactive warmup**, **lazy cache-aside**, **refresh**, **preload**, **restore**, and **traffic ramping**, and state when each fits.
2. Estimate database/Redis load when dozens of pods start with empty Caffeine L1s, when Redis L2 is cold, and when a namespace was just invalidated.
3. Select **hot keys/projections** to warm from measured data instead of scanning the whole dataset, accepting raw user input as keys, or generating unread entries.
4. Establish source budgets for QPS, concurrency, query cost, deadlines, retries, and connection headroom; coordinate foreground traffic with warmup jobs.
5. Design *staged rollout* steps: pod startup → basic readiness → budgeted warmup → small canary → SLO check → stepped traffic ramp.
6. Separate **one-time coordinated** Redis L2 warming from **per-pod** Caffeine L1 warming; prevent every starting pod from scanning the source and multiplying load.
7. Validate tenant, locale, auth visibility, schema version, source revision/epoch, TTL, and provenance of warmed entries.
8. Build a Java warmup runner with a bounded work queue, rate/concurrency limiters, per-key coalescing, bounded retries, cancellation, and outcome metrics.
9. Recognize when **not** to warm: one-off data, sensitive data, excessive variants, weakened sources, stale replicas, or caches lacking memory headroom.
10. Test cold-starts, Redis failovers, HPA scale-outs, rollbacks, namespace switches, deadlines, eviction churn, and stale fills; build runbooks for on-call operators.

**Central question:** If a system launches 40 new pods, Redis just lost 80% of its keyspace, and traffic is expected to jump 10×, what should we load, how fast, under whose authority, and on what signals do we decide **traffic may increase**?

## 2. What Is Cache Prewarming — and What Is It Not?

### 2.1. Distinguishing Strategies

| Strategy | Timing | How it works | Main risk |
| --- | --- | --- | --- |
| **Lazy cache-aside** | First request | MISS → source read → PUT | Cold miss storm when many requests arrive together |
| **Controlled prewarming** | Before/during traffic ramp | Pick hot keys; load within quota; validate; stop at thresholds | Overloads source if overly broad or duplicated |
| **Refresh** | Near an entry's soft TTL | Coordinated reload/refresh | Queues, source p99, and stale completion races |
| **Behavioral prefetch** | Ahead of predicted request | Preload related keys from session/UI | Many unused keys, potential scope exposure |
| **Cache restore/snapshot** | After restart/failover | Reload saved data from a snapshot | Stale data/schema/TTL; security/invalidation impact |
| **Traffic ramp** | After release startup | Shift partial traffic to new pods/regions | Does not warm caches itself; cold cache can overload |

Warmup does not replace expiry/invalidation and does not make the cache authoritative. A warmed entry can be updated by a writer moments later; readers must still obey freshness contracts, and write paths must invalidate/advance epochs.

### 2.2. Readiness Does Not Mean Caches Are Warm Enough

An HTTP readiness probe only confirms the process can serve requests as defined by the app. A pod can have healthy JVM/HTTP while Caffeine is empty and Redis connections are uninitialized. Conversely, blocking readiness until **all keys** are warmed can stall rollouts forever, especially during a failing key or Redis outage. Separate:

- **Process readiness**: essential dependencies and features are ready for controlled traffic.
- **Warmup progress**: the priority key set has been loaded/verified at a defined success rate and budget.
- **Traffic eligibility**: how much traffic to admit given source headroom, p99, errors, and freshness of key workloads.

**Do not turn a synthetic hit ratio from dummy traffic into the sole readiness signal:** before real user traffic arrives, hit ratios lack real samples or look artificially good due to warmup requests.

## 3. Why Can Cold Caches Overload a System?

### 3.1. Illustrative Scenario

Before rollout, an API serves 8,000 requests/s. L1 + L2 caches serve ~95% of eligible accesses; the source handles roughly 400 reads/s (ignoring retries, read amplification, and refreshes). After deploying 40 new pods and Redis losing many keys, most traffic hits the source.

~~~text
Before:
  API reads/s                         8,000
  Effective cache hit                95%
  Source reads/s                     ~400

After cold start (uncontrolled):
  Effective cache hit drops to       20%
  Source reads/s                     ~6,400
  Source amplification vs baseline   ~16x
~~~

If the source safely tolerates only a few hundred extra reads/s, 6,400 reads/s is not a "temporary load spike" you can just leave to the DB. Higher query latency holds connections longer, causing API queues and gateway retries to multiply load.

~~~mermaid
flowchart TD
    A["Rollout / failover / Redis cold"] --> B["Caffeine L1 and/or Redis L2 MISS"]
    B --> C["Many concurrent source loaders run"]
    C --> D["DB pool/CPU/IOPS saturate"]
    D --> E["p99 and timeouts climb"]
    E --> F["Gateway/client retries"]
    F --> C
    B --> G["Warmup with source budget + cohort"]
    G --> H["Load prioritized hot entries"]
    H --> I["Canary then step-ramp traffic"]
    I --> J["Measure SLOs, source load, and freshness"]
~~~

### 3.2. Caffeine and Redis Have Different "Warm" Scopes

| System | What becomes cold? | Shareability |
| --- | --- | --- |
| Caffeine L1 | Every newly started JVM/pod has its own local cache | **Not shared** automatically across pods |
| Redis L2 | Keyspace on one or more Redis nodes/shards evicted/lost | Pods can share reads if key/namespace valid |
| HTTP/CDN/browser | URL variants, POPs, cache headers/ages differ | Serves at edge/client, with own freshness |
| DB read model/search index | Materialized views/indexes warm or stale | May require warming query plans/index pages separately |

If Redis L2 already holds hot keys, warming Caffeine L1 by **reading Redis** saves DB load. If Redis L2 is cold, every pod trying to warm the same key set from the DB is very dangerous. Ordering, coordination, and source admission must match **where data actually lives**.

### 3.3. Never Confuse Healthy Redis with Warm Redis

A successful `PING` confirms Redis responds, not that the cache hit rate is high. After failover, Redis can look network-healthy with a nearly empty keyspace; ramping traffic still drives GET MISSes straight to DB. Dashboards must distinguish:

~~~text
Redis network health: OK
Redis command latency: OK
Redis cache keyspace hot coverage: LOW
DB fallback QPS: HIGH
~~~

### 3.4. Little's Law Shows Pools Exhaust Quickly

Near steady state, concurrent in-flight work is approximately:

\[
L \approx \lambda W
\]

where `λ` is source reads/s and `W` is average source processing time in seconds. At 800 reads/s taking 80 ms each → ~64 in-flight reads. If the DB slows to 300 ms, that jumps to 240. Raising the Hikari pool from 40 to 240 to "fix" it does not give the DB more CPU/IOPS; it can worsen contention. Enforce **admission before the source**, never letting queues/connections grow unboundedly.

## 4. When to Prepare Warmup

| Situation | Cache scope at risk of cold | Warmup decision |
| --- | --- | --- |
| Rolling API version deploy | New pods' L1; L2 often intact | Selectively warm L1 from Redis L2 |
| Blue/green or canary release | New L1; key schema may change | Prewarm new namespace within source budget; gate canary |
| Redis primary failover | L2 may keep most keys or lose some | Measure actual coverage; avoid speculative full keyspace warm |
| DR region switch | L1/L2/DB replica/source generations may differ | Validate provenance, permissions, and revision before fill |
| HPA scales 10 to 50 pods | 40 new L1s | Prevent 40 prewarm workers from all reading DB |
| Mass expiry / epoch advance | A region or query namespace changes | Staged hot-key warm, TTL jitter, and bounded loader |
| Post-security-incident purge | Old values intentionally removed | Never restore/rewarm revoked data |
| Sales campaign launch | Predictable popular product set | Warm curated hot keys pre-peak with aligned timing/expiry |
| New search feature launch | Query space can be infinite | Warm curated queries only; never scan all filters |
| Sensitive, per-second data | Checkout prices, reserved stock, auth grants | Warm display hints only if contract permits; decisions go to authority |

Warmup must have a crisp target: reduce **cold-start misses on known workloads**, not populate millions of keys just to make the cache look "full."

## 5. Selecting the Warmup Key Set: Right Workload, Right Scope, Bounded

### 5.1. Sources for Selecting Hot Keys

A warmup job needs an approved **manifest** or a candidate list safely aggregated from usage data:

- Public products/categories frequently read over a representative window (e.g., past week, midday peak).
- Homepages, top categories, first pages of curated filters, and high-reuse summaries/lookups.
- Keys with expensive yet **cache-worthy** source loaders, clear TTL/freshness, and clear dependencies.
- Keys actually used by the new app after schema/projection changes; **never** copy old app keys assuming they deserialize.
- Fair selection across tenants/workloads so one customer never consumes the entire warmup quota.

**Never** use Redis `KEYS *` to build a manifest: keyspaces may hold stale generations, massive scans overload servers, and private user keys should not be bulk-loaded. Rely on template/feature request stats and bounded hot-key sketches, keeping only valid **opaque identities/projections** without logging raw query strings/PII publicly.

### 5.2. Prioritize by Value, Not Just Frequency

A frequently read key with a 20 MiB value changing every second for a sensitive tenant may not be worth warming. Practical ranking considers:

| Criterion | Example | Impact |
| --- | --- | --- |
| Read frequency | 5,000 reads/minute | Increases cache hit benefit |
| Source cost | 200 ms join query vs. 2 ms point lookup | Worth warming if source budget allows |
| Value size | 1 KiB vs. 8 MiB | Affects memory/cost/network |
| Stability | Catalog title changing daily vs. stock changing every second | Determines TTL/freshness |
| Reusability | 100 readers sharing vs. single-use query | Prevents cache pollution |
| Security risk | Public catalog vs. per-user entitlement | Determines if prewarming shared cache is allowed |
| Invalidation cost | Query membership spanning many tables | Prone to staleness and many generations |
| Campaign timing | Products about to go on sale | Warm just in time, not prematurely |

### 5.3. Auditable Manifest Format

~~~yaml
# Illustrative operational manifest, not a file generated by this lesson.
warmupId: catalog-2026-sale-a
schemaVersion: 4
targetLayer: redis-l2
dataset: public-product-cards
tenantScope: PUBLIC_ONLY
minimumDatasetEpoch: 418
maximumCandidates: 10000
batchSize: 100
sourceReadsPerSecondBudget: 80
sourceMaxInFlight: 8
valueMaxBytes: 262144
ttlSeconds: 300
candidatePolicy:
  kind: CURATED_TOP_KEYS
  stableScope: product-cards-v4
~~~

This illustrative manifest intentionally **omits raw user data**; candidate identities live in access-controlled storage pre-filtered by tenant/projection. YAML keys are not an automatic framework API: operations teams must define schema validation, owners, and executors. `minimumDatasetEpoch` only works if both source and cache follow a trustworthy epoch contract.

### 5.4. Hot-Key Lists Can Also Be Poisoned

If hot-key lists derive directly from client-submitted query strings, attackers can send random traffic to push junk keys to the top, burning DB cycles during warmup. Therefore:

1. Accept only **cache-eligible** canonical queries that passed auth/input validation.
2. Combine distinct reader/tenant counts, frequency/decay, and value cost; never rely on a single spam-able counter.
3. Cap candidates per tenant/query class and overall manifest size.
4. Use reviews/allowlists for sensitive data, expensive aggregations, or major campaigns.
5. Measure post-warm **actual reuse** to prune unproductive entries.

### 5.5. Do Not Mint Separate Entries for Unnecessary Variants

For example, `locale` has two values (`vi` and `en`), catalog pages have three valid `sort`s, fixed page size 20, page indexes 0–2—a finite set of combinations you can warm. Free-text keywords, timestamps, `X-Request-ID`, unique cursors, or tracking URL params make the keyspace infinite. Enforce canonical keys and cache admission as part of **warmup eligibility**; never use warmup to bypass input controls.

## 6. Computing Warmup Budgets from Source Capacity

### 6.1. Distinguish Total Capacity from Real Headroom

Suppose the DB has **measured safe throughput** of ~1,500 point lookups/s under representative load, with 850 reads/s already used during active hours. Reserving 250 reads/s headroom for writes/bursts leaves:

~~~text
Measured safe lookup capacity:   1,500/s
Current foreground reads:          850/s
Reserved critical headroom:        250/s
Raw remaining:                     400/s
Warmup proposed rate:               80/s (illustrative with safety margin)
~~~

`80/s` is not a universal formula: query classes vary in CPU/IOPS/locks, batch reads can be cheaper or costlier than point reads, and foreground demand can shift mid-warmup. **Budgets must adapt to live signals**, halting when errors/p99/pool pending cross thresholds instead of blindly finishing the list.

### 6.2. Pod Count Multiplies Local Settings

If 40 pods each run warmup at 80 reads/s/pod, the source sees **3,200 reads/s**, not 80. If the cluster-wide budget is 80 reads/s, only one coordinator/job should issue source reads within that cap, or divide quotas across max replicas/independent partitions.

| Deployment pattern | Multiplies DB load? | Conditions |
| --- | --- | --- |
| Single L2 warmup coordinator | Does not multiply by pods | Needs leader/fencing, bounded QPS |
| Each pod warms L1 from Redis L2 | Multiplies Redis reads, usually not DB if L2 hits | Redis budgets, no unbounded DB fallback |
| Each pod warms L1 from DB | Yes, proportional to pod count | Avoid; or tiny quota with global admission |
| Each pod requests same cold Redis key | Can multiply loads if uncoalesced/unfenced | Single-flight + source quotas |
| Warm via HTTP API | Multiplies full middleware/network/DB work | Must auth, scope route, measure source attempts |

### 6.3. Concurrency and Little's Law

If warmup targets 80 requests/s and source p95 is ~120 ms, average in-flight work is roughly `80 × 0.12 = 9.6` using 120 ms as a conservative estimate (noting Little's Law uses **mean**, not p95). When source p99 jumps, lower rate/concurrency. An 8-permit semaphore caps concurrency yet **does not cap rate** if queries finish very fast; combine token rate budgets with in-flight bounds.

### 6.4. Theoretical Duration vs. Deadlines

~~~text
Number of candidates:            10,000
Admitted warm source reads/s:        80
Ideal minimum processing window:   ~125 seconds
Overhead: pagination, retries, Redis PUT, validation,
          startup readiness and periods of lower source capacity
=> Actual duration is usually longer than ideal division.
~~~

If a traffic wave hits in 30 seconds, you cannot expect to warm 10,000 entries from DB at 80/s before deadline. Shrink the **candidate set** to a small hot cohort, leverage an already-warm Redis L2, or hold traffic at canary levels until target coverage is reached.

### 6.5. Protecting Hikari/JDBC Pools and Write Paths

Warmup jobs are background workloads yet consume Hikari connections and DB locks/IOPS. If the checkout API shares the same primary, never let warmup drain the pool. Reserve **dedicated source permits for warmup**, keep foreground headroom, set query timeouts, and support cancellation. Give each task an overall deadline and **never retry infinitely** on a slow DB; retries can multiply work past candidate counts.

### 6.6. Cost-Based Admission for Heavy Queries

Do not assign every key an equal "1 read cost." A 2 ms product lookup differs from a 1-second aggregation. Manage quotas by query class/weighted work units, isolate search/analytics budgets, prioritize real users over prewarming, or build precomputed snapshots via off-peak batch jobs. When batching to cut RTT, still measure bytes/rows/CPU and stop if the source saturates.

### 6.7. Memory and Network Budgets Are Also Constraints

Warming 100,000 entries × 4 KiB average payload ≈ 390 MiB **payload alone**, excluding keys/allocator/serialization/replicas, while each Caffeine pod keeps its own object graph. Redis `maxmemory`/eviction, network bandwidth, JVM heap, and GC must all retain headroom. Rapid PUTs that trigger Redis eviction churn and push out existing hot keys **can be worse than not warming**.

## 7. Warmup Architecture: Separating Control Plane from Request Serving Path

### 7.1. Two Streams to Coordinate

~~~mermaid
flowchart TD
    M["Approved manifest + rollout identifier"] --> C["Warmup coordinator / scheduler"]
    C --> A["Admission: global rate + concurrency + tenant quota"]
    A --> W["Bounded source loader + cache fill"]
    W --> V{"Validate revision/tenant/schema/size?"}
    V -->|Pass| R["Redis L2 key/epoch with TTL"]
    V -->|Fail| X["Reject stale/unsafe fill + metric"]
    R --> L["Each pod warms L1 from L2 within own quota"]
    L --> G["Traffic gate: canary → ramp"]
    U["User requests"] --> G
    G --> P["Spring API"]
    P --> I["Caffeine L1"]
    I --> R
    I -->|Miss| S["Foreground source admission"]
    R -->|Miss| S
    S --> D[("DB / authoritative source")]
    W --> D
    G --> Q["SLO/DB QPS/Redis p99/freshness observability"]
    Q --> C
~~~

**Warmup paths** and **request paths** share the source/cache and therefore share one aggregate budget; however, **priorities and overload behaviors** differ. User requests receive foreground quota, while warmup tasks defer/cancel. When Redis L2 is cold, L1 workers must never bypass admission and hit the DB for every key.

### 7.2. Warmup Coordinator Responsibilities

A practical coordinator must:

- Accept manifests only from authenticated, validated operators/CI/CD (`warmupId`, target region/layer, schema/epoch, data scope).
- Deduplicate keys in the manifest, sort by priority/tier, and enforce `maximumCandidates` and value-byte limits.
- Enforce global budgets (source QPS, concurrent loads, Redis PUT/s, total warmup memory weight), subtracting live foreground demand.
- Never queue tasks unboundedly; manage bounded task queues/batches and worker threads.
- Checkpoint progress or stay safely re-runnable via idempotent/conditional fills; never equate "task submitted" with "warmed."
- Block stale revisions, wrong tenants, wrong projections, or wrong serializer versions.
- Emit metrics per cache region/workload and traffic gate; abort when the source slows down.
- Deprioritize or halt warming if data updates, failovers, or rollbacks change namespaces.

### 7.3. Coordinators Can Crash Mid-Run

If a warmup leader loses connectivity, prevent two leaders from running 80/s each when the system budgets 80 total. Use **leader leases with fencing tokens** and idempotent job identities, or an externally orchestrated single active worker with global admission independent of a failing Redis. An expired lease **does not** mean old work stopped; stale leaders must be blocked at write time when their fencing token expires.

### 7.4. Never Hide Warmup Inside the Request Path

An anti-pattern:

~~~java
// Pattern NOT to apply.
@PostConstruct
void loadEverything() {
    allProducts.forEach(id -> repository.findById(id));
}
~~~

This makes every booting pod scan the DB simultaneously with zero cancellation, quotas, tenant validation, or readiness controls. With large datasets, apps crash or hang readiness; crash-looping pods repeat the storm. Use a coordinated job or small-quota L1 warming from L2, **never bulk repository calls per pod**.

### 7.5. Multi-Tier Caches Need Two Separate Plans

| Target | Shared Redis L2 | Local Caffeine L1 |
| --- | --- | --- |
| Owner | Region/deployment-wide warmup coordinator | Per-pod warmup with small quota |
| Preferred source | Revision-verified DB/source | Already-warm Redis L2 |
| Fanout | Loaded once for all pods | Separate memory per pod |
| TTL | Aligned with freshness/namespace and Redis memory | Usually shorter or revision-validated |
| Failover | Redis unavailable → never bypass source quota | Can warm a tiny local cohort if needed |
| Observability | Warm hit coverage, PUT errors, source QPS | L1 hit ratio, heap/GC, per-pod load |
| Stop point | Budget/source/capacity or manifest complete | Pod eligibility, cohort threshold, RAM quota |

### 7.6. Do Not Assume "Full Coverage" From Warming a Finite Set

Even with 10,000 hot product IDs warmed, search queries, cold tenants, and long-tail pages still miss. Traffic ramps must always protect the **all-cache-miss path**, never assuming every request hits warmed keys. Monitor miss classes and source budgets even after warmup reports 100% of candidates done.

## 8. Stepped Traffic Ramping Procedure

### 8.1. Five Decision Gates

~~~mermaid
flowchart TD
    S["1. Process healthy + dependency checks"] --> A{"Config/source safe?"}
    A -->|No| STOP["Keep old traffic / fail rollout"]
    A -->|Yes| B["2. Warmup hot cohort within quota"]
    B --> C{"Pass coverage + freshness + resource gates?"}
    C -->|No| PAUSE["Hold small canary, investigate or degrade"]
    C -->|Yes| D["3. Illustrative 1–5% canary"]
    D --> E{"SLO, source, memory, error gates?"}
    E -->|No| R["Stop ramp / controlled traffic rollback"]
    E -->|Yes| F["4. Ramp through approved steps"]
    F --> G{"Each step meets gates?"}
    G -->|No| R
    G -->|Yes| H["5. Full traffic + post-ramp monitoring"]
~~~

Canary percentages are illustrative; when sources have minimal headroom, even 1% traffic can overload if requests are heavy. Pick traffic steps and observation windows covering latency, TTL refreshes, DB pooling, event lag, and HPA behavior.

### 8.2. Illustrative Rollout Table

| Phase | Traffic to new build | Warmup/promotion criteria |
| --- | --- | --- |
| P0 — Preflight | 0% or quota-bounded synthetic traffic | Verify auth, schemas, source epoch, Redis connectivity, DB headroom, metrics |
| P1 — Warm L2 | 0% | Coordinator loads top hot cohort within source cap; measure Redis PUT/fills |
| P2 — Warm L1 | No users yet or tiny canary | Each pod reads small L2 cohort; monitor heap/GC and Redis latency |
| P3 — Canary | e.g., 1% | p99, error rate, stale violations, source fallback QPS pass criteria |
| P4 — Ramp | e.g., 5% → 15% → 35% → 60% | Observation window per step; never skip gates |
| P5 — Full | 100% per rollout schedule | Monitor cold misses/refreshes/evictions and pace old-generation cleanup |

Not every product needs six strict phases: smaller systems may merge steps, yet **load limits and abort gates** must remain explicit.

### 8.3. Multi-Dimensional Traffic Gate Criteria

~~~text
Traffic gate PASSES when simultaneously:

  Application:
    - API p95/p99 and error/degraded rates within approved bounds
    - zero cache serialization/schema errors

  Source:
    - DB QPS / CPU / IOPS below safe budget
    - Hikari active/pending not trending toward pool exhaustion
    - write/checkout paths retain headroom

  Cache:
    - hot-key cohort meets target usable coverage
    - Redis GET/PUT p99, timeouts, evictions and RSS stable
    - Caffeine JVM heap/GC and per-pod warm progress stable

  Correctness:
    - valid source revision/epoch, zero stale fills on current key
    - tenant/permission isolation, negative caching, query membership accurate
    - freshness SLA and CDC/invalidation lag unviolated
~~~

Here `hot-key coverage` means the fraction of manifest entries **verified usable** for scope/version and TTL, not overall application `hits/requests`. A successful job PUT does not prove readers hit the key if key contracts/serializers mismatch.

### 8.4. Observation Windows Must Match TTLs and Events

If TTL is 2 minutes and each traffic step observes only 10 seconds, you miss the refresh/expiry wave at minute two. If normal CDC lag is 30 seconds, 10 seconds cannot prove event convergence. Size observation windows to cover the **least stable dependency**, while setting fast abort limits when the source starts saturating. Never default to "5 minutes is standard"; measure your actual workload.

### 8.5. Stop/Ramp-Down Does Not Mean Wiping Caches

When source QPS crosses safe budgets, **lower traffic, pause warmup/retries, keep valid last-known-good entries**, and investigate. Broad cache wipes generate more cold misses; if a security/correctness purge is unavoidable, arrange admission controls and degraded behavior beforehand.

### 8.6. Rollbacks Must Account for Schemas and Namespaces

The new release uses key schema `v4`, the old `v3`. Reverting traffic to v3 may hit expired Redis v3 keys, turning rollback into a **cold cache** and DB miss storm. Retain a bounded warm v3 set while rollout remains uncertain, or plan a source-quota-bounded v3 warm-back. Never serve v4 values under v3 keys if serializers/projections differ or cross visibility scopes.

## 9. Controlling Rate, Concurrency, and Warmup Queues

### 9.1. Three Independent Budgets

A warmup job must never do `ExecutorService.newFixedThreadPool(50)` and dump 500,000 keys into a queue. Enforce:

| Bound | Measures | Protects |
| --- | --- | --- |
| **Source rate** | Reads/second or weighted query units | DB CPU/IOPS/query budgets |
| **Source concurrency** | In-flight loads | Connections, locks, memory, p99 |
| **Task backlog** | Queue depth/oldest task age | JVM heap, deadlines, worker overload |

Separate Redis `PUT/s`/bytes/s and cache weight caps are usually needed too. Small lookups and long aggregations may need distinct class quotas.

### 9.2. Illustrative Java 17 Token Bucket

~~~java
// LocalWarmupRateLimiter.java
package example.warmup;

public final class LocalWarmupRateLimiter {
    private final double maxTokens;
    private final double refillPerSecond;
    private double tokens;
    private long lastRefillNanos;

    public LocalWarmupRateLimiter(
            int burstSize, double refillPerSecond) {
        if (burstSize <= 0 || refillPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid warmup budget");
        }
        this.maxTokens = burstSize;
        this.refillPerSecond = refillPerSecond;
        this.tokens = burstSize;
        this.lastRefillNanos = System.nanoTime();
    }

    public synchronized boolean tryAcquire() {
        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastRefillNanos);
        tokens = Math.min(maxTokens,
                tokens + elapsed / 1_000_000_000.0 * refillPerSecond);
        lastRefillNanos = now;

        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }
}
~~~

`tryAcquire()` **does not block** when tokens are empty; the scheduler defers/retries tasks within a total deadline or marks `DEFERRED_BY_BUDGET`. This avoids parking 100,000 tasks waiting on permits across 100,000 threads. Token buckets are **process-local**; running two coordinators sums their quotas. For cluster-wide bounds, use one fenced scheduler or a global admission service with safe failure policies.

### 9.3. Semaphore Bounding Concurrent Source Loads

~~~java
// SourceLoadGate.java
package example.warmup;

import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class SourceLoadGate {
    private final Semaphore permits;
    private final LocalWarmupRateLimiter rate;

    public SourceLoadGate(
            int maxConcurrent,
            LocalWarmupRateLimiter rate) {
        if (maxConcurrent < 1) {
            throw new IllegalArgumentException("maxConcurrent < 1");
        }
        this.permits = new Semaphore(maxConcurrent);
        this.rate = rate;
    }

    public <T> T load(Supplier<T> sourceCall) {
        // Rate budget acquired first, which is a deliberate choice:
        // when concurrency is full, a token is spent without calling source.
        // Production may refund tokens using a reservation-capable limiter.
        if (!rate.tryAcquire()) {
            throw new WarmupDeferredException("Source rate exhausted");
        }
        if (!permits.tryAcquire()) {
            throw new WarmupDeferredException("Source busy");
        }
        try {
            return sourceCall.get();
        } finally {
            permits.release();
        }
    }
}
~~~

~~~java
// WarmupDeferredException.java
package example.warmup;

public final class WarmupDeferredException
        extends RuntimeException {
    public WarmupDeferredException(String reason) {
        super(reason);
    }
}
~~~

An explicit caveat in the example: acquiring the token before the semaphore can spend tokens even without a source call, yielding **less load than budgeted**. That is load-safe while slowing warmup. When production needs tight quota utilization, use a reservation/refund limiter or acquire **permit → token** releasing immediately if no token is available. Never hold a semaphore permit while blocking long on a token; that causes starvation.

### 9.4. Foreground Has Priority

If a source safely handles 900 reads/s and user traffic climbs from 500 to 850 reads/s, warmup cannot cling to the 300 reads/s set during quiet hours. **Adaptively throttle** warmup based on source p99, CPU, Hikari pending, live request RPS, or priority partitions. When warmup pauses, foreground misses still use their own source admission. Never let queued jobs hold all DB connections while user requests wait behind them.

### 9.5. Bounded Task Queues and Saturation Policy

~~~java
// WarmupExecutorConfig.java
package example.warmup;

import java.util.concurrent.*;

public final class WarmupExecutorConfig {
    public static ThreadPoolExecutor create() {
        return new ThreadPoolExecutor(
                2,
                4,
                30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(200),
                r -> {
                    Thread t = new Thread(r, "cache-prewarm-worker");
                    t.setDaemon(true);
                    return t;
                },
                new ThreadPoolExecutor.AbortPolicy());
    }
}
~~~

Queue `200` and pool `2–4` are illustrative; with Java `ThreadPoolExecutor` + bounded queue, the pool fills the queue before scaling from core to max threads. `AbortPolicy` signals rejection explicitly instead of growing an unbounded backlog. Operators must manage lifecycle/shutdown/exceptions. If using `CallerRunsPolicy`, the submitting thread executes source loads, inflating coordinator/API latency; never assume it is always safe.

### 9.6. Bounded Retries Without Amplifying Load

Retry only **transient** errors with bounded attempts, exponential backoff + jitter, and a total deadline. Never retry invalid inputs, schema mismatches, auth failures, oversized values, or source revisions stuck below minimum without progress conditions. Failed tasks can be re-queued into a budgeted scheduler; **never** recurse retries immediately:

~~~text
Task #A:
  Attempt 1 -> source timeout
  Jittered backoff within deadline
  Attempt 2 -> source timeout
  Stop / DEFERRED, emit metric and hold traffic gate if needed

Avoid:
  while(true) { try { load(); } catch (...) {} }
~~~

### 9.7. Deadlines and Stale Tasks

A task warming `product:982:epoch41` after sitting 30 seconds in a queue may be obsolete because epoch moved to 42. **Right before source load and cache fill**, compare manifest epoch against the current canonical epoch; if outdated, skip or re-target to the new namespace. Distinguish droppable background tasks from user loads/authoritative writes—never "skip" mutations that lose data.

## 10. Building an Illustrative Java Warmup Runner

### 10.1. Separated Interfaces for Testability

~~~java
// WarmCandidate.java
package example.warmup;

public record WarmCandidate(
        long tenantId,
        long entityId,
        String locale,
        long datasetEpoch
) {}
~~~

~~~java
// WarmValue.java
package example.warmup;

import java.time.Instant;

public record WarmValue(
        long tenantId,
        long entityId,
        String locale,
        long datasetEpoch,
        long entityRevision,
        Instant sourceAsOf,
        String title
) {}
~~~

~~~java
// WarmupPorts.java
package example.warmup;

public final class WarmupPorts {
    private WarmupPorts() {}

    public interface Authority {
        // Returns authoritative snapshot; throws typed error on source failure.
        WarmValue read(WarmCandidate candidate);
        long currentEpoch(long tenantId);
    }

    public interface CacheWriter {
        // Puts only if data and namespace remain valid.
        boolean putIfEligible(
                WarmCandidate candidate, WarmValue value);
    }
}
~~~

`WarmupPorts.Authority` and `CacheWriter` are application contracts, not built-in Spring/Redis classes. `WarmCandidate` producers must read verified manifests, **never turning raw query requests into warm tasks**.

### 10.2. Validating Freshness and Tenant Before Cache Fill

~~~java
// WarmupValidator.java
package example.warmup;

import java.time.Clock;
import java.time.Duration;

public final class WarmupValidator {
    private final Clock clock;
    private final Duration maxSourceAge;

    public WarmupValidator(
            Clock clock, Duration maxSourceAge) {
        this.clock = clock;
        this.maxSourceAge = maxSourceAge;
    }

    public boolean usable(
            WarmCandidate c,
            WarmValue v,
            long currentEpoch) {
        if (c == null || v == null || v.sourceAsOf() == null) {
            return false;
        }
        if (v.tenantId() != c.tenantId()
                || v.entityId() != c.entityId()
                || !c.locale().equals(v.locale())
                || currentEpoch != c.datasetEpoch()
                || v.datasetEpoch() != c.datasetEpoch()
                || v.entityRevision() < 0) {
            return false;
        }
        Duration age = Duration.between(
                v.sourceAsOf(), clock.instant());
        return !age.isNegative() && !maxSourceAge.isNegative()
                && age.compareTo(maxSourceAge) <= 0;
    }
}
~~~

**Do not equate entity revision with dataset epoch:** they can increment in different domains. This validator checks epoch equality and non-negative entity revision; if business rules need a specific `minimumEntityRevision`, add it to the manifest/validator and compare against monotonically ordered source revisions. `sourceAsOf` must come from a trusted source, never from Java's Redis PUT time. Multi-node clocks skew; strict consistency demands revision/generation gates over time alone.

### 10.3. Explicit Outcomes for Every Warm Attempt

~~~java
// WarmOutcome.java
package example.warmup;

public enum WarmOutcome {
    WARMED,
    SKIPPED_EPOCH_CHANGED,
    REJECTED_UNSAFE_VALUE,
    DEFERRED_BY_BUDGET,
    REJECTED_BY_CACHE,
    FAILED_SOURCE
}
~~~

~~~java
// WarmupTask.java
package example.warmup;

public final class WarmupTask {
    private final WarmupPorts.Authority authority;
    private final WarmupPorts.CacheWriter writer;
    private final WarmupValidator validator;
    private final SourceLoadGate sourceGate;

    public WarmupTask(
            WarmupPorts.Authority authority,
            WarmupPorts.CacheWriter writer,
            WarmupValidator validator,
            SourceLoadGate sourceGate) {
        this.authority = authority;
        this.writer = writer;
        this.validator = validator;
        this.sourceGate = sourceGate;
    }

    public WarmOutcome warm(WarmCandidate candidate) {
        if (authority.currentEpoch(candidate.tenantId())
                != candidate.datasetEpoch()) {
            return WarmOutcome.SKIPPED_EPOCH_CHANGED;
        }

        WarmValue value;
        try {
            value = sourceGate.load(
                    () -> authority.read(candidate));
        } catch (WarmupDeferredException admissionError) {
            return WarmOutcome.DEFERRED_BY_BUDGET;
        } catch (RuntimeException sourceError) {
            // Production records metrics/typed error classification.
            // Never write fake "not found" into cache.
            return WarmOutcome.FAILED_SOURCE;
        }

        // Re-check epoch AFTER source read:
        long current = authority.currentEpoch(candidate.tenantId());
        if (current != candidate.datasetEpoch()) {
            return WarmOutcome.SKIPPED_EPOCH_CHANGED;
        }
        if (!validator.usable(candidate, value, current)) {
            return WarmOutcome.REJECTED_UNSAFE_VALUE;
        }

        // CacheWriter must enforce real CAS/epoch fencing.
        // Check-before-put here is NOT enough if epoch changes
        // right after check and before network PUT.
        return writer.putIfEligible(candidate, value)
                ? WarmOutcome.WARMED
                : WarmOutcome.REJECTED_BY_CACHE;
    }
}
~~~

This is a **synchronous task** with local source limits. In production, `authority.currentEpoch` itself can be a remote/DB call needing load modeling, timeouts, and consistency; checking it can race with a writer right afterward. Therefore **`CacheWriter.putIfEligible` must check epoch/revision atomically with the cache write** via versioned namespaces/CAS/fences, never relying on two application-level epoch reads.

If reading from a replica while epoch metadata comes from the primary, snapshots must meet the published minimum revision/version before putting or serving; otherwise a "new" cache key can hold "old" data. `FAILED_SOURCE` does not mean "product not found" or "already warmed."

### 10.4. Bounded Queue Runner with Measurable Progress

~~~java
// WarmupBatchRunner.java
package example.warmup;

import java.util.Collection;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.*;

public final class WarmupBatchRunner implements AutoCloseable {
    private final ThreadPoolExecutor executor =
            WarmupExecutorConfig.create();
    private final WarmupTask task;

    public WarmupBatchRunner(WarmupTask task) {
        this.task = task;
    }

    public Map<WarmOutcome, Integer> runBoundedBatch(
            Collection<WarmCandidate> batch,
            long timeoutMillis) throws InterruptedException {
        if (batch.size() > 100 || timeoutMillis <= 0) {
            throw new IllegalArgumentException("Invalid batch policy");
        }
        // invokeAll awaits batch completion or timeout;
        // small batch size avoids submitting whole manifest at once.
        var calls = batch.stream()
                .<Callable<WarmOutcome>>map(
                        candidate -> () -> task.warm(candidate))
                .toList();
        var futures = executor.invokeAll(
                calls, timeoutMillis, TimeUnit.MILLISECONDS);

        Map<WarmOutcome, Integer> counts =
                new EnumMap<>(WarmOutcome.class);
        for (Future<WarmOutcome> future : futures) {
            WarmOutcome outcome;
            if (future.isCancelled()) {
                outcome = WarmOutcome.FAILED_SOURCE;
            } else {
                try {
                    outcome = future.get();
                } catch (ExecutionException failed) {
                    outcome = WarmOutcome.FAILED_SOURCE;
                }
            }
            counts.merge(outcome, 1, Integer::sum);
        }
        return counts;
    }

    @Override
    public void close() {
        executor.shutdownNow();
    }
}
~~~

This illustrates bounding batch size to limit submissions and mapping outcomes; it omits a global scheduler, per-tenant fairness, metrics/traces, adaptive quotas, single-flight, and durable checkpoints. `invokeAll` waits up to timeout and cancels futures; **Java cancellation does not guarantee aborting an in-flight JDBC query**. Real sources need driver/query deadlines. If interrupted tasks still run SQL, global source gates must reflect still-active DB work rather than assuming the pool is free.

`Collection` must be deduplicated and manifest/tenant-validated before calling; if a 100-candidate batch arrives together, the source gate may return `DEFERRED_BY_BUDGET` for most tasks: the scheduler must **retry with pacing** while budget remains rather than marking the manifest complete. Never treat a high `WARMED` count as success if entries immediately evict or carry wrong keys/epochs.

### 10.5. What Production Applications Should Add

1. Global coordinator/lease with fencing + `warmupId` and key manifest dedup.
2. A worker queue with per-tenant/workload limits, priorities, and cancellation tokens.
3. Rate/concurrency budgets per source class and cluster, synced with frontend source admission.
4. Timeout/retry policies with a **cumulative retry budget**, never multiplying source calls by pod count.
5. Cache write CAS and values with revision, source provenance, and rejection reason.
6. Serialized value size checks and Redis PUT bytes/s/eviction budgets.
7. Progress gauges/counters across `candidate→validated→written→readback verified`.
8. Run-state and checkpoints resumable after process crashes without reloading the entire source.
9. Manual pause/resume/abort for operators, plus auto-stop when SLOs degrade.
10. Test against real Redis/Spring Cache/provider versions before canary.

## 11. Redis L2: Warming with Controlled TTL, Namespace, and Revision

### 11.1. Keys and Serializers Must Match the Application

~~~text
catalog:card:v4:tenant42:locale_vi:epoch418:product982
catalog:card:v4:tenant42:locale_vi:epoch418:product983
~~~

This is a readable representation, not raw user input. If keys involve tenants or private data, check auth/visibility and never put PII/secrets into Redis keys/logs. Both the application's cache key factory **and warmup** must share exact canonical dimensions, serializers, TTLs, and source generations; if warmup writes a different namespace, the app still MISSes 100%.

### 11.2. Set TTL Together with Cache SET

~~~redis
SET catalog:card:v4:tenant42:locale_vi:epoch418:product982 payload EX 300
TTL catalog:card:v4:tenant42:locale_vi:epoch418:product982
~~~

Commands are illustrative; `payload` is a validated serialized DTO. TTL must come from **business freshness policy** (plus optional bounded random jitter), not "300s is always fine." A Redis key with a 300s TTL does not prove `sourceAsOf` is within 300s. For derived caches without explicit TTL/quotas, a prewarm run can keep old generations alive long past rollout.

### 11.3. `SET NX` Alone Does Not Guarantee Fresh Source Data

~~~text
Writer COMMITs rev42, advances epoch42.
Warmup A loads rev41 from lagging replica.
Key epoch42 does not exist yet.
SET keyEpoch42 rev41 NX EX 300  -> succeeds, yet WRONG!
~~~

`NX` only prevents overwriting an existing key; it knows nothing about source revisions. With versioned keys, check source revision/generation **in the right scope** before putting, and add fences/CAS if epochs can change post-check. Never set `cachedAt=now` to "freshen" stale data.

### 11.4. Illustrative Lua CAS/Fence for Key State

When a current key needs protection against concurrent loaders/writers, use a Redis hash storing `floor` and `payloadRevision`; both check and put happen in one Lua call. A simple script:

~~~lua
-- KEYS[1] = Redis hash scoped by tenant/entity/projection.
-- ARGV[1] = candidate source revision (numeric).
-- ARGV[2] = serialized payload.
local revision = tonumber(ARGV[1])
if revision == nil or revision < 0 then
    return redis.error_reply("invalid revision")
end
local floor = tonumber(
        redis.call("HGET", KEYS[1], "floor") or "-1")
local current = tonumber(
        redis.call("HGET", KEYS[1], "payloadRevision") or "-1")
if revision < floor or revision < current then
    return 0
end
redis.call("HSET", KEYS[1],
        "payloadRevision", tostring(revision),
        "payload", ARGV[2])
return 1
~~~

A separate script run by **authoritative writers/consumers** on DB COMMIT must monotonically advance `floor` and clear old payloads. Redis Lua executes atomically on that Redis key, yet **creates no distributed transaction with DB**; if commit occurs before the event reaches Redis, a freshness window applies per contract. Also manage `floor` lifecycle; never `DEL` the entire hash allowing an in-flight old loader to write back.

### 11.5. Redis Cluster, Pipelining, and Multi-Key

When warming thousands of keys, batching/pipelining cuts RTT, yet:

- A batch is not an atomic transaction.
- Large batches inflate Redis input/output buffers, memory, and p99; cap max bytes/keys per batch.
- In Redis Cluster, keys across hash slots/shards may need split pipelines; multi-key Lua requires same-slot keys.
- A hash tag like `{tenant42}` forcing many keys onto one slot can create a hot shard; watch workload distribution.
- Redis replica reads can lag; cache write/epoch protocols must use trusted sources.
- Near Redis `maxmemory`, prewarming many new keys can evict existing hot keys; **stop warmup** when memory/eviction guards trigger.

### 11.6. Never Warm Redis via Unverified Snapshot RESTORE

An old dump can hold session data, stale authorizations, old serializers/schemas, deleted tenants' keys, or pre-migration epochs. If seeding/restoring, verify origin, data classification, expiry, schema version, tenant scope, encryption/access controls, and revision/freshness. Never treat Redis warmup as copying entire caches from another region's production without authorization and compliance review.

## 12. Caffeine L1 and Spring Cache: Warm Pods Properly Without DB Storms

### 12.1. Caffeine Is a Local Cache

~~~java
// CatalogL1Config.java — Java 17, Spring Boot.
package example.warmup;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogL1Config {
    @Bean
    public Cache<String, WarmValue> catalogCardL1() {
        return Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }
}
~~~

`maximumSize=10000` does not guarantee fixed RAM usage because value sizes vary; with highly variable sizes, use `maximumWeight`/`weigher` and profiling. Caffeine L1 does not replicate entries between pods; each pod needs its own warming/traffic strategy.

### 12.2. Warm L1 from Redis L2; Never Auto-Query DB on L2 Miss

~~~java
// WarmL2Reader.java
package example.warmup;

import java.util.Optional;

public interface WarmL2Reader {
    // Distinguish MISS from Redis errors in implementation.
    Optional<WarmValue> lookup(WarmCandidate candidate);
}
~~~

~~~java
// PodL1Warmer.java
package example.warmup;

import com.github.benmanes.caffeine.cache.Cache;

public final class PodL1Warmer {
    private final Cache<String, WarmValue> local;
    private final WarmL2Reader redis;
    private final WarmupPorts.Authority authority;
    private final WarmupValidator validator;

    public PodL1Warmer(
            Cache<String, WarmValue> local,
            WarmL2Reader redis,
            WarmupPorts.Authority authority,
            WarmupValidator validator) {
        this.local = local;
        this.redis = redis;
        this.authority = authority;
        this.validator = validator;
    }

    public boolean warmFromRedis(WarmCandidate candidate) {
        long currentEpoch =
                authority.currentEpoch(candidate.tenantId());
        if (currentEpoch != candidate.datasetEpoch()) {
            return false;
        }
        var found = redis.lookup(candidate);
        if (found.isEmpty()) {
            // Critical: never silently fall back to DB here.
            return false;
        }
        WarmValue value = found.get();
        if (!validator.usable(candidate, value,
                authority.currentEpoch(candidate.tenantId()))) {
            return false;
        }
        local.put(warmKey(candidate), value);
        return true;
    }

    private String warmKey(WarmCandidate c) {
        return "catalog:v4:t" + c.tenantId()
                + ":l" + c.locale()
                + ":e" + c.datasetEpoch()
                + ":p" + c.entityId();
    }
}
~~~

**Illustrative caveats:** the key builder uses simple segments, valid only if `locale` and IDs are normalized/validated from the manifest; production should reuse the **exact same `CacheKeyFactory`** as the serving reader. Two epoch reads in Java **are not atomic** if a writer bumps the epoch before `local.put`; real readers must check `minEpoch`/entry revisions per contract before returning hits. If `authority.currentEpoch` hits the DB, calling it per candidate is itself source load needing quotas—fetch canonical epochs per batch/manifest or from a trusted metadata service and re-check on read. Redis GET timeouts are errors to meter, **never** triggers for every pod to hit the DB.

### 12.3. Never Use `@Cacheable` to Blindly Prewarm

~~~java
// Illustrative anti-pattern:
for (Long id : allIds) {
    productService.cachedProduct(id); // might be @Cacheable
}
~~~

This hits caches only if invoked through the right Spring proxy/cache manager/key/condition; it can hammer the DB on misses, bypass AOP on self-invocation, lack tenant scope, and bypass global source rate limits. For proactive prewarming, use a **dedicated warmer service** with admission, explicit source ports, transactional read policies, and version-checking cache writers.

### 12.4. Spring `CaffeineCacheManager` Example

~~~java
// SpringLocalCacheManager.java
package example.warmup;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpringLocalCacheManager {
    @Bean(name = "catalogCaffeineManager")
    public CacheManager manager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("publicCatalogV4");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats());
        return manager;
    }
}
~~~

`Spring CacheManager` and native `Caffeine Cache` above are **two separate representations**; do not assume they share the same underlying cache instance if both beans are defined. In real applications, pick one unified provider/manager config, or extract the native cache via Spring's `CaffeineCache.getNativeCache()` when needed; ensure warmup writes go into **the exact cache `@Cacheable` reads from**. Prewarming the wrong manager/region will not reduce misses.

### 12.5. Spring `@Cacheable(sync=true)` Does Not Solve Every Warmup Race

`@Cacheable(sync=true)` can synchronize loading the same key depending on provider, curbing single-JVM hot-key stampedes. However, it does not share L1 across pods, globally bound cluster source QPS, or guarantee transactional consistency with DB writers. Test your exact provider/version, especially `Cache.get(key, Callable)`, loader exception handling, and cache error fallbacks.

### 12.6. Spring Readiness and Lifecycle Hooks

`@PostConstruct` runs too early for long remote work and is unsuitable for full cache loading. Warmup can start after `ApplicationReadyEvent` **if deployment traffic gates still keep the pod at canary/bounded quota**; however, Spring Boot may already mark readiness when that event fires, so this hook **does not automatically block traffic**. To gate traffic until a cohort warms, integrate explicitly with readiness state machines/application availability and define timeouts/degradation; never block pod readiness until every key finishes.

### 12.7. L1 Warming and Autoscaling

If HPA scales 10 → 40 pods, 30 new pods warming 1,000 L1 keys each = 30,000 Redis GETs. If Redis L2 is warm, that is mostly Redis load; if L2 misses → 30,000 DB calls is an incident. Use per-pod L1 warm quotas, staggered startup/jitter, sample 50–200 hot keys instead of 1,000 where appropriate, and ramp traffic only within source/Redis headroom.

## 13. TTL Jitter, Eviction, and Revision Consistency in Warmup

### 13.1. Why Synchronized TTLs Cause a Second Wave

Suppose the coordinator warms 60,000 keys over 10 seconds, all with `EX 60`. Around 60 seconds later, keys expire together and hit the source with a second wave while user traffic is high. Even if initial warmup avoided overloading DB, an **expiry burst** can erase the benefit right after traffic ramps up.

~~~text
12:00:00  60,000 keys put with 60s TTL
12:01:00  Keys expire simultaneously
12:01:01  Thousands of GET MISS + source reloads
12:01:02  Hikari pool pending; p99 spike
~~~

### 13.2. Bounded Jitter Never Breaches Freshness Contracts

A simple technique: pick a random TTL around `baseTTL ± jitter`, **ensuring the upper bound never exceeds the business-approved hard maximum age**. If policy caps staleness at 60s from the source snapshot, never pick random TTLs of 50–70s from cache PUT time: a 70s TTL breaks 60s, especially if the snapshot was already 20s old at warm time.

~~~java
// TtlPolicy.java
package example.warmup;

import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class TtlPolicy {
    public static Duration ttlWithJitter(
            Duration base, Duration maxAllowed) {
        if (base.isNegative() || base.isZero()
                || maxAllowed.isNegative() || maxAllowed.isZero()) {
            throw new IllegalArgumentException("Invalid TTL");
        }
        // Shorten base TTL by 0..20% only; never extend past base.
        long baseMillis = Math.min(
                base.toMillis(), maxAllowed.toMillis());
        if (baseMillis < 2) {
            return Duration.ofMillis(1);
        }
        long minMillis = Math.max(1L,
                baseMillis - baseMillis / 5);
        long selectedMillis = ThreadLocalRandom.current()
                .nextLong(minMillis, baseMillis + 1);
        return Duration.ofMillis(selectedMillis);
    }
}
~~~

This example produces **cache TTL lengths** in `[0.8×base, base]` without subtracting source snapshot age. In real code:

~~~text
remainingFreshness = businessHardAge - (now - sourceAsOf)
effectiveTTL = min(jitteredTTL, remainingFreshness)
if effectiveTTL <= 0: SKIP cache fill
~~~

Never issue `EX 0` when `<=0`; handle skipping explicitly. Short-TTL keys miss sooner, so source headroom and proactive refreshes must be sized accordingly.

### 13.3. Eviction Churn From Over-Warming

If Redis is at 90% `maxmemory` and warmup inserts unread keys, Redis evicts hot entries and lowers hit rates. Caffeine `maximumSize`/`maximumWeight` can also evict hot entries under warmup pressure; enforce reuse/cost-based admission, per-tier capacity, and abort when eviction rates/RSS/GC degrade.

**Never aim for 100% cache occupancy.** Free headroom absorbs working-set shifts, rollouts/epochs, and refresh bursts.

### 13.4. Warmup Does Not Replace Post-Commit Invalidation

~~~text
Warm task reads product rev41, pauses.
Writer DB COMMITs rev42, advances epoch/fence.
Warm task resumes with rev41.
~~~

If the warm task simply runs `SET key=rev41`, it resurrects stale data post-invalidation. Warmup must use the **same revision/epoch/CAS guards** as foreground loaders—never exempted from validation as "background maintenance." Test this race with a latch right before cache PUT.

### 13.5. Negative Caches and "Product Not Found"

Warming a manifest containing missing IDs must not cache `NotFound` from DB timeouts/replica lag. Negative caches need typed authoritative `NotFound`, distinct admission/TTLs, and invalidation on CREATE; for curated hot-product cohorts, usually **exclude missing candidates from warmup** and alert on manifest drift.

### 13.6. List/Query Consistency

Warm query `ACTIVE, sort=price, page0` at dataset `epoch418`, then a new product enters the filter at `epoch419`. Evicting only by product ID misses query membership; `epoch418` cached queries must not serve `epoch419` readers under freshness contracts. Warm lists/queries require matching dataset generations, scope filters, counts/pages/sorts, and invalidation graphs.

### 13.7. Old Namespace Cleanup Must Be Safe

Versioned keys prevent old loaders from filling the current namespace, yet let multiple epochs coexist. Maintain safe TTLs/retention cleanup rather than running `FLUSHALL` to clear one namespace. On app rollback, old namespaces remain helpful only if data/schema/security contracts stay valid. Measure old/new generation memory and source QPS during switches.

## 14. Multi-Pod Coordination, Canary, Failover, and Cold-Cache Recovery

### 14.1. One Manifest, One Region-Wide Plan

Rolling deploys can scale from 10 to 40 pods; warming Redis L2 needs **one region-wide plan**, not 40 independent jobs scanning the source. If multiple workers are needed, partition candidates disjointly under a global quota rather than multiplying quotas per worker.

~~~text
Regional coordinator:
  - verifies warmupId, schema, epoch, tenant/projection scope
  - partitions hot-key manifest into bounded batches
  - grants global source QPS/concurrency budget
  - stores validated checkpoint + rejection reasons

Pod-specific warmer:
  - reads a small L1 cohort from Redis L2
  - has local heap and Redis GET budget
  - never bypasses source admission when Redis misses
  - reports readiness/coverage by pod
~~~

### 14.2. Leader Election Is Insufficient Without Fencing

~~~text
Leader A owns warmup lease, begins DB reads.
Network partition prevents A from renewing lease.
Leader B takes over and begins same candidates.
Leader A still has in-flight reads and cache writes.
=> Source QPS multiplied; stale epoch could be filled late.
~~~

When leaders fail over, require job identity/manifest dedup, **fencing tokens** checked by cache writers, and global source limits not relying solely on leader-local semaphores. An expired lease does not halt leader A's running threads. If you do not build distributed fencing, use a simpler model: an externally orchestrated job running on a controlled worker with explicit readbacks/checkpoints.

### 14.3. Handling Three States Around Redis Failover

| Stage | Redis | Source | Strategy |
| --- | --- | --- | --- |
| Redis unavailable | GET/PUT timeouts | Potentially taking fallback load | Source limiter, valid L1 last-known-good, reject/degrade when budget spent |
| Redis healthy yet cold | GET/PUT succeed, high misses | Still at overload risk | Pace hot-cohort warm, keep source admission |
| Redis sufficiently warm | Hot hits improve, misses drop | Headroom available | Ramp traffic per canary gates, watch TTL waves |

Never drop cache breakers **and** disable source limiters the instant Redis answers `PING`. An empty Redis L2 still triggers stampedes like an outage.

### 14.4. Control Planes Can Fail Too

- Never grant unlimited DB reads just because global token acquisition failed.
- Pause/stop background warmup; keep foreground traffic behind conservative rate/concurrency bounds.
- Refuse to warm unverified epochs/tenants/schemas.
- If L2 cache/metadata is unverifiable, never fill default namespaces or serve stale data for sensitive decisions.
- Keep metrics and incident signals as independent as possible rather than relying solely on a failing Redis.

### 14.5. Adding Pods Does Not Fix DB Bottlenecks

HPA scaling up replicas raises total Redis connections, Caffeine memory, and warmup jobs while the primary DB retains the exact same CPU/IOPS. Calculate `maxHpaReplicas × perPodJDBCMaxPoolSize` and `maxHpaReplicas × perPodSourceLimit` before rollout. If each pod warms at 10 reads/s, 50 pods generate 500 reads/s if uncoordinated.

### 14.6. Warmup Workers Need Least Privilege

- Read only approved sources/projections; never hold permissions to modify business data or read all tenants.
- Never use a superuser service token to populate shared caches with private user data.
- Validate tenant/visibility/scope before source reads **and** cache fills.
- Restrict Redis ACLs to designated prefixes/commands; never grant `FLUSHALL`/`KEYS *` to runners.
- Exclude raw PII, tokens, auth decisions, emails, or full SQL queries from manifests/logs/metric labels.
- Support accurate purge/rollback after revocation; never rewarm entries from revoked sources.

### 14.7. Warmup Must Verify Real Read Paths

Do not count only successful Redis SETs. After each cohort, sample-read using the **exact cache-key factory and serializer of the API**:

~~~text
Manifest candidate → canonical key from real reader
                   → Redis L2 GET → decode DTO schema v4
                   → validate tenant+locale+epoch+source age
                   → optional L1 Caffeine fill → API response
~~~

If warmup writes 10,000 values to `product-v4:*` while the API reads `catalog-v4:*`, warmup reports "100% written" while hits stay 0%. Sample readbacks of bounded size are part of **usable coverage**.

### 14.8. Scheduled Pre-Event Warmup

For a campaign starting at 10:00, warming products at 08:00 with a 30-minute TTL means everything expires by 10:00. Warming at 09:59 when the source needs 5 minutes misses the start. Schedule backward from **source cost, TTL/hard age, warm throughput, and event start**, refreshing cohorts right before launch with rate/TTL jitter. Final inventory/prices still require authoritative checks.

## 15. Metrics: How Do You Know It Is Warm Enough to Increase Traffic?

### 15.1. Separate Submitted, Written, and Usable Entries

| Proposed metric | Purpose | Why not merge |
| --- | --- | --- |
| `warmup.candidates.total` | Total keys scanned | Not tasks submitted |
| `warmup.tasks.started` | Work begun | Does not mean source read succeeded |
| `warmup.source.reads` | Actual source invocations | Exposes retry amplification |
| `warmup.source.errors` | Timeouts/NotFound/permission issues | Separates source errors from manifest drift |
| `warmup.cache.put.accepted` | Cache writer accepted fill | Does not prove API readability |
| `warmup.cache.put.rejected_stale` | Rejected below epoch/revision | Proves guard works |
| `warmup.cache.put.failed` | Redis `noeviction`/timeout/serialization | Requires stop/repair |
| `warmup.readback.usable` | Sample keys decoded with right schema/epoch/scope | Partially proves coverage |
| `warmup.tasks.deferred` | Source/Redis quota exhausted | Must not be counted completed |
| `warmup.tasks.retried` | Attempts/candidate | Measures retry impact |
| `warmup.queue.depth`/`oldest.age` | Backlog and task age | Deep queues render tasks obsolete |
| `warmup.active.workers` | Running workers | Tracks real concurrency |

These are **suggested custom metrics**, not built-in Spring Cache/Redis series. Count source reads at the source adapter/bulkhead, not merely `WarmupTask.warm()` calls.

### 15.2. Non-Warmup Metrics

| System | Signal | Traffic gate decision |
| --- | --- | --- |
| API | p95/p99, 5xx/429, degraded responses | Never ramp when SLOs fail |
| Redis | GET/PUT p99, errors, miss rate, used/RSS, evictions | Do not warm if Redis overloaded/churning |
| Caffeine | Estimated size, hits/misses, JVM heap/GC | Do not push pods to OOM |
| Hikari/DB | Active/pending, source QPS, p99/CPU/locks | Stop warmup if source nears limits |
| CDC/invalidation | Source→applied lag, revision gaps, replay errors | Never treat entries as fresh when pipeline lags |
| Deployment | Ready pods, canary traffic %, HPA replicas, crashes | Throttle pods and total load |
| Business | Read-your-writes failures, stale violations, auth policy errors | Abort ramp even if hit ratio is high |

### 15.3. Uptime, Submitted, Written, and Usable Are Four Distinct Concepts

~~~text
warmup_submission_ratio = submitted / candidates
warmup_written_ratio    = cachePutAccepted / candidates
warmup_usable_ratio     = validatedReadable / candidates
real_hot_hit_ratio      = requestHitsForHotCohort / requestsForHotCohort
~~~

`warmup_usable_ratio` may rely on sampling or full checks; note sample size and confidence. `real_hot_hit_ratio` is meaningful only under representative traffic; synthetic warmup GETs artificially inflate hit ratios.

### 15.4. Sample PromQL: Verify Series at Exporter

~~~promql
# Source read attempts generated by warmup over 5 minutes.
sum(rate(app_warmup_source_reads_total[5m]))

# Redis cache put failures from warmup.
sum(rate(app_warmup_cache_put_failed_total[5m]))

# Hikari pending connections by pool.
max by (pool) (hikaricp_connections_pending)

# HTTP latency p99 when histograms are enabled.
histogram_quantile(
  0.99,
  sum by (le) (rate(http_server_requests_seconds_bucket[5m]))
)
~~~

These are examples; exact series names/suffixes vary across Micrometer/Prometheus versions. Inspect `/actuator/metrics`, `/actuator/prometheus`, and exported histograms; without histograms enabled, you cannot compute p99 from a counter. Never attach arbitrary raw cache keys/`productId`/`tenantId` as metric labels or you will trigger a cardinality explosion.

### 15.5. Combined Alert Conditions

~~~text
WARN:
  Redis RSS nears cgroup memory limit.
  Warmup deferred rises, backlog oldest age grows.
  Hikari pending persists across multiple windows.

STOP RAMP:
  Source QPS/p99 exceeds measured safe threshold.
  Redis GET/PUT timeouts or eviction churn jump sharply.
  Canary API p99/5xx breaches SLO.
  Freshness violation / unauthorized response observed.
  Pods show abnormal GC pauses/OOM/restarts.

RESUME:
  Signals steady over observation window;
  source headroom available; usable coverage meets target;
  epoch/schema and API readback pass.
~~~

Never use `hit ratio < 90%` as an absolute abort trigger: new caches or low-traffic tenants can legitimately have lower hits. Conversely, 99% hits with an authorization bug is a rollout failure.

### 15.6. Do Not Let Warmup Mask Deployment Bugs

Warming top keys makes the canary look fast while post-ramp traffic hits un-warmed cold query classes. Dashboards should split **warm cohort vs. outside cohort**, endpoint, tier, query cost, pod, and region; canaries must mirror real workloads, not just prewarmed keys.

## 16. Pre-Rollout Testing: Warm Right, Don't Overload, Don't Write Stale

### 16.1. Test Validator with a Fixed Clock

~~~java
// WarmupValidatorTest.java — JUnit 5.
package example.warmup;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class WarmupValidatorTest {
    private static final Instant NOW =
            Instant.parse("2026-12-05T10:00:00Z");
    private final WarmupValidator validator =
            new WarmupValidator(
                    Clock.fixed(NOW, ZoneOffset.UTC),
                    Duration.ofMinutes(5));

    @Test
    void rejectsOldSnapshotOrWrongScope() {
        WarmCandidate c = new WarmCandidate(42, 982, "vi", 418);

        WarmValue fresh = new WarmValue(
                42, 982, "vi", 418, 77,
                NOW.minusSeconds(30), "Desk");
        WarmValue stale = new WarmValue(
                42, 982, "vi", 418, 77,
                NOW.minusSeconds(600), "Desk");
        WarmValue wrongTenant = new WarmValue(
                99, 982, "vi", 418, 77,
                NOW.minusSeconds(30), "Desk");

        assertTrue(validator.usable(c, fresh, 418));
        assertFalse(validator.usable(c, stale, 418));
        assertFalse(validator.usable(c, wrongTenant, 418));
        assertFalse(validator.usable(c, fresh, 419));
    }

    @Test
    void futureTimestampIsNotConsideredFresh() {
        var c = new WarmCandidate(42, 982, "vi", 418);
        var future = new WarmValue(
                42, 982, "vi", 418, 77,
                NOW.plusSeconds(60), "Desk");
        assertFalse(validator.usable(c, future, 418));
    }
}
~~~

This test uses `Clock.fixed` to verify hard-age boundaries without sleeping. It does not prove DB-guaranteed source timestamps or monotonic revisions; test provenance/serialization/source adapters separately.

### 16.2. Test Warmup Skips Source Writes When Epoch Changes

~~~java
// WarmupEpochRaceTest.java — JUnit 5.
package example.warmup;

import static org.junit.jupiter.api.Assertions.*;
import java.time.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.junit.jupiter.api.Test;

class WarmupEpochRaceTest {
    @Test
    void dropsCandidateWhenEpochChangesDuringLoad()
            throws Exception {
        AtomicLong epoch = new AtomicLong(418);
        AtomicInteger writes = new AtomicInteger();
        CountDownLatch loaded = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        Instant now = Instant.parse("2026-12-05T10:00:00Z");

        WarmupPorts.Authority source = new WarmupPorts.Authority() {
            @Override
            public long currentEpoch(long tenant) {
                return epoch.get();
            }
            @Override
            public WarmValue read(WarmCandidate c) {
                loaded.countDown();
                try {
                    if (!release.await(3, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Test hook timeout");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                return new WarmValue(
                        c.tenantId(), c.entityId(), c.locale(),
                        418, 77, now, "Desk");
            }
        };

        WarmupPorts.CacheWriter writer = (candidate, value) -> {
            writes.incrementAndGet();
            return true;
        };

        WarmupTask warmer = new WarmupTask(
                source, writer,
                new WarmupValidator(
                        Clock.fixed(now, ZoneOffset.UTC),
                        Duration.ofMinutes(5)),
                new SourceLoadGate(1,
                        new LocalWarmupRateLimiter(1, 1)));

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<WarmOutcome> future = pool.submit(
                    () -> warmer.warm(
                            new WarmCandidate(42, 982, "vi", 418)));
            assertTrue(loaded.await(3, TimeUnit.SECONDS));

            // Simulate writer COMMIT + publish canonical epoch419.
            epoch.set(419);
            release.countDown();

            assertEquals(WarmOutcome.SKIPPED_EPOCH_CHANGED,
                    future.get(3, TimeUnit.SECONDS));
            assertEquals(0, writes.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

This is a **deterministic schedule test** without `Thread.sleep`. It proves `WarmupTask` skips the cache writer if epoch changes **before the re-check**. It **does not prove** cache safety if epoch changes **after the re-check yet before PUT**; add tests for CAS/fencing inside `CacheWriter`, Redis Lua, or versioned namespaces. Passing this test does not certify linearizability across DB/Redis.

### 16.3. Testing Rate, Concurrency, and Bounded Queues

~~~text
Given:
  Source safe budget: 20 reads/s, 4 concurrent.
  Warmup coordinator queue capacity: 200 tasks.
  10,000 manifest candidates, 20 worker pods.

When:
  All pods become ready and manifest is released.

Then:
  - Aggregate DB read attempts by warmup stay in global budget.
  - Per-source query classes respect concurrency limit.
  - Warm queue cannot grow beyond configured bound.
  - Deferred tasks are retried with pacing, not all at once.
  - Foreground checkout retains reserved connections/headroom.
  - Warmup can be paused without losing business writes.
~~~

Do not assert only `Semaphore.availablePermits() >= 0`; that is an internal detail that misses DB query attempts from driver/gateway retries. Measure **cluster-wide** source QPS, connection wait times, and queue oldest age. If the global limiter relies on Redis while Redis fails, test the limiter's failure policy.

### 16.4. Testing Redis and Serializer Readbacks in Integration

Using Redis Testcontainers or a test server:

~~~text
1. WARM candidate product982 epoch418 into cache with TTL.
2. GET through production API CacheKeyFactory and codec.
3. ASSERT tenant/locale/schema/epoch/value revision match.
4. Advance epoch419; old warm task tries writing epoch418 rev.
5. ASSERT current namespace epoch419 is not filled with old value.
6. Redis noeviction / command timeout -> warm deferred/failed,
   source read retries stay within budget.
7. Redis failover/cold keyspace -> traffic gate preserves source quota.
~~~

Never rely on a test that calls `StringRedisTemplate.opsForValue().set` and reads back the exact test-constructed key—that does not prove the **Spring Cache reader** uses the right region/serializer. Test via the real API method and Spring proxy when multiple cache managers exist.

### 16.5. Multi-Pod Cold-Start Tests

| Fault/change | Expected |
| --- | --- |
| 40 pods boot together, Redis already warm | L1 warms from L2 within Redis GET bounds; zero DB load multiplication |
| Redis L2 cold, source healthy | Coordinator warms top cohort within quota; pods do not auto-load full list |
| Redis unavailable 30s | Pause warmup, preserve source admission; no unlimited DB fallback |
| HPA scales 10 → 50 | Aggregate warmup source QPS does not scale with pod count |
| Cache region schema changes v3 → v4 | v4 reader parses v4; v3 never mis-deserializes |
| DB read replica lags | Value below minimum revision rejected; never cached under new epoch |
| Redis memory nearly full | Stop PUT/prewarm on eviction/RSS alarm; do not evict hot cohort en masse |
| Invalidation event lags | Warmup never claims freshness unless epoch/source watermark reached |
| Release rollback | Old namespace/schema used only if valid; rollback causes no mass DB misses |
| Source p99 spikes | Throttle/pause warmup, protect critical foreground budgets |

### 16.6. Testing Post-Rollout TTL Waves

Do not observe only the first 30 seconds: run load tests across at least one (or several) TTL/refresh cycles of the warmed cohort. Check expired key rates, Redis/DB QPS, Hikari pending, p99, and Caffeine GC. Use fake tickers/clocks for deterministic unit policy tests; use real server time and observation windows for real Redis TTLs. If keys expire in lockstep, tune jitter or warm pacing within business hard age.

### 16.7. Testing Cold Queries Outside the Manifest

A 10,000-product cohort might hit 100% usable coverage, yet 10% of canary requests hit free-text search, deep pages, and unwarmed tenants. Test **both hot and wide-tail** requests, ensuring source admission, bulkheads, and degraded behavior work when requests miss outside the warmed cohort.

### 16.8. Never Let Tests Harm Shared Environments

Testing Redis `FLUSHALL`, forced failovers, network partitions, or DB overload must happen strictly in isolated, authorized test environments; never disrupt production/shared Redis. For production canaries, use approved source/traffic budgets, clean up owned namespaces only, and require rollback operator approval.

## 17. Runbook for Executing Controlled Warmup

This is a sample operational procedure for on-call and release owners. Fill in exact thresholds, owners, cache regions, deployment zones, and orchestration tools per your real system; never copy examples directly as automated production commands.

### 17.1. Pre-Rollout

1. **Identify:** rollout/warmup ID, schema version, target layer/region, tenant scope, and approved candidate manifest.
2. **Verify security:** least-privilege source read and cache write permissions, zero raw PII/tokens in manifests; auth/canonical key contract tests pass.
3. **Lock freshness:** source revision/epoch/generation, hard age, invalidation/outbox coverage, and which data forbids staleness.
4. **Measure headroom:** Redis used/RSS/`maxmemory`/evictions, Caffeine heap/GC, Hikari active/pending, DB QPS/p99, source query classes, and critical write demand.
5. **Lock warmup quotas:** cluster-wide source QPS/concurrency, Redis GET/PUT bytes/s, max queue/tasks, batch size, max candidates, retry budget.
6. **Lock traffic gates:** canary steps, observation windows, p95/p99 SLOs, alert thresholds, and rollback authority.
7. **Prepare rollback:** keep old namespaces/keys per retention if still valid, avoiding wiping fallbacks; plan quota-bounded warm-back.

### 17.2. P0 — Dependency and Readiness Checks

~~~text
Check Redis:
  command RTT/error rate, memory headroom, keyspace cold/hot.

Check DB:
  query p95/p99, Hikari pool, CPU/IOPS, replication lag.

Check app:
  schema+codec version, cache manager names, key factory,
  auth/tenant scope, source epoch/watermark, canary route.

STOP if:
  security/correctness policy conflict, source near saturation,
  Redis unsafe to fill, invalid manifest or missing metrics.
~~~

### 17.3. P1 — Populate Redis L2 Hot Cohort

- Run **one fenced coordinator** for the target region.
- Enforce admission budgets before submitting candidates.
- Load by priority: core public cards/categories first, optional query variants later.
- Validate value bytes, source provenance, epoch/revision, and TTL/hard-age before CAS/PUT.
- Record accepted/rejected/retried/failed counts, source attempts, and Redis PUT errors.
- Sample readback through the application key factory/codec.
- Halt if Redis evictions climb or DB Hikari pending approaches danger.

### 17.4. P2 — Warm Caffeine L1 on New Pods

Each pod picks a **small cohort** from the manifest, prioritizing Redis L2 as source. Measure aggregate Redis GET load and per-pod Caffeine `estimatedSize`/heap/GC. On L2 miss, **never dump all keys onto the DB**; log skip/deferred for the L2 coordinator to handle. Pods may accept small canary traffic if API miss paths are protected, without waiting for the entire dataset.

### 17.5. P3 — Observable Canary

~~~text
Canary illustrative target: 1% traffic.

Observation window covers:
  - peak request/service latency behavior
  - Redis GET/PUT throughput/latency/errors
  - DB source QPS and Hikari pending
  - L1 heap/GC and per-pod eviction
  - CDC/invalidation lag and revision-gated correctness
  - warm cohort vs outside-cohort hit/miss

Gate result:
  PASS -> next traffic step
  HOLD -> keep canary; lower warm rate/repair
  FAIL -> halt ramp, shift traffic safely / rollback
~~~

**Never** let one synthetic HTTP 200 endpoint stand in for checkout, search, reports, catalog, and auth. Canary workloads must include expensive-source routes, tenant variants, and cache-miss paths, not only prewarmed hot keys.

### 17.6. P4 — Stepped Traffic Ramps

An illustrative `1% → 5% → 15% → 35% → 60% → 100%` schedule is valid only if every step clears approved gates. When ramping:

- Recalculate foreground source usage and **lower warmup quota** if needed.
- Monitor per-cohort miss ratios, DB pools, Redis RSS/evictions, p99, and errors.
- Watch that timeouts/retries do not multiply source QPS.
- Avoid scaling replicas/pod traffic simultaneously with deleting cache regions and migrating TTLs when separable.
- Observe long enough to catch TTL waves, refresh queues, and CDC lag.
- **Hold traffic at a step** if usable warmup coverage is slow while the source remains healthy, rather than launching unbounded full prewarming.

### 17.7. P5 — Post Full Traffic

Monitor 1–2 TTL/refresh cycles or a suitable window post-ramp, verifying source QPS returns to baseline. Stop/coalesce leftover warmup jobs so foreground caches naturally adapt the working set; **never force caches to hold every candidate** without real demand. Clean up old namespaces with paced policies once the rollback window ends and no stale L1 pods/CDC backlogs remain.

### 17.8. When Errors Occur in Any Phase

| Symptom | First action | What not to do |
| --- | --- | --- |
| Redis GET timeout | Pause warmup, check Redis/server/client/pool | Fall back all requests to DB |
| Redis `noeviction`/PUT errors | Stop cache fills, check capacity/TTL | Retry SETs infinitely |
| Redis eviction churn | Tighten admission, prioritize hot cohort, check `maxmemory` | Warm the whole dataset even faster |
| Hikari pending rises | Stop/reduce background source work, protect writes | Increase connection pools on all pods |
| DB p99/CPU high | Cut source rate/concurrency, load shed | Grow task queues unboundedly |
| Freshness violations | Stop ramp, reject stale fills, check epoch/replica/CDC | "Reset `cachedAt`" to fake freshness |
| Pods GC/OOM | Shrink L1 cohort/value weights, roll back pod traffic | Pack Caffeine even fuller |
| Key schema mismatch | Fix factory/codec/namespace; selective purge | Serve old values under new schema |
| Large CDC lag | Check commit/applied revisions, replay, readiness | Let sensitive actions use stale data |
| Canary SLO fail | Hold/lower traffic, quota-bounded rollback | Ramp to 100% because warmup reported done |

### 17.9. Aborting Warmup Must Still Be Safe

When aborting:

1. Stop **submitting** new work.
2. Cancel obsolete queued tasks so they do not run past deadlines.
3. Cap in-flight source queries and observe completion/cancellation; `Future.cancel` does not always kill JDBC queries.
4. Keep **valid** already-warmed entries unless a security/correctness purge is required; never auto-`FLUSHALL`.
5. Save checkpoints/outcomes; resuming should not re-read keys already verified usable.
6. Verify foreground source admission and traffic routing still shield the DB after background jobs stop.

### 17.10. Postmortem

Record manifest version, source budgets, actual source QPS, Redis GET/PUT/p99, Caffeine heap/GC, warmup outcomes, usable coverage, canary progression, traffic errors, stale violations, and rollback/drain times. Evaluate **cold-start miss penalty**, **warm cost**, and **actual reuse value**; if prewarming 50,000 keys only saw 500 read, shrink the next manifest.

## 18. Operational Anti-Patterns and Fixes

| Anti-pattern | Consequence | Better practice |
| --- | --- | --- |
| `@PostConstruct` full DB scan on every pod | Startup storm, DB pool exhaustion, hung readiness | L2 coordinator + small per-pod L1 cohort |
| Redis `PING` OK → open 100% traffic | Cold keyspace, massive source MISSes | Hot coverage/readback + source headroom gates |
| Warm every key found via `KEYS *` | High Redis CPU, cache pollution, stale generations | Budgeted, scoped curated manifest |
| Per-pod token bucket using global budget | Total QPS multiplies by replicas | Global admission/fencing or local quota sized for max pods |
| Warmup limiter using the failing Redis | Broken limiter → allow all or deadlock | Conservative fallback/independent control plane |
| Write to cache right after source SELECT | Old loader overwrites after DB COMMIT/invalidate | Epoch/monotonic revision CAS/fence |
| Using `SET NX` alone against stale fills | Empty new key still accepts stale replica value | Validate source provenance/revision |
| Setting `cachedAt=now` on old snapshots | Fabricated freshness | Use `sourceAsOf`/revision and hard age |
| Fixed TTL and warming all at once | Expiry burst one TTL cycle later | Bounded jitter, paced warming |
| Adding source workers to shorten queue | Shifts backlog onto Hikari/DB | Concurrency bounds, priorities, source rate budgets |
| Every pod warms L1 straight from repository | Source QPS multiplies by pods | Warm L1 from L2, skip on L2 miss |
| Warming random queries to "raise hits" | Eviction churn and DB load | Cache admission/curated queries |
| Wiping whole Redis region on bad warmup | Loses hot keys, triggers massive miss storm | Paced, targeted epoch/namespace cleanup |
| Using "warmup done" as sole traffic gate | Rolls out despite schema mismatches, bad p99, overloaded DB | Multi-dimensional SLO/correctness/source gates |
| Prewarming with higher privilege than API readers | Data leak across tenants/principals | Auth/scope validation, no shared sensitive cache |
| Rolling back without a v3 cache plan | Old version also cold and triggers DB storm | Rollback namespace plan + bounded warm-back |
| Uncapped value bytes/Redis PUT throughput | Rising RSS, `noeviction`, bad Redis p99 | Weight/byte limits + Redis capacity guards |
| Prewarming when Redis is nearly full | Evicts existing hot entries | Reserve headroom and stop-on-eviction |
| Infinite retries on `NotFound`/schema errors | Sources never recover through retries | Typed outcomes, max attempts + stop |
| Expired leader lease while stale worker still writes | Double source load and late stale fills | Fencing tokens + CAS/epoch + in-flight monitoring |

### 18.1. Five Mistakes That Combine into a Cascade

~~~mermaid
flowchart TD
    A["Deploy 40 pods simultaneously"] --> B["Each pod prewarms 5000 keys from DB"]
    B --> C["DB QPS x40, Hikari pending"]
    C --> D["Source latency rises, warm jobs retry"]
    D --> E["Redis PUT spikes + keyspace bloats"]
    E --> F["Eviction of hot keys"]
    F --> G["Real user GET misses, extra DB load"]
    G --> C
    C --> H["API p99/5xx breach SLO"]
~~~

Once in a feedback loop, adding Redis memory or DB connections cannot fix it; you must **cut off new work**, drop warmup concurrency/rate, preserve foreground headroom, and throttle canary traffic.

### 18.2. Why "Filling the Cache Before Opening Traffic" Is Not the Goal

A cache can hold lots of unread values that inflate GC/eviction. If "100% of manifest" is required, rollouts stall on a single bad key. A realistic goal is **sufficient usable hot-cohort coverage for priority workloads**, paired with **safe cold-miss paths**. Only live API traffic reveals real reuse to refine the working set.

### 18.3. When Warmup Hurts Worse Than Not Warming

Suppose a campaign lists 100,000 products, yet only 100 are hot. Prewarming all 100,000 burns time and source QPS, evicts current hot entries from Redis, and saturates DB pre-launch. Warming the 100 hot products, canarying, and demand-driven quota-bounded loading works better. **Warmup must earn positive ROI**: saving more source reads and p99 on live traffic than it costs in loading, eviction, and memory overhead.

## 19. Practical Scenarios: Choosing Warmup and Ramp Decisions

### A. Rolling Deploy of 30 Pods; Redis Still Holds Hot Keys

Service scales from 10 to 40 pods; Redis L2 still retains 95% of hot entries. Every new pod has an empty Caffeine L1.

**Decision:** Prioritize warming L1 from Redis using a small cohort and Redis GET budget; do not re-warm all of L2 from DB. Stagger pod startup/traffic ramps. Watch L1 heap/GC, Redis p99, and source QPS to catch unexpected L2 misses.

### B. Redis Failover Succeeds Yet Keyspace Is Nearly Empty

Redis answers PING with low network latency, yet most keys disappeared. HPA just added pods.

**Decision:** Keep source limiters active; do not jump straight to 100% traffic. Coordinator warms top L2 cohort from authority within safe QPS; pods warm L1 only from L2. Measure usable coverage and DB/Hikari/p99 before every traffic step.

### C. 20 Pods Simultaneously Run `@PostConstruct` DB Scans

Each pod scans 10,000 product IDs on startup, expecting local Caffeine to keep requests off DB.

**Decision:** That generates up to 200,000 source reads plus retries. Switch to a quota-bounded L2 coordinator and per-pod L1 warming from Redis; never try to warm full caches before readiness.

### D. Warming at 08:00 for a 10:00 Launch

Product card TTL is 30 minutes. Warmup finishes at 08:30; by launch at 10:00 all entries have expired.

**Decision:** Work backward from event start, hard freshness, and warm throughput. Load the cohort closer to launch or run paced refreshes with TTL jitter within budget. Never stretch TTL past policy just to survive until launch.

### E. Redis Memory Near `maxmemory` Pre-Warm

Redis sits at 93% `maxmemory` with rising evictions. A new manifest adds 500,000 keys.

**Decision:** Pause/stop prewarming, calculate bytes/entry, reserve memory headroom, trim candidates, or provision approved new cluster/partition capacity. Warming now evicts existing hot data and worsens source load.

### F. Top Query List Spammed with Random User Filters

Manifest auto-builds from recent queries; one client sends hundreds of thousands of filter variants, polluting hot-key rankings.

**Decision:** Admit only canonical/cache-eligible queries, bounded sketches, and per-tenant quotas. Curate/protect the hot manifest; never feed random free-text/deep pagination into warm jobs without proven reuse.

### G. Cache Key Is `epoch419` While Source Returns `epoch418`

DB primary committed `epoch419`, a read replica lags, and the loader reads snapshot418 trying to write under the new key to raise coverage.

**Decision:** Reject the fill. Wait for replica watermark within deadline, route to primary within quota, or defer; never write outdated snapshots under `epoch419`. Setting `sourceAsOf=now` does not fix a revision mismatch.

### H. Warm Task Starts Before a Product Update

Task A reads rev41; writer COMMITs rev42 and invalidates; A finishes afterward and `SET`s rev41 back.

**Decision:** Use versioned namespaces/CAS fences **inside the cache writer**, tested with an after-source-read-before-put latch. Readbacks at current epoch must reject rev41; never rely on an after-commit listener alone expecting races to vanish.

### I. TTL Jitter Configured to 60–80s Despite a 60s Hard Age

The team wants to avoid synchronized expiry by randomizing TTL up to 80s, while displayed prices must never exceed 60s staleness.

**Decision:** Pick jitter that **shortens** within the hard allowance or compute `remainingFreshness` from `sourceAsOf` to cap `effectiveTTL`. If business forbids staleness past 60s, never extend TTL for performance.

### J. Spring Prewarm Reports 100% While API Cache Hit Is 0%

The warmer writes to native Caffeine bean `productCards`, while the API's `@Cacheable` uses Redis `CacheManager` `publicCatalogV4` with a different key factory.

**Decision:** Verify exact cache manager, region name, key factory, serializer, and resolver used by the API; run integration readback tests through the Spring proxy. Never treat successful PUT counts as usable coverage.

### K. Canary Measures Only Warmed Keys

Synthetic canary traffic hits only the top 100 warmed product IDs; p99 is low and hit rate is 99%. At 50% traffic, searches/free-text outside the cohort miss continuously.

**Decision:** Canaries must represent diverse query classes, tenants, and expensive sources; dashboards separate warm cohort vs. outside cohort. Keep source admission across all miss paths; never ramp purely on hot-cohort hits.

### L. Source Overloaded Yet Coordinator Keeps Sending 100 Reads/s

Initially the source had 300 reads/s headroom; warmup took 100/s. Foreground traffic surges, leaving only 40/s headroom.

**Decision:** Source budgets must be adaptive; pause or throttle down <= headroom per SLO/pending signals rather than treating "configured 100/s" as always safe. Foreground/critical writes take precedence.

### M. HPA Scales 10 to 60 Pods, Multiplying Rate Limit 6×

Each pod has a 10 reads/s warmup limiter; 10 pods = 100/s, while 60 pods = 600/s against a 100/s DB budget.

**Decision:** Local limiters are not global quotas. Use a single coordinator or global admission/fencing; when forced to allocate locally, divide by worst-case max replicas minus other sources/retries.

### N. Coordinator Loses Lease, Two Leaders Run Together

Leader A hits a partition and its lease expires; B acquires a new lease. A still has 1,000 in-flight source reads and late cache fills.

**Decision:** Enforce fencing tokens/manifest checkpoints, cache writer CAS, and global source quotas; abort/cancel A's stale tasks on recovery. Never assert a new lease holder and assume the old leader stopped immediately.

### O. Warm Task Reports "Success" After Redis PUT Timeout

Redis executed the SET, the reply was lost, and the client timed out and retried. Depending on key policy, retries extend TTLs or overwrite newer values if unfenced.

**Decision:** Classify ambiguous outcomes, use readback/conditional puts, and make retries idempotent by epoch/revision. Never record `WARMED` just because SET was sent, or blindly retry plain SETs infinitely.

### P. New Version Warmup Leaves Rollback Cold

Release v4 uses a new schema and a job wipes namespace v3 right after canary passes 1%. A severe bug forces rollback to v3, yet all keys are gone.

**Decision:** Retain v3 data with suitable TTL/retention through the rollback window unless security forbids it; plan quota-bounded warm-back. Do not keep old keys indefinitely if memory tightens or permissions changed.

### Q. Warming Access Permissions From Stale Snapshots

A coordinator uses an admin token to read millions of users' entitlements into shared Redis for "fast logins." Later, a permission is revoked yet old cached values keep approving requests.

**Decision:** Security-sensitive data needs its own contract; never prewarm under superuser rights into shared caches lacking principal scope. Authorization decisions must verify authority/generation at action boundaries; never serve stale cached ALLOWs for availability.

### R. Warming Product Availability as a Reservation Guarantee

L1 warmed `available=1`. Two shoppers submit checkout simultaneously and both succeed because the service trusted cached stock.

**Decision:** Cache warming suits **availability hints** only if contracts allow. Inventory reservation must be atomic/conditional at the inventory source; fail/degrade per policy if unavailable. Hit ratios do not prevent overselling.

### S. Deep Job Queue Still Fits in Memory

Queue capacity is 100,000 holding 20,000 tasks at 100/s completion. Tail tasks wait minutes while manifest epochs change every 30 seconds.

**Decision:** Queue depth below capacity does not mean healthy. Measure oldest task age, deadlines, and source generations, skipping obsolete tasks; shrink batches/submissions and pace scheduling instead of raising DB concurrency unboundedly.

### T. Readback Checks Value While Forgetting Tenant Scope

Warmup reads product JSON by `productId=982` without verifying tenant/locale. Tenant B hits the same key as tenant A and receives private pricing.

**Decision:** Cache-key contracts must include every dimension affecting responses/permissions, validating tenant/visibility/locale before fill and hit. Cross-tenant isolation tests gate traffic increases, not just JSON deserialization checks.

### U. Stopping Warmup via `Future.cancel` While DB Stays Slow

Operators cancel tasks after source p99 breaches SLO; Java futures report cancelled while dispatched JDBC queries hold connections for 30 more seconds.

**Decision:** Driver/query timeouts/cancellation and source work-in-flight are critical signals. Never blindly reset source permits just because a `Future` cancelled; watch active SQL, Hikari pending, and confirm source drain before resuming.

### V. Warming Ahead of Launch After Data Was Purged

A security incident forced deleting an old tenant/dataset from caches, while an earlier rollout manifest still runs and re-writes old keys.

**Decision:** Invalidate/revoke the manifest generation, cancel workers, enforce writer fences rejecting old tasks, and verify source lineage and tenant access. Never let backups/restores or warmups resurrect purged data.

### W. TTL Wave Hits After the Canary Window

Canary ran 20 seconds while hot-cohort TTL is 60 seconds. Full traffic turns on, and at minute two all Redis keys expire together, flooding the DB pool.

**Decision:** Size observation windows to span TTL/refresh cycles, monitoring expired keys and source QPS. Apply hard-age-capped jitter and staggered warming; never treat a brief canary as proof of steady-state stability.

### X. Keeping Canary Ready Despite Missing Epoch Source

The team wants pods always ready, so when the authority epoch provider fails, the warmer falls back to default epoch 0, fills arbitrary namespaces, and opens traffic.

**Decision:** Unverifiable epochs must **defer/stop**, never auto-filling default namespaces. Foreground paths need contract-defined fallbacks and source budgets, with sensitive reads failing closed or taking explicit authority paths. Readiness must never be achieved by masking correctness.

## 20. Pre-Ramp Checklist for Controlled Warmup

### 20.1. Define Workload and Eligible Warm Data

- [ ] Identified owner, `warmupId`, release version, region/layer, tenant/visibility scope, and expected source epoch.
- [ ] Selected only hot/cache-eligible queries with measured reuse; never use raw user input as manifest.
- [ ] Prioritized keys by frequency, source cost, bytes/value, stability, and business impact.
- [ ] Enforced upper bounds on `maximumCandidates`, variants, batch size, payload bytes, and TTL/retention.
- [ ] Explicit policies for public catalog, search, dashboard, and sensitive auth/checkout/inventory.
- [ ] Canonical cache key/serializer/schema/projection/locale/permission scopes shared with real readers.
- [ ] Excluded raw secrets, PII, and unbounded tenant IDs from logs and metric labels.

### 20.2. Source Budgets and Multi-Pod Coordination

- [ ] Measured source QPS/concurrency/CPU/IOPS/locks and Hikari pools per query class at peak traffic.
- [ ] Reserved headroom for foreground and critical writes; never give all DB capacity to warmup.
- [ ] Source rate, concurrency, and global limits sized for max HPA replicas, retries, and other workers.
- [ ] Warmup coordinator uses ownership/leases **plus fencing** where needed, with manifest dedup/checkpoints to prevent double-loads.
- [ ] Job queues and worker pools bounded; rejected/deferred tasks metered and retried with deadline-aware pacing.
- [ ] Source query timeouts and cancellation tested; never assume `Future.cancel` aborts SQL immediately.
- [ ] When source p99/pending climbs, warmup throttles down/pauses automatically instead of holding static overload rates.
- [ ] Source-protecting limiters do not fail-open unlimitedly just because a failing Redis is unavailable.

### 20.3. L1/L2 Caches, Versions, and TTLs

- [ ] Redis L2 warmed under coordination; per-pod Caffeine L1 reads from L2 first without multiplying DB reads.
- [ ] Redis keys, cache names, Spring `CacheManager`, serializers/codecs, and source schemas verified via API readbacks.
- [ ] Cached values carry trustworthy source revisions/generations/as-of timestamps; never reset source age on PUT.
- [ ] Epoch/`minRevision` checks run before fill and on reader hits; CAS/versioned keys guard writer-commit races.
- [ ] Loaders hitting lagging replicas never place old revisions into new namespaces or violate freshness contracts.
- [ ] Redis TTL/eviction and Caffeine `maximumSize`/`maximumWeight` retain memory headroom for real value sizes.
- [ ] TTL jitter/ramp pacing never exceeds business hard age from the source snapshot.
- [ ] Negative caches, query membership, counts, sorts/pages, and mutation dependencies have matching invalidations.
- [ ] Old namespace retention/cleanup and rollback schemas/versions planned before shifting traffic.
- [ ] Redis failover or cold L2 never drops source limiters across all pods to flood DB.

### 20.4. Traffic Ramp and Stop Conditions

- [ ] Process readiness, warmup progress, and traffic eligibility separated; never gate purely on synthetic hit ratio.
- [ ] Sequence planned: preflight → L2 cohort → per-pod L1 → canary → traffic steps → post-ramp.
- [ ] Observation windows span source latency, TTL/refresh, CDC/invalidation lag, and HPA effects.
- [ ] Gates check API p95/p99/5xx, DB QPS/Hikari pending, Redis p99/RSS/evictions, L1 heap/GC, and freshness.
- [ ] Canaries include both warmed-cohort and outside-cohort traffic, not solely preloaded keys.
- [ ] Operator owner and clear stop/hold/rollback criteria defined, with ability to cut warmup rate independently of traffic.
- [ ] Rollbacks never assume old namespaces stayed warm; quota-bounded warm-back planned.
- [ ] Never `FLUSHALL` or wipe whole regions because a warm job failed; cleanup is scoped and paced.
- [ ] Post-full-traffic monitoring spans 1–2 TTL/refresh cycles, not just the first few seconds.

### 20.5. Testing, Failure Injection, and Observability

- [ ] Tested `WarmupValidator` with fixed clocks: accurate tenant/locale/epoch/source age, stale values rejected.
- [ ] Tested epoch-change races between source read and cache PUT via latches/barriers; writer CAS blocks stale fills at write time.
- [ ] Tested cold Redis L2, failover, timeouts, `noeviction`, and key-schema/serializer mismatches safely.
- [ ] Tested multi-pod Caffeine L1, autoscale bursts, Redis GET quotas, and per-pod hits/misses/evictions/GC.
- [ ] Tested global source QPS, concurrency/pool headroom, wide-key misses, retry amplification, and queue memory bounds.
- [ ] Tested synchronized TTL expiry waves and hard-age-capped controlled jitter.
- [ ] Tested out-of-manifest canary traffic, rollout stop/rollback, leader failover with in-flight work, and fencing.
- [ ] Tested real application through Spring Cache proxies/cache managers, not only manual test Redis SET/GET.
- [ ] Measured `submitted`, `written`, `usable readback`, and `real cohort hit` separately instead of merging into one "warm done" ratio.
- [ ] Exported bounded-tag metrics, source attempts, Redis memory/RSS/evictions, Hikari pending, API p99, and freshness violations.
- [ ] Runbooks exist for Redis unavailable, DB overloaded, epoch mismatch, pod OOM, cache PUT errors, and control-plane failures.
- [ ] Warmup jobs lack write access to business source data, never store raw secrets/PII, and never bypass tenant/permission scopes.

### 20.6. Four Final Questions Before Ramping Traffic

1. **If all newly warmed entries vanished right now, how many MISS/s could the DB survive?** Are source admission, retries, and reserved write headroom tested?
2. **Which keys actually help incoming traffic?** Do hot-cohort readbacks pass schema/tenant/epoch/TTL checks and show real reuse?
3. **When the source/Redis slows down, what stops first?** Do warmup queues/rates, background refreshes, and traffic ramps have automatic stop gates and owners?
4. **If rollback is needed, which values remain safe to use?** Are v3/v4 namespaces, revisions/epochs, permissions, hard freshness ages, and warm-back plans clear?

### 20.7. Decision Summary by System State

~~~text
Redis healthy + L2 hot, new pods L1 cold:
  Warm small L1 cohorts from Redis; stagger pods, limited GET/s.

Redis healthy + L2 cold, DB has headroom:
  One coordinated L2 hot-key warmup under global source quota.
  Readback schema/revision; canary traffic in steps.

Redis unavailable or source near saturation:
  Pause background warmup, preserve admission/load shedding.
  Serve valid last-known-good only within business hard age.

Epoch/revision mismatch or tenant scope invalid:
  Reject cache fill, fix source/manifest/schema, hold traffic.

Cache usable coverage sufficient + source p99/DB pool healthy:
  Progress to next traffic step; monitor TTL refresh wave.

Canary SLO/freshness/security gate failed:
  Stop ramp, lower source load, rollback with versioned namespace
  and controlled warm-back if needed.
~~~

**Remember:** In DATA_CACHING, successful cache warming **does not** mean "cramming as many keys into Redis/Caffeine as possible." Load **the right data, right version, and right scope**, keep **source QPS/concurrency, Redis memory, JVM heap, and queues** within bounds, verify **readbacks through real API paths**, and **ramp traffic in steps** based on SLOs and authoritative sources. Warmup must be safely **stoppable, throttleable, resumable, and rollable back**; properly handled cold caches still protect sources and correctness even before high hit ratios appear in the opening minutes.
