# Rate Limits, Bulkheads, and Bounding External Service Calls

When a Java 21 application calls a database, HTTP API, or external service, two different quantities must be controlled: **the rate at which requests start** and **the number of requests running concurrently**. Rate limits control speed; bulkheads bound resources or concurrent work so one slow downstream does not exhaust the entire system.

These two mechanisms complement each other. A rate limit might allow 100 requests per second, yet if each request takes several seconds, in-flight requests can still pile up. Conversely, a semaphore allowing only 20 concurrent requests does not cap request rate if calls finish very quickly. When integrating with external services, you typically need rate limits, concurrency limits, timeouts, queue bounds, and an appropriate retry policy together.

## 1. Distinguishing rate limit from concurrency limit

**Rate limit** caps how many calls are accepted over a period of time—for example, 50 requests/second or 2,000 requests/minute per API key. Its goal is usually to comply with provider quotas, protect services from large bursts, or fairly allocate resources among tenants.

**Concurrency limit** caps how many calls are executing at the same moment—for example, allowing at most 20 concurrent queries to a database or at most 8 requests awaiting responses from a partner service.

| Mechanism | Limit | Question answered | Example |
|---|---|---|---|
| Rate limit | Number of starts over time | How many calls are allowed per second/minute? | At most 100 requests/second/API key |
| Concurrency limit | Number of in-flight tasks | How many calls can be active at once? | At most 20 running requests |
| Bulkhead | Dedicated resource allocation for a group of work | How much resource can a slow/failing downstream consume? | Pool of 8 workers and queue of 100 tasks for service X |
| Queue limit | Number of tasks allowed to wait | When workers are full, how many tasks are held? | At most 100 queued tasks before rejecting |

A rate limit does not replace a bulkhead and vice versa. A low request rate can still hold connections for a long time; a high concurrency limit can still allow large request bursts.

## 2. Why do external service calls need limits?

Suppose an application has many virtual threads and every request calls the same payment service. If that service can only handle 30 concurrent requests stably, letting thousands of tasks call it together creates queuing, timeouts, and cascading retries.

Common risks:

- **Exceeded quota:** providers limit requests/second or requests/day; sending too many yields 429 errors or quota blocks.
- **Downstream overload:** requests arrive faster than processing capacity, driving up latency and in-flight counts.
- **Local resource exhaustion:** connection pools, worker threads, file descriptors, or memory get tied up by waiting calls.
- **Cascading failures:** one slow service ties up application requests, starving other endpoints of resources.
- **Retry storms:** many timed-out requests retry simultaneously, sending extra load to an already overloaded downstream.

Rate limits and bulkheads establish protective boundaries around each dependency. Each service can have its own quota and concurrency limit tailored to its capacity and the provider's contract.

## 3. Rate limiting with token bucket

A common algorithm is the **token bucket**. A bucket has a maximum capacity and is refilled with tokens at a fixed rate. Each request must acquire a token before being allowed to proceed:

- A bucket with capacity 10 allows a burst of up to 10 requests when full.
- A refill rate of 5 tokens/second adds an average of 5 call permissions per second after a burst.
- If no token remains, the request is rejected or must wait according to application policy.

Token bucket allows short bursts while controlling average rate. This differs from a simple fixed window, where requests can cluster on both sides of a window boundary and create a large burst.

Illustrative single-JVM rate limiter example:

```java
final class TokenBucketRateLimiter {
    private final double capacity;
    private final double tokensPerNano;

    private double tokens;
    private long lastRefillNanos;

    TokenBucketRateLimiter(int capacity, double refillPerSecond) {
        if (capacity <= 0 || !Double.isFinite(refillPerSecond)
                || refillPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid rate limit configuration");
        }

        this.capacity = capacity;
        this.tokensPerNano = refillPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    synchronized boolean tryAcquire() {
        long now = System.nanoTime();
        long elapsed = now - lastRefillNanos;

        if (elapsed > 0) {
            tokens = Math.min(capacity, tokens + elapsed * tokensPerNano);
            lastRefillNanos = now;
        }

        if (tokens < 1.0) {
            return false;
        }

        tokens -= 1.0;
        return true;
    }
}
```

Usage:

```java
TokenBucketRateLimiter limiter = new TokenBucketRateLimiter(10, 5.0);

if (!limiter.tryAcquire()) {
    throw new RateLimitExceededException("Request rate exceeded");
}

callExternalService();
```

