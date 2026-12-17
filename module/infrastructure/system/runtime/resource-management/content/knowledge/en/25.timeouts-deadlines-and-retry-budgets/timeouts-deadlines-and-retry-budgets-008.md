# Retries Bounded by Count, Time, and Resources

Retries help an operation survive transient failures such as network resets, brief service overload, or database failover. Yet every retry also consumes CPU, threads, sockets, connections, buffers, and dependency capacity. When a dependency is slow, unbounded retries add load precisely when the system is least able to bear it. One initial request can turn into multiple downstream requests, holding resources longer and spreading outages.

A safe retry policy must enforce at least three independent bounds:

1. **Count bound:** maximum total attempts and retries for a single operation.
2. **Time bound:** a single overall deadline covering queue wait, attempts, backoff, and cleanup.
3. **Resource bound:** shared retry budgets, concurrency, queue depth, bytes, and resources an attempt may hold.

These three bounds complement one another. Capping attempts does not stop one attempt from hanging too long. Deadlines do not stop thousands of requests from retrying concurrently. Retry tokens do not stop a request from holding a connection while waiting. Combine them with per-phase timeouts, idempotency, backoff, jitter, cancellation, and backpressure.

This lesson covers designing retries bounded by count, time, and resources; propagating deadlines across layers; releasing resources between attempts; and measuring retry impacts on JVMs, connection pools, and dependencies.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish attempts, retries, timeouts, and deadlines.
- Explicitly define whether `maxAttempts` includes the initial call.
- Bound elapsed time for an entire operation.
- Use a monotonic clock to compute in-process deadlines.
- Propagate remaining deadlines across service boundaries.
- Configure distinct timeouts for acquire, connect, request, read, and database queries.
- Classify retryable errors, permanent errors, and unknown outcomes.
- Retry only idempotent operations or operations protected by idempotency keys.
- Apply exponential backoff, jitter, and `Retry-After`.
- Design per-request retry budgets and shared service retry budgets.
- Bound retry concurrency, queue depth, tokens, and bytes.
- Identify retry amplification across multiple layers.
- Distinguish retries from circuit breakers, fallbacks, and hedging.
- Release connections, response bodies, transactions, and buffers before backoff.
- Handle cancellation, interruption, and timeouts without spawning runaway background tasks.
- Monitor retry rates, deadline exhaustion, resource pressure, and dependency health.
- Test retry storms, ambiguous outcomes, and recovery behavior.

## 1. Where do retries sit in an operation's lifecycle?

An operation may span multiple steps: waiting for admission, acquiring a connection, sending a request, reading a response, writing to a database, and acknowledging results. Retries can apply to a single step or the whole operation. Without clear scope, layers can nest retries and multiply call counts.

~~~mermaid
flowchart TD
    A[Receive operation] --> B[Create deadline and budgets]
    B --> C[Admission control]
    C --> D[Attempt]
    D --> E{Outcome}
    E -- Success --> F[Return result]
    E -- Permanent failure --> G[Fail]
    E -- Retryable --> H{Attempts, time and tokens remain?}
    H -- No --> G
    H -- Yes --> I[Release attempt resources]
    I --> J[Backoff with jitter]
    J --> K[Check deadline and cancellation]
    K --> D
~~~

An attempt is one execution of the operation at the layer managing retries. The initial call counts as an attempt.

For example, `maxAttempts = 3` means:

- Attempt 1: initial call.
- Attempt 2: first retry if attempt 1 fails per policy.
- Attempt 3: second retry if attempt 2 also fails.
- No fourth attempt.

If configuration specifies `maxRetries = 3`, total attempts are usually 4, though the contract must state this explicitly to avoid confusion.

### Retries are only for recoverable errors

Retries cannot fix bad input, missing permissions, invalid requests, or logic bugs. Before retrying, ask:

- Is the error likely transient?
- Does the dependency have a chance to recover within the deadline?
- Is the operation safe to re-execute?
- Could the prior attempt have already produced a side effect?
- Do enough attempts, time, and resource budget remain?

If any condition fails, retrying can make things worse.

## 2. All three bounds must be enforced together

| Budget | Question to answer | Example bound |
|---|---|---|
| Attempts | How many times may an operation be called? | Up to 3 attempts, including the initial call |
| Time | How much time does the operation have left? | 2-second overall deadline |
| Resources | Can the system still afford extra load? | Retry tokens, max in-flight retries, bounded queue |

### Why bounding count alone is insufficient

An operation has 3 attempts, each with a 30-second timeout and 10-second backoff. Total elapsed time can exceed 100 seconds. Under continuous traffic, such operations pin workers and contexts far too long.

### Why bounding time alone is insufficient

With a 10-second deadline, near-zero backoff, and a fast-failing dependency, a single request can fire hundreds of attempts in 10 seconds, burning CPU and network capacity.

### Why bounding retry tokens alone is insufficient

Tokens may remain while retries still open many concurrent connections, or thousands of queued requests keep holding buffers. You also need concurrency, queue, and byte budgets.

An operation may retry only when all three budgets permit it.

## 3. Count attempts and retries consistently

Pick one convention and use it consistently across code, metrics, logs, and configuration.

A clear convention:

- `maxAttempts`: total calls, including the initial attempt.
- `retryCount`: calls made after the initial attempt.
- `attemptNumber`: 1-based index.
- `attemptNumber = retryCount + 1`.

Example:

| `maxAttempts` | Initial attempt | Maximum retries |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 1 | 1 |
| 3 | 1 | 2 |
| 4 | 1 | 3 |

Never mix `maxAttempts = 3` and `maxRetries = 3` across layers. If a library takes `maxAttempts` while internal config uses `maxRetries`, convert in one single place.

### Do failures before sending the request count as an attempt?

