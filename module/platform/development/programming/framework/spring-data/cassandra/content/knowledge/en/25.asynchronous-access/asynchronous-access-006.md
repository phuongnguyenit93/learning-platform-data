# Limiting In-Flight Requests

## Learning Objectives

When switching from synchronous to asynchronous Cassandra access, Java calls immediately return a `CompletionStage`, `CompletableFuture`, `Mono`, or `Flux`. That prevents application threads from sitting idle waiting on responses, yet **it does not mean Cassandra can handle unlimited concurrent queries**. If an API lets tens of thousands of CQL statements fire at once, driver queues, connections, and Cassandra nodes can still overload—and the system can even become slower than with explicit bounds.

In the **Asynchronous Access** chapter of the `SPRING_DATA_CASSANDRA` module, this lesson focuses on the question: **how do we bound the number of in-flight Cassandra requests without blocking threads wastefully or losing control under timeouts, retries, or pagination?**

Spring Data Cassandra provides multiple access paths including entity mapping, repositories, `CassandraTemplate`, reactive APIs, and CQL queries via the Java Driver. Whichever API you choose, concurrency limiting must go hand in hand with query-driven table design, partition keys, consistency, paging, and performance measurement in a distributed data system.

After this lesson, you will be able to:

- Distinguish **concurrency**, **throughput**, **in-flight**, **queue depth**, **latency**, and **backpressure**.
- Estimate baseline concurrency needs from throughput and response time without confusing it with thread count.
- Write an asynchronous gateway using `Semaphore.tryAcquire()` and `CompletionStage` to cap queries awaiting results.
- Understand why limits at the HTTP controller, service, driver, and Cassandra node layers have different scopes.
- Evaluate Java Driver **request throttling**, bounded queues, and **fail-fast** policies.
- Use `Flux.flatMap(mapper, concurrency)` in Reactor to cap active inner publisher subscriptions.
- Distinguish a **logical operation**, a **single CQL page**, and a **next-page fetch** in `AsyncResultSet`.
- Handle timeouts, cancellation, retries, hot partitions, multiple instances, and **non-idempotent** writes.
- Design dashboards, load tests, and unit/integration tests proving limits truly hold.

## 1. Asynchronous Does Not Mean Infinite Capacity

Imagine an application receiving 2,000 simultaneous HTTP requests. Each request reads a user's event history from Cassandra:

```text
2,000 HTTP requests
       |
       v
2,000 service calls
       |
       v
2,000 session.executeAsync(...)
       |
       v
Java Driver / connection pools / Cassandra nodes
```

If all 2,000 calls fire immediately, they may not consume 2,000 waiting threads. Yet underlying resources must still be managed:

- The driver creates and tracks incomplete requests.
- Connections have limits on concurrent requests and bandwidth.
- Cassandra nodes consume CPU, memory, I/O, network, and internal queues.
- Slow queries hold slots longer, backing up incoming requests.
- Retries can generate **more** requests when the system is already overloaded.
- Result mapping can bloat memory if too many responses are held simultaneously.

**Async solves thread waiting models, not Cassandra's maximum serving capacity.**

### Comparing Three Coordination Approaches

| Implementation Approach | Behavior Under Load | Risk |
| --- | --- | --- |
| Synchronous, thread-per-request, bounded worker threads | Thread count partially bounds concurrency. | Threads block; thread pool exhausts when queries slow down. |
| Asynchronous, firing every request unboundedly | Threads do not wait, yet in-flight CQL counts can grow huge. | Queues, timeouts, OOM, heavy pressure on Cassandra. |
| Asynchronous with in-flight cap and admission control | Only a bounded amount of work is dispatched. | Must design queuing or rejection behavior when slots fill. |

For most online APIs, the third approach makes load and failure behavior far easier to control.

## 2. Mastering Six Core Concepts

| Term | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Number of tasks active simultaneously. | 100 queries currently awaiting Cassandra results. |
| **In-flight request** | A request dispatched but not yet completed within the chosen measurement boundary. | Called `executeAsync`, not yet received page/result or exception. |
| **Throughput** | Number of tasks completed per unit time. | 800 queries/second. |
| **Latency** | How long a single task must wait. | p95 latency 120 ms. |
| **Queue depth** | Number of requests waiting **for permission to execute**, not yet dispatched or granted a slot. | 300 requests waiting for permits. |
| **Backpressure/admission control** | Mechanism causing upstream to slow down or reject when downstream lacks capacity. | Concurrency cap 64, max queue 128, then reject overload. |

### Do Not Equate HTTP Request Count with CQL Request Count

A single HTTP request might:

1. Read one row by partition key.
2. Read a list of 20 rows.
3. Write a status update.
4. Fetch 3 more pages.

Thus **1 HTTP request can produce multiple CQL operations**, sometimes concurrently. Conversely, a background job can fire thousands of requests with zero HTTP requests.

When setting limits, define clearly what is being counted:

```text
In-progress HTTP requests
        !=
In-progress logical operations
        !=
In-flight driver CQL requests
        !=
Rows being read
        !=
Page fetches executed
```

A semaphore on an HTTP controller protects only that HTTP path; another scheduled job can still query Cassandra directly if it bypasses the same gateway.

## 3. Why Does Concurrency Rise When Cassandra Slows Down?

A useful relationship for **estimation** in a relatively steady state is Little's Law:

\[
L \approx \lambda W
\]

Where:

- `L`: average number of tasks inside the system.
- `λ`: average system throughput in tasks/second.
- `W`: average time a task spends in the system in seconds.

Illustrative example:

```text
Throughput = 500 queries/second
Average latency = 0.040 seconds

Average active tasks ≈ 500 × 0.040 = 20
```

If Cassandra slows down:

```text
Desired throughput = 500 queries/second
Average latency = 0.400 seconds

Concurrency needed to sustain that throughput ≈ 200
```

However, **never conclude that raising concurrency from 20 to 200 will restore throughput**. Once nodes are saturated, adding requests pushes latency even higher, builds queues, and eventually triggers cascading timeouts.

### Three Things Not to Deduce from the Formula

