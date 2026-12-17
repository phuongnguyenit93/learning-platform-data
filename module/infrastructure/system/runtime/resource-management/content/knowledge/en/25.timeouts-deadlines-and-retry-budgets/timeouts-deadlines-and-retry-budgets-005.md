# Distinguishing Wait Timeouts from Execution Termination

A timed-out request does not mean the underlying work has stopped. The caller may have received a `TimeoutException` or HTTP 504 while the worker is still running, the query is still holding a database connection, the socket is still reading, and buffers are still held. If an application treats a timeout as proof that the operation ended and returns resources to the pool, the old task may keep using a resource already handed to a new task.

Distinguish three events:

1. **Caller timeout:** the caller stops waiting for a result after the allowed duration.
2. **Cancellation requested:** the application sends a request to cancel the operation.
3. **Operation terminated:** the work has genuinely stopped and is no longer accessing its resources.

These three events may occur close together, but they are not synonymous. Cancellation is often only a best-effort request; the operation must cooperate or the API must expose an abort mechanism. Resources may be released only when the owner confirms the operation has ended or has been safely aborted.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: managing application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, configure timeouts, bound load, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus here is managing deadlines, cancellation, and resource lifetimes when work fails to finish on time.

## 1. Timeouts do not automatically stop operations

A timeout typically limits how long a caller is willing to wait for a step. It does not necessarily govern the lifecycle of the running work.

Example:

~~~text
T=0 ms      Request starts DB operation
T=100 ms    Caller deadline expires
T=100 ms    Caller returns timeout to client
T=100+ ms   DB query keeps running, worker still holds connection
T=800 ms    Query finally finishes or is genuinely cancelled
T=800 ms    Owner rolls back/closes connection and releases buffers
~~~

If the application returns the connection to the pool at T=100 ms while the query is still running, another borrower can receive a connection actively used by the old task. This can lead to concurrent access, corrupted transaction state, or inconsistent data.

Timeouts still have value: they bound wait time, let the system return error responses promptly, and trigger the cancellation policy. However, operation state after a caller timeout must be tracked separately.

## 2. Three states to track

| State | Meaning | Safe to release resources yet? |
|---|---|---|
| Waiting | Caller is waiting for the result | No |
| Timed out | Caller ran out of wait time | No, operation may still be running |
| Cancellation requested | Cancellation signal was sent | No, must wait for operation to stop |
| Cancelled before start | Task never started and was removed from execution | Yes, if the task will never be run by the executor |
| Terminated/completed | Operation finished and cleanup completed | Yes |
| Aborted/quiescent | API confirmed operation stopped and no longer accesses resources | Yes |

`Future.isDone()` or a completed future state does not always prove underlying I/O or remote work has stopped. With `FutureTask`, `cancel(true)` can mark the future cancelled/done right after sending an interrupt while inner code continues running if it ignores interrupts. A future may also represent only the caller's view while the real operation is managed by another component.

Use a state machine or single owner to track the lifecycle:

~~~text
CREATED -> RUNNING -> COMPLETED -> CLEANED
                |
                +-> TIMEOUT_OBSERVED
                |        |
                |        +-> CANCEL_REQUESTED
                |                  |
                |                  +-> TERMINATED -> CLEANED
                |                  |
                |                  +-> STILL_RUNNING -> wait/abort policy
                |
                +-> FAILED -> CLEANED
~~~

A timeout is an observation from the caller's side. It must never transition a resource owner directly to `CLEANED`.

## 3. Distinguishing timeouts, deadlines, and cancellation

- **Timeout:** maximum duration for a single operation or wait, such as a 500 ms connect timeout.
- **Deadline:** the final point in time beyond which the entire work may no longer continue, such as completing within 2 seconds of request arrival.
- **Cancellation:** a request to stop work before it completes naturally.
- **Termination:** the state where the operation has genuinely stopped.

Timeouts are usually configured per layer. A deadline is the shared budget across layers. Cancellation is the action triggered when the deadline expires or the caller no longer needs the result.

Example of a request with a 3-second deadline:

| Stage | Target budget |
|---|---:|
| Admission/queue wait | up to 300 ms |
| Connection acquisition | up to 300 ms |
| Query | up to 1,200 ms |
| External service call | up to 700 ms |
| Serialize/response and headroom | remainder |

Values are illustrative. Never sum independent timeouts and allow the total to exceed the deadline. Every step must draw from the remaining time of the shared deadline.

## 4. Deadlines must be propagated across the request

