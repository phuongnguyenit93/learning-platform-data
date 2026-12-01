# Limiting Concurrency and Applying Backpressure

When many requests access a database simultaneously, increasing the number of concurrent transactions does not always make the system faster. Every transaction may require a connection, CPU, memory, I/O, and locks. When those resources near saturation, adding more requests usually lengthens queues, increases lock waits, causes more timeouts, and degrades p95/p99 latency.

A **concurrency limit** controls how many units of work are allowed to run at the same time. **Backpressure** propagates overload signals upstream to the work producer so the source slows down, waits, batches, or rejects excess load. Combining both mechanisms with bounded queues, deadlines, and explicit rejection policies protects the database during traffic spikes.

## 1. Why Too Many Concurrent Transactions Slow a System Down

Suppose a service handles many order-update requests. Each request opens a transaction, borrows a connection, reads data, updates several rows, and commits. As request volume grows, active transactions increase.

Initially, added concurrency may raise throughput because CPU, connections, and I/O have headroom. Once a resource nears saturation, wait times climb rapidly:

```text
Traffic increases
    │
    ▼
Many requests accepted concurrently
    │
    ▼
Many concurrent transactions / connections
    │
    ├── CPU and I/O contention
    ├── Lock contention rises
    ├── Connection pool runs out of idle connections
    └── Queues and wait times grow
             │
             ▼
       More timeouts / retries / errors
             │
             ▼
       Effective load increases even further
```

For instance, 100 concurrent requests modifying rows behind a hot lock will not run 10 times faster than 10 requests. Many transactions must wait on the same lock while still holding connections, memory, and sometimes other locks. Those waiting transactions can exhaust the connection pool and block unrelated queries from even acquiring a connection.

Excessive concurrency can cause:

- **Lock contention:** multiple transactions competing for the same rows, index keys, or lock resources.
- **Connection pool exhaustion:** all connections are busy; new requests wait on the pool or time out.
- **CPU saturation:** context switching and concurrent scheduling increase while throughput fails to rise proportionally.
- **I/O saturation:** many queries reading/writing storage concurrently drive up I/O latency.
- **Memory pressure:** concurrent sorts, hash joins, cursors, and transactions holding resources.
- **Queueing delay:** requests wait a long time before executing, even when actual SQL execution is brief.
- **Retry amplification:** timed-out requests get retried, sending extra work to an already overloaded database.

The goal of concurrency limiting is keeping active work within what resources can serve reliably, while responding early when no more capacity is available.

## 2. Distinguishing Concurrency Limit, Rate Limit, and Backpressure

These three concepts are related yet solve different problems.

| Mechanism | What Does It Control? | Example |
|---|---|---|
| Concurrency limit | Number of tasks running simultaneously | At most 20 order-processing transactions active concurrently |
| Rate limit | Requests accepted per unit of time | At most 100 requests per second per tenant |
| Backpressure | Signal for producers to slow down or send more only as downstream has capacity | Consumer asks publisher for only 10 more items after finishing a batch |
| Bounded queue | Number of tasks allowed to wait | At most 200 requests queued ahead of a worker pool |
| Load shedding | Dropping or rejecting work under overload | Returning `429` or `503` instead of queuing infinitely |

A rate limit does not by itself bound concurrent in-flight requests. For instance, allowing 10 requests/second when each request takes 30 seconds can accumulate roughly 300 concurrent requests without a concurrency limit.

Conversely, a concurrency limit does not bound rate over time. If each request finishes in 1 ms, 10 workers can process huge volumes per second.

Backpressure works alongside both: downstream communicates current capacity, producers adjust emission rate, and admission control still bounds active work and queue depth.

## 3. Using Little's Law to Understand Active Work

Little's Law relates the average number of items in a system, throughput, and residence time:

\[
L = \lambda W
\]

Where:

- `L`: average number of tasks in the system, including both in-processing and waiting tasks within the measured boundary.
- `λ`: average throughput, completed tasks per unit of time.
- `W`: average time a task spends in the system.

For example, if a service completes an average of 80 database operations per second and each takes 50 ms on average:

\[
L = 80 \times 0.05 = 4
\]

