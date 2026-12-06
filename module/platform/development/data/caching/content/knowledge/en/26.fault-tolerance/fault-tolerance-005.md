# Resource Isolation with Bulkheads and Concurrency Limits

## Learning Objectives

In the **Fault Tolerance** chapter of the **DATA_CACHING** module, this lesson tackles a seemingly paradoxical situation: **a system already has a cache to reduce source load, yet still crashes when the cache runs into trouble**. A Redis timeout, a cold Caffeine L1 after a deploy, or thousands of keys expiring together can turn requests that used to be served very quickly into a wave of calls to the source database/API. If all those calls share the same connection pool, worker threads, and unbounded queues, failure in one component easily spreads across the entire application.

A **bulkhead** is a mechanism that isolates resources into compartments with independent budgets; a **concurrency limit** caps how many operations run simultaneously inside a compartment. Combined with timeouts, backpressure, single-flight, and fallback policies, bulkheads help the system **contain failure blast radius** instead of trying to serve unboundedly until resources run out.

The DATA_CACHING module aims to reduce latency and source load while controlling **correctness, freshness, capacity, and operations**; bulkheads are the component protecting those goals during **cache MISSes, cache outages, and traffic bursts**.

After this lesson, you can:

- Explain bulkheads, **semaphore bulkheads**, **thread-pool bulkheads**, in-flight limits, and bounded queues.
- Distinguish bulkheads from **rate limiters**, **circuit breakers**, **timeouts**, **retries**, **single-flight**, cache eviction, and connection pools.
- Identify call paths requiring isolation: **Redis L2, database on cache MISS, search service, external APIs, background refresh**, and different priority classes.
- Estimate in-flight budgets from throughput and latency using **Little's Law**, then tune with p95/p99, connection limits, and load tests.
- Design a **Caffeine L1 → Redis L2 → origin** architecture where cache HITs never consume permits from the database bulkhead.
- Use **Java `Semaphore`** and **Resilience4j `Bulkhead`/`ThreadPoolBulkhead`** in Spring Boot, understanding annotation/AOP limitations.
- Design the order **authorization → key/TTL validation → single-flight → bulkhead → source**; avoid holding a permit while waiting on another request.
- Prevent cascades during Redis timeouts with **fail-fast, global source concurrency limits, bounded queues, and business-valid fallbacks only**.
- Guard against **stale refills**, cache timeouts turning into negative results, tenant unfairness, and retry storms.
- Define metrics `available_concurrent_calls`, `rejected_total`, queue depth, origin QPS, p99, Redis errors, and stale served; test with fault injection.
- Explain why **per-pod bulkheads do not automatically form a cluster-wide limit**, and choose global limits when needed.

## 1. What Is a Bulkhead?

The term *bulkhead* comes from ship compartments: flooding one compartment does not necessarily flood the entire ship. In applications, it means:

> **Dedicate a finite resource budget to a group of work so that group cannot exhaust resources needed by other groups.**

Resources can include:

- Number of HTTP requests calling an external API.
- Number of JDBC/DB operations on the cache MISS path.
- Number of Redis commands concurrently waiting for results.
- Number of parallel refresh tasks.
- Worker threads/connection slots.
- Finite queue capacity and wait deadlines.
- Budgets partitioned across tenants or request classes.

**A bulkhead does not create extra resources.** It defines **who gets to use resources, how many concurrently, and what happens when slots are full**.

### 1.1. An Easy-to-Visualize Example

Without a bulkhead:

```text
                  300 Redis timeout requests
                           |
                           v
                 Shared worker pool: 200
                      full / blocked
                           |
           +---------------+-----------------+
           |                                 |
  Search API stops working         Health/config API also slows
  even though unrelated to Redis   because no workers/connections remain
```

With separate budgets:

```text
                  Cache-dependent requests
                           |
            +--------------+---------------+
            |                              |
      Redis bulkhead 40              DB fallback bulkhead 24
            |                              |
       redis timeout                  DB retains budget
            |
       40 in-flight max
       excess rejected/bypassed
       within policy limits

        Other paths retain their own workers and sources
```

The example above illustrates **budget isolation**, which does not happen automatically just by instantiating two semaphore objects. If the same event-loop or thread pool gets blocked by unbounded synchronous I/O, the logical bulkhead can still fail; proper bounds and non-blocking calling styles are required.

## 2. How Caches Turn Small Failures into Cascading Failures

A Spring Boot application has:

```text
Browser/CDN
    |
Spring API
    |
Caffeine L1 (per pod)
    |
Redis L2 (shared)
    |
PostgreSQL / search / external API
```

In a normal state:

1. Most requests hit Caffeine.
2. Most remaining requests hit Redis.
3. Only a small fraction calls the source.

When Redis times out or keyspaces are evicted:

1. Caffeine MISSes go to Redis and wait.
2. Many requests exhaust request workers or Redis client connection/command backlogs.
3. Code may fall back to the database when Redis fails.
4. The database suddenly receives many times its normal QPS.
5. The JDBC pool runs out of connections; requests begin waiting on the pool.
6. Thread/request queues build up; p99 spikes, callers retry.
7. Retries generate extra load, leading to a cascade.

### 2.1. High Cache Hit Rates Do Not Eliminate Risk

Hypothetical example:

```text
Incoming read QPS:        20,000/s
Caffeine L1 hit rate:     95% of reads reaching the service
Redis L2 hit rate:        80% on L1 misses
```

We have:

```text
L1 misses/s = 20,000 × 0.05 = 1,000

L2 hits/s = 1,000 × 0.80 = 800

Origin misses/s = 1,000 × 0.20 = 200
```

The source normally bears **200 calls/s** assuming each MISS calls the source once. When Redis is down while L1 stays warm, **1,000 calls/s** can seek the source under unbounded fallback. When L1 is also cold after a rolling deploy, the number can approach **20,000 requests/s** before accounting for single-flight, limits, and HTTP caching.

**Bulkheads are a critical safety valve on the MISS path**, especially when systems depend on high HIT rates that cannot always be guaranteed.

## 3. What Bulkheads Protect—and What They Do Not

Bulkheads help:

- Prevent one downstream from consuming all in-flight slots.
- Enforce a **cap on actively processed load** instead of building unbounded queues.
- Reserve resources for more critical business flows.
- Turn overload into **observable rejections** rather than mass timeouts.
- Cap database/API loads during simultaneous cache MISSes.
- Separate resources between background refresh tasks and live requests.

Bulkheads **do not automatically**:

- Reduce distinct-key queries generated if callers keep retrying.
- Pick proper keys/TTLs or invalidate caches accurately.
- Stop an old loader from overwriting newer data.
- Predict how many requests the source can still tolerate.
- Prevent data leaks if cache keys lack tenant/permission scope.
- Replace timeouts, circuit breakers, or rate limiters.
- Create a **cluster-wide** limit when each pod merely has a local semaphore.
- Maintain consistency between Caffeine L1 and Redis L2.

Never call a system "safe because it has a bulkhead" if connection pools, retries, or upstream queues can still grow unboundedly.

## 4. Distinguishing Related Protection Mechanisms

| Mechanism | Question It Answers | Example |
| --- | --- | --- |
| **Bulkhead/concurrency limit** | At most how many jobs can run concurrently right now? | Max 24 database loads |
| **Rate limiter** | How many starts are allowed over a time window? | 200 requests/second |
| **Circuit breaker** | When source fails/slows, should calls pause temporarily? | Open circuit when error rate hits threshold |
| **Timeout/deadline** | How long may one job occupy resources? | 150 ms budget to Redis |
| **Retry** | On transient failure, how should it be retried? | At most one retry with jitter |
| **Single-flight** | Can multiple same-key callers share one load? | One loader/JVM per key |
| **Connection pool** | At most how many connections to the source? | 32-connection JDBC pool |
| **Cache** | Can results be reused to skip calling the source? | Caffeine/Redis HIT |
| **Load shedding** | Under overload, which work gets dropped? | Return 503 for optional queries |
| **Backpressure** | Does the load producer slow down when the receiver runs out of capacity? | Bounded queues, rejections |

### 4.1. A Comparison

- A 100 requests/s rate limiter can still accumulate **1,000 in-flight** if each request hangs for 10 seconds and callers sustain traffic long enough.
- A 20 in-flight bulkhead caps running calls, yet if each call takes 1 ms, the system can still start huge calls/s.
- A circuit breaker does not guarantee a 20 in-flight cap before trip conditions are met.
- A 20-connection pool only caps connection count; **thousands of threads may wait** to borrow a connection.

