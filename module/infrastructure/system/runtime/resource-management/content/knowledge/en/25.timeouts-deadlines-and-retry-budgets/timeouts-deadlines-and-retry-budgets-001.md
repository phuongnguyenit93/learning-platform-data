# Per-Operation Timeouts and Request-Wide Deadlines

A timeout limits how long a single operation is allowed to wait or execute. A deadline limits the total time from when a request starts until the final result must be ready. These two concepts are related, not interchangeable: if each layer starts its own fresh timeout, a request can live much longer than the SLA allows; if you only set an overall deadline without per-operation timeouts, a socket read, pool acquisition, or background task can hold resources for too long before the deadline is checked again.

In practice, a request may pass through a queue, executor, connection pool, DNS, TCP connect, TLS handshake, database query, HTTP call, response body read, and result serialization. Each step needs an appropriate limit while consuming from a shared time budget. In the **RUNTIME_RESOURCE_MANAGEMENT** module, timeouts and deadlines also act as a mechanism to protect threads, sockets, connections, buffers, heap, and downstream resources when the system is slow or loses connectivity.

## 1. How do timeouts and deadlines differ?

A **per-operation timeout** bounds a single specific step, such as waiting on a connection pool, establishing a TCP connection, or waiting for a single data read.

A **deadline** is the final point in time by which the entire request is allowed to complete. Time spent in earlier steps reduces the remaining budget for later steps.

For example, consider a request with a 2-second deadline:

- Queue wait: 150 ms.
- Connection acquisition: 100 ms.
- Connect/TLS: 250 ms.
- Service call: 900 ms.
- Body read and processing: 300 ms.
- Total: 1,700 ms.

The request has 300 ms left in reserve for result processing and cleanup. If each step started its own fresh 2-second timeout, total elapsed time could exceed 2 seconds several times over.

## 2. Why are both layers of limits needed?

An individual timeout protects a single operation from hanging indefinitely. A deadline protects the end-to-end target of the request.

Having only individual timeouts can result in excessive total duration. Having only an overall deadline may be insufficient if an operation does not check the deadline or lacks an internal timeout; the request can keep holding resources until execution returns to a checkpoint.

A solid design uses the deadline as the overall budget and sets each per-operation timeout no larger than the remaining time.

## 3. Stages that typically need timeouts

| Stage | Resources that may be held | Timeout to inspect |
|---|---|---|
| Queue admission | Request context, thread, or task metadata | Admission/enqueue timeout |
| Queue wait | Pending task, payload, future | Queue wait deadline |
| Executor scheduling | Worker capacity, task reference | Scheduling/admission timeout |
| Pool acquisition | Caller thread, waiter slot | Connection/client acquire timeout |
| DNS resolution | Request and resolver resources | DNS timeout if supported by the API |
| TCP connect | Socket attempt and connect state | Connect timeout |
| TLS handshake | Socket, crypto buffers, CPU | Handshake timeout if supported by the API |
| Request write | Connection and outbound buffers | Write timeout or operation deadline |
| Wait for headers | Connection/stream | Response/header timeout |
| Body read | Socket/stream, direct buffer | Read idle timeout and body deadline |
| Database query | Connection, statement, transaction | Query/network/transaction timeout |
| Application processing | Heap, CPU, buffer, thread | Processing deadline |
| Shutdown | Worker, connection, resource lease | Grace period |

Not every library exposes separate timeout configuration for every stage. Understand exactly what each API bounds.

## 4. Connect timeout is not request timeout

Connect timeout bounds the time to establish a transport connection. It typically covers part of the TCP connect process and may treat DNS or proxy steps differently depending on the library.

Request timeout has a broader scope, usually covering sending the request and receiving the response according to the client's contract. However, some APIs define the timeout only for part of the operation or exclude application-level body processing after the response has been handed over.

Do not assume a property name reflects the full scope. Read the client documentation and test against a server intentionally slowed down at each stage.

## 5. Read timeout can mean a timeout between data reads

Some socket/client APIs use read timeout to bound the wait time for the next chunk of data. If the server sends data steadily in small parts, each read may complete before the timeout even though total body transfer takes a very long time.

For example, a 1-second read timeout does not necessarily mean the entire response must finish within 1 second. A server sending a chunk every 900 ms can keep the operation open much longer.

Therefore, distinguish between:

- **Read idle timeout:** maximum duration without receiving data.
- **Body deadline:** maximum duration to read the entire body.
- **Request deadline:** maximum duration for the entire request.

