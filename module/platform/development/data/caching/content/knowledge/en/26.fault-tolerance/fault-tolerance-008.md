# Avoiding Dumping All Load onto the Source When Cache Stops Working

> **Module:** DATA_CACHING · **Chapter:** Fault Tolerance
>
> Caches help APIs cut latency and queries to databases or source services. However, if Redis goes down, timeouts spike, or a cache region is flushed en masse, the "if cache fails, just call the database" path can turn a cache incident into a **system-wide cascading failure**. The goal of fault tolerance is not to force every request to succeed at all costs, but to **protect the authoritative source**, prioritize critical business flows, use stale copies per policy, and reject excess load controllably. Caffeine, Redis, and Spring Cache are tools; decisions on how much load may reach the source must derive from real capacity and business freshness contracts.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **cluster-wide fallback storms / cache stampedes** when caches die and why cache misses, cache errors, and stale cache entries are distinct states.
2. Estimate the increase in source queries when Redis/L2 stops serving traffic; determine source QPS, concurrency, CPU, and connection pool budgets before designing fallbacks.
3. Choose **bounded fail-open**, **stale-if-error with hard deadlines**, **fail-closed**, or degraded responses per data type/endpoint.
4. Use overall timeouts/deadlines, source bulkheads, bounded queues, rate limits, circuit breakers, single-flight, and load shedding without multiplying retry layers.
5. Explain limits of local semaphores across multiple JVMs/pods, and distinguish per-key coalescing from global admission control.
6. Design a Caffeine L1 → Redis L2 → source pipeline with Redis-failure fallback paths that never skip auth or revision checks.
7. Build cache error policies for Spring Cache (`CacheErrorHandler`) and know when explicit orchestration is needed to enforce source budgets.
8. Design recovery after Redis failover/cold caches so traffic does not simultaneously flood the DB.
9. Write deterministic tests/fault injections and measure metrics for served requests, controlled rejections, stale data, and source load.

**Central question:** If Redis vanishes completely for 60 seconds, how many requests can the database survive, which requests deserve access to the source, and what responses should remaining requests receive **without sacrificing business correctness**?

## 2. Mechanism of Load Cascades from Cache Incidents

### 2.1. Normal State

Suppose an API serves 10,000 reads/second, with 95% answered from Redis/Caffeine caches. A simple ideal calculation:

~~~text
Requests/second (RPS):              10,000
Cache hit ratio:                       95%
Cache miss ratio:                       5%
Source reads/second (estimated):       500
~~~

This estimate assumes each miss triggers **one** source read and omits read amplification, hot-key coalescing, background refreshes, query cost, or retries. It only conveys the scale of change.

### 2.2. Cache Outages and Source Load

When Redis loses connectivity and Caffeine L1 cannot cover the keys:

~~~text
10,000 RPS - remaining L1 serviceability
   |
   +-- Redis GET requests time out
   +-- Handler swallows errors / falls back to DB
   +-- Up to 10,000 RPS can pour toward the source
   +-- DB pool, CPU, IOPS, transaction locks saturate
   +-- Queries slow down -> requests hold connections longer
   +-- Client/gateway retries -> generate even more reads
   +-- Application times out; even non-cached endpoints suffer
~~~

~~~mermaid
flowchart TD
    A["Redis L2 outage"] --> B["Many cache GET errors or misses"]
    B --> C{"Fallback budget exists?"}
    C -->|"Unbounded"| D["Every request calls source DB/API"]
    D --> E["DB pool + CPU saturated"]
    E --> F["Latency and timeouts rise"]
    F --> G["Gateway/client retries"]
    G --> D
    C -->|"Bounded"| H["Admission / bulkhead / rate limit"]
    H --> I["Prioritize critical load"]
    H --> J["Approved stale or degraded/503"]
    I --> K["Source stays within operating region"]
~~~

**The issue is not merely request count:** a cache hit takes under 2 ms, whereas a fallback join/aggregate query takes 100–500 ms; for the same request volume, connection hold times and CPU costs are vastly higher. Measure **the weight of each query class**, not only total QPS.

### 2.3. Little's Law Explains Why Pools Exhaust

In near-steady state, average concurrent work is roughly:

\[
L \approx \lambda W
\]

Where `λ` is source requests/second and `W` is source work duration (seconds). For instance, at 2,000 DB reads/s averaging 0.1 s each, in-flight work is roughly 200. A pool of only 30–40 connections builds queues and long timeouts before bearing that load. **Do not assume `pool size = 200` is the right fix**: the DB also has CPU, IOPS, lock, and bandwidth limits.

### 2.4. Distinguishing Four Read-Path States

| State | Meaning | Should It Be Treated as a Normal Cache Miss? |
| --- | --- | --- |
| **HIT_VALID** | Value exists meeting freshness and business scope | No fallback needed |
| **MISS** | Cache replied successfully yet key is absent | Can load source after admission |
| **HIT_STALE** | Value exists yet past soft TTL/minimum revision or hard age | Use only if stale policy permits |
| **CACHE_UNAVAILABLE** | Cannot determine value due to Redis/Caffeine timeout/error | Must not default to NotFound or unbounded source calls |

Additionally, `SOURCE_NOT_FOUND` must be confirmed by a sufficiently authoritative source; `SOURCE_UNAVAILABLE` must never be turned into `null`/`Optional.empty()` and stored in negative caches.

## 3. Start with Source Capacity, Not Catching Exceptions

### 3.1. Build a Capacity Table by Workload

| Source Path | Cached Baseline | Measured Safe Threshold | Behavior When Exceeded |
| --- | --- | --- | --- |
| Product lookup by ID | 350 reads/s | e.g., 900 reads/s | Throttle admission, serve stale within hard budget, or 503 |
| Product search/filter | 80 queries/s | e.g., 180 queries/s | Hot filters only, cut deep pages, degrade |
| Report aggregate | 20 jobs/s | e.g., 35 jobs/s | Return published snapshots or reject temporarily |
| Payment/authorization check | Cache does not decide | Separate capacity | **Preserve capacity for critical flows**, never switch to bad cache |

Numbers above are **study examples only**; production values must be measured via load tests, resource limits, peak traffic, query plans, and SLOs. A source can handle 900 point lookups/s yet collapse under 900 full-table scans/s.

### 3.2. Simple Admission Math

Suppose 10,000 requests/s, L1 still serves 30% during an L2 failure, leaving ~7,000 requests/s needing fallback. The source can handle only **1,000 extra** reads/s while leaving room for write paths and other workloads.

~~~text
API-wide RPS:                         10,000
L1 hits during outage:               ~ 3,000
Fallback candidates:                 ~ 7,000
Safe additional source reads:        ~ 1,000
Remainder:                           ~ 6,000

Cannot promise 10,000 successes by sending
all 7,000 misses to the database.
~~~

The remaining 6,000 requests/s need a **chosen policy**: approved staleness, static/degraded responses, ultra-short bounded queue waits, or early rejections. Never turn those responses into wrong data (e.g., permitting checkouts from old cached inventory).

### 3.3. Budgets Must Include All Other Load Sources

The source is shared with writes, batch reconciliations, other APIs, and health checks. If a DB's sustainable limit is 1,500 reads/s and baseline already uses 600, **the fallback budget is not 1,500**. Reserve headroom for writes, lag recovery, and traffic anomalies.

### 3.4. Define Safety Targets

An example operational contract:

~~~text
When Redis L2 is unavailable:
- DB fallback: <= 700 extra reads/s, per real benchmark.
- Source concurrency: <= 40 in-flight across whole service,
  apportioned per pod with cluster throttling if needed.
- Total API latency budget: 800 ms.
- Public catalog stale: <= business-approved hard age.
- Sensitive actions: never use stale allow/stock to accept commands.
- When budget exhausted: fast reject/degrade, with metrics and Retry-After
  when appropriate; never let queues grow unboundedly.
~~~

Budgets must be tested at **real replica/pod counts**, not a single JVM. Putting `Semaphore(40)` in each of 50 pods allows 2,000 concurrent requests, violating a cluster-wide goal of 40.

## 4. Fault Tolerance Includes Correctness, Not Just Availability

### 4.1. Classification by Business Flow

| Flow | When Cache Fails | When Source Also Fails |
| --- | --- | --- |
| Public catalog pages | Read source boundedly; local stale within budget allowed | Labeled stale-if-error or 503 per contract |
| Recommendations and ranking | Skip recommendations, return **declared** empty/partial | Degraded UI, never claim list is complete |
| Analytics dashboards | Use published snapshots carrying `asOf` | Display old snapshot **within hard limit**, then report unavailable |
| Reference price queries | May keep labeled reference copy | Never use stale price to finalize checkout |
| Stock reservations | Cache supports display only | Never confirm reserve unless source guarantees atomic decision |
| Payments/balances | Read/transact at proper authority | Never "let through" when unverifiable |
| Permission revocations/access checks | Never use stale cached allow if immediate revoke required | Fail closed or policy authority with reliable failover |
| Idempotency/locks/quotas | Cache may be a coordination component, not best-effort | Use protocols ensuring idempotency/fencing; never swallow errors blindly |

**Fail-open in cache reads** means bypassing the cache and **trying a safe recovery path**, not skipping permission checks or accepting actions on unverified data. **Fail-closed** on risky flows can reject mutating actions without necessarily paralyzing every display page.