On average, about 4 database operations are inside the measured boundary. This helps estimate concurrency needed for current throughput, yet **is not a formula for automatically picking a maximum limit**. You must measure under real load, factoring in latency distribution, resource usage, lock contention, and variance.

### Why You Should Not Increase Concurrency Infinitely

When the system has spare resources, adding workers can boost throughput. Once saturation is reached, more workers mainly add queuing and contention. Conceptually:

```text
Throughput
   ^
   |                  _________ near saturation
   |              ___/
   |           __/
   |        __/
   |     __/
   |____/____________________________> Concurrency
       growth zone       high-load zone
```

Actual curves depend on the workload. With hot-lock queries, throughput can saturate very early. With independent read workloads, the system can sustain higher concurrency.

Find the "knee" of the curve via load testing: the point where raising concurrency yields negligible throughput gain while p95/p99, queue waits, or lock waits climb sharply. Set operating limits with safety headroom below that knee rather than running right at the peak.

## 4. Placing Concurrency Limits at the Right Work Boundary

An HTTP request may span multiple phases: authentication, external service calls, CPU processing, cache lookups, and database access. You do not necessarily want one uniform limit covering the entire request.

Example:

```text
HTTP request
   │
   ├── authentication / input validation
   ├── external service calls
   │
   └── database section
          │
          ├── acquire connection
          ├── short transaction
          └── commit / return connection
```

If the goal is protecting the connection pool and database, limit the section that actually uses the database. A request waiting on an external service should not hold a connection or open transaction unnecessarily.

Boundaries commonly limited separately:

- Active transactions on the primary database.
- Concurrent queries against a read replica.
- Concurrent writes targeting a hot table or resource group.
- Concurrent work per tenant or customer.
- In-flight calls to payment or external services.
- CPU-bound tasks inside a worker pool.

An overly broad limit allows one workload to starve another. For example, a large batch import can consume every worker and connection, leaving zero capacity for interactive user requests. Use bulkheads to isolate pools or concurrency budgets by workload type.

## 5. Bounded Queues: Never Queue Unboundedly

When all workers are busy, systems typically place new tasks in a queue. Queues absorb brief bursts, but if unbounded, they grow indefinitely whenever arrival rate exceeds processing rate.

An unbounded queue can cause:

- Continuously rising memory consumption.
- Requests waiting past their own deadlines.
- Clients timing out before a worker even starts processing.
- Retries adding fresh requests while old ones remain queued.
- A massive backlog flooding the database when workers recover.

Queues should bound both **item count** and, where needed, **maximum wait time**.

```text
Producer
   │
   ▼
Admission control
   │
   ├── capacity available ──▶ Worker pool ──▶ Database
   │
   ├── workers busy, queue has room ──▶ Bounded queue
   │
   └── queue full / deadline expired ──▶ Reject or shed load
```

Queues only absorb temporary bursts. If long-term average arrival rate exceeds processing rate, any queue will eventually fill regardless of size. At that point, reduce input rate, scale capacity safely, or reject work.

## 6. Choosing a Policy When the Queue Is Full

No single policy suits every workload. Choose according to business semantics.

| Policy | Behavior | When Appropriate | Risks / Caveats |
|---|---|---|---|
| Reject immediately | Fails fast when no slot remains | Interactive APIs needing fast feedback | Client must know how to retry or inform user |
| Bounded wait | Waits up to a capped duration | Brief bursts that dissipate quickly | Long waits eat deadlines and tie up resources |
| Drop newest | Drops newly arriving work | Telemetry or transient data that may be lost | Never use for financial/mandatory writes |
| Drop oldest | Drops oldest items to favor newest state | Certain latest-state streams | May discard work that already waited long |
| Coalesce | Merges multiple equivalent requests into one | Cache refreshes, latest-state updates | Must verify merging preserves business rules |
| Persist to durable queue | Writes work to a persistent queue | Background tasks tolerable for later execution | Must bound backlog, retries, and retention |
| Load shed by priority | Rejects low-priority tasks first | Multiple service tiers | Must prevent starvation of low-priority tiers |

For database writes with business significance, never silently drop them. Return an explicit error or persist to a durable queue per contract. If clients retry, use idempotency keys so one intent never produces duplicate effects.

## 7. What Is Backpressure?