1. The formula does not directly identify a cluster's **safe maximum capacity**.
2. Averages hide p95/p99 tails and sudden traffic bursts.
3. Practical limits require benchmarking, measuring queues, and inspecting slow queries/hot partitions.

Use the formula to **understand the relationship**, then determine concurrency limits from real load metrics.

## 4. Layers Where In-Flight Requests Can Be Limited

```mermaid
flowchart TD
    A["HTTP / Kafka / Job"] --> B["Application-level admission control"]
    B --> C["Service / Repository / CassandraTemplate"]
    C --> D["Java Driver request throttling"]
    D --> E["Connection pool / protocol streams"]
    E --> F["Cassandra replicas"]
    F --> G["CPU / memory / storage / compaction"]
```

Each layer has a different purpose:

| Layer | What Can It Limit? | What Does It Not Solve Alone? |
| --- | --- | --- |
| API gateway | External incoming requests, by client/tenant. | Internal jobs calling Cassandra outside the gateway. |
| Service/gateway | Logical operations flowing through a shared access point. | Queries bypassing the gateway, driver retries, or other code paths. |
| Reactor operator | Internal publishers subscribed within one pipeline segment. | Application-wide totals across independent pipelines/instances. |
| Java Driver throttler | Work executing/queued within the configured session/driver scope. | Cluster-wide limits across multiple JVMs. |
| Cassandra cluster | Physical resources, execution quotas, and replicas. | Does not automatically provide a friendly fail-fast business API policy. |

**Combine appropriate layers**, such as quotas at the API, concurrency caps in services, and request throttlers in the driver. Avoid stacking three unbounded queues in sequence, as they make latency unpredictable.

## 5. Choosing a Policy When Slots Run Out

A limiter must answer: when all permits are busy, what happens to a new request?

### 5.1. Fail Fast

```text
inFlight < LIMIT -> accept work and send CQL
inFlight = LIMIT -> reject immediately; no unbounded queue
```

Advantages:

- Memory and incomplete requests stay bounded.
- Callers get immediate feedback that the system is overloaded.
- Easy to reason about deadlines and metrics.
- Fits low-latency endpoints where callers have backoff/shedding mechanisms.

Trade-off: during brief recoverable bursts, some requests are rejected even though waiting briefly might have succeeded.

### 5.2. Waiting in a Bounded Queue

```text
64 active slots
128 requests waiting in queue
129th request when queue is full -> rejected
```

Advantage: absorbs short bursts. Drawback: requests can expire their HTTP deadline **while sitting in the queue**, before ever reaching Cassandra.

Agree upfront on:

- Maximum queue capacity.
- Slot-wait timeout.
- Total request deadline.
- Fairness or per-tenant priority policy.
- Behavior when the caller cancels.

**Even a bounded queue is not free.** If wait times consume most of the SLA, failing fast on overload is better than maintaining a queue guaranteed to fail.

### 5.3. Slowing Down Upstream

For internal streams, let downstream request more items only when capacity remains. For standard HTTP clients, APIs can return `429 Too Many Requests` or `503 Service Unavailable` depending on the overload nature, paired with proper retry policies.

Avoid returning error codes that prompt clients to **immediately retry in lockstep**; add jitter, backoff, and caller-side caps to prevent a *retry storm*.

## 6. Example CQL Table for Bounded Queries

Suppose users view recent events for a device on a given day:

```sql
CREATE TABLE events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    summary text,
    payload blob,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Query-driven schema:

- Partition key `(tenant_id, device_id, event_day)` scopes reads cleanly.
- Clustering order fetches recent events chronologically.
- `event_id` disambiguates events sharing a timestamp.
- `payload` can be large, so list APIs should avoid selecting it unless needed.

Query:

```sql
SELECT occurred_at, event_id, event_type, summary
FROM events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25';
```

**Concurrency limits do not fix a poorly designed query.** If a query lacks a partition key, scans multiple partitions, traverses dense tombstones, or reads megabyte blobs per row, increasing request slots only overloads the system faster.

### Connection to Paging

A partition can hold many events, so applications commonly configure page size and fetch subsequent pages as needed. Remember **page size is rows per fetch**, whereas a concurrency limit bounds **active in-flight requests/fetches**. The two limits are distinct and must be controlled independently.

## 7. Java Driver 4.x: Calling CQL Asynchronously

Java Driver 4.x provides `CqlSession.executeAsync(...)`:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

// Assumes session is Spring-managed and injected.
PreparedStatement query = session.prepare("""
    SELECT occurred_at, event_id, event_type, summary
    FROM events_by_device_day
    WHERE tenant_id = ?
      AND device_id = ?
      AND event_day = ?
    """);

BoundStatement bound = query.bind(tenantId, deviceId, eventDay)
        .setPageSize(50);

CompletionStage<AsyncResultSet> stage = session.executeAsync(bound);
```

Here `CompletionStage` imports and `tenantId/deviceId/eventDay` variables must be defined in the enclosing class.

Key points:

1. The call returns `CompletionStage` **before the query completes**.
2. The result holds **one current page** of `AsyncResultSet`, not automatically the whole partition.
3. The future completes successfully or exceptionally based on driver execution.
4. If the app spawns thousands of such futures in a loop, it still puts pressure on the system.
5. Never call `join()` or `get()` on I/O or event-loop threads to turn an async path blocking.

**Prepared statements do not mean calls can run unboundedly.** They only eliminate parse/prepare overhead and bind parameters safely.

## 8. Semaphore.tryAcquire: Limiting Without Blocking Threads

A simple pattern uses a `Semaphore` with a fixed permit count. Unlike `acquire()`, `tryAcquire()` returns immediately; when permits are exhausted, the app can **reject rather than block threads**.

### Gateway Capping 64 In-Flight CQL Executions

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

import org.springframework.stereotype.Component;

@Component
public final class BoundedCassandraAsyncGateway {

    private static final int MAX_IN_FLIGHT = 64;

    private final CqlSession session;
    private final Semaphore permits = new Semaphore(MAX_IN_FLIGHT);

    public BoundedCassandraAsyncGateway(CqlSession session) {
        this.session = session;
    }