**Good designs combine tools** in their proper roles rather than forcing one tool to impersonate all others.

## 5. Two Main Bulkhead Types

### 5.1. Semaphore Bulkhead

A semaphore bounds concurrent calls. It **does not create a new thread pool**.

```text
Caller threads
    |
try acquire permit (limit=16)
    |
    +-- permit available -> call Redis/source on current thread
    |
    +-- full -> reject immediately or bounded wait
```

Pros:

- Low overhead and easy to place at boundaries.
- Works with synchronous service calls.
- Isolates in-flight budgets without needing a dedicated executor.
- Easy to observe available/used permits and rejected calls.

Limits:

- If callers wait for permits, caller threads are still held.
- If downstream I/O hangs, permits remain held until operations actually end.
- Does not provide automatic worker-thread isolation.
- A large Redis timeout can tie up threads if timeouts/fail-fast are missing.

### 5.2. Thread-Pool Bulkhead

A thread-pool bulkhead provides a **dedicated executor** with bounded workers and a bounded queue.

```text
Caller
    |
submit task
    |
Dedicated thread pool: 8 workers
    |
Bounded queue: 16 tasks
    |
Full -> reject
```

Pros:

- Isolates downstream/workload worker threads from other tasks.
- Bounded queue absorbs small bursts.
- Suits blocking sources when exposed via async APIs at the call layer.

Trade-offs:

- Consumes threads, context switches, and memory.
- Queueing adds latency before work starts.
- If the caller blocks on `Future.get()`, thread-isolation benefits diminish.
- Does not safely cancel hung synchronous I/O calls on its own.
- With Reactor/Netty, avoid blocking the event loop; choose async clients/mechanisms appropriately.

### 5.3. When to Choose Which?

| Trait | Semaphore | Thread-Pool |
| --- | --- | --- |
| Synchronous caller, well-timed-out source | Usually simpler | Often unnecessary |
| Need separate workers for blocking jobs | Creates no separate workers | Useful |
| Non-blocking reactive API | Can cap in-flight with proper wrappers | Avoid using just to block threads |
| Very low latency, minimal overhead | Usually suitable | Scheduling overhead |
| Want a short queue for bursts | Bounded permit wait, watch caller blocking | Explicit bounded queue |
| Need to limit DB loads | Both work if placed properly | Both work if placed properly |

**Choose based on actual thread/I/O models, not framework names.**

## 6. "In-Flight" Differs from "QPS" and "Queue Length"

Three variables:

- **Arrival rate** `λ`: requests arriving per second.
- **Mean time in system/service** `W`: duration a job occupies the measured portion.
- **Average concurrency** `L`: average concurrent jobs.

By **Little's Law** in steady state with consistent measurement boundaries:

```text
L = λ × W
```

Example:

```text
Origin load rate:         500 calls/s
Mean active load time:    40 ms = 0.040 s

Mean active concurrency ≈ 500 × 0.040 = 20
```

20 is only the **average**, not the optimal limit. If latency rises to 200 ms during an outage:

```text
Concurrency needed to accept all 500/s
≈ 500 × 0.200 = 100
```

With only 24 permits, the system must **bounded-wait, shed load, or reject**; it cannot keep completing 500/s via semaphores alone.

### 6.1. A Rough Throughput Ceiling

With `N` permits and mean active service time `W`:

```text
Theoretical sustainable completions/s
≈ N / W
```

Example:

```text
N = 32
W = 0.040 s  -> 800 calls/s (theoretical ceiling)
W = 0.200 s  -> 160 calls/s (theoretical ceiling)
```

This is an approximation, **not an SLO**; overhead, uneven service times, downstream connection limits, and contention can lower throughput. Near saturation, latency/queues usually climb sharply.

### 6.2. Measure W at the Right Boundary

If the bulkhead wraps only SQL execution, `W` must measure SQL permit hold time. If permits include **waiting for JDBC connections**, `W` inflates with pool waits and can mask the very bottleneck needing protection.

Usually best is **acquiring budget before opening transactions/connections**, executing bounded source I/O, and releasing once the operation truly finishes.

## 7. Choosing Initial Permit Counts

Do not grab a number like 20/50/100 from an article and apply it to every system. Measure:

1. Healthy and peak source QPS.
2. Mean, p95, p99 of each source operation.
3. Actual available connection/query slots on the source.
4. CPU, I/O, locks, pool waits as concurrency rises.
5. Pod counts and other services sharing the source.
6. Workload priority classes, fan-out/retry rates.
7. Caller and source deadlines/SLOs.
8. Acceptable overload/rejection levels.

Experimental example:

```text
Cluster-wide safe source concurrency budget: 120
Service has 6 pods, evenly split: 120 / 6 = 20
Leave margin for other services and skew: try 12-16/pod first
```

**Caution:** 20/pod evenly split only fits when there are 6 pods and fairly even traffic. Autoscaling to 18 pods at 20 permits/pod yields 360 in-flight—exceeding the 120 budget. You need global admission or replica-adjusted per-pod limits, plus headroom for other services.

### 7.1. Tune via Load Testing, Not Little's Law Alone

- Start small under measured safe capacity.
- Increase concurrency gradually until throughput stops rising significantly or p95/p99/DB CPU/pool wait degrades.
- Stay safely below the "knee" of the throughput-latency curve.
- Test during slow sources, Redis timeouts, and rolling restarts.
- Watch reject rates, queue waits, business outcomes, and recovery time.

A good bulkhead can **increase rejected requests** during overload while cutting total hang time, curbing cascading failures, and keeping critical services alive. Never treat every rejection as a failure of the mechanism.

## 8. Where to Place Bulkheads in a Caching System?

A read path may need **distinct budgets**:

```mermaid
flowchart TD
    A[HTTP request + auth] --> B{Valid Caffeine L1 HIT?}
    B -->|Yes| R[Return read DTO]
    B -->|No| C[Redis L2 bulkhead]
    C -->|HIT| D[Populate L1 if valid]
    D --> R
    C -->|MISS or ERROR| E{Fallback permitted?}
    E -->|Yes| F[Per-key single-flight]
    F --> G[DB origin bulkhead]
    G --> H[Authoritative load with timeout]
    H --> I[Version/TTL validation]
    I --> J[Conditional cache publish]
    J --> R
    E -->|No| K[Reject/degrade per SLO]
```

**Key principle:** the Redis bulkhead must protect Redis lookups; the origin bulkhead must protect only **actual source calls**. Never take an origin permit for a Caffeine HIT or for a request waiting on another same-key loader.

### 8.1. Isolation by Dependency

- Redis: prevents unbounded command backlogs/network timeouts.
- Database: limits query loads from MISSes.
- Search backend: separate budget from the transactional database.
- External pricing API: dedicated budget.
- Background refresh: lower quota than live requests.

### 8.2. Isolation by Business Class

- Checkout/authorization needs higher priority than public catalog browsing.
- Bulk imports must never consume all DB connections from online APIs.
- Heavy report/search queries must never starve product details.
- One tenant generating abnormal traffic must not exhaust permits for other tenants.

You can combine **per-dependency** and **per-class/per-tenant** budgets simultaneously. However, too many lock/permit layers without a clear order risk deadlocks or priority inversion.

## 9. Ordering Single-Flight and Bulkheads Determines Effectiveness

Suppose 1,000 requests ask for the same key `product:t1:SKU-123`.

**Poor organization:**

```text
Each request:
    acquire DB bulkhead permit
    await singleFlight(key)

=> 16 permits can be occupied by 16 followers just waiting
   while only one actual loader is needed.
```

**Better organization:**

```text
Each request:
    join singleFlight(key)
        if loader already running:
            bounded wait with deadline, take no origin permit
        if elected loader:
            acquire origin bulkhead
            load source
            publish if valid
            complete waiters
```

### 9.1. Follower Risks

Single-flight does not automatically bound waiters on the same key. You may need:

- A cap on waiting followers.
- Per-caller deadlines.
- Cancellation if the caller no longer needs the result.
- Avoiding holding request threads if the API supports async/non-blocking.
- Never broadcasting an error as a valid negative result.
- Never letting one hung loader trap thousands of waiters indefinitely.

### 9.2. Keys Must Be Accurate

If keys omit tenant/visibility, single-flight can merge **two requests disallowed from sharing results**. Define canonical cache keys/authorization scope **before** coalescing loads.

