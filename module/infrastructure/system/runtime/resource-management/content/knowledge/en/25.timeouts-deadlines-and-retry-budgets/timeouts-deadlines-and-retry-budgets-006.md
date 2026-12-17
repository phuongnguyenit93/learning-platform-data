# Propagating Cancellation and Reclaiming Resources After Timeouts

## 1. Timeouts do not automatically stop work

A timeout limits how long a caller is willing to wait for an operation. When time expires, the caller can stop waiting and return an error upstream. Yet the operation in a worker, database, HTTP client, or downstream system may keep running if it receives no cancellation signal and lacks a mechanism to stop.

For example, suppose a request with an 800 ms deadline calls service A. Service A issues a database query and an HTTP request in parallel. The caller's deadline expires after 800 ms, yet the query keeps holding a connection and locks, and the HTTP exchange keeps holding a socket if child operations are not cancelled or individually timed out. The external request ended, while internal resources remain pinned.

Therefore, timeouts must pair with two actions:

1. **Propagate cancellation:** notify child operations that their results are no longer needed or the deadline expired.
2. **Reclaim resources:** each owner stops work, closes resources, rolls back if needed, and returns leases/permits only when the resource is genuinely no longer in use.

A timeout at the calling layer is merely the trigger to begin cancellation. It does not prove workers stopped, connections returned to the pool, or remote servers stopped processing.

## 2. Distinguishing timeouts, deadlines, and cancellation

These three concepts are related but not identical:

| Concept | Meaning | Example |
|---|---|---|
| Timeout | Maximum duration for a single operation or stage | Wait at most 100 ms for a connection |
| Deadline | Absolute point in time beyond which the whole operation cannot continue | Request must finish within 800 ms of arrival |
| Cancellation | Signal requesting a running or waiting operation to stop | Cancel query, stop reading stream, cancel child future |

A request has one overall deadline and multiple local timeouts. Local timeouts must not extend past the remaining time of the parent deadline.

For example, suppose 300 ms remain on a request. It must not start an HTTP call with a 2-second timeout simply because the HTTP client has that default. The effective timeout of the child operation must be the lesser of its configured timeout and the remaining deadline.

Timeouts typically configured separately:

| Timeout | Stage bounded | Protected resources |
|---|---|---|
| Admission/acquire timeout | Waiting for slots, permits, or connections | Waiters, threads, and request contexts |
| Connect timeout | Establishing TCP/TLS or session | Socket setup and workers |
| Request/response timeout | Waiting for response from downstream | Connections, streams, and request state |
| Read/write timeout | A single read/write or interval without progress | Sockets and buffers |
| Query timeout | Statement execution duration per driver | DB connections, cursors, and locks |
| Transaction timeout | Total transaction duration | Connections, locks, and transaction state |
| Cleanup grace period | Time for cancellation/close/rollback | Workers and unreclaimed resources |

Timeouts do not stack additively; all of them must fit inside the overall deadline. A per-read timeout can allow a stream to stay open indefinitely if each chunk arrives before the timeout. When you need to bound the entire body, enforce a total deadline or a dedicated idle-progress deadline.

Cancellation can also happen before the deadline: the user closes the connection, the caller drops the request, the service shuts down, or a parallel branch already delivered an adequate result. Conversely, a timeout might merely stop the caller from waiting without cancelling underlying work. APIs should make both actions explicit.

## 3. Overall deadlines must propagate across layers

Suppose a request has a 1,000 ms budget and flows through these steps:

```text
Gateway        40 ms
Authentication 60 ms
Service A     100 ms
Database      300 ms
HTTP service  250 ms
Serialization  50 ms
```

Expected total is 800 ms, leaving 200 ms in reserve. If every layer sets its own 1,000 ms timeout, the request can run for several seconds when steps hit timeouts sequentially.

Propagate the deadline or remaining budget to child operations. Each layer:

1. Computes remaining time.
2. Rejects new work if the budget is exhausted.
3. Picks a local timeout not exceeding the remaining budget.
4. Forwards the updated deadline down to child operations.
5. Cancels active children when the deadline expires.