    public CompletionStage<AsyncResultSet> execute(
            BoundStatement statement) {

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException(
                            "Cassandra in-flight limit reached"));
        }

        CompletionStage<AsyncResultSet> stage;
        try {
            stage = session.executeAsync(statement);
        } catch (RuntimeException failure) {
            permits.release();
            return CompletableFuture.failedFuture(failure);
        }

        return stage.whenComplete((page, error) -> {
            // Release on both success and exceptional completion.
            // This callback must be lightweight and non-blocking.
            permits.release();
        });
    }
}
```

This limit applies to **one bean in one JVM** and calls routed through `execute(...)`. It does not automatically bound:

- Queries calling `CqlSession` directly outside the gateway.
- Other applications sharing the same Cassandra cluster.
- Follow-up fetches via `AsyncResultSet.fetchNextPage()` if not routed through a limiter.
- Extra requests issued by the driver for retries or speculative execution depending on configuration.

### Why Release Inside whenComplete?

If you release only on success:

```java
// Incorrect:
stage.thenAccept(page -> permits.release());
```

then whenever a query fails, the permit stays held forever, causing a **permit leak** and permanently rejecting future requests even after Cassandra recovers.

The `whenComplete` callback runs in both cases:

```text
executeAsync
    |
    +-- SUCCESS ------------> release
    |
    +-- EXCEPTION ----------> release
```

You must also release the permit if `executeAsync(...)` **throws synchronously before returning a stage**, as handled by the `catch` block above.

### Why Not Wait for Permits with acquire()?

`Semaphore.acquire()` blocks the thread until a slot frees up. If called on a Netty/driver or Reactor event-loop thread, it can stall the exact completion path needed to release permits.

In async APIs, prefer:

- `tryAcquire()` returning an overload signal; or
- a **bounded async queue** that submits to the driver only when slots open.

Never call `acquire()` on an event loop hoping “Cassandra is async so it will be fine”.

## 9. Semaphore Scope: One Page Differs from One Logical Query

In the gateway above, the permit is held until `executeAsync` finishes **the current result page**. However, for multi-page CQL queries, a logical query continues:

```java
CompletionStage<AsyncResultSet> firstPage =
        gateway.execute(boundStatement);

CompletionStage<AsyncResultSet> nextPage =
        firstPage.thenCompose(page -> {
            if (page.hasMorePages()) {
                return page.fetchNextPage();
            }
            return CompletableFuture.completedFuture(page);
        });
```

This snippet highlights **a gap**: `page.fetchNextPage()` **bypasses `gateway.execute(...)`** in the example. If 1,000 clients fetch subsequent pages concurrently, the initial semaphore counts only the initial `executeAsync`; follow-up fetches escape the intended cap.

### Two Ways to Scope Permits

**Option A — Limit every CQL fetch:** both `executeAsync` and `fetchNextPage` are guarded by the corresponding limiter. This controls in-flight per-page requests; adapters must wrap both operations.

**Option B — Limit the entire logical query:** hold one permit from the first page until the entire read completes and releases resources. Conceptually clean, yet slow or abandoned consumers can pin slots for a long time, requiring strict deadlines, cancellation, and lifecycle tracking.

Neither choice fits every system. For “Load more” APIs, each HTTP request usually returns one page, so per-page limiting is straightforward. For long export jobs, you may need to bound **both concurrent jobs and fetches per job**.

### Do Not Call fetchNextPage Unchecked

`AsyncResultSet.currentPage()` iterates rows in the current page. `hasMorePages()` indicates whether another page can be fetched. `fetchNextPage()` is a **brand-new async call** requiring resource control.

Do not treat `setPageSize(50)` as “maximum total rows read”. If code keeps fetching until pages end, total rows can grow huge.

## 10. Ensuring Follow-Up Page Fetches Are Also Bounded

A simple wrapper can share the same semaphore across both `executeAsync` and `fetchNextPage`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

public final class AsyncPageLimiter {

    private final Semaphore permits;

    public AsyncPageLimiter(int maxConcurrentFetches) {
        if (maxConcurrentFetches <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.permits = new Semaphore(maxConcurrentFetches);
    }

    public CompletionStage<AsyncResultSet> run(
            Supplier<CompletionStage<AsyncResultSet>> call) {

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException("Too many Cassandra fetches"));
        }

        CompletionStage<AsyncResultSet> stage;
        try {
            stage = call.get();
        } catch (RuntimeException error) {
            permits.release();
            return CompletableFuture.failedFuture(error);
        }

        return stage.whenComplete((value, error) -> permits.release());
    }
}
```

Given a shared `limiter` instance, the application can call:

```java
CompletionStage<AsyncResultSet> first =
        limiter.run(() -> session.executeAsync(statement));

CompletionStage<AsyncResultSet> second = first.thenCompose(page -> {
    if (!page.hasMorePages()) {
        return CompletableFuture.completedFuture(page);
    }
    return limiter.run(page::fetchNextPage);
});
```

Both snippets assume `session`/`statement`/`limiter` have proper lifecycles. Every fetch must **route through the same limiter instance** rather than creating `new AsyncPageLimiter(...)` per request; doing so would give each request its own quota and leave the overall service unprotected.

### An Important Caveat

In this example, the permit is released as soon as each page fetch finishes, **before all rows of the page are processed**. If mapping or serialization consumes heavy CPU or memory, the limiter protects database wait concurrency, not the entire pipeline.

A system may need **two separate limits**:

- A fetch request cap to protect Cassandra/the driver.
- A processing/result-buffering cap to protect service heap/CPU.

Never pick a single number like “64” and assume it controls queries, mapping, JSON serialization, and downstream queues simultaneously.

## 11. Driver Request Throttling: Shared Defense Line for CQL

Java Driver 4.x supports **request throttling** at the driver/session level. Throttlers can cap concurrent requests and queue depths. This helps when an application has multiple code paths invoking the driver, since not every developer routes through a hand-written gateway.

Illustrative HOCON reference config for Java Driver 4.x versions supporting throttling:

```hocon
datastax-java-driver {
  advanced.throttler {
    class = ConcurrencyLimitingRequestThrottler
    max-concurrent-requests = 64
    max-queue-size = 128
  }
}
```