This depends on your operation definition. Once an attempt is dispatched toward a dependency, it should usually count, even if it fails before receiving a response. If an error occurs at admission control before calling the dependency, you might not count it as a dependency attempt, yet it still consumes elapsed deadline.

Emit clear metrics:

- `operation_started`
- `attempt_started`
- `dependency_request_sent` (if measurable)
- `attempt_completed`
- `retry_scheduled`
- `retry_abandoned`

This prevents confusing retry budget consumption with requests that actually reached the backend.

## 4. Overall deadline vs. per-attempt timeout

A **timeout** bounds the wait of a single operation or phase.

A **deadline** is the final point in time by which the operation may continue. All phases and retries must share that same deadline.

Example of a request with a 2-second deadline:

- Worker wait: 100 ms.
- Connection acquire: 150 ms.
- Attempt 1: 500 ms.
- Backoff: 100 ms.
- Attempt 2: capped at remaining time.
- Cleanup and returning result: requires reserved headroom.

If each layer sets its own 2-second timeout, the total operation can stretch to many multiples of 2 seconds. Propagate the deadline downward so layers never restart the clock.

### Computing remaining time

Within a Java process, use `System.nanoTime()` to measure elapsed time and relative deadlines. `nanoTime()` is not calendar time; it measures intervals reliably and is unaffected by NTP or system clock changes.

~~~java
long deadlineNanos = System.nanoTime() + timeout.toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();
~~~

This is conceptual; production code must cap durations so addition does not overflow and treat `remaining <= 0` as expired. Never use `System.currentTimeMillis()` for elapsed durations because wall clocks can jump.

### Deadlines across service boundaries

Never send `System.nanoTime()` from one process to another because monotonic clocks only have meaning within their local process/host clock domain.

You can propagate:

- Remaining timeout budget, such as 750 ms.
- A wall-clock/epoch deadline with clock-skew handling.
- Framework-native deadline metadata, such as gRPC deadlines.

At each hop, compute the fresh remaining budget and subtract elapsed time. Forwarding an initial timeout and letting each service reset it allows total duration to overrun the caller's deadline.

## 5. Partitioning the deadline across phases

A request spends time in several places:

| Phase | Example timeout | Resources potentially held |
|---|---:|---|
| Admission/queue wait | 100 ms | Queue slot, request context |
| Connection pool acquire | 150 ms | Waiter, task context |
| DNS/connect/TLS | 300 ms | Socket, handshake buffer |
| Request write | 200 ms | Connection, outbound buffer |
| Response/read | 700 ms | Socket, response body |
| Database query | 500 ms | DB connection, transaction |
| Cleanup/ack | 100 ms | Delivery/context |

Numbers are illustrative. Never sum independent phase timeouts and assume the sum equals the deadline. Each phase receives `min(configuredPhaseTimeout, remainingDeadline - cleanupReserve)`.

### Place timeouts at the right layer

- Pool acquire timeout bounds waiting for a resource.
- Connect timeout bounds establishing connections.
- TLS handshake timeout bounds handshakes.
- Request timeout can bound the overall request per client contract.
- Read/idle timeout bounds silence intervals or read steps depending on the API.
- Query timeout bounds database statements per driver.
- Operation deadline bounds the whole business workflow.

An application-layer timeout does not automatically stop sockets, JDBC drivers, or remote servers. Implement cancellation and cleanup per library contracts.

### Reserve time for cleanup

Do not spend the entire deadline on the final call if you still must roll back, close response bodies, return connections, or send acknowledgements. Set aside a small cleanup margin sized to the workload and included inside the total deadline.

If remaining time cannot cover a useful attempt plus cleanup, stop retrying and return a deadline exceeded error.

## 6. Classify errors before retrying

A retry policy must classify outcomes rather than catching every exception indiscriminately.

| Category | Examples | Typical action |
|---|---|---|
| Permanent client error | Validation, malformed request, permission denied | Do not retry |
| Transient dependency error | Connection reset, temporary unavailable | May retry if idempotent |
| Overload/rate limit | 429, 503, or quota response | Backoff, honor `Retry-After` |
| Timeout/unknown outcome | Request timeout after sending | Retry only if safe against duplicates |
| Local capacity failure | Pool exhausted, executor rejected | Backpressure or fail fast; avoid adding load |
| Cancellation | Caller no longer wants result | Stop, do not retry |
| Deadline exceeded | Out of time | Stop, do not retry |
| Programming error | Null dereference, invariant bug | Do not retry automatically |

HTTP status codes are hints, not complete policies. A 500 might be transient or a logic bug; 409 may require conflict resolution; 401 might allow a single credential refresh if the contract defines it. Base classification on API contracts and specific error codes.

### Timeouts cannot tell if the operation failed remotely

A client can time out after the server committed side effects while the response was lost. Retrying then can execute the side effect a second time.

This is an ambiguous outcome. Handle it using idempotency keys, operation status lookups, or deduplicating protocols.

### Do not retry self-inflicted local capacity failures

If the application exhausted its connection pool, retrying connection acquisition creates more waiters. If an executor queue is full, retrying task submission to the same queue does not fix overload. Local saturation typically calls for admission control, load shedding, or reducing concurrency.

## 7. Idempotency determines whether retrying is safe

An idempotent operation can be executed multiple times while producing the same observable business effect as executing once under its contract.

Examples:

- `GET` reads are usually safe to retry if they trigger no side effects.
- `PUT` setting a resource to a fixed target state is typically idempotent.
- `DELETE` is usually idempotent in resulting state, though status codes may differ between first and subsequent calls.
- `POST` creating an order is usually not inherently idempotent if each call creates a new order.

Never infer idempotency from the HTTP verb alone. Verify the actual semantics of the endpoint.

### Idempotency keys

For side-effecting operations, the caller generates one stable key for a single business operation and attaches it to every attempt.

The server stores the key alongside the outcome or status in storage backed by a unique constraint. When the key arrives again:

