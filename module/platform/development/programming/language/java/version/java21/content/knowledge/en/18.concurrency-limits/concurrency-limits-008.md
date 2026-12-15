# Handling Overload and Recovering When Dependencies Slow Down

In a Java 21 application, one slow dependency can cause requests to pile up, threads to wait long periods, connection pools to exhaust, and response times across the whole system to rise. When the dependency recovers, accumulated work can also create another load spike. Therefore, handling overload requires combining accepted-work limits, concurrency limits, timeouts, task cancellation, controlled retries, and recovery mechanisms.

Virtual threads help process many blocking tasks with low thread overhead, but they do not automatically provide backpressure or cap load on databases, HTTP services, message brokers, or external systems. Applications must enforce limits at resource boundaries and decide explicitly what happens when capacity runs out.

## 1. How do overload and slow dependencies develop?

Suppose an API receives requests and each request must call a payment service. When the payment service responds slower than normal, each request holds resources longer. Within the same time window, the number of waiting requests increases.

A common sequence of events:

1. A dependency slows down or starts timing out.
2. Application requests hold virtual threads, connections, buffers, and processing state longer.
3. New requests continue arriving and spawning more tasks.
4. Waiting tasks exceed the capacity of the dependency or connection pool.
5. Latency climbs, timeouts cascade across layers, and retries can add further load.
6. When the dependency recovers, queued work can trigger continued overload.

Visualized:

~~~text
Incoming request
    |
    v
Application accepts task
    |
    v
Admission / concurrency limit
    |
    v
Slow dependency
    |
    +---- capacity available ----> process and return result
    |
    +---- capacity exhausted ----> bounded wait or early rejection
    |
    v
Timeout / circuit breaker / fallback
    |
    v
Return controlled result and release resources
~~~

The goal is not to make a slow dependency fast. The goal is to keep the load sent to the dependency within tolerable limits, stop failures from spreading, and give the system a chance to recover.

## 2. Distinguishing concurrency limit, rate limit, and backpressure

These three mechanisms solve related but distinct problems:

| Mechanism | What does it limit? | Example |
|---|---|---|
| Concurrency limit | Number of operations occurring simultaneously | At most 30 requests awaiting responses from the payment service |
| Rate limit | Number of operations allowed to start in a time window | At most 100 requests per second |
| Backpressure / admission control | Rate or volume of work admitted into the system when downstream falls behind | Pause consumption, throttle emission, or reject new requests |

A semaphore is normally used to bound concurrency. It does not limit requests per second. A rate limiter can control the request start rate, yet does not necessarily bound how many requests are concurrently waiting for responses. A bounded queue helps cap queued work, yet still needs worker limits.

Real systems usually coordinate these mechanisms. For example, rate limits protect an external service's quota; semaphores cap concurrent requests; admission control rejects new work when queues or the system are overloaded.

## 3. Setting timeouts at every I/O boundary

Without timeouts, a task can wait on a dependency indefinitely, tying up resources and reducing capacity for other requests. Set explicit timeouts for every potentially blocking operation:

- Connection establishment timeout.
- Response or read wait timeout.
- Connection acquisition timeout from a connection pool.
- Database query timeout or transaction timeout.
- Overall request or workflow timeout.

Java 21 HttpClient supports timeouts when building the client and per HttpRequest:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://payments.example/api/status"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
);
~~~

connectTimeout bounds connection setup time; HttpRequest.timeout sets the deadline for the request. The application must still define how to handle IOException, HttpTimeoutException, and HTTP errors from the dependency.

With JDBC, use the driver and pool timeout mechanisms available—such as Statement query timeout, Connection network timeout, or connection acquisition timeout. Exact behavior depends on the driver and database; verify against the documentation for the deployed implementation.

Timeouts should reflect latency targets and remaining request time. Overly long timeouts tie up resources too long; overly short ones abort valid requests and trigger unnecessary retries.

## 4. Using an overall deadline to avoid stacked timeouts

If a request calls multiple dependencies sequentially, setting independent timeouts at each layer without checking elapsed time can push total duration past the request's SLA.

For example, a request has a 2-second deadline. If layer A waits up to 2 seconds and then layer B waits another 2 seconds, total time can exceed 4 seconds before even counting internal processing.

Instead, create an overall deadline and calculate remaining time before each operation:

~~~java
import java.time.Duration;
import java.time.Instant;

Instant deadline = Instant.now().plusSeconds(2);