### 4.2. Never Cache Source Errors as Business Data

~~~text
Redis GET timeout
    -> Spring method reads DB
    -> DB timeout
    -> catch(Exception) returns Optional.empty()
    -> @Cacheable caches "Missing"
    -> API returns 404 for 60 seconds
~~~

This is a **double failure**: overloading the source while turning unavailability into "does not exist." Separate typed outcomes: `Found`, `AuthoritativeNotFound`, `SourceUnavailable`, `CacheUnavailable`, `RejectedByBudget`. 503/timeout responses must be represented properly, never stored in negative caches.

## 5. Multi-Layer Defense Architecture

Do not just configure one circuit breaker and declare the system safe. Clearly partition **what is protected** and **where controls sit**:

~~~mermaid
flowchart TD
    A["HTTP request + deadline"] --> B["Authentication + tenant validation"]
    B --> C["Caffeine L1: valid copy present?"]
    C -->|Hit meets freshness| D["Return response"]
    C -->|Miss/hard expired| E{"Redis circuit breaker closed?"}
    E -->|Yes| F["Redis GET with short timeout"]
    E -->|No| G["Fallback decision"]
    F -->|Valid hit| D
    F -->|Miss/error| G
    G --> H{"Business stale policy"}
    H -->|Approved stale exists| I["Serve last-known-good within hard age"]
    H -->|None| J["Global/per-pod source admission"]
    J -->|Admitted| K["Single-flight + source bulkhead"]
    J -->|Rejected| L["Degraded/503, no unbounded queue"]
    K -->|Source OK| M["Return authoritative result; best-effort cache fill"]
    K -->|Source timeout/error| N["Policy-specific fail/degrade"]
~~~

### 5.1. Protective Layers Have Distinct Responsibilities

| Layer | What Does It Protect? | What Can It Not Do Alone? |
| --- | --- | --- |
| Cache timeout | Prevents threads hanging long on Redis | Does not cut total DB fallbacks |
| Cache circuit breaker | Stops calling failing Redis, cuts connection pressure | Can send all requests straight to DB |
| Source rate limiter | Caps fallback **starts** over a window | Cannot stop slow queries from filling pools without concurrency bounds |
| Source bulkhead | Caps **in-flight** source work | Does not bound throughput over time |
| Bounded queue | Absorbs tiny bursts briefly | Large queues turn into latency/timeout storms |
| Per-key single-flight | Merges same-key misses | Does not protect millions of distinct keys; local JVM does not merge cluster-wide |
| Stale-if-error | Saves source reads, keeps UI up in outages | Cannot serve decisions needing current values |
| Request deadline | Avoids stacking excessive layer timeouts | Cannot prevent source overload under very high traffic |
| Load shedding | Rejects early to protect source and sibling services | Does not add DB capacity; needs proper UX contracts |

### 5.2. Practical Order of Operations

A sound flow: validate scope/auth → check valid local cache → try Redis within timeout → pick stale per business contract → if source needed, **request admission first** → coalesce hot-key misses/bulkhead → call source with deadline → cache only valid results → return result or explicit error.

This order may adapt: if read-your-writes is needed, check minimum revision before trusting local cache; for sensitive shared data, disable stale fallbacks. Never let optimizations skip request safety checks.

## 6. Timeouts and Total Time Budgets

### 6.1. Do Not Blindly Sum Independent Timeouts

Suppose the API SLO requires p99 below 800 ms, yet:

~~~text
Redis connect timeout: 500 ms
Redis command retries: 2 x 500 ms
DB query timeout: 2,000 ms
Gateway retries: 3 attempts

One logical request can hold resources for several seconds,
far exceeding the 800 ms budget.
~~~

Design with **end-to-end deadlines**, e.g.:

~~~text
Request deadline:         800 ms
Auth / validation:         20 ms
L1 lookup:                 under a few ms
L2 Redis attempt:          40 ms (one illustrative attempt)
Source fallback budget:   remaining time, minus response reserve
Response serialization:   reserve 20–30 ms
~~~

Measure illustrative values in reality; do not copy 40 ms where cross-region RTT is 80 ms. Timeouts so tight that healthy Redis constantly gets cut create artificial fallback storms.

### 6.2. Timeout Does Not Equal Cancelling In-Progress Work

When a client expires its deadline, DB queries can keep running if drivers/requests lack proper cancellation. Thus source admission must track **actual still-in-flight work**, not just open HTTP requests. Test under timeouts and client disconnects to stop "zombie queries" from eating pools.

### 6.3. Connection Pools Must Reserve Capacity for Write Paths

Never let catalog fallback GETs fill the entire DB pool shared with checkout writes. When possible, separate read replicas/read pools, bulkheads, connection quotas, or dedicated read models—while measuring replica lag and primary DB load. Pool separation isolates partially, **yet does not add underlying CPU/IOPS on the same database**; true resource isolation is still needed.

## 7. Source Bulkhead: Limiting Concurrent Work

### 7.1. Java 17 Example Without Infinite Waiting

~~~java
// SourceOverloadedException.java
public final class SourceOverloadedException
        extends RuntimeException {
    public SourceOverloadedException(String message) {
        super(message);
    }
}
~~~

~~~java
// BoundedSourceReader.java
import java.util.concurrent.Semaphore;

public final class BoundedSourceReader<K, V> {
    public interface Loader<K, V> {
        V read(K key);
    }

    private final Semaphore permits;
    private final Loader<K, V> loader;

    public BoundedSourceReader(
            int maxInFlight, Loader<K, V> loader) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
        this.loader = loader;
    }

    public V read(K key) {
        if (!permits.tryAcquire()) {
            throw new SourceOverloadedException(
                    "No source-read concurrency capacity");
        }
        try {
            return loader.read(key);
        } finally {
            permits.release();
        }
    }
}
~~~

**Meaning:** once `maxInFlight` source reads run in the JVM, the next request is rejected **before** consuming a DB connection or waiting in an unbounded queue. `finally` ensures permit release if the loader throws.

**Important limits:**

- `Semaphore` only caps **one process**; 40 pods × 20 permits allows 800 concurrent reads.
- Never hold permits across network calls after source work finishes, nor leak releases on exception branches.
- Source query timeouts, cancellation, retries, and connection pools still need separate configuration.
- If `loader.read` blocks forever, the permit stays held; real DB/driver timeouts are required.
- When one hot key receives many concurrent requests, pair single-flight **ahead of/alongside** the bulkhead so each request does not burn a permit.

### 7.2. Do Not Share One Bulkhead Across All Source Operations

A catalog search can be 20× slower than an ID lookup. Use separate pools/budgets for critical writes and query classes, or assign work-unit weights. With one service-wide semaphore, reporting queries can exhaust permits meant for critical lookups.

### 7.3. Bounded Queues Differ from Unbounded Semaphore Waits

`tryAcquire(200, MILLISECONDS)` can absorb microbursts when deadlines allow, yet thousands of requests waiting 200 ms still impose heavy memory/thread overhead. Queues must have **fixed slots, max wait times, and priority policies**. When full, reject right away per contract rather than forwarding into another unbounded queue.

## 8. Cluster-Wide Fallback Rate Limits and Workload Fairness

### 8.1. Concurrency Limits and Rate Limits Protect Different Resources

A fast query takes 5 ms; a slow query takes 500 ms. A 20-permit semaphore permits huge throughput on fast queries, potentially pushing the DB past CPU/IOPS thresholds. Alongside concurrency bulkheads, use **token buckets or rate limiters** to cap fallback starts per interval.

| Control | Example | Meaning |
| --- | --- | --- |
| Concurrency | 12 in-flight DB reads on pod A | Stops concurrent work buildup |
| Rate | 100 fallback reads/s on pod A | Stops local reads/s exceeding budget |
| Global quota | 800 total fallback reads/s across 20 pods | Stops pod scaling from multiplying source load |
| Per tenant/category | Tenant A cannot steal B's quota | Prevents one client/query class from starving others |
| Priority reserve | Checkout reads/writes keep capacity when catalog overloads | Protects core business |

Never rely solely on a rate limiter hosted on the **failing Redis**: if the token bucket lives on Redis L2 and Redis drops, load-shedding vanishes with it. Use deterministic local budgets + quotas pushed from an independent control plane, trusted gateway/load-balancer limits, or distributed limiters with clear failure policies. Without cluster-wide coordination, use **conservative local limits** sized to max expected pods.

### 8.2. Illustrative Java Local Token Bucket

~~~java
// LocalTokenBucket.java
public final class LocalTokenBucket {
    private final double capacity;
    private final double refillTokensPerSecond;
    private double tokens;
    private long lastNanos;

    public LocalTokenBucket(
            int capacity, double refillTokensPerSecond) {
        if (capacity <= 0 || refillTokensPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid token bucket");
        }
        this.capacity = capacity;
        this.refillTokensPerSecond = refillTokensPerSecond;
        this.tokens = capacity;
        this.lastNanos = System.nanoTime();
    }

    public synchronized boolean tryTake() {
        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastNanos);
        double replenished =
                elapsed / 1_000_000_000.0 * refillTokensPerSecond;
        tokens = Math.min(capacity, tokens + replenished);
        lastNanos = now;
        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }
}
~~~