- If already completed, return the stored result.
- If still in progress, return current status or let the caller wait per contract.
- If reused with a different payload, reject as a conflict.
- If unseen, begin execution and record the key atomically.

Never generate a new idempotency key for each retry; doing so defeats deduplication.

### Idempotency records must live long enough

Idempotency record retention must span the retry window, message redelivery window, and client retry horizon. Expiring records too early lets a late retry execute the side effect a second time.

## 8. Retry the entire transaction or just a statement?

When a database reports a deadlock or serialization failure, the transaction is usually already rolled back or invalidated. Retries should re-run the entire transaction under the same business idempotency key, never continue on the broken transaction.

~~~java
void executeWithTransactionRetry(
        DataSource dataSource,
        Command command,
        int maxAttempts) throws SQLException, InterruptedException {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException();
    }

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            executeTransactionOnce(dataSource, command);
            return;
        } catch (SQLException failure) {
            if (!isRetryableTransactionFailure(failure) || attempt == maxAttempts) {
                throw failure;
            }
            sleepWithBackoff(attempt);
        }
    }
}

void executeTransactionOnce(DataSource dataSource, Command command)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            applyBusinessChanges(connection, command);
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

In this example, `executeTransactionOnce` closes the connection on return or throw; the loop decides retries only after the connection scope closes. Classifier and backoff helpers must share the operation's deadline, retry budget, and idempotency key. Runtime errors must not be retried unless explicitly classified by policy and the operation is safe.

If a connection drops during `commit()`, the outcome may be uncertain: the DB may have committed while the client lost the acknowledgement. Idempotency/inbox records or status queries by operation key are required before reapplying side effects.

## 9. Exponential backoff

Immediate retries can create a hot loop. Exponential backoff widens the wait after each failure:

\[
cap_n = \min(maxDelay,\ initialDelay \times multiplier^{n-1})
\]

Example with `initialDelay = 100 ms`, `multiplier = 2`, and `maxDelay = 2 s`:

| Retry index | Delay cap |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 | 2,000 ms |
| 7 | 2,000 ms |

The delay cap is not the execution time of an attempt. Total operation time still includes queue wait, each attempt, backoff, and cleanup.

### Cap delays and prevent overflow

If attempt counts grow large, exponentiation can overflow. Compute with saturation: if the current value exceeds `maxDelay / multiplier`, clamp directly to `maxDelay`. Require `multiplier > 1` and a valid `maxDelay`.

Never allow unbounded delays or unbounded attempts.

## 10. Jitter prevents synchronized retries

If thousands of clients fail together and use the same 1-second backoff, they retry at the exact same instant. Jitter spreads retry times apart.

### Full jitter

Pick a random delay between 0 and the cap:

\[
delay_n \sim Uniform(0,\ cap_n)
\]

Full jitter strongly breaks synchronization and is usually well-suited to dampening retry storms.

### Equal jitter

Keep half of the cap as a floor and randomize the other half:

\[
delay_n = cap_n/2 + Uniform(0,\ cap_n/2)
\]

This guarantees a minimum wait while spreading less widely than full jitter.

### Decorrelated jitter

Some policies compute the next delay from the previous delay, bounded by the configured cap. This yields a different distribution; pick one clear algorithm rather than ad-hoc combinations.

### Jitter does not replace budgets

Jitter only spreads retries across time. If every request retries endlessly, total load remains unbounded. Always combine jitter with max attempts, deadlines, and shared retry budgets.

## 11. Honor Retry-After and rate limits

Some APIs return `Retry-After` on 429 or 503 responses. The header value may be delta seconds or an HTTP date per protocol.

When `Retry-After` is an HTTP date, use the wall clock to convert that date into a wait duration upon receipt; once converted, track deadline and backoff using the monotonic clock. Handle clock skew and malformed headers per policy, never letting a past date produce a negative delay.

If the server asks to wait longer than local backoff, never retry earlier than requested by the server. You can use:

\[
wait = \max(localBackoff,\ serverRetryAfter)
\]

You may add a small positive jitter afterward so clients do not wake up together, provided it violates neither deadlines nor server policies.

If `Retry-After` exceeds the remaining deadline, stop and return an appropriate error. Never shorten `Retry-After` just to squeeze another retry inside the deadline.

### Rate limits vs. retry budgets

- Rate limit bounds total requests sent per unit time.
- Retry budget bounds extra traffic caused by retries.
- Concurrency limit bounds operations running simultaneously.
- Deadline bounds the lifetime of an operation.

A service may require all four.

## 12. Per-request budgets

Each operation should carry a context containing:

- Start time/deadline.
- Maximum attempts.
- Current attempt number.
- Remaining retry tokens or allowance.
- Cancellation signal.
- Idempotency key where needed.
- Trace/correlation context.
- Operation name for metrics.

Example policy:

~~~text
maxAttempts = 3
totalDeadline = 2 seconds
perAttemptTimeout = 700 milliseconds
initialBackoff = 50 milliseconds
maxBackoff = 250 milliseconds
cleanupReserve = 100 milliseconds
maxRetryTokens = 2
~~~

This is an example, not a universal default. Attempt timeouts must be trimmed by remaining deadline. Backoff may start only if enough time remains for a useful attempt plus cleanup.

### Per-operation retry tokens

If `maxAttempts` already caps a single call, per-request retry tokens might look redundant; however, they help when one operation performs multiple retryable steps or child calls. Tokens cap total retries across the entire operation.

For example, an operation making three dependency calls each allowed 2 retries could trigger 9 total calls. A budget of 3 retries across the operation caps total cost much more tightly.

## 13. Shared service-wide retry budgets

Per-request limits do not stop millions of concurrent requests from all retrying. You need a shared budget to bound total load generated by retries.

A token bucket model:

- Each retry requires one token.
- Tokens refill at a configured rate.
- The bucket has a bounded burst capacity.
- Initial attempts do not consume retry tokens.
- When the bucket is empty, operations stop retrying and fail or route to controlled retry queues.

Example policy:

- Grant 1 retry token for every 20 admitted initial requests.
- Cap the bucket at 20 tokens.
- Each retry consumes 1 token.
- When a dependency overloads and retries surge, tokens drain quickly and retry traffic throttles down automatically.

This illustrates a ratio-based budget; choose refill mechanics based on traffic and SLOs. Refills can be tied to initial requests, elapsed time, or throughput. Never let a token bucket refill indefinitely when downstream lacks capacity.

Pick the token consumption point explicitly. A conservative policy consumes tokens when a retry is admitted/scheduled, before placing it in a delayed queue; if cancelled later, do not refund tokens automatically unless safe reservation accounting exists. If consuming tokens only when an attempt starts, bound the delayed queue separately so pending retries cannot accumulate unboundedly.

In-memory per-process token buckets bound only that process. For cluster-wide burst limits, use a shared budget or divide total burst into per-instance quotas; if each instance holds an independent bucket, total burst scales with replica count. When autoscaling, adjust quotas so aggregate capacity does not grow unexpectedly.

### Per-dependency budgets

If a service calls multiple dependencies, isolate budgets by dependency or workload class. One failing dependency must not drain the retry budget for all healthy dependencies.

You can maintain:

- Global retry budget.
- Per-dependency retry budget.
- Per-tenant quota.
- Critical vs. non-critical operation budgets.

Avoid creating high-cardinality buckets per user or arbitrary key.

### When budgets run out

Do not keep retrying merely because the request still has deadline left. You can:

- Fail fast with a clear error.
- Return a defined fallback.
- Route to a durable retry queue if semantics allow.
- Shed non-critical traffic.
- Open the circuit breaker when the dependency is unhealthy.

Never hold connections or workers waiting for token refills.

## 14. Bound retry concurrency

Token buckets limit retry rate, not how many retries run simultaneously. Add a dedicated semaphore or bulkhead.

~~~java
if (!retrySemaphore.tryAcquire()) {
    throw new RetryCapacityExceededException();
}

try {
    return executeRetryAttempt();
} finally {
    retrySemaphore.release();
}
~~~

This is illustrative; acquire the semaphore before dispatching the retry and release on all exit paths. If acquire waits, the wait must stay inside the deadline and queues must be bounded.

### Never hold semaphores during backoff

Do not hold retry permits while waiting out delays. Follow this sequence:

1. Attempt fails.
2. Release attempt resources.
3. Verify budgets.
4. Schedule backoff without holding workers, connections, or permits.
5. When the delay ends, acquire a retry concurrency permit.
6. Check deadline and cancellation.
7. Start the next attempt.

Holding permits during backoff lets sleeping retries occupy capacity needed by retries ready to run now.

### Retry concurrency does not replace dependency concurrency

A dependency may need a cap on total in-flight requests covering both initial attempts and retries. Limiting retries alone still allows initial traffic to overwhelm the backend. Combine overall dependency bulkheads/concurrency caps with retry-specific bounds.

## 15. Multi-layer retry amplification

Suppose a request crosses a gateway, service A, service B, and a database. If each layer independently allows 3 attempts, a failure at the bottom multiplies call counts geometrically.

\[
MaxDownstreamCalls = \prod_{i=1}^{k} MaxAttempts_i
\]

With 3 layers each allowing up to 3 attempts:

\[
3 \times 3 \times 3 = 27
\]

This is the upper bound when every layer retries independently per call. If each layer specifies `maxRetries = 3` on top of the initial attempt, each layer has 4 attempts and the product becomes 64.

### Pick a single retry owner

Approaches:

- Retry in the client closest to the dependency to handle specific transport errors.
- Retry in the orchestration layer when the entire operation can safely re-execute.
- Disable intermediate-layer retries when an outer layer already manages deadlines and idempotency.
- Split budgets across layers rather than giving every layer the full deadline.

Never let every layer independently set 3 retries without calculating total calls.

### Propagate attempt metadata

Traces and logs can capture attempt numbers, retry reasons, and dependencies. Never trust arbitrary caller-supplied headers as the source of truth for security or quotas. When propagating metadata, validate and bound values.

## 16. How circuit breakers, bulkheads, and retries cooperate

These mechanisms address distinct failure modes:

| Mechanism | Purpose |
|---|---|
| Timeout/deadline | Bounds wait time |
| Retry | Retries transient failures |
| Retry budget | Caps extra load from retries |
| Rate limiter | Caps request rate |
| Bulkhead | Caps concurrency and isolates resources |
| Circuit breaker | Temporarily stops calling failing dependencies |
| Load shedding | Rejects work when out of capacity |
| Fallback | Returns alternative response per contract |
| Queue | Decouples receipt time from processing time |

### Circuit breakers are not retry loops

Circuit breakers typically cycle through Closed, Open, and Half-Open states. When error rates or slow-call rates exceed thresholds, the breaker opens and rejects calls for a cooldown period, then permits limited probes.

Retries nested inside a circuit breaker can make the breaker see one slow operation and hide individual failures. Order them explicitly: the breaker can wrap either the whole operation or each attempt, as long as metrics and policies remain consistent.

Stop retrying when the breaker is Open. Half-Open allows only bounded probes, never letting all requests probe concurrently.

## 17. Retries are not hedging

Sequential retries wait for a prior attempt to fail before trying again. Hedging dispatches a duplicate request to another endpoint/replica before the first attempt times out, cancelling the extra copy once a result arrives.

Hedging can reduce tail latency in distributed systems, at the cost of higher concurrent load and duplicate executions. It requires:

- Idempotency.
- Deadlines.
- Bounded hedge concurrency.
- Use only on safe operations.
- Cancelling extra requests per contract.
- Separate metrics.

