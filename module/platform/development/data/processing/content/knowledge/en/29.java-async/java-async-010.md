# Bounding Access to Databases or External Services

In the **Java Async** chapter of the **DATA_PROCESSING** module, pipelines frequently process large volumes of records with Java Collections, the Stream API, and concurrent tasks. Data may require extra reads from a database (DB), HTTP API enrichment calls, or external service checks before filtering, transforming, grouping, joining, or aggregating. Increasing concurrent tasks also increases connections, queries, or requests sent to dependent resources.

**Access limiting** keeps concurrent requests and request submission rates within permitted budgets. It prevents connection pool exhaustion, API quota breaches, unbounded queueing, and cascading failures when external services slow down. It is an essential part of designing batch, streaming, and distributed pipelines with load regulation (*backpressure*), timeouts, error handling, and verifiable results.

After this lesson, you will be able to:

- Distinguish **concurrency**, **rate**, **connection**, **queue/pending**, and **wait-time** limits.
- Use `Semaphore` to cap active DB/API calls even across many worker threads.
- Coordinate `ExecutorService`, `Future`, timeouts, cancellation, and resource release.
- Apply JDBC connection bounds, HTTP API rate limits, controlled retries, and backpressure.
- Choose the proper limiting scope when an application runs multiple instances or splits data across partitions.

## 1. Why Does Increasing Thread Count Not Mean Higher Throughput?

Suppose a system enriches 50,000 transactions by looking up customer profiles:

```mermaid
flowchart LR
    A["Transaction batch"] --> B["Split into tasks"]
    B --> C["ExecutorService"]
    C --> D["Access limiter"]
    D --> E["DB / HTTP API"]
    E --> F["Normalize and join results"]
    F --> G["Aggregate and verify"]
```

Setting the thread pool to 100 **does not** mean the system can execute 100 DB/API calls at once. The DB may grant only 10 connections; the API may permit at most 20 requests/second; proxies may drop connections under overload. Without active throttling:

1. Tasks stall waiting for connections or HTTP responses, saturating worker pools.
2. Request queues grow, driving up tail latency and memory usage.
3. Errors erupt: timeouts, `SQLTransientConnectionException`, or HTTP `429 Too Many Requests`.
4. Aggressive retries amplify load further, spreading failures to neighboring services.
5. Batches can end up with missing or duplicate results if error handling is unclear.

Shared resources must be protected by an explicitly managed **access budget**.

## 2. Types of Limits to Separate

| Limit Type | Question Answered | Typical Tool / Configuration |
| --- | --- | --- |
| **Concurrency limit** | How many requests are actively executing at once? | `Semaphore`, bulkhead, active connections |
| **Rate limit** | How many requests may start within a time window? | Token bucket, leaky bucket, rate pacer |
| **Connection limit** | How many open DB/HTTP connections may be held? | JDBC connection pool, HTTP connection manager |
| **Queue / pending limit** | How many unstarted tasks may wait? | Bounded queue, rejection policy, backpressure |
| **Timeout / deadline** | How long may one request or whole batch wait? | JDBC query timeout, HTTP timeout, `Future.get(timeout)` |

These limits complement each other and **are not interchangeable**.

For instance, allowing 5 concurrent requests with `Semaphore(5)` still generates 100 requests/second if each call takes 50 ms—violating a 20 requests/second API quota. Conversely, averaging 20 requests/second does not stop 20 requests from firing simultaneously and overflowing a 5-connection pool.

A useful initial design estimate is:

\[
\text{Average concurrent requests} \approx
\text{Throughput (request/s)} \times
\text{Average processing time (s)}
\]

This applies **Little's Law** in steady state. If an API averages 0.4 seconds and target throughput is 10 requests/second, the system needs roughly 4 concurrent active calls. This formula is only an estimate; measure p95/p99 latency, queue depth, error rates, and provider limits directly.

## 3. Using `Semaphore` as a Concurrency Gate

`java.util.concurrent.Semaphore` manages a fixed count of *permits*. Each task must acquire a permit before touching the protected resource and release it upon completion.