If every layer starts a fresh timeout, a request can run far longer than the SLA:

~~~text
API timeout 2 s
  -> queue timeout 2 s
      -> DB timeout 2 s
          -> HTTP timeout 2 s
~~~

Four sequential steps can consume nearly 8 seconds. A shared deadline prevents layers from re-granting the full budget.

### 4.1. Use a monotonic clock to compute remaining time

Within a single process, use `System.nanoTime()` to measure elapsed time and calculate relative deadlines. `System.currentTimeMillis()` is a wall clock that can jump during time synchronization or manual clock adjustments.

~~~java
long startedAt = System.nanoTime();
long budgetNanos = Duration.ofSeconds(2).toNanos();
long deadlineNanos = startedAt + budgetNanos;

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}

if (remainingNanos() <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}
~~~

This is an illustrative snippet; in production code, store these fields in a request context object and guard against overflow when accepting very large durations. Subtracting two `nanoTime` readings works for measuring intervals within a single process as long as the budget is smaller than the counter's wrap-around range.

Never send raw `nanoTime` values to another process because each process/host has its own origin. Over the network, send the sender-computed remaining timeout or an absolute deadline on an agreed clock. The receiver must subtract elapsed time, enforce local caps, and account for clock skew when using wall-clock deadlines.

### 4.2. APIs should accept a deadline or remaining budget

Internal APIs should accept an explicit deadline or budget:

~~~java
Result loadCustomer(CustomerId id, Deadline deadline);
~~~

Each layer computes remaining time before starting the next step:

~~~java
Duration remaining = deadline.remaining();
if (remaining.isZero() || remaining.isNegative()) {
    throw new RequestDeadlineExceededException();
}
databaseClient.query(sql, remaining);
~~~

Do not create a fresh deadline from `Duration.ofSeconds(2)` at every layer. If a step requires its own cap, use the lesser of that step's configured timeout and the overall remaining budget.

## 5. Different timeout layers have different effects

| Timeout | What does it bound? | What does it NOT guarantee? |
|---|---|---|
| Admission timeout | Time waiting to be admitted into the system | Does not stop tasks already admitted |
| Queue wait timeout | Time waiting for a worker/consumer | Does not stop running tasks |
| Pool acquisition timeout | Time waiting for a connection/resource | Does not cancel operations once borrowed |
| DNS/connect timeout | Time to resolve/connect | Does not bound the entire request |
| TLS handshake timeout | Time for TLS handshake | Does not stop processing after handshake |
| Socket/read timeout | I/O wait interval per API semantics | Not necessarily total operation duration |
| Query timeout | Time a statement may run per driver | Does not guarantee the server stopped immediately |
| Transaction timeout | Transaction lifetime per framework/database | Does not automatically stop code outside the transaction |
| Request deadline | Overall request budget | Does not automatically clean up resources |
| Shutdown deadline | Time the app waits for tasks when shutting down | Does not guarantee uncooperative tasks stop on their own |

Read client, driver, and framework semantics carefully. The same property name `readTimeout` across two libraries can behave differently: timeout for a single read, silence gap between bytes, or total response duration.

## 6. Java interruption is a cooperative mechanism

`Thread.interrupt()` sets the thread's interrupt status and can wake certain blocking operations. It does not forcibly terminate a thread immediately.

Tasks must:

- Check interrupts at safe checkpoints.
- Use blocking APIs that support interruption where appropriate.
- Propagate interruption down to cancellable child steps.
- Stop starting new work once cancellation arrives.
- Clean up resources in `finally` or try-with-resources.

### 6.1. Never swallow InterruptedException

~~~java
void processTasks() {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            Task task = queue.take();
            process(task);
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        // Exit worker lifecycle after necessary cleanup.
    }
}
~~~

Methods such as `BlockingQueue.take()` throw `InterruptedException` and clear the interrupt status when thrown. If you cannot declare `throws`, generally restore the flag via `Thread.currentThread().interrupt()` after cleanup. Never catch the exception and continue looping as if nothing happened.

### 6.2. Cancellation-aware tasks

~~~java
Result process(Input input) throws InterruptedException {
    try (InputStream stream = openStream(input)) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Task cancelled");
            }

            int count = readNextChunk(stream);
            if (count < 0) {
                break;
            }
            processChunk();
        }
        return buildResult();
    }
}
~~~

This example reacts only at checkpoints. If `readNextChunk()` blocks in an API that ignores interrupts, the loop cannot check status until that call returns. You need timeouts or close/abort handles per the API contract to wake blocked I/O.

