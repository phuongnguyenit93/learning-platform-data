# Circuit Breakers, Bulkheads, and Graceful Degradation

A NoSQL-backed service may be running normally when a replica suddenly slows down, leadership changes, cross-AZ networking becomes unstable, or a partition turns hot. If every request keeps calling the database, waiting for timeouts, and retrying without bounds, **a single dependency fault can cascade into a full application outage**: connection pools drain, queues swell, CPU burns on retries, and unrelated endpoints grind to a halt.

Three complementary technique families limit the blast radius:

1. **Circuit breaker:** temporarily halts calls to a failing or overly slow dependency while permitting controlled recovery probes.
2. **Bulkhead (resource isolation):** allocates separate concurrency, thread, connection, and queue budgets so one dependency or tenant cannot exhaust shared resources.
3. **Graceful degradation:** when full functionality cannot be served, continues serving **permitted** functions with appropriate freshness/precision, or returns a clear rejection or pending state.

These three mechanisms are **distinct yet complementary**. An open breaker does not replace concurrency limits; a bulkhead isolates resources without knowing which data may be stale; fallbacks must never silently bypass inventory, payment, or authorization invariants.

This lesson belongs to the **Distributed Failures and Retries** chapter of the **NoSQL Database** module. Its goal is to design fault-tolerant read/write paths for MongoDB, Cassandra, Redis, DynamoDB, and similar systems by defining safety boundaries, latency budgets, load limits, fallback criteria, and failure verification.

---

## 1. From one slow database to a cascading failure

Suppose `Order API` serves 500 requests/s and each request normally calls NoSQL in roughly 40 ms. Suddenly a slow node causes calls to take 4 seconds before timing out.

```text
                         +---------------------+
Client requests -------->| Order API           |
                         |                     |
                         | Worker threads      |
                         | Connection pool     |
                         +----------+----------+
                                    |
                                    v
                         NoSQL query slows down
                                    |
                     timeout -> retry -> timeout
                                    |
                       queues and in-flight grow
                                    |
                   other endpoints also starve for resources
```

Even if `Profile API` only reads cache and has zero backend errors, it slows down if it shares the same web worker pool or database connection pool with `Order API`.

### 1.1. The problem is more than just a failing database

Several failure modes can unfold:

- **Cascading failure:** one failing dependency exhausts resources in upstream services.
- **Retry storm:** clients and services retry together, sending even heavier load to an impaired source.
- **Queue buildup:** arrival rate exceeds completion rate, causing wait times to grow with queue depth.
- **Thread/connection exhaustion:** every worker sits blocked on I/O.
- **Brownout:** the system still returns some responses, yet p99 latency and error rates degrade sharply.
- **Thundering herd:** the instant a dependency recovers, all callers flood it simultaneously.
- **Timeout amplification:** multiple layers each wait nearly their full local timeout, blowing past the end-to-end deadline.

Availability is not measured solely by **how many nodes are up**. It must be tied to completing operations within the business **latency, consistency, and correctness contract**.

### 1.2. Three questions to ask immediately

1. **Which calls should fail fast** when the database is unhealthy?
2. **How much resource is a failing call group allowed to hold at most?**
3. **When normal execution cannot proceed safely, what alternative response is the API permitted to return?**

These correspond respectively to circuit breakers, bulkheads, and graceful degradation.

---

## 2. Map of resilience mechanisms

| Mechanism | Primary decision | Example | Does not solve by itself |
| --- | --- | --- | --- |
| **Timeout** | Max wait per operation | Bound MongoDB read to 200 ms per deadline | Retry storms; resources held while waiting |
| **Deadline** | Total time left for whole request | Checkout has 800 ms total budget | Correctness; unknown write outcomes |
| **Retry** | Whether to retry transient errors | Retry a transient read once | Prolonged outages; non-idempotent side effects |
| **Circuit breaker** | Whether to dispatch calls to a failing dep | Reject recommendation reads before calling | Resources of already in-flight calls; correctness |
| **Bulkhead** | Max concurrent calls allowed | 30 concurrent calls to search cluster | Detecting dependency degradation |
| **Rate limiting** | How many requests accepted per interval | 200 requests/s per tenant | Tail latency from slow calls |
| **Load shedding** | Which requests to drop under overload | Return 503 for noncritical reads | Producing accurate data when source is down |
| **Backpressure** | Slow down upstream producers | Consumer throttles when downstream lags | Side effects already executed |
| **Fallback/cache** | What to return when primary is down | Catalog from cache with timestamp | Unique reservations or payments |
| **Hedging** | Issue parallel read to cut tail latency? | Query another replica when slow | Can add load and induce overload |
| **Idempotency** | Can logical retries duplicate effects? | Same `paymentAttemptId` | Dependency outage or saturation |
| **Quorum/replication** | Which replicas must participate in R/W | Majority commit per protocol | Stopping app-level cascading failures |

A resilient system uses **multiple layers**, each with a clearly bounded responsibility.

---

## 3. Identifying dependencies and failure boundaries

Never use a single circuit breaker for “all NoSQL operations.”

An application might have:

```text
Product API
  +--> catalog-cache (Redis)
  +--> catalog-db (MongoDB)
  +--> search-index

Booking API
  +--> availability-db
  +--> reservation-writer
  +--> payment-provider

Reporting API
  +--> analytics-store
```

An outage in `search-index` must not trip `reservation-writer`. Conversely, defining multiple breaker names that all share one tiny thread pool still **fails to isolate the blast radius**.

### 3.1. Choosing breaker boundaries

You can partition breakers by:

- Physical dependency or cluster.
- Operation class: fast reads, heavy aggregations, critical writes.
- Region or endpoint when failure paths are independent.
- Pool or connection mode.
- SLA and fallback policy.
- Tenant tier when true priority isolation exists.

Avoid creating per-customer-ID breakers: excessive breaker instances cause **cardinality explosion**, waste memory, and make metrics hard to monitor.

### 3.2. Failure domains differ from service names

Two differently named APIs may share **the same MongoDB cluster or network link**, creating correlated failures. Dependency maps must reflect real underlying resources:

```text
Browse API ----+
               +--> mongo-cluster-A --> same AZ network
History API ---+
Checkout API ------> mongo-cluster-B --> payment provider
```

To protect effectively, both breakers and bulkheads must understand **which resources fail together**.

---

## 4. What is a circuit breaker?

A circuit breaker borrows from electrical breakers: when a dependency shows signs of failing, the system **stops sending fruitless calls** for a cooldown window and then probes recovery safely.

Three classic states:

- **CLOSED:** permits calls; tracks success/failure/slowness over a window.
- **OPEN:** fails fast on normal calls without invoking the dependency.
- **HALF_OPEN:** allows a small number of probe requests; closes or re-opens based on their outcome.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow rate exceeds threshold with enough samples
    OPEN --> HALF_OPEN: Wait duration elapsed / probe allowed
    HALF_OPEN --> CLOSED: Probes meet recovery criteria
    HALF_OPEN --> OPEN: Probe fails or too slow
