# Gradual Recovery and Controlled Warming After Failures

> **Chapter:** Fault Tolerance  
> **Module:** `DATA_CACHING`

## 1. Why Can Cache Recovery Knock the System Down a Second Time?

A Spring Boot application runs 12 instances, using **Caffeine L1** inside each JVM and **Redis L2** as a shared cache. All instances read primary data from PostgreSQL or an upstream source API. Before an incident:

```text
Incoming requests:                   5,000 requests/s
Effective cache hit rate:           95%
Requests needing source reads:       ~250 requests/s
Verified source load limit:          800 reads/s
```

Redis crashes and returns with a nearly empty keyspace. At the same time, several JVMs freshly started so local Caffeine is also cold. If every cache-miss request calls the source and instances simultaneously run a "warm all products" job, PostgreSQL read volume can blow far past **800 reads/s**. As the DB slows down:

- Concurrent loaders climb because each operation holds threads longer.
- Connection pools and queues fill up.
- Timeouts trigger retries, pushing source QPS even higher.
- Some entries get populated with stale data if restored from unsynchronized snapshots/replicas.
- Newly recovered Redis gets hit by a storm of `GET`/`SET`/serialization; CPU, memory, and network spike.
- API p99 worsens even while dashboards say "Redis is UP."

**A cache may recover connectivity long before the whole system recovers in load and correctness.** The crucial step is not "how to fill the cache as fast as possible," but **throttled recovery, capping source load, and verifying every data tier before widening traffic**.

In the **DATA_CACHING** module, we design cache keys, TTLs, eviction, invalidation, cache stampede protection, and distributed caching with Caffeine, Redis, and Spring Cache to cut latency/source load **while preserving correctness, freshness, and capacity budgets**. This lesson applies those mechanisms to the **post-incident phase**, when baseline assumptions about hit rates, memory, concurrency, and event delivery no longer hold.

### Learning Objectives

After finishing this lesson, you can:

1. Distinguish **service recovery**, **cache recovery**, and **cache warm-up**.
2. Build a staged recovery state machine with measurable transition criteria.
3. Estimate origin load when hit rates suddenly drop, partitioning budgets separately for live traffic and background warmers.
4. Select working sets, priorities, pacing, and concurrency appropriate for warming.
5. Use bounded executors, token buckets, semaphores, single-flight, and load shedding to prevent **recovery stampedes**.
6. Handle Redis reconnects, failovers/replica lag, Caffeine cold starts, TTL jitter, and versioned cache fills.
7. Decide when stale data may be served vs when fail-closed or authoritative source reads are required.
8. Write Spring Boot/Caffeine/Redis examples and test cold starts, fault injection, lost events, and race conditions.
9. Observe p95/p99, per-tier hits/misses, origin QPS, warm-up progress, retries, error rates, and freshness.
10. Draft recovery and rollback runbooks that never trigger a second crash.

## 2. Distinguishing Three Types of Recovery

| Concept | Core Question | Insufficient Criterion |
| --- | --- | --- |
| **Service recovery** | Is the API serving traffic within error/latency budgets? | Pods `Running` or health check returning `200` |
| **Cache recovery** | Is the cache connecting, reading/writing, and keyspace valid per contract? | Redis answering `PING` |
| **Cache warm-up** | Has the useful working set refilled below load limits? | Every key `SET` into Redis |

Cache warm-up is a means, **not an end goal**. Some systems should **do zero prewarming**, letting traffic fill caches via single-flight when expected hit rates are low or query cardinality is very high.

### 2.1. Different Recovery Scenarios

| Incident | Resulting Cache State | Top Priority |
| --- | --- | --- |
| Redis restart with valid persistence | Many keys may remain yet age/versions need checks | Verify connectivity, serializers, TTLs, freshness |
| Redis data loss/empty keyspace | L2 nearly completely cold | Protect source QPS, selectively warm hot set |
| Failover to Redis replica | May miss recent writes or lag | Verify consistency, especially invalidations/versions |
| Mass JVM rollout | Caffeine L1 cold, L2 may remain warm | Stagger rollouts, leverage L2, avoid concurrent L1 warm floods |
| DB outage, Redis retains data | May serve some stale per contract | Classify data, never serve stale arbitrarily |
| Network partition | Some instances lose Redis or source | Deadlines, circuit breakers, failover/fail-closed |
| Invalidation bus offline | L1s may have missed events | Reconcile versions/invalidations before trusting caches |
| Serializer/schema change | Keys exist yet payloads unreadable | Versioned namespaces, never infinitely retry decodes |

**Never run one "flush then warm everything" playbook for every incident.** Still-valid Redis and wiped Redis demand very different strategies.

## 3. Map System Load Boundaries Before Warming

```mermaid
flowchart TB
    CLIENT[HTTP / jobs / workers] --> GATE[Ingress rate limit / overload guard]
    GATE --> APP[Spring service]
    APP --> L1{Caffeine L1}
    L1 -- hit --> OUT[Return validated value]
    L1 -- miss --> L2{Redis L2}
    L2 -- valid hit --> POP[Fill L1]
    POP --> OUT
    L2 -- miss / error --> LOAD[Source read gate / bulkhead]
    LOAD --> DB[(Database / source API)]
    DB --> FILL[Version-aware fill Redis + L1]
    FILL --> OUT
    WARM[Warm-up workers: bounded + throttled] --> LOAD
    REC[Recovery controller + health / metrics] --> WARM
    REC --> GATE
    L1 -.-> HEAP[JVM heap / GC]
    L2 -.-> REDIS[Redis memory / network / CPU]
    LOAD -.-> POOL[DB pool / source concurrency]
```

The diagram depicts an **application-designed two-tier cache-aside**; **Spring Cache does not automatically combine two `CacheManager`s into a consistently invalidated L1→L2 cache-aside**. When using Spring `@Cacheable` across tiers, explicitly define lookup/fill/fallback paths and advice/proxy behavior.

### 3.1. Two Load Sources Must Be Counted Together

```text
Total source load ≈
    live request cache misses needing real loads
  + background warm-up reads
  + refreshes/retries
  + uncached requests
  + admin/batch/ETL reads
```

Never set warm-up budgets equal to **100%** of DB capacity because real user traffic is still running.

### 3.2. Sudden Cache Hit Rate Drops

With total ingress `R` and overall hit rate `h`, miss volume reaching loaders is roughly:

\[
\lambda_{\text{miss}} = R(1-h)
\]

In the steady state of our example:

```text
R = 5,000 requests/s
h = 0.95
lambda_miss ≈ 5,000 × 0.05 = 250 requests/s
```

After the incident, `h = 0`:

```text
lambda_miss ≈ 5,000 requests/s
```

The source only tolerates 800 reads/s: **no thread/pool increase makes 5,000 reads/s safe**. Throttle traffic hitting the source, shed/fall back within deadlines, curb ingress, or allow verified stale copies where contracts permit.

**Denominator note:** `R(1-h)` estimates **miss requests**, not necessarily SQL QPS. Single-flight, batching, and hits on another tier can lower source calls; retries/refreshes/fan-out can raise them. Measure actual `origin_read_calls_total`.

### 3.3. Little's Law and In-Flight Loaders

During reasonably stable intervals:

\[
L = \lambda W
\]

At `λ = 400` loads/s and mean load time `W = 50ms`:

```text
L ≈ 400 × 0.05 = 20 concurrent loads
```

If the source slows from 50ms to 200ms while arrivals hold steady, average concurrency becomes:

```text
L ≈ 400 × 0.20 = 80 concurrent loads
```

Queues/connection waits push `W` higher still. **Never use Little's Law to justify opening 80 DB connections** when the DB safely tolerates 30 concurrent queries; enforce bulkheads, arrival limits, and backpressure instead.

## 4. Recovery State Machine: Do Not Start Warming the Moment Redis Answers PING

A design can use these states:

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DEGRADED: Cache/source errors exceed threshold
    DEGRADED --> PROBING: Infrastructure signal returns
    PROBING --> WARMING: Correctness & capacity checks pass
    WARMING --> NORMAL: SLOs stable over observation window
    WARMING --> DEGRADED: DB/Redis overload or mismatch
    PROBING --> DEGRADED: Probes fail
    NORMAL --> WARMING: Permitted cold rollout
    DEGRADED --> [*]: Halt service per runbook (if needed)