This is strictly a **single-process local bucket**, permitting max burst `capacity` and average rate `refillTokensPerSecond`. It does not replace global limiters, promise hard cluster-wide bounds across pods, or prioritize queries/tenants. In real Java/Spring apps, use Resilience4j `RateLimiter` or existing libraries, still defining precisely **which source resource** is protected.

### 8.3. Apportion by Maximum Pods, Not Current Count

If a DB's fallback budget is 800 reads/s and HPA can scale up to 40 pods, 20 reads/s/pod is a **conservative** split of 800, setting aside synchronized bursts across pods. Dividing 800 across 10 current pods and letting HPA scale freely to 40 yields 3,200 reads/s. Under HPA/autoscaling, rate/concurrency budgets must adapt safely to instance counts and co-resident DB workloads.

### 8.4. Admission Before Retries

If an admitted request gets retried 3 times by a driver, **one request token generates three source queries**. Bound **actual attempts or work units**, not merely HTTP calls. Options include disabling expensive-read retries during outages or charging retries against the same deadline/quota. Driver/gateway retries must enter the calculation too.

### 8.5. Protecting Fairness

One tenant can generate random unique query keys and miss continuously. Under FIFO admission, that tenant monopolizes the source and causes everyone else to fail. Split quotas by tenant class/priority/query cost; cap unique key cardinality and deep pagination. Never expose sensitive cached query keys in metric labels or error responses.

## 9. Cache Circuit Breakers: Helpful Yet Easy to Shift Failures to DB

### 9.1. Closed/Open/Retry States

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Cache errors exceed threshold
    Open --> HalfOpen: Wait duration expires
    HalfOpen --> Closed: Probes succeed sufficiently
    HalfOpen --> Open: Probes continue failing
~~~

In `Closed`, requests attempt Redis; past error thresholds, `Open` skips Redis; `HalfOpen` probes a limited number of requests to test recovery. This is a **general model**; details depend on implementation/config.

### 9.2. Redis Circuit Breaker Does Not Mean Skipping Source Limiters

A common mistake:

~~~text
if (redisBreaker.isOpen()) {
    return repository.findById(id);  // unbounded fallback
}
~~~

When the Redis breaker is `Open`, every request hits the DB. Thus source admission must stand **after** cache attempts/breaker decisions. `Open` should trigger traffic shaping/load shedding, not be treated as a free pass to load the source.

### 9.3. Distinguish Cache Breakers from Source Breakers

| Breaker | Whose Errors Does It Measure? | Action When Open |
| --- | --- | --- |
| Redis breaker | Redis command timeouts/connect failures | Skip Redis calls, pick source/stale per quota |
| DB/source breaker | Downstream DB/service timeouts, pool errors | Stop calling source during recovery; return stale/degraded/503 per business |
| Feature-specific breaker | Search engine/remote suggestions | Disable recommendations rather than paralyzing checkout |

Never mix Redis exceptions and DB exceptions into one breaker if you need accurate diagnosis and resource protection.

### 9.4. Half-Open Must Limit Probe Count

Once Redis recovers, letting 10,000 concurrent requests enter `HalfOpen` re-overloads the recovering Redis. Allow only a **limited number of probes**, transition back to Closed gradually, and add random jitter across pods. Account for connection/routing/topology resets after failover rather than restoring 100% traffic in one tick.

### 9.5. Never Open the Breaker on Cache Misses

A cache miss is a normal business result of a cache lookup, **not a Redis error**. Counting misses as exceptions trips the circuit while Redis is healthy. Likewise, incompatible-codec serialization errors differ from transient network errors; alert and fix schemas rather than retrying blindly.

## 10. Single-Flight Stops Same-Key Requests from Flooding the Source

When 3,000 requests ask for product 982 on a cache miss, there should be **one or a few coordinated source loads** per key instead of 3,000 redundant DB queries.

### 10.1. Benefits and Limits

~~~text
Without single-flight:
  500 requests key=A -> ~500 loader calls

Single-flight within one JVM:
  500 requests key=A -> ~1 loader call + many waiters

Multiple pods:
  20 JVMs x 1 loader for key=A -> potentially ~20 loader calls
~~~

Local single-flight reduces same-key duplication on hot keys, yet does not bound **total distinct keys** missing simultaneously; distinct keys can still exhaust DB pools. Combine with source bulkheads and rate limits.

### 10.2. Caffeine LoadingCache Example

~~~java
// CatalogCardCache.java
import com.github.benmanes.caffeine.cache.CacheLoader;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

public final class CatalogCardCache {
    private final LoadingCache<String, CatalogCard> local;

    public record CatalogCard(
            String key, String title, long revision) {}

    public CatalogCardCache(
            BoundedSourceReader<String, CatalogCard> boundedSource) {
        CacheLoader<String, CatalogCard> loader =
                boundedSource::read;
        this.local = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build(loader);
    }

    public CatalogCard get(String key) {
        return local.get(key);
    }
}
~~~

With Caffeine `LoadingCache`, loads for the **same key** are coordinated inside the cache instance; distinct keys can still load concurrently. On loader/source errors, never substitute an empty DTO or fake cached `NotFound`. This snippet only shows local Caffeine—it **does not** coordinate across JVMs or replace Redis L2. `maximumSize`/`expireAfterWrite` are illustrative; measure memory footprint and freshness.

### 10.3. When Redis Fails, Distributed Locks May Fail Too

A system might plan to use Redis leases so only one pod queries DB for a hot key. Yet if **that same Redis** dies, distributed locks become unacquirable too. Never build load protection relying entirely on the failing cache. Always have local single-flight + per-pod source limits and conservative independent global budgets/fallbacks.

### 10.4. Never Let Waiters Block Forever

A hung hot-key loader can trap thousands of waiters. Enforce deadlines, cancellation policies, bounded queues/waiter counts, or request-level rejections. Single-flight does not permit waiter counts to grow unboundedly. If a cached value passed its hard stale limit, never silently feed stale to all waiters just to lower errors.

## 11. Controlled Stale-If-Error: Save the UI, Never Corrupt Transactions

### 11.1. Keeping "Last-Known-Good" Differs from Keeping Fresh Entries

A typical Caffeine L1 uses `expireAfterWrite(30s)`: after 30 seconds, entries expire and may vanish, leaving **no guaranteed old value** during a Redis incident. If business permits stale-if-error up to 5 minutes, keep a **last-known-good store** separate from the fresh cache:

~~~text
Fresh cache:
  Short TTL, served while fresh and meeting revision contract.

Last-known-good store:
  Holds only snapshots verified from trusted source/cache,
  bounded size, retention intentionally exceeding hard stale window.
  During outage: serve only if snapshot age <= hard max age.

Authorization:
  Mandatory per-request check before using either store.
~~~

**Never use retention TTL as hard stale age**: a last-known-good object could be re-put repeatedly from stale Redis resetting `cachedAt`, while the source has not refreshed for hours. Hard age should measure from a trusted `sourceSnapshotAsOf`/revision/generation with exact data scope.

### 11.2. Soft TTL, Hard Age, and Stale Policy

| Milestone | Meaning | Behavior |
| --- | --- | --- |
| Before soft TTL | Snapshot valid per cache policy | Return immediately, no source load |
| Past soft TTL yet before hard limit | Needs revalidation/refresh; keep as backup | Stale only if business permits; bounded source load |
| Past hard limit | Snapshot older than approved limit | Never return, even if Redis/DB failing |
| Source minimum revision > cached revision | Caller just wrote and needs newer revision | Never use stale copy regardless of small age |
| Revoked permission or sensitive decision | Stale allow snapshot invalid per policy | Authoritative read or fail closed |

### 11.3. Fail-Open Scenarios Differ from Stale-If-Error

**Fail-open GET** normally skips cache and **calls source**. **Stale-if-error** returns stored data when dependencies fail, sparing source loads if business approves. Both can combine:

~~~text
Redis error, valid local fresh exists -> return local fresh.
Redis error, last-good within hard budget -> may serve stale.
Redis error, no eligible copy -> request source admission.
Source admission denies -> degraded/503, never flood DB.
Source times out -> stale-if-error strictly per contract.
~~~

For data needing live verification, even a 1-second-old local fresh copy can be invalid. Never apply stale-if-error to cached permission allows or checkout stock.

### 11.4. Do Not Re-Write Last-Known-Good Infinitely

A dangerous scenario:

~~~text
T0  Source snapshot rev41 created.
T1  Redis outage; Caffeine holds rev41.
T2  App puts rev41 back into lastGood on every stale serve.
T3  lastGood TTL continuously resets.
T4  2 hours later system still thinks rev41 is within "5 minutes".
~~~

Never refresh **source** snapshot age merely by re-serving it. Only update `sourceSnapshotAsOf` when the **authoritative source actually creates/verifies a new snapshot**. Use reliable clocks, clock-skew handling, and per-dataset generations; if snapshot age is unknown, fail safe per business rules.

### 11.5. Stale-While-Revalidate Must Not Allow Background Floods

When an eligible stale copy exists, a request can trigger an asynchronous refresh. Yet 10,000 requests triggering refreshes together recreate a stampede. Limit to **one refresh/key/JVM**, cap total running refreshes, source tokens, and deadlines; apply jitter/backoff. When refresh fails, emit metrics instead of looping refreshes unboundedly per request.