```

### 4.1. `CLOSED` does not mean the dependency is 100% healthy

Individual calls can still fail while the breaker stays `CLOSED`; it only trips once **a statistical policy** crosses its threshold.

### 4.2. `OPEN` does not mean “problem fixed”

`OPEN` only means callers **proactively stopped trying** for a window to relieve pressure and fail fast. The dependency might still be down or already healthy—the breaker simply hasn't checked yet.

### 4.3. `HALF_OPEN` must cap probes

If 1,000 callers exit `OPEN` simultaneously and rush the database, you trigger a **thundering herd** right as it recovers. `HALF_OPEN` must allow only a strictly bounded number of probes.

### 4.4. Circuit breakers usually live in callers

Each API instance maintains its own view of observed traffic. There is no automatic **cluster-wide breaker state**. Some systems centralize state, though you must weigh latency, durability, and avoid turning the coordination service itself into a new single point of failure.

---

## 5. Trip thresholds: beyond raw failure counts

A policy often computes:

\[
\text{FailureRate}
=
\frac{\text{calls recorded as failures}}
     {\text{total calls eligible for statistics}}.
\]

**Illustrative** example:

- Sliding window holds the last 40 calls.
- Minimum 20 calls required before evaluating opening.
- Out of 40 calls, 22 failed.
- Failure rate = 55%.
- Open threshold is set to 50%.

When all conditions align, the breaker transitions to `OPEN`.

### 5.1. Count-based vs. time-based windows

- **Count-based:** evaluates the most recent \(N\) calls.
- **Time-based:** evaluates calls within a recent time interval.

At very low traffic, a time window might hold only 2 requests with 1 failure; a 50% rate **is not enough evidence** of a broad dependency outage. Require a *minimum call count* or explicit guard.

### 5.2. Failure rate and slow-call rate

A database might still return `200 OK` after taking 10 seconds. Counting exceptions alone won't trip the breaker even as every worker thread hangs.

Many circuit breakers support **slow-call rate**:

\[
\text{SlowRate}
=
\frac{\text{calls exceeding latency threshold}}
     {\text{total measured calls}}.
\]

Pick thresholds based on SLOs, timeouts, and operation class—never apply a single 200 ms bar to both point reads and batch analytics.

### 5.3. Never treat example numbers as production defaults

Numbers like 20 calls, 50%, or 10 seconds only illustrate the algorithm. Real thresholds depend on **traffic volume, normal latency variance, the impact of opening, and dependency recovery time**.

---

## 6. Classifying errors: which failures should trip the breaker?

Not every unsuccessful response indicates a broken dependency.

| Outcome | Count as dependency failure? | Rationale |
| --- | --- | --- |
| Network timeout / connect failure | Usually yes | Network loss or unresponsive dependency |
| Repeated connection resets | Usually yes | Unhealthy transport path |
| Server unavailable / overloaded | Usually yes | Signals need to shed load |
| Quorum unavailable | Operation-dependent, often yes | Insufficient replicas for required consistency |
| DB read deadline exceeded | Usually yes | Tail latency / SLO breach |
| Provider rate limit / throttling | Needs dedicated policy | Often a slow-down signal, not a dead node |
| Valid `NOT_FOUND` | Usually no | Normal business result |
| Validation error | No | Bad caller input, not dependency outage |
| Expected unique-key conflict | No | Invariant enforcement working properly |
| Out of stock / booking conflict | No | Normal business outcome |
| Unauthorized due to invalid token | No | Not a database availability fault |
| Rejected by caller bulkhead | Usually not counted toward DB breaker | Request never reached dependency |
| Breaker itself returning `OPEN` | Do not count as fresh DB failure | Avoid self-amplifying feedback loops |

### 6.1. Handle 429 and throttling thoughtfully

For quota- or throughput-limited NoSQL services, throttling responses call for **slowing down, backoff with jitter, and capacity tuning**. Tripping a breaker outright may fit broad overload policies, yet can also block legitimate traffic when only one tenant exhausts its quota.

Distinguish **global quotas, per-partition limits, per-tenant limits, and true provider outages**.

### 6.2. For writes, failures can leave unknown outcomes

A timed-out write might have applied at the source. The breaker may open to shield new traffic, while the earlier write must be resolved via **idempotency/reconciliation**—never arbitrarily marked `FAILED` or resent with a new ID.

---

## 7. Designing `HALF_OPEN` and recovery

Suppose a breaker tripped `OPEN` after losing connectivity to a replica group. After 20 seconds, it allows 2 probes.

```text
OPEN
  |
  | wait duration elapsed
  v
HALF_OPEN
  +--> Probe A
  +--> Probe B
  +--> Other requests rejected/fallback
  |
  +--> Success criteria met -> CLOSED
  +--> Failure/slow per policy -> OPEN
```

### 7.1. Never use probes with irreversible side effects

A probe must never **capture real payment** or allocate seats without idempotency. Prefer safe read-only checks or properly keyed, idempotent operations.

### 7.2. Overly trivial health checks can be unrepresentative

A DB `PING` can succeed while queries on hot indexes time out or majority writes miss quorum. Probes should exercise **the actual path being protected** without generating heavy load.

### 7.3. Hysteresis and backoff on recovery

If a dependency flaps:

```text
CLOSED -> OPEN -> HALF_OPEN -> OPEN -> ...
```

Increase the `OPEN` cooldown after consecutive failed recoveries, and add jitter so multiple API instances do not probe in lockstep.

### 7.4. When should the breaker close?

Not from a single `200` ping. Require **enough successful probes within acceptable latency**, optionally ramping traffic gradually after closing.

---

## 8. A circuit breaker is not a rate limiter

Breakers pause calls based on **observed health**; rate limiters enforce **frequency budgets**.

Examples:

- Database is healthy, yet one tenant fires 10,000 requests/s over quota -> rate limiting/load shedding is primary, not a circuit breaker.
- Database lost quorum with only 100 requests/s -> a breaker prevents lingering timeouts even at low QPS.

### 8.1. A breaker relieves the dependency, yet isn't sufficient alone

When `OPEN`, new calls stop hitting the DB. However, **calls dispatched before opening** may still sit in connection pools holding resources.

### 8.2. Breakers do not bound queues either

If 5,000 requests pile up *before* reaching the breaker check, the service still chokes. Pair breakers with **admission control, bounded queues, and bulkheads** on the caller side.

---

## 9. Deadlines and timeouts: the first line of defense

A **timeout** bounds how long one operation waits. A **deadline** is the absolute cutoff by which the entire request must finish per contract.

Example:

```text
Checkout API deadline: 800 ms
  |-- auth step
  |-- inventory validation
  |-- database write
  |-- response serialization
```

If every step sets its own 800 ms timeout, total latency can exceed the deadline several times over.

### 9.1. Allocating the latency budget

One planning approach:

\[
T_{\text{overall}} \ge
T_{\text{auth}}+
T_{\text{db}}+
T_{\text{serialization}}+
T_{\text{network buffer}}.
\]

This is an **approximate sequential budget**. With parallel steps, account for the slowest branch and overhead rather than summing naively.

### 9.2. Propagate remaining deadline

Before calling NoSQL, compute:

\[
T_{\text{remaining}}
=
T_{\text{deadline}}
-
T_{\text{now}}.
\]

If only 50 ms remain for a query that normally takes 150 ms, **fail fast** or fall back cleanly instead of launching a doomed call.

### 9.3. Client timeouts do not guarantee server cancellation

Stopping the wait on the client does not mean the server halted the query, write, or external side effect. Use driver/database cancellation and deadline propagation where supported alongside concurrency caps.

### 9.4. Account for timeouts across every layer

- Connection establishment timeout.
- Connection pool acquisition timeout.
- Socket/read timeout.
- Server-side query execution time limit if supported.
- End-to-end request deadline.
- Transaction/commit deadline and unknown-outcome semantics.

Never substitute **one huge timeout** for proper end-to-end path design.

---

## 10. Retries need a budget, not blind reflexes

Retries help on transient blips, yet worsen outages when backends are overloaded.

A sound policy includes:

- Retrying only errors classified as transient.
- Maximum attempts bounded by the **end-to-end budget**.
- Exponential backoff with jitter.
- Stopping retries once the deadline expires.
- No retries when the circuit is `OPEN` except controlled probes.
- Never retrying non-idempotent writes with unresolved outcomes.
- A shared rate budget to prevent multi-layer amplification.

### 10.1. Exponential backoff

With base delay \(b\) and retry index \(k\):

\[
d_k = \min(d_{\max}, b \times 2^k).
\]

Add jitter so clients do not synchronize into waves.

```text
Error -> random wait -> retry with same logical ID
                     -> if deadline exhausted: stop