```

### 4.1. `NORMAL`

- Caffeine/Redis serve normally per designed TTL/invalidation.
- Record baselines: per-tier hit rates, source QPS, p95/p99, DB pool waits, Redis latency, GC, evictions.
- Prepare warm-up controllers/capacity budgets upfront; **never wait until an outage to write unbounded preload scripts**.

### 4.2. `DEGRADED` — Stabilize First

When Redis times out or DB fails:

- Stop or sharply throttle **background warmers/refreshers**.
- Enforce concurrency limits on source load; curb retries.
- Select explicit fail-closed, stale-on-error, or controlled-error paths by data class.
- Prevent unbounded request queues; enforce timeouts/deadlines and admission control.
- Do not reflexively run `FLUSHALL` on Redis or restart all app pods.

### 4.3. `PROBING` — Verify Return Without Pushing Load

Test a controlled handful of requests:

- Redis read/write/TTL/serializer on a **namespaced test key with dedicated TTL**.
- Redis Cluster/Sentinel topology, routing, auth/TLS, and replication mode.
- Source read p95/p99, error rates, DB connection pools, and remaining capacity.
- Current cache payload schema/namespace version.
- Freshness rules, policy revisions, and missed invalidation/event backlogs.

**A successful Redis PING only proves ping responses on one connection path.** It confirms neither readable user-data keys, right TTLs, nor a healthy origin source.

### 4.4. `WARMING` — Ramp Up from Small Loads

- Select **valid hot keys** from pre-incident access data, never full table scans.
- Split budgets between user traffic and warmers.
- Cap QPS, concurrency, and queues; apply jitter/batching.
- Read sources with version/freshness checks to avoid stale overwrites.
- Step up gradually while SLOs, sources, Redis, and correctness stay steady.
- Pause or scale back whenever source pool waits, p99, retries/timeouts, or version mismatches rise.

### 4.5. Back to `NORMAL`

A service transitions back to `NORMAL` only once targets hold **across a reasonable observation window**, not just when a warm job finishes counting keys.

Conditions may include:

```text
Redis health:        reads/writes/latency stable
Source utilization:  below protective thresholds
API p99:             within SLO
Origin QPS:          within budget
Warm working set:    hot subset has sufficient hit rate
Freshness:           zero policy-breaching mismatches
Queues/retries:      not growing continuously
```

Exact numeric thresholds are **workload-specific**; there is no universal "70% hit means incident over."

## 5. Recovery Gates Should Be Metric-Driven, Not Fixed Timers

An illustrative stepped ramp plan:

| Stage | Max Warm Source Reads/s | Condition to Hold/Advance |
| --- | ---: | --- |
| 0 — Stabilize | 0 | Block warmers, cut errors |
| 1 — Canary | 10 | Valid schema/version, low error rate |
| 2 — Low load | 40 | DB/Redis p95/p99 steady |
| 3 — Moderate | 100 | Headroom sufficient, hot-set cache hits rising |
| 4 — Target | 200 | Total source budget unexceeded |
| 5 — Normal | Demand-driven | Retire recovery warm job, retain admission policy |

**Numbers are examples**, not recommended production speeds. If after step 2 origin `pool.wait.p99` climbs or error rates breach limits, step back to 1 or 0; **never blindly double every minute on a schedule**.

### 5.1. Stop Conditions (Kill Switch)

Warm-up needs an explicit kill switch/feature flag, e.g.:

```text
cache.recovery.warmup.enabled = false
```

Transition back to `DEGRADED` when:

- Source timeouts/5xx/connection waits exceed budget.
- Redis reconnect flaps, pending commands, or memory/evictions spike.
- API p99 breaches SLO due to warm-up.
- Version/serializer mismatches or invalidation lag make keys untrustworthy.
- Source circuit breakers open or release/canary health turns abnormal.

**A kill switch must stop submitting new tasks**, while running tasks need deadlines/cancellations; flipping a flag does not automatically cancel a million already-queued futures.

### 5.2. Hysteresis Prevents Rapid State Oscillations

Never oscillate `DEGRADED → NORMAL → DEGRADED` on a couple of health probes. Use:

- Sufficiently long observation windows.
- Asymmetric entry/exit thresholds (hysteresis).
- Minimum sample/success counts.
- Cooldowns before raising warm budgets.
- Rate limits on budget changes.

Hysteresis filters noise yet **does not replace hard load limits**. If the source is already saturated, stop warming immediately rather than waiting out a timer just to satisfy a state machine.

## 6. Inventory Trustworthiness Before Refilling Data

Post-outage caches may hold data that is:

1. **Valid and fresh:** matching schema, version, and TTL per policy.
2. **Past soft TTL yet within hard bound:** eligible for stale serving in approved classes.
3. **Expired or old version:** must refresh/evict.
4. **Undecodable:** serializer/schema mismatch; isolate/discard key.
5. **Unverifiable:** never promote to fresh just because Redis returned it.

### 6.1. Freshness Differs from Integrity and Access Control

A payload with a valid CRC can still carry **stale price v7** when the DB already committed v8. A permission cache entry `ALLOW` with remaining TTL cannot be trusted if permissions were revoked simply because Redis came back up.

For access permissions, financial transactions, inventory, or quotas, enforce **source versions, revisions/epochs, or authoritative reads** per contract; stale-on-error is never the default fallback.

### 6.2. Redis Persistence Is Not a Business Snapshot

Redis RDB/AOF/replication restores data on its own schedule; a Redis snapshot can miss recent keys or invalidations. Never infer:

```text
Redis PING = OK
Redis key = exists
=> Cached decision/value is current
```

Verify schema version, timestamps/cache age, source revision, or a valid freshness criterion before putting old keys back into service.

### 6.3. Read Paths Must Know Which Tier Is Source of Truth

Redis and Caffeine are **copies**, never silently promoted to authoritative truth when the DB fails. If production serves bounded stale data during outages, enforce hard ages, stale markers, and per-resource/action policies.

## 7. Picking the Working Set: Warm the Right Keys, Not All Keys

Do not reload 50 million entries when 95% of traffic hits 20,000 keys.

### 7.1. Identify Hot Keys Using Evidence

Recommended sources:

- Pre-incident Top-K access counters/telemetry.
- Keys with high frequency in recent windows.
- Stable popular catalogs/queries.
- Data dependencies required by critical post-restart flows.
- Keys serving real active tenants/features rather than anomalous one-off spikes.

Never place raw user IDs or secrets in high-cardinality metrics; if hot-key lists contain sensitive identifiers, store them with appropriate ACLs and retention.

### 7.2. Priority Tiers

| Priority | Data Type | Appropriate Warm Strategy |
| --- | --- | --- |
| P0 | Keys for critical flows, known source/version | Controlled warm, security-policy compliant |
| P1 | Hot read-only reference data | Warm via source reads, moderate batches |
| P2 | Valid top search/card/list DTOs | Warm only if keys/params are stable |
| P3 | Rarely accessed / one-hit keys | Do not warm; let live requests lazy-load |
| Special | Permissions, inventory, payment balances | Usually skip background ALLOW warms or require authoritative verification |

### 7.3. Hotness Does Not Imply Permission to Use Data

A super-hot key deleted or revoked during the outage must not be restored from an old snapshot. Warm jobs must verify:

- Canonical key/scope and tenant/locale.
- Serializer/schema version.
- Content version/ACL policy and TTL.
- Authoritative source reads; never use stale cache hits as sources to "warm" bad copies.
- Never warm `NOT_FOUND` negative entries from DB errors as true absences.

### 7.4. Warm-on-Demand and Prewarm Complement Each Other

- **Prewarm:** fills a hot subset ahead of or during traffic ramps under its own budget.
- **On-demand fill:** live misses trigger loaders through single-flight + bulkheads.
- **Staged warm:** do P0, observe, then P1/P2; avoid chasing the whole working set immediately.

Prewarming only pays off when **reuse frequency is high enough** to justify source read and cache write costs. For highly parameterized unique queries, prewarming slows down the DB while barely lifting hit rates.

## 8. Calculating the Origin Budget for Recovery

Suppose benchmarks show the DB safely handles `800 reads/s` within p99 and CPU targets. Currently:

```text
Origin sustainable capacity:               800 reads/s
Mandatory uncached path load:              100 reads/s
Accepted live request cache-miss load:     300 reads/s
Headroom reserved for bursts/failures:     150 reads/s
-------------------------------------------------------
Preliminary max warm-up budget:            250 reads/s
```

\[
B_{\text{warm}} =
\max\left(0,\ C_{\text{source}} - R_{\text{direct}}
 - R_{\text{live misses}} - R_{\text{reserve}}\right)
\]

Here `C_source` is **capacity verified at target latency/CPU**, not connection pool size or a one-time peak from a short benchmark.

### 8.1. Budgets Are Dynamic, Not Static Forever

As source p99 climbs, safe capacity shrinks; as traffic surges, `R_live misses` rises. Recovery controllers must prioritize live requests, and **warm budgets must drop before user traffic fights over DB pools**.

An illustrative control rule:

```text
If source_error_rate > error_budget
   or origin_pool_wait_p99 > threshold
   or API_p99 > SLO:
      warm_budget = 0 or lower immediately

If metrics stay stable over sufficient window:
      step up warm_budget slightly
```

Never deploy an untested automatic control loop straight to production; enforce hard caps, hysteresis, controller decision audits, and manual overrides.

### 8.2. Budgets Must Cover the Entire Cluster

With 12 pods each setting `warm QPS = 100`:

```text
12 × 100 = 1,200 warm reads/s
```

Already exceeding the 800 DB capacity **before counting live user traffic**. Allocate budgets via:

- Cluster-wide rate limiters/leased quotas when hard upper bounds are needed.
- Fixed per-pod slots sized by **maximum replicas**, not just current count.
- A single warm-up coordinator partitioning keys and dispatching bounded batches.
- Source-side admission control rejecting clients exceeding commitments.

Per-pod limits help yet **are not global limits**. If autoscalers change replica counts mid-recovery, total source load can jump suddenly.

### 8.3. Rate Limits Differ from Concurrency Limits

A `200 reads/s` cap can still produce 200 concurrent requests in a short burst. A `20 concurrent loads` cap can produce 2,000 reads/s if each load finishes in 10ms.

Combine all of:

1. **Rate/burst budget** (token bucket/leaky bucket).
2. **Concurrent in-flight budget** (semaphore/bulkhead).
3. **Queue capacity** and **maximum wait**.
4. **Deadlines** on source calls.
5. **Retry budgets**.

Example:

```text
Warm QPS:        <= 100 source calls/s
Warm burst:      <= 10 requests
Warm inflight:   <= 8
Warm queue:      <= 32
Source deadline: 150 ms
Retries:         <= 1, backoff with jitter
```

Numbers illustrate budget structure only, not production configs.

## 9. How Token Buckets, Semaphores, and Bounded Queues Work Together

```mermaid
flowchart TD
    C[Warm candidate] --> D{Valid dedup / version?}
    D -- No --> SKIP[Skip]
    D -- Yes --> RATE{Token bucket has quota?}
    RATE -- No --> WAIT[Retry with deadline / different priority]
    RATE -- Yes --> PERMIT{Bulkhead has permit?}
    PERMIT -- No --> WAIT
    PERMIT -- Yes --> Q{Bounded executor accepts task?}
    Q -- No --> RET[Release permit, metric reject, retry later]
    Q -- Yes --> SRC[Source load with timeout]
    SRC --> CHECK{Version / freshness still valid?}
    CHECK -- No --> DROP[Do not write stale; controlled retry]
    CHECK -- Yes --> CACHE[Cache fill / TTL]
    CACHE --> RELEASE[Release permit]
    DROP --> RELEASE