## 7. Future.get(timeout) does not automatically cancel the task

With `ExecutorService`, `Future.get(timeout, unit)` bounds how long the caller waits for a result. When it expires, it throws `TimeoutException`; the task may still be running.

~~~java
Future<Result> future = executor.submit(() -> performOperation());

try {
    return future.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true); // Sends interrupt request; does not prove task stopped.
    throw new ServiceTimeoutException(timeout);
}
~~~

`cancel(true)` requests interrupting the executing thread if the implementation supports it. The task must cooperate; if it ignores interrupts or is inside an uninterruptible native/remote call, work may continue.

`cancel(false)` does not request interrupting a running task. If the task has not started yet, cancellation may prevent execution; if already running, it may continue.

With `ThreadPoolExecutor`, a cancelled `FutureTask` sitting in the work queue can keep holding payloads and captured objects until a worker dequeues it. Use `remove(task)` or `purge()` when appropriate to clear cancelled tasks from the queue. If the task reserved connections, buffers, or permits before submission, clean up reservations only after confirming the task will not run; running tasks must clean up inside their owner scope.

### 7.1. Releasing resources in the owner task

~~~java
Result executeWithTimeout() throws InterruptedException, ExecutionException {
    Callable<Result> task = () -> {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(SQL)) {
            statement.setQueryTimeout(2);
            return executeQuery(statement);
        }
    };

    Future<Result> future = executor.submit(task);
    try {
        return future.get(3, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new ServiceTimeoutException(timeout);
    }
}
~~~

When the interrupt is handled and the task exits its scope, try-with-resources closes the statement and connection. If the driver ignores interrupts and the query keeps running, the task keeps holding the resource until the driver/API finishes or is safely aborted. Caller timeout logic must never close a connection actively used by the task.

## 8. CompletableFuture timeout does not cancel the supplier

`CompletableFuture.orTimeout()` completes the future with `TimeoutException` upon expiration. It does not guarantee the supplier running in an executor is interrupted or stopped.

`completeOnTimeout()` likewise completes the future with a fallback value when time expires; the underlying operation may keep running.

If a future is shared among multiple callers, one caller timing out must not arbitrarily cancel the shared operation while other callers still need the result.

### 8.1. Separating caller views from shared operations

~~~java
CompletableFuture<Result> sharedOperation = loadOnce();

CompletableFuture<Result> callerView = new CompletableFuture<>();
sharedOperation.whenComplete((value, failure) -> {
    if (failure != null) {
        callerView.completeExceptionally(failure);
    } else {
        callerView.complete(value);
    }
});

return callerView.orTimeout(500, TimeUnit.MILLISECONDS);
~~~

The timeout only completes `callerView`; it does not directly complete or cancel `sharedOperation`. A caller can stop waiting individually while the shared operation continues for other callers or cache warming. If you want to cancel the shared operation when zero waiters remain, maintain a waiter count and a synchronized policy confirming no dependent consumers remain.

## 9. I/O requires API-specific cancellation mechanisms

Not every blocking call stops when a thread is interrupted:

- Classic `Socket` reads can be woken by closing the socket, though closing must be coordinated by the owner to avoid closing a resource legitimately used elsewhere.
- `SocketChannel` and certain channels support interruption under specific semantics; interruption can close the channel and throw `ClosedByInterruptException`.
- Async channels use completion/cancellation APIs; wait for the operation to reach a terminal state before recycling buffers.
- HTTP clients may expose request cancellation handles, but verify how deeply they stop exchanges, body publishers/subscribers, and sockets.
- Native file/network calls or third-party libraries may ignore Java interrupts.

Closing a resource to cancel I/O is only safe when the cancellation owner controls that resource's lifecycle. Never close a socket shared across multiple requests just because one caller timed out.

## 10. Database query timeouts and Statement.cancel

JDBC provides `Statement.setQueryTimeout(seconds)` and `Statement.cancel()`, though actual behavior depends on the driver and database. Query timeout asks the driver to cancel the statement when the threshold is exceeded; it does not guarantee every database stops instantaneously or automatically rolls back transactions as business logic requires.

Typical workflow needed:

1. Set query timeout below the remaining request deadline.
2. When the deadline expires, call `Statement.cancel()` if supported by the driver.
3. Wait for execute/cancel to complete per driver contract.
4. Roll back the transaction if transaction state requires it.
5. Close the statement and connection from the owner scope.
6. Monitor active pool count and database session/query state.