```java
Semaphore dbSlots = new Semaphore(3, true);

dbSlots.acquire(); // Waits when 3 other tasks already hold permits.
try {
    // Call DB or external service.
} finally {
    dbSlots.release(); // Always return the acquired permit.
}
```

`acquire()` can throw `InterruptedException`, so this snippet must sit inside a method declaring or handling that exception. The second argument `true` enables fairness among queued threads at supported acquisition points; fairness adds scheduling overhead and does not make execution order fully deterministic.

**Where `acquire()` and `release()` sit determines whether the limit works:**

- Acquire the permit **immediately before** entering the protected resource section.
- Call `release()` only **after successfully acquiring** a permit; place it in `finally` so errors never leak permits.
- Hold the permit for the entire duration an active connection/query/request is occupied; never release before an asynchronous operation truly finishes.
- Avoid holding permits during independent CPU work, retry backoff sleeps, serialization, or merging if those steps do not consume the bounded resource.
- Maintain separate permit pools per resource: DB A, DB B, and API C each need independent budgets.

A `Semaphore` throttles only threads **sharing that exact semaphore instance**. Instantiating `new Semaphore(3)` inside every task enforces no global cap; every task gets its own 3 permits.

### Why Not Just Shrink the Thread Pool?

With `newFixedThreadPool(8)`, at most 8 workers run concurrently. However, workers perform diverse tasks: parsing/validating, DB queries, API calls, and data transforms. If the DB tolerates only 3 concurrent queries, a separate semaphore caps DB queries at 3 while letting remaining workers do independent work.

Thread pools bound **worker count**, whereas semaphores bound **resource concurrency**. Production systems commonly need both, paired with bounded queues to prevent unbounded backlog.

## 4. Complete Java 17 Example: 12 Records, Max 3 External Calls