### 9.3. Single-Flight Does Not Replace Global Limits

With 1,000 **distinct keys**, each key still gets a loader. The origin bulkhead keeps total in-flight within budget, and rate limiters keep incoming work at sustainable levels.

## 10. Do Not Hold Permits Before the Resource Is Needed

An overly broad bulkhead can hurt the very performance it tries to protect:

```java
// ANTI-PATTERN: acquires source permit even for cache HITs.
public ProductView getProduct(String key) {
    return guardedOriginBulkhead.executeSupplier(
        () -> {
            ProductView hit = localCache.getIfPresent(key);
            return hit != null ? hit : source.load(key);
        });
}
```

At 95% L1 HITs, most permits are spent on work that never touches the source. MISSes can get rejected because concurrent short HITs hold the slots.

**Right direction:** check L1 first, acquire origin permits **only inside the actual loader**:

```text
get(key):
  if valid L1 HIT:
      return
  if valid L2 HIT:
      return
  singleFlight(key, () -> originBulkhead(source.load(key)))
```

When needing to cap heavy CPU mapping or serialization on every HIT, create **a dedicated bulkhead for that work**; do not borrow from the DB origin budget.

## 11. Java Semaphore: Example Limiting Concurrent Loads

A Java 17+ pattern:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.RejectedExecutionException;

public final class BoundedProductSource {
    private final Semaphore permits = new Semaphore(24);
    private final ProductSource source;

    public BoundedProductSource(ProductSource source) {
        this.source = source;
    }

    public ProductSnapshot load(String tenantId, String sku) {
        // Fail fast, do not create unbounded permit waiting queues.
        if (!permits.tryAcquire()) {
            throw new RejectedExecutionException(
                    "product source at concurrency capacity");
        }

        try {
            return source.load(tenantId, sku);
        } finally {
            permits.release();
        }
    }
}
```

`ProductSource` and `ProductSnapshot` are application interfaces/read DTOs, e.g.:

```java
public interface ProductSource {
    ProductSnapshot load(String tenantId, String sku);
}

public record ProductSnapshot(
        String tenantId,
        String sku,
        long sourceVersion,
        String title) {}
```

### 11.1. Proper `finally` Placement

`release()` must run **whether the source returns normally or throws**. Forgetting to release after an exception drains available permits down to 0: the system locks itself shut.

### 11.2. An Important Limitation

A semaphore only bounds **threads currently inside `source.load`**. If the source call hangs on the network forever, the permit is held forever. Appropriate connection/read timeouts and request deadlines are required. Never treat `finally` as guaranteeing an operation cannot hang: `finally` only runs **after execution exits `try`**.

### 11.3. Fair Semaphores

`new Semaphore(24, true)` uses a fairness policy, which can reduce starvation in some scenarios at the cost of extra overhead/lower throughput; fair ordering does not guarantee tenant fairness if upstream callers are not apportioned fairly. Test before choosing.

## 12. Permit Wait Timeouts: When to Use Timed `tryAcquire`?

Some business operations may wait briefly if work is expected to finish soon:

```java
import java.util.concurrent.TimeUnit;

boolean acquired;
try {
    acquired = permits.tryAcquire(10, TimeUnit.MILLISECONDS);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new RejectedExecutionException("interrupted");
}

if (!acquired) {
    throw new RejectedExecutionException(
            "source bulkhead wait exceeded");
}
try {
    return source.load(tenantId, sku);
} finally {
    permits.release();
}
```

However:

- Each caller waiting on a permit still holds a thread when blocking.
- When thousands of callers wait 10 ms together, thread/request schedulers still feel pressure.
- Wait only if enough **request deadline** remains to run the source load afterward.
- Cap waiter counts too if the framework maintains a separate queue.
- Even `maxWaitDuration=0` needs attention to scheduling, overload responses, and metrics.

### 12.1. The Nature of Fail-Fast

Fail-fast returns errors sooner instead of queueing for 3 seconds. That protects other requests and lets clients perform controlled retries. For proper UX, combine with:

- HTTP `503 Service Unavailable` when the service is temporarily overloaded.
- `429 Too Many Requests` when enforcing caller rate/quota limits.
- `Retry-After` when a reasonable window is known and clients can retry safely.
- Optional degraded responses only when business permits.
- Deadlines/cancellations and jitter to avoid synchronized retries.

**Do not add arbitrary `Retry-After` values promising guaranteed recovery** when the backend does not yet know when load will drop.

## 13. Resilience4j Semaphore Bulkhead: Configured Usage

Resilience4j provides `Bulkhead` (semaphore-based) and `ThreadPoolBulkhead` (executor-based). Java example (based on common Resilience4j 2.x APIs; verify actual artifact/version):

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;
import java.util.function.Supplier;

BulkheadConfig config = BulkheadConfig.custom()
        .maxConcurrentCalls(24)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead originBulkhead =
        Bulkhead.of("product-origin", config);

Supplier<ProductSnapshot> boundedLoad =
        Bulkhead.decorateSupplier(
                originBulkhead,
                () -> source.load(tenantId, sku));

ProductSnapshot snapshot = boundedLoad.get();
```

When permits are denied per policy, Resilience4j can throw `BulkheadFullException`. The application must map that exception to an **overload/degraded outcome** per endpoint rather than swallowing it silently or treating it as NOT_FOUND.

### 13.1. Do Not Equate BulkheadFullException with Source Errors

Distinguish:

- `BulkheadFullException`: the application itself refused another execution slot.
- `TimeoutException`/network exceptions: downstream did not answer in time.
- Source `404`/`NOT_FOUND`: business answer from the source.
- Authorization `FORBIDDEN`: access denied.
- Redis `MISS`: key absent.

If metrics lump all of them into "cache miss," dashboards and fallback policies break.

### 13.2. Place at the Exact Boundary

Wrap **the source call on cache MISS**:

```java
public ProductSnapshot loadFromOrigin(String tenantId, String sku) {
    Supplier<ProductSnapshot> call =
            Bulkhead.decorateSupplier(
                    originBulkhead,
                    () -> productSource.load(tenantId, sku));
    return call.get();
}
```

Do not place annotations/bulkheads across a method with 95% cache HITs causing HITs to be rejected when the origin is busy—unless intentionally isolating an entire route with its own budget.

### 13.3. Beware of Bulkheads Inside Transactions

If you open a transaction/connection **before acquiring a permit**, rejected requests may still have held a connection. Place source admission ahead of expensive resources, or ensure transaction/pool allocation happens only **after passing the gate**.

## 14. ThreadPoolBulkhead for Blocking Work

Resilience4j can use a thread-pool bulkhead for blocking downstream calls. Conceptual example:

```java
import io.github.resilience4j.bulkhead.ThreadPoolBulkhead;
import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;
import java.time.Duration;
import java.util.concurrent.CompletionStage;

ThreadPoolBulkheadConfig config =
        ThreadPoolBulkheadConfig.custom()
                .coreThreadPoolSize(4)
                .maxThreadPoolSize(8)
                .queueCapacity(16)
                .keepAliveDuration(Duration.ofSeconds(1))
                .build();

ThreadPoolBulkhead tp =
        ThreadPoolBulkhead.of("report-source", config);

CompletionStage<ReportSnapshot> task =
        tp.executeSupplier(
                () -> reportSource.loadAuthoritative(reportKey));
```

This demonstrates API usage; manage the bulkhead's **lifecycle/close**, `CompletionStage` error behavior, executors, and cleanup per your deployment framework/config.

### 14.1. Why Must Queues Be Bounded?

With 8 workers and an **unbounded queue**, 20,000 tasks can pile up, consuming memory and expiring long before being processed. A queue capacity of 16 limits waiting, yet you must still consider:

- Request deadlines for each task.
- If a queued task is cancelled, is it actually removed from the queue?
- If the caller times out, do workers still call downstream?
- Queue wait metrics, not just active worker counts.
- Priority between foreground and background work.
- Fast rejection when the executor is full per policy.

### 14.2. Do Not Block Event Loops or Request Workers Needlessly

In a reactive web stack, the pattern:

```java
tp.executeSupplier(() -> blockingSource.load(key))
  .toCompletableFuture()
  .get(); // BLOCKING WAIT on caller
```

creates bottlenecks if run on an event loop. With reactive/non-blocking source clients, apply concurrency admission inside the reactive pipeline with proper deadlines/cancellations rather than offloading everything to thread pools.