**Verify exact syntax, class names, config keys, and semantics against your Java Driver and Spring Boot versions.** This illustrates the principle; do not treat 64/128 as universal production defaults.

### Conceptual Mechanics

```text
Request enters driver
         |
         v
   [Throttler]
         |
   +-----+----------------+
   |                      |
Slot free              Slots full
   |                      |
   v                      v
Execute             Queue has space?
   |                 |         |
   v               Yes         No
Result/error         |         |
   |                 v         v
Release            Wait      Reject
   |
Dequeue next request
```

When queuing exists, **queue wait time must be factored into end-to-end experience**. The driver may enforce distinct timeouts: request timeout, throttler wait timeout, or service-level deadlines. Do not assume one timeout setting automatically protects every layer.

### Why a Driver Throttler Alone Is Not Enough

Suppose a service runs:

- 4 independent pods.
- Each pod holds one `CqlSession` capped at 64 requests.

Total in-flight driver operations can approach **4 × 64 = 256** under load under that counting model. That is not a system-wide global cap of 64.

Moreover, retries, speculative executions, or connections from other services can cause cluster activity to diverge from **logical operations** in a single session.

**To bound cluster-wide load, calculate total concurrency budgets across all instances and workloads**, not just one setting in one JVM.

## 12. Backpressure with Reactor and Reactive Spring Data Cassandra

In Spring, some applications use `ReactiveCassandraRepository`, `ReactiveCassandraTemplate`, or an adapter returning `Mono`/`Flux`. Reactive paths model streams and consumer demand, yet **reactive does not automatically imply a tight cap on CQL requests**.

### Deliberately Unbounded flatMap Example

```java
Flux.fromIterable(deviceIds)
    .flatMap(deviceId -> repository.findByDeviceId(deviceId))
    .collectList();
```

This illustrative snippet assumes the repository method returns a valid reactive publisher and queries a properly modeled table/key. If `deviceIds` is huge, the number of subscribed inner publishers depends on operator/library defaults and upstream demand. **Never rely on library defaults to guarantee a specific system concurrency ceiling**.

### Specifying Concurrency Explicitly

```java
int maxConcurrentQueries = 16;

Flux<EventSummary> results = Flux.fromIterable(deviceIds)
    .flatMap(
        deviceId -> eventService.readSummaries(deviceId),
        maxConcurrentQueries
    );
```

Here `eventService.readSummaries(deviceId)` is assumed to return an async `Flux<EventSummary>` using the schema's proper partition key. `flatMap(mapper, 16)` limits how many **inner publishers are subscribed concurrently in that pipeline segment**, which is not necessarily equivalent to a service-wide driver request limit.

Why?

- Each publisher may issue **multiple CQL requests** to fetch pages.
- Multiple concurrent subscriptions to the same pipeline can run in parallel.
- Other controllers, background jobs, and services have their own pipelines.
- Side-effecting operations may be subscribed multiple times if code is careless.

Combine operator concurrency limits **and** driver/application limiters when strict Cassandra protection is required.

### flatMap, flatMapSequential, and concatMap

| Operator | Primary Behavior | When to Consider |
| --- | --- | --- |
| `flatMap(mapper, concurrency)` | Runs multiple inner publishers, emitting items as they arrive. | Independent queries where input order is not needed. |
| `flatMapSequential(mapper, concurrency)` | Runs multiple inner publishers concurrently while emitting in source order. | Preserving return order while still overlapping I/O. |
| `concatMap(mapper)` | Subscribes inner publishers one by one with no overlap. | Order-dependent operations or minimizing concurrency. |

**Preserving emission order does not linearize Cassandra writes.** Distinguish Reactor stream ordering from Cassandra consistency or LWT.

### Are limitRate and onBackpressureBuffer Semaphores?

No. `limitRate(...)` shapes how downstream signals demand upstream; it is **not a global contract capping Cassandra at N in-flight CQL requests**.

`onBackpressureBuffer(...)` buffers elements awaiting downstream. Configured unboundedly, it grows heap. Simply “adding a buffer” never fixes an overloaded Cassandra cluster.

### Never Block Event-Loop Threads

Avoid:

```java
// Never do this on an event loop:
Mono.fromCallable(() -> syncCassandraRepository.findById(id).orElseThrow())
    .map(...);
```

This anti-pattern disguises a blocking call inside a reactive pipeline without changing its blocking nature. If a blocking API must be used, isolate it on an appropriately bounded scheduler; never run blocking I/O on Netty/driver event loops.

Prefer genuine reactive/async APIs when handling asynchronous workloads.

## 13. Timeout Does Not Mean the Cassandra Request Stopped

This is one of the biggest traps when designing concurrency limits.

Suppose an application calls:

```java
CompletableFuture<AsyncResultSet> future =
        session.executeAsync(statement).toCompletableFuture();

future.orTimeout(300, TimeUnit.MILLISECONDS);
```

`orTimeout(...)` fails the **Java-side future** when time expires. However, it **does not prove** Cassandra stopped executing the query, all packets vanished, or server resources were freed. Depending on driver cancellation/timeout mechanics, the actual request may still be running.

### Why Does This Affect Semaphores?

Suppose a semaphore releases when the **public future times out**:

```text
T0: send 64 requests -> hold 64 permits
T1: service times out all 64
T2: release 64 permits
T3: send 64 new requests

Yet at T1 the old 64 requests may still be running on Cassandra.
=> Actual load can exceed the intended budget of 64.
```

This happens because **logical timeout differs from underlying completion**.

### Safer Design Patterns

- Whenever possible, tie permit release to **completion of the tracked driver operation**, not just an externally wrapped timeout future.
- Configure proper driver request timeouts to bound how long the driver waits.
- When callers disconnect, decide explicitly whether to attempt cancellation or keep tracking completion for permit release.
- Recognize that cancellation is not necessarily a **server-side abort**.
- Monitor both waiting callers and incomplete driver operations.

A timeout policy is sound only if **permit semantics and release timing match the actual resource being protected**.

## 14. Cancellation and Resource Release

In a reactive pipeline, a caller can drop the HTTP connection or cancel a subscription. If code performs `executeAsync` like this:

```java
// Warning about the idea, not complete code:
Mono.fromCompletionStage(session.executeAsync(statement))
    .timeout(Duration.ofMillis(300))
    .doFinally(signal -> permits.release());
```

then a `CANCEL` or `TIMEOUT` signal can trigger permit release **before the underlying CQL operation finishes**. If the goal is capping in-flight driver requests, releasing here is premature.

Conversely, if a logical workflow holds a permit across its full lifecycle and callers abandon it without cleanup, permits can leak.

### Two Scopes to Distinguish

| Scope | When to Release? | Risk If Wrong |
| --- | --- | --- |
| Caller subscription / logical HTTP request | When workflow finishes/cancels per contract. | Holds app resources too long if cleanup is missed. |
| Underlying CQL execution/fetch | When the driver operation finishes per observable state. | Premature release lets Cassandra load exceed cap. |

Many systems need **two separate counters/limiters** to model these two scopes rather than forcing one semaphore to do both jobs.

Never promise that `CompletableFuture.cancel(true)` or Reactor cancellation immediately aborts queries on Cassandra nodes. Verify exact cancellation and timeout behavior in your actual driver version.

## 15. Retries and Speculative Execution Multiply Load

Suppose a client intends to issue 100 logical read requests. If each retries once on timeout, Cassandra can receive more than 100 attempts. With speculative execution enabled, the driver may also launch extra attempts to trim tail latency under configured rules.

```text
100 logical requests
       |
       +--> 100 initial attempts
       |
       +--> retry attempts
       |
       +--> speculative attempts (if configured)
       |
       v
Total actual cluster activity
can exceed logical request count
```

Thus, even if a semaphore caps 100 **logical operations** at the service layer, total attempts dispatched by the driver can differ. To control real load, inspect driver metrics and retry/speculative settings rather than just an application-level `inFlight` counter.

### Risk with Non-Idempotent Writes

Statements like counter increments are **non-idempotent**. If the first attempt succeeded on the cluster while its response was lost, retrying increments the counter twice. Conditional/LWT writes and cross-system workflows also need explicit post-timeout policies.

When binding statements:

```java
BoundStatement counterUpdate = preparedCounterIncrement
        .bind(pageId, day)
        .setIdempotent(false);
```

This signals the driver regarding safe retries; it does not deduplicate across HTTP, queues, or services. A concurrency limiter must never blindly retry all failures assuming reads/writes are harmless.

### What Should Retries Do When Cassandra Is Slow?

Avoid:

```text
Timeouts rise -> retry more
              -> cluster receives extra requests
              -> latency climbs
              -> timeouts rise further
```

Design instead:

- A retry budget per logical operation.
- Backoff/jitter and an overall deadline.
- Retries restricted to errors/statements **safe under the idempotency contract**.
- Circuit breakers or load shedding when pressure persists.
- Bounding active retries so extra attempts cannot bypass all limits.

**Rate limits, concurrency limits, and retry policies must operate as one cohesive system**, not three independent knobs amplifying load to chase success rates.

## 16. Multiple Instances: Calculating Total Budget at the Right Scope

Suppose a service runs 6 instances, each capping in-flight CQL operations at 80.

```text
Instance 1: max 80
Instance 2: max 80
Instance 3: max 80
Instance 4: max 80
Instance 5: max 80
Instance 6: max 80
-------------------
Theoretical total: 480 operations
```

This is the combined ceiling of application limiters **if all 6 instances hit capacity simultaneously** and every query passes through that limiter; it **excludes** other services, retry/speculative attempts, background jobs, and unguarded paths.

### When Autoscaling Increases Request Volume

If HPA scales from 6 to 12 pods while each pod keeps 80 slots, potential cluster concurrency doubles. Autoscaling can **increase pressure on Cassandra** rather than improving throughput if the cluster is already saturated.

Strategies:

1. Establish an **application-wide concurrency budget** anchored to real Cassandra capacity.
2. Divide the budget across target instance counts with headroom.
3. Measure aggregate CQL in-flight counts, QPS, saturation, and latency across instances.
4. Enforce load shedding or ingress rate limits on noisy tenants.
5. When strict global quotas are required, evaluate centralized admission control or token distribution, along with failure modes if that coordinator goes down.

A distributed semaphore carries its own cost and bottleneck risks. Do not deploy one by default if approximate per-instance caps plus observability suffice.

## 17. Preventing Starvation Across Tenants and Workloads

In a multi-tenant API, Tenant A might send 10,000 requests while Tenant B sends 10. If both share **one large FIFO queue**, Tenant B waits unfairly despite minimal demand.

Consider combining:

- A global in-flight cap for the service.
- Per-tenant caps or user-tier quotas.
- Workload classification: interactive requests, batch exports, background cleanup.
- Separate queues/priorities aligned with SLAs and fairness.
- Early rejection thresholds for low-priority work when near saturation.

### Illustrative Budget Example

```text
Global cap: 120 concurrent operations
Interactive reserve: 80 slots
Background exports: max 24 slots
Maintenance: max 16 slots
```

This is a conceptual model, **not default numbers**. When using tiered allocations, ensure total caps, idle-slot borrowing, and protection of critical interactive workloads stay consistent.

### Quotas Do Not Replace Authorization

Allowing at most 10 requests/tenant does not verify that queries bind `tenant_id` in the partition key or stay isolated from other tenants. **Authorization and query scoping are independent controls**; check permissions before dispatching work and bind keys properly per schema.

## 18. Hot Partitions and Slow Queries: No Single Magic Number Fits All

A global limit of 64 stops 10,000 concurrent requests, yet if all 64 hit one hot partition or execute an expensive query, the cluster can still stall.

Example:

```text
Requests A..Z:
  WHERE tenant_id=T1
    AND device_id=D1
    AND event_day=2026-11-25
```

Every query targets the same partition, overloading the same replica set. Meanwhile, other devices with light traffic suffer as resources are consumed by A..Z.

Mitigations:

1. Bucket/shard partitions according to workload and cardinality so partitions never grow huge.
2. Consider a **per-key concurrency cap** for extreme hot partitions when telemetry justifies it.
3. Select only needed columns; avoid huge blobs in list APIs.
4. Choose sensible page sizes and bound page fetches.
5. Eliminate redundant secondary queries or unnecessary total counts.
6. Monitor tombstones, compaction, GC, network, and replica latency.

**No concurrent-request limit turns full-table scans or hot partitions into good design.** Fix both query patterns and load regulation.

## 19. Choosing Limits via Load Testing

Never copy `MAX_IN_FLIGHT = 64` from an example and assume it is optimal.

### Recommended Benchmarking Process

1. Define the workload: read/write ratio, row sizes, CL, page size, partition count, and hot-key skew.
2. Define SLO targets: p95/p99 latency, throughput, timeouts, error budgets.
3. Start at low concurrency to establish a baseline.
4. Step concurrency upward in controlled increments.
5. At each step, measure throughput, latency, node CPU/IO, queue depths, retries, and timeouts.
6. Identify the **saturation point** where higher concurrency stops yielding proportional throughput while latency/errors spike.
7. Pick an operating limit with **headroom**, well below the saturation cliff.
8. Re-run tests whenever schema, workload, replication, topology, or driver configs change.

### Illustrative Trend Table (Not a Real Benchmark)

| In-Flight Cap | Observed Throughput | p95 Latency | Notes |
| ---: | ---: | ---: | --- |
| 16 | 300 req/s | 45 ms | Under-utilizing capacity. |
| 32 | 540 req/s | 65 ms | Controlled throughput scaling. |
| 64 | 690 req/s | 100 ms | Potentially acceptable depending on SLO. |
| 128 | 720 req/s | 280 ms | Approaching saturation; diminishing returns. |
| 256 | 680 req/s | 950 ms | Overloaded; throughput degrades. |

**These numbers solely illustrate a trend.** They are neither Cassandra measurements nor production recommendations. Every schema, cluster, and query needs its own load test.

### What Metrics Should Be Recorded?

| Metric | Meaning |
| --- | --- |
| App-level in-flight CQL count | Is the limiter enforcing the ceiling? |
| Rejected request count | Are budgets exceeded; do we need scaling or workload fixes? |
| Queue depth and wait time | Is latency being burned sitting in queues? |
| Driver in-flight/throttled requests | Is the driver itself the bottleneck? |
| p50/p95/p99 Cassandra latency | Tail latency behavior under load. |
| Retry/speculative attempt counts | Is total cluster load exceeding logical requests? |
| Page fetches and rows/page | Is paging triggering unexpected extra requests? |
| Node CPU, I/O, network, GC | Which resource is saturating on the cluster? |
| Error/timeout/unavailable rates | Overload severity or missing replicas. |
| Hot partitions/tombstones | Which data-model factors slow queries down? |

Do not measure only `session.executeAsync(...)` latency while forgetting queue wait times or application mapping/serialization. Users care about **end-to-end latency**.

## 20. Designing Clear Overload API Responses

Suppose a service exposes an endpoint:

```text
GET /tenants/{tenantId}/devices/{deviceId}/events
    ?day=2026-11-25
    &size=50
```

This endpoint can encounter three distinct failure categories:

| Failure | Cause | Suggested Behavior |
| --- | --- | --- |
| **Local admission rejected** | Application limiter has no available slots. | Return deterministic overload code (e.g., 429 or 503 per contract) with backoff. |
| **Driver throttler queue full** | Driver exhausted concurrent capacity and queue. | Observe/retry within budget; avoid pushing harder. |
| **Cassandra timeout/unavailable** | Query execution did not complete under CL/conditions. | Classify idempotency, outcome, and error severity; do not treat as slot rejection. |

If the limiter rejects **before calling Cassandra**, the application knows that CQL request **was never sent through that limiter**. Once a request enters the driver, however, a timeout or disconnect usually cannot prove a write never happened.

### Service-Layer Error Mapping Flow

```text
Limiter has permit?
    |
    +-- No  --> 503/429 per contract
    |           retry policy + jitter
    |
    +-- Yes --> send CQL
                |
                +-- Success --> return data
                +-- Exception/timeout
                    --> handle by statement type,
                        idempotency, driver state
```

If the caller is a background job, enqueue into a bounded backlog and resume later—but **never** turn overload errors into a tight `while(true)` retry loop.

### Avoid Holding Permits During Unrelated Work

An HTTP request might:

1. Check authorization.
2. Call an external metadata service.
3. Issue one CQL query.
4. Serialize JSON.

If your goal is limiting in-flight Cassandra work, acquire the permit **right before dispatching CQL** and release per CQL lifecycle rather than holding it across the entire HTTP request. Other steps can use separate limiters if needed.

Conversely, if the rule is “each tenant may run at most 20 concurrent workflows”, a broader business-level permit makes sense. **Pick boundaries matching the resource you actually intend to protect.**

## 21. Common Implementation Mistakes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Using async yet p99 shoots up | Firing too many queries; queues build; Cassandra saturates. | Enforce caps and bounded queues; measure latency/throughput. |
| Permits permanently exhausted after exceptions | Releasing only on success branch. | Release on all completion paths including errors and sync throws. |
| More requests run despite limit=64 | Creating a new semaphore per request. | Share **one** limiter across the intended scope. |
| Limit applies to first page only | `fetchNextPage()` bypasses the limiter. | Guard every page fetch or the whole logical query. |
| Request times out while nodes stay loaded | Public timeout does not cancel underlying CQL. | Separate caller lifecycle from driver completion. |
| `doFinally` releases prematurely | Subscription cancels before underlying operation finishes. | Track actual release boundaries; never assume cancel aborts server work. |
| Huge queues increase error rates | Requests expire SLA waiting in queue. | Shrink queues, fail fast, measure queue wait time. |
| Adding pods slows Cassandra down | Aggregate in-flight capacity grows with pod count. | Balance per-pod budgets against total cluster capacity. |
| Small tenants starved by large tenants | Single shared FIFO queue without fairness. | Per-tenant caps and admission policies. |
| Adding retries worsens timeouts | Retry storms/speculative attempts multiply load. | Retry budgets, idempotency, backoff, load shedding. |
| Reactive Flux pipeline still blocks | Synchronous repository or `join()` on event loop. | Use true async/reactive or isolate blocking I/O. |
| Queries slow even at low in-flight count | Hot partitions, tombstones, wide scans, expensive CL. | Fix schema/queries and inspect Cassandra instead of just tweaking caps. |
| Counters double-increment after network errors | Retrying non-idempotent writes. | Avoid blind retries; use operation IDs/reconciliation. |
| Export jobs slow online APIs | Sharing full slot pool without workload isolation. | Dedicated quotas for background vs. interactive traffic. |