The example below simulates an external service via `sleep(150 ms)` so it runs easily without live DB/API credentials. An 8-worker pool processes 12 items; a semaphore enforces **at most 3 concurrent calls**. Workers return independent results so aggregation never mutates a shared variable.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class LimitedExternalAccessExample {
    record ProcessedRecord(int id, long normalizedValue) {}

    static ProcessedRecord callExternalService(
            int id,
            Semaphore serviceSlots,
            AtomicInteger activeCalls,
            AtomicInteger peakCalls) throws InterruptedException {

        serviceSlots.acquire();
        try {
            int nowActive = activeCalls.incrementAndGet();
            peakCalls.accumulateAndGet(nowActive, Math::max);
            try {
                // Simulate API or DB I/O wait time.
                TimeUnit.MILLISECONDS.sleep(150);
                return new ProcessedRecord(id, id * 100L);
            } finally {
                activeCalls.decrementAndGet();
            }
        } finally {
            serviceSlots.release();
        }
    }

    public static void main(String[] args) {
        Semaphore serviceSlots = new Semaphore(3, true);
        AtomicInteger activeCalls = new AtomicInteger();
        AtomicInteger peakCalls = new AtomicInteger();
        ExecutorService workers = Executors.newFixedThreadPool(8);
        List<Future<ProcessedRecord>> futures = new ArrayList<>();
        boolean completed = false;

        try {
            // Submit all tasks first; do not call get() right after each submit().
            for (int id = 1; id <= 12; id++) {
                final int recordId = id;
                Callable<ProcessedRecord> task = () ->
                    callExternalService(
                        recordId, serviceSlots, activeCalls, peakCalls
                    );
                futures.add(workers.submit(task));
            }

            // Shared deadline for the entire result-collection phase.
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);
            int processed = 0;
            long total = 0L;

            for (Future<ProcessedRecord> future : futures) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    throw new TimeoutException("Batch exceeded deadline");
                }

                ProcessedRecord result =
                    future.get(remaining, TimeUnit.NANOSECONDS);
                total = Math.addExact(total, result.normalizedValue());
                processed++;
            }

            completed = true;
            System.out.printf(
                "Processed: %d, total: %d, peak concurrency: %d%n",
                processed, total, peakCalls.get()
            );
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Coordinator thread interrupted");
        } catch (TimeoutException e) {
            System.err.println("Batch wait timed out: " + e.getMessage());
        } catch (ExecutionException e) {
            System.err.println("Task failed: " + e.getCause());
        } finally {
            if (!completed) {
                for (Future<ProcessedRecord> future : futures) {
                    future.cancel(true);
                }
            }

            workers.shutdown();
            try {
                if (!workers.awaitTermination(3, TimeUnit.SECONDS)) {
                    workers.shutdownNow();
                }
            } catch (InterruptedException e) {
                workers.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Sample output:

```text
Processed: 12, total: 7800, peak concurrency: 3
```

**Peak concurrency** may vary with thread scheduling, yet will **never exceed 3**. Across 12 records, `100 × (1 + 2 + ... + 12) = 7800` is always identical on success.

Key points to notice:

1. `newFixedThreadPool(8)` creates up to 8 workers; `new Semaphore(3, true)` limits active simulated calls to 3.
2. Threads blocked in `serviceSlots.acquire()` do not count as active external calls, yet a worker waiting on a permit still occupies a thread in the pool.
3. The inner `finally` decrements `activeCalls` even on interrupt; the outer `finally` reliably returns the permit.
4. All `Future` tasks are submitted before the main thread waits, allowing workers to execute concurrently.
5. Timeouts track a single shared timestamp (`System.nanoTime()`), avoiding additive waits per `Future`. On timeout or failure, remaining tasks are requested to cancel.
6. `Future.cancel(true)` requests interruption/cancellation without guaranteeing instant termination. Simulated `sleep` responds to interrupts; real I/O depends on the library and socket timeouts.
7. The executor shuts down in `finally`. In continuous services, executors normally live for the service's lifetime and shut down on service exit.

This example verifies **concurrency limiting**, not requests-per-second rate limiting. It also uses `newFixedThreadPool` with an unbounded default queue; under heavy load, bound pending tasks explicitly.

## 5. Bounding JDBC and Connection Pools

In Java applications, use a `DataSource`/connection pool to reuse DB connections. Pools like HikariCP configure max connections, acquisition timeout, and max lifetime—enforcing **physical connection limits**. A `Semaphore` can impose a stricter **business-tier cap** to reserve capacity for other traffic.

For example, a service has a 10-connection pool, of which a batch pipeline may use at most 6 connections so online traffic retains headroom:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.OptionalLong;
import java.util.concurrent.Semaphore;
import javax.sql.DataSource;

public class TransactionReader {
    private final DataSource dataSource;
    private final Semaphore batchDbSlots = new Semaphore(6);

    public TransactionReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OptionalLong findAmount(long transactionId)
            throws SQLException, InterruptedException {
        batchDbSlots.acquire();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                 "SELECT amount_vnd FROM transactions WHERE id = ?"
             )) {

            statement.setLong(1, transactionId);
            statement.setQueryTimeout(2); // Unit: seconds.

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next()
                    ? OptionalLong.of(rows.getLong("amount_vnd"))
                    : OptionalLong.empty();
            }
        } finally {
            batchDbSlots.release();
        }
    }
}
```

In this JDBC example:

- `Connection`, `PreparedStatement`, and `ResultSet` close via `try-with-resources`. On pooled `Connection` proxies, closing returns the connection to the pool.
- The permit is held from before acquiring the connection until after the query finishes and the connection closes.
- `setQueryTimeout(2)` sets a query timeout as supported by the JDBC driver; also configure connection acquisition timeouts, network timeouts, and DB-side limits at the appropriate layers.
- `new Semaphore(6)` bounds **per `TransactionReader` instance**. Creating multiple readers gives each its own counter; to enforce a JVM-wide pipeline limit, share one limiter instance.
- Verify measurements against both pool active-connection metrics and DB active-query counts to confirm the limit works as intended.

Never solve overload by blindly raising `maximumPoolSize`: databases have session limits, RAM, CPU, row locks, complex queries, and contention constraints. For heavy queries, lowering concurrency often **increases** overall throughput and stabilizes latency.

## 6. Rate Limiting HTTP API Calls

External APIs often enforce quotas like **10 requests/second**, **1,000 requests/minute**, or **100-request bursts**. Rate quotas are distinct from concurrency. A complete design typically layers:

```text
Task preparing data
      ↓