```

**Implementation order may vary**; what matters is never holding permits indefinitely inside queues and not wasting tokens on rejected tasks. Holding permits from enqueue time is also viable if waiting tasks count inside the budget; acquiring permits only on execution still requires a bounded executor queue.

### 9.1. Token Bucket

A token bucket defines:

- `rate`: tokens refilled per second;
- `capacity`: max tokens held to permit bursts;
- each source read consumes one token per definition.

**Never rely on an `AtomicInteger` reset every second across multiple JVMs for a global QPS bound.** Clock skew, races, and retries exceed caps. For hard cluster-wide source budgets, use an atomic distributed limiter, leases, or admission control at the DB/gateway.

### 9.2. Semaphores/Bulkheads

A semaphore `N` caps concurrent loaders inside the guarded zone. It does not speed up SQL; it stops cache-miss storms from consuming excessive DB connections.

If `N = 8` across 10 independent pods configured identically, the cluster can still run `80` concurrent loads. Factor in total capacity and all other code paths hitting the DB.

### 9.3. Bounded Queues

A `LinkedBlockingQueue` without a capacity argument can buffer massive numbers of tasks. Queued tasks pin keys, request contexts, futures, and buffers; JVMs can OOM **even though Caffeine caches have `maximumSize`**.

Prefer bounded queues, metered rejections, and deadline-bound retries. `CallerRunsPolicy` turns HTTP request threads into warm loaders if warm submissions come from request threads—usually bad for API p99.

### 9.4. Per-Key Single-Flight

`Caffeine.Cache.get(key, mappingFunction)` or `LoadingCache` coordinates same-key loads inside one cache instance, avoiding duplicate hot-key loads. Yet:

- Does not cap 10,000 **distinct keys** missing together.
- Does not single-flight across 12 separate JVMs.
- Redis/distributed coordination requires lock leases, timeouts, and version/fencing.
- Failing loaders must never cache `ERROR` as valid values.

**Per-key single-flight pairs with global bulkheads** rather than replacing them.

## 10. Priority Allocation: Users First, Warmers Second

During recovery, two classes compete:

| Class | Goal | Priority Under Source Scarcity |
| --- | --- | --- |
| Foreground live miss | Answer waiting request | Higher, still subject to deadlines/bulkheads |
| Background warm | Improve future hit rate | Lower; can pause/reject |
| Background refresh | Refresh near-expiry entries | Freshness-contract dependent; usually separate quota |
| Batch/report/ETL | Internal jobs | Dedicated budget, must not bypass source gates |

Example source budget split:

```text
Total source read budget:    800 calls/s
Expected foreground/other:   450 calls/s
Reserve:                     150 calls/s
Max warm:                    200 calls/s
```

If foreground climbs to 650 calls/s, **warm drops to 0** (preserving the reserve) rather than letting both fight for connections.

### 10.1. Enforce Controls at the Source to Prevent Bypasses

A rate-limited `WarmupService` fails to protect the source if:

- Another request miss loader calls the repository directly.
- Batch jobs query the DB bypassing the source gate.
- Rejected tasks retry against a separate unrestricted HTTP endpoint.
- Scaling pods raises total QPS.

Build a **shared per-dependency source admission/bulkhead** or mandatory facade so foreground/refresh/warm all share budgets; the source DB should still keep its own pool/queue/timeout safeguards.

### 10.2. Should `429`/`503` Be Returned?

When load cannot finish within deadlines:

- `429 Too Many Requests` suits client-specific rate limiting.
- `503 Service Unavailable` suits temporary overload.
- `Retry-After` helps clients perform controlled retries when HTTP semantics fit.

Never apply one error code blindly to everything; match your API contract. More importantly: **client retries need backoff/jitter** and must never form infinite loops or retry storms.

### 10.3. Never Serve Stale Data as an Unconditional Load-Shedding Shortcut

A public product catalog may accept a few seconds of staleness if agreed upon. Yet revoked permissions, checkout inventory, balances, or finalized prices **must never serve stale just for availability**. Fail-open/fail-closed policies must be explicit per resource/action.

## 11. TTL Jitter Prevents Post-Warm Synchronized Expiry

Prewarming 100,000 keys together with an exact `300s` TTL can cause them to **expire simultaneously 5 minutes later**, triggering a second stampede.

Common solution: stagger expirations:

\[
TTL_{\text{key}} = TTL_{\text{base}} + J
\]

where `J` is random or key-hashed jitter within permitted bounds.

### 11.1. Example

```text
base TTL    = 300s
jitter      = uniform [-30s, +30s]
effective   = 270..330s
```

**Correctness warning:** if 300s is a **hard freshness upper bound**, pushing TTL to 330s **violates the contract**. Use subtractive jitter that only **shortens** hard TTLs:

```text
hard max    = 300s
jitter      = uniform [0s, 45s]
effective   = 300s - jitter  (255..300s)
```

For highly sensitive or lease/versioned data, choose TTLs per their consistency rules rather than merely load smoothing.

### 11.2. Redis TTL and Caffeine TTL Differ

- Redis `EXPIRE`/`SET EX` sets key TTL; Redis expires via server clocks/semantics.
- Caffeine `expireAfterWrite`/`Expiry` follows local policy; Caffeine supports variable expiry when needed.
- `expireAfterAccess` extends lifetimes on hits, **unsuitable as a hard upper bound** for data needing freshness.

Never silently assume L1 and L2 TTLs combine into one upper bound. L1 can outlive Redis; invalidation/versioning must cover both tiers.

### 11.3. Do Not Confuse TTL Jitter with Retry Backoff

TTL jitter spreads out **cache key expirations**. Retry backoff/jitter spreads out **post-error retries**. Recovering systems often need both, yet each affects load differently.

## 12. Hot-Key Recovery: One Key, Many Readers

```mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant C as Local Caffeine
    participant G as Loader gate
    participant DB as Source
    R1->>C: get(P42)
    R2->>C: get(P42)
    C->>G: load(P42) once if provider coalesces
    G->>DB: SELECT P42
    DB-->>G: P42 v8
    G-->>C: P42 v8
    C-->>R1: v8
    C-->>R2: v8
```

On **one instance** with a cache/loader API supporting atomic per-key computation, only one loader runs per key while callers wait. However:

1. Across multiple JVMs, each L1 can miss concurrently.
2. Across distinct keys, concurrency still climbs.
3. Slow loaders tie up waiting request threads.
4. If loaders return old versions post-invalidation, single-flight does not fix consistency.

### 12.1. Distributed Locks When Genuinely Needed

Multi-JVM clusters can use Redis lock leases with unique tokens and timeouts to curb duplicate warming:

```text
SET warm-lock:{P42} <unique-token> NX PX <lease-ms>
```

However:

- **A lease holder can expire while still running.**
- Delete locks only if the token still matches (atomic compare-and-delete); never blind `DEL`.
- Locks do not guarantee version-accurate fills: enforce `sourceVersion`/fencing checks.
- Redis outages render distributed locks unavailable; never turn lock failures into source stampedes.
- Never hold locks too long or wait infinitely on requests.

In many systems, **bounded duplicate work** across a handful of JVMs + a bulkheaded source is simpler and safer than hard-to-prove distributed locks.

### 12.2. Per-Key Limiters and Global Limiters

```text
Per-key single-flight:
  P42 gets 100 requests → coalesce duplicate loads

Global concurrency:
  P01..P99 get 99 requests → total loaders <= 8

Global rate limit:
  Never exceed N source calls/s, even when loaders finish fast
```

For stable recovery, address all three dimensions instead of merely adding `sync=true` to Spring Cache.

## 13. Versioned Fills: Avoiding Caching Old Data Post-Invalidation

Timeline:

```text
t1  Warmer reads P42 v7 from source / replica
t2  Writer commits P42 v8 and invalidates cache
t3  Warmer PUTs P42 v7 into Redis
t4  New requests read v7 from cache
```

This is **stale fill/resurrection**. It happens even when keys were properly evicted post-commit and warmers ran "normally."

### 13.1. Embedding Versions in Payloads

```java
record VersionedValue<V>(
    long sourceVersion,
    V value,
    java.time.Instant loadedAt
) {}
```

Versioned cache entries enable comparisons. Yet **simply tagging payloads with versions does not prevent stale writes**; all write paths must reject overwriting newer versions or minimum known versions.

### 13.2. Conditional Redis Writes Must Be Atomic

An example algorithm:

```text
cachePutIfNewer(key, version, value, ttl):
    currentVersion = READ version
    if currentVersion != null and currentVersion > version:
        return REJECT_OLD
    WRITE version, value, TTL atomically
    return ACCEPT
```

Running `GET` and `SET` as two separate Redis commands lets another writer interleave. In Redis, use **Lua scripts/transactions or suitable atomic designs** on the same shard/key; in Redis Cluster, honor hash slots when touching multiple keys.

### 13.3. What If Eviction Wipes the Version Too?

A tricky edge case:

```text
Cache v8 evicted
Warmer v7 arrives late
No v8 left to compare against
→ cachePutIfNewer may accept v7
```

Thus you sometimes need **min-source-version/generation tokens** with higher durability than data entries, or read authoritative revisions before filling. You cannot rely solely on "highest version currently in cache" when caches can drop entries.

### 13.4. Invalidation Events Can Arrive Late

An `INVALIDATE P42 v8` event may arrive after a v9 cache PUT. Consumers must not blindly delete or downgrade valid newer data when schema/event semantics allow version comparisons; use event IDs, monotonic policies, and idempotent reconciliation.

### 13.5. Versions Must Match the Entire Representation

A product DTO combining prices, translations, and categories cannot rely solely on the product table's version if prices/translations change independently. Versions must cover the **entire dependency set** of the representation; otherwise warm entries carry "valid versions" with stale bodies.

## 14. Redis Returns: Verify Topology, TTL, Keyspace, and Source Truth

### 14.1. Never Auto-Flush

Post-failover Redis keyspaces may remain partially accurate; wiping all keys forces every service cold together. Before deleting:

- Identify which namespaces/schema versions are genuinely bad.
- Sample-check Redis TTLs/ages/versions against sources.
- Check replica lag, failover promotions, and write-loss windows.
- Pick a new namespace generation or scoped deletes if needed.
- Build a source capacity plan for post-invalidation misses.

**Never run `FLUSHALL` on shared Redis as a default recovery step.** It impacts unrelated applications and cache regions.

### 14.2. Cache Schema Migrations

Post-deployment, JSON/serializers may change:

```text
old cache key: productView:v2:tenantA:P42
new cache key: productView:v3:tenantA:P42
```

A new namespace version prevents misreading old payloads on incompatible migrations, while creating a **cold namespace**. Throttle warming and budget memory for both v2/v3 during overlap; never auto-delete the old namespace if rollbacks still need it.

### 14.3. Redis Command Pipelining Does Not Make Source Reads Free

When warming Redis from DB, pipelining `SET`s cuts network round trips, yet:

- Redis still executes each command.
- Client buffers and Redis input/output buffers grow if batches are huge.
- Pipelines do not form all-or-nothing transactions.
- Mid-batch failovers produce **partial successes/unknown outcomes**.
- Redis Cluster slot routing can split batches across nodes.

Cap batch sizes, bytes/batch, and timeouts; instrument actual successful fills rather than assuming whole batches succeeded on submission.

### 14.4. Redis Key Scans Are Not Reliable Warm Sources

Redis `SCAN` iterates keyspaces via incremental cursors, yet **is not a consistent snapshot of the data source**, can yield duplicates as keys mutate, and never recovers already-lost keys. Warming via `SCAN` suits cache maintenance/auditing, not replacing hot-key lists from telemetry/sources.

### 14.5. Redis Health and Access Modes

Inspect:

- Credentials/TLS, connection errors, and client timeouts.
- Sentinel/Cluster endpoints, primary/replica roles, and failover states.
- Replication lag if reads hit replicas.
- Memory, `maxmemory-policy`, `evicted_keys`, connected clients, pending commands.
- `used_memory_rss`/fragmentation and command p99.
- Test-write a **namespaced test key with TTL** and verify reads/expiration in authorized environments.

**Never run health probes writing test keys to production every millisecond**; probes consume Redis capacity and distort metrics.

## 15. Local Caffeine Warming After Rolling Restarts

Caffeine caches belong to **individual JVMs**, so 12 JVM restarts create 12 separate copies of hot data.

### 15.1. Stagger Rollouts

Instead of restarting 12/12 pods at once:

1. Keep enough old pods serving traffic.
2. Start a few new pods taking low initial traffic.
3. Warm a P0 hot subset within quota.
4. Verify p99, GC, and source QPS.
5. Ramp traffic onto new pods gradually.
6. Continue rollout respecting deployment surge/unavailable caps.

**Ramping traffic does not depend solely on cache hit rates**; pods must satisfy liveness/readiness and source budgets.

### 15.2. L1 Cache Must Not Be Staler Than Contract

Redis L2 with 30s TTL paired with Caffeine L1 at `expireAfterWrite(5m)` can serve old bodies long after invalidation unless fan-out/events/versions enforce coherence. Warming L1 from Redis is valid only when L2 payloads are properly validated.

### 15.3. Curbing Hot-Key Duplication

If 12 pods each warm 20,000 keys:

```text
12 × 20,000 = 240,000 warm attempts
```

Instead of having every pod hit DB:

- Warm Redis L2 within quota first, letting L1 populate from L2 on live traffic.
- Shard key ownership across pods if local prewarming is necessary.
- Warm only a top subset per pod.
- Add startup jitter across pods.
- Prevent too many pods from entering warm state simultaneously.

All approaches must uphold source truth and invalidation contracts; never copy a stale Redis snapshot into L1 just because L2 "is already warm."

## 16. Spring Boot: Building a Bounded Warm-Up Coordinator

**Example goal** is illustrating a testable structure:

- Warm-up runs only when the recovery controller permits.
- Never blocks HTTP request threads with loops warming thousands of keys.
- Uses an executor with bounded queue, in-flight caps, and rate budgets.
- Rejects tasks or requeues with backoff instead of hot-loop retrying.
- Uses **trusted source reads + version-aware cache fills**, never reading stale snapshots and overwriting.
- Includes a kill switch, metrics, and clean lifecycle shutdown.

No single `@Cacheable` annotation provides all of these properties out of the box.

### 16.1. Dedicated Warm-Up Executor Config

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
class CacheRecoveryConfiguration {
    @Bean(destroyMethod = "shutdown")
    ThreadPoolExecutor cacheWarmExecutor() {
        return new ThreadPoolExecutor(
            2, 4, 30L, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());
    }
}
```