Duration remainingTime(Instant deadline) {
    Duration remaining = Duration.between(Instant.now(), deadline);
    if (remaining.isNegative() || remaining.isZero()) {
        throw new java.util.concurrent.CancellationException(
                "Request deadline exceeded");
    }
    return remaining;
}
~~~

When calling the next dependency, use the remaining time as the timeout for that call. Never reset the full time budget at every layer.

In distributed systems, propagate deadlines across layers using a consistent format and contract. Upon receiving a request whose deadline has nearly expired, the application can skip work that can no longer finish on time instead of wasting resources.

A monotonic clock like System.nanoTime() is best for measuring durations within the same process because it is unaffected by system time adjustments. Instant is useful for representing a deadline timestamp that can be transmitted or logged. When only local timeouts are needed, compute elapsed time with nanoTime().

## 5. Limiting concurrency with Semaphore

Semaphore lets you cap how many tasks enter a resource region simultaneously. For example, allowing at most 20 concurrent calls to a dependency:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore dependencySlots = new Semaphore(20);

String callDependency() throws Exception {
    if (!dependencySlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new DependencyOverloadedException(
                "Dependency concurrency limit reached");
    }

    try {
        return invokeRemoteService();
    } finally {
        dependencySlots.release();
    }
}
~~~

tryAcquire(timeout, unit) waits for a permit for a bounded period. If no permit is obtained in time, the application can reject early, return a retryable error, or apply a suitable fallback. finally ensures the permit is returned when the operation completes or throws an exception.

Do not call release() if the task did not acquire a permit. Place tryAcquire before the try-finally block as shown so a task only releases permits it actually owns.

### Semaphore and virtual threads

When using a virtual-thread-per-task executor, many virtual threads may be created while only a subset are allowed to call the dependency concurrently. Other tasks may wait for permits:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (Request request : requests) {
        executor.submit(() -> {
            if (!dependencySlots.tryAcquire()) {
                recordRejectedRequest(request);
                return;
            }

            try {
                processWithDependency(request);
            } finally {
                dependencySlots.release();
            }
        });
    }
}
~~~

The example uses non-blocking tryAcquire(): tasks failing to obtain a permit follow the rejection policy. This avoids creating a long line of virtual threads waiting on the same dependency.

If using acquire() or tryAcquire(timeout) inside each virtual thread, waiting threads generally cost less than blocked platform threads, yet the number of virtual threads and request states can still grow huge. Thus, capping concurrency at the dependency alone is insufficient if the application still accepts and retains an unbounded number of waiting tasks. Add admission control at ingress.

## 6. Admission control and load shedding

Admission control decides whether to accept additional work before creating or queuing too many tasks. When the system nears capacity, the application can:

- Reject new requests with an appropriate overload response.
- Bound waiting requests using a queue with explicit capacity.
- Pause accepting new messages or throttle consumer rates.
- Prioritize critical requests and drop lower-priority work.
- Return cached or fallback results when permitted by business logic.

Load shedding means proactively discarding part of the load when all requests cannot be processed safely. Rejecting early is usually better than accepting every request and letting it wait until timeout, because waiting requests still occupy memory and may hold other resources.

For example, a semaphore at the work-admission boundary can limit how many requests enter processing:

~~~java
Semaphore requestSlots = new Semaphore(200);

Response handle(Request request) {
    if (!requestSlots.tryAcquire()) {
        return Response.overloaded();
    }

    try {
        return process(request);
    } finally {
        requestSlots.release();
    }
}
~~~

In this example, at most 200 requests hold slots in the processing scope simultaneously. In real web applications, place the semaphore at the exact layer matching request lifecycle and ensure the permit is released once handling finishes, even if the request is canceled or fails.

A single semaphore does not replace queue size limits, body/request size limits, or rate limits. Choose an admission point early enough to reject before spawning excessive extra work.

## 7. Bulkhead: isolating dependencies and work groups

Bulkhead is the principle of dividing resources into independent compartments so one dependency's failure does not consume the entire application's capacity.

For instance, a slow payment service should not consume all permits meant for the inventory service. Use dedicated semaphores per dependency:

~~~java
Semaphore paymentSlots = new Semaphore(20);
Semaphore inventorySlots = new Semaphore(50);
Semaphore profileSlots = new Semaphore(100);
~~~

Each call uses only its corresponding dependency's slots. When payments slow down, payment requests can be throttled or rejected without taking away inventory or profile slots.

Avoid sharing one global semaphore across all dependencies if their latencies and capacities differ. Size limits around each system's quota, connection pool, throughput, and SLA.