Do not label hedging as ordinary retries, and never enable it for an overloaded dependency. In most systems, start with timeouts, retry budgets, and backoff before considering hedging.

## 18. Java example: deadlines and jittered backoff

The following example illustrates full jitter with an exponential cap. It is not a full retry framework; error classification, cancellation, and shared budgets must be integrated per application.

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

static long fullJitterDelayNanos(
        int retryNumber,
        Duration initialDelay,
        Duration maxDelay) {

    if (retryNumber < 1 || initialDelay.isZero() || initialDelay.isNegative()
            || maxDelay.compareTo(initialDelay) < 0) {
        throw new IllegalArgumentException();
    }

    long initial = initialDelay.toNanos();
    long maximum = maxDelay.toNanos();
    long cap = initial;

    for (int i = 1; i < retryNumber && cap < maximum; i++) {
        cap = cap > maximum / 2 ? maximum : Math.min(maximum, cap * 2);
    }

    if (cap <= 0) {
        return 0;
    }
    return ThreadLocalRandom.current().nextLong(cap);
}
~~~

This function assumes non-negative durations, `initialDelay` and `maxDelay` within nanosecond range, and `initialDelay <= maxDelay`. `retryNumber` starts at 1 for the first backoff.

### Check deadlines before and after backoff

~~~java
long deadline = System.nanoTime() + totalTimeout.toNanos();

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("deadline exceeded");
}

long delay = fullJitterDelayNanos(
    retryNumber, initialDelay, maxDelay);

if (delay >= remaining - cleanupReserve.toNanos()) {
    throw new TimeoutException("insufficient time for another attempt");
}

TimeUnit.NANOSECONDS.sleep(delay);
~~~

This is illustrative. In production code, check cancellation/interruption before sleeping and after waking; guard deadline math against overflow. If interrupted, restore the interrupt status or propagate `InterruptedException`; never swallow interrupts and keep retrying.

### Simple retry loop

~~~java
<T> T executeWithRetry(
        Callable<T> operation,
        int maxAttempts,
        long deadlineNanos) throws Exception {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException();
    }

    Exception lastFailure = null;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("deadline exceeded");
        }

        try {
            return operation.call();
        } catch (Exception failure) {
            lastFailure = failure;

            if (failure instanceof InterruptedException) {
                Thread.currentThread().interrupt();
                throw failure;
            }

            if (!isRetryable(failure) || attempt == maxAttempts) {
                throw failure;
            }

            // Production: check idempotency, shared retry token,
            // cancellation, remaining deadline and backoff here.
            sleepWithBackoff(attempt, remaining);
        }
    }

    throw lastFailure;
}
~~~

This loop is only a skeleton. `operation.call()` must enforce its own attempt timeout within the remaining deadline and close attempt resources before throwing; otherwise a call can overrun the deadline or hold connections across backoff. `sleepWithBackoff` must cap delays and check cancellation. Never use this snippet as-is if the operation is non-idempotent or lacks a shared resource budget.

## 19. Example: per-attempt timeout bounded by overall deadline

Suppose a client allows setting a request timeout:

~~~java
Duration remaining = deadline.remaining();
Duration attemptTimeout =
    min(configuredAttemptTimeout, remaining.minus(cleanupReserve));

if (attemptTimeout.isNegative() || attemptTimeout.isZero()) {
    throw new TimeoutException("no time for another attempt");
}

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(attemptTimeout)
    .GET()
    .build();
~~~

`deadline.remaining()` and `min()` are application helpers. `HttpRequest.timeout` bounds request duration per Java `HttpClient` semantics, but does not automatically include external admission/connection-pool waits or post-response business steps. Overall deadlines must still be checked at every boundary.

When a response has a body stream, close or consume the body before retrying. Never hold response streams and connections during backoff.

## 20. Releasing resources between attempts

Each attempt may borrow:

- HTTP connections or streams.
- DB connections and transactions.
- Response bodies/`InputStream`.
- Byte buffers/direct buffers.
- Semaphore/bulkhead permits.
- Threads or executor slots.
- Temporary files.
- Trace/context objects.

Before backoff, identify unneeded resources and release them.

### HTTP

- Close response bodies when not reading further.
- Cancel requests if supported by the client and the operation is no longer needed.
- Never hold pooled connections while sleeping.
- Never retry while an unclosed response body keeps the connection busy if the client requires consuming/closing for reuse.
- Bound error response bytes to avoid buffering huge error payloads.

### Database

- Roll back failed transactions.
- Close `ResultSet`/`Statement`.
- Return connections to the pool.
- Only then wait out backoff.
- Retry the whole transaction when semantics require it.

### Queues and executors

- Never hold worker threads sleeping during long backoffs.
- Never keep large message payloads in unbounded retry queues.
- Use bounded schedulers/queues or durable delayed retry mechanisms.
- Cancellation must remove pending tasks and release owner resources.

### Semaphores and permits

- Release the prior attempt's permits in `finally`.
- Never hold permits during backoff.
- Acquire fresh permits right before dispatching the next attempt.
- If permit acquisition times out, stop per deadline/budget.

## 21. Async retries without sleeping worker threads

For long backoffs, do not call `Thread.sleep()` on request workers. Schedule the next attempt using a scheduler or a bounded delayed queue.

~~~java
scheduler.schedule(
    () -> retryExecutor.execute(this::runNextAttempt),
    delay.toNanos(),
    TimeUnit.NANOSECONDS
);
~~~

This is pseudocode. Handle executor rejections, cancellation, expired deadlines, and scheduler shutdown. Timer callbacks should only dispatch lightweight work; never run blocking I/O on timer threads.

### Delayed retry queues must be bounded

Retry queues also consume memory:

- Operation contexts.
- Payloads or references to payloads.
- Idempotency keys.
- Deadlines and attempt state.
- Trace contexts.
- Scheduled task metadata.