`ThreadPoolBulkhead` does not magically turn synchronous I/O non-blocking at every layer; it only changes where work runs and how results are represented.

## 15. Spring Boot/Resilience4j: Configuring Per Dependency

Illustrative YAML configuration:

```yaml
resilience4j:
  bulkhead:
    instances:
      redisLookup:
        maxConcurrentCalls: 40
        maxWaitDuration: 0ms
      productOrigin:
        maxConcurrentCalls: 24
        maxWaitDuration: 0ms
      reportOrigin:
        maxConcurrentCalls: 4
        maxWaitDuration: 0ms
  thread-pool-bulkhead:
    instances:
      blockingReport:
        coreThreadPoolSize: 4
        maxThreadPoolSize: 8
        queueCapacity: 16
        keepAliveDuration: 1s
```

Exact property names and integration support depend on the **Resilience4j Spring Boot starter/version**; choose matching artifacts and configuration mappings for Spring Boot 2/3+ instead of mixing dependencies. This example has no effect unless the starter is declared and the bulkhead is actually invoked.

### 15.1. The `@Bulkhead` Annotation

```java
import io.github.resilience4j.bulkhead.annotation.Bulkhead;

@Bulkhead(name = "productOrigin",
          type = Bulkhead.Type.SEMAPHORE)
public ProductSnapshot loadAuthoritative(
        String tenantId, String sku) {
    return productSource.load(tenantId, sku);
}
```

This is declarative usage when AOP integration is configured properly. To stay safe:

- The method must live on a Spring-managed bean and be invoked **via the proxy**.
- `this.loadAuthoritative(...)` inside the same bean bypasses the interceptor in proxy mode.
- If the method also carries `@Transactional`/`@Cacheable`/`@Retry`, aspect order determines where permits are held and semantics; never guess order from source annotation placement.
- Verify fallback signatures/methods, exceptions, and resilience decorators per version.
- Always test **actual rejected calls** once `maxConcurrentCalls` is reached.

### 15.2. Programmatic vs Annotation

- **Programmatic** suits cache adapters coordinating L1/L2/source, especially ensuring only MISSes acquire origin permits.
- **Annotations** are convenient at simple method boundaries, yet easily wrap too broadly or suffer self-invocation.
- For multi-tier/single-flight and complex `sourceVersion` conditional publishing, a cache adapter with explicit gates is easier to review and test.

## 16. Caffeine L1 + Bulkhead: A Cache-Aside Example

A simple model with Caffeine L1 and a database, placing the Resilience4j gate **inside** the cache loader:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;

public final class CachedProductReader {
    private final ProductSource source;
    private final Bulkhead originBulkhead;
    private final Cache<ProductKey, ProductSnapshot> l1;

    public CachedProductReader(ProductSource source) {
        this.source = source;
        this.originBulkhead = Bulkhead.of(
                "product-origin",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(24)
                        .maxWaitDuration(Duration.ZERO)
                        .build());
        this.l1 = Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build();
    }

    public ProductSnapshot read(ProductKey key) {
        return l1.get(key, k ->
                Bulkhead.decorateSupplier(
                        originBulkhead,
                        () -> source.load(
                                k.tenantId(), k.sku()))
                        .get());
    }
}
```

Illustrative type contracts:

```java
public record ProductKey(String tenantId, String sku) {}
public record ProductSnapshot(
        String tenantId, String sku,
        long sourceVersion, String title) {}
public interface ProductSource {
    ProductSnapshot load(String tenantId, String sku);
}
```

### 16.1. What This Code **Does**

- An L1 HIT returns immediately without acquiring an origin permit.
- Caffeine `Cache.get(key, mappingFunction)` performs an appropriate atomic per-key load, keeping concurrent same-key callers **from calling the source simultaneously within the cache instance**.
- **Multiple distinct keys** remain capped at 24 active source loads total inside the JVM.
- If the loader throws `BulkheadFullException`, loading produces no valid snapshot to cache; callers receive the error per policy.
- Has local `maximumSize` and TTL so the cache does not live forever.

### 16.2. What This Code **Does Not Yet Do**

- No Redis L2, distributed coordination, or cross-pod invalidation.
- No hard source deadlines/sourceVersion comparisons on DB updates.
- No timeout on `source.load`; must configure on JDBC/network clients or enforce appropriate deadlines.
- No authorization/tenant checks at entry; must happen in the use case.
- No limit on hot-key waiters or request timeouts.
- `maximumSize` counts entries, not exact heap bytes.
- No error/fallback policy per business SLO.

**This is a teaching sample, not a complete production cache adapter.**

## 17. Adding Redis L2 and Two Clearly Scoped Bulkheads

With Redis L2, a conceptual read flow:

```text
getProduct(actor, tenantId, sku):
    authorize(actor, tenantId, sku)
    key = canonicalize(tenantId, sku)

    if fresh(l1.get(key)):
        return l1.value

    result = redisBulkhead.execute(
        () -> redis.get(key) with client timeout
    )

    if result == VALID_HIT:
        l1.populateWithRemainingFreshness(key, result)
        return result.value

    if result == MISS:
        return joinSingleFlight(key, () ->
            originBulkhead.execute(
                () -> loadAuthoritativeWithDeadline(key)
            )
        )

    if result == REDIS_ERROR:
        if fallbackToOriginAllowed
           and originBudgetAvailable:
            return joinSingleFlight(key, () ->
                originBulkhead.execute(loadAuthoritative))
        else:
            rejectOrDegrade()

    // On result: verify identity/version/freshness;
    // conditional publish, never regress.
```

`fresh`, `joinSingleFlight`, `execute`, and `populateWithRemainingFreshness` are **application pseudocode APIs**, not built-in Redis/Resilience4j methods.

### 17.1. Why Should Redis and DB Have Separate Budgets?

If Redis times out on 100 requests:

- The Redis bulkhead caps max in-flight Redis commands.
- The origin bulkhead ensures only a bounded number of fallback loads hit the DB.
- Remaining requests fail fast/degrade per SLO instead of holding DB pool slots past deadlines.
- Critical requests using another reserved budget can continue.

A single shared semaphore for both Redis GETs and DB fallbacks can let Redis timeouts eat all permits, paralyzing DB recovery as well.

### 17.2. Redis Errors Are Not Synonymous with Misses

If Redis times out, that is an **ERROR**, not a MISS. Fallback config must distinguish:

- MISS: key absent, normal source load within budget.
- ERROR: cache backend failing; open breakers/curb retries.
- STALE: data exists past `validUntil`; never serve arbitrarily.
- FORBIDDEN: auth denies access; never load/return private snapshots via cache.

### 17.3. Beware of Stale Local L1

If Pod B holds Caffeine v41 while Redis updated to v42, Pod B can HIT L1 and **never enter the Redis bulkhead**. Bulkheads protect resources yet **do not fix freshness**. You need `sourceVersion`, TTLs, invalidation events/epochs, or critical read revalidation.

## 18. Protecting the Database Properly: Connection Pools and Bulkheads

Suppose the service's HikariCP pool has 32 connections. Should the origin bulkhead be set to 32?

Not necessarily. Consider:

- Other queries needing connections from the same pool.
- Transaction durations and pool checkout waits.
- Can one API hold multiple connections along its call path?
- Pool size across 10 different pods → 320 total connections, against database `max_connections` and other clients.
- DB CPU/IO/locks may saturate **before** connections run out.

### 18.1. Budget Partitioning Example

```text
HikariCP maximumPoolSize per pod: 32

Critical online workloads:
  reserve 8 concurrent slots equivalent to prevent starvation

Cache-miss product queries:
  origin bulkhead maxConcurrentCalls = 16

Batch/reports:
  bulkhead = 4

Remainder:
  transaction/application overhead and headroom
```

This is only an **initial allocation sketch**. Logical budgets do not create hard partitions inside a shared JDBC pool; if another path grabs all connections first, logical slots lose meaning. True isolation may require **separate pools**, shared admission, or source-side QoS.

### 18.2. Acquire Permits Before JDBC Connections

A good flow:

```text
Cache MISS
    -> source bulkhead permit
    -> acquire JDBC connection / begin transaction
    -> run query with statement/query timeout
    -> close connection / complete work
    -> release permit