### 11.6. Accept Early Errors Over Wrong Answers

If a data scope cannot be served stale and no source admission remains, return `503 Service Unavailable`/`Retry-After` appropriately. **Never** return empty JSON pretending "no products," never authorize actions, and never serve cached denies/allows outside policy.

## 12. Java Example: Policy- and Budget-Driven Fallback Path

The following sample illustrates a **public catalog** read path; never use it for authorization, final pricing, or inventory reservations. Real Spring/Redis components plug in via interfaces so unit tests can inject controlled faults.

### 12.1. Values Carrying Snapshot Provenance

~~~java
// CatalogSnapshot.java
import java.time.Instant;

public record CatalogSnapshot(
        long tenantId,
        long productId,
        String locale,
        long revision,
        Instant sourceSnapshotAsOf,
        String title
) {}
~~~

~~~java
// CatalogKey.java
public record CatalogKey(
        long tenantId, long productId, String locale
) {}
~~~

### 12.2. Cache Ports, Source Port, and Read Policy

~~~java
// RedisCatalogPort.java
import java.util.Optional;

public interface RedisCatalogPort {
    // Optional.empty(): cache lookup succeeded, key absent.
    // RuntimeException: Redis could not verify result.
    Optional<CatalogSnapshot> get(CatalogKey key);
    void put(CatalogKey key, CatalogSnapshot value);
}
~~~

~~~java
// CatalogSourcePort.java
public interface CatalogSourcePort {
    // Throw on DB errors. NotFound must use a distinct typed result
    // in production, never converting source errors into null.
    CatalogSnapshot readFromAuthority(
            CatalogKey key, long minimumRevision);
}
~~~

~~~java
// CatalogReadPolicy.java
import java.time.Duration;

public record CatalogReadPolicy(
        Duration maximumSourceSnapshotAge,
        long minimumRevision,
        boolean allowStaleOnFailure
) {
    public CatalogReadPolicy {
        if (maximumSourceSnapshotAge.isNegative()
                || minimumRevision < 0) {
            throw new IllegalArgumentException("Invalid policy");
        }
    }
}
~~~

In production, `sourceSnapshotAsOf` must accurately reflect value content: if data aggregates multiple tables of differing freshness, a single product timestamp does not cover all fields. `minimumRevision` has meaning within a source-managed domain/scope; never compare versions across systems lacking shared ordering.

### 12.3. Protecting the Source Before Touching the Database

~~~java
// ProtectedCatalogSource.java
public final class ProtectedCatalogSource {
    public record SourceRead(
            CatalogKey key, long minimumRevision) {}

    private final LocalTokenBucket rate;
    private final BoundedSourceReader<SourceRead, CatalogSnapshot> bulkhead;

    public ProtectedCatalogSource(
            LocalTokenBucket rate,
            BoundedSourceReader<SourceRead, CatalogSnapshot> bulkhead) {
        this.rate = rate;
        this.bulkhead = bulkhead;
    }

    public CatalogSnapshot read(
            CatalogKey key, long minimumRevision) {
        // Fast admission; combine with global quota if needed.
        if (!rate.tryTake()) {
            throw new SourceOverloadedException(
                    "Fallback rate budget exhausted");
        }
        return bulkhead.read(new SourceRead(key, minimumRevision));
    }
}
~~~

This is an example of **local protection**. The source loader injected into `BoundedSourceReader` must call `CatalogSourcePort.readFromAuthority(input.key(), input.minimumRevision())`; never drop `minimumRevision` while forwarding. Read operations must be metered and quota-apportioned by query class, tenant, and max pods; source implementations need driver timeouts and must enforce `minimumRevision` on returned values.

### 12.4. Caffeine → Redis → Bounded Source Orchestrator

~~~java
// SourceUnavailableException.java
public final class SourceUnavailableException
        extends RuntimeException {
    public SourceUnavailableException(String message) {
        super(message);
    }
}
~~~

~~~java
// CatalogAccessGuard.java
public interface CatalogAccessGuard {
    void requireReadAccess(long principalId, long tenantId);
}
~~~

~~~java
// ResilientCatalogReader.java
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Clock;
import java.time.Duration;

public final class ResilientCatalogReader {
    private final Cache<CatalogKey, CatalogSnapshot> localFresh;
    private final Cache<CatalogKey, CatalogSnapshot> lastKnownGood;
    private final RedisCatalogPort redis;
    private final ProtectedCatalogSource source;
    private final CatalogAccessGuard guard;
    private final Clock clock;

    public ResilientCatalogReader(
            Cache<CatalogKey, CatalogSnapshot> localFresh,
            Cache<CatalogKey, CatalogSnapshot> lastKnownGood,
            RedisCatalogPort redis,
            ProtectedCatalogSource source,
            CatalogAccessGuard guard,
            Clock clock) {
        this.localFresh = localFresh;
        this.lastKnownGood = lastKnownGood;
        this.redis = redis;
        this.source = source;
        this.guard = guard;
        this.clock = clock;
    }

    public CatalogSnapshot read(
            long principalId,
            CatalogKey key,
            CatalogReadPolicy policy) {

        // Always executes on both HIT and MISS.
        guard.requireReadAccess(principalId, key.tenantId());

        CatalogSnapshot fromL1 = localFresh.getIfPresent(key);
        if (usable(fromL1, key, policy)) {
            return fromL1;
        }

        boolean redisFailed = false;
        try {
            var fromL2 = redis.get(key);
            if (fromL2.isPresent()) {
                CatalogSnapshot snapshot = fromL2.get();
                if (usable(snapshot, key, policy)) {
                    localFresh.put(key, snapshot);
                    // Keep only last-known-good with verified provenance.
                    lastKnownGood.put(key, snapshot);
                    return snapshot;
                }
            }
        } catch (RuntimeException cacheError) {
            // Production must emit metrics per cache error family.
            redisFailed = true;
        }

        // When Redis is failing, prefer serving business-approved local snapshot
        // to conserve source capacity.
        if (redisFailed && policy.allowStaleOnFailure()) {
            CatalogSnapshot stale = lastKnownGood.getIfPresent(key);
            if (usable(stale, key, policy)) {
                return stale;
            }
        }

        try {
            CatalogSnapshot loaded =
                    source.read(key, policy.minimumRevision());
            if (!usable(loaded, key, policy)) {
                throw new SourceUnavailableException(
                        "Source snapshot violates freshness contract");
            }

            localFresh.put(key, loaded);
            lastKnownGood.put(key, loaded);

            try {
                redis.put(key, loaded);  // best-effort cache fill
            } catch (RuntimeException cacheWriteError) {
                // Metric + alert, do not fail valid source result.
            }
            return loaded;
        } catch (SourceOverloadedException
                 | SourceUnavailableException e) {
            // Do not swallow other errors like NotFound/AccessDenied.
            if (policy.allowStaleOnFailure()) {
                CatalogSnapshot stale = lastKnownGood.getIfPresent(key);
                if (usable(stale, key, policy)) {
                    return stale;
                }
            }
            throw e;
        }
    }

    private boolean usable(
            CatalogSnapshot snapshot,
            CatalogKey key,
            CatalogReadPolicy policy) {
        if (snapshot == null
                || snapshot.sourceSnapshotAsOf() == null
                || snapshot.tenantId() != key.tenantId()
                || snapshot.productId() != key.productId()
                || !snapshot.locale().equals(key.locale())
                || snapshot.revision() < policy.minimumRevision()) {
            return false;
        }

        Duration age = Duration.between(
                snapshot.sourceSnapshotAsOf(), clock.instant());
        return !age.isNegative()
                && age.compareTo(
                        policy.maximumSourceSnapshotAge()) <= 0;
    }
}
~~~

### 12.5. Reading the Example's Assumptions Accurately

This example intentionally **does not implement** a full production system. In real use you need:

1. **Apply strictly to public catalogs:** check permissions at `CatalogAccessGuard` before hits; for permission-sensitive snapshots, never allow stale on failure to verify permissions.
2. **Configure two independent Caffeine caches:** `localFresh` has short TTL; `lastKnownGood` has retention longer than hard age with bounded size/weight. Never "refresh `cachedAt`" when serving stale.
3. **Preserve true source provenance:** `sourceSnapshotAsOf` and `revision` must come from valid snapshots; never use Redis fill time as DB commit time.
4. **Control source errors:** DB adapters must translate only **transport/unavailable errors** into `SourceUnavailableException`. Authoritative NotFound and AccessDenied must follow separate outcomes/exceptions; never caught and fallen back to stale 200.
5. **Throttle source before loader:** `ProtectedCatalogSource` bounds local rate and concurrency. Add source timeouts, cancellations, global budgets, per-tenant fairness, retries, and metrics.
6. **Guard PUT Redis races:** an old loader can complete after writer invalidation. Use versioned keys/epochs or revision fences before production rather than unconditional `redis.put(key, loaded)`.
7. **Propagate deadlines:** the example passes no request deadline, so latency SLOs are not yet enforced; integrate timeouts/cancellations across HTTP/Redis/DB layers.
8. **No fake source nulls:** `readFromAuthority` must never return `null` on DB timeouts; catalogs allowing NotFound need typed results and dedicated negative-cache policies.
9. **Bean configuration:** classes here are standalone files in suitable packages; use Caffeine and Java 17 dependencies, plus Spring at controller/service layers when wiring the app.