```

Choose parameters from workload traits and timeouts; never treat a delay formula as a guarantee of recovery.

### 10.2. Retry amplification

If each layer in a 3-hop chain retries up to 3 attempts, one logical request can trigger up to:

\[
3 \times 3 \times 3 = 27
\]

calls at the deepest layer in the worst case, depending on execution.

Use **one coordinated retry policy** instead of letting HTTP client, service mesh, driver, and worker retry independently.

### 10.3. Retry budgets over raw attempt counts

Reserve at most \(r\%\) of traffic for retries over a window per dependency, preventing retries from dominating load during outages.

### 10.4. Driver-level retries

MongoDB, Cassandra, and cloud SDKs implement built-in retry behaviors by operation class. Before adding application retries, verify **what the driver already retries and under what semantics**.

**Never write loops resending `$inc` or payment captures without idempotency.**

---

## 11. Ordering breakers, retries, timeouts, and bulkheads

A conceptual pipeline:

```text
HTTP request
    |
    v
Deadline remaining?
    |
    v
Admission / rate limit
    |
    v
Circuit breaker: OPEN? -> fallback/reject
    |
    v
Bulkhead: permit/slot available? -> fast reject
    |
    v
Dependency call with bounded timeout
    |
    +--> success
    |
    +--> transient failure -> budgeted retry policy
    |
    +--> unknown write outcome -> lookup/idempotent resolution
```

### 11.1. Wrapper ordering alters semantics

A library may wrap the breaker **around** all retries or count each individual attempt **inside** retries. They measure different things:

- Breaker tracks logical request outcomes.
- Breaker tracks individual physical attempts.

Neither order is universally right—**choose intentionally** and monitor accordingly.

### 11.2. Bulkheads should bound active resource-holding attempts

Holding a bulkhead permit while sleeping through backoff ties up slots unnecessarily. Releasing permits between retries works only if aggregate concurrency still stays bounded.

### 11.3. Never let fallbacks call back into an `OPEN` dependency

A fallback reading “cache” whose cache-miss handler calls the very NoSQL DB whose breaker is `OPEN` defeats the breaker. Map the **complete dependency graph of every fallback**.

### 11.4. Prevent recursive fallbacks

```text
Database fails
  -> Cache fallback fails
      -> Search fallback calls database again
          -> ...
```

Every degradation path needs **a termination point** and depth limit—never a cycle.

---

## 12. Bulkheads: isolating resources like watertight compartments

The term *bulkhead* comes from ship hulls: flooding one compartment does not sink the rest of the vessel.

In applications, a bulkhead bounds concurrent operations or resources per dependency.

```text
API Server
+------------------------------------------------+
| Pool A: Product reads       max 40 concurrent   |
| Pool B: Booking writes      max 20 concurrent   |
| Pool C: Analytics queries   max 4 concurrent    |
+------------------------------------------------+
                |               |           |
                v               v           v
           Catalog DB      Booking DB    Analytics
```

If Analytics stalls, at most 4 slots remain occupied; booking writes retain their budget.

### 12.1. Two common forms

1. **Semaphore bulkhead:** caps concurrent executions entering a work group at \(N\).
2. **Thread-pool/worker bulkhead:** dedicates separate executors and bounded queues.

### 12.2. Semaphores do not enforce timeouts automatically

A semaphore bounds entry, yet a hung call holds its permit indefinitely. Pair it with timeouts/cancellation, `finally` release, and stuck-call monitoring.

### 12.3. Thread pools do not automatically abort remote I/O

Interrupting a thread does not reliably halt server-side queries, socket I/O, or external side effects. Combine with driver cancellation and deadlines.

---

## 13. Little's Law: why rising latency spikes concurrency

For a stable system over an observation window, **Little's Law**:

\[
L = \lambda W
\]

where:

- \(L\): average number of requests inside the system.
- \(\lambda\): arrival/completion throughput in steady state.
- \(W\): average time a request spends in the system.

Suppose an endpoint serves 200 requests/s and each holds a DB slot for 0.15 s on average:

\[
L = 200 \times 0.15 = 30
\]

about 30 in-flight calls on average.

If latency climbs to 2 seconds while arrivals stay 200/s, concurrency needed to avoid queuing rises to:

\[
L = 200 \times 2 = 400.
\]

This is a **planning model**, not a guarantee arrivals hold steady under overload. In practice pools saturate earlier, triggering queues and timeouts.

### 13.1. A 40-slot bulkhead

If at most 40 concurrent DB calls are allowed, slowing downstream forces extra calls to:

- Wait in a **bounded queue**, or
- Fail fast per policy.

Even if some requests receive `503/BUSY`, the system avoids **hanging every thread**, keeping unrelated features responsive.

### 13.2. Why overly tight limits also hurt

If a healthy DB needs 100 concurrent calls to meet SLO, capping at 20 artificially throttles traffic. Size limits using **baseline latency, capacity, burst profile, and foreground goals**, never guesswork.

---

## 14. Java: minimal semaphore bulkhead

Standard Java snippet demonstrating **concurrency bounding**, not a full resilience library.

```java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class DependencyBulkhead {
    private final Semaphore permits;

    public DependencyBulkhead(int maxConcurrentCalls) {
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException("maxConcurrentCalls > 0");
        }
        this.permits = new Semaphore(maxConcurrentCalls, true);
    }

    public <T> T call(Callable<T> action) throws Exception {
        Objects.requireNonNull(action, "action");

        if (!permits.tryAcquire()) {
            throw new RejectedExecutionException(
                "Dependency bulkhead is full"
            );
        }

        try {
            return action.call();
        } finally {
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }
}
```

Illustrative usage:

```java
DependencyBulkhead catalogBulkhead =
    new DependencyBulkhead(32);

try {
    Product product = catalogBulkhead.call(
        () -> catalogRepository.findById("sku-1")
    );
    // Return product to the caller.
} catch (RejectedExecutionException overloaded) {
    // Only use cache if the business contract allows stale data.
}
```

`Product` and `catalogRepository` are application placeholders; the bulkhead class is standalone reusable Java.

### 14.1. Limitations of this example

- `tryAcquire()` does not block because it aims to **fail fast**.
- If `action.call()` hangs forever, the permit remains held until it returns.
- Fair semaphores mitigate certain starvation patterns without providing tenant-level fairness.
- Lacks integrated metrics, retries, circuit breaking, or timeouts.
- Does not isolate external executors or connection pools.
- Bulkhead rejections must not automatically count as database failures.

Production implementations need instrumentation plus driver/request deadlines and cancellation.

---

## 15. Connection pools, queues, and thread pools must be isolated together

A classic mistake is creating three separate semaphores while all three share **one 10-connection pool**. Once analytics grabs all 10 connections, bookings stall anyway.

### 15.1. True end-to-end isolation

Account simultaneously for:

- Worker threads and executors.
- Connection pools per dependency or role.
- Queue depth and permit wait times.
- Heap and cache memory.
- Backend read/write capacity.
- Network ingress/egress.
- Tenant/service quotas.
- Synchronous request locks.

### 15.2. Unbounded queues are a hazard

An 8-thread executor with an unbounded queue accepts tens of thousands of tasks, bloating memory and delivering expired responses.

Bound configurations explicitly:

```text
Max active calls: 8
Max waiting requests: 20
Queue wait timeout: 50 ms
On full: reject with explicit outcome
```

These numbers are an **illustrative policy**; tune real values from capacity and SLOs.

### 15.3. Bounded queue vs. no queue

- **No queue:** immediate rejection once concurrency saturates; great for tight deadlines.
- **Small bounded queue:** smooths tiny bursts; pair with queue timeouts.
- **Large queue:** only valid when delays are acceptable and work is durably persisted/coordinated; never default to large queues in synchronous APIs.

---

## 16. Tenant- and priority-based bulkheads

One large tenant can flood shared pools with reads and degrade latency for smaller tenants.

### 16.1. Service tiers

```text
Database capacity budget
    |
    +-- Critical writes
    +-- Normal interactive reads
    +-- Low-priority analytics
    +-- Background maintenance