```

Never hold a DB connection and wait 500 ms for an origin permit; that inversion wastes capacity.

### 18.3. DB Concurrency Differs from Rate Limits

16 in-flight queries per pod across 20 pods → up to 320 concurrent queries **from this service alone**, excluding other apps. If the DB safely handles 120, per-pod gates miss the mark. Apply dynamic/apportioned total budgets or distributed queues/admission at a trusted point.

## 19. Redis Clients and Thread/Connection Semantics

Async Redis clients like Lettuce can multiplex many commands over a connection, whereas Jedis/pooling and other wrappers follow different models. Thus:

- `maxConcurrentCalls=40` **does not mean** "40 TCP connections."
- Redis client command queues can hold many pending commands.
- Client event-loop threads can suffer if code blocks directly on the loop.
- Network timeouts can leave pending operations depending on the driver.
- Pipelining/batching cuts round trips yet increases batch size and tail latency.

**Measure actual in-flight commands and Redis queues/latency**, rather than guessing from connection counts.

### 19.1. Size Bulkheads by Operation

Small-key `GET`s, 1,000-large-value `MGET`s, and expensive Lua scripts have different resource costs. Split budgets or add **weighted cost admission** if heavy requests consume multiple slot equivalents.

### 19.2. Do Not Let the Redis Bulkhead Dump Raw Load Straight Onto the DB

If Redis errors send 40 concurrent GETs immediately falling back to the DB, the origin needs its own budget. Otherwise, the Redis bulkhead merely shifts congestion elsewhere.

## 20. Deadlines, Cancellation, and Bounded Queues

A request with a 300 ms deadline passes through:

```text
Auth/validation:       20 ms
Caffeine lookup:        1 ms
Redis timeout budget:  60 ms
Origin loading budget: 150 ms
Mapping/response:      30 ms
Reserve/jitter:        39 ms
Total:                300 ms
```

This is an **illustrative budget**, not an exact additive guarantee; queue waits, networks, and GC vary.

### 20.1. Total Deadline, Not Every Layer Independently Taking 300 ms

If Redis times out at 300 ms, then DB at 300 ms, then retries at 300 ms, one request can wait nearly 900 ms, blowing the original deadline.

A sound plan:

1. Receive the request's overall deadline.
2. Configure max wait/acquire from remaining deadline.
3. Keep Redis client timeouts inside budget.
4. On Redis failure, fall back only if sufficient budget and an origin permit remain.
5. When callers cancel, stop unnecessary work if clients/sources support it.
6. Never cache partial/error results as successes.

### 20.2. Queue Waits Must Not Hide Inside "Source Latency"

When dashboards only measure `database.execution_ms`, a request might spend:

```text
Wait bulkhead: 100 ms
Wait connection: 80 ms
Run SQL: 10 ms
Serialize: 5 ms
-------------------
Total: 195 ms
```

Reporting only 10 ms SQL makes the team think the database is healthy while callers near timeout. Measure **permit wait, queue depth, pool checkout wait, and execution time** separately.

### 20.3. Unbounded Queues Are a Fault-Tolerance Architecture Bug

A long queue does three things:

- Holds memory/threads and metadata.
- Adds pre-start latency, making requests worthless by the time they run.
- Causes "delayed overload": once the source recovers, thousands of expired tasks run together.

Prefer **small bounded queues or no queue**, depending on SLO, with admission reflecting remaining deadlines.

## 21. Isolation by Tenant and Priority Class

Tenant A may fire 10,000 query requests/s while Tenant B sends only 100/s. Sharing one 20-permit gate lets A take nearly everything, starving B into rejections.

### 21.1. Tiered Budget Design

```text
Global source budget: 100 concurrent
    |
    +-- Reserved critical traffic: 30
    +-- Interactive reads:         50
    +-- Background/report:         20

Interactive reads:
    per-tenant cap or weighted fair admission
```

You do not need a semaphore per tenant if millions of tenants exist; use tenant classes, bounded admission registries, or memory-bounded fair schedulers.

### 21.2. Avoiding Wasted Idle Capacity

Overly rigid fixed partitions leave 20 background permits idle while interactive traffic overloads. You can allow **borrowing** with caps and reclaim rules, provided you test fairness and critical-traffic priority.

### 21.3. Both Per-Tenant and Global Caps Are Needed

If each tenant gets 10 permits yet 1,000 tenants are active concurrently, global load can still reach 10,000 concurrent loads. Enforce a **global cap** outside tenant caps.

Conversely, a global cap alone does not stop one tenant from monopolizing capacity.

## 22. Retries, Circuit Breakers, and Bulkheads: Order Affects Resources

A retrying call can be decorated in two conceptual ways:

**A — Bulkhead wraps the entire retry chain:**

```text
acquire permit
    attempt 1
    backoff
    attempt 2
release permit
```

Pros: total concurrent retrying operations are capped. Trade-off: permits are held during backoff sleep, lowering throughput.

**B — Retry wraps each bulkhead-protected attempt:**

```text
attempt 1: acquire -> call -> release
backoff (no permit held)
attempt 2: acquire -> call -> release
```

Pros: permits are not held while sleeping between attempts. Trade-off: many requests finishing backoff together can burst concurrently; requires **retry budgets, jitter, deadlines, and rate limits**.

### 22.1. Do Not Retry BulkheadFullException Infinitely

If the gate is full, immediate retries only spin CPUs/queues. For retry policies:

- Separate transient network failures from overload rejections.
- Never retry 4xx domain/authorization errors.
- Cap attempts and total elapsed time.
- Use backoff with jitter when helpful.
- Honor `Retry-After` if validly supplied by the server.
- Never retry non-idempotent side effects without an idempotency contract.

### 22.2. Circuit Breakers Protect by Downstream Health

Breakers stop calling the source as timeouts/errors rise; bulkheads bound in-flight calls **before** breakers open and during half-open phases. Both cooperate with distinct policies.

When combining Resilience4j annotations (`@Retry`, `@CircuitBreaker`, `@Bulkhead`, `@TimeLimiter`), aspect ordering determines what wraps what; test **actual behavior** rather than guessing.

## 23. Fallbacks: Degrading Functionality While Keeping Correctness

When the source bulkhead is full, options depend on the endpoint:

| Data/Operation Type | Viable Fallback | What Must Be Preserved |
| --- | --- | --- |
| Public catalog browse | Stale snapshot within approved grace window | Never exceed hard security/freshness SLA |
| Product images/public docs | CDN/object-store cached bytes | Exact cache key/version |
| Recommendation feed | Fewer results or default public list | Never leak user-specific content |
| Arbitrary search | Explicit 503/partial if UI supports it | Never turn errors into complete empty results |
| Checkout price validation | Reject/defer or protected authoritative check | Never accept stale price as final decision |
| Permission check | Fail-safe or defined strong authz protocol | Never bypass access control |
| Critical config | Managed versioned/validUntil last-known-good | Never use revoked configs |
| Telemetry background refresh | Bounded skip/defer task | Never drop business events needing durability |

### 23.1. Fail-Open vs Fail-Closed

**Fail-open** in caching usually means "cache fails, read the source." Yet when the source is also overloaded, unbounded fail-open is an **error amplification mechanism**.

**Fail-closed** can mean returning 503 when data/permissions cannot be verified. For public product catalogs within SLA, stale fallback reduces errors. The decision belongs to the **domain contract**, not a service-wide flag.

### 23.2. Never Cache Fallback Results as Authoritative Source

If the source times out and the app returns:

```json
{
  "status": "DEGRADED",
  "items": [],
  "reason": "UPSTREAM_UNAVAILABLE"
}
```

never silently write `[]` into the query cache as a source-confirmed EMPTY result. Distinguish:

```text
FOUND / EMPTY / NOT_FOUND  (logical result)
STALE                     (cached but not fresh)
ERROR / OVERLOADED        (infrastructure outcome)
FORBIDDEN                 (authorization)
```

## 24. Invalidation and Stale Refills Still Need Control

A bulkhead limits concurrent source loads, yet does not guarantee freshness:

```text
T1 Loader A reads source Product v41 holding 1 origin permit
T2 Writer commits Product v42 + invalidation
T3 Loader B reads v42 and writes cache
T4 Loader A finishes, tries to put v41
```

If `cache.put`/Redis `SET` is unconditional, the cache can **regress from v42 back to v41**.

### 24.1. Version Protection

- Entity caches: conditional publication by `sourceVersion`.
- Query results: generation/indexRevision for membership/ordering/counts.
- Loaders bind to the chosen generation and never publish old results into new namespaces.
- Atomic Redis compare-and-publish within appropriate key/slot via scripts.
- Evicted cache entries lose versions; if strong monotonic invariants are needed, use reliable watermarks/tombstones/generations.
- Duplicate/out-of-order invalidation events must be handled idempotently.
- Critical reads may require authoritative source/revalidation.

### 24.2. Do Not Extend TTL When Promoting Redis to Caffeine

```text
T0: Redis L2 stores v41, hard deadline T0 + 60s
T+55: New pod copies v41 into Caffeine L1
```

If Caffeine grants a full 60s TTL from T+55, it can serve v41 until T+115—breaching hard freshness.

```text
remainingHardTtl = max(0, sourceDeadline - now)
l1Ttl = min(configuredL1Ttl, remainingHardTtl)
```

A proper bulkhead with wrong TTLs still serves wrong data. Never treat a HOT cache as proof of freshness.

### 24.3. Bulkheads Do Not Guarantee Invalidation Events Emit After Commit

Another non-concurrency bug is **DB committed v42, then the process crashed before emitting the cache-delete event**. Even if the source bulkhead caps concurrent calls at 24, other pods can keep v41 in Caffeine/Redis without a change-detection protocol.

For systems needing reliable invalidation:

1. Write data changes **and outbox records in the same database transaction**.
2. Only after commit, dispatcher/CDC emits `ProductChanged(tenant, sku, version=42)`.
3. Invalidation consumers process idempotently with retries and lag/dead-letter monitoring.
4. Cache readers verify `sourceVersion`/`validUntil` or generations when SLA requires.
5. If events lag or drop, hard TTL deadlines and reconciliation must enforce accepted staleness bounds.

`@TransactionalEventListener(phase = AFTER_COMMIT)` helps run in-process callbacks after commit, **yet is not a durable outbox** on process crash. Nor does an outbox merge DB and Redis into one ACID transaction: version ordering, retries, and fallbacks remain necessary.

## 25. From "Per-Pod Gate" to "Fleet-Wide Source Budget"

A Resilience4j `Bulkhead` created inside each Spring Boot pod only knows concurrency for **that pod**.

Example:

```text
12 pods
productOrigin.maxConcurrentCalls = 24 / pod