This executor permits at most **4 active workers** and **32 waiting tasks** per config. That does not mean the source is capped at 4 operations cluster-wide. A separate executor keeps refresh queues from starving business pools.

In production, add:

- Named `ThreadFactory` for clear thread dumps.
- Task metrics: queued/active/rejected/wait duration.
- Graceful shutdown with deadlines, `awaitTermination`, and `shutdownNow` fallback.
- Error handlers and tracing avoiding sensitive keys/payloads.
- Commit/version boundaries and source timeouts.

### 16.2. Application Contracts

```java
import java.util.Optional;

record WarmKey(String tenantId, String productId) {}

record ProductSnapshot(
    long sourceVersion,
    ProductView view) {}

interface HotKeyQueue {
    // Poll one candidate from a finite, prioritized queue.
    Optional<WarmKey> poll();

    // Requeue with backoff and max attempts, avoiding hot retry loops.
    void retryLater(WarmKey key);
}

interface WarmSource {
    // Timeout/fail-fast; read from source permitted for required consistency.
    ProductSnapshot readTrusted(WarmKey key);
}

interface VersionedCacheWriter {
    // Write only when sourceVersion/generation is valid.
    // Redis implementations must ensure atomic compare/write.
    boolean putIfCurrent(WarmKey key, ProductSnapshot snapshot);
}

interface RecoveryRateBudget {
    // Budget shared at cluster/source level, not just per-JVM.
    boolean tryConsumeToken();
}
```

These interfaces/records are **application-defined types**, not built-in Spring/Caffeine/Redis classes. They clarify boundary contracts for unit/integration tests.

### 16.3. Scheduler That Never Warms Infinitely

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
final class ControlledWarmupCoordinator {
    private final HotKeyQueue keys;
    private final WarmSource source;
    private final VersionedCacheWriter cache;
    private final RecoveryRateBudget rateBudget;
    private final ThreadPoolExecutor executor;

    private final Semaphore permits = new Semaphore(4);
    private final Set<WarmKey> inFlight = ConcurrentHashMap.newKeySet();
    private final AtomicBoolean enabled = new AtomicBoolean(false);

    ControlledWarmupCoordinator(
            HotKeyQueue keys,
            WarmSource source,
            VersionedCacheWriter cache,
            RecoveryRateBudget rateBudget,
            ThreadPoolExecutor cacheWarmExecutor) {
        this.keys = keys;
        this.source = source;
        this.cache = cache;
        this.rateBudget = rateBudget;
        this.executor = cacheWarmExecutor;
    }

    // Recovery controller toggles via an authenticated admin path.
    void setEnabled(boolean value) {
        enabled.set(value);
    }