Bound task counts and byte sizes. When full, fail fast, shed load, or persist to a durable queue per contract. Never offload all retries into an unbounded in-memory queue.

### Retries across process boundaries

If retry delays outlive the request or process lifecycle, consider a durable retry queue/broker. Persist attempt count, next-attempt time, deadline/expiry, and idempotency key. On replay, continue enforcing retry budgets, maximum age, and deduplication.

Never persist monotonic timestamps from an old process; store wall-clock/epoch timestamps or explicit relative schedules, then build a fresh local monotonic deadline when the consumer picks up the item.

## 22. Cancellation and interruption

Callers may cancel requests because users navigated away, upstream timed out, or the service is shutting down. Stop retrying operations that no longer have a consumer needing results, unless business requirements mandate independent completion.

When cancellation arrives:

1. Mark the operation cancelled.
2. Stop scheduling new retries.
3. Cancel pending tasks if not yet started.
4. Request running attempts to stop via their APIs.
5. Wait for owners to actually stop using resources.
6. Close responses/bodies/transactions and release permits.
7. Never turn cancellation into a retryable failure.

### Interruption is not proof an operation stopped

`Future.cancel(true)` usually requests interrupting the thread. JDBC drivers, native I/O, or HTTP clients may not stop immediately. Never close buffers or return leases while workers still use them.

Cancellation must align with library contracts and assign an owner responsible for cleanup once the operation genuinely ends.

### Never swallow InterruptedException

If a method cannot propagate `InterruptedException`, generally restore the interrupt status via `Thread.currentThread().interrupt()` and terminate the operation. Never catch it and retry as if it were an ordinary network glitch.

## 23. Retries and message queues

For message consumers, retries can be managed by the broker or the application:

- Nack/requeue.
- Delayed retry queues.
- Visibility timeouts.
- Retry topics.
- Dead-letter queues.
- Scheduler/durable retry records.

Avoid sleeping on consumer threads while leaving deliveries unacknowledged when a delayed retry mechanism is available. Immediate requeues can create tight hot loops.

### Bound retries by attempts and age

A message can carry:

- Maximum delivery attempts.
- Maximum retry age.
- Per-attempt timeout.
- Backoff cap.
- Maximum payload bytes.
- DLQ terminal route.

Once retry age expires, stop retrying even if attempt counts remain below the cap. Conversely, a message can exhaust attempts before its deadline. Enforce both bounds.

### Broker redelivery counts are not always application retry counts

Brokers can redeliver after connection drops, consumer restarts, or visibility timeouts without the application initiating a retry. Track broker delivery counts and application retry attempts separately.

Maintain canonical attempt metadata if needed, ensuring it is not reset when messages hop between retry topics or queues.

## 24. Timeouts and retries for HTTP clients

An HTTP policy should distinguish:

- DNS/connect/TLS failures.
- Connection pool acquisition timeouts.
- Request write failures.
- Response header timeouts.
- Body read timeouts.
- HTTP status retry policies.
- Cancellation.
- End-to-end deadlines.

Do not retry every status code. General guidance:

| Outcome | Typical handling |
|---|---|
| 400/422 | Usually permanent; fix request |
| 401 | May refresh credential once per contract |
| 403 | Usually do not retry |
| 404 | Depends on eventual consistency and domain logic |
| 409 | Conflict resolution or idempotency; do not retry blindly |
| 408 | May retry if operation is safe |
| 429 | Honor `Retry-After`/rate limits |
| 500 | Classify per API; outcome may be unknown |
| 502/503/504 | Potentially transient; apply backoff and budget |
| Connection reset | Potentially retryable; side effects may have reached server |
| TLS certificate validation | Do not retry automatically |

### Never retry resource-creating POSTs without idempotency

If a client sends a `POST` to create an order and times out, the server may have created the order while the response was lost. Sending `POST` again risks creating a duplicate order.

Use idempotency keys or operation-status lookup APIs. If the server lacks deduplication support, automatic retries may be unsafe.

## 25. Timeouts and retries for databases

Certain SQLStates or vendor codes indicate deadlocks, serialization failures, or transient connection issues. Classify per database and driver version.

Principles:

- Deadlock/serialization transaction aborts: roll back and retry the entire transaction if idempotent.
- Connection acquisition timeout: usually indicates local pool saturation; avoid adding unbounded retry waiters.
- Query timeout: cancel statement per driver, roll back if needed, and close resources.
- Connection lost during commit: outcome may be ambiguous; check idempotency records or operation status.
- Constraint violations: usually permanent/business conflicts, do not retry blindly.

Keep query timeouts below the remaining deadline. Transaction timeouts and pool acquire timeouts must also fit inside the same overall deadline.

## 26. Retry storms and overload cascades

Retry storms typically unfold as a cycle:

1. A dependency slows down or errors.
2. Clients time out.
3. Client retries multiply traffic.
4. The dependency saturates further.
5. Connection pools and queues hit limits.
6. Request timeouts spike.
7. Multiple layers retry concurrently.
8. CPU, network, and memory are consumed by retries rather than fresh requests.

~~~mermaid
flowchart TD
    A[Dependency latency rises] --> B[Requests time out]
    B --> C[Clients retry]
    C --> D[Traffic amplification]
    D --> E[Dependency saturation]
    E --> F[Pool and queue exhaustion]
    F --> B
~~~

### Warning signs

- Retry rates climb alongside dependency latency.
- Incoming request volume is steady while backend request counts surge.
- 429/503/timeouts rise.
- Connection pool pending and active counts climb.
- Executor queues and rejections rise.
- CPU/network usage rises while success throughput drops.
- Deadline exceeded counts increase.
- Circuit breakers trip frequently.
- Multiple services show concurrent retry spikes.

### Mitigation steps