Worst-case simultaneous source loads
= 12 × 24 = 288
```

If the database only handles 100 concurrent queries safely, a local setting of 24 is far too wide across the fleet.

### 25.1. Approaches

- **Per-pod limits adjusted to deployment replicas** with headroom, when topology is controlled.
- **Distributed admission/leases** at a trusted coordinator, with timeouts/fencing/recovery.
- **Source-side limits** at API gateways, database proxies, or source-owning services.
- **Dedicated worker/queue architectures** with bounded concurrency.
- **Per-priority reserves** at the source so critical calls are not crowded out by secondary workloads.

Never use a plain Redis counter increment/decrement as a hard distributed semaphore without handling crashes, TTLs, lease expiry, lost releases, fencing, and split-brain/failover.

### 25.2. Distributed Limits Have Their Own Failure Modes

A distributed permit un-released when a pod crashes can **lock up** the system. Self-expiring leases aid recovery, yet two workers can think they hold permission while the old worker keeps running.

When protecting **correctness**, downstream should accept fencing tokens or `sourceVersion` to reject writes/results from stale holders. Concurrency coordination and data versioning must align.

### 25.3. Source-Side Protection Still Matters

Even if service A has limits, services B/C or batch imports can still overload the database. Sources need overall capacity plans/monitoring instead of delegating full responsibility to one client.

## 26. Observability: Measuring "Protected" Instead of Just "Few Failures"

Suggested metrics (illustrative names; actual Micrometer/Resilience4j names may differ):

```text
cache_l1_hit_total
cache_l1_miss_total
cache_l2_hit_total
cache_l2_miss_total
cache_l2_error_total

bulkhead_available_concurrent_calls
bulkhead_max_allowed_concurrent_calls
bulkhead_calls_permitted_total
bulkhead_calls_rejected_total
bulkhead_acquire_wait_seconds
bulkhead_active_calls
threadpool_bulkhead_queue_depth

origin_load_total
origin_load_duration_seconds
origin_active_requests
origin_connection_pool_wait_seconds
origin_qps
api_request_duration_seconds
api_overload_response_total
stale_fallback_total
invalidation_lag_seconds
version_regression_prevented_total
```

### 26.1. Investigating via Dashboards

| Symptom | What May Be Happening | What Else to Inspect |
| --- | --- | --- |
| Redis timeouts rising | Redis/network/queue overload | L2 errors, latency, client pending |
| Origin rejections rising | Gate protecting source as designed | API 503s, source CPU, origin queues |
| L1 hits rising while data wrong | Stale L1 | SourceVersion/invalidation lag |
| Acquire wait p99 rising | Waiting for permits | Caller deadlines/queue depth |
| DB pool wait rising | Exhausted connections/long transactions | Active source calls, transaction scopes |
| Source QPS spikes after Redis outage | Fallback flooding load | Bulkhead rejects + limiters |
| Deep queue yet low active threads | Executor config/blocked tasks | Thread dumps/cancellations |
| Prolonged cache cold-start | Poor autoscaling/prewarming | L1 misses, L2 health, origin QPS |
| 429/503 up while p99 down | Load shedding working | Success SLOs, user retry outcomes |
| One tenant hogging permits | Noisy neighbor | Per-tenant budgets/fairness |
| Stale fallbacks rising | Heavy degradation | Hard freshness, business correctness |

### 26.2. Denominators When Computing Hit Rates

With 10,000 app reads, 8,000 L1 hits, and 1,500 L2 hits out of 2,000 L1 misses:

```text
L1 hit rate = 8,000 / 10,000 = 80%

L2 conditional hit rate = 1,500 / 2,000 = 75%

Origin avoidance (assuming one logical load per request)
= (8,000 + 1,500) / 10,000
= 95%
```

Never add 80% + 75% = 155%, and **never** conclude from a 95% hit rate that the remaining 500 origin misses need no bulkhead.

### 26.3. Label Cardinality

Metrics should use low-cardinality labels: `bulkhead_name`, `dependency`, `outcome`, `service`, `environment`, `query_class`. Never put raw tenant IDs, millions of cache keys, or user tokens into labels.

With Micrometer/Actuator, verify meter names and tags against real dependencies/versions instead of assuming the names above appear automatically.

## 27. Tuning Plan with Load Tests

A controlled testing loop:

1. **Baseline:** origin QPS, Redis latency/errors, DB CPU, connection waits, API p95/p99.
2. Separate traffic classes: public catalog, checkout, reports, refreshes, and tenants.
3. Measure safe source concurrency and latency distributions.
4. Set fail-fast source bulkheads below safe per-pod/fleet budgets.
5. Add a separate Redis bulkhead to cap pending lookups.
6. Add single-flight for hot keys and origin concurrency/rate limits for distinct keys.
7. Verify timeouts/deadlines/queue lengths.
8. Run warm steady state, cold caches, 100% Redis errors, and source slowdowns.
9. Observe both success and rejection SLOs: are core routes protected?
10. Gradually raise permits if source retains headroom and tail latency/rejects stay acceptable.
11. Update limits as pod counts change; if unstable, adopt global admission.
12. Keep feature flags/rollbacks, never letting disabling the bulkhead open unlimited source load by default.

### 27.1. Choosing the Operating Point

The goal is not **0 rejections during every traffic burst**; that could require unbounded queues, worsening p99 and outages. The goal is:

- Healthy traffic finishes within SLO.
- Overload is rejected early and apportioned fairly.
- Sources and critical routes remain able to serve.
- Resources recover quickly once traffic/errors subside.

### 27.2. Before vs After Comparison

| Scenario | Without Bulkhead | With Bulkheads and Limits |
| --- | --- | --- |
| Redis healthy, cache warm | Fast | Nearly identical if gates placed right |
| Redis timeout, L1 warm | Risk of DB burst | DB fallback within budget, excess rejected/degraded |
| L1+L2 cold | DB stampede | Single-flight + origin gate |
| Source 10× slower | Pool/thread queues grow | Active calls bounded, early rejects |
| 3-second report query | Can block product reads | Separate report bulkhead |
| One tenant 100× traffic | Consumes shared capacity | Tenant cap + global budget |
| Pod count scales 3× | Source in-flight grows 3× | Budget limits adjusted/global |
| Old loader writes late | Stale refill | Still needs version/fencing beyond bulkheads |

## 28. Java Test: Semaphore Never Exceeds Limit

A JUnit 5 example using `Semaphore` directly to test "never exceeds two concurrent source calls." In production, also test the actual Resilience4j/Spring layer.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConcurrencyGateTest {
    @Test
    void neverEntersSourceMoreThanTwoAtOnce() throws Exception {
        Semaphore permits = new Semaphore(2);
        CountDownLatch twoStarted = new CountDownLatch(2);
        CountDownLatch releaseSource = new CountDownLatch(1);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            Callable<Boolean> load = () -> {
                if (!permits.tryAcquire()) {
                    return false; // Rejected.
                }
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                twoStarted.countDown();

                try {
                    if (!releaseSource.await(
                            2, TimeUnit.SECONDS)) {
                        throw new TimeoutException("fixture timeout");
                    }
                    return true;
                } finally {
                    active.decrementAndGet();
                    permits.release();
                }
            };

            Future<Boolean> a = pool.submit(load);
            Future<Boolean> b = pool.submit(load);

            assertTrue(twoStarted.await(
                    1, TimeUnit.SECONDS));

            Future<Boolean> c = pool.submit(load);
            assertFalse(c.get(1, TimeUnit.SECONDS));

            releaseSource.countDown();
            assertTrue(a.get(1, TimeUnit.SECONDS));
            assertTrue(b.get(1, TimeUnit.SECONDS));
            assertEquals(2, peak.get());
            assertEquals(2, permits.availablePermits());
        } finally {
            releaseSource.countDown();
            pool.shutdownNow();
        }
    }
}
```