Never assume a caller thread invoking `cancel()` means the query has stopped. If the driver does not respond, rely on network/driver-level timeouts and connection pool protections; never recycle a connection with an unfinished operation.

## 11. Remote timeouts can leave side effects behind

An HTTP request submitting a payment or creating an order may time out on the client after the server already executed it and the response was lost. The client does not know whether the operation succeeded or failed.

This is an **unknown outcome**, not proof that the server did not execute the work.

~~~text
Client sends POST /payments
          |
          v
Server commits payment
          |
          v
Response lost / client timeout
          |
          v
Client sees timeout, server side effect already happened
~~~

If the client retries blindly, it can create duplicate payments or orders. For operations with side effects:

- Use a stable idempotency key or operation ID across retries.
- Let clients look up operation status after a timeout.
- Design the server to persist results keyed by idempotency key within an appropriate transaction.
- Never rotate the idempotency key between retries of the same logical operation.
- Distinguish errors before sending the request from timeouts after the request may have reached the server.

HTTP client cancellation usually only stops waiting or closes the client-side transport. It cannot roll back side effects already committed on the server.

## 12. Resource ownership during timeouts and cancellation

Every operation must have an owner responsible for ending the resource lifecycle:

| Resource | Owner | Release only when |
|---|---|---|
| JDBC connection | Task/transaction scope | Statement/query finishes, appropriate rollback/commit completes, and close runs |
| HTTP response body | Request exchange/body consumer | Body is consumed or exchange is aborted per contract |
| Socket/channel | Component owning the channel | I/O has stopped and no valid borrowers remain |
| ByteBuffer/ByteBuf | Pipeline stage or reference owner | Async I/O/consumer finished; owner's reference is released |
| Queue task payload | Queue/worker per handoff contract | Task completes, is dropped, or is cancelled before starting |
| Semaphore permit | Operation that reserved the permit | Operation finishes or reservation is cancelled before start |

Timeout handlers should not directly release resources belonging to running operations. They send a cancellation signal; the owner task performs cleanup after stopping. If an operation cannot be stopped, keep its resources accounted for separately, mark it as orphaned/in-flight, and apply admission control so orphaned work cannot grow unboundedly.

### 12.1. Cancellation must be idempotent

Timeouts, client disconnects, shutdowns, and operator cancellations can occur almost simultaneously. The cancellation path must be safe to invoke multiple times:

- Only one transition moves the operation to cancellation requested.
- Only one owner performs cleanup.
- Completion after cancellation does not trigger a second release.
- Disposed resources are never reused.
- Late callbacks recognize the operation is already terminal.

Use atomic state transitions or a cancellation coordinator. Avoid letting multiple independent callbacks call `close()` on resources that lack idempotent close semantics.

## 13. Orphan work: the caller left, yet the task keeps running

Orphan work is an operation still consuming resources even though no caller remains waiting for the result. It can continue holding:

- Worker threads or virtual threads.
- JDBC connections or HTTP connections.
- Sockets, file descriptors, and native buffers.
- Heap objects, request contexts, and tracing spans.
- Downstream concurrency and rate limits.

Monitor how many operations have timed out yet remain running, their ages, and the resources they hold. If orphan work rises, raising timeouts or adding retries worsens the incident.

Countermeasures:

- Cap concurrent in-flight and orphaned operations.
- Propagate cancellation down to supporting layers.
- Set per-operation timeouts on blocking dependencies.
- Use bulkheads to isolate slow dependencies.
- Do not start new retries while old attempts remain running unless governed by an idempotency/hedging policy.
- Alert when operations exceed deadlines while holding resources too long.

## 14. Retry budgets must fit within the overall deadline

A retry is a new operation or attempt after a failure. Each attempt consumes time, connections, threads, buffers, and downstream capacity. Unbounded retries push a failing backend under heavier load.

A retry policy should specify:

- **Max attempts:** maximum tries including the initial attempt.
- **Max elapsed time:** maximum total time spent on the operation.
- **Per-attempt timeout:** limit for each call.
- **Backoff:** increasing wait time between attempts.
- **Jitter:** spreading retries across clients.
- **Retryable error set:** retrying only errors known to be transient.
- **Retry budget:** quota or ratio of retries over a time window.
- **Idempotency:** protecting side effects when outcomes are unknown.

All retries must finish before the caller's deadline. If remaining time cannot cover backoff plus a useful attempt, stop retrying and return the error.