- Halt unsafe or unnecessary retries.
- Shrink retry budgets.
- Increase backoff/jitter.
- Tighten concurrency and queue limits.
- Open circuit breakers.
- Shed non-critical traffic.
- Reduce payload/response work.
- Pause background refreshes/batch jobs.
- Cut fan-out and nested retries.
- Restore dependency capacity before allowing client traffic to grow.

Never immediately raise pool sizes when pools saturate without checking the dependency. Adding connections can overload the database or service further.

## 27. Observability for retry budgets

Monitor by dependency, operation, and workload class.

### Attempts and outcomes

- `operation_started_total`
- `attempt_started_total`
- `retry_scheduled_total`
- `retry_executed_total`
- `retry_abandoned_total` by reason
- `attempts_per_operation` histogram
- `operation_success`/`failure`
- `final_error_class`

### Time

- End-to-end duration.
- Remaining deadline at attempt start.
- Attempt duration.
- Backoff duration.
- Queue/admission wait.
- Pool acquire wait.
- Time spent cleaning up.
- Deadline exceeded count.

### Resources

- In-flight initial attempts.
- In-flight retries.
- Retry token balance.
- Retry queue depth/bytes.
- Executor queue and rejections.
- Connection pool active/idle/pending.
- Socket counts.
- Heap/live set and allocation rate.
- Retained response bytes.
- Cancellation-to-stop latency.

### Dependency health

- Request rate and success rate.
- Status/error codes.
- Latency p50/p95/p99.
- Rate-limit responses.
- Server `Retry-After` values.
- Circuit breaker state.
- Backend saturation signals where visible.

Never use raw request IDs, user IDs, or URLs with query parameters as metric labels. Use stable dependency names, operation templates, outcome classes, and retry reasons.

### Retry ratio

You can track:

\[
RetryRatio =
\frac{RetryAttempts}{InitialAttempts}
\]

This measures retry attempts relative to initial attempts, distinct from the share of operations that retried. Two separate metrics:

- Retry attempt ratio: extra calls divided by initial calls.
- Retried operation ratio: operations experiencing at least one retry divided by total operations.

Report both to distinguish a few operations retrying heavily from many operations retrying once.

## 28. Budget example and calculation

Suppose a service receives 10,000 initial requests/second and a shared retry budget permits retry traffic up to 5% of initial traffic within a measurement window:

\[
RetryRateLimit = 10{,}000 \times 0.05 = 500\ retries/second
\]

If a dependency fails and clients want to retry 2,000 times/second, only 500 retries/second are admitted under the budget; the rest must fail, fall back, or go to a durable retry queue depending on semantics.

This illustrates a ratio cap, not a universal setting. Also configure:

- Burst capacity.
- Per-dependency token buckets.
- Maximum in-flight retries.
- Remaining deadline checks.
- Per-operation max attempts.
- Backend capacity and rate limits.
- Retry traffic coming from other services.

### Attempt budgets and time budgets

Suppose `maxAttempts = 3`, `deadline = 1.5s`, `attemptTimeout = 500ms`, and backoff caps are `100ms` and `200ms`:

- Attempt 1 can consume up to 500 ms.
- Backoff 1 up to 100 ms.
- Attempt 2 up to 500 ms.
- Backoff 2 up to 200 ms.
- Attempt 3 gets at most the remaining deadline minus cleanup reserve.

Worst-case unclipped sum reaches 1.8 s if added naively. Therefore the final attempt must be trimmed to the remaining deadline; per-attempt timeouts are never additive extras outside the deadline.

## 29. Designing controllable retry configurations

Group related policy settings together:

~~~yaml
retry:
  maxAttempts: 3
  totalDeadline: 2s
  attemptTimeout: 700ms
  initialBackoff: 50ms
  maxBackoff: 300ms
  multiplier: 2.0
  jitter: full
  cleanupReserve: 100ms
  maxRetryTokensPerOperation: 2
  maxInFlightRetries: 40
  retryBudget:
    ratio: 0.05
    burst: 20
  retryable:
    - CONNECTION_RESET
    - TEMPORARY_UNAVAILABLE
    - RATE_LIMITED
~~~

This is an illustrative snippet, not a standardized YAML schema. Validation should check:

- `maxAttempts >= 1`.
- Positive durations within valid bounds.
- `attemptTimeout` does not nonsensically exceed `totalDeadline`.
- `maxBackoff` is non-negative and not smaller than initial delay if required by policy.
- `cleanupReserve` is smaller than `totalDeadline`.
- Retry tokens and concurrency bounds are non-negative.
- Retryable error lists exclude cancellations, validation failures, and permanent business errors.
- Retry policy does not breach rate limits or dependency contracts.

Never let bad config silently degrade into infinite retries or 0 ms sleep loops.

## 30. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Unbounded attempts | Hot loops and rising load | Explicit `maxAttempts` |
| Bounding attempts only | One attempt can hang too long | Overall deadline and phase timeouts |
| Every layer resets timeouts | Total latency violates SLO | Propagate remaining deadline |
| Retrying every exception | Repeats permanent failures | Error classifier |
| Retrying non-idempotent POSTs | Duplicate side effects | Idempotency keys |
| Treating timeouts as certain failure | Remote operation may have committed | Handle ambiguous outcomes |
| Fixed backoff without jitter | Synchronized client retries | Exponential backoff + jitter |
| Ignoring `Retry-After` | Violates rate limits | Wait at least as long as requested |
| Per-request budget only | Service-wide retry storms | Shared retry budgets |
| Token bucket only | High concurrent retry spikes | Max in-flight / bulkheads |
| Holding connections during backoff | Pool exhaustion | Close/roll back before delay |
| Sleeping on request workers | Thread starvation | Async schedulers / delayed queues |
| Retrying local pool exhaustion | Adds waiters | Admission control / fail fast |
| Nested retries across all layers | Load amplification | Pick retry owner and share budgets |
| Releasing resources right after `Future.cancel` | Worker still uses resource | Wait for operation to genuinely stop |
| Unbounded retry queues | Heap growth / OOM | Bounded queues or durable retries |
| Not measuring retry attempts | Traffic amplification goes unseen | Metrics by attempt and operation |
| Retrying after deadline | Creates useless work | Check remaining time before dispatch |
| Backoff exceeding deadline | Holds requests pointlessly | Abandon when insufficient time remains |
| Retrying SQL inside an aborted transaction | Transaction keeps failing / holds locks | Roll back and retry the whole transaction |