### Recommended Debugging Sequence

1. **Define what in-flight counts:** HTTP requests, logical queries, driver attempts, or page fetches?
2. **Check limiter scope:** per method, per bean, per JVM, per pod, or global?
3. **Find bypass paths:** repositories, direct driver calls, `fetchNextPage`, retries, scheduled jobs.
4. **Verify release paths:** success, exceptional completion, synchronous exceptions, caller cancellation, and timeouts.
5. **Inspect queues:** capacity, wait time, rejection rate.
6. **Inspect driver:** throttler, connection pools, retry/speculative settings, and version.
7. **Inspect CQL:** partition keys, page sizes, selected columns, tombstones, hot partitions.
8. **Measure end-to-end:** throughput, p95/p99, error rates, node saturation.
9. **Tune budgets:** adjust carefully and re-test against a representative workload.

Never start by “bumping timeout to 60 seconds” when Cassandra is actually queuing too many requests; extending timeouts only increases in-flight accumulation.

## 22. Testing Limiters and Cassandra Access Paths

To test a limiter, combine unit tests with **manually controlled `CompletableFuture`s** and integration tests against real Cassandra. Both levels verify different things.

### 22.1. Unit Testing the In-Flight Cap

Assume a limiter with `maxConcurrent=2` and a fake backend completing only when triggered by the test:

```text
T0: submit operation A -> accepted, pending
T1: submit operation B -> accepted, pending
T2: submit operation C -> rejected

T3: complete A
T4: submit operation D -> accepted

T5: fail B exceptionally
T6: submit operation E -> accepted
```

Key assertions:

- Never more than 2 **accepted and incomplete** operations inside the limiter.
- C does not invoke the backend when slots are full.
- A succeeding releases one permit.
- B failing also releases one permit.
- D and E proceed once slots return.

Unit tests should separate **requests admitted by the limiter** from **requests hitting the backend** so rejected requests are never confused with active Cassandra queries.

### 22.2. Testing Synchronous Exceptions Before Future Creation

In a `tryAcquire → executeAsync` gateway, simulate the request launcher throwing `RuntimeException` **before returning a `CompletionStage`**.

Expected:

```text
acquire permit   -> succeeds
backend call     -> throws synchronously
catch            -> release
next operation   -> still acquires permit
```

Without `catch/release`, permits leak even though the backend never executed a query.

### 22.3. Testing Asynchronous Exceptional Completion

Have the backend return a pending future and then fail it exceptionally:

```java
CompletableFuture<AsyncResultSet> pending = new CompletableFuture<>();

// Pass pending from the fake async backend used by the limiter.
// After a permit has been acquired:
pending.completeExceptionally(
        new RuntimeException("Simulated database failure"));

// Assert: permit is released and the public future reports failure.
```

This is a **test-harness pseudocode sketch**, not a full integration test class. The key check is verifying permit release even when failure happens **after** the async method returned.

### 22.4. Testing Timeouts That Do Not Stop Underlying Work

Have the backend hold a pending future. On the caller side, wrap with a timeout that fails early, **without completing the backend future**.

Expectation for “limiting backend in-flight work”:

- The caller observes a timeout.
- The underlying operation remains counted as outstanding until it actually finishes at the chosen boundary.
- Do not grant additional slots purely from the caller's cancellation callback.

This test catches premature permit release caused by misusing `orTimeout` or `doFinally`.

### 22.5. Testing That fetchNextPage Passes Through the Limiter

Have multiple logical queries receive a first page with `hasMorePages()==true`. If `fetchNextPage()` calls the driver directly and bypasses the limiter, the test must catch outstanding fetches exceeding the cap.

Specifically, counting only `session.executeAsync` **misses** subsequent page fetches. Wrap and meter those calls too.

### 22.6. Testing Reactor Concurrency

Given 100 source IDs where each fake Cassandra call returns a `Mono` controlled by the test:

```java
source.flatMap(this::readOneAsMono, 4);
```

In a single subscription, track active inner publishers and verify the count never exceeds 4. Then launch **two concurrent subscriptions** to prove each subscription gets its own budget rather than enforcing a global cap of 4.

If a shared cap is required, add a gateway/driver limiter and test the aggregate.

### 22.7. Integration Testing with Real Cassandra

| Test Case | What to Observe |
| --- | --- |
| Valid partition-key queries | Stable latency and page sizes at baseline load. |
| 10× burst above cap | In-flight count stays bounded; excess waits or rejects per policy. |
| Full driver queue | Exceptions/throttling classified properly by the app. |
| Slow or failing nodes | Timeouts do not leak permits or cause retry storms. |
| Multi-page queries | Follow-up fetches stay bounded; never drains unbounded partitions. |
| Hot single partition | Evaluate p95/p99, not just global concurrency. |
| Multiple pods sending | Evaluate aggregate concurrency vs. cluster capacity. |
| Background export alongside HTTP | Interactive SLO remains within budget. |
| Non-idempotent write timeout | No blind retries causing duplicate effects. |
| Changing CL across environments | Re-measure latency and availability rather than guessing caps. |

Never simulate 10,000 blocking threads just to prove an async API is fast; measure **actual CQL operations, queues, latency, and Cassandra serving capacity**.

## 23. Practice Exercises

**Question 1 — Does Async Self-Limit?** A controller creates 5,000 `CompletableFuture`s calling `executeAsync` with no limiter. Why can the server still overload despite low application thread counts?

**Hint:** Futures do not hold waiting threads synchronously, yet drivers, pools, Cassandra replicas, queues, and memory still track and execute real work.