**Learning point:** every request must evaluate **"can stale be used?"** and **"is budget left to read source?"** before falling back. A short `try { return redis.get() } catch (...) { return repository.get() }` is inadequate for systems under load.

## 13. Spring Cache and CacheErrorHandler: Convenient, Not a Quota Manager

Spring Cache separates caching concerns from business logic. However, Redis errors inside `@Cacheable` fail requests by default; a custom fail-open `CacheErrorHandler` lets Spring run the method (like a normal cache lookup miss path), **yet does not automatically cap DB calls**.

### 13.1. Four Distinct Error Operations

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

public final class CatalogCacheErrorHandler
        implements CacheErrorHandler {

    private boolean isBestEffortRead(Cache cache) {
        return "publicCatalogCards".equals(cache.getName());
    }

    @Override
    public void handleCacheGetError(
            RuntimeException error, Cache cache, Object key) {
        // Record cache=get,error metric; never log raw key.
        if (!isBestEffortRead(cache)) {
            throw error;
        }
        // On normal cache lookup path, allow proceeding
        // to method/source, yet source MUST still enforce admission.
    }

    @Override
    public void handleCachePutError(
            RuntimeException error,
            Cache cache, Object key, Object value) {
        if (!isBestEffortRead(cache)) {
            throw error;
        }
        // Drop failed cache fill for best-effort values.
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException error, Cache cache, Object key) {
        // Eviction failure can leave post-commit stale data:
        // must detect + repair, never swallow arbitrarily.
        throw error;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException error, Cache cache) {
        // Clear may be partial, needs reconciliation.
        throw error;
    }
}
~~~

This snippet stresses **the difference between GET/PUT and EVICT/CLEAR**. In production, add metrics and post-DB-commit invalidation error handling; throwing on eviction failure does not roll back an already-committed DB transaction. Without an outbox/reconciliation, full correctness guarantees are incomplete.

### 13.2. Registering Properly via CachingConfigurer

~~~java
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CatalogCachingConfig implements CachingConfigurer {
    @Override
    public CacheErrorHandler errorHandler() {
        return new CatalogCacheErrorHandler();
    }
}
~~~

An arbitrary bean implementing `CacheErrorHandler` is not always picked up automatically by Spring; verify caching infrastructure configuration. With multiple managers, target the exact region and cache manager. Never apply a "public" allowlist to DTOs containing permission-sensitive fields.

### 13.3. Limitations of `@Cacheable(sync=true)`

With `@Cacheable(sync=true)`, Spring may invoke `Cache.get(key, Callable)`, differing from the non-sync path. Provider errors, loader errors, and `Cache.ValueRetrievalException` wrapping have specific semantics; **never assume swallowing GET errors automatically re-runs the loader identically**. Test your exact provider/version and never use annotations as the source-quota enforcement layer. Put source bulkheads/rate limiters **inside the loader service all misses traverse**, or write explicit orchestration as in Section 12.

### 13.4. Spring Cache Does Not Prevent Self-Invocation

A method calling `this.loadCached()` inside the same bean bypasses the caching proxy; hits, misses, and handlers will not fire as expected. Test through `ApplicationContext` and separate façades → cached reader beans. Likewise, authentication/authorization and min-revision gates must run on cache hits too, not solely inside `@Cacheable` method bodies.

## 14. Post-Outage Recovery: "Healthy" Redis Does Not Mean the System Is Safe

### 14.1. Three Distinct Phases

~~~text
Phase A — Redis outage:
  GET errors, breaker open, partial traffic hits L1/stale/source.

Phase B — Redis reconnects yet cache is empty/cold:
  GET succeeds yet mostly MISSes.
  Source still bears heavy load as keys refill.

Phase C — Cache warms gradually:
  Hit ratio improves, source fallbacks drop.
  Still need to verify value revisions/TTLs and L1 consistency.
~~~

A breaker watching only Redis network failures can close right in Phase B and send floods of requests to Redis. Redis works yet keys miss, so **the source stampede continues**. Never disable source admission the moment Redis `PING` returns OK.

### 14.2. Stepping Back to Normal Incrementally

~~~mermaid
flowchart TD
    A["Redis endpoint healthy"] --> B["Half-open limits probes"]
    B --> C{"Latency/error rate within threshold?"}
    C -->|No| D["Backoff + continue degraded mode"]
    C -->|Yes| E["Start controlled cache refill"]
    E --> F["Prioritize hot keys / critical traffic"]
    F --> G["Monitor cache hits + source QPS"]
    G --> H{"Source and Redis stable?"}
    H -->|Not yet| I["Keep source limits / slow refill speed"]
    I --> G
    H -->|Yes| J["Exit incident mode per policy"]
~~~

**Never** let 50 pods scan/warm all product IDs on startup, hitting the DB with 50× traffic. When prewarming is needed, use a coordinator producer or distributed work queue independent of Redis outages, with global concurrency bounds ordered by hot-key popularity. You can warm a very small subset and let real traffic populate the rest via single-flight/admission.

### 14.3. TTL Jitter and Admission After Warmup

If all keys refill in the same minute with a fixed 60-second TTL, they can all expire together in the next minute. Use appropriate TTL jitter (without exceeding hard freshness limits) and paced warmups to avoid a **second wave** after recovery.

### 14.4. Restoring Old Versions Risks Regression

During an outage, a local loader might hold snapshot rev41 while the DB is already at rev42. When Redis recovers, never push last-known-good rev41 back into Redis unconditionally. Cache refills must come from trusted source/snapshot revisions or use versioned keys/revision fences. If a `rev42` outbox event is pending, apply in order or use monotonic generations.

### 14.5. Recovering Pod L1s

A pod holding stale Caffeine L1 still serves cache hits without querying the newly recovered Redis. You need hard TTLs, revision reconciliation, durable invalidation events, or min-revision bypasses. Redis recovering does not automatically refresh Caffeine entries; CDNs/browsers also have their own freshness.

### 14.6. Do Not Forget Distributed Coordination State

If Redis only caches derived data, it can be rebuilt from the DB. If the same cluster also stores idempotency state, locks, rate limiters, or queues needing durability, **never assume after an outage they can be rebuilt safely**. Classify Redis workloads, inspect persistence/failover/replication semantics, and isolate best-effort cache ops from side-effecting coordination state.

## 15. API Responses When Source Budgets Run Out

### 15.1. Do Not Use One Status Code for Every Outcome

| Situation | Appropriate Contract Response |
| --- | --- |
| Catalog has permitted last-good | Return 200 with snapshot and metadata/as-of/degraded signal if API declares it |
| Endpoint can omit recommendations | Return core content with `recommendationsUnavailable=true` or clearly omit widget |
| Fallback exceeds source admission | Return temporary errors like 503/429 per semantics and gateway rules; consider `Retry-After` |
| Source DB unavailable, no valid stale | 503 or appropriately mapped downstream error, never 404 |
| Product truly absent at source | 404/typed NotFound per contract, never inferred from cache timeout |
| Permissions unverifiable | Reject operation per policy, never return old cached allow |
| Mutation committed DB, cache eviction failed | Separate mutation outcome from invalidation repair; avoid retrying side effects |

**Choosing 429 vs 503 matters:** 429 usually tells callers they exceeded a quota/rate limit, whereas 503 states the service is temporarily unavailable. Never assume every 503 always carries `Retry-After` or that every client obeys it; bound client/gateway retries and add jitter.

### 15.2. Example Metadata for Degraded Public Responses

~~~json
{
  "product": {
    "id": 982,
    "title": "Desk"
  },
  "freshness": {
    "mode": "LAST_KNOWN_GOOD",
    "sourceRevision": 41,
    "sourceSnapshotAsOf": "2026-12-05T03:00:00Z",
    "isDegraded": true
  }
}
~~~

Illustrative schema. If clients do not support this field, design backward compatibility rather than silently switching a `200` body from fresh to stale while UI labels it "updated live." Never leak tokens/PII in diagnostics; never use unverified snapshot timestamps.

### 15.3. Retry-After and Avoiding Synchronized Retries

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json
Cache-Control: no-store

{"code":"TEMPORARILY_UNAVAILABLE","retryable":true}
~~~

`Retry-After: 3` is an example; clients need exponential backoff + jitter and bounded total attempts. `Cache-Control: no-store` on error responses prevents HTTP/CDNs from caching failure notices unexpectedly. Never use `Retry-After` to tell tens of thousands of clients to retry at the exact same second without jitter.

### 15.4. Prevent HTTP Caches from Prolonging an Incident

HTTP/CDN caches have independent policies. A 503 response must not be cached unintentionally and re-served after Redis/DB recover; similarly, stale 200 responses need `Cache-Control`/ETag/`Vary` matching freshness and variants. If browsers still hold fresh copies, Redis invalidation does not make browsers call origin immediately. Verify the full L1→L2→HTTP path against the freshness contract.

## 16. Metrics and SLOs in Degraded Mode

A fail-open design lacking metrics can produce **high HTTP 200 alongside rising DB p99 and stale cache data**. Measure at least four dimensions: availability, source safety, freshness, and cost.

### 16.1. Key Signals