Backpressure is a mechanism allowing downstream consumers to signal they can only accept a certain volume of work, prompting producers to slow down or wait for permission before sending more.

In a pipeline:

```text
Event source ──▶ Transform ──▶ Database write
     ▲                              │
     └──────── demand / capacity ───┘
```

If a database reliably handles only 50 concurrent operations, the write stage caps in-flight operations and asks the producer for more only as capacity frees up. Pressure therefore does not build an unbounded intermediate backlog.

Backpressure differs from merely enlarging queue sizes. Large queues temporarily hide overload; backpressure adjusts source emission rate to match destination capacity.

### End-to-End Backpressure

To be effective, the signal must propagate across all layers:

1. Database/consumer has finite capacity.
2. Worker or reactive subscriber requests only an appropriate amount of work.
3. Intermediate queues are bounded and signal when full.
4. Producer slows down, pauses, or refuses to generate new work.
5. API/gateway returns an overload status if the source cannot wait.

If an intermediate layer accepts all requests into an unbounded queue, backpressure breaks at that layer. Inspect the full path, not just the final consumer configuration.

## 8. Backpressure in Reactive Streams

Reactive Streams defines a demand protocol: a subscriber tells a publisher the maximum items it may emit via `request(n)`. The publisher must not emit arbitrarily more items than current demand.

Conceptual example:

```text
Subscriber: request(10)
Publisher: emits at most 10 items
Subscriber: finishes 6 items, request(6)
Publisher: may emit up to 6 more items
```

With Reactor, a pipeline can bound concurrent async operations:

```java
Flux.fromIterable(orderIds)
    .flatMap(
        orderId -> updateOrderInDatabase(orderId),
        8,   // max concurrency for inner publishers
        1    // illustrative prefetch; pick based on source traits
    );
```

The concurrency parameter caps simultaneously subscribed inner publishers. `prefetch` influences how many items certain operators request/buffer. Check operator semantics and library versions; setting concurrency to 8 does not mean the entire system has only 8 requests or 8 connections.

### Backpressure Does Not Automatically Make JDBC Non-Blocking

A reactive pipeline does not turn a blocking JDBC API into non-blocking I/O merely by wrapping it in `Flux` or `Mono`. Calling JDBC on an event-loop thread lets a slow query stall the event loop.

With JDBC, offload blocking work to an appropriate scheduler/worker pool and cap concurrency so you do not spawn excessive threads waiting on connections. With R2DBC, database calls expose reactive APIs, yet connection pools and databases still have finite capacity; you still need concurrency limits, bounded queues, and timeouts.

## 9. Limiting Concurrency with a Semaphore in Java

A `Semaphore` can cap how many threads enter a critical section simultaneously. The example below caps database operations at 12 concurrent tasks:

```java
public final class DatabaseAdmission {
    private final Semaphore permits = new Semaphore(12);

    public PaymentResult process(PaymentCommand command)
            throws InterruptedException {
        boolean acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new DatabaseBusyException("Database capacity is busy");
        }

        try {
            return paymentRepository.processInTransaction(command);
        } finally {
            permits.release();
        }
    }
}
```

Key points:

- Use `tryAcquire` with a finite timeout so requests never wait forever.
- Always call `release()` in `finally`, even when SQL throws an exception.
- Hold permits only across the work being bounded.
- Never hold permits while waiting on users or unrelated external services.
- Handle `InterruptedException` properly; if caught without rethrowing, restore the interrupt flag via `Thread.currentThread().interrupt()`.

In the example, if `processInTransaction` opens and closes its own transaction, the permit covers that exact service call. If the transaction opens at an outer layer, ensure the permit stays held until the transaction truly ends rather than releasing when the inner method returns while the transaction remains open.

A semaphore inside one JVM limits only that process. Running 5 instances with 12 permits each allows up to 60 total. If a cluster-wide limit is required, use distributed admission control or divide the concurrency budget per instance.

## 10. ThreadPoolExecutor with a Bounded Queue

Java's `ThreadPoolExecutor` lets you configure worker counts and a bounded queue:

```java
int workers = 12;
int queueCapacity = 100;

ThreadPoolExecutor databaseExecutor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);
```