```

With explicit budgets per tier, runaway analytics cannot easily take down checkout.

### 16.2. Avoid creating millions of per-ID pools

Fine-grained per-tenant pools cause semaphore/pool sprawl and operational pain. Prefer:

- Tier-level pools.
- Weighted fair queues.
- Per-tenant rate limits.
- Shared pools with reservations for critical traffic.
- Dedicated resources only for exceptionally large tenants.

### 16.3. Enforce access controls even in fallbacks

Resource isolation does not relax data isolation: fallback cache keys must include **tenant scope and authorization context** to prevent cross-tenant data leaks.

---

## 17. Load shedding: reject early to save the rest

Near saturation, accepting every incoming request can cause **all requests** to fail. *Load shedding* deliberately drops or rejects excess traffic by policy.

Example:

```text
Inbound requests
       |
       v
Admission controller
       |
       +--> Critical booking writes -> reserved capacity
       |
       +--> Catalog read -> normal capacity
       |
       +--> Analytics export -> reject/defer when overloaded
```

### 17.1. Response patterns

| Context | Appropriate response |
| --- | --- |
| HTTP API temporarily overloaded | `503 Service Unavailable` with sensible retry guidance |
| Client exceeds quota / rate limit | `429 Too Many Requests` when applicable |
| Intent persisted durably, unfinished | `202 Accepted` with operation ID and `PENDING` status |
| Cached data eligible for fallback | `200` with `stale`/`lastUpdated` metadata if contract allows |
| Critical decision lacks quorum | Reject or `PENDING`—**never fake confirmation** |

### 17.2. `202 Accepted` must be backed by durability

Never return `202` if the request sits only in a volatile RAM queue lost on crash. Promising eventual execution requires **a durable job/outbox, operation ID, retries, and a status lookup path**.

### 17.3. Prioritize instead of dropping blindly

When inventory holds, payments, permission revocations, and avatar fetches share a quota, shed by **priority and risk** rather than dropping indiscriminately.

---

## 18. Graceful degradation is a business contract

*Graceful degradation* is not “just return whatever on error.” It is a pre-agreed contract defining **which features may pause, how stale data may be, and what UI disclosures are required**.

### 18.1. Degradation matrix for a car rental app

| Feature | When dependency fails | Degradation path | Forbidden behavior |
| --- | --- | --- | --- |
| Vehicle catalog | Search index slow | Return cached listings with `lastUpdated` | Claiming a vehicle is definitely available |
| Recommendations | Recommendation DB down | Hide recommendations or show popular picks | Blocking the entire booking page |
| Images | Object storage/CDN slow | Placeholder or older cached thumbnail if allowed | Bypassing image access controls |
| Trip history | Read replica lag | Use session-consistent read or show “updating” | Returning wrong history silently |
| Vehicle hold | Reservation authority/quorum lost | Return `PENDING`/`UNAVAILABLE` | Confirming two customers on one car |
| Payment | Provider timeout | Return `PAYMENT_UNKNOWN`, look up/reconcile | Creating a new payment while prior is unknown |
| Permission revocation | Authorization source down | Fail closed on sensitive actions | Trusting stale grants indefinitely |
| Statistics | Analytics DB down | Show latest snapshot with watermark | Presenting stale numbers as real-time |

Define degradation **per endpoint and operation**, never via an app-wide “fallbackOnAnyError” flag.

---

## 19. Fail-open vs. fail-closed must be clearly understood

Two frequently misused terms:

- **Fail-open:** when a check is unavailable, the system still permits the action or displays fallback data per policy.
- **Fail-closed:** when required conditions cannot be verified, the system denies the action or holds an unconfirmed state.

### 19.1. When fail-open may make sense

- Serving cached marketing banners when recommendations fail.
- Serving validly cached public documentation.
- Skipping a non-essential analytics side-step during checkout.
- Buffering telemetry durably or lowering sampling if policy permits.

### 19.2. When fail-closed is usually mandatory

- Unable to verify authorization to delete sensitive data.
- Unable to verify unique seat availability before confirming a booking.
- Unable to verify hard quotas before resource allocation.
- Unable to confirm whether a payment captured before retrying with a new charge.
- Unable to verify fulfillment state before triggering irreversible dispatch.

### 19.3. Fail-closed does not preclude good UX

An API can respond cleanly:

```json
{
  "operationId": "booking-123",
  "status": "PENDING_VERIFICATION",
  "message": "Unable to confirm vehicle reservation right now"
}
```

The core principle is **never announcing a guaranteed result without sufficient authoritative proof**.

---

## 20. Cache fallback: serving stale data conditionally

Reading from cache during database outages keeps catalog pages responsive, provided staleness is bounded.

### 20.1. Distinguish three cache patterns

1. **Read-through:** cache misses invoke the database to load data.
2. **Write-through/write-behind:** updates cache synchronously or asynchronously with writes per policy.
3. **Stale-while-revalidate:** serves stale entries within an allowed window while refreshing in the background.

Each carries different failure semantics. When the DB breaker is `OPEN`, a read-through miss **must not blindly call the `OPEN` database**.

### 20.2. Freshness budgets

Example policy:

```yaml
# Illustrative application contract, not Redis/MongoDB syntax.
endpoint: GET /catalog/public
fallback:
  source: cache
  max_staleness_seconds: 120
  require_tenant_scope: true
  return_last_updated: true
  on_cache_miss: 503
```

120 seconds is a **product assumption**, not a universal recommendation.

### 20.3. TTL alone does not prove freshness

A cache entry with a 120-second TTL could have been populated from a **lagging replica** or stamped with skewed clocks. True freshness requires knowing the **authoritative commit point, version, or watermark** and how lag is measured.

### 20.4. Cache serves display UI, not resource allocation

Showing “1 car left” from cache may be fine if the booking API always validates via an **atomic conditional write at the authoritative store**. Never rely on stale cache to confirm inventory.

---

## 21. NoSQL replica fallback: is relaxing consistency safe?

When the primary is unavailable, it is tempting to route reads to secondaries or relax read/write consistency to keep responding.

**This is a business decision, not a pure technical tweak.**

### 21.1. Questions before relaxing consistency

- Does the read require **read-your-writes**?
- Can a user who already saw a newer version tolerate seeing an older one?
- Does the data govern permissions, finances, or reservations?
- When a replica lags, can the UI communicate it clearly?
- Could weaker consistency break **invariant verification**?
- Could minority writes risk split-brain or rollbacks?
- Do your engine and driver actually support that mode in the current topology?

### 21.2. Never silently downgrade write concern

If your contract promises durable majority confirmation for every confirmed order, **never secretly downgrade `majority` to weak ACK** during quorum loss just to keep returning `CONFIRMED`.

Doing so alters RPO, rollback exposure, and order trustworthiness.

### 21.3. Secondary reads can fit specific endpoints

Catalogs, recommendations, and analytics often tolerate eventual reads under clear SLOs. Balances, post-write views, permissions, and workflow transitions usually need stronger paths.

**Consistency fallbacks must be chosen per data class, never via a blanket `catch(Exception)`.**

---

## 22. MongoDB: breakers do not replace read/write concerns or transactions

MongoDB replica sets provide primary/secondary routing, read preferences, read concerns, and write concerns. These govern **read/write semantics**; circuit breakers govern **how callers react when calls fail or stall**.

### 22.1. A critical write

`mongosh` example for conditional inventory reservation:

```javascript
const lab = db.getSiblingDB("resilience_lab");