| Tier | Metric | Meaning |
| --- | --- | --- |
| HTTP | RPS, 2xx/4xx/5xx, degraded 200, p95/p99 | What users experience on fallback or rejection? |
| Caffeine L1 | Hits, misses, stale served, hard-age rejects, load count | How much traffic is local cache shielding? |
| Redis | GET/PUT timeouts, connection failures, breaker state, hit/miss | Is Redis failing or merely cold? |
| Source admission | Rate tokens used/rejected, bulkhead permits, in-flight/queue | How many requests are permitted to touch source? |
| Source | Actual QPS, CPU, pool usage, IOPS, query p95/p99 | Exceeding safe source capacity? |
| Retries | Attempts/request across driver/service/gateway | Is retry amplification happening? |
| Coalescing | Loaders per key, waiter counts, duplicate work avoided | Are hot-key stampedes curbed? |
| Business | Minimum revision violations, stale age, NotFound correctness | Are fallbacks honoring contracts? |
| Cache recovery | Redis warm hit ratio, prewarm QPS, source misses post-reconnect | Is there a second miss wave? |
| Event pipeline | CDC/outbox lag, invalidation failures, L1 epoch discrepancy | Have caches converged post-commit? |

### 16.2. Setting Proper Success Criteria

Illustrative acceptance criteria during a Redis outage:

~~~text
Source total QPS <= measured safe budget for each query class.
Source in-flight <= configured global/pod bound.
No accepted checkout/permission action from stale data.
Public catalog stale returned only within hard age.
No DB/source timeout incorrectly turned into 404.
Cache outage recovery does not cause a second DB overload.
No unbounded thread/request queue growth.
API degraded/rejected behavior is visible in metrics.
~~~

An outage raising 503 rates briefly can still be a **correct design** if early rejections protect the source and keep essential flows up. A "100% HTTP 200" design that knocks the DB offline cluster-wide 30 seconds later is far worse.

### 16.3. Freshness and Load Must Be Measured Together

Enabling stale-if-error drops source QPS while potentially raising snapshot age. Disabling stale improves accuracy while raising load. Enforce **two simultaneous limits**: source safety budget and maximum staleness per workflow. When both cannot be satisfied, degrade/reject by business priority; never hide the trade-off behind one average metric.

### 16.4. Avoid Unbounded-Cardinality Labels

Use finite labels such as `workflow`, `layer`, `error_type`, `fallback_outcome`, `provider`, `pool`. Never place raw cache keys, user IDs, arbitrary query strings, unbounded tenant IDs, tokens, or JSON values in Prometheus/Micrometer labels. Use sampled traces/redacted structured logs when investigating specific keys.

## 17. Outage Testing: Proving the DB Is Not Overwhelmed

Code and tests above are **training examples**, not built in STEP 4. Before release, write integration tests on real Spring/Caffeine/Redis/DB versions alongside fault injection and representative load tests.

### 17.1. Unit Test: Semaphore Rejects Before Calling Loader