The example above uses `synchronized` to protect bucket state within one JVM. `System.nanoTime()` is suitable for measuring elapsed time because it is unaffected by system clock adjustments. This code illustrates the algorithm; production systems should typically use a battle-tested rate-limiter library or gateway APIs, especially when multiple buckets, dynamic quotas, metrics, and multi-instance distribution are needed.

## 4. Common rate-limiting algorithms

| Algorithm | How it works | Pros | Considerations |
|---|---|---|---|
| Fixed window counter | Counts requests in fixed time windows | Simple, low memory | Can allow bursts across two adjacent window boundaries |
| Sliding window log | Stores request timestamps and evicts expired ones | Accurate sliding-window control | High memory usage under heavy request volume |
| Sliding window counter | Combines current and previous window counters | Lighter than log, reduces boundary bursts | Weighted approximation |
| Token bucket | Tokens refill over time; requests consume tokens | Allows bounded bursts and controls average rate | Must pick suitable capacity and refill rate |
| Leaky bucket | Processes requests at a steady outflow rate, often via a queue | Smooths outbound rate | Queue must be bounded; full-queue behavior must be defined |

No single algorithm is best for every case. If a provider allows short bursts while capping average rate, token bucket is usually easy to model. If a steady outbound cadence is needed, consider leaky bucket or a scheduled queue.

## 5. Bulkhead with Semaphore

The bulkhead pattern takes inspiration from watertight compartments on a ship: damage in one compartment does not sink the entire vessel. In applications, each dependency or work group can have its own concurrency limit so a slow downstream does not consume all resources serving other dependencies.

`Semaphore` is a simple way to cap concurrent calls:

```java
import java.util.concurrent.Semaphore;

final class PaymentClient {
    private final Semaphore permits = new Semaphore(20);

    PaymentResult charge(PaymentRequest request) {
        if (!permits.tryAcquire()) {
            throw new BulkheadFullException("Payment service is busy");
        }

        try {
            return callPaymentProvider(request);
        } finally {
            permits.release();
        }
    }

    private PaymentResult callPaymentProvider(PaymentRequest request) {
        // Call synchronous HTTP API or blocking SDK.
        return new PaymentResult();
    }
}
```

`tryAcquire()` rejects immediately when permits are exhausted, fitting fail-fast behavior. `finally` ensures the permit is returned whether the call succeeds or throws an exception. Forgetting to release shrinks available permits and can permanently lock the bulkhead.

If you want to wait a short time for a permit, use `tryAcquire(timeout, unit)`. Only wait this way on a worker thread or virtual thread, never blocking an event loop. On timeout, handle it as overload or timeout per the API contract.

Semaphore limits the number of calls holding permits, not the start rate. If calls complete very quickly, the application can still send thousands of requests per second through 20 permits.

## 6. Bulkhead using a dedicated executor and bounded queue

Another kind of bulkhead dedicates an executor to a dependency. The thread pool bounds running tasks; a bounded queue bounds waiting tasks:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadFactory factory = Thread.ofPlatform()
        .name("partner-api-", 0)
        .factory();

ThreadPoolExecutor partnerExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        factory,
        new ThreadPoolExecutor.AbortPolicy());
```

With this configuration, at most 8 tasks run on the executor and at most 100 tasks wait in the queue. When both the pool and queue are full, `execute`/`submit` rejects tasks with `RejectedExecutionException`.

Do not use `CallerRunsPolicy` if the executor may be submitted to from an event loop: under overload, that policy can run blocking work directly on the calling thread and stall the event loop. An unbounded queue is also not an effective bulkhead because waiting tasks and memory can grow indefinitely.

A dedicated executor works well when both worker threads and queuing need isolation. A semaphore works well when you already have an executor or virtual threads and only need to bound concurrent calls to a dependency.

## 7. Combining rate limit and bulkhead

When calling an external service, both mechanisms are often needed. The example below executes the call only if both a concurrency permit and a rate-limit token are available:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

final class DownstreamGuard {
    private final Semaphore inFlight = new Semaphore(20);
    private final TokenBucketRateLimiter rateLimiter =
            new TokenBucketRateLimiter(10, 5.0);

    <T> T call(Callable<T> operation) throws Exception {
        if (!inFlight.tryAcquire()) {
            throw new BulkheadFullException("Too many concurrent calls");
        }

        try {
            if (!rateLimiter.tryAcquire()) {
                throw new RateLimitExceededException("Call rate exceeded");
            }

            return operation.call();
        } finally {
            inFlight.release();
        }
    }
}
```