lab.inventory.updateOne(
  {
    _id: "sku-1",
    available: { $gte: 1 }
  },
  {
    $inc: { available: -1 }
  },
  {
    writeConcern: { w: "majority" }
  }
);
```

`available >= 1` enforces the document-level invariant. `majority` write concern enforces **commit acknowledgment**. Neither can be replaced by a **circuit breaker**.

### 22.2. When quorum cannot be reached for writes

An application can:

- Stop issuing new confirmations.
- Persist a **pending request** if an independent durable store with clear ownership exists.
- Return `503` or `PENDING` per the API contract.
- Reconcile unknown-outcome writes once the cluster recovers.

Never claim a `PENDING` request is durable if held solely in process memory.

### 22.3. Secondary reads

Read preferences allow routing to secondaries where supported, though secondaries can lag. Pair with read concerns and session tokens suited to each endpoint's *freshness* needs.

### 22.4. Heavy queries starve pools

Long reporting aggregations need **dedicated bulkheads, connection isolation, and server-side execution caps** so they do not starve checkout. When every report holds a connection for seconds, breakers alone aren't enough.

---

## 23. Cassandra: consistency levels, timeouts, and overload

Cassandra offers consistency levels like `ONE`, `LOCAL_QUORUM`, and others by version/model. Never assume dropping from `LOCAL_QUORUM` to `ONE` is a harmless fallback.

### 23.1. Eventual reads for noncritical data

Recommendation tables may allow weaker consistency within SLA. When the cluster degrades, callers can short-circuit and serve cached read models instead.

### 23.2. Resource-allocating writes

When quotas, reservations, or hard invariants rely on conditional writes/LWT or a specific authority, weak read consistency cannot replace write-time preconditions.

### 23.3. Timeouts often reflect localized overload

Cassandra read/write timeouts can stem from dead nodes, network issues, compaction, hot partitions, or slow replicas. Cluster-wide breakers ease caller pressure, yet you must inspect **which query or hot partition** drives saturation rather than blocking the whole cluster for one hot key.

### 23.4. Bulkheads for range scans and analytics

Wide scans or partition-key-less queries create heavy load. Isolate analytical readers, cap concurrency, and align queries with partition keys—never expect circuit breakers to fix bad data modeling.

---

## 24. Redis: cache outages and back-fallback storms

A common architecture:

```text
Client -> Redis cache -> MongoDB source
```

### 24.1. When Redis fails

An intuitive fallback is **sending every read straight to MongoDB**. Yet dumping 20,000 QPS normally absorbed by cache onto the source DB can immediately crush it.

This is a **cache avalanche**.

### 24.2. Defensive controls

- Bulkheads and rate limits on cache-miss-to-DB paths.
- Bounded stale local caches where permitted.
- Per-key single-flight / request coalescing to collapse concurrent misses.
- TTL jitter so keys do not expire en masse.
- Backpressure and load shedding when DB approaches saturation.
- Controlled cache warm-up concurrency once Redis recovers.

### 24.3. What is single-flight?

When 500 concurrent requests miss on `product:123`:

```text
500 callers
    |
    v
1 backend fetch (within a coalescing group)
    |
    +--> share result across waiting callers
```

Enforce timeouts and waiter limits so one stalled fetch never traps every caller thread indefinitely.

### 24.4. When Redis is a primary data store

If Redis holds sessions, quotas, or locks rather than disposable cache, fallbacks must respect **those data semantics**. Never skip or serve stale auth/quota data blindly.

---

## 25. DynamoDB and managed NoSQL: throttling does not mean the service is dead

Managed services throttle requests when provisioned/on-demand capacity is exceeded or a partition gets hot.

### 25.1. Distinguish failure causes

- Per-key or per-table capacity throttling.
- Transient network errors.
- Internal service errors.
- Validation or conditional check failures.
- Account quotas or concurrency caps.
- Regional impairment.
- Global table or read-replica lag across regions.

### 25.2. Appropriate responses

- Rate-limit and cap concurrency per resource.
- Retry with jittered backoff under a budget.
- Serve cached/read-model views if freshness permits.
- Shrink batch sizes or pause low-priority jobs.
- Monitor consumed capacity and hot keys.
- Trip circuit breakers on sustained dependency errors—not across an entire table due to valid conditional check rejections.

### 25.3. Conditional writes remain essential

Condition failures on inventory updates signal **insufficient stock or contention**—a normal business outcome, not proof of NoSQL unavailability.

### 25.4. SDKs already retry

Managed SDKs bundle retry policies; understand their configuration before layering application retries so two uncoordinated layers do not amplify traffic.

---

## 26. Message queue fallbacks: when is `PENDING` safe?

When a downstream dependency is unavailable, an application may persist durable commands to a queue/outbox for deferred execution.

Example:

```text
Booking API
     |
     v
Durable intent: BookingRequested(operationId=R)
     |
     v
202 PENDING
     |
     v
Worker -> Reservation authority (on recovery)
     |
     +--> CONFIRMED
     +--> REJECTED
```

### 26.1. Required safeguards

- Durable persistence of the intent before ACKing.
- Stable operation ID and idempotency.
- Expiry deadlines and re-validation rules.
- Explicit separation between `ACCEPTED_FOR_PROCESSING` and `CONFIRMED`.
- Backpressure when queues grow.
- Status lookup endpoint by operation ID.
- Reconciliation for unknown outcomes.
- DLQ/quarantine and manual remediation workflows.

### 26.2. Queuing does not conjure quorum

If the canonical DB lacks write quorum, storing intent in a separate queue is safe **only if the business accepts asynchronous confirmation** and the queue honors promised durability/failure guarantees. Queuing alone has not allocated the underlying resource.

### 26.3. Queues are dependencies too

Brokers also fail and require breakers, bulkheads, and timeouts. Never let DB-to-broker fallback exhaust all API worker threads.

### 26.4. Cap pending queues

During multi-hour outages, queues can swell uncontrollably. Enforce admission caps, quotas, retention expirations, and transparent status/ETA messaging.

---

## 27. What should clients receive when a breaker is `OPEN`?

No single HTTP code fits every situation.

### 27.1. Distinguish rejections from business outcomes

- `OUT_OF_STOCK`: verified business condition.
- `CONFLICT`: precondition failed on update.
- `DEPENDENCY_UNAVAILABLE`: currently unable to verify or execute.
- `PENDING`: intent durably stored for later processing/lookup.
- `STALE_DATA`: approved fallback read that is not fresh.

### 27.2. Sample degraded JSON response

```json
{
  "data": {
    "vehicleId": "v-123",
    "displayName": "Electric Car A"
  },
  "meta": {
    "source": "cache",
    "freshness": "stale",
    "lastUpdatedAt": "2026-11-14T08:00:00Z",
    "bookingAvailabilityVerified": false
  }
}
```

The timestamp illustrates application metadata, not a claim that a specific SLO was satisfied.

### 27.3. Sample reservation rejection

```json
{
  "error": "RESERVATION_TEMPORARILY_UNAVAILABLE",
  "retryable": true,
  "requestId": "req-1001",
  "message": "Unable to confirm vehicle hold at this time"
}
```

If retrying, the client must reuse **the same idempotency key** so a prior committed write whose response got lost does not turn into a second reservation.

---

## 28. Multi-layer resilience architecture for NoSQL apps

```mermaid
flowchart TD
    A[API Request] --> B[Deadline & admission]
    B --> C{Operation critical?}
    C -->|Read noncritical| D[Read breaker + bulkhead]
    C -->|Write critical| E[Write breaker + protected capacity]
    D --> F{DB read available?}
    F -->|Yes| G[Authoritative/eligible read]
    F -->|No| H{Cache meets freshness & ACL?}
    H -->|Yes| I[Stale response with metadata]
    H -->|No| J[503 / unavailable]
    E --> K{Authority + quorum + invariant?}
    K -->|Yes| L[Conditional write / transaction]
    K -->|No| M{Durable intent allowed?}
    M -->|Yes| N[202 PENDING + operation ID]
    M -->|No| O[Reject / unavailable]