Use both an idle timeout and an overall deadline when a workload needs to bound both silence intervals and total lifetime.

## 6. Pool acquisition timeout protects callers waiting on the pool

When a connection pool has no free slots, a caller must wait for another borrower to return a connection. Acquisition timeout limits this wait time.

If the timeout is too long:

- Request threads remain held.
- Request contexts and associated objects remain alive.
- Pending waiters accumulate.
- Less deadline budget remains for the actual query.
- When the pool recovers, a wave of waiting callers may wake up together and create a burst of load.

Pool timeout should be less than or equal to the remaining deadline. If the request's deadline has already expired, do not start waiting on the pool.

## 7. Query timeout is not a transaction deadline

JDBC `Statement.setQueryTimeout()` limits the execution time of a single statement according to the driver/database capabilities. The JDBC API accepts seconds; cancellation behavior and precision depend on the driver.

A single transaction may run multiple SQL statements. Even if each statement has a 2-second query timeout, a 5-statement transaction can still run longer than 2 seconds.

A transaction timeout should bound the entire transaction via the framework or database. When a timeout occurs, the application must determine whether the transaction was rolled back, whether the connection is still valid, and whether the connection must be evicted from the pool.

## 8. Timeouts must be tied to the request deadline

Suppose a request has 400 ms remaining, but the pool acquisition timeout is statically configured to 2 seconds. The request could wait an extra 2 seconds even after its end-to-end budget is exhausted.

At each boundary, compute the remaining time and apply the minimum of:

- The maximum configured timeout for the operation.
- The remaining deadline time.
- The budget allocated to that phase.

An operation must never re-grant itself the full request timeout.

## 9. Use a monotonic clock to measure deadlines within a process

In Java, `System.nanoTime()` is suitable for measuring durations and internal deadlines because it does not depend on the calendar clock. `System.currentTimeMillis()` can jump when the system synchronizes or adjusts the clock.

A simple helper:

~~~java
final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    long remainingNanos() {
        return deadlineNanos - System.nanoTime();
    }

    Duration remaining() {
        long nanos = remainingNanos();
        return nanos <= 0 ? Duration.ZERO : Duration.ofNanos(nanos);
    }

    Duration cap(Duration phaseMaximum) throws TimeoutException {
        if (phaseMaximum.isNegative() || phaseMaximum.isZero()) {
            throw new IllegalArgumentException("phaseMaximum must be positive");
        }
        long remaining = remainingNanos();
        if (remaining <= 0) {
            throw new TimeoutException("Request deadline exceeded");
        }

        return Duration.ofNanos(
                Math.min(remaining, phaseMaximum.toNanos())
        );
    }
}
~~~

This example omits checks for overly large durations and imports. In a production implementation, validate positive timeouts, avoid durations exceeding the representable range of `toNanos()`, and use this deadline only within the same process/JVM. Subtraction between `nanoTime` readings is the appropriate way to compare elapsed durations in practice.

## 10. Do not pass raw nanoTime values to another service

A `System.nanoTime()` value is only meaningful within the clock domain of the current process. Never send that number to another service and compare it against the receiver's `nanoTime()`.

When propagating a deadline over the network, you can:

- Send the **remaining timeout** as a duration under an agreed contract.
- Send an absolute wall-clock deadline if the systems have synchronized clocks and handle clock skew.
- Use the built-in deadline propagation of the RPC framework.

Sending remaining timeout is often easier to apply if each hop subtracts the time already consumed. Still, network transit and scheduling delays must be accounted for; never reset the full budget at each service.

## 11. Deadline propagation across multiple services

Suppose a request flows through an API Gateway, Order Service, Inventory Service, and Database. If each service sets an independent 2-second timeout, the request can take many seconds longer than the original target.

A propagation model:

1. The gateway receives the request and creates a 2-second deadline.
2. Before calling Order Service, the gateway sends the remaining time.
3. Order Service subtracts request receipt, queue wait, and local processing time.
4. Before calling Inventory, Order Service forwards the remaining budget.
5. The database operation receives the portion of the budget allocated to the query phase.
6. Every layer stops accepting new work once the deadline expires.

The concrete protocol may use gRPC deadlines, internal timeout headers, or custom metadata. Both sides must agree on units, semantics, and maximum bounds to avoid accepting infinite timeouts or invalid values.

## 12. Allocating time budgets by phase

A request budget can be partitioned across phases to reserve enough time for critical steps:

| Phase | Example budget | Notes |
|---|---:|---|
| Queue/admission | 100 ms | Prevent requests from waiting too long |
| Pool acquisition | 150 ms | Bound waiters |
| Connect/TLS | 300 ms | Applies only when establishing a new connection |
| Remote operation | 900 ms | Downstream dependency call |
| Body/process | 350 ms | Read and process result |
| Cleanup/response reserve | 200 ms | Return lease, write response, cleanup |

These numbers are illustrative. Do not mechanically sum fixed phase timeouts when a phase does not always happen; for example, a reused connection does not incur connect/TLS. The overall deadline remains the final cap, while phase caps act as local bounds.

## 13. Reserve time for cleanup and returning responses

If the entire deadline is spent on a query or remote call, the application may have no time left to roll back, close streams, return connections, or write an error response.

You can reserve part of the budget for:

- Cancelling the operation and awaiting stop confirmation.
- Rolling back transactions.
- Closing response bodies and releasing buffers.
- Returning connection leases.
- Writing minimal logs/traces.
- Serializing the response or returning an error status.

Cleanup cannot always be cut off immediately at the deadline. Resource cleanup should be bounded and follow its own policy; never let cleanup block indefinitely.

## 14. Timeouts when waiting on a Future

`Future.get(timeout, unit)` limits how long the caller waits for a result:

~~~java
try {
    long remaining = deadline.remainingNanos();
    if (remaining <= 0) {
        throw new TimeoutException("Request deadline exceeded");
    }
    return future.get(remaining, TimeUnit.NANOSECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
~~~

A `get()` timeout only means the caller stopped waiting for the result after that duration. `cancel(true)` requests cancellation of the computation per the `Future` contract, but it does not guarantee that every background task, native I/O call, or remote server stops immediately.

Tasks must support cancellation, check interrupts or a cancellation token, and clean up resources in `finally`. If a task holds a connection or buffer, do not release it from a timeout callback while the worker still accesses it.

## 15. CompletableFuture timeout does not replace cancellation

Utilities such as `orTimeout()` complete a `CompletableFuture` with `TimeoutException` after a duration. That alone does not prove the underlying operation has stopped.

For asynchronous clients, understand:

- Which future represents the actual transport operation?
- Does the timeout wrapper only end the wait, or does it propagate cancellation to the client?
- Has the response body already been handed over to the application?
- If the body stream is already open, who closes the stream?
- Which callback is responsible for releasing permits and buffers?
- When the service shuts down, how are still-pending operations handled?

Place timeouts and cancellation on the actual operation. If you only time out an outer wrapper future, the request may fail while the underlying task keeps running and holding threads, sockets, and connection pool slots.

## 16. Timeouts are not a mechanism to kill threads

Java has no safe way to forcibly stop an arbitrary running thread. `Thread.interrupt()` only sets the interrupt status and only takes effect when code or blocking APIs react to interruption.

A CPU-bound task must check `Thread.currentThread().isInterrupted()` or a cancellation token at safe checkpoints. A task calling a native library may not react immediately. Never use `Thread.stop()` to forcibly abort execution.

Therefore, timeout design must go hand-in-hand with cooperative cancellation, APIs that natively support timeouts, and ownership-based cleanup. If an operation cannot be stopped, bound its concurrency and isolate it so it cannot exhaust shared resources.

## 17. Cancelling HTTP requests and response bodies

When an HTTP request times out:

- The client may cancel the exchange or close the stream according to the protocol.
- The server may continue processing if it has not received cancellation.
- With HTTP/2 or HTTP/3, a stream can be reset while the connection continues serving other streams.
- If the response body was returned as an `InputStream`, the caller must still close the stream when stopping reads.
- If the body was already buffered into `byte[]` or `String`, no stream remains open, but the object still consumes heap while referenced.

Request timeout and body cleanup must be coordinated. Do not leave response bodies open after the caller discards the result.

## 18. Timeouts with JDBC and connection pools

A database operation involves multiple independent timeouts:

| Timeout | Scope bounded |
|---|---|
| Pool acquisition | Waiting to acquire a connection from the pool |
| Driver connect | Establishing a physical connection |
| Validation | Validating a connection |
| Statement query | Executing an SQL statement |
| Network timeout | Waiting on database network operations per driver |
| Transaction timeout | Total transaction duration |
| Request deadline | End-to-end request duration |

JDBC `Statement.setQueryTimeout()` uses seconds and drivers may implement varying levels of precision. `Connection.setNetworkTimeout()` uses milliseconds and requires an executor; the driver must properly support the contract.

If a query timeout occurs, do not assume the connection is always clean and ready for reuse. Check transaction state, roll back, and account for whether the driver marks the connection broken. Return the connection to the pool only after cleaning up according to the contract.

## 19. Queue and executor timeouts

A task may sit in a queue longer than the remaining deadline. When a worker picks up the task, check the deadline before starting resource-intensive work.

If the task has already expired:

- Do not open a new connection.
- Do not call downstream dependencies.
- Release any buffers/permits/leases owned by the task.
- Record a `task_expired_before_start` metric.
- Complete the result with timeout/cancellation per contract.

If queue admission already waited until timeout before the task was accepted, ensure the task is not still enqueued afterward. Synchronize submission and cancellation to prevent "orphaned" tasks from continuing to run.

## 20. A retry is an additional consumption of resources

Retries are not free. Each attempt may hold or allocate:

- Connections and sockets.
- Threads or executor slots.
- Request/response buffers.
- Database sessions and transactions.
- CPU for serialization, TLS, or query execution.
- Queue slots and trace spans.

When a dependency is slow, retries increase concurrent in-flight operations and can push the system further into overload. Retries must be accounted for within the overall deadline and retry budget.

## 21. Only retry errors likely to be transient

Errors that can typically be considered for retry depending on the operation:

- Connection resets or transient network errors.
- HTTP 429 or certain 5xx statuses per service contract.
- Database failover or transient connection errors.
- Temporary queue/broker overload rejections when paired with backoff.

Errors that should generally not be retried blindly:

- Validation errors or invalid requests.
- Authentication/authorization failures.
- Business rule rejections.
- Serialization/schema errors.
- Non-idempotent operations lacking an idempotency key.
- Caller cancellation or expired deadline.

Error classification must be based on dependency semantics, not solely on generic exception classes.

## 22. Idempotency before retrying

A request may have already executed its side effect on the server while the response was lost in transit. The client observes a timeout and retries, causing the operation to execute twice.

For operations that create orders, deduct funds, or write state, use an appropriate idempotency mechanism:

- A stable idempotency key for the same logical request.
- Unique constraints or deduplication records on the server.
- Persisting results so retries can receive the prior outcome.
- Distinguishing a retry of the same operation from a new business request.

Never generate a new idempotency key for each attempt; the key must represent the same logical operation.

## 23. What limits make up a retry budget?

A retry budget can consist of multiple layers:

- **Max attempts:** maximum total attempts for a single logical request.
- **Per-attempt timeout:** time limit for each individual attempt.
- **Total deadline:** total time limit covering queueing, attempts, and backoff.
- **Backoff budget:** total time allowed to wait between attempts.
- **Global retry budget:** service-wide limit on retries within a time window or as a ratio to successful requests.
- **Concurrency budget:** limit on retries running concurrently.

A configuration with only `maxAttempts` and no deadline can still run for too long. A deadline without a global retry budget can still trigger a retry storm under high incoming request volume.

## 24. Exponential backoff and jitter

Exponential backoff increases the wait interval between attempts:

~~~text
delay cap = min(maxDelay, baseDelay x 2^(attempt - 1))
~~~

Jitter adds randomness so multiple clients do not retry at the exact same instant:

~~~text
actual delay = random value between 0 and delay cap
~~~

For example, with a 100 ms base delay and a 2-second max delay:

| Next attempt | Delay cap |
|---|---:|
| 2 | 100 ms |
| 3 | 200 ms |
| 4 | 400 ms |
| 5 | 800 ms |
| 6 | 1,600 ms |
| 7 onward | 2,000 ms |

Values are illustrative. Use full jitter or the jitter strategy recommended by your library. Never sleep past the remaining deadline; if the planned delay plus the minimum time for a new attempt exceeds the deadline, stop retrying.

## 25. Retry-After and server-directed delay

Some services return `Retry-After` when rate-limiting or overloaded. Clients should honor this guidance if permitted by the contract, while still ensuring they:

- Cap the maximum delay according to policy.
- Check whether sufficient deadline remains.
- Do not retry earlier than the requested time when adhering to rate limits.
- Add jitter when multiple clients may receive the same timestamp.
- Do not retry indefinitely just because the server keeps asking to wait.

`Retry-After` can be expressed in seconds or as an HTTP date. When using an HTTP date, handle clock skew and malformed values.

## 26. Global retry budget using a token bucket

A service-wide retry budget can use a token bucket. Initial requests do not require a retry token; each retry consumes one token. Tokens are refilled at a configured rate.

~~~java
if (!retryTokens.tryAcquire()) {
    throw new RetryBudgetExceededException(
            "Service retry budget exhausted");
}

return performNextAttempt();
~~~

`retryTokens` is a shared semaphore/token bucket per dependency or service, not instantiated per request. Define refill rate, burst capacity, how budgets are partitioned across dependencies, and observability for remaining tokens.

A global budget bounds additional load when a dependency is degraded. When the budget is exhausted, fail fast or return the original error per contract instead of continuing to retry.

## 27. Avoid retrying at multiple layers simultaneously

If the API gateway retries 3 times, service A retries 3 times, and service B retries 3 times, a single logical request can generate up to 27 calls at the deepest layer if all layers retry independently.

Multi-layer retries multiply load and make attempt attribution difficult. Choose one layer to own the primary retry policy or coordinate attempt budgets across the service chain.

Other layers may retry very narrow internal operations if they have clear semantics, but those retries must count toward the request's overall deadline and retry budget.

## 28. Do not retry when insufficient deadline remains

Before each retry, verify:

1. Is the current failure transient and retryable?
2. Is the logical operation idempotent or protected by an idempotency key?
3. Does the global retry budget still have tokens?
4. Does enough deadline remain for backoff and an attempt with a realistic chance to complete?
5. Will a new attempt worsen an already overloaded dependency?

If only 20 ms remain on the deadline while the minimum connect timeout is 100 ms, retrying makes no sense. Stopping early and returning an error helps free threads, queues, and connection capacity.

The budget for an attempt can be calculated as the lesser of the per-attempt maximum timeout and the time remaining after setting aside a cleanup reserve:

~~~java
long remaining = deadline.remainingNanos();
long cleanupReserve = cleanupBudget.toNanos();
long usableForAttempt = remaining - cleanupReserve;

if (usableForAttempt <= 0) {
    throw new TimeoutException("Insufficient budget for another attempt");
}

long attemptNanos = Math.min(
        perAttemptMaximum.toNanos(),
        usableForAttempt
);
Duration attemptBudget = Duration.ofNanos(attemptNanos);
~~~

This example omits overflow checks and client-specific passing of `attemptBudget`. If backoff is needed before the attempt, also subtract the planned delay from the remaining budget before computing `attemptNanos`.

## 29. Hedged requests also consume retry budget

Hedging sends a duplicate request to another replica when the first attempt is slower than a threshold, aiming to reduce tail latency. It is a form of speculative duplication and increases concurrency and load.

Use hedging only when:

- The operation is idempotent or has deduplication.
- Multiple independent replicas have sufficient capacity.
- The hedge threshold is derived from the latency distribution.
- Hedge count and a global budget are bounded.
- Once one result wins, remaining attempts are cancelled and cleaned up.
- Hedge rate, win rate, and generated load are measured.

Hedging can overload a slow service even further if triggered en masse. Do not enable it as a default fix for all timeouts.

## 30. Circuit breakers, bulkheads, and retries work together

These mechanisms serve distinct purposes:

| Mechanism | Role |
|---|---|
| Timeout/deadline | Bounds how long an operation is held |
| Retry budget | Bounds retry attempts and extra retry load |
| Circuit breaker | Stops calling a persistently failing dependency |
| Bulkhead | Bounds concurrency and isolates resources |
| Rate limiter | Bounds request rate |
| Load shedding | Rejects work when no capacity remains |

When a dependency fails, the circuit breaker can open so new requests fail fast. Bulkheads limit the number of waiting or running requests. Retry budgets control extra attempts during transient errors. These mechanisms should share metrics and deadline semantics.

## 31. How timeouts and retries affect concurrency

By Little's Law, average concurrency approximates arrival rate multiplied by average latency:

~~~text
in-flight requests ~= requests per second x average request duration
~~~

For example, 500 requests/second with an average latency of 2 seconds yields roughly 1,000 in-flight requests. If timeouts are raised from 2 to 10 seconds while a dependency is unresponsive, the number of requests holding contexts, connections, and queue slots can grow substantially.

Retries increase the number of attempts per logical request. Consequently, long timeouts and aggressive retries exhaust threads, buffers, sockets, and connection pools much faster.

## 32. Metrics to monitor

A timeout/retry dashboard should include:

| Metric | Meaning |
|---|---|
| `request_deadline_exceeded_total` | Requests exceeding the overall deadline |
| `operation_timeout_total` | Timeouts by phase |
| `pool_acquire_timeout_total` | Pool wait timeouts |
| `connect_timeout_total` | Connection timeouts |
| `response_header_timeout_total` | Timeouts waiting for headers |
| `body_read_idle_timeout_total` | Timeouts due to lack of data |
| `task_queue_wait_seconds` | Task queue wait time |
| `request_duration_seconds` | End-to-end latency |
| `request_remaining_budget_ms` | Remaining budget at each phase |
| `retry_attempt_total` | Additional attempts |
| `retry_budget_exhausted_total` | Retries blocked due to budget exhaustion |
| `retry_backoff_seconds` | Wait time between attempts |
| `retry_success_total` | Retries that ultimately succeeded |
| `retry_exhausted_total` | Exhausted attempts/deadline without success |
| `hedged_request_total` | Number of hedged requests |
| `cancellation_total` | Operations requested to cancel |
| `cancellation_lag_seconds` | Time from cancellation request until the operation actually ends |

Metric names are suggestions. Use low-cardinality labels such as dependency, phase, error class, and outcome. Do not use request IDs, full URLs, or user IDs as metric labels.

## 33. Logs and traces to locate slow phases

A useful timeout log should report:

- Logical request or trace ID in logs/traces (not as a metric label).
- Dependency and operation.
- Phase in which the timeout occurred.
- Configured phase timeout.
- Remaining deadline at the start of the phase.
- Elapsed time.
- Attempt number and retry budget state.
- Whether the operation was cancelled.
- Whether resources were successfully released/closed.

Distributed traces should separate queue wait, pool acquire, connect, remote call, body read, and retry attempts. A single long overall span hides which stage actually held resources.

Never log secrets, credentials, full payloads, or sensitive data just to diagnose timeouts.

## 34. Process for designing timeouts and retries

1. **Define SLA/deadline:** maximum lifetime allowed for a logical request.
2. **Enumerate phases:** queue, pool, connect, TLS, remote call, body, processing, and cleanup.
3. **Set phase caps:** individual timeouts that do not exceed the remaining deadline.
4. **Propagate deadlines:** across executors and services; do not reset budgets.
5. **Design cancellation:** identify APIs that genuinely stop operations and assign cleanup ownership.
6. **Select retryable errors:** based on dependency semantics.
7. **Ensure idempotency:** before retrying side effects.
8. **Set retry budgets:** attempts, backoff, global tokens, and concurrency.
9. **Coordinate resilience controls:** circuit breakers, bulkheads, rate limits, and load shedding.
10. **Measure and test:** phase latency, timeouts, cancellation lag, retry amplification, and resource release.

## 35. Review checklist

- [ ] Requests have a finite overall deadline.
- [ ] Per-phase timeouts are clearly defined and never exceed the remaining budget.
- [ ] Internal deadlines use a monotonic clock.
- [ ] `System.nanoTime()` is never passed directly to another process.
- [ ] Cross-service propagation uses remaining budget or a contracted protocol deadline.
- [ ] Connect, read idle, body, pool acquire, query, and transaction timeouts are distinguished.
- [ ] Queue wait and pool wait consume from the same deadline.
- [ ] Time is reserved for cancellation, cleanup, and responses.
- [ ] Timeout is not treated as proof that a task has stopped.
- [ ] Cancellation is propagated to the actual underlying operation.
- [ ] Resources are released only after the owner is no longer accessing them.
- [ ] Retries apply only to transient errors and safe operations.
- [ ] Side effects have idempotency/deduplication where required.
- [ ] Exponential backoff, jitter, and policy-compliant `Retry-After` handling are implemented.
- [ ] Max attempts, total deadline, and global retry budget are configured.
- [ ] Multi-layer retries do not amplify load.
- [ ] Circuit breakers/bulkheads/load shedding coordinate with retries.
- [ ] Metrics distinguish timeouts by phase, retries, budget exhaustion, and cancellation lag.
- [ ] Slow DNS/connect, slow headers/body, pool saturation, query timeouts, cancellation, and shutdown have been tested.

Per-operation timeouts bound how long any single step can hold resources; deadlines ensure the entire request finishes within its time budget; retry budgets cap the extra load generated by retries. Create the deadline once, propagate remaining time across all layers, cap phase timeouts within that budget, and retry only when the operation is safe and sufficient time and retry capacity remain. Most importantly, timeouts must drive cancellation and cleanup with clear ownership so expired tasks do not continue holding threads, sockets, connections, or buffers.