    @Scheduled(fixedDelay = 250)
    public void scheduleNextSmallBatch() {
        if (!enabled.get()) {
            return;
        }

        for (int i = 0; i < 4; i++) {
            if (!permits.tryAcquire()) {
                return;
            }

            var next = keys.poll();
            if (next.isEmpty()) {
                permits.release();
                return;
            }

            WarmKey key = next.get();
            if (!inFlight.add(key)) {
                permits.release();
                continue;  // Same key already being warmed.
            }

            if (!rateBudget.tryConsumeToken()) {
                inFlight.remove(key);
                permits.release();
                keys.retryLater(key);
                return;
            }

            try {
                executor.execute(() -> {
                    try {
                        if (!enabled.get()) {
                            return;
                        }
                        ProductSnapshot snapshot = source.readTrusted(key);
                        if (snapshot != null) {
                            cache.putIfCurrent(key, snapshot);
                        }
                    } catch (Exception ex) {
                        // Metrics/logs classify cause;
                        // never hide exceptions as NOT_FOUND.
                        keys.retryLater(key);
                    } finally {
                        inFlight.remove(key);
                        permits.release();
                    }
                });
            } catch (RejectedExecutionException rejected) {
                inFlight.remove(key);
                permits.release();
                keys.retryLater(key);
                // Metric: warm_rejected_total++
                return;
            }
        }
    }
}
```

### 16.4. Reading the Example Within Proper Scope

This is a **skeletal coordinator illustrating boundaries**, not copy-paste production code:

1. **Rate budget** must be genuinely implemented with needed cluster-wide semantics; an interface alone does not guarantee global QPS.
2. `HotKeyQueue.retryLater` must support delayed retries, dedup, upper bounds, retry limits, and poison-key quarantine—never infinite immediate requeueing.
3. `WarmSource.readTrusted` needs deadlines, security/sourceVersion checks, and a shared bulkhead if sharing the DB with other clients.
4. `VersionedCacheWriter` must run atomic version checks or authoritative generation checks.
5. `setEnabled(false)` stops new submissions and lets unstarted tasks exit; it does not cancel running I/O. Add real cancellation/timeouts.
6. A token is consumed before submission; on task rejection, this sample **does not refund tokens**. That is conservative for rate limits while slightly slowing warms; refunds must be atomic and non-double-spendable.
7. `permits` are held from before enqueue until task completion, thus bounding **total accepted unfinished tasks**, not just active source calls. Use a separate source semaphore if higher concurrency with bounded queues is needed.
8. If `HotKeyQueue.poll()` or `rateBudget.tryConsumeToken()` throws before `executor.execute`, production code needs `try/finally` releasing permits/`inFlight` and safely requeueing. Add this in production and unit-test error paths; **never assume the sketch handles every exceptional path**.
9. Across replicas, each needs coordinated recovery control; local `enabled` is not cluster-wide.

### 16.5. Why Never Warm Inside `@PostConstruct`?

Code to avoid:

```java
@PostConstruct
public void init() {
    for (String id : repository.findEveryId()) {
        expensiveLoadAndCache(id);
    }
}
```

It can:

- Block Spring context startup or stall rollouts.
- Send 12 instances querying DB simultaneously on autoscale.
- Lack any kill switch when the database slows down.
- Load every key instead of the hot set.
- Muddy app liveness/readiness and cause crash-restart loops worsening incidents.

If warming right when ready is needed, use `ApplicationReadyEvent`/schedulers **to kick off controlled async processing**, never running blocking warm loops on the event-publishing thread. Base API readiness on **capacity to serve requests per policy**, not demanding "100% full cache" to be healthy.

## 17. Distinguishing Readiness, Liveness, and Warm Progress

### 17.1. Liveness

Liveness answers: is the process alive, are event loops/core threads progressing? Never tie liveness to a Redis key or transient DB latency causing orchestrators to kill pods and make caches even colder.

### 17.2. Readiness

Readiness answers: can the instance take traffic and satisfy its **contract**? If endpoints can return valid results within acceptable latency while Caffeine is cold, do not wait for prewarming. If a service cannot verify access permissions while the policy source is down, readiness may reflect degraded capacity.

Design by system:

| Condition | Liveness | Readiness |
| --- | --- | --- |
| Empty Caffeine after restart | Usually unaffected | Ready if source gate has capacity |
| Redis timing out | Process alive | Depends on fallback/capacity/correctness |
| DB pool completely saturated | Process may be alive | May go unready or shed partial traffic |
| Warm progress only 10% | Process alive | Do not mark unready by default |
| Serializer/schema mismatch breaking correctness | Process alive | May need unready/fail-closed |

### 17.3. Never Use Restarts as Automatic Cache Recovery

If pods restart continuously while Redis is unrecovered, warm Caffeine L1s get wiped and source misses multiply. Configure health probes and rollout policies to avoid **restart storms**; keep a subset of pods serving valid cached data per policy.

## 18. Stale-While-Revalidate and Stale-If-Error During Recovery

A two-milestone model:

```text
write at t0
soft freshness deadline: t0 + 30s
hard stale deadline:     t0 + 90s
```

Between 30s and 90s, the system may return stale **strictly for permitted data classes** while refreshing in the background within quota. After 90s, entries must not be returned even if the source fails.

### 18.1. Data Classes to Separate

| Data | Serve Stale During Outage? | Conditions |
| --- | --- | --- |
| Public product catalog | Possibly | Hard age, no violated display contract |
| Non-personal thumbnails/previews | Possibly | Version/etag and proper hard TTL |
| Translations/editorial content | Possibly | Delayed publication acceptable |
| Access permissions/ACLs | Usually no for old ALLOWs | Online revisions/enforcement per security SLA |
| Checkout/payment prices | Never use stale as execution price | Source checks or transaction guards |
| Balances/quotas/inventory to commit | No | Atomic source decisions |
| Public search results | Possibly | Freshness warnings, age limits |

**Never use the phrase "stale-if-error" to legitimize masking security bugs.** Stale must be a measurable state with hard ages, never mixed into normal cache hits.

### 18.2. Soft Expiry Does Not Replace Hard Expiry

Caffeine `refreshAfterWrite` triggers reloads when aged entries are accessed, yet refresh failures can keep old values serving per policy. When business sets hard stale bounds, enforce an **independent hard ceiling**, such as an appropriate `expireAfterWrite` plus `loadedAt`/`sourceVersion` metadata.

### 18.3. Make Responses Distinguishable

If clients need to know data is delayed, design explicit response/header/telemetry contracts:

```text
cache_result = STALE_WITHIN_BUDGET
source_version = 42
loaded_at = 2026-12-05T02:10:00Z
age_ms = 45000
```

Metadata is illustrative; never leak internal keys or sensitive info in public responses. Never invent a non-standard HTTP header assuming CDNs treat it like `Warning`/HTTP caching semantics.

## 19. Negative Caching and Source Errors During Recovery

A cache-aside loader must distinguish:

```text
FOUND(value)
NOT_FOUND (source confirms absence)
TEMPORARY_ERROR (DB/Redis timeout)
PERMISSION_DENIED (permission source decision)
INDETERMINATE (unable to verify permissions)
```

**Never convert `TEMPORARY_ERROR` into `NOT_FOUND` and cache it for 10 minutes.** While the DB is unreachable, thousands of keys would get wrongly "negative-cached" and keep failing long after source recovery.

### 19.1. TTL for `NOT_FOUND`

Valid `NOT_FOUND`s may be cached briefly to reduce repeated queries for non-existent IDs. Still:

- Invalidate when new resources are created.
- TTL must not exceed acceptable creation-to-read visibility delay.
- Deserialize/timeout errors are not genuine absences.
- Keys must include tenant/locale/authorization contexts if answers depend on them.

### 19.2. Why Not Prewarm Negative Keys?

Re-warming old "not found" lists after an outage resurrects obsolete absences, especially when records are frequently created/deleted. Warm negative caches only with **specific use cases, source verification, and tiny TTLs**, never as default hot-set members.

## 20. Circuit Breakers and Warmers Must Not Fight Each Other

When the source slows down, circuit breakers open to pause failing calls. If recovery warmers keep firing separate probes or retries, they can:

- Deny the source time to recover.
- Cause spikes when breakers enter HALF_OPEN.
- Consume all permitted probes, locking out live users.
- Mask real problems with "warm finished" metrics while live requests fail.

### 20.1. Reserve Probe Quotas

During `HALF_OPEN`, with small probe counts and timeouts, prioritize live paths. Warmers should usually **pause** while source breakers are not stably closed.

### 20.2. Recovery Control Cannot Watch Only One Breaker

Separate breakers may exist for Redis, databases, and external APIs. A closed Redis breaker does not mean the DB breaker is closed too. Warm jobs reading DB to fill Redis must respect the **weakest link** along the path.

### 20.3. Retry Budgets and Amplification

Suppose 1,000 misses/s and each layer retries 3 times:

```text
App loader retries 3 attempts
HTTP client retries 3 attempts per app attempt
Up to ~9 downstream calls / one request (under described semantics)
=> 9,000 downstream calls/s
```

Not every retry policy multiplies cleanly by 9 due to short-circuiting and early successes, yet the model proves **nested retries are dangerous**. Pick one layer responsible for retries and bound attempts/backoff/deadlines end-to-end.

## 21. Where to Warm From When the Primary Source Is Unavailable?

Never silently treat old Redis caches as canonical data. Options:

1. **Healthy source DB/authoritative API:** load fresh/versioned snapshots with rate limits.
2. **Read replica meeting SLA consistency:** usable for non-critical cached views; account for lag on recent writes/invalidations.
3. **Trusted precomputed snapshot:** only with proper schemas/versions/timestamps, scopes, cryptographic integrity, and approved stale contracts.
4. **Persisted Redis keyspace:** reuse still-valid keys rather than assuming all keys are fresh.
5. **No trusted source:** pause warming and return degraded/errors or serve stale **strictly within approved scope**.

### 21.1. External Snapshots: Validate Before Importing

When warming from an existing snapshot:

- Verify snapshot version and capture timestamp.
- Map to current schemas/serializers.
- Never import revoked keys or changed tenant scopes.
- Reconcile with writes/invalidations occurring after the snapshot.
- Cap import QPS, bytes/s, and memory peaks.
- Set TTLs reflecting **actual data age**, never resetting age to "just updated" merely because it was imported.

### 21.2. Do Not Reset Freshness via COPY

```text
Product P42 v7 last updated at source: t0
Warmed from v7 snapshot at:           t0 + 20 minutes
Written to Redis with 30-min TTL from import time
```

If freshness contracts permit at most 5 minutes since source update, this TTL reset is **wrong**. `loadedAt` and `sourceUpdatedAt` serve distinct roles; warm imports are not freshly refreshed source data.

## 22. Observability: Warm Progress Does Not Equal System Health

### 22.1. Inspect the Right Layer

| Layer | Signals | Why It Matters |
| --- | --- | --- |
| API/ingress | Accepted/rejected RPS, p50/p95/p99, 5xx, timeouts | User impact |
| Caffeine L1 | Hits/misses, load success/fail, estimated size, evictions | How warm L1 is and heap pressure |
| Redis L2 client | Command p95/p99, timeouts, reconnects, pool waits, pending commands | UP Redis may still perform poorly |
| Redis server | CPU, `used_memory`/RSS, evictions, connected clients, replica lag | Detect overloaded clusters/shards |
| Source DB/API | QPS, query p99, DB pool waits, active queries, errors | Are source budgets holding? |
| Warm controller | State, QPS budget, in-flight, queue depth, rejections | Is recovery overrunning? |
| Hot set | Selected keys, attempted, verified fills, actual hits | Is warming paying off? |
| Retries/circuits | Retry attempts, breaker state, fallbacks, rejected calls | Detect load amplification |
| Consistency | Source/cache version mismatches, stale served, invalidation lag | Avoid "fast yet wrong" |
| Deployment | Warming pods, readiness, cold-start duration, restarts | Prevent rollouts from causing stampedes |

### 22.2. Suggested Metrics

```text
cache_recovery_state{service,cluster}
cache_recovery_transitions_total{from,to,reason}
cache_warm_budget_calls_per_second{dependency}
cache_warm_candidate_total{tier,priority}
cache_warm_attempt_total{tier,outcome}
cache_warm_verified_fill_total{tier}
cache_warm_skipped_total{reason}
cache_warm_inflight{dependency}
cache_warm_queue_depth{executor}
cache_warm_rejected_total{reason}
cache_warm_duration_seconds{phase}
cache_warm_key_load_duration_seconds{source}
cache_warm_source_calls_total{result}
cache_warm_source_bytes_total{source}
cache_source_bulkhead_rejected_total{dependency}
cache_singleflight_waiters{tier}
cache_lookup_total{cache_name,tier,result}
cache_eviction_total{cache_name,cause}
cache_stale_response_total{data_class}
cache_version_mismatch_total{data_class}
redis_command_duration_seconds{operation}
redis_reconnect_total{result}
origin_read_calls_total{dependency,reason}
origin_read_duration_seconds{dependency}
api_request_duration_seconds{route}
```

These are **suggested metric names to instrument**, not automatically emitted by Spring, Caffeine, Redis, or Micrometer. `route` must be a route template; **never** place raw cache keys, product IDs, individual tenant IDs, access tokens, or free-form exception messages in metric labels.

### 22.3. Warm Completion Ratios Have Multiple Denominators

```text
Hot candidates selected:     20,000
Attempted:                   15,000
Successfully fetched:        14,500
Verified fills:              14,200
Actually used after fill:     8,000
```

Corresponding ratios:

```text
Attempt rate       = 15,000 / 20,000 = 75%
Verified fill rate = 14,200 / 20,000 = 71%
Usefulness rate    =  8,000 / 14,200 ≈ 56.3%
```

**Warm verified fill counts do not equal cache hit rates.** Loading 14,200 entries may still miss helping API p99 if traffic shifted to other keys or entries evicted right away.

### 22.4. Measure Effectiveness via Source QPS and Bytes

Each warm key typically costs one source read and one Redis write. Evaluate:

- Extra source reads incurred by warming.
- Future source reads avoided via post-warm cache hits.
- Redis bytes written/evicted and Caffeine heap retained.
- API p95/p99 during warming compared to un-warmed or prior baselines.
- `sourceVersion` freshness and rejected stale fills.

When warm costs exceed benefits in the useful window, **slow or stop warming** rather than chasing a "100% preloaded" checklist.

### 22.5. Spotting False Recovery

Example:

```text
Redis GET p50: 1 ms (good)
Redis GET p99: 150 ms (bad)
API p99:       900 ms (bad)
Hit rate:       92% (looks good)
DB pool wait:  400 ms (bad)
```

Never declare the system normal from Redis p50 and hit rates alone. Cold-key misses/timeouts/retries may still be causing tail latency and source congestion.

## 23. Deterministic Tests: Load Limits and Blocking Stale Fills

### 23.1. Testing Atomic Version Floors Inside One JVM

This is a local in-memory model showing why `evict` alone is insufficient. For multi-JVM Redis, use an **atomic implementation in Redis or an authoritative source**, never using this Java map as a distributed solution.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

record CacheSlot(long minimumVersion, ProductSnapshot value) {}

final class LocalVersionGuard {
    private final ConcurrentHashMap<WarmKey, CacheSlot> slots =
        new ConcurrentHashMap<>();

    // Revoke/invalidation: reject any version lower than newFloor.
    void advanceFloor(WarmKey key, long newFloor) {
        slots.compute(key, (k, current) -> {
            long floor = current == null
                ? newFloor : Math.max(current.minimumVersion(), newFloor);
            ProductSnapshot retained = current == null
                ? null : current.value();
            if (retained != null && retained.sourceVersion() < floor) {
                retained = null;
            }
            return new CacheSlot(floor, retained);
        });
    }

    boolean putIfCurrent(WarmKey key, ProductSnapshot snapshot) {
        AtomicBoolean accepted = new AtomicBoolean(false);
        slots.compute(key, (k, current) -> {
            long floor = current == null
                ? Long.MIN_VALUE : current.minimumVersion();
            if (snapshot.sourceVersion() < floor) {
                return current;  // Older loader cannot resurrect v7.
            }
            ProductSnapshot previous = current == null
                ? null : current.value();
            if (previous != null
                    && previous.sourceVersion() > snapshot.sourceVersion()) {
                return current;
            }
            accepted.set(true);
            return new CacheSlot(floor, snapshot);
        });
        return accepted.get();
    }
}
```