When all 12 workers are busy and the queue holds 100 tasks, `AbortPolicy` throws `RejectedExecutionException`. The caller must catch this and translate it into appropriate overload behavior, such as returning `503 Service Unavailable`, enqueueing to durable storage, or rejecting per business policy.

### Rejection Policies

- `AbortPolicy`: rejects via exception; fits callers needing explicit response control.
- `CallerRunsPolicy`: executes the task on the thread calling `execute`, creating natural throttling in some applications.
- `DiscardPolicy`: drops new tasks silently; dangerous for business operations requiring guarantees.
- `DiscardOldestPolicy`: drops the oldest queued task and retries submission; use only when dropping stale work is acceptable.

`CallerRunsPolicy` is unsuitable when the caller is an event-loop thread, latency-sensitive request thread, or thread holding other locks. Running blocking database calls directly on the caller can stall the entire calling tier. Pick a rejection policy based on work semantics and submitter thread type.

Avoid default unbounded queues for bursty workloads. A bounded queue turns overload into an actionable signal instead of silent accumulation.

## 11. Aligning Concurrency Limits with the Connection Pool

A connection pool caps physical connections an application may use simultaneously. For example, a pool with `maximumPoolSize = 20` grants up to 20 connections at once per pool instance. That does not mean the database sees only 20 sessions total, because multiple application instances, jobs, admin tools, and other services may connect.

If each instance has a pool of 20 and you deploy 6 instances, the application can open up to 120 connections. Sum connections across all pools and reserve budget for admin tasks, replication, migrations, and other services.

### Do Not Equate Worker Count with Connection Count

A worker can perform non-database work before borrowing a connection. Total workers can therefore exceed pool size if workers do not hold connections while waiting elsewhere. Still, concurrent database operations usually need to be bounded near connection pool and database capacity.

Key guidelines:

- Do not open transactions early and wait on queues or external APIs while holding connections.
- Acquire connections close to SQL execution and return them immediately after commit/rollback.
- Measure `active`, `idle`, `pending` connections and pool wait time.
- If `pending` rises persistently, do not blindly raise pool size; check whether the database has headroom or is saturated on locks/CPU/I/O.
- Sum pool sizes across all instances, not just one process.
- Reserve separate capacity for health checks, administration, or critical operations if required by architecture.

### Pool Configuration Example

```properties
maximumPoolSize=20
connectionTimeout=500
```

This illustrates HikariCP syntax, not universal defaults. `connectionTimeout` caps wait time for borrowing a connection; once expired, the request errors. Size pools and timeouts using load tests, instance counts, database session limits, and transaction traits.

Raising the pool helps when the pool is too small while the database still has plenty of headroom. Once the database is saturated, raising the pool forces more queries to fight over CPU, I/O, and locks—stalling throughput and worsening latency.

## 12. Isolating Workloads with Bulkheads

A bulkhead partitions capacity so one workload cannot consume all resources needed by another.

Example:

```text
                    Total application capacity
                               │
              ┌────────────────┼────────────────┐
              │                │                │
          Read API         Write API       Batch import
         10 permits        8 permits         2 permits
              │                │                │
          Read pool        Write pool       Batch pool
```

This is a logical split; pools may share a database or connection pool depending on architecture. Even over a shared physical pool, separate semaphores protect budgets per workload—just ensure total permits do not exceed true capacity.

Bulkheads are valuable when:

- Batch jobs can generate big bursts.
- One tenant produces unusually heavy load.
- One endpoint runs slow queries that must not starve other endpoints.
- An external service times out frequently and in-flight calls must be capped.

You can combine a system-wide cap with per-tenant caps. Per-tenant limits stop one tenant from monopolizing capacity; the global limit protects the database from aggregate load across all tenants.

## 13. Deadlines, Timeouts, and Cancellation

Backpressure is not just waiting. A request only delivers value if it finishes before the caller's deadline expires.

Suppose an API's total deadline is 2 seconds:

```text
Total deadline: 2,000 ms
  ├── admission wait: max 100 ms
  ├── connection wait: max 300 ms
  ├── transaction execution: remaining budget
  └── serialize / send response
```

If a request has already waited 1.8 seconds before reaching a worker, do not start a transaction that might take another 5 seconds hoping the client is still listening. Propagate deadlines/cancellations down the stack and fail fast if meaningful completion is impossible.