**Test note:** slow CI/thread scheduling may need adjusted fixture deadlines; latches minimize races, yet verify tests are non-flaky. `Future.get`/`await` have timeouts to avoid hanging indefinitely.

### 28.1. Test Resilience4j, Not Just Custom Semaphores

A solid integration test must prove:

- `maxConcurrentCalls` is genuinely enforced.
- Call N+1 is rejected/fallen back with the right exception/status.
- Permits release when the source throws, times out, or cancels per contract.
- Metrics accurately reflect permitted/rejected calls.
- Spring proxies/annotations actually execute.
- On Caffeine cache HITs, **origin bulkheads never acquire**.

### 28.2. Do Not Test Only 2 Concurrent Keys

Also test:

- 1,000 requests for **the same key** (single-flight).
- 1,000 requests for **different keys** (global source cap).
- 50% of requests cancelled by callers while waiting.
- Heavy-tail source query durations.
- Redis outage while L1 is cold.
- Database pool/connection limit lower than total concurrent calls across pods.

## 29. Fault-Injection Matrix for Cache + Bulkheads

| Scenario | PASS Criteria |
| --- | --- |
| 100% Redis GET timeout | Redis bulkhead caps in-flight; DB fallback stays bounded |
| Normal Redis MISS | Not counted as ERROR, origin load within budget |
| 95% Caffeine HIT | Does not consume origin permits |
| Source 10× slower | Active loads stay under cap; bounded waits |
| Hot key expires | Single-flight coalesces loaders within supported scope |
| Many distinct keys MISS | Origin concurrency cap and rate limiter work |
| 20 pods cold-start together | Fleet-wide load stays within safe source budget |
| Background refresh flood | Does not starve critical request permits |
| Tenant A traffic jumps 100× | Tenant B keeps reserved/fair capacity |
| 200 ms caller deadline | No wasted tasks running past budget if cancellation supported |
| Bulkhead full | 503/429/degrade per contract; never record NOT_FOUND |
| Source throws exception | Zero permit leaks |
| ThreadPool queue full | Clear rejection; no unbounded memory |
| Retry-on-overload | Attempts and backoff remain bounded |
| Circuit breaker opens | Stops futilely loading failing source |
| Redis failover | ERROR metrics separate from MISS; budgeted recovery |
| Post-commit cache invalidation | Events/TTLs enforce freshness contracts |
| v41 loader arrives after v42 | Conditional publish prevents regression |
| Pod B holds Caffeine v41 | Cross-pod invalidation/source deadlines control staleness |
| Near-expiry L2 value copied to L1 | Does not reset hard source TTL |
| Authorization DENY on hot cache | Never returns private data |
| Stale query-result membership | Fresh entity details do not imply query page accuracy |
| Source NOT_FOUND | Proper negative TTL/invalidation, never cache TIMEOUT |
| HTTP 503 under overload | Not cached by CDNs as long-lived public responses |
| Overload metrics | Rejects, queues, source QPS, and p99 clearly show effect |

### 29.1. Test the Whole Path, Not One Bean

A unit test with `Bulkhead.of(...)` does not prove:

- `@Cacheable` intercepted via the Spring proxy.
- Redis client timeouts truly fit within deadlines.
- Pods A/B stay below global DB concurrency.
- An old worker cannot publish stale cache values.
- CDNs do not cache overload errors or user info.

Use integration tests with Spring context and real Redis/test services, then run multi-instance fault/load tests in staging.

## 30. Common Implementation Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Wrapping cache HITs in origin bulkhead | HITs eat slots, misses rejected | Gate only inside loader |
| Acquiring permit before single-flight wait | Followers exhaust all permits | Coalesce first, loader acquires |
| Unbounded queue in front of bulkhead | Thousands of requests accumulate | Bounded admission before queueing |
| No timeout inside source call | Permits held forever | Client timeouts/deadlines |
| Using only connection pool as bulkhead | Many threads still block on checkout | Admission before checkout |
| Calling DB unboundedly when Redis fails | Cascading DB outage | Origin gate, rate limit, breaker |
| 100 limit per pod, 50 pods | 5,000 concurrent to source | Fleet-wide budget |
| Mistaking rate limit for concurrency limit | Slow requests pile up | Need in-flight cap |
| Mistaking bulkhead for circuit breaker | Repeatedly calls failing source in slots | Health-based breaker |
| Mistaking single-flight for global limit | Distinct keys still overload | Global origin cap |
| Retrying `BulkheadFullException` immediately | CPU/retry storm | Fail fast, retry budget+jitter |
| Unbounded `ThreadPoolBulkhead` queue | Memory/latency explosion | Finite queue capacity |
| Blocking `Future.get` on event loop | Event-loop stalls | Async/non-blocking pipelines |
| Equating Redis connection count with concurrency | Wrong limit sizing | Measure client pending operations |
| Returning `[]` when bulkhead full | Wrong data, empty cached | Explicit error/degraded outcomes |
| Stale fallback without permission check | Data leak | Auth/freshness contract |
| Having bulkhead and dropping version check | Stale refills | SourceVersion/generation/fencing |
| L1 copying full TTL from old L2 | Source age breaches SLA | Remaining hard TTL |
| Measuring only hit rate | Blind to rejections/source overload | Per-tier metrics + p99 |
| Mixing foreground and background | Refreshes eat online slots | Class-based isolation |
| Fixed per-tenant caps without global cap | Sum of loads still exceeds source | Global + tenant limits |
| Configuring annotation with self-invocation | Gate never executes | Test proxy via context |
| Opening transaction before permit wait | Holds DB connection while rejected | Gate before resource acquire |
| Not releasing permits on exceptions | Capacity shrinks to 0 | `finally`/decorators |
| Expired lease yet old worker writes | Race causes inconsistency | Fencing/versioning |
| Long-term caching overload HTTP responses | CDN holds 503/429 unexpectedly | Clear header/status cache policy |

## 31. Bulkhead Design Checklist for Caching

Before rollout, answer:

1. **Which sources need protection?** Redis, DB, external APIs, search, reports?
2. **Which classes can affect one another?** Foreground, background, tenants, critical routes?
3. **Unit of in-flight measurement?** Commands, SQL statements, HTTP calls, logical loads?
4. **Safe source concurrency?** Measured under both normal and degraded latency?
5. **Pod count?** Does local `maxConcurrentCalls` multiplied cluster-wide exceed budget?
6. **Connection/thread budgets?** Headroom reserved for other workloads?
7. **Acquisition order?** Holding permits while waiting on single-flight or connections in the wrong order?
8. **Queues?** Where are waiter/task counts bounded?
9. **Deadlines?** Do client, Redis, source, and permit waits share one budget?
10. **Retries?** Do attempts/backoff/jitter avoid load amplification?
11. **Breakers?** Are failing Redis/sources bypassed when unrecoverable immediately?
12. **Fallbacks?** Which values allow staleness and which endpoints must fail safe?
13. **Keys/scope?** Are tenant, authorization, and query identity right before coalescing?
14. **Freshness?** Are sourceVersion, validUntil, and remaining TTL checked?
15. **Invalidation?** Do after-commit events, cross-pod L1, and Redis meet SLA?
16. **Error classification?** Are MISS, NOT_FOUND, ERROR, STALE, FORBIDDEN, and OVERLOADED separated?
17. **Metrics?** Available/used permits, rejections, queue waits, origin QPS, API p99?
18. **Fault tests?** Redis timeouts, source slowdowns, cold starts, loader races, multi-pod?
19. **Rollback?** Can gates be tuned/disabled without opening unlimited load to the source?
20. **Business impact?** Which requests take priority and which can be shed?