In this local model, `ConcurrentHashMap.compute` for a key updates slots atomically. For **Redis Cluster**, version-floors and values must live inside one atomic operation/topology with matching persistence/TTL policies.

### 23.2. Testing Old Loader Writing After Invalidation

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LocalVersionGuardTest {
    @Test
    void rejectOldLoadAfterNewVersionKnown() {
        WarmKey key = new WarmKey("tenantA", "P42");
        LocalVersionGuard guard = new LocalVersionGuard();

        // Warmer starts loading v7 yet has not put it.
        ProductSnapshot oldLoad = new ProductSnapshot(
            7L, new ProductView("P42", "Old product"));

        // Writer commits v8, invalidation updates min-known-version.
        guard.advanceFloor(key, 8L);

        // Late-arriving warmer must be rejected.
        assertFalse(guard.putIfCurrent(key, oldLoad));
    }
}
```

`ProductView` here is an illustrative application DTO; constructors must match the project's model. This test proves **one specific event order**; to test real concurrent interleavings, use latches/barriers with real source reads/writes or a state-machine simulation.

### 23.3. Incomplete Guarantee of Version-Floors When Cache Entries Are Wiped

`CacheSlot.minimumVersion` here keeps the floor inside the same map. If `slots.remove(key)` runs or the JVM restarts, the floor vanishes. Then a v7 loader could be accepted without source verification. That is **why recovery must never rest security/correctness guarantees solely on a volatile local map**.

### 23.4. Testing Concurrency Budgets

A scenario:

```text
Warm concurrent max = 4
Source loader blocked via CountDownLatch
Submit 30 keys
Expected:
  active loaders <= 4
  pending warm tasks <= queue budget
  excess tasks requeued/rejected with metrics
  kill switch stops new submissions
  when latch releases, all permits return
```

Use `CountDownLatch` for workers signaling "started" and a "release" latch rather than `Thread.sleep` guessing tasks started. Assert semaphore/queue counters even when loaders throw. Source timeout/cancel tests must prove zero leaked permits, futures, or connections.

### 23.5. Testing Rate Budgets with Fake Time

For custom token buckets:

- Inject `Clock`/monotonic tickers instead of scattering `System.currentTimeMillis()`.
- Grant 10 tokens, fire 100 concurrent requests, assert burst never exceeds 10.
- Advance fake time 1 second, assert exact `rate` refills with zero double-counting.
- Test clock jumps/overflow/timer races per implementation.

If limiters use distributed SDKs, run integration tests against Redis/network partitions; **fake-clock unit tests never prove global QPS bounds**.

## 24. Fault Injection: Simulating Recovery Like Production

### 24.1. Fault Matrix

| Scenario | Controlled Fault | Expected |
| --- | --- | --- |
| Redis restarts keeping AOF/RDB | Restart test Redis | Verify key TTLs/schemas before reuse |
| Redis cold keyspace | Start empty test instance | Zero source miss storm |
| Redis unavailable 30 seconds | Network fault injection | Warm pauses; request fallbacks by data class |
| Redis reconnect flapping | Toggle connection multiple times | Hysteresis; no oscillating warm budgets |
| Failover to lagging replica | Test topology/replication delay | Never serve stale versions violating SLA |
| Serializer version changed | Write v2 key, run v3 code | Versioned namespace/bypass, no infinite decode retries |
| 12 Caffeine JVMs cold together | Restart multiple test instances | Total rate/concurrency stays in budget |
| 100 hot requests same key | Barrier-synchronized start | Per-key coalescing in proper scope |
| 1,000 distinct cold keys | Concurrent requests | Global bulkhead and rejections engage |
| DB latency rises 5× | Inject source delay | Warm budget drops, no pool/queue explosion |
| DB pool exhausted | Cap test pool | Timeout deadlines, controlled fallback/shedding |
| Error spikes | Source returns 5xx | Circuit breaker; warm pauses |
| Unbackoffed client retries | Inject transient errors | Detect amplification; no nested retries |
| Writer updates between warm read/put | Insert latch | Version guard rejects stale fill |
| Eviction wipes version floor | Clear cache state | Never rely on local floor as authority |
| Invalidation bus loses events | Disconnect subscriber | Revision reconciliation before trusting old keys |
| Incompatible source metadata | Corrupted payload/schema | Reject bad payload |
| Warm job crashes mid-batch | Kill synthetic worker | Idempotent retries, no lost budgets/data rights |
| Warm batch too big | Load oversized test payloads | Cap bytes, Redis p99, and heap |
| Negative cache after timeout | DB errors, not 404 | Never cache false NOT_FOUND |
| Kill switch while tasks run | Transition to DEGRADED | Zero new submits; in-flight bounded + deadline |
| App version rollback | Restore compatible serializer | Never mix loading incompatible new/old schema keys |
| Tenant/resource revoked | Revoke test document | Never warm stale ALLOW permissions |

### 24.2. Separating Consistency Tests from Load Tests

A load test hitting `p99 < 200ms` does not prove caches never serve stale data. Tests must assert:

- Payloads/`sourceVersion` match source contracts.
- Invalidations are never overwritten by stale loaders.
- Negative caches are never created from errors.
- Permissions are never granted from stale ALLOWs.
- Rollbacks/failovers handle schemas and namespaces cleanly.

Conversely, a 10-key correctness test does not prove the source handles 5,000 misses/s. **Both test classes are mandatory in recovery plans.**

### 24.3. Never Inject Faults Arbitrarily in Production

Inducing Redis failovers, wiping keyspaces, or slowing production DBs risks outages and data loss. Use Docker/Testcontainers, staging, or tightly scoped synthetic canaries with rollbacks, avoiding real customer data where unneeded.

### 24.4. Testing Cold Starts Alongside Rollouts

An end-to-end test should drive:

1. Warm baseline with representative traffic.
2. Record hit rates, source QPS, and cache sizes.
3. Boot multiple new instances with empty L1s.
4. Cap concurrently warming pods.
5. Keep Redis L2 healthy or test cold Redis L2 in a separate run.
6. Record source QPS/DB pool waits during startup and 5 minutes afterward.
7. Verify the first post-warm TTL expiration causes no synchronized miss storm.

**Never measure only the first 30 seconds**: default 300s TTLs can trigger a rebound stampede at minute five.

## 25. Prioritization When Cached Data Differs in Value

### 25.1. Correctness Ahead of Hit Rates

| Data Class | Priority Recovery Strategy | What Not to Do |
| --- | --- | --- |
| Public reference catalog | Warm hot set from valid source versions | Immediate full DB scan |
| Personal profiles | User-scoped keys, privacy directives | Share keys across users |
| Search/query results | Warm common normalized queries | Cache every unique query |
| Order summaries | Versioned DTOs, post-commit invalidation | Serve stale prices as fresh |
| Inventory/stock | Authoritative checks on commits | Use stale Redis for stock deductions |
| Access decisions | Verified policy revisions/deny-safe | Rewarm ALLOWs from pre-revoke snapshots |
| Negative not-found | Short TTLs, confirmed source absences | Cache timeouts as 404 |

### 25.2. Recovery Mechanics for Permissions

Suppose Redis ACL caches vanish; a hasty script reads a 10-minute-old `ALLOW` snapshot to reload Redis. An admin may have revoked rights in the meantime. **Never prewarm ALLOWs from stale snapshots.** If decision caches are used, keys must bind trusted policy/membership/resource revisions and requests must enforce them properly.

### 25.3. Data Caches When the Source Is Unavailable

During a DB outage while Redis retains product views, bounded stale data can serve eligible groups per hard-age contracts. Yet if Redis is also lost, you cannot "recover by warming" from an unreachable source. Recovery controllers must wait on the source or use trusted snapshots with explicit staleness—**never inventing values out of errors**.

## 26. Operational Runbook: 12 Steps After a Redis Outage

**Step 1 — Scope the incident.** Identify Redis standalone/Sentinel/Cluster, network partitions, lost keys, replica promotions, and affected services. Never equate cache outages with DB outages.

**Step 2 — Put source protections in place.** Verify DB/API capacity, connection pools, source p99, and current traffic. Enable source concurrency/rate limiters, deadlines, and retry bounds.

**Step 3 — Disable running background warming.** Trip kill switches; confirm pending tasks and in-flight operations drop to controllable levels.

**Step 4 — Classify data.** Which data allows staleness, and which requires authoritative checks (ACL, payments, inventory)? Confirm TTLs/hard ages and error response policies.

**Step 5 — Verify Redis.** Test real reads/writes, TTLs, schemas, memory, evictions, primary/replica routing, and lag. Never stop at PING.

**Step 6 — Verify invalidations.** Check delayed outboxes/events, revision gaps, and L1s possibly holding old keys. Reconcile before trusting security-critical keys.

**Step 7 — Pick a small working set.** Start P0/P1 from trusted hot telemetry/source keys; filter out deleted/revoked/one-hit entries.

**Step 8 — Set warm budgets.** Compute origin headroom **after** foreground load and reserves; translate into global QPS, concurrency, and max queues—not just per-pod.

**Step 9 — Start canary warming.** Launch a few low-rate workers with TTL jitter, versioned fills, and outcome metrics.

**Step 10 — Ramp by SLO gates.** Watch DB pool waits, API p95/p99, Redis p99, source errors, stale mismatches, and warm usefulness; step down immediately on anomalies.

**Step 11 — Stop warming on time.** Once hot working sets reach reasonable utility or remaining warming is not worth the cost, end the job rather than chasing every cold key.

**Step 12 — Post-incident follow-through.** Watch through at least one major TTL cycle and rollout/canary cycle to confirm zero delayed stampedes; update runbooks, budgets, and rollback triggers.

### 26.1. Rollback

If raising warm budgets triggers source saturation:

```text
WARMING -> DEGRADED
warm enabled = false
stop new submissions
drain/cancel bounded in-flight tasks
keep source bulkhead for foreground
retain only validated cache entries
route errors/stale according to data contract
```

**Rolling back warm budgets is not rolling back database writes.** Cache fills must be idempotent/version-aware to pause and resume safely. If schema migrations might roll back, retain v2/v3 namespace plans instead of wiping everything.

## 27. Complete Quantitative Problem: Recovering Redis Across 12 JVMs

A hypothetical service:

```text
Replicas:                         12 Spring Boot JVMs
Ingress total:                    4,800 req/s
Effective cache hit normally:     95%
Origin read capacity tested:      900 reads/s
Direct/no-cache DB traffic:       120 reads/s
Reserved DB headroom:             180 reads/s
Source average latency healthy:   40 ms
Source average latency degraded:  150 ms
Redis L2 after restart:           5% useful keys remain
Caffeine L1:                      cold on 8 newly deployed JVMs
```

### 27.1. Current Load With Near-Total Cache Loss

Before incident:

```text
4,800 × (1 - 0.95) = 240 miss requests/s
240 + 120 direct = 360 source requests/s
```

After incident, if effective hit rate drops to 10%:

```text
4,800 × (1 - 0.10) = 4,320 miss requests/s
4,320 + 120 direct = 4,440 potential source requests/s
```

`4,440` dwarfs the `900` capacity. **Never enable 200 reads/s warm-up immediately** while foreground misses remain uncapped. Throttle ingress/miss work, serve remaining valid cached keys, and consider controlled `503`/throttling to protect the source first.

### 27.2. Warm Budget Once the Source Stabilizes

Suppose admission control and surviving cache hits hold live foreground reads at `350/s`, direct `120/s`, reserve `180/s`:

```text
Source capacity:        900
Foreground origin:     -350
Direct origin:         -120
Reserve:               -180
---------------------------
Preliminary warm max:   250 reads/s
```

This is a **preliminary maximum**, not an instant 250/s target. Start at `20/s`, stepping `60/s → 120/s → 200/s` as metrics hold.

### 27.3. Splitting by Pod

With 12 JVMs, if the warm controller grants `120/s` cluster-wide evenly:

```text
120 / 12 = 10 warm source reads/s per instance
```

Yet autoscaling from 12 to 20 JVMs **must not keep 10/s per JVM** if total budget stays 120; re-split near 6/s per JVM or enforce global quotas. Moreover, warmers need not run on all 12 pods; running on 2–3 centralized workers avoids duplicate loads.

### 27.4. Concurrency Calculated from Latency

At `120 warm reads/s`, average latency `0.04s`:

\[
L_{\text{warm}} \approx 120 \times 0{,}04 = 4{,}8
\]

When the source slows to `0.15s`:

\[
L_{\text{warm}} \approx 120 \times 0{,}15 = 18
\]

This is average in-flight **assuming 120/s throughput remains steady**, not a maximum bound. If the warm pool caps at 8 concurrent loads, throughput drops below 120/s as source latency climbs: **that is intended source-protective behavior, not a warm scheduler bug**.

### 27.5. Hot-Set Warm Duration

Suppose 18,000 hot keys remain missing, one origin read each, and average effective warm budget is `150 calls/s`:

```text
18,000 / 150 = 120 seconds
```

This is an **ideal lower bound** excluding failures, duplicates, budget changes, source fan-out, serialization, retries, and foreground preemption. Never promise exact 120-second completion. As live traffic populates actual hot keys on demand, fewer unique keys remain to prewarm.

### 27.6. Batch TTL Jitter

Filling 18,000 keys rapidly with unjittered 300s TTLs risks synchronized misses ~5 minutes later. For a 300s hard TTL, spread effective TTLs across **240..300s** if freshness permits, avoiding pushing past hard max.

### 27.7. Criteria to Declare Recovery

Suppose 10 minutes later:

```text
API p99         < SLA
Source reads/s  <= sustainable budget
Redis errors    low, stable
Warm tasks      backlog no longer growing
Evicted keys    not spiking abnormally
Version mismatches = 0 violating contract
Hit rate        back to useful workload threshold
```

Measure across a **sufficient window spanning TTL rotations**, never treating illustrative figures here as universal immutable SLOs.

## 28. Redis Version Guards via Lua: Understanding Atomicity Limits

If each hash key stores `version` and `payload` inside **the same Redis key**, a Lua script can reject lower-version writers:

```lua
-- KEYS[1] = cache data hash key
-- ARGV[1] = new integer version
-- ARGV[2] = serialized payload
-- ARGV[3] = TTL milliseconds, must be > 0
local incoming = tonumber(ARGV[1])
local current = redis.call('HGET', KEYS[1], 'version')