Bounded queue / backpressure
      ↓
Rate limiter (limits request start rate)
      ↓
Concurrency limiter (limits in-flight requests)
      ↓
HTTP client (connect + request timeout)
      ↓
Check status, handle errors, release permits
```

### Minimal Request-Pacing Example

The Java standard library does not include a general-purpose `RateLimiter` like specialized libraries. The snippet below spaces **scheduled start times** by at least a fixed interval, illustrating the pacing mechanism:

```java
import java.util.concurrent.TimeUnit;

public class StartRatePacer {
    private final long spacingNanos;
    private long nextStartNanos = System.nanoTime();

    public StartRatePacer(int requestsPerSecond) {
        if (requestsPerSecond < 1 || requestsPerSecond > 1_000_000) {
            throw new IllegalArgumentException("Invalid rate");
        }
        spacingNanos = TimeUnit.SECONDS.toNanos(1)
            / requestsPerSecond;
    }

    public void acquire() throws InterruptedException {
        long delay;
        synchronized (this) {
            long now = System.nanoTime();
            long reserved = Math.max(now, nextStartNanos);
            nextStartNanos = reserved + spacingNanos;
            delay = reserved - now;
        }
        if (delay > 0) {
            TimeUnit.NANOSECONDS.sleep(delay);
        }
    }
}
```

Usage:

```java
StartRatePacer rate = new StartRatePacer(10);
Semaphore inFlight = new Semaphore(3);

// Placed inside a task declaring throws InterruptedException.
rate.acquire();   // Approximate pacing: 10 starts per second.
inFlight.acquire();
try {
    // Call HTTP and wait for response or error.
} finally {
    inFlight.release();
}
```

This is strictly an **intra-JVM pacing example**. Thread scheduling delays can bunch reserved starts closer together, and interrupted tasks can waste reserved slots. Thus, it **cannot guarantee** exact compliance with sliding windows, burst rules, or provider quotas. In production, use proven token-bucket/leaky-bucket algorithms or API gateway quotas configured to match the provider's exact window definition.

With `java.net.http.HttpClient`, configure both client-level connect timeout and per-`HttpRequest` timeout:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/customers/123"))
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();
```

`HttpClient.send(request, ...)` blocks the calling thread until completion or failure; suitable inside a controlled executor. `HttpClient.sendAsync(request, ...)` returns a `CompletableFuture` without tying up a thread waiting on the response. However, **in-flight limiter permits must be released according to the actual HTTP call's lifecycle**, and cancellation needs care because cancelling a future does not always tear down network I/O instantly. With `sendAsync`, use non-blocking acquisition limiters, active-request counters, and proper cleanup rather than blocking `Semaphore.acquire()` on an event loop.

## 7. Bounded Queues and Backpressure: Limiting Pending Work Too

`Semaphore` caps active calls; it does not directly bound tasks queued in an executor. `Executors.newFixedThreadPool(n)` uses an unbounded task queue by default. Pushing millions of records into millions of `Callable` objects can exhaust memory before tasks ever reach the semaphore.