## 32. Comprehensive Case Study Exercise

An e-commerce system has **12 Spring Boot pods**, each using **Caffeine L1** and shared Redis L2. PostgreSQL safely handles roughly **120 concurrent product read queries** environment-wide after reserving budget for write transactions. Each pod has a HikariCP pool of max 24 connections; the catalog endpoint receives 20,000 QPS.

Healthy metrics (hypothetical):

```text
L1 hit rate:                95%
L2 conditional hit rate:    80%
Origin average latency:    40ms
Redis median latency:      2ms
App p99:                   70ms
```

The system suffers two incidents:

- 100% Redis timeouts for 2 minutes.
- A rolling deployment leaves 6 new pods with cold L1.

A developer plans:

```text
Redis Bulkhead maxConcurrentCalls = 500 per pod
Origin Bulkhead maxConcurrentCalls = 24 per pod
Retry every Redis error up to 5 times with no backoff
Caffeine @Cacheable(sync=true) for all queries
If DB bulkhead is full, return Product NOT_FOUND
ThreadPoolBulkhead queueCapacity = 100000
No sourceVersion or hard freshness
```

### 32.1. Questions

1. Explain how bulkheads protect resources; do they create additional DB capacity?
2. Distinguish concurrency limits from rate limiters and circuit breakers.
3. With 20,000 QPS, 95% L1 hit, and 80% L2 conditional hit, how many logical origin misses/s occur when healthy?
4. When Redis fails while L1 remains 95% warm, how many logical requests/s seek fallback DB before limits?
5. With 6 pods having cold L1, why can source load climb dramatically higher than healthy state?
6. Why can Origin Bulkhead 24/pod across 12 pods exceed the global budget of 120?
7. With 40ms mean source latency and 120 global source concurrency, what is the theoretical throughput ceiling under the simple formula?
8. If source latency rises to 200ms, what does the theoretical throughput ceiling drop to under the same formula?
9. Why should origin permits never wrap Caffeine HITs?
10. When 500 callers hit the same missing cache key, why run single-flight before the origin bulkhead?
11. If 500 callers bring 500 distinct keys, how much does single-flight help total load?
12. Why might a 500/pod Redis bulkhead fail to protect Redis clients/threads well?
13. What risk do 5 retries without backoff pose during a Redis outage?
14. Why is `queueCapacity=100000` unsuitable for request deadlines of a few hundred milliseconds?
15. If returning NOT_FOUND when the bulkhead is full, what happens to correctness and negative caching?
16. Pick an appropriate policy for public catalog browsing when the origin gate is full; can checkout price confirmation share the same fallback?
17. Does `@Cacheable(sync=true)` guarantee all 12 pods run only one loader for a key?
18. For 1,000 distinct keys missing simultaneously, what mechanisms are needed beyond single-flight?
19. How must per-pod `maxConcurrentCalls` change when autoscaling from 12 to 24 pods?
20. Why must Redis timeouts be recorded as ERROR rather than cache MISS?
21. Does a bulkhead stop a late-finishing v41 loader from overwriting v42? What else is needed?
22. If a Redis value has only 5 seconds of hard TTL left, should L1 grant a fresh 2-minute TTL?
23. How can a permission-check inside a `@Cacheable` body be bypassed on HITs?
24. Propose three bulkheads/partitions for Redis GET, product DB loads, and background reports.
25. List mandatory metrics to evaluate whether bulkheads are working.
26. Propose at least eight fault/integration tests before production.
27. If rejections rise yet the database stops crashing and critical checkout stays up, how do you assess success?
28. When using Resilience4j `@Bulkhead` in Spring, why must self-invocation and aspect ordering be tested?

### 32.2. Suggested Answers

1. Bulkheads partition in-flight/thread/queue budgets per group; they do not increase source capacity.
2. Concurrency limits keep N active; rate limiters bound start rates; breakers stop calling unhealthy sources.
3. 20,000 × 0.05 × 0.20 = **200 logical origin misses/s**.
4. 20,000 × 0.05 = **1,000 requests/s** seeking fallback if all L1 misses go to source.
5. New pods suffer far more L1 misses; if L2 also times out, DB absorbs far more—potentially near incoming traffic on cold pods.
6. 12 × 24 = **288 concurrent loads**, exceeding the safe global source budget of 120.
7. 120 / 0.040 ≈ **3,000 calls/s**, a theoretical ceiling only if the source sustains it.
8. 120 / 0.200 ≈ **600 calls/s**; worse latency lowers throughput under the same concurrency budget.
9. HITs do not use the DB; occupying slots rejects MISSes needlessly.
10. One loader represents the group and holds one permit; followers wait with bounds/deadlines.
11. Very little; each distinct key still needs a loader, requiring a global origin limiter.
12. 500 × 12 = 6,000 potential in-flight Redis commands; client pending queues/threads/networks can overload.
13. Retry storms amplify commands/connection waits and prolong outages; use budgets, backoff+jitter, and breakers.
14. Hundreds of thousands of tasks wait past deadlines, eating memory and causing delayed overload.
15. OVERLOADED is not NOT_FOUND; it can populate false negative caches, hide errors, and return wrong data.
16. Public catalogs can serve stale fallbacks **if** within grace/freshness budgets; checkout must verify authoritative state or reject/defer.
17. No. It only coalesces within an appropriate provider/JVM/cache instance.
18. Global concurrency/rate limits, bounded queues, admission, and optimized origin queries.
19. Lower per-pod budgets or enforce global admission; avoid doubling total in-flight loads.
20. ERROR means the cache backend failed to respond, whereas MISS means the key is absent; fallbacks/circuits/metrics differ.
21. No; requires sourceVersion/conditional publish/generation/fencing.
22. No; cap remaining hard TTL ≤5s or validate hard deadlines on reads.
23. The interceptor returns cache HITs before the body executes; mandatory auth must sit in the use case outside cached readers.
24. Redis GET gate sized to client budget; product DB origin gate sized to DB safe capacity; small report/background gate isolated from interactive traffic.
25. Available/active permits, rejections, wait/queue depths, Redis errors, origin QPS, DB pool waits, API p95/p99, 503/429, stale served.
26. Redis outage, cold L1, slow source, same-key stampede, distinct-key flood, multi-pod cap, permit release on source exceptions, cancellation/deadlines, stale refills, tenant fairness.
27. Can represent proper protective behavior if rejections align with policy and user-critical SLAs hold; continue monitoring retries/user impact.
28. Annotations rely on AOP proxies, self-invocation bypasses them, and aspect order dictates which steps hold permits.

## Key Takeaways

**Bulkheads** isolate resources so one failing read path or cache dependency does not drag down the rest of the system. **Concurrency limits** cap executing calls; **rate limiters** control start rates; **circuit breakers** curb calls to failing backends; **timeouts/deadlines** prevent resources from being held forever; **single-flight** coalesces same-key calls. In a **Caffeine L1 → Redis L2 → database/API** stack, place Redis bulkheads around Redis operations and **origin bulkheads strictly on post-MISS loaders**, preferring single-flight before permits and keeping queues bounded; during cache outages, never fall back to the source unboundedly. A local 24/pod gate across 12 pods allows up to 288 in-flight—always think in terms of **cluster-wide budgets**. Never confuse `BulkheadFullException` with NOT_FOUND/MISS, never bypass authorization, never cache errors as real data, and never mistake bulkheads for replacements of sourceVersion/TTL/invalidation. Measure `rejected`, active permits, waits/queues, origin QPS, connection pool waits, API p95/p99, and stale served to prove the system **tolerates faults better, not merely runs fast when caches are warm**.