Bulkheads can be implemented via semaphores, dedicated executors, separate connection pools, or equivalent isolation boundaries. With virtual threads, you usually do not need a large platform thread pool just to have one thread per request; isolate the resources that are truly bounded.

## 8. Circuit breaker to stop hammering a failing dependency

A circuit breaker tracks dependency call outcomes and temporarily stops sending requests when failure or timeout rates cross a threshold. The common model has three states:

| State | Behavior |
|---|---|
| Closed | Allows requests through and records outcomes |
| Open | Fails fast or uses fallback without calling the dependency |
| Half-open | Lets a small number of probe requests through to check if the dependency recovered |

State flow:

~~~text
      errors/timeouts exceed threshold
Closed ------------------------------> Open
  ^                                     |
  |                                     | wait duration elapses
  |                                     v
  +------------ success ------------ Half-open
                  |
                  +--- still failing --> Open
~~~

A circuit breaker differs from a timeout. A timeout stops waiting on a single slow call; a circuit breaker stops the application from sending repeated calls when a dependency shows signs of failure.

Java 21 does not include a standard CircuitBreaker API in the JDK. You can implement a state machine tailored to your needs or use a resilience library supported by the project. When using a library, verify its version, failure-rate calculation, sliding window, half-open probe count, and timeout integration.

Do not trip a circuit over isolated errors unrelated to the dependency, such as request validation failures. Classify errors: timeouts, connection failures, and certain server status codes indicate dependency errors; invalid inputs or business-rule errors generally should not count toward the circuit breaker's failure rate.

## 9. Controlled retries, backoff, and jitter

Retries can overcome transient errors, but retrying too quickly or too often can overload a slow dependency further. If every request retries multiple times, total calls can multiply exponentially across layers.

A safe retry policy requires:

- Retrying only likely transient errors, such as specific connection errors or server responses.
- Retrying only operations safe to repeat; for writes, require idempotency keys or duplicate-write guards.
- Bounding attempt count and total retry duration.
- Using exponential backoff to progressively lengthen pauses.
- Adding jitter so clients do not retry simultaneously in lockstep.
- Honoring the overall deadline and any retry guidance from the dependency.

Example computing retry delay with exponential backoff and jitter:

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

Duration retryDelay(int attempt) {
    long baseMillis = 100;
    long maxMillis = 2_000;

    int exponent = Math.max(0, Math.min(attempt, 5));
    long cap = Math.min(maxMillis, baseMillis << exponent);

    long delay = ThreadLocalRandom.current()
            .nextLong(cap / 2 + 1, cap + 1);

    return Duration.ofMillis(delay);
}
~~~

This illustrates delay calculation; the retry loop must still check the deadline, attempt limit, exception type, and circuit breaker state. Do not retry authentication failures, validation failures, or non-idempotent operations without proper protection.

If the dependency returns Retry-After, factor that value into the retry policy. Do not let each layer retry independently without a shared budget, or one request can multiply attempts across layers.

## 10. Fallbacks and graceful degradation

When a dependency is slow or unavailable, some features can return alternative results to keep the rest of the application working.

Examples:

- Returning cached data still valid under business rules.
- Hiding optional sections instead of breaking an entire page.
- Returning an in-progress status or approximate result when acceptable to the product.
- Placing non-urgent work into a durable queue for later processing.
- Failing a feature directly tied to the dependency if no safe fallback exists.

Fallbacks must be explicit about data freshness and accuracy. Never present stale data as up-to-date if doing so causes business errors. For payments, inventory, or access permissions, arbitrary fallbacks can pose greater risk than returning an error.

Graceful degradation means reducing functionality in a controlled way during a component failure while keeping independent features operational.

## 11. Combining timeouts, bulkheads, circuit breakers, and retries

Mechanisms should be ordered into a coherent policy. One reference flow:

1. Admission control decides whether the request is accepted.
2. Overall deadline determines maximum remaining time.
3. Circuit breaker checks whether to call the dependency or fail fast.
4. Bulkhead/semaphore limits concurrent calls.
5. Timeout bounds wait time for each individual call.
6. Retries execute only for transient errors, safe operations, and remaining deadline budget.
7. Fallback or controlled error is returned when execution cannot continue.

A key design point is that waiting for a permit also consumes the deadline. Do not wait long on a semaphore and then start the dependency call with a full timeout as if the request just began. Subtract elapsed time from the remaining deadline.

No single ordering fits every system. For instance, circuit breakers are often checked before waiting on a permit to avoid holding slots while the circuit is open; some architectures recheck state right before actually calling the dependency. Arrange steps around your resource boundaries and latency goals.