In this example, the concurrency permit is acquired first and always released in `finally`. If the bucket is out of tokens, the call is not executed and the semaphore permit is released immediately. A token is consumed only when the request passes both checks and is about to call downstream.

`TokenBucketRateLimiter`, `BulkheadFullException`, and `RateLimitExceededException` are example classes already described or to be defined in the application. `operation.call()` may block, so only invoke `DownstreamGuard.call(...)` on a suitable worker/virtual thread, never directly on an event loop.

## 8. Usage with Virtual Threads in Java 21

Virtual threads let you create one virtual thread per task without needing one platform thread per wait. However, they do not increase a downstream's quota or processing capacity.

For instance, an application can run each request on a virtual thread while still limiting concurrent payment calls with a semaphore:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService requestExecutor = Executors.newVirtualThreadPerTaskExecutor();

Future<PaymentResult> future = requestExecutor.submit(() ->
        paymentClient.charge(request));
```

In this example, `paymentClient.charge(...)` should apply the bulkhead and rate limiter from previous sections. The virtual-thread executor should be managed with the application lifecycle and closed on shutdown, not created and closed for every request.

If using `Semaphore.acquire()` to wait for a permit inside a virtual thread, waiting can unmount the virtual thread from its carrier where supported by the JVM. Still, never use blocking acquire on an event loop. If you do not want to hold requests waiting, use `tryAcquire()` to reject early and return an overload response.

Do not create a fixed-size virtual-thread pool to limit a downstream; the standard pattern is virtual-thread-per-task combined with a semaphore or limits at the connection pool/API client. Virtual thread count can be large, while external resources still require explicit bounds.

## 9. Limiting per tenant, API key, or endpoint

Rate limits can be applied at several scopes:

- **Global:** caps total requests from the entire application to a service.
- **Per tenant/API key:** each customer or API key gets its own quota.
- **Per user/IP:** caps by user or source address, when that identity is trustworthy.
- **Per endpoint/operation:** expensive operations such as generating reports or submitting payments have lower quotas than normal reads.

Do not share a single bucket across all tenants if the contract requires fairness among customers. Conversely, creating unbounded buckets keyed by client-supplied values can cause memory growth if clients send arbitrary keys. Authenticate identities, bound cardinality, set expiration policies, and evict inactive buckets.

If the application runs multiple instances, an in-memory rate limiter per JVM only enforces limits locally. For example, 5 instances each allowing 100 requests/second can permit nearly 500 requests/second in total. If a quota is global, use a shared coordinator such as an API gateway or a data store supporting atomic updates; do not simply replicate the same local config on every node.

## 10. Handling rate-limit or bulkhead rejections

Rejection behavior must be explicit and observable:

- For client-facing APIs, quota exhaustion usually maps to HTTP `429 Too Many Requests`; return `Retry-After` if an appropriate retry time is known.
- If the service cannot accept work because it is overloaded or its bulkhead is full, HTTP `503 Service Unavailable` is usually more appropriate.
- For internal calls, throw a domain-specific exception so the calling layer can decide to fall back, re-queue, or return an error.
- Never silently drop requests if the contract expects a result; if a drop policy exists, make it explicit in the protocol and metrics.

Do not retry immediately upon receiving 429 or 503. Retries should use exponential backoff, jitter, a max attempt count, and an overall deadline. Respect `Retry-After` when returned by the provider. For operations with side effects such as payments or order creation, ensure idempotency keys or duplicate-execution guards before retrying.

## 11. Timeouts, permits, and call lifecycles

Request timeouts and concurrency limits must be coordinated. Once a semaphore permit is acquired, hold it until the downstream call actually finishes or is confirmed canceled. Do not release the permit immediately upon caller timeout if background work is still running; doing so lets the application launch new calls while old calls still occupy downstream, exceeding the real limit.

Set timeouts on the HTTP client, JDBC driver, or SDK performing I/O. `Future.get(timeout, unit)` only bounds how long the caller waits; it does not guarantee the external request stopped. Cancellation may only be cooperative depending on the API.

When retrying, do not hold a permit during backoff sleeps. Release the permit after an attempt finishes, wait per the retry policy outside the permit-held region, then acquire a fresh permit and token for the next attempt. Each attempt actually sent downstream generally must consume rate-limit quota.

## 12. Choosing limits based on latency and throughput

Little's Law helps estimate average in-flight requests under steady state:

\[
N = \lambda \times W
\]

Where `N` is the average number of requests in the system, `λ` is throughput (requests/second), and `W` is average latency (seconds). For example, if downstream completes 40 requests/second with an average latency of 0.5 seconds, the average in-flight requests is approximately:

\[
N = 40 \times 0.5 = 20
\]

The figure 20 is an average estimate, not a default safe concurrency limit. Account for bursts, p95/p99 latency, connection limits, timeouts, headroom, and downstream recovery capacity. Start with conservative limits, then load test and tune from real measurements.

## 13. Metrics to monitor

To verify whether limits work properly or are overly tight, monitor:

- Allowed and rejected request counts from the rate limiter per quota scope.
- Remaining tokens in token buckets or expected wait times if exposed by the library.
- Active in-flight calls and remaining semaphore permits.
- Running task count, queue depth, and executor rejection count.
- Downstream p50/p95/p99 latency, throughput, timeout rate, and error rate.
- Retry count, total backoff duration, and post-retry outcomes.
- Connection pool utilization, CPU, heap, and network socket counts.

Avoid labeling metrics with high-cardinality tenant IDs or API keys unless the monitoring backend is designed for it. Aggregate by tenant tier, endpoint, or quota tier, and record detailed identifiers in controlled logs/traces.

## 14. Common errors and fixes

| Error | Consequence | Fix |
|---|---|---|
| Rate limit only, no in-flight cap | Slow requests pile up and hold resources | Add a semaphore or dedicated bulkhead per dependency |
| Semaphore only, no rate limit | Fast bursts can still exceed provider quota | Add a rate limiter matching the quota |
| Forgetting `semaphore.release()` | Permits leak after errors and bulkhead locks up | Put release in `finally` after successful acquire |
| Using an unbounded queue | Queue, memory, and latency grow when downstream slows | Use bounded queues and controlled load rejection |
| Using `CallerRunsPolicy` from an event loop | Blocking tasks can run on the event loop | Use a rejection policy that does not run tasks on the caller |
| Per-JVM rate limiting for a global quota | Aggregate traffic across instances exceeds quota | Use a gateway or distributed coordinator with atomic updates |
| Retrying immediately after 429/503 | Adds load while service is already overloaded | Use backoff, jitter, retry budgets, and respect `Retry-After` |
| Releasing permit on caller timeout while request still runs | Actual calls exceed concurrency limit | Hold permit until downstream operation actually completes/cancels |
| Blocking acquire on an event loop | Event loop stalls waiting for permits | Use fail-fast or offload waiting to worker/virtual threads |
| Creating unbounded buckets for arbitrary keys | Memory and cardinality grow without bound | Validate keys, cap bucket count, and evict stale state |

## 15. External service integration checklist

- Identify the provider's per-second/minute/day quotas and enforcement scopes.
- Set separate rate limits for global, tenant, API key, or endpoint scopes per contract.
- Set concurrency limits aligned with downstream capacity and connection pools.
- Use token bucket or another algorithm matching burst and average-rate needs.
- Use semaphores or bulkhead executors to isolate each dependency's resources.
- Use bounded queues and explicit rejection policies; avoid `CallerRunsPolicy` on event loops.
- Configure timeouts on I/O APIs and an overall request deadline.
- Release permits only when calls truly finish or are canceled; do not let caller timeouts skew in-flight counts.
- Retry with backoff, jitter, attempt limits, and idempotency for side-effecting calls.
- For multi-instance deployments, identify local vs. global quotas and pick matching coordination.
- Monitor rate, in-flight, queue, rejections, latency, timeouts, retries, and downstream errors.
- Load test with bursts and slow downstreams to confirm controlled load rejection.

Rate limits control speed, bulkheads control resource consumption, and concurrency limits cap running calls. Combining them with bounded queues, timeouts, and bounded retries helps Java 21 applications protect external services and prevent one slow dependency from destabilizing the whole system.