Timeouts to distinguish:

- Admission timeout: waiting too long for a permit/concurrency slot.
- Queue timeout: task sitting in a queue past allowed time.
- Connection timeout: waiting too long for a pool connection.
- Lock timeout: waiting too long for a lock.
- Statement/query timeout: SQL running longer than allowed.
- Request deadline: total end-to-end budget agreed between client and server.

A timeout in one layer does not automatically cancel work in another. When a client cancels a request, cancel unstarted tasks, cancel running queries if the driver/DBMS supports it, and roll back transactions as needed. Confirm the transaction truly terminated before releasing resources.

## 14. Load Shedding and Circuit Breakers

When capacity is exhausted, **load shedding** rejects excess work to keep essential services operational. For example, an API may return `503 Service Unavailable` with `Retry-After` when queues are full or admission times out.

A circuit breaker addresses a related but distinct problem: when a dependency fails repeatedly or breaches latency thresholds, the breaker temporarily stops sending requests to avoid hammering a failing dependency. After a cooldown, it allows a few probe requests to verify recovery.

| Mechanism | Role |
|---|---|
| Concurrency limit | Bounds concurrently active tasks |
| Backpressure | Adjusts producer rate to match consumer demand/capacity |
| Bounded queue | Caps waiting tasks |
| Load shedding | Rejects work when capacity is unavailable |
| Circuit breaker | Temporarily halts calls to a failing dependency |
| Rate limit | Caps request rate over time or per client |

These mechanisms complement one another. A circuit breaker does not replace a concurrency limit; a rate limit does not stop a handful of ultra-slow requests from exhausting all connections; a bounded queue does not throttle producers without an upstream signal.

## 15. Retries Can Worsen Overload

When a database slows down, clients often time out and retry. If all clients retry immediately, the database receives original requests plus retries—increasing load right when the system is weakest.

Example of a request attempted up to 3 times:

```text
Original request ── timeout
     │
     ├── Retry 1 ── timeout
     │      │
     │      └── Retry 2 ── timeout
     │
     └── many other clients also retrying simultaneously
```

To prevent retry amplification:

- Retry only transient, recoverable errors; never retry validation or deterministic business errors.
- Use exponential backoff with jitter to spread attempts.
- Enforce retry count caps and an overall retry budget.
- Keep the same idempotency key for the same business intent.
- Never retry once the deadline has expired.
- Honor `Retry-After` if returned by the API.
- Avoid retrying across multiple layers simultaneously, as attempts multiply.

Backpressure and load shedding must be paired with controlled retry policies. If an API rejects due to overload and clients immediately hammer it hundreds of times, protection fails.

## 16. Fairness and Priority Policies

A global concurrency limit can be monopolized by one tenant or one job class. Fairness ensures equitable capacity distribution.

Options include:

- Per-tenant or per-API-key maximum caps.
- Separate queues per tenant/work group.
- Weighted fair queueing to allocate capacity by weight.
- Prioritizing interactive requests over deferrable batch jobs.
- Capping queued requests per client.
- Round-robin scheduling so a tenant with a huge backlog cannot starve workers.

Prioritization must be designed carefully. If low-priority tasks never get to run, starvation occurs. Use aging (raising priority over wait time), cap the share reserved for high-priority classes, or guarantee minimum capacity for batch work.

## 17. Adaptive Concurrency Limits

Static limits are easy to operate but not always optimal. Database service capacity shifts over time due to caches, dataset growth, query plans, background maintenance, or competing workloads.

Adaptive concurrency control adjusts limits using signals such as:

- p50/p95/p99 latency of database operations.
- Connection pool acquisition wait times.
- Lock waits and blocked transaction counts.
- CPU, I/O latency, and queue depth.
- Timeouts, deadlocks, and serialization failures.
- Completed throughput.

A simple controller can nudge concurrency up slowly while latency is stable and cut it faster when latency or queue waits cross thresholds. Some algorithms use AIMD (Additive Increase, Multiplicative Decrease): increment gradually when healthy, cut proportionally when congestion appears.