A child's deadline must never outlive its parent's deadline. When an operation needs an internal timeout, take the minimum of its internal bound and the parent's remaining time.

## 4. Use a monotonic clock to measure remaining time

Within a Java process, use `System.nanoTime()` to measure elapsed time and remaining budget. Never use `System.currentTimeMillis()` for timeouts because the calendar clock can jump during NTP updates or manual adjustments.

Simple helper example for a practically bounded budget:

```java
final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative()) {
            throw new IllegalArgumentException("budget must not be negative");
        }
        long nanos = budget.toNanos();
        // Keep duration below half the long range so subtraction remains safe.
        if (nanos < 0 || nanos > Long.MAX_VALUE / 2) {
            throw new IllegalArgumentException("budget is too large");
        }
        return new Deadline(System.nanoTime() + nanos);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    boolean isExpired() {
        return remainingNanos() == 0L;
    }
}
```

This is an illustrative helper for finite budgets. `Duration.toNanos()` throws `ArithmeticException` when the value is too large; production code should translate that error into an appropriate validation failure. Subtracting `nanoTime()` from the deadline works as long as the budget stays below half the `long` range, as enforced above.

Never transmit `endNanos` directly to another process: `nanoTime()` is meaningful only within the same clock domain/process. Across a network or message broker, pass a UTC timestamp deadline or remaining budget with explicit clock-skew rules; each receiving service converts it into a local monotonic deadline.

## 5. Cancellation must propagate down the operation tree

A request commonly builds a tree of work: a parent request invokes child services, each spawning queries, HTTP calls, or async tasks. When the parent is cancelled, unneeded children must also receive the cancellation signal.

```mermaid
flowchart TD
    A[Request parent deadline/cancel] --> B[Service A]
    A --> C[Service B]
    B --> D[Database query]
    B --> E[HTTP call]
    C --> F[Async task]
    D --> G[Rollback / close statement / return connection]
    E --> H[Cancel exchange / close body]
    F --> I[Stop work / release lease]
```

Each node must retain handles to its child operations so it can cancel them. If you pass only a numeric timeout without keeping a handle or cancellation token, the parent may have no way to ask children to stop early.

The cancellation tree must also work in reverse: when one child fails and business rules do not need remaining branches, the parent can cancel siblings. If partial results are acceptable, do not cancel still-useful branches.

## 6. Cancellation is cooperative

In Java, there is no general, safe way to forcibly stop an arbitrary thread instantaneously. `Thread.stop()` is not a valid cancellation mechanism because it can terminate a thread while invariants or locks are inconsistent.

Cancellation is typically cooperative:

- Interrupt the running thread if the API supports it.
- Set a cancellation flag/token checked periodically by code.
- Invoke library cancel APIs such as `Statement.cancel()` or HTTP exchange cancellation.
- Close operation-owned resources when closing unblocks I/O.
- Rely on driver-level or network timeouts so operations self-terminate.

CPU-bound code should check interrupts/tokens at safe checkpoints, such as between batches or chunk-processing loops. Blocking code should use timeout/cancel-capable APIs or owner-controlled resource closing to wake blocked waits.

Cancellation does not guarantee a remote server stopped processing. An HTTP request may have reached the server before client cancellation. For operations with side effects, rely on idempotency keys or reconciliation to resolve unknown outcomes.

## 7. Respect interrupt status

Many Java APIs throw `InterruptedException` and clear the interrupt status when throwing. If the current layer cannot propagate the exception, restore the status:

```java
try {
    blockingQueue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new OperationCancelledException("Worker interrupted", interrupted);
}
```

If the method can declare `throws InterruptedException`, usually propagate it upward so the owner layer decides cleanup and termination.

Never catch `InterruptedException`, discard it, and continue normal execution. Doing so prevents shutdowns, timeouts, and cancellations from stopping workers on time.

`Thread.interrupted()` reads and clears the interrupt status; `Thread.currentThread().isInterrupted()` checks without clearing. Use the right method to avoid accidentally swallowing cancellation signals.

## 8. Cancelling a task run via Future

With `ExecutorService.submit()`, `Future.get(timeout, unit)` only limits how long the caller waits. On timeout, the task does not stop automatically; the caller must request cancellation:

```java
<T> T awaitWithTimeout(Future<T> future, Duration timeout)
        throws InterruptedException, ExecutionException, TimeoutException {
    long timeoutNanos = timeout.toNanos();
    if (timeoutNanos < 0) {
        throw new IllegalArgumentException("timeout must not be negative");
    }
    try {
        return future.get(timeoutNanos, TimeUnit.NANOSECONDS);
    } catch (TimeoutException timeoutFailure) {
        future.cancel(true);
        throw timeoutFailure;
    } catch (InterruptedException interrupted) {
        future.cancel(true);
        throw interrupted;
    }
}
```

`cancel(true)` requests interrupting the running thread if the `Future` implementation supports it; it does not guarantee immediate termination. Workers must inspect interrupts, use interruptible/cancellable APIs, and close resources in `finally`.

This example assumes `timeout` is a finite `Duration` convertible to nanoseconds; `toNanos()` throws `ArithmeticException` for huge values. Because the method propagates `InterruptedException` to the caller, it does not restore the interrupt flag before rethrowing; layers catching it without rethrowing must restore the status per the previous section.

If a task has not started and remains in the executor queue, the task body will not run, so its internal `finally` block never executes. Code reserving permits, buffers, or byte budgets prior to submission must have a cleanup path when submission is rejected or the `Future` is cancelled before the task takes ownership.

If the caller times out and releases a permit in the caller's `finally` while the worker is still running, the semaphore can hand that same capacity to another task and violate the real limit. Permits must be held by the worker/resource owner until work actually finishes.

## 9. CompletableFuture timeout does not cancel the source operation

`CompletableFuture.orTimeout()` completes the future with `TimeoutException` when time expires. It does not guarantee the underlying computation, HTTP request, or I/O has stopped.

Likewise, `completeOnTimeout()` completes the future with a fallback value. That decides the result observed by the caller; it does not reclaim resources of the background operation.

`CompletableFuture.cancel(true)` should also not be treated as a reliable way to interrupt the thread executing a computation. A `CompletableFuture` does not necessarily own the thread or handle of the underlying operation.

When true cancellation is required, retain an explicit handle to the source operation:

```java
CompletableFuture<Result> source = startRemoteOperation();
CompletableFuture<Result> exposed = source.thenApply(result -> result)
        .orTimeout(500, TimeUnit.MILLISECONDS);

exposed.whenComplete((value, failure) -> {
    if (failure instanceof TimeoutException) {
        cancelRemoteOperation(); // Specific cancel API for the source operation.
    }
});
```

This illustrates the pattern. In production code, timeout failures may be wrapped in `CompletionException`; unwrap the cause before classifying. Also handle the race where `source` completes right as timeout fires, avoiding cancelling an already completed operation or releasing resources twice.

## 10. Propagating cancellation across chained CompletableFutures

When a future spawns child stages, cancelling the final future does not necessarily cancel upstream stages or running I/O. Store source handles and design explicit cancellation propagation.

Example management structure:

```java
final class RequestWork {
    private final List<CancelableOperation<?>> children =
            new CopyOnWriteArrayList<>();
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void register(CancelableOperation<?> child) {
        if (cancelled.get()) {
            child.cancel();
            return;
        }
        children.add(child);
        if (cancelled.get() && children.remove(child)) {
            child.cancel();
        }
    }

    void cancel() {
        if (cancelled.compareAndSet(false, true)) {
            children.forEach(CancelableOperation::cancel);
        }
    }
}
```

`CancelableOperation` is an application-defined abstraction wrapping a `Future`, HTTP call, database statement, or stream. The example highlights handling the race between `register` and `cancel`: a child registered concurrently while the parent is being cancelled must still receive cancellation.

A production implementation must unregister completed children, handle exceptions from individual `cancel()` calls, and avoid retaining references to finished operations. If thousands of children exist, bound cancellation fan-out so cleanup itself does not create a massive concurrent spike.

## 11. Propagating deadlines to HTTP clients

Every HTTP call should receive the remaining budget from its parent request. Example using JDK `HttpClient`:

```java
long remainingNanos = deadline.remainingNanos();
if (remainingNanos == 0L) {
    throw new TimeoutException("Request deadline expired");
}

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofNanos(remainingNanos))
        .GET()
        .build();

CompletableFuture<HttpResponse<InputStream>> exchange =
        httpClient.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream());
```

With streaming bodies, once response headers arrive, the application owns the `InputStream` and must close it upon finishing reads, timeout, or cancellation. Never leave body streams open after a request is cancelled.

When the caller times out, cancel the exchange and close the body if created. HTTP client cancellation is best-effort; the server may have received the request and continued processing. Request timeouts must also be understood per the exact semantics of the JDK/`BodyHandler` in use; if the body is consumed after the response is returned, enforce a dedicated body read time limit or an overall deadline covering the full consumption lifecycle.

## 12. Propagating cancellation to JDBC

JDBC offers several mechanisms to help stop queries:

- `Statement.setQueryTimeout(seconds)` sets a query timeout per driver/database semantics.
- `Statement.cancel()` asks the driver to cancel a running statement.
- Transaction rollback when an operation fails and the transaction can still be rolled back.
- Closing the connection owned by the transaction owner to return it to the pool or discard unsafe connections.

Example:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try (PreparedStatement statement = connection.prepareStatement(SQL)) {
        statement.setQueryTimeout(2);
        try {
            executeWork(statement);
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
```

This example configures query timeout and rolls back on failure. External cancellation can invoke `Statement.cancel()` via a handle to the active statement, though this API is best-effort with driver-dependent semantics and latency; it does not replace rollback or close. If `commit()` was sent and the acknowledgement was lost, transaction outcome may be uncertain; subsequent rollback cannot guarantee undoing a commit already confirmed by the database.

Never close a connection from an arbitrary thread if it is shared or ownership is unclear. The transaction owner must decide cancel, rollback, and close; if the connection fails or rollback does not succeed, the pool must discard it according to pool mechanics.

## 13. Closing resources to unblock I/O

Some blocking I/O calls do not respond immediately to interrupts. If an operation is blocked reading a socket, closing the operation-owned socket/channel may unblock it; effectiveness depends on the API, platform, and I/O state.

Ownership examples:

| Resource | Common stop/cleanup method | Notes |
|---|---|---|
| HTTP body `InputStream` | Close stream when no longer reading | Return/close response body per client contract |
| `Socket`/`SocketChannel` | Close operation-owned socket/channel | Never close sockets shared by other operations |
| `FileChannel` | Close channel | Ensure no other task still uses the channel |
| `Statement` | Query timeout/cancel then close | Driver dictates how promptly query stops |
| `Connection` | Roll back if needed, then close/return | Pool proxy `close` normally returns the logical connection |
| Direct/native buffer | Release via owning allocator | Standard `ByteBuffer` lacks a portable public close |
| Semaphore/lease | Release only when resource is no longer held | Never release merely because caller stopped waiting |

Never use an external timeout thread to close arbitrary resources without checking ownership. Closing a shared resource breaks other operations and violates pool invariants.

## 14. Ownership determines who must clean up

Every resource needs a single clear owner. The owner is responsible for:

1. Allocating or borrowing the resource.
2. Explicitly transferring ownership if handed off to a child task.
3. Receiving cancellation and halting resource use.
4. Closing/rolling back/releasing exactly once.
5. Recording cleanup errors without masking the primary failure.

Example: a request handler opens an `InputStream` and hands it off to an async task. Once ownership transfers, the handler must not close the stream when returning; the task must close it upon completion or cancellation. If submission is rejected before the task accepts ownership, the handler must still close the stream.

Never store pool-borrowed resources in singleton fields or static caches. Operation-owned resources must have lifecycles tied to that operation, not left to garbage collection.

## 15. Cleanup must run in finally or try-with-resources

For `AutoCloseable` resources, use try-with-resources to guarantee closing on success, exception, and cancellation paths:

```java
Result process(Request request) throws Exception {
    try (InputStream input = openInput(request);
         OutputStream output = openOutput(request)) {
        return transform(input, output);
    }
}
```

When the block exits, resources close in reverse declaration order. If processing throws an exception and `close()` also throws, the cleanup exception is attached as suppressed to the primary failure.

For leases that do not implement `AutoCloseable`, use `try/finally` or build an `AutoCloseable` wrapper to prevent missed releases. Never call release in multiple independent branches without an exactly-once guard.

## 16. Caller timed out while worker keeps running: who holds the permit?

This is a common mistake that breaches concurrency limits:

1. Caller acquires a semaphore permit.
2. Caller submits a task and waits 200 ms.
3. Caller times out and releases the permit in `finally`.
4. Worker runs for 2 more seconds because it ignores interrupts.
5. A new request acquires the released permit while the old task still holds buffers/sockets.

As a result, actual concurrent operations exceed the permit limit. Limits hold only when permits stay attached to the resource owner and are released only after the worker stops and finishes cleanup.

If the caller is only responsible for waiting on the result, the caller should not retain ownership of the task's permit after handing off work. The task holds the lease in `try/finally`; the caller cancels the task and stops waiting, while the lease is released only when the task genuinely ends.

If the worker cannot stop immediately, the system must still count it as in-flight. Reject new work or wait for resources; never assume a timeout makes capacity immediately available.

## 17. Tasks cancelled before starting

When submitting a task, an application may pre-reserve buffers, byte budgets, or semaphore permits. If the executor rejects the submission or the `Future` is cancelled while still queued, the task body never runs and its `finally` block cannot release the reservation.

Define ownership transitions explicitly:

```text
Caller owns reservation
        |
        +-- submit rejected/cancelled before start --> caller releases
        |
        +-- task starts and accepts ownership ------> task releases in finally
```

Races between cancellation and task start must be resolved via a state machine or atomic ownership transfer. Neither let both caller and task release, nor let both assume the other will release.

With `ThreadPoolExecutor`, `remove(task)` or `purge()` helps evict cancelled tasks from queues, though semantics must be checked and they do not replace ownership cleanup. Bounded queues and rejection handlers remain necessary to keep backlogs bounded.

## 18. Cancellation in multi-stage pipelines

A streaming pipeline may read from a socket, decode, transform, write to disk, and upload. When the deadline expires:

1. Stop requesting/reading new chunks from the producer.
2. Signal cancellation so CPU-bound stages stop at checkpoints.
3. Cancel pending child futures/operations.
4. Close pipeline-owned streams/channels to unblock I/O where appropriate.
5. Wait for child tasks to stop within a finite grace period.
6. Release buffers, reference counts, and byte budgets after the final consumer exits.
7. Remove unprocessed queue entries or buffers.
8. Return worker/connection permits only after resources have genuinely been reclaimed.

If a pipeline passes buffers between stages, producers must not reuse a buffer before the final consumer finishes. With reference-counted buffers, every retain/ownership transfer must pair with a matching release.

Never clear a queue and free all buffers immediately upon parent timeout while a worker is still reading those buffers. Cancellation must coordinate with ownership rather than flipping a single global boolean.

## 19. Graceful cancellation and hard stop policies

Cleanup can take time, especially when drivers or native libraries respond slowly. Define two milestones:

- **Cancellation grace period:** time given to operations to stop cooperatively, finish rollback, and close resources.
- **Hard deadline:** point at which the service can no longer hold workers/resources for that operation.

Past the grace period, the system may close operation-owned resources or mark connections/native handles for eviction per contract. There is no general safe way to forcibly kill a Java thread executing arbitrary code.

For unstoppable tasks, cap the count of hung tasks, isolate executors/bulkheads, and alert. Process restart can be a last resort for unrecoverable resources, not a substitute for business-level cleanup and idempotency.

## 20. Timeouts and retries must share a single deadline

If an operation has a 2-second deadline, do not perform three retries of 2 seconds each and treat total elapsed time as 2 seconds. Every attempt, backoff, and cleanup draws from the same budget.

Example:

```text
Total deadline: 2,000 ms
Attempt 1:        500 ms
Backoff:          100 ms
Attempt 2:        600 ms
Backoff:          150 ms
Attempt 3:        400 ms
Cleanup:          100 ms
------------------------
Total:          1,850 ms
```

If 150 ms remain, start the next attempt only if it can complete inside the remaining budget while still preserving cleanup time. Never schedule a retry whose target execution time falls past the deadline.

Cancellation caused because the caller no longer wants the result should generally not be retried. An attempt timeout may be retried if the error is transient, the operation is idempotent, and retry budget/deadline remain. A timeout never proves remote side effects did not occur.

## 21. Never retry blindly when remote outcomes are unknown

An HTTP call may have been processed by the server while the response was lost. Client timeouts and connection cancellations cannot prove the server did not commit side effects.

Before retrying:

- Distinguish timeouts before sending the request from timeouts after the request may have reached the server.
- Reuse a stable idempotency key across attempts.
- For stateful operations, query operation status by operation ID before resending.
- If status cannot be determined, use reconciliation/compensation instead of blind retries.
- Never rotate idempotency keys across retries.

For databases, errors during `commit()` leave transaction outcomes uncertain. Best-effort rollback and connection close are cleanup steps; they do not prove a commit did not succeed.

## 22. Service shutdown is also a form of cancellation

During service shutdown or deployment:

1. Stop accepting new requests/tasks.
2. Stop consuming new messages or pause consumers.
3. Enforce deadlines/cancellation for active operations per policy.
4. Wait for in-flight requests/tasks to finish within the grace period.
5. Cancel remaining work and close service-owned resources.
6. Roll back incomplete transactions where possible.
7. Close pools, executors, buffer allocators, and network clients in dependency order.
8. Log tasks/resources that failed to stop before process exit.

Closing a connection pool before its borrowing workers stop causes in-flight tasks to fail mid-flight. Shutdown order must follow ownership relationships: stop producers first, drain/cancel consumers, wait for borrowers to return resources, and then close pools.

## 23. Logging and metrics for cancellation and cleanup

Track both cancellation signals and cleanup outcomes:

| Metric | Meaning |
|---|---|
| `operation_started_total` | Number of operations started |
| `operation_completed_total` | Number of operations completed normally |
| `operation_timeout_total` | Number of operations hitting deadline |
| `operation_cancel_requested_total` | Number of cancel requests issued |
| `operation_cancel_acknowledged_total` | Number of operations confirmed stopped |
| `operation_cancel_duration` | Time from cancel request to stop |
| `operation_still_running_after_timeout` | Tasks still running after caller timeout |
| `resource_cleanup_failure_total` | Close/rollback/release failures |
| `resource_hold_duration` | Resource hold duration |
| `pool_active_after_cancel` | Active resources remaining after cancellation |
| `executor_cancelled_queue_tasks` | Cancelled tasks remaining in or removed from queue |
| `interrupt_ignored_total` | Workers ignoring interrupts if measurable |

Logs should capture request/operation ID, parent ID, remaining deadline, cancellation reason, child operation, resource type, and cleanup result. Never log sensitive payloads or credentials.

A critical signal is the gap between `cancel_requested` and `cancel_acknowledged`. If this gap widens, workers may be ignoring interrupts, I/O may lack timeouts, or cleanup may be hanging.

## 24. Testing cancellation and resource reclamation

A test suite must verify resource state after timeouts, not only assert that the caller received `TimeoutException`:

1. CPU-bound tasks inspect interrupts/tokens and stop at checkpoints.
2. Blocking queue/socket reads exit on interrupt or resource close per contract.
3. Future timeout triggers `cancel(true)` and workers clean up in `finally`.
4. `CompletableFuture` timeout is not mistaken for stopping the source operation.
5. Parent cancellation propagates to all active children.
6. Children registered concurrently with parent cancellation still receive the signal.
7. When caller times out while worker runs, permits are not released prematurely.
8. Tasks cancelled/rejected before starting still release reservations.
9. Races between task start and cancellation cause neither double release nor leaks.
10. HTTP body streams are closed after timeout/cancellation.
11. JDBC query cancel/timeout/rollback are verified against real drivers.
12. Cleanup exceptions are preserved as suppressed without losing primary errors.
13. Retries stay within the overall deadline and do not needlessly retry cancellations.
14. Remote timeouts with unknown side effects are protected by idempotency.
15. Shutdown drains/cancels in proper dependency order.
16. After soak tests, active leases/connections/threads do not creep upward across repeated timeouts.

Use latches/barriers or controllable fake operations to precisely coordinate task start, resource acquisition, timeout, and cleanup. Avoid relying solely on `Thread.sleep()`, which makes tests flaky. Integration tests must use production-representative HTTP/JDBC clients and drivers to verify actual cancellation semantics.

## 25. Common mistakes

- **Treating timeout as cancellation:** caller stops waiting while worker keeps running. Send cancellation and measure termination time.
- **Cancelling only the outermost future:** child I/O can continue. Keep handles and propagate cancel to the source.
- **Treating `orTimeout()` as source cancellation:** future timeout does not prove network/database stopped. Invoke concrete cancel APIs.
- **Assuming `CompletableFuture.cancel(true)` interrupts workers:** `CompletableFuture` does not necessarily own the thread. Keep handles to source operations.
- **Swallowing `InterruptedException`:** workers cannot shut down/cancel. Propagate or restore interrupts.
- **Releasing permits on caller timeout:** task still runs and holds resources. Resource owners release after real cleanup.
- **Expecting tasks cancelled before start to clean up in `finally`:** task body never runs so `finally` is skipped. Callers/coordinators clean up reservations.
- **Closing shared resources from timeout threads:** breaks unrelated operations. Only owners close resources per contract.
- **Cancelling without closing streams/statements:** blocking I/O can keep waiting. Use matching timeout/cancel/close APIs.
- **Unbounded cleanup:** close/rollback can hang. Enforce grace periods, metrics, and policies for unsafe resources.
- **Retrying after every timeout:** remote side effects may have completed. Use idempotency and reconciliation.
- **Granting children longer deadlines than parents:** work continues after original request expires. Always take minimum remaining budget.
- **Transmitting `nanoTime()` over the network:** incompatible clock domains. Propagate contracted timestamps/deadlines and convert locally to monotonic time.
- **Closing pools before workers:** running tasks lose resources. Stop producers, drain/cancel workers, then close pools.

## 26. Design checklist

- Does every request have a clear overall deadline?
- Are child timeouts capped by the remaining parent deadline?
- Are deadlines measured using a monotonic clock within each process?
- Does cancellation have handles/tokens to propagate to children?
- Do CPU loops have checkpoints checking interrupts/cancellation?
- Does blocking I/O have appropriate timeout/cancel/close paths?
- Are `Future` and `CompletableFuture` semantics properly understood?
- Do resource owners hold leases until tasks genuinely stop?
- Do tasks cancelled/rejected before starting clean up reservations?
- Are races between cancellation and ownership transfer handled exactly-once?
- Do owners properly clean up streams, statements, connections, channels, and buffers?
- Are rollback/close failures recorded without hiding primary errors?
- Do retries share the deadline and carry an idempotency key?
- Does shutdown stop producers, drain/cancel workers, and close pools in order?
- Do metrics distinguish cancel requested, cancel acknowledged, and cleanup failures?
- Have timeouts/cancellations been tested against real clients, drivers, and runtimes?

## 27. Conclusion

A timeout only limits waiting time; cancellation is the request to stop work, and cleanup is the owner's duty to reclaim resources. These three pieces must be designed together. Overall deadlines must propagate to child operations, local timeouts must not exceed remaining budgets, and cancellation must follow the operation tree.

In Java, interruption and cancellation are largely cooperative. `Future.cancel(true)` can request interrupting a worker, whereas `CompletableFuture.orTimeout()` or `completeOnTimeout()` does not automatically stop source operations. Retain handles to HTTP/JDBC/I/O operations, invoke appropriate timeout/cancel APIs, and close resources managed by their rightful owners.

Crucially, a caller timeout does not mean the worker finished. Permits, buffers, connections, and leases may be released only after tasks genuinely stop using them. Tasks cancelled before starting require a dedicated cleanup path; once ownership transfers, workers clean up in `finally`. Combining deadlines, cancellation propagation, idempotency, bounded grace periods, and metrics prevents timeouts from turning into resource leaks or concurrency limit breaches.