A load-throttled configuration using a bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService boundedExecutor = new ThreadPoolExecutor(
    8, 8,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

At most 8 tasks run on workers while 100 wait in the queue. `CallerRunsPolicy` makes the submitting thread execute the task itself when both pool and queue are full (**while the executor has not shut down**), slowing the producer. However, that blocks the coordinator or request thread—never apply it blindly on event loops, UI threads, or non-blocking paths.

Options under overload:

| Policy | Effect | Best Fit |
| --- | --- | --- |
| Throttle producer / `CallerRunsPolicy` | Slows down work generation | Batch pipelines where waiting is safe |
| Fail fast | Returns error or offloads to external queue | APIs protecting latency and resources |
| Durable buffer | Persists events for deferred processing | Systems tolerating lag needing crash recovery |
| Pause or slow upstream reads | Propagates pressure back to the source | Streaming systems supporting backpressure |

No single policy fits every system. Account for data-loss tolerance, acceptable latency, ordering requirements, and retry rules. In batch jobs, process **finite work windows** sequentially rather than materializing millions of `Future` objects at once.

## 8. Timeouts, Retries, Quotas, and Avoiding Incident Amplification

### Layered Timeouts

Distinguish each phase:

- **Queue wait:** task submitted, awaiting a free worker.
- **Permit wait:** worker assigned, awaiting an available permit.
- **Connection wait:** awaiting a connection from the JDBC pool.
- **Connect / I/O:** connect timeout, HTTP request timeout, or JDBC query timeout.
- **Whole-batch deadline:** total cutoff for reading, normalizing, and aggregating.

`Future.get(2, TimeUnit.SECONDS)` bounds only **caller wait time**; it does not stop tasks or close HTTP sockets. You can also bound permit acquisition:

```java
if (!dbSlots.tryAcquire(300, TimeUnit.MILLISECONDS)) {
    throw new IllegalStateException("DB overloaded");
}
try {
    // DB operation.
} finally {
    dbSlots.release();
}
```

On timeout, always define who cancels or discards results, who closes connections, and how batch business status is recorded.

### Handling HTTP 429 or 503

HTTP `429 Too Many Requests` may include a `Retry-After` header indicating seconds or a timestamp to wait before retrying; `503 Service Unavailable` may likewise include `Retry-After`. Never assume all `4xx` responses are retryable.

Safe retry design typically requires:

1. **Error classification:** temporary timeouts, `429`, `503`, or connection resets are retryable per policy; auth errors and bad inputs require fixing data or config.
2. **Attempt limits:** e.g., max 3 attempts within an overall deadline; never retry indefinitely.
3. **Exponential backoff + jitter:** spread retries randomly so workers do not stampede together.
4. **Honoring `Retry-After`:** respect provider hints and update rate limiters accordingly.
5. **Releasing permits between attempts:** never hold connections or permits while sleeping for backoff; reacquire on the next attempt.
6. **Idempotency:** for writes, payments, or order creation, attach idempotency keys or deduplication before retrying.

Example backoff-with-jitter formula for `attempt` (0-indexed):

```java
long capMillis = 5_000L;
long exponentialMillis =
    Math.min(capMillis, 200L * (1L << Math.min(attempt, 4)));
long delayMillis = java.util.concurrent.ThreadLocalRandom.current()
    .nextLong(exponentialMillis + 1L);
// Scheduler schedules next retry after delayMillis.
```

This calculates wait duration—it is **not** a complete retry framework. In async systems, reschedule via a scheduler/queue instead of tying up workers in `sleep`. Retries must still obey concurrency limits, rate limits, timeouts, and retry budgets.

### Circuit Breakers and Bulkheads

- **Bulkhead:** isolate budgets per dependency. A slow lookup API A must not starve workers or connections needed by DB reader B.
- **Circuit breaker:** after sustained errors or latency spikes, temporarily reject new calls and probe carefully. Prevents hammering failing services, though it does not replace rate limiters.
- **Fallback:** cached or default responses are valid **only if business semantics allow**. For financial totals or strict accuracy, silently returning defaults corrupts reports.

## 9. Multiple Service Instances and Distributed Processing

A `Semaphore(5)` in JVM A knows nothing about `Semaphore(5)` in JVM B. Running 4 instances with 5 concurrent requests each sends up to **20 concurrent requests** to the same API.

| Scope | Appropriate Mechanism | Key Decisions |
| --- | --- | --- |
| Single component in one JVM | Shared `Semaphore` or singleton limiter | Who owns and shuts down the limiter? |
| Mixed workloads in one JVM | Per-resource limiter, quota partitioning across callers | Do batch and online paths need separate priorities? |
| Multiple JVMs / pods | API gateway, distributed rate limiter, or per-instance quota split | Account for autoscaling, clock drift, and limiter outages |
| Multiple distributed partitions / workers | Coordinated global quota or per-partition allocation | Do rebalances and retries breach global quotas? |

If an API allows 40 requests/second per API key, letting 4 instances each enforce 40 requests/second is wrong. Use centralized quota allocation or divide the global quota per instance with safety headroom for autoscaling. Distributed limiters must also specify fail-open vs. fail-closed behavior if the limiter store fails.

Streaming pipelines must additionally align upstream read rates with downstream capacity, windows, and retry state. Intra-JVM semaphores and Futures alone do not provide checkpoints, exactly-once processing, or cross-machine ordering.

## 10. Observing and Verifying Limits

Before adding workers or raising quotas, measure:

| Metric | Meaning |
| --- | --- |
| `in_flight_requests` | Active DB/API calls currently executing |
| `active_connections` / `idle_connections` | Connection pool utilization and headroom |
| `pending_acquire` / `acquire_wait_ms` | Tasks waiting on permits and wait duration |
| `executor_queue_depth` | Queued tasks awaiting workers; backlog risk |
| `request_rate`, `429_count` | Send rate and quota rejections |
| `latency_p50/p95/p99` | Typical and tail latencies |
| `timeout_count` / `retry_count` | Dependency slowness and retry load amplification |
| `records_processed` / `records_failed` | Pipeline completion and data-gap risk |

For batch tasks, verify these cases:

1. **Concurrency never exceeded:** scale task volume up and verify `in_flight_requests <= configured_limit` (within the tested limiter scope).
2. **Zero permit leaks:** inject exceptions, timeouts, and interrupts; after tasks exit, available permits return to initial capacity.
3. **Rate never exceeded:** measure **actual request start counts** over the provider's quota window, including bursts and retries.
4. **Zero lost or duplicated data:** confirm input records == succeeded + failed + pending, checking record keys and reconciling against sequential calculations.
5. **Resilience to slow downstream:** artificially delay DB/API responses; inspect queues, memory, timeouts, cancellation, and rejections.
6. **Multi-instance safety:** scale instances up and down while verifying cluster-wide quotas stay intact.

Note that `Semaphore.availablePermits()` is an instantaneous snapshot that can change immediately on other threads; useful for diagnostics, not a substitute for tracking active in-flight calls.

## 11. Practice Exercises

**Exercise 1 — DB access cap:** Modify `LimitedExternalAccessExample` to run 100 tasks, thread pool 16, semaphore 4. Record peak concurrency, total output, and elapsed time. Then try semaphore values 1, 2, and 8 and explain the differences.

**Exercise 2 — Rate and concurrency:** Simulate an HTTP API allowing 5 requests/second and at most 2 concurrent requests. Combine a rate pacer with a semaphore; log request start timestamps, active in-flight counts, permit wait times, and errors. Also test when responses slow down.

**Exercise 3 — Overload and retries:** Set executor queue capacity to 10 and rapidly submit 1,000 tasks; compare `CallerRunsPolicy` against explicit rejection. Make 20% of simulated calls fail transiently, add up to 2 retries with jitter, and verify retries still obey the limits.

**Exercise 4 — Multi-instance:** Simulate 3 instances, each owning a local limiter. Compute cluster-wide throughput and adjust settings to respect a shared 30 requests/second limit on one API key. Explain what breaks if a 4th instance spins up without redistributing quotas.

## Summary

In asynchronous data pipelines, **thread pools** schedule tasks, **semaphores** cap active resource calls, **rate limiters** pace request starts, **connection pools** manage physical connections, and **bounded queues / backpressure** control pending work. Timeouts, bounded retries, idempotency, metrics, and cancellation keep data accurate when external DBs or APIs slow down, fail, or overload.

When scaling from a single-JVM batch to streaming or distributed execution, design limits around **actual resource boundaries**: per instance, per DB, per API key, and cluster-wide. Only with explicit budgets and metric verification does higher concurrency yield stable throughput.