~~~java
// BoundedSourceReaderTest.java (JUnit 5)
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class BoundedSourceReaderTest {
    @Test
    void rejectsSecondCallWhileOneSourceReadIsInFlight()
            throws Exception {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger calls = new AtomicInteger();

        BoundedSourceReader<String, String> reader =
                new BoundedSourceReader<>(1, key -> {
                    calls.incrementAndGet();
                    started.countDown();
                    try {
                        if (!release.await(2, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Test source was not released");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(e);
                    }
                    return "source-value";
                });

        Thread first = new Thread(() -> reader.read("A"));
        first.start();
        assertTrue(started.await(2, TimeUnit.SECONDS));

        try {
            assertThrows(SourceOverloadedException.class,
                    () -> reader.read("B"));
            assertEquals(1, calls.get());
        } finally {
            release.countDown();
            first.join(2_000);
        }
        assertFalse(first.isAlive());
    }
}
~~~

The test uses `CountDownLatch` to control scheduling and timeout thresholds **solely to avoid test hangs**, never `Thread.sleep(...)` hoping to catch races. It proves one JVM blocks a second loader call while a permit is held; it does not prove global source quotas or sustainable DB throughput.

### 17.2. Testing Spring Cache Does Not Fall Back Unboundedly

A fake `Cache` can throw on `get`; `@Cacheable` with `CacheErrorHandler` allows skipping GET errors and calling the method. Yet the loader must go through `ProtectedCatalogSource`. Scenario:

~~~text
Cache provider: every GET throws RuntimeException.
Business loader: receives 1,000 concurrent requests.
Source budget: 10 in-flight/pod and appropriate token budget.

Must verify:
  - Handler receives GET errors and never fakes NotFound.
  - Actual Source.read never exceeds maxInFlight.
  - Requests past budget reject/degrade rather than waiting infinitely.
  - Source errors are never cached as Missing.
  - Cache PUT errors never discard valid source-loaded results.
  - EVICT/CLEAR failures still trigger alerts/repairs.
~~~

With `@Cacheable(sync=true)`, test `Cache.get(key, Callable)` specifically against the real provider; do not assume callback paths match non-sync. Never test on manually `new`-instantiated Java objects skipping the Spring AOP proxy.

### 17.3. Testing Redis Outages Phase by Phase

| Phase | Simulated Impact | Measurable Expectation |
| --- | --- | --- |
| Normal | Redis healthy, high hit ratio | DB baseline and p99 stable |
| Rising timeouts | 30–80% Redis calls slow | Cache timeouts/breaker trip, source budget unmultiplied |
| Redis disconnected | 100% cache GET errors | Last-good within hard age, bounded source, early rejects |
| L1 lacks value | Fresh cold pod starts | Loaders/gateway retries never exceed DB budget |
| DB also slow | Source latency increases 10× | Bulkheads/queues protect pool, no zombie queries |
| Redis reconnects | Endpoint healthy yet keyspace cold | Paced prewarm, source quotas remain active |
| Redis warms up | Hit rate rises | Step down degraded mode conditionally, no traffic dump |
| CDN/browser stale | HTTP responses remain fresh | Never claim globally fresh data just because Redis recovered |

### 17.4. Testing One Hot Key vs Many Distinct Keys

~~~text
Case HOT:
  5,000 concurrent requests for product A.
  Verify single-flight reduces loader calls/key.
  Waiter count/deadlines must be bounded.

Case WIDE:
  5,000 requests for 5,000 distinct product IDs.
  Single-flight does not coalesce; source rate/concurrency
  must bound load; shed request count clearly metered.
~~~

Testing only hot keys makes systems look great while failing under high-cardinality filter/search queries. Also test tenant fairness so one client sending random keys cannot burn the entire DB fallback quota.

### 17.5. Testing Stale-If-Error Exact Hard Limits

~~~java
// Pseudocode test oracle for ResilientCatalogReader.
// Fixed Clock, in-memory Caffeine fake, and failing fake Redis.
// With snapshotAsOf = now - 4 minutes:
//   policy.maxAge=5m, allowStale=true -> usable.
// With snapshotAsOf = now - 6 minutes:
//   policy.maxAge=5m -> unusable.
// With snapshot revision=41, minRevision=42:
//   unusable even if age=1s.
// When accessGuard denies:
//   absolutely never return cached value.
// When source already confirmed NotFound:
//   never arbitrarily return stale Found.
~~~

Use `Clock.fixed` or an injected clock to test exact boundaries; tests should also handle future timestamps/clock skew. When APIs support stale-if-error, verify clients receive proper `isDegraded`/`sourceSnapshotAsOf` metadata and browsers/CDNs do not extend stale copies beyond contract.

### 17.6. Testing Timeouts Do Not Leak Permits or Create Zombie Work

Simulate loaders throwing exceptions, DB driver timeouts, thread interrupts, and client cancellations. Verify permits release in `finally`, no requests wait infinitely, and sources actually stop/bound work after client deadlines. Never assume `CompletableFuture.orTimeout` cancels running SQL; verify exact driver/network behavior.

### 17.7. Testing Multiple Pods and HPA

~~~text
Cluster-wide safe fallback limit: 800 reads/s.
Initial pods: 10; HPA scales to: 40.

If local budget = 80/pod:
  40 pods x 80 = 3,200 reads/s -> wrong.

If local budget calculated at max pods = 20/pod:
  40 pods x 20 = 800 reads/s (before bursts/retries).

Must verify:
  Actual quotas, autoscale, uneven traffic, shared DB clients,
  source retry attempts, per-tenant fairness, and headroom.
~~~

If using a global limiter, test losing connectivity to the limiter/control plane. Limiter failure policies must never turn into unlimited DB fallbacks. Never use the failing Redis itself as the **sole** load-shedding coordinator.

### 17.8. Testing Invalidation and Snapshot Revision Races

~~~text
Reader A: cache miss, DB SELECT rev41, barrier before cache PUT.
Writer B: DB COMMIT rev42, invalidates cache key/epoch.
Reader A: resumes PUT rev41.
Reader C: GET requiring minimumRevision=42.

Expected:
  - Never serve rev41 to C.
  - If using versioned keys, A writes into epoch41 namespace.
  - If using fences, never overwrite rev42 with rev41.
  - Do not send all traffic to primary per key
    if business only needs bounded staleness.
~~~

Code with a source limiter that regresses caches can still show great p99 while **serving wrong data**; test performance and correctness independently.

## 18. Runbook for Responding to Redis/Cache Outages Without Crashing DB

### 18.1. Before Incidents: Prepare Budgets and Fallbacks

1. **Measure baselines and safe capacity:** publish DB/source QPS, in-flight, connection pools, p95/p99, query classes, and write headroom.
2. **Segment traffic by criticality:** catalog, search, dashboards, checkout, permissions, and batch jobs must not share one unbounded budget.
3. **Rehearse failure modes:** Redis timeout/partition, empty Redis cache, slow source, CDC lag, stale L1, HPA scale-out, gateway retries.
4. **Install guardrails:** deadlines, breakers, source admission, bounded queues, single-flight, hard stale limits, and load shedding.
5. **Assign owners:** product owners approve stale-eligible data; DB/on-call own safe capacity; security approves fail-closed paths.
6. **Keep independent load-shedding controls:** feature flags/cache bypass/throttles that do not depend on the failing Redis to toggle.

### 18.2. When Redis Starts Timing Out

~~~text
Signal:
  redis_get_error_ratio rising
  cache_latency_p99 rising
  source_fallback_started rising

Action:
  Confirm cache GET errors rather than cache misses.
  Check Redis network/CPU/topology, app pools, serialization.
  Activate bounded fallback + approved soft/hard stale policies.
  Reduce retry amplification at drivers/gateways.
  Watch DB source QPS/concurrency immediately.
~~~

Never fix this by **raising Redis timeouts indefinitely**: that holds threads longer and delays source fallbacks. Nor arbitrarily slash timeouts so low that healthy Redis requests abort and cause synthetic miss storms.

### 18.3. When DB Approaches Its Safe Threshold

Prioritize writes and mandatory authoritative reads. Trim admission for catalog/search, pause non-urgent refreshes/backfills, serve labeled stale **for approved workflows only**; if no valid stale exists, shed load fast. Never silently turn "failed to load recommendations" into "no products exist" or "cannot verify permissions" into "allowed."

### 18.4. When Both Redis and DB/Source Are Unavailable

No single generic fallback keeps every API up. Public static pages may serve published snapshots with hard ages; sensitive reads/transactions must fail closed or reject. HTTP/CDNs also have separate stale policies—ensure user-specific info never leaks across tenants. Re-verify post-outage because stale cached values may have aged past the moment Redis disconnected.

### 18.5. When Redis Reports Recovered

**Do not immediately turn off breakers/source quotas.** Check hit ratios, keyspace capacity, Redis memory, cache write errors, and source misses; probe HalfOpen boundedly and step traffic back up. Prewarm hot keys with coordination rather than scanning the entire DB from every pod. Monitor DB p99 and source rates while caches remain cold.

### 18.6. When Caches Are Warm Yet Staleness Persists

Reconcile revisions/epochs for critical keys, pod Caffeine L1s, and HTTP caches. Lost invalidation events, read replica lag, or old loaders writing post-eviction can cause staleness even with zero Redis errors. Fix via source of truth/versions; avoid wiping the entire cluster cache if clearing triggers another miss storm.

### 18.7. Postmortem and Improvements

Document:

| Postmortem Question | Evidence Needed |
| --- | --- |
| How many requests actually hit the source? | DB QPS/attempts, pool saturation, retry counts |
| Which guardrails fired? | Rate limiter rejects, bulkhead in-flight, breaker transitions |
| Any correctness/security flaws? | Stale violations, authz decisions, false 404s |
| What did users experience? | API 200 degraded/503, p95/p99, duration |
| Was there a post-recovery source spike? | Cold hit ratio, warmup rate, DB QPS post-reconnect |
| Did multi-pod coordination work? | Per-pod Caffeine age/revision, epoch/CDC lag |
| Did outage stay within approved budgets? | Commit-to-visible lag, snapshot age, last-good hard age |

Never declare "Redis outage lasted 2 minutes yet 200 rate stayed 99%" as proof of success if the DB exhausted resources afterward or the app served stale past allowed limits.

## 19. Practical Scenarios and Diagnostics

### A. Redis Dies, Catch-All Fallback Overloads DB

Application handles 8,000 GET/s, 96% Redis hit. A developer adds `catch(Exception) { return repository.find(...) }` so the API stays error-free. During a Redis outage, DB jumps from hundreds of reads/s to thousands, pools time out, and write endpoints suffer too.

**Analysis:** Unbounded fail-open causes cascading failure. Add short cache timeouts inside deadlines, bounded source admission, source circuit breakers, load shedding, and stale-if-error **strictly for approved data**. Measure actual source attempts, not just HTTP successes.

### B. Open Circuit Breaker Sends All Traffic to Source

Redis breaker flips `Open` and service logic goes straight to the DB on every request without acquiring tokens.

**Analysis:** The Redis breaker protects **Redis**, not **the DB**. Fallbacks still must pass through rate limiters, bulkheads, and workload priorities. Test outages with the breaker open, not just verifying state transitions.

### C. 20 Pods Each Allow 100 Fallback Reads/s

DB tolerates only 500 extra reads/s. Devs configure a 100 reads/s limiter per pod and see single-pod tests pass. Across 20 pods, total reaches 2,000 reads/s.

**Analysis:** Local quotas multiply by pod count. Allocate by **max HPA replicas** or an independent global source budget; test autoscale, uneven traffic, driver retries, and shared workloads.

### D. Local Single-Flight Works, Yet Keys Are All Distinct

5,000 requests for product A coalesce to one loader/JVM. After a Redis outage, 5,000 requests query 5,000 random product IDs and the DB still overloads.

**Analysis:** Single-flight protects against hot-key stampedes, not **wide-key miss storms**. Enforce aggregate rate/concurrency budgets, query admission, cache admission policies, and prevent keyspace pollution.

### E. Stale Cache Exists Yet Caffeine Already Expired

A team sets Caffeine TTL to 30 seconds and announces "when Redis fails, serve stale up to 5 minutes." In practice, `getIfPresent` finds nothing after 30 seconds, sending every request to the DB.

**Analysis:** Fresh cache expiration and last-known-good retention are two separate policies. To support stale-if-error, keep a backup store with dedicated hard-age and memory bounds, or snapshots outside the failing tier. Never reset source snapshot age on stale re-serves.

### F. Stale-If-Error Turns Into "Stale Forever"

Code returning snapshot rev41 from local cache always `put`s the same snapshot back, resetting entry TTL by 5 minutes. A Redis outage lasts two hours, and the API keeps thinking the value is "under 5 minutes old."

**Analysis:** Never measure age from re-cache time. Keep trusted `sourceSnapshotAsOf`/revisions and enforce hard limits before every serve. Past the limit, reject/degrade per contract.

### G. Catalog Stale Used for Payment Decisions

Product page holds price 899,000 VND from cache; pricing authority updated the price. Checkout uses that same cached value to compute the order total.

**Analysis:** Display prices may go stale per business policy, yet checkout prices must come from verified quotes/authorities. When the pricing source fails, never finalize amounts from local fallback snapshots.

### H. Stale Permission Allow After Revocation

Admin revokes permissions in DB; Redis is down and Caffeine L1 holds `canApprove=true`. Service uses last-good to preserve availability and accepts the action.

**Analysis:** This is a security flaw, not safe cache fail-open. Perform authoritative policy checks or fail closed; isolate permission caches from public catalogs and forbid global stale-if-error overrides.

### I. Redis Recovers Yet Source Remains Flooded

Redis primary responds again, yet keyspace is nearly empty. Circuit breaker closes, most GETs miss, and thousands of loaders fire concurrently.

**Analysis:** Reconnecting is not restoring hit rate. Keep source quotas active during cold cache phases, prewarm with pacing, prioritize hot keys, watch DB QPS/p99, and only then exit degraded mode.

### J. Synchronized Expiry Triggers a Second Wave

After restart, 100,000 keys load within 10 seconds, all with a 60-second TTL. Exactly one minute later, they expire together and hit the DB with a second spike.

**Analysis:** Use TTL jitter/refresh pacing where contracts allow, coalesce hot keys, and bound loaders. Avoid picking huge TTLs just to dodge load if that breaks freshness SLOs.

### K. Source Request Times Out Yet DB Query Keeps Running

HTTP request times out at 800 ms, yet the JDBC query holds a connection for 10 more seconds because driver cancellation failed. API throughput collapses even though active HTTP requests look small.

**Analysis:** Application deadlines do not automatically stop DB work. Configure query/network timeouts, test cancellation, monitor active SQL sessions, and ensure bulkhead permits reflect still-living backend work.

### L. Redis Timeout Treated as Cache Miss and Stored as Missing

Cache GET throws; service catches all exceptions returning `Optional.empty()`, then negative-caches `Missing`. All requests for one minute get 404 for existing products.

**Analysis:** Separate cache errors, cache misses, authoritative NotFound, and source unavailable. Never negative-cache transport errors or replica lag. On CREATE, invalidate related negative keys.

### M. Global Rate Limit Depends on the Same Failing Redis

DB fallback is throttled by a Lua token bucket on the cache Redis cluster. During a Redis outage, rate-limit lookups fail too; code defaults to "allow all" to avoid blocking requests.

**Analysis:** Load-shedding mechanisms must survive cache failures. Use conservative local limits, distributed quotas in another failure domain, or explicit reject/degrade failure policies; never let limiter failures create unlimited fallbacks.

### N. HPA Scale-Out Multiplies Local Fallback Capacity

Autoscaler scales from 8 to 48 pods due to high CPU. Each pod holds `Semaphore(50)`, raising allowed in-flight source reads from 400 to 2,400 right when the DB is struggling.

**Analysis:** Size quotas to max pods and total connection budgets; web autoscaling does not scale the database. Track cluster-wide source attempts/concurrency and reserve capacity for writes.

### O. Driver, Application, and Gateway Retries Fire Together

A failing Redis GET spawns 2 Redis attempts, a failing DB fallback spawns 3 DB attempts, and the gateway retries the entire HTTP request twice; true backend operations far exceed request counts.

**Analysis:** Enforce an **end-to-end** retry budget/deadline, cap each layer, add backoff+jitter, and retry only idempotent/replay-safe operations. Source admission must charge actual attempts, not issue one token per logical request and retry infinitely.

### P. Last-Known-Good Refreshed from Stale Replica

Primary DB is at rev42; read replica lags 30 seconds at rev41. Redis outage makes the service reload rev41 from the replica, write `cachedAt=now`, and treat it as a fresh snapshot.

**Analysis:** Cache entry age is not source snapshot age. If workflows require rev42, route to primary/wait for replica within deadline; never write old source data into newer versions/namespaces. Stale policies must measure from source commit or trusted snapshots.

### Q. Client `Retry-After` Without Jitter

Service returns 503 with `Retry-After: 3` to 100,000 clients. Everyone retries at second 3 together, slamming recovering Redis/DB again.

**Analysis:** Servers need admission/throttling; clients/gateways need backoff + jitter and bounded retry counts. Never rely on one header to coordinate synchronized retries.

### R. One Tenant Exhausts Every Tenant's Quota

Tenant A sends random query filters, missing across tens of thousands of distinct keys and taking almost all fallback tokens. Tenant B cannot read product details even at 20 requests/s.

**Analysis:** Enforce tenant/query-class fairness, query input/cost caps, cache admission policies, curb deep pagination, and reserve quotas for core paths. Never put raw tenant IDs or cache keys in high-cardinality metric labels.

### S. Redis L2 Fixed Yet Caffeine L1 Stays Stale

After an external UPDATE and Redis invalidation, pod A holds rev41 in Caffeine. Redis loaded rev42, yet pod A hits L1 and never asks Redis.

**Analysis:** Each L1 has independent TTL/revision/invalidation lifecycles. Use durable events/reconciliation/hard-age and multi-pod tests; Redis recovery does not sync local caches. Read-your-writes requires explicit `minRevision`/bypass.

### T. One Source Breaker Opens for Both Catalog and Checkout

A service-wide DB read breaker opens due to catalog search overload, blocking checkout writes/permission checks even though a dedicated transaction pool still has capacity.

**Analysis:** Partition failure domains by query class, source pools, transaction criticality, and breaker scope. Catalog admission must leave write headroom, while never pretending logical breakers save shared DB CPU without real workload isolation.

## 20. Checklist: Avoiding Dumping All Load onto the Source

### 20.1. Know the Source and Set Limits

- [ ] Measured **safe source QPS/concurrency**, CPU/IOPS/connection pools per query class—not guessed from pod counts.
- [ ] Calculated remaining source load under **100% Redis loss** and **healthy Redis with cold cache**.
- [ ] Reserved headroom for writes, critical reads, batch/replication, and anomalies.
- [ ] Identified max HPA pod counts; local quotas do not multiply past global budgets.
- [ ] Partitioned budgets by tenant/workload, preventing search/reports from starving checkout.
- [ ] Included retries and background refreshes/prewarms in real source load calculations.

### 20.2. Protect the Source on Cache Miss/Error

- [ ] Cache timeouts are low enough for deadlines **without prematurely cutting healthy Redis**.
- [ ] Cache GET errors are separated from cache misses and authoritative NotFound.
- [ ] Open Redis circuit breakers still pass through source admission—never unlimited fallbacks.
- [ ] Source concurrency bulkheads and rate limiters exist; queues/waiters are bounded.
- [ ] Load-shedding quota mechanisms stay safe when Redis is unavailable.
- [ ] Single-flight coalesces hot-key loads; source budgets handle wide-key misses too.
- [ ] Retry budgets, backoff/jitter, cancellation, and DB query timeouts are measured end-to-end.
- [ ] When source budgets run out, requests reject/degrade cleanly without infinite waiting.
- [ ] Critical writes/authoritative decisions never let best-effort cache fallbacks break invariants.

### 20.3. Staleness and Business Correctness

- [ ] Business owners approved which flows permit stale-if-error and which must fail closed.
- [ ] Soft TTL and hard stale age are separated; last-known-good storage has enough retention/capacity.
- [ ] Hard stale age tracks authoritative snapshot provenance, not just cache put time.
- [ ] Serving stale never resets source snapshot timestamps or extends hard age.
- [ ] Access guards/tenant scopes run **before** local cache hits and stale fallbacks.
- [ ] Read-your-writes/minimum revisions are enforced after recent writes.
- [ ] Never use cached permission allows, checkout prices/stock, or coordination state to decide when sources cannot verify.
- [ ] Redis/source errors never convert into `Optional.empty()`/404/fake negative caches.
- [ ] Eviction failures, stale repopulation, and multi-pod L1 lag have version/epoch/repair mechanisms.

### 20.4. Redis Recovery and Cache Capacity

- [ ] Healthy Redis probes are never equated with a warm keyspace.
- [ ] Half-open breakers enforce probe limits and jitter so pods do not reconnect together.
- [ ] Prewarming is coordinated, source-budgeted, and hot-key-prioritized; never full-warm from every pod.
- [ ] Source limiters stay on while Redis is cold, lifting incident caps only once the source stabilizes.
- [ ] TTL jitter/refresh pacing curbs next-cycle stampedes without exceeding hard freshness limits.
- [ ] Old source snapshots never replay into Redis after recovery once revisions/epochs changed.
- [ ] Hard TTL/reconciliation exists for Caffeine L1 on pods that missed invalidation events.
- [ ] Redis/Caffeine memory/eviction capacity covers overlapping generations.
- [ ] Derived cache Redis workloads are separated from coordination state (locks/idempotency/quotas) before planning rebuilds.

### 20.5. Spring, Testing, and Monitoring

- [ ] `CacheErrorHandler` has per-cache-name/operation policies; never unconditionally swallows all GET/PUT/EVICT/CLEAR.
- [ ] `@Cacheable(sync=true)` is tested against the real provider/version, not assumed to fail open identically to non-sync.
- [ ] Source bulkheads and rate limits sit in every request's loader path, not only controller happy paths.
- [ ] Tested through Spring proxies/`ApplicationContext` rather than `new`ing beans assuming AOP ran.
- [ ] Tested Redis timeouts, hard outages, cold recovery, DB timeouts, and source replays/retries.
- [ ] Tested hot-key and wide-key storms, queue capacity, permit releases, and source cancellation.
- [ ] Tested multi-pod/HPA with global budgets, limiter dependency failures, and tenant fairness.
- [ ] Tested stale max age/min revision, missing vs unavailable, permission revocation, and transaction correctness.
- [ ] Measured API p95/p99, Redis errors/hits/misses, source QPS/concurrency, admission rejects, retries, and stale violations.
- [ ] Metrics/logs use finite labels, excluding PII, secrets, or raw cache keys.
- [ ] Runbooks name owners, thresholds, rollout/rollback, degraded modes, and exact recovery criteria.

### 20.6. Four Questions Before Shipping Fallbacks to Production

1. **If Redis vanishes right now, at most how many reads reach the DB?** Does that figure include all pods, retries, refreshes, and query costs?
2. **When the source budget runs out, what happens?** Serve bounded stale, drop recommendations, or return 503/fail closed? Is there a tailored answer per business flow?
3. **When Redis reconnects empty, what prevents a second miss wave?** Are admission, paced warmup, TTL jitter, and global quotas ready?
4. **How do you prove you both kept the source alive and returned accurate data?** Do you have metrics for source QPS, p99, stale age/revisions, security decisions, and real fault tests?

### 20.7. Decision Summary

~~~text
Redis healthy + valid cache hit
  -> Fast return, skip source.

Redis fails, last-known-good permitted and within hard age
  -> May return labeled degraded/stale, skip source.

No valid value and business needs source read
  -> Admission (global/local rate + concurrency) first.
     Admitted: loader meeting revision, deadline, limited retries.
     Blocked: fast reject/degrade, no unbounded queue.

Source also fails
  -> Never fabricate NotFound or stale authorization.
     Return stale only if contract permits; else fail closed.

Redis just recovered yet cold
  -> Keep source budget, warm incrementally, watch miss storms.

System back to normal
  -> Verify source QPS, cache freshness, and L1/L2/HTTP convergence.
~~~

**Remember:** A cache can speed up a system many times over while hiding the database's limited capacity. When the cache stops working, **unbounded fail-open is the shortest path from a Redis error to a total outage**. Measure and protect source budgets using deadlines, rate limits, bulkheads, single-flight, load shedding, and serving stale **only when business permits**. Even after Redis recovers, keep protecting the source against cold caches and prevent stale fills. A DATA_CACHING design succeeds when it reduces latency and source load **without trading away correctness, freshness, capacity, or the availability of critical business flows**.