### 14.1. Calculate remaining budget before each attempt

~~~java
Result callWithDeadline(Deadline deadline) {
    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        Duration remaining = deadline.remaining();
        if (remaining.isZero() || remaining.isNegative()) {
            throw new RequestDeadlineExceededException();
        }

        Duration attemptTimeout = min(remaining, PER_ATTEMPT_TIMEOUT);
        try {
            return remoteCall(attemptTimeout);
        } catch (RetryableException failure) {
            if (attempt == MAX_ATTEMPTS) {
                throw failure;
            }

            Duration delay = backoffWithJitter(attempt);
            if (delay.compareTo(deadline.remaining()) >= 0) {
                throw new RequestDeadlineExceededException(failure);
            }
            sleepInterruptibly(delay);
        }
    }
    throw new IllegalStateException("unreachable");
}
~~~

This is pseudocode: `Deadline`, `min`, `backoffWithJitter`, and `sleepInterruptibly` are application helpers. `remoteCall` must genuinely accept and enforce the attempt timeout; putting a timeout only on the caller loop does not stop inner operations.

### 14.2. Do not retry every timeout

Timeouts can occur before sending the request, while connecting, after the server receives the request, or after the server commits side effects. Retry automatically only when:

- The failure is classified as transient.
- The operation is idempotent or uses an idempotency key.
- The previous attempt has terminated or policy permits controlled overlap.
- Deadline and retry budget remain.
- The backend is not in load-shedding or open-circuit state.

Never retry validation errors, authentication/configuration errors, or non-recoverable business errors.

## 15. Hedged requests are not free retries

Hedging sends a second copy of a request when the first is slow, aiming to reduce tail latency. However, the first request may keep running; both attempts can simultaneously consume connections, CPU, and backend capacity.

Consider hedging only when:

- The operation is idempotent.
- Concurrent hedges and hedge rate are capped.
- Losing attempts are cancelled and confirmed stopped before releasing resources.
- The backend has headroom; never hedge during overload.
- Results are chosen by a clear policy and side effects cannot execute twice.

Hedging can improve latency when capacity exists, but amplifies overload when downstream services are already slow.

## 16. System-wide shutdown and cancellation

When shutting down an application:

1. Stop accepting new requests/tasks.
2. Mark that no new deadlines are granted.
3. Request cancellation for tasks exceeding the shutdown deadline.
4. Wait for cooperative tasks to stop within a grace period.
5. Close dependencies/clients in order to unblock I/O where supported by APIs.
6. Drain queues and clean up tasks that never started.
7. Dispose shared resources only after borrowers have stopped.
8. Log any tasks/resources still alive past the shutdown deadline.

`ExecutorService.shutdownNow()` sends interrupts to running tasks and returns tasks that never started; it does not guarantee every running task has finished. Applications must clean up queued tasks and await termination within a deadline.

Never close shared pools or sockets prematurely while workers may still use them, unless closing is an intentional abort mechanism and workers handle the resulting errors.

## 17. Metrics distinguishing timeouts from still-running operations

| Metric | Question answered |
|---|---|
| Caller timeout count | How many callers ran out of wait time? |
| Cancellation requested count | How many operations received a cancel request? |
| Cancellation success/latency | How many operations actually stopped, and how long did it take? |
| Timed-out but running | How many operations kept running after caller timeout? |
| Orphan age | How long has the oldest orphaned operation been running? |
| In-flight operations | How many operations are currently executing? |
| Resource held after timeout | Which connections/buffers/sockets remain held? |
| Interrupt ignored/late completion | Are tasks ignoring interrupts or finishing late? |
| Queue age/depth | How long have tasks waited, and how many are pending? |
| Retry attempts/budget | Are retries amplifying load? |
| Dependency timeout | Did timeouts occur at admission, pool acquire, connect, query, or read? |

Track timeouts by dependency and phase. A single `request_timeout_total` counter does not tell you whether operations stopped. Never use request IDs or exception messages as high-cardinality metric labels; use sampled traces/logs to correlate individual operations.

## 18. Procedure for investigating timeouts where resources remain busy