if current ~= false and tonumber(current) > incoming then
    return 0  -- reject stale write
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ARGV[3])
return 1  -- accepted
```

**Illustrative scope:** assumes ordered integer versions, serialized values matching the same source entity/representation, Redis permitting Lua, and no external writers bypassing the script.

**Limits to test before production:** Lua `tonumber` uses floating-point numbers that can lose precision on huge integer versions (exceeding double exact integer precision). Use suitable encoding/comparison or source generations if versions can exceed that range. The script also allows overwriting **equal versions** and resets TTL, so it does not enforce hard freshness deadlines measured from source updates; validate `sourceUpdatedAt`/hard age externally or expand atomic checks if business requires it. `PEXPIRE` is safe only once TTL milliseconds are validated positive; never assume the script eliminates all invalidation races.

### 28.1. Why Lua Beats GET Then SET

```text
Client A: GET currentVersion=7
Client B: SET version=9
Client A: SET version=8  (overwrites v9)
```

Checking and writing inside one atomic Redis script causes v8 after v9 to be rejected.

### 28.2. Script Does Not Solve Deleted Keys

Once `EXPIRE`/eviction removes the key, version metadata vanishes too. A late v7 snapshot arriving after DB committed v9 can be accepted if Redis no longer knows v9.

For stronger guarantees:

- Read current authoritative `sourceVersion` right before/during fill.
- Or maintain a **revision floor** with proper durability/TTL/permissions not evicted alongside data entries.
- Or use source-coordinated namespace generations, invalidating/rekeying by generation.

Never claim this script universally guarantees latest system-wide data.

### 28.3. Redis Cluster and Atomic Multi-Key Operations

A script atomic on one Redis node/key is not a cluster-wide transaction. If version floors sit in keys mapping to different hash slots, Redis Cluster forbids multi-key atomic scripts. Design key hash tags/slots and consistency policies properly, or move verification boundaries to the authoritative source.

### 28.4. Redis Write Success Does Not Mean Source Updated

Cache fills are **copies**. Never use Redis scripts to conclude DB commits succeeded. For business mutations, source transactions and invalidation/version publication need dedicated mechanisms.

## 29. Pre-Warmup Production Checklist

- [ ] **Source:** Know sustainable reads/s, p95/p99, and uncached source headroom?
- [ ] **Incident classification:** Verified whether Redis keyspace survived/vanished, failed over, or schema-mismatched?
- [ ] **Data policy:** Defined permitted staleness per resource/action?
- [ ] **Versions:** Enforced `sourceVersion`/namespace generations against stale-fill races?
- [ ] **Live traffic:** Do foreground misses share source budgets or mandatory gates?
- [ ] **Warm caps:** Capped both QPS *and* concurrent loads, not just thread count?
- [ ] **Global:** Do autoscale/replica counts keep cluster-wide budgets bounded?
- [ ] **Queues:** Bounded executors, metered rejections, and backed-off retries?
- [ ] **Keys:** Trusted hot set only, no full scans and no indiscriminate warming of secrets?
- [ ] **TTLs:** Jittered if needed, without breaching hard freshness upper bounds?
- [ ] **Invalidation:** Reconciled events/outboxes/versions before reusing old keys?
- [ ] **Caffeine:** Per-JVM size/weight/TTL budgets and bounded warm traffic?
- [ ] **Redis:** Tested connectivity, TTLs, command p99, memory, replica lag, serializers?
- [ ] **Circuits:** Do warmers pause when source breakers are open/half-open per policy?
- [ ] **Retries:** No multi-layer nested retry multiplication?
- [ ] **Readiness:** Does readiness avoid demanding full caches and prevent restart loops?
- [ ] **Kill switch:** Can stop new submissions and cancel/drain tasks within deadlines?
- [ ] **SLO gates:** API p99, origin QPS, queue waits, errors/timeouts, and correctness?
- [ ] **Metrics:** Distinguished warm attempts, verified fills, useful hits, stale rejects?
- [ ] **Tests:** Covered cold rollouts, empty Redis, DB slowdowns, key mismatches, and races?
- [ ] **Rollback:** Clear state transitions, canaries, and namespace fallbacks?

A ticked checklist never replaces **real load tests and data correctness checks**. Capacity/TTL settings must be measured on representative systems rather than copying illustrative numbers from articles.

## 30. Common Mistakes

**Mistake 1: "Redis answering PING means the entire system recovered."** PING proves neither keyspaces, schemas, TTLs, source correctness, nor API p99.

**Mistake 2: "Cache is empty so warm all keys."** Full scans overload DBs and load millions of keys never touched again.

**Mistake 3: "Warm jobs need no rate limits since they run in the background."** Background tasks still consume DB/Redis connections, CPU, bandwidth, and JVM heap.

**Mistake 4: "100 QPS per pod means the cluster stays at 100 QPS."** 12 pods reach 1,200 QPS without cluster-wide quotas.

**Mistake 5: "A semaphore of 8 protects source QPS."** Concurrency and calls/s differ; fast operations yield huge rates.

**Mistake 6: "A 100/s rate limit guarantees at most 1 concurrent request."** Bursts and latency accumulate many in-flight calls; bulkheads are still needed.

**Mistake 7: "A 4-thread executor never grows memory."** Queues/futures/payloads still grow unless bounded.

**Mistake 8: "`CallerRunsPolicy` always helps recovery."** It pushes blocking warm tasks onto live request threads, hurting p99.

**Mistake 9: "Per-key single-flight solves all stampedes."** 10,000 distinct keys still trigger 10,000 source reads.

**Mistake 10: "`@Cacheable(sync=true)` coordinates across 12 JVMs."** Not by default; scope depends on cache provider and cache instance.

**Mistake 11: "Setting uniform 300s TTL after prewarming is harmless."** Keys expire together, sparking a second miss wave.

**Mistake 12: "Adding positive jitter onto hard TTL improves freshness."** If max hard age is 300s, a 330s TTL breaks freshness contracts.

**Mistake 13: "`expireAfterAccess` acts as hard expiry."** Continuous hits keep extending entry age without an independent cap.

**Mistake 14: "Redis SET succeeded means latest data."** Caches still catch stale fills from loaders started before DB commits.

**Mistake 15: "Evicting keys stops v7 loaders from overwriting after v8."** In-flight loaders can still write stale values post-invalidation.

**Mistake 16: "Comparing against the version currently in Redis handles every case."** Eviction or data loss wipes the floor.

**Mistake 17: "Adding a version field to JSON gives atomic CAS."** Writers must use atomic compare/writes and trusted version sources.

**Mistake 18: "Reading Redis replicas always matches primary freshness."** Replication lag/failover leaves versions and invalidations behind.

**Mistake 19: "Redis SCAN finds every key to warm after keyspace loss."** SCAN is neither a backup/authoritative hot list nor able to find deleted keys.

**Mistake 20: "`FLUSHALL` is a safe post-incident reset."** Wipes valid caches across services and creates miss storms.

**Mistake 21: "Warming from old snapshots and resetting TTL refreshes data."** Data age starts at source updates/versions, not cache copy time.

**Mistake 22: "Changing serializers while sharing namespaces is fine."** Continuous decode errors trigger fallback storms and stale data.

**Mistake 23: "Redis timeout = NOT_FOUND, negative-cache for 5 minutes."** Network/source errors never confirm absent records.

**Mistake 24: "Client, gateway, and loader retries of 3 each are safe."** Nested retries multiply attempts and crush recovering sources.

**Mistake 25: "Failing readiness until Caffeine fills boosts availability."** Causes rollout deadlocks, drops live pods, and prolongs cold caches.

**Mistake 26: "Redis failing should fail liveness and restart all pods."** Restarts wipe useful L1s and add cold misses.

**Mistake 27: "Just serve stale for all data during outages."** Permissions, checkout inventory/prices, and transactions need strict policies, not default staleness.

**Mistake 28: "100% warm finished means API recovered."** Must verify hit usefulness, DB pool waits, errors, p99, and consistency.

**Mistake 29: "Double warm budgets every minute ignoring the source."** Blind schedules breach SLOs as traffic or capacity shifts.

**Mistake 30: "Start heavy warming right on circuit half-open to help."** Steals probe slots and causes retry cascades; stabilize the source first.

**Mistake 31: "Measuring 30 seconds post-restart is enough."** 5-minute TTLs trigger second waves long after short benchmarks end.

**Mistake 32: "Recovering cached bodies restores access permissions."** Data caches and authorization gates are separate; body hits never authorize bypassing security.

## 31. Self-Check Questions

**Q1.** When Redis answers `PING` successfully, why can we not assume caches have recovered?

*Suggested answer:* Must also check real reads/writes, TTLs, keyspaces, serializers, replica lag, schema/source versions, and API/source SLOs.

**Q2.** A service gets 5,000 RPS at 95% hits. If each miss needs one source read, what is estimated miss load?

*Suggested answer:* Roughly 250 read requests/s before batching/retries/refreshes.

**Q3.** If hit rate drops to 0%, what happens to those 5,000 RPS?

*Suggested answer:* Potential source misses jump near 5,000/s; simply expanding DB pools cannot make that safe.

**Q4.** Origin capacity 800/s, direct 100/s, live misses 300/s, reserve 150/s. What preliminary warm budget remains?

*Suggested answer:* 250 source reads/s; strictly a preliminary ceiling—monitor SLOs while ramping.

**Q5.** Why is a `50/s` per-pod warm budget not `50/s` deployment-wide?

*Suggested answer:* N independent pods reach up to N×50/s total; apportion or enforce globally.

**Q6.** How do token buckets and semaphores differ?

*Suggested answer:* Token buckets bound calls/s and bursts; semaphores bound concurrent loads.

**Q7.** Why are bounded queues still needed when an executor caps thread count?

*Suggested answer:* Pending tasks/futures can consume huge heap and blow up queue latency infinitely.

**Q8.** What does single-flight for hot key P42 solve, and what does it not solve?

*Suggested answer:* Merges duplicate loads for the same key within provider scope; stops neither distinct-key storms nor cross-JVM duplicates by default.

**Q9.** Why is `refreshAfterWrite` not equivalent to a hard freshness deadline?

*Suggested answer:* Refreshes may lag/fail and old entries can still be served; separate hard expiration/age checks are needed.

**Q10.** With a 300s hard TTL, which jitter is safer: 270–330s or 255–300s?

*Suggested answer:* 255–300s because it never exceeds the hard upper bound.

**Q11.** Why is warming 100,000 keys with an exact 5-minute TTL at once dangerous?

*Suggested answer:* Entries expire together 5 minutes later, sparking a synchronized miss storm.

**Q12.** During Redis failovers, why can surviving cache keys still be untrustworthy immediately?

*Suggested answer:* Replication lag, write/invalidation loss, serializer/schema mismatches, stale source versions.

**Q13.** Loader reads v7, writer commits v8 and evicts, loader puts v7. Name this race.

*Suggested answer:* Stale fill/resurrection; requires versioned keys/conditional puts/authoritative floors.

**Q14.** Is Lua comparing current version before PUT enough against stale data after `FLUSH`/eviction?

*Suggested answer:* No; floors can vanish, requiring durable source revisions/generations.

**Q15.** When may stale data be served to preserve availability?

*Suggested answer:* Strictly within permitted data classes, hard ages, and security policies with telemetry; never by default for permissions/payments/inventory commits.

**Q16.** Why must DB timeouts never be treated as `NOT_FOUND` for negative caching?

*Suggested answer:* Transient errors do not confirm absence; caching them preserves false absences after recovery.

**Q17.** How do liveness and readiness differ when Caffeine L1 is empty?

*Suggested answer:* The process remains alive; readiness depends on ability to serve within policy/capacity, not waiting for 100% warm caches.

**Q18.** Why avoid warming all keys inside `@PostConstruct`?

*Suggested answer:* Blocks startup, lacks quotas/kill switches, and multi-pod rollouts cause source storms.

**Q19.** When Redis still holds valid data, what should be done before `FLUSHALL`?

*Suggested answer:* Verify namespaces/versions/TTLs, scoped migrations, source capacity, and delete only genuinely bad regions if needed.

**Q20.** Is Redis `SCAN` an authoritative list for rebuilding lost keyspaces?

*Suggested answer:* No; it finds no lost keys and is neither a source snapshot nor a hot working set.

**Q21.** Why does importing a v7 snapshot at 12:00 not make it fresh data updated at 12:00?

*Suggested answer:* Copy time differs from source update time; TTLs/hard ages must follow freshness contracts.

**Q22.** When the DB circuit breaker is HALF_OPEN, what should warmers do?

*Suggested answer:* Usually pause or throttle tiny, never stealing source probe slots; respect source gates.

**Q23.** Warming succeeded for 10,000 entries yet only 300 were read afterward. Conclusion?

*Suggested answer:* Warming was ineffective/poor working set selection; weigh costs against saved future source reads.

**Q24.** When 120/s warm QPS is split across 12 pods and autoscale rises to 20 pods, what changes?

*Suggested answer:* Lower per-pod quotas or enforce global 120/s, rather than letting load multiply to 200/s.

**Q25.** If average source load latency rises from 40ms to 150ms at 120/s, how does average in-flight change?

*Suggested answer:* From ~4.8 to ~18 via Little's Law, assuming throughput holds steady.

**Q26.** What is a warm `verified fill` compared to a warm attempt?

*Suggested answer:* Attempts are tries; verified fills read valid data and passed version/freshness guards—still distinct from whether keys get used later.

**Q27.** An API hits 99% cache yet p99 stays bad. What should you inspect?

*Suggested answer:* Tail DB misses, Redis p99, pool waits, GC, retries, queue/circuit states, and stale errors.

**Q28.** When warm-up pushes origin pool wait p99 past thresholds, how should state transition?

*Suggested answer:* Cut or stop warming, transition WARMING→DEGRADED, keep source bulkheads, and monitor recovery.

**Q29.** Why forbid serving stale ALLOW authorization decisions post-revoke just to dodge 503?

*Suggested answer:* It grants unauthorized access against policy—a security breach; enforce authoritative revisions/fail-closed per contract.

**Q30.** Why must a warm-up playbook test both empty Redis and Redis holding stale v7 keys?

*Suggested answer:* Cold caches cause source overload; stale caches cause correctness violations; the two failures require distinct defenses.

## Key Takeaways

**Cache recovery is a load-control and data-verification process, not one preload-entire-keyspace command.** After incidents, misses can jump from hundreds to thousands per second; warming all keys, retrying, and refreshing together can crash the source a second time. Recover in stages **DEGRADED → PROBING → WARMING → NORMAL**, basing transitions on **API p95/p99, source QPS/connection waits, Redis health, warm queues, and correctness**, never just `PING` or percentage preloaded.

**Separate background warm budgets from foreground traffic.** Cap **calls/s, in-flight loaders, queues, deadlines, and retries** together, accounting for total replicas and source headroom. Pick a **hot working set** from trusted telemetry, warm by priority, ramp gradually with kill switches, apply TTL jitter respecting hard freshness bounds, and enforce single-flight/bulkheads against stampedes. Never default to scanning entire DBs, running blocking warms in `@PostConstruct`, `FLUSHALL`ing Redis, or restarting all pods.

**Fast yet stale is a failed recovery.** Existing Redis keys never prove current source versions; warming from old snapshots never refreshes data. Enforce **`sourceVersion`/generations, atomic conditional fills, and invalidation reconciliation**, guarding against stale-loader races and post-eviction version-floor loss. For permissions, inventory/transactions, and sensitive data, enforce authoritative checks/fail-closed per contract; serve stale only within **hard ages and permitted data classes**.

In **DATA_CACHING**, Caffeine, Redis, and Spring Cache reduce latency and source load **only when budgets and correctness invariants are controlled**. Practice recovery via fault injection, cold rollouts, source slowdowns, Redis failovers, TTL waves, and concurrent invalidation; track **verified fills, usefulness, source calls, p99, evictions, stale rejects, and stop/rollback responsiveness**. Declare recovery complete only when users experience **stable, accurate service surviving past the next TTL rotation**.