Never adjust on a single sample or on CPU alone. With a hot lock, CPU may stay low while latency spikes. Combine multiple signals, enforce min/max bounds, add hysteresis to avoid oscillation, and observe over sufficiently long windows.

Adaptive limits do not replace bounded queues, deadlines, or load shedding. If adaptation reacts slowly, the system still needs immediate safeguards.

## 18. Measuring to Choose Limits

Do not pick concurrency limits solely from CPU core counts or default pool settings. Measure your real workload across multiple concurrency levels.

Metrics to collect:

| Group | Metric | Meaning |
|---|---|---|
| Throughput | Requests/transactions completed per second | How much work the system completes |
| Latency | p50, p95, p99, and max | How long users wait and whether the tail degrades |
| Admission | Active permits, rejected count, wait-to-acquire | How often limits are hit |
| Queue | Queue depth, oldest item age, enqueue wait | Whether backlog is growing continuously |
| Connection pool | Active, idle, pending, acquisition latency | Whether the pool is exhausted |
| Database | CPU, I/O, buffer reads, log flush, session count | Which resource the database is saturating |
| Locking | Lock wait time, blocker count, deadlock count | Whether transactions contend on data |
| Reliability | Timeouts, cancellations, retries, rejections, error rate | How overload impacts stability |

### Limit Selection Process

1. Measure baseline under normal load and record latency/throughput.
2. Step up concurrency in a production-like test environment.
3. At each step, measure throughput, p95/p99, queue waits, connection pending, CPU/I/O, and lock waits.
4. Locate where throughput flattens while latency and wait times climb sharply.
5. Choose a limit below saturation with headroom for variance and competing workloads.
6. Size queue capacity around tolerable bursts and deadlines—not around a wish to "never reject."
7. Re-test whenever instance counts, pool sizes, schemas, query plans, or workloads change.

A number that works in staging may fail in production if other services share the production database. Account for total system concurrency and total connections.

## 19. Example: Designing an Order Write Flow

Suppose an API accepts order creation requests. The database has a finite connection pool; some requests call a shipping-rate service.

Poor design:

```text
Receive request
  → open transaction
  → acquire connection
  → lock inventory row
  → call shipping API
  → wait 2 seconds
  → update order
  → commit
```

The transaction pins a connection and locks while waiting on the network. Under load, lock waits and pool waits surge.

Better-controlled design:

```text
Receive request
  │
  ├── check rate/concurrency admission
  ├── compute non-transactional data
  ├── call external service before opening transaction if safe
  │
  └── enter database-limited section
         ├── acquire connection
         ├── short transaction
         ├── update inventory and order
         ├── write outbox event
         └── commit, return connection
                  │
                  ▼
             worker processes event post-commit
```

Pre-calculating shipping rates before the transaction is only valid if it does not depend on data that must be locked or can be re-validated at commit. Re-check mutable business conditions inside the transaction. External side effects should use idempotency keys and an outbox when retry safety is needed.

Admission control caps transactions entering the database tier. A bounded queue absorbs brief bursts. When the queue fills or deadlines near expiration, the API fails fast so clients can retry per policy.

## 20. Testing Concurrency Limits and Backpressure

Tests must prove limits are actually enforced and overload does not admit unbounded work.

### Testing Maximum Concurrency

Use a simulated task with a latch to hold workers inside the critical section. Submit more tasks than the limit and verify concurrent execution inside the critical section never exceeds the configured cap.

```java
@Test
void neverExceedsConfiguredConcurrency() throws Exception {
    int limit = 4;
    Semaphore semaphore = new Semaphore(limit);
    AtomicInteger active = new AtomicInteger();
    AtomicInteger maxObserved = new AtomicInteger();
    CountDownLatch entered = new CountDownLatch(8);
    CountDownLatch release = new CountDownLatch(1);

    // Submit multiple workers; each acquires a permit,
    // increments active, updates maxObserved, and waits on release.
    // Afterward assert maxObserved <= limit.
}
```

This snippet is an illustrative skeleton; a complete test must release latches in `finally`, use a dedicated executor, and enforce finite timeouts to avoid hanging on failed assertions.

### Testing Full Queues

- Hold all workers using a latch.
- Submit enough tasks to fill the bounded queue.
- Submit one additional task.
- Verify the extra task is rejected per policy.
- Verify queue size never exceeds capacity and memory does not grow with rejected submissions.