```

This diagram is a **design framework**, not a substitute for exact DB/driver semantics. “DB read available” must include freshness, session consistency, and ACL checks—not merely an open socket.

### 28.1. Why separate read and write paths?

A service can tolerate **slightly stale catalog items** while forbidding **wrong bookings or double charges**. Sharing one fallback across both makes critical paths prone to false confirmations.

### 28.2. When backup caches also fail

Disable recommendations, show placeholders, shrink payloads, or shed non-essential endpoints. Never build infinite fallback chains.

---

## 29. Managing recovery to avoid thundering herds

When the database recovers, 1,000 API instances closing breakers simultaneously and draining retries can immediately knock it back down.

### 29.1. Controlled reopening mechanisms

- Send few probes in `HALF_OPEN`.
- Jitter retry timers and open-to-half-open transitions.
- Ramp concurrency and rates gradually.
- Keep bulkheads active even after `CLOSED`.
- Prioritize fresh critical requests over stale low-priority jobs.
- Throttle background replays and cache warm-ups.
- Watch CPU, I/O, lag, and p99 while ramping.

### 29.2. Beware stale queued requests

An expired request must not resume just because the DB came back up. Queues need **deadline-aware cancellation** so expired work does not waste recovery capacity.

### 29.3. Queued backlog jobs can have side effects

Before replaying order or payment commands, check **expiry, idempotency, and prior outcomes**. Never flush thousands of non-idempotent messages simply because queues unblocked.

---

## 30. Circuit breakers hide failures without proper telemetry

When a breaker opens, fewer requests hit the database, causing **actual DB call error rates** to drop while users receive more fallbacks and rejections.

Dashboards tracking only DB errors can falsely look like “health is recovering.”

### 30.1. Metrics to capture

| Metric | Explanation |
| --- | --- |
| Breaker state per dependency/operation | `CLOSED`, `OPEN`, `HALF_OPEN` |
| Open transitions & duration | Incident severity and duration |
| Failed/slow call rate | Signals driving breaker trips |
| Calls short-circuited | Requests blocked before reaching DB |
| Half-open probe success rate | Recovery readiness |
| Bulkhead active/available permits | Occupied concurrency |
| Bulkhead rejected requests | Load shed at concurrency limit |
| Queue depth & queue wait | Pre-execution queueing delay |
| Timeout/deadline exceeded | Timeouts exhausted waiting |
| Retry attempts & retry budget usage | Retry amplification |
| Fallback success/failure | Degradation effectiveness |
| Fallback staleness & source | Quality of served fallback data |
| Foreground p50/p95/p99 | User-experienced latency protection |
| Quorum/replication lag | Underlying NoSQL health |
| Hot partitions & throttling | Per-key/shard bottlenecks |
| Unknown write outcomes | Ambiguous writes needing reconciliation |
| Pending workflow age | Delay on deferred work |

### 30.2. Separate dependency faults from caller short-circuits

When `OPEN`, a `ShortCircuitedException` is **caller self-protection**, not a new DB failure. Track it separately.

### 30.3. Control label cardinality

Tagging metrics by dependency, operation, region, and tier is useful. Adding `userId` or `orderId` labels per call causes cardinality explosions and leaks sensitive data.

### 30.4. Track correctness metrics too

Zero duplicate confirmed bookings, zero negative inventory, zero stale auth bypasses, and zero double charges are **separate invariant metrics**. A breaker alone never proves write correctness.

---

## 31. Alerting and operational runbooks

### 31.1. Tiered alerting

**Fast-burn alerts:**

- Lost quorum or commit authority.
- Critical endpoint error rates above threshold.
- Critical bulkhead pools exhausted persistently.
- Disk or connection exhaustion.
- Fallback data violating freshness or ACL constraints.

**Trend alerts:**

- Frequent breaker trips.
- Retry budgets depleting.
- Rising pending queues.
- Increasing slow-call rates or replica lag.
- Falling fallback cache hits while backend stays impaired.

### 31.2. Runbook during a database brownout

1. Pinpoint which endpoint, dependency, or region is slow.
2. Check breaker/bulkhead states and foreground p99.
3. Classify root cause: election, quorum, hot key, compaction, network, or quota.
4. Inspect retries and pooled resources.
5. Shed batch/analytics load first where possible.
6. Keep invariant-critical operations fail-closed.
7. Enable read fallbacks **only** on pre-approved endpoints.
8. Monitor pending queues, unknown outcomes, and reconciliation.
9. As the source recovers, ramp traffic gradually via probes and rate controls.
10. Reconcile data, exit degradation mode, and write the postmortem.

Never **force a minority node to primary or slash quorum settings** solely to close a breaker faster.

---

## 32. Fault injection and test design

Resilience features can only be trusted after testing realistic faults—not just unit tests with healthy mocks.

### 32.1. Faults to simulate

| Simulated fault | What to verify |
| --- | --- |
| DB read latency jumps 50 ms -> 3 s | Timeouts, slow-call breaker, isolated bulkheads stay intact |
| Temporary primary/leader loss | Budgeted driver retries, fast breaker trips, write outcome handling |
| Complete quorum loss | Critical writes fail closed; durability not silently lowered |
| Single hot partition throttled | Cluster-wide breaker stays closed; per-key/tier limits engage |
| Replication lag on secondaries | Fallbacks never break read-your-writes or ACLs |
| Redis cache outage | No cache avalanche crushing DB |
| Hung analytics query | Analytics bulkhead does not starve booking pool |
| Broker/outbox backlog | Durable `PENDING` with bounded age |
| DB recovery | Controlled `HALF_OPEN` probes, gradual ramp, no thundering herd |
| HTTP timeout post-write commit | Stable operation ID; reconciliation prevents duplicates |
| Auth source unavailable | Sensitive endpoints fail closed |
| Delayed metrics pipeline | Controllers/alerts degrade safely when telemetry lags |

Execute only in **authorized test environments**, never unscheduled production disruptions.

### 32.2. A concurrency test

Send 500 concurrent requests to a fake dependency sleeping 2 seconds behind a bulkhead of 20:

- Measure peak actual concurrent dependency calls (must not exceed 20).
- Measure rejected/fallback counts.
- Confirm unrelated endpoints keep meeting SLOs.
- Verify all permits release on exceptions and timeouts.
- Confirm no unbounded queue exists.

### 32.3. A breaker test

- Warm the statistical window with enough calls.
- Exceed failure threshold and verify `OPEN`.
- Verify normal traffic is short-circuited while `OPEN`.
- After cooldown, verify only configured probes execute.
- Verify `HALF_OPEN -> CLOSED` on healthy probes and `-> OPEN` on failures.
- Confirm short-circuit metrics **do not inflate dependency error counts**.

### 32.4. A degradation test

Stop the catalog MongoDB instance while keeping cached items within freshness SLO. Verify:

- Catalog returns `stale=true` and `lastUpdated`.
- Booking API **never** confirms reservations from cache.
- Cache misses return explicit errors.
- Auth and tenant boundaries remain enforced.
- Upon DB recovery, reads return safely to the primary path.

---

## 33. Choosing parameters without fabricating benchmarks

Comparison matrix template:

| Strategy | Read p99 | Error rate | Retry QPS | Breaker open rate | Bulkhead rejections | Stale response rate |
| --- | --- | --- | --- | --- | --- | --- |
| No breaker/bulkhead | Measure | Measure | Measure | N/A | N/A | Measure |
| Breaker + timeout | Measure | Measure | Measure | Measure | N/A | Measure |
| Breaker + bulkhead | Measure | Measure | Measure | Measure | Measure | Measure |
| Add cache fallback | Measure | Measure | Measure | Measure | Measure | Measure |
| Adaptive concurrency + load shedding | Measure | Measure | Measure | Measure | Measure | Measure |

For fair comparisons, hold constant:

- Dataset and hot-key distribution.
- Read/write mix.
- API instance counts and pool sizes.
- Fault profile (latency, 5xx, timeouts, partitions).
- Driver timeout/retry configs.
- Cache size and hit ratio.
- Business invariants and SLOs.
- Test duration long enough to observe recovery.

**Never fabricate benchmark numbers.** Settings tuned on uniform low traffic frequently fail under production hot partitions or bursts.

---

## 34. Common misconceptions

### 34.1. “With a circuit breaker, timeouts aren't needed.”

False. Calls admitted while `CLOSED` can still hang indefinitely; timeouts are an independent safeguard.

### 34.2. “An open breaker proves the database is dead.”

No. Caller-side networking might be broken, or only one operation/region is overloaded. Breakers reflect local observations, not global truth.

### 34.3. “Count every HTTP error toward the breaker.”

False. Validation errors, `NOT_FOUND`, uniqueness conflicts, and valid business rejections are not dependency outages.

### 34.4. “One breaker for all databases and features is simpler.”

That lets analytics or search outages shut down checkout. Align boundaries with physical resources and operations.

### 34.5. “Once the breaker closes, send 100% traffic immediately.”

That invites a thundering herd. Use half-open probes, gradual ramping, and rate controls.

### 34.6. “Bulkheads replace timeouts.”

No. Bulkheads cap call counts, yet stuck calls still pin permits forever without timeouts.

### 34.7. “Separate semaphores mean full resource isolation.”

Not if groups still share a congested connection pool or executor underneath.

### 34.8. “Unbounded queues protect against overload.”

No. They drive latency sky-high and trigger OOM crashes.

### 34.9. “More retries always improve availability.”

No. Under saturation, retry storms delay or prevent recovery.

### 34.10. “Timeout guarantees the write failed.”

No. The write may have committed; enforce idempotency and reconcile unknown outcomes.

### 34.11. “Stale cache works as fallback everywhere.”

No. Permissions, payments, and resource allocations require authoritative decisions.

### 34.12. “Secondary read fallback has zero consistency impact.”

No. Lagging secondaries can break read-your-writes and freshness contracts.

### 34.13. “Just lower write concern when quorum drops.”

That breaks durability and commit guarantees promised to the business.

### 34.14. “Tracking backend errors alone is sufficient.”

When `OPEN`, backend errors drop while users see rejections/fallbacks; monitor short-circuits and user impact.

### 34.15. “With Redis cache, cache outages aren't risky.”

Cache outages trigger DB avalanches without bulkheads, single-flight coalescing, and load shedding.

### 34.16. “One breaker per user ID gives maximum isolation.”

That spawns massive object and metric cardinality explosions.

### 34.17. “429 and 503 are interchangeable.”

429 signals rate/quota limits; 503 signals service unavailability. Align retries, backoff, and fallbacks with each contract.

### 34.18. “202 means the request finished.”

No. It means intent was durably accepted for deferred execution, not business confirmation.

### 34.19. “Adding a circuit breaker fixes hot keys.”

No. Hot partitions are a data-model, placement, or load issue; breakers only relieve call pressure while you address the root cause.

### 34.20. “Graceful degradation means returning success even when data is unknown.”

That is returning wrong results. Return `PENDING`, `UNAVAILABLE`, metadata-tagged cache, or an explicit rejection when proof is lacking.

---

## 35. Self-check exercises

### Exercise 1 — Distinguishing mechanisms

NoSQL slows to 5 seconds while 500 requests/s keep timing out. State the distinct role of timeouts, circuit breakers, and bulkheads.

**Hint:** Timeouts cap wait per call, breakers halt calls on sustained failures, and bulkheads cap concurrent resource usage.

### Exercise 2 — Calculating concurrency

An endpoint handles 300 requests/s with 0.1 s average DB latency. Estimate in-flight calls via Little's Law.

**Hint:** Roughly 30 in steady state.

### Exercise 3 — When latency jumps

If latency rises from 0.1 s to 2 s at the same 300/s arrival rate, what is the theoretical in-flight count?

**Hint:** Roughly 600 if traffic were still served cleanly before overload limits engage.

### Exercise 4 — Tripping a breaker

A window holds 40 calls with 24 failures, 50% threshold, and 20 minimum calls. Under the illustrative model, does the breaker trip `OPEN`?

**Hint:** Failure rate = 60%, exceeding threshold.

### Exercise 5 — Business errors

100 seat-booking requests fail with `SEAT_TAKEN`. Should these count as 100 dependency failures?

**Hint:** No—those are valid business outcomes.

### Exercise 6 — Half-open herd

A cluster recovers and 200 app instances each fire 100 probes. What is the risk and solution?

**Hint:** 20,000 calls can knock recovery back down; bound probes, add jitter, and ramp gradually.

### Exercise 7 — Breaker scope

One MongoDB cluster serves catalog and booking; catalog aggregations fail from missing indexes. Should the booking write breaker open automatically?

**Hint:** Not automatically; observe shared resource contention and isolate heavy reads.

### Exercise 8 — Semaphores

A bulkhead has 10 permits. 10 calls hang and 100 more arrive. What happens without timeouts?

**Hint:** Permits never return, starving new calls via rejections/queues; enforce deadlines and cancellation.

### Exercise 9 — Unbounded queues

A 4-thread executor uses an unbounded queue while DB slows to 10 seconds. Why can OOM happen?

**Hint:** Arrivals outpace completions, accumulating tasks in memory.

### Exercise 10 — Shared connection pool

Three bulkheads share one 8-connection MongoDB pool. Analytics holds all 8; what happens to booking?

**Hint:** Logical bulkheads fail to isolate connections; split pools or coordinate capacity/priority.

### Exercise 11 — Retry amplification

Three service layers each retry up to 3 attempts. In the worst case, how many deepest-layer attempts can one logical request emit?

**Hint:** 27 under multiplicative retries.

### Exercise 12 — Insufficient remaining deadline

40 ms remain before deadline while the query normally takes 150 ms. What should happen?

**Hint:** Fail fast or use a valid fallback rather than launching a slow query.

### Exercise 13 — Stale catalog

Catalog allows 2 minutes of staleness and the cache updated 90 seconds ago. Is fallback allowed?

**Hint:** Yes, provided tenant/ACL rules and freshness contracts pass and UI labels staleness.

### Exercise 14 — Stale authorization

A user's `ADMIN` role was just revoked, while cache still holds the old role. Can sensitive actions fail open if the auth DB fails?

**Hint:** No—not when contracts require prompt revocation enforcement.

### Exercise 15 — Booking without quorum

Reservation DB lost quorum while catalog cache shows cars available. Can the API return `CONFIRMED`?

**Hint:** No. Authoritative conditional writes are required; return `PENDING` or `UNAVAILABLE`.

### Exercise 16 — Is `PENDING` durable?

An API returns `202 PENDING` while storing requests only in an in-memory queue. Why is this dangerous?

**Hint:** A crash loses acknowledged requests.

### Exercise 17 — Redis outage

Redis fails, sending all 10,000 QPS directly to MongoDB. Which defenses are needed?

**Hint:** DB bulkheads, load shedding, bounded stale local cache if allowed, single-flight coalescing, and throttled cache warm-up.

### Exercise 18 — Cassandra hot partition

One hot partition causes timeouts. Is tripping a cluster-wide breaker always ideal?

**Hint:** No; isolate by operation/partition, fix data modeling/bucketing, and address the hotspot.

### Exercise 19 — Managed DB throttling

DynamoDB returns throughput throttling and the SDK already retries. The application adds 5 more retries. What is the risk?

**Hint:** Retry amplification and deeper throttling; coordinate retry budgets, backoff, and capacity metrics.

### Exercise 20 — Unknown write outcomes

A write commits, the client times out, and the breaker opens. Upon recovery, how should the app handle the retry?

**Hint:** Look up status or retry idempotently with the same logical ID—never mint a new operation ID.

### Exercise 21 — Misleading metrics

After the breaker opens, DB error rate drops near zero while 60% of users get fallbacks. Why is a “DB healthy” dashboard incomplete?

**Hint:** Monitor short-circuit counts, fallback rates, and user-facing outcomes.

### Exercise 22 — Recovery rate

A breaker moves to `HALF_OPEN` and 3 probes pass. Should 100% traffic resume immediately?

**Hint:** Not necessarily; ramp gradually with rate/concurrency limits while watching p99 and lag.

### Exercise 23 — Breakers and object storage

Product images fail when object storage times out. Should checkout shut down completely?

**Hint:** No, if images are non-essential; fall back to placeholders or cached thumbnails.

### Exercise 24 — Analytics degradation

Analytics DB is down while dashboards hold a prior snapshot with watermark. What should be shown?

**Hint:** Show the latest snapshot with its data watermark—never claim real-time accuracy.

### Exercise 25 — Architecture diagram

Draw the dependency graph of an app with `catalog`, `booking`, `payment`, and `analytics`, labeling breakers, bulkheads, and fallbacks per path.

**Hint:** Separate display paths that tolerate staleness from writes requiring authority/uniqueness.

### Exercise 26 — Chaos test design

Inject 3-second fake DB latency at 200 req/s behind a 20-permit bulkhead and 250 ms timeout. List the metrics verifying unaffected endpoints remain healthy.

**Hint:** Active permits, rejections, per-endpoint p95/p99, retry counts, pool wait times, and memory.

### Exercise 27 — Balancing sensitivity and load

If a breaker trips too eagerly at low traffic, healthy dependencies get blocked. What should be tuned?

**Hint:** Minimum call count, window/thresholds, slow-call criteria, and half-open policy.

### Exercise 28 — Deployment protection plan

Outline how to protect checkout during a multi-second MongoDB primary election while catalog stays available.

**Hint:** Deadlines + bounded retries, write breaker/bulkhead, idempotency, unknown-outcome reconciliation, catalog cache fallback, and zero silent write-concern downgrades.

---

## 36. Operation-driven resilience design workflow

### Phase A — Map call paths

1. Map dependencies by endpoint, cluster, region, and resource pool.
2. Identify dependencies with correlated failure modes.
3. Define latency and deadline SLOs per operation.
4. Specify read/write consistency, RPO, and business invariants.
5. Classify operations: stale-tolerant, queueable, or strictly fail-closed.

### Phase B — Place defense layers

6. Set timeouts per connection, pool, query, and end-to-end deadline.
7. Define retryable errors, idempotency, and unknown-outcome resolution.
8. Configure retry budgets with backoff and jitter.
9. Scope circuit breakers cleanly by dependency and operation.
10. Specify `CLOSED`/`OPEN`/`HALF_OPEN` rules, minimum samples, slow-call thresholds, and probes.
11. Allocate concurrency/thread/connection/queue bulkheads per resource.
12. Enforce admission, rate limits, and load shedding ahead of pools.
13. Configure cache/projection fallbacks with freshness/ACL checks and response metadata.

### Phase C — Guarantee business correctness

14. Preserve uniqueness, conditions, and transactions on canonical write paths.
15. Never silently downgrade quorum or durability under stress.
16. Never decide allocations or sensitive authorization from stale reads.
17. For `PENDING`, persist intent durably with an operation ID.
18. Reconcile timed-out/unknown writes; never retry under a new logical ID.
19. Ensure cache keys and fallbacks never cross tenant or security boundaries.

### Phase D — Measure and operate

20. Track breaker states, short-circuits, bulkhead rejections, and timeouts.
21. Measure user-facing p50/p95/p99, error rates, and SLOs.
22. Monitor NoSQL quorum, replica lag, hot partitions, and throttling.
23. Test latency spikes, failovers, cache outages, and recovery herds.
24. Calibrate limits using representative workloads and real headroom.
25. Write runbooks for prolonged `OPEN` states and gradual recovery.
26. Re-verify configs whenever adding services, regions, or tenant tiers.

### Quick decision table

| Situation | Primary mechanism | Critical reminder |
| --- | --- | --- |
| Sustained DB timeouts | Timeouts + circuit breaker | Breakers do not cancel already in-flight calls |
| One dependency starving threads | Bulkheads + bounded queues | Isolate underlying connection pools/capacity too |
| Retry storm | Retry budget + backoff/jitter + load shedding | Preserve write idempotency |
| Replica lag | Read policies / freshness gates | Protect read-your-writes, monotonicity, ACLs |
| Insufficient quorum | Fail-closed or durable `PENDING` | Never fake confirmation on unverified writes |
| Redis cache outage | Source bulkhead + single-flight + valid fallback | Prevent cache avalanche |
| Search/analytics outage | Stale view or hide noncritical UI | Surface data watermarks/freshness |
| Provider throttling | Rate limits/backoff + capacity planning | Classify accurately; account for SDK retries |
| Backend just recovered | Half-open probes + gradual ramp | Prevent thundering herds |
| Hot tenant | Tier fairness / bulkheads | Avoid breaker cardinality explosions |
| Payment timeout | `UNKNOWN` + idempotency/reconciliation | Never retry with a fresh payment ID |
| Revocation check unreachable | Fail-closed | Never grant sensitive access from stale cache |

**Conclusion:** In distributed NoSQL systems, network glitches, leader elections, replication lag, hot partitions, and overload cause **slow calls as often as hard failures**. Circuit breakers **halt likely-futile calls**, bulkheads prevent **one failing dependency from exhausting resources for everything else**, and graceful degradation defines **what remains safe to serve**. Reliable design integrates all three with **deadlines, timeouts, retry budgets, idempotency, admission control, telemetry, and fault testing**. Above all, never confuse “returning HTTP 200” with “preserving business correctness”: when quorum or authoritative state is unavailable, **reject explicitly or persist a valid pending intent** rather than silently lowering consistency guarantees or confirming an unproven outcome.