1. Identify which phase experienced the caller timeout: queue, pool acquire, connect, query, read, or total deadline.
2. Locate the operation ID and check whether the worker, future, or I/O operation is still running.
3. Verify whether cancellation was actually sent.
4. Verify whether the cancellation API genuinely supports interrupt, cancel, or abort.
5. Capture thread dumps to see whether tasks are running, blocked, or ignoring interrupts.
6. Cross-check active JDBC pool connections, sockets, buffers, and executor metrics.
7. Check which owner is responsible for closing, rolling back, or releasing.
8. Check whether retries started new attempts while old attempts were still running.
9. Check whether remote side effects have unknown outcomes and require idempotency keys.
10. Cap orphan concurrency and admission if resources remain pinned.
11. Fix cancellation propagation or timeouts at the appropriate dependency.
12. Confirm operations genuinely stop, cleanup finishes, and resource metrics return to baseline.

Never conclude cancellation succeeded merely because the caller timed out or the future completed exceptionally. Require evidence that the operation stopped executing and its owner reclaimed the resources.

## 19. Load testing and fault testing

Test these scenarios:

1. Caller timeout while a CPU-bound task is running.
2. Caller timeout while a task is blocked on a queue or lock.
3. Socket read timeout while the peer keeps the connection open.
4. JDBC query timeout with a driver/database slow to respond to cancel.
5. HTTP client cancellation after the server may have committed side effects.
6. `Future.cancel(true)` with cooperative tasks and interrupt-ignoring tasks.
7. `CompletableFuture.orTimeout()` while the supplier keeps running.
8. Shared future with multiple waiters where one waiter times out/cancels.
9. Retry while a previous attempt has not yet finished.
10. Shutdown with queued tasks and pending I/O.
11. Cancellation and completion callbacks racing simultaneously.
12. Backend recovery after a major wave of timeouts.

Measure caller latency, operation termination latency, orphan count/age, pool active count, pending queues, direct memory, retry rate, and downstream concurrency. Confirm there are no double releases, connections reused mid-query, or buffers recycled before completion.

## 20. Common mistakes

1. **Treating timeout as cancellation:** caller stops waiting while the worker keeps running.
2. **Treating cancellation request as termination:** interrupts/cancels are typically best-effort.
3. **Releasing resources immediately on caller timeout:** the old task may still use them.
4. **Trusting `Future.isDone()` as proof I/O stopped:** the future may reflect only the caller's view.
5. **Swallowing `InterruptedException`:** tasks fail to cooperate with cancellation.
6. **Assuming all blocking I/O is interruptible:** check driver/client/channel contracts.
7. **Using `orTimeout()` to stop a supplier:** future timeout does not abort the underlying computation.
8. **One caller cancelling a shared future:** disrupts other callers.
9. **Retrying timeouts without idempotency:** side effects can execute twice.
10. **Every layer resetting timeouts:** total latency exceeds the request deadline.
11. **Ignoring queue wait in deadlines:** expired tasks still consume workers.
12. **Not measuring orphan work:** threads/connections stay busy after clients leave.
13. **Closing shared sockets from timeout handlers:** breaks unrelated requests.
14. **Calling `shutdownNow` and assuming all tasks stopped:** tasks may ignore interrupts.
15. **Hedging while the backend is overloaded:** doubles work and amplifies outages.

## 21. Timeout, deadline, and execution termination checklist

- Distinguish caller timeout, cancellation requested, and operation terminated.
- Every operation has a clear owner for resources and cleanup.
- Overall deadline is propagated across all layers.
- Remaining time is computed using an in-process monotonic clock.
- Per-phase timeouts never exceed the remaining deadline.
- Queue wait and pool acquisition count against the deadline.
- Tasks handle interruption and never swallow `InterruptedException`.
- I/O cancellation uses the API suited to the driver/client/channel.
- `Future.get(timeout)` and `CompletableFuture.orTimeout()` are not mistaken for stopping operations.
- Shared operations separate caller views and enforce waiter-aware cancellation policies.
- Connections/buffers/sockets are released only after the operation ends or is safely aborted.
- Remote side effects use idempotency keys and status lookup for unknown outcomes.
- Retries enforce max attempts, max elapsed time, backoff, jitter, and retry budgets.
- New attempts are not retried endlessly while prior attempts keep running.
- Shutdown drains unstarted tasks and awaits running tasks within a deadline.
- Metrics track timed-out-but-running operations, cancellation latency, and resources held after timeout.
- Load tests cover ignored interrupts, slow I/O, shared futures, retries, and shutdown races.

Timeouts limit wait time; cancellation requests stopping work; termination confirms work has stopped. When deadlines are propagated end-to-end, tasks cooperate with interruption or abort APIs, resources are released by owners only after real completion, and retries stay within budget, applications avoid orphan work, premature resource reuse, and retry storms.