### Testing Backpressure

- Create a publisher faster than the consumer.
- Bound demand or concurrency at the consumer.
- Verify emitted/buffered items never exceed design limits.
- Confirm the producer slows down or full queues trigger explicit rejection signals.

### Testing Recovery

- Slow down the database or temporarily block connections.
- Verify queues stay bounded and excess requests follow rejection policy.
- Restore the database and confirm backlog drains without creating an unbounded burst.
- Verify retries use backoff and create no duplicate business effects.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Enlarging connection pool when pool pending rises | Can push the database deeper into saturation | Inspect CPU, I/O, lock waits, and fleet-wide pool totals |
| Using unbounded queues to avoid dropping requests | Memory and queue latency grow unboundedly | Bounded queues, deadlines, and load shedding |
| Using rate limits alone | Slow requests can still build high concurrency | Combine concurrency limits and queue caps |
| Capping concurrency without capping the queue | Waiting requests can still grow indefinitely | Bound both active work and queued work |
| Holding connections while calling external APIs | Ties up pools and locks | Shrink transactions and return connections early |
| Using CallerRuns on an event loop | Blocks the event loop on database calls | Use explicit rejection or an appropriate worker pool |
| Dropping writes arbitrarily | Loses business data | Reject explicitly or use a durable queue; never drop silently |
| Retrying immediately on overload | Retry amplification | Backoff, jitter, retry budgets, and idempotency |
| Limiting only per single instance | Cluster total concurrency can exceed capacity | Sum fleet budgets or use distributed admission control |
| Choosing limits from CPU count without testing | Ignores locks, I/O, and connection pools | Load test to locate saturation |
| Increasing queue size to lower rejections | Only lengthens wait time without adding capacity | Size queues to bursts and deadlines |

## 22. Self-Check

**Scenario 1:** An API allows 10 requests per second. Each request takes 5 seconds on average. Why can there still be around 50 requests running or waiting?

**Answer:** Rate limiting bounds arrival rate, not concurrent requests. By Little's Law, `L = λ × W = 10 × 5 = 50`. Concurrency limits and queue caps are needed if 50 requests exceed capacity.

**Scenario 2:** A worker pool has 8 threads and an unbounded queue. The database slows down for 10 minutes. What can happen?

**Answer:** Only 8 workers execute at once, yet queued requests can grow continuously, inflating memory and queue latency. When workers catch up, the large backlog can trigger a surge. Bounded queues and rejection/backpressure policies are required.

**Scenario 3:** A connection pool has 20 connections. Should the concurrency limit for the entire HTTP request be set to 20?

**Answer:** Not necessarily. HTTP requests perform non-database work. Bound the database-access segment separately while accounting for other instances, background jobs, and connections reserved for essential tasks.

**Scenario 4:** The database already shows high lock waits and rising p99. Will adding more workers reliably increase throughput?

**Answer:** No. Extra workers may only create more waiters and pin connections. Find blockers/hot locks, shorten transactions, and cap concurrency below saturation.

**Scenario 5:** The queue is full. Should `DiscardPolicy` be used for a payment-deduction task?

**Answer:** No. Critical business operations must never be silently discarded. Reject explicitly before accepting or persist to a durable queue per contract, paired with idempotency for retries.

**Scenario 6:** Reactive `flatMap` sets concurrency to 8. Does that mean the whole system uses at most 8 database connections?

**Answer:** No. It caps inner publishers for that specific operator in that pipeline. Other pipelines, instances, or services still generate work. Connection pools and overall admission control must be configured separately.

**Scenario 7:** A client times out and immediately retries alongside thousands of other clients. What is the risk and how do you mitigate it?

**Answer:** Retry amplification can pile extra load onto an overloaded database. Use exponential backoff, jitter, retry budgets, deadlines, idempotency keys, and `Retry-After` appropriately.

When designing database concurrency, measure saturation points instead of guessing worker counts; limit database-facing work specifically; enforce bounded queues; propagate backpressure or fail fast when capacity runs out; keep transactions and connection holds short; and govern retries. The goal is sustaining stable throughput and predictable latency even when incoming traffic temporarily exceeds processing capacity.