## 12. Example coordinating concurrency limits and timeouts

The example below illustrates a dependency with capped concurrent calls, a short permit wait time, and an HTTP request timeout:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

class DependencyClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

    private final Semaphore slots = new Semaphore(20);

    String fetchStatus() throws Exception {
        if (!slots.tryAcquire(50, TimeUnit.MILLISECONDS)) {
            throw new DependencyOverloadedException();
        }

        try {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create("https://service.example/status"))
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
            );

            if (response.statusCode() >= 500) {
                throw new IOException("Dependency server error");
            }

            return response.body();
        } finally {
            slots.release();
        }
    }
}
~~~

This example enforces:

- At most 20 calls holding permits concurrently.
- Tasks wait at most 50 ms for a permit.
- Connection timeout of 1 second.
- Request timeout of 2 seconds.
- Permits always returned when calls succeed or throw errors.

DependencyOverloadedException here is an application-defined exception signaling a slot could not be acquired in time. In real applications, add status-code classification, timeout handling, overall deadlines, circuit breakers, and fallbacks per the API contract. Also consider admission limits at the request-receiving layer to avoid spawning too many virtual threads just to wait on permits.

## 13. Observing and identifying bottlenecks

Concurrency limits cannot be tuned by guesswork. Monitor both the application and its dependencies.

Useful metrics:

| Metric | What to watch |
|---|---|
| Request rate | Incoming vs. accepted requests per second |
| In-flight requests | Requests currently executing concurrently |
| Permit utilization | Permits in use and permit acquisition wait times |
| Queue depth | Waiting tasks if the system uses queues |
| Latency percentiles | p50, p95, p99, and timeout rate |
| Error rate | Connection errors, timeouts, HTTP 5xx, and business errors |
| Retry count | Retries per request and overall retry rate |
| Circuit state | Time circuit spends closed/open/half-open |
| Dependency capacity | Connection pool, quota, CPU, and throughput of the dependency |
| Resource usage | Heap, allocations, sockets, file descriptors, and virtual thread count |

When a dependency slows down, identify whether the bottleneck lies in the network, connection pool, database, locks, CPU, or the remote service itself. Increasing virtual threads or semaphore limits without pinpointing the bottleneck can make matters worse.

## 14. Recovery workflow after overload

When a dependency begins recovering, do not immediately unleash all accumulated load back onto it. Recover in stages:

1. Reject or reduce admission during the outage phase.
2. Let the circuit breaker enter half-open and send only a small number of probes.
3. Verify the dependency returns stable responses and latency is within limits.
4. Gradually increase concurrency or admission rate if the system supports dynamic tuning.
5. Keep retry budgets low early on to avoid triggering a second load wave.
6. Monitor queue depth, error rate, latency, and connection pools.
7. Restore full capacity only after metrics stay stable for an appropriate period.

With message brokers, tune consumer concurrency or poll rate to match processing capacity and backlog size. If a queue grew too large, apply priority policies, message expiration, or drop stale work rather than trying to process everything regardless of deadlines.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Simply adding virtual threads when a dependency slows | Waiting tasks and memory pressure grow | Bound admission and concurrency |
| Missing timeouts | Tasks hold resources too long | Set timeouts per I/O call and an overall deadline |
| Using a semaphore with unbounded waiting | Forms an unbounded queue of virtual threads | Use tryAcquire or timeouts and reject early |
| Immediate retries | Triggers retry storms and overloads the dependency further | Backoff, jitter, retry budgets |
| Retrying all error types | Repeats business errors or unsafe operations | Classify errors and enforce idempotency |
| No dependency isolation | One slow dependency exhausts capacity for others | Separate bulkheads per dependency |
| Fallbacks ignoring data freshness | Returns stale or wrong results causing business errors | Set freshness policies and fall back only when safe |
| Opening circuit without recovery probes | Dependency recovers yet application keeps rejecting | Half-open state with bounded probes |
| Restoring full load all at once | Dependency gets overloaded again | Ramp load gradually while monitoring metrics |

## Conclusion

Handling overload and recovering from slow dependencies requires multiple layers of defense. Java 21 provides virtual threads and useful concurrency APIs, yet applications must still actively manage admission, concurrency, timeouts, cancellation, and task lifecycles. Semaphores/bulkheads bound shared resources; circuit breakers stop hammering failing dependencies; retries with backoff and jitter apply only to transient errors and safe operations; fallbacks enable controlled degradation. Monitor latency, error rates, queue depth, and dependency capacity to tune load and recover incrementally.

## References

- [Java SE 21 API — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 21 API — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