**Question 2 — Little's Law.** Steady throughput is 200 req/s and average latency is 50 ms. Roughly how many requests are active in the system?

**Hint:** `200 × 0.050 = 10`. That is an average estimate, not a production safety ceiling.

**Question 3 — Releasing on Exception.** A semaphore holds 10 permits. Code releases only in the success branch. What happens after 10 requests fail?

**Hint:** All permits can leak, permanently rejecting future work. Release must cover both success and exceptional completion.

**Question 4 — tryAcquire or acquire?** Why should you avoid `Semaphore.acquire()` on Reactor or driver event loops?

**Hint:** It can block threads needed for I/O completions, stalling or causing indirect deadlocks. Use non-blocking admission control.

**Question 5 — Next Pages.** A gateway limits `session.executeAsync` yet calls `AsyncResultSet.fetchNextPage()` directly. What gap remains?

**Hint:** Subsequent fetches escape the limiter, allowing total in-flight page fetches to exceed the intended ceiling.

**Question 6 — Reactor.** Does `flatMap(mapper, 8)` guarantee the entire cluster sees at most 8 CQL requests?

**Hint:** No. It bounds inner publishers in that pipeline segment for one subscription; each publisher can issue multiple CQL calls, and multiple subscriptions/instances may run.

**Question 7 — Timeouts.** An HTTP client already received 504 while underlying CQL is still executing. What is the risk of releasing the permit immediately on HTTP timeout?

**Hint:** New requests dispatch while old ones still consume cluster resources, pushing real concurrency past the budget.

**Question 8 — Multiple Instances.** There are 5 pods, each capping in-flight CQL at 40. Assuming all consume full budgets with no other traffic, what is the aggregate cap?

**Hint:** `5 × 40 = 200` logical operations as counted by the limiter, excluding retries, speculative attempts, or external services.

**Question 9 — Retries.** Cassandra is overloaded and requests frequently time out. Should you enable infinite retries to boost success rate?

**Hint:** No. Retry storms amplify load. Enforce retry budgets, deadlines, backoff, idempotency, and load shedding.

**Question 10 — Counters.** An `UPDATE views=views+1` command times out. Since the limiter has free slots, should you immediately resend it?

**Hint:** No. Increments are non-idempotent; the first request's outcome is unknown. Apply explicit outcome/reconciliation policies.

**Question 11 — Bad Queries.** 64 concurrent requests all query a tombstone-heavy partition. Does lowering concurrency to 32 solve the root cause?

**Hint:** It may ease immediate pressure, yet you must still fix the workload/schema, retention, partition design, and tombstones.

**Question 12 — Queues.** A limiter wait queue holds 10,000 items while the HTTP timeout is 1 second. Why can this backfire?

**Hint:** Most requests expire their SLA before executing; the queue wastes memory, inflates latency, and hides overload that warrants load shedding.

**Question 13 — Autoscaling.** HPA doubles the pod count while each pod keeps the same cap. What must you verify before concluding the system processes faster?

**Hint:** Potential total concurrency against Cassandra doubled; verify saturation, tail latency, and cluster CL.

**Question 14 — Ordering.** Does using `flatMapSequential` to preserve response order automatically linearize Cassandra writes?

**Hint:** No. Reactor emission ordering differs from consensus/LWT or transactional data consistency.

**Question 15 — Scope.** An application-level limiter caps at 50, yet a scheduled job calls `CqlSession` directly outside the limiter. Can you claim total app Cassandra requests never exceed 50?

**Hint:** No. Guard every CQL path or apply proper driver-level caps, and account for all instances.

## 24. Production Deployment Checklist

Before shipping an asynchronous Cassandra access path to production, answer:

1. **What is counted?** An HTTP request, logical query, driver attempt, or page fetch?
2. **Where is the cap enforced?** API, service, Reactor pipeline, Java Driver, per pod, or system-wide?
3. **What happens when full?** Fail fast, bounded queue, or upstream backpressure?
4. **SLAs and deadlines?** Does queue wait time fit within the end-to-end budget?
5. **Who releases?** Do success, exceptions, sync throws, timeouts, and cancellations follow a clean lifecycle?
6. **Pagination?** Is `fetchNextPage()` bypassing the limiter?
7. **Retries?** Are retry budgets, jitter, and idempotent vs. non-idempotent distinctions enforced?
8. **Multiple instances?** Does scaling pods push aggregate concurrency past cluster capacity?
9. **Isolation?** Can one tenant, batch job, or hot partition monopolize all permits?
10. **Query-driven design?** Does CQL supply full partition keys, narrow projections, and sensible page sizes?
11. **Consistency?** Are regular/serial CLs aligned with business needs and topology?
12. **Observability?** Are in-flight counts, queues, rejections, timeouts, attempts, and p95/p99 metered?
13. **Failure testing?** Are exceptional completions, cancellations, and slow nodes tested?
14. **Load testing?** Was the concurrency limit chosen from benchmarks with headroom?

If you cannot answer questions 1 or 2, **do not arbitrarily pick 64 or 128**. First define the resource boundary the limiter is meant to protect.

## Summary

**Asynchronous execution avoids tying up application threads waiting on Cassandra, yet it does not give Cassandra infinite capacity.** For stability, cap **actual in-flight requests**, use bounded queues or fail fast, and guard calls spawned by paging, retries, speculative executions, and background jobs.

In Spring Data Cassandra apps, you can start with `Semaphore.tryAcquire()` and `CompletionStage`, configure a driver request throttler, or pass `concurrency` to `flatMap(mapper, concurrency)` in Reactor pipelines. Each technique **counts a different scope**; never confuse inner subscriptions, logical operations, CQL attempts, and cluster-wide request counts. Crucially, caller timeouts or cancellations **do not automatically stop underlying CQL**, so permit release must align with the right lifecycle.

Concurrency limits work effectively only alongside **query-driven tables, proper partition keys, controlled paging, right-sized consistency, and observability**. Choose budgets via load testing with headroom, monitor p95/p99, queues/rejections, retries, and saturation; for non-idempotent workloads like counters, never mask overload with blind retries. A resilient async system **knows how much work to admit, when to push back, and when to release resources cleanly**.