## 31. Procedure for investigating abnormal retry spikes

When retry rates climb:

1. Identify affected dependencies, operations, and client versions.
2. Compare initial request rates with retry attempt rates.
3. Inspect error classes: timeouts, 429/503, connection resets, or local saturation.
4. Check whether deadlines and attempt timeouts are reset across layers.
5. Inspect `maxAttempts`, backoff, jitter, and `Retry-After`.
6. Check shared retry token balances and in-flight retry counts.
7. Inspect connection pool pending/active counts, executor queues, and queue bytes.
8. Trace retry amplification across gateways, services, and clients.
9. Verify operations are idempotent or protected by idempotency keys.
10. Check whether timed-out prior attempts continue running.
11. Lower retry budgets/concurrency and open circuit breakers as needed.
12. Raise traffic only after dependencies recover and latencies stabilize.

Never look at average retry counts alone. A small fraction of requests retrying heavily can produce huge tail latencies; inspect distributions of attempts per operation and oldest pending retries.

## 32. Testing retries and deadlines

A test suite should include:

- Success on the initial attempt.
- Retryable failure followed by success.
- Permanent errors not retried.
- Exhausting `maxAttempts`.
- Deadline expiring before the next attempt.
- Deadline expiring mid-attempt.
- Backoff trimmed by deadline.
- `Retry-After` exceeding remaining deadline.
- Retry tokens exhausted.
- Retry semaphore/queue full.
- Cancellation before backoff.
- Cancellation mid-attempt.
- Interruption during sleep.
- Timeout after the server committed side effects.
- Duplicate requests carrying the same idempotency key.
- Connection pool acquire timeout.
- DB deadlock/serialization failure.
- Cleanup/rollback throwing exceptions.
- Executor rejecting delayed retries.
- Process shutdown while retries are pending.
- Nested retries across multiple services.
- Dependency returning 429/503 and recovering.

### Key assertions

- Total attempts never exceed `maxAttempts`.
- No attempt is dispatched past the deadline.
- Every attempt timeout is capped to remaining deadline.
- Retries occur only for classifier-approved failures.
- Cancellations are never retried.
- Resources are released before backoff.
- Retry tokens and concurrency stay within budgets.
- One idempotency key never produces duplicate side effects.
- Delayed queues never exceed capacity.
- Metrics separate attempts, operations, and retry reasons.

### Fault injection

Use test servers or mock dependencies to simulate:

- Responses slower than timeouts.
- Connection resets after receiving request bodies.
- Servers committing and closing sockets before responding.
- 429 with `Retry-After`.
- Bursting 503 responses.
- Database deadlocks.
- Exhausted connection pools.
- Executor shutdown/rejection.
- Process restarts while retries are pending.

The goal is verifying failure windows and cleanup, not merely asserting backoff math returns expected numbers.

## 33. Code review checklist

- [ ] `maxAttempts` is defined to include the initial attempt.
- [ ] Operations enforce an overall deadline.
- [ ] In-process elapsed time uses a monotonic clock.
- [ ] Deadlines/remaining time propagate across service boundaries.
- [ ] Per-phase timeouts never reset the deadline.
- [ ] A cleanup reserve exists when post-timeout cleanup is required.
- [ ] Error classifiers separate retryable from permanent errors.
- [ ] Cancellations and deadline expirations are not retried.
- [ ] Operations are idempotent or carry stable idempotency keys.
- [ ] Ambiguous outcomes are handled safely.
- [ ] Exponential backoff includes caps and jitter.
- [ ] `Retry-After` is honored within deadlines.
- [ ] Per-operation retry allowances are enforced.
- [ ] Shared service/dependency retry budgets exist.
- [ ] Max in-flight retries and bounded delayed queues are enforced.
- [ ] Connections, transactions, buffers, and permits are not held during backoff.
- [ ] Request workers do not sleep through long delays.
- [ ] Retry owners are designated to prevent amplification.
- [ ] Circuit breakers/bulkheads/load shedding cooperate with retries.
- [ ] Cancellation waits for operations to genuinely stop before cleanup.
- [ ] Metrics separate attempts, operations, retry reasons, and budget exhaustion.
- [ ] Crashes, timeouts, ambiguous outcomes, cancellations, and overload have been tested.

## Conclusion

Retries are helpful only when errors are likely transient, operations are safe to re-execute, and enough time and capacity remain to try again. Policies must bound total attempts, end-to-end deadlines, and shared resource budgets while enforcing per-phase timeouts, jittered backoff, and clear error classification.

Deadlines must propagate across layers rather than reset at every service. Attempt timeouts must never exceed remaining deadline after setting aside cleanup time. Timeouts do not prove remote operations stopped or failed to commit, making idempotency essential whenever outcomes are unknown.

Release connections, transactions, response bodies, buffers, and permits before backing off. Never sleep request worker threads or create unbounded retry queues. Shared retry budgets, concurrency limits, circuit breakers, and load shedding prevent retry storms; metrics across attempts, deadlines, tokens, queues, and pools reveal whether retries are recovering requests or amplifying incidents.

A sound retry policy stops when attempts run out, the deadline expires, the retry budget drains, or the operation is cancelled. Enforcing these limits consistently allows retries to overcome transient failures without turning runtime resources into a source of secondary overload.
