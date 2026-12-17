# Bounding Cleanup When Threads or Downstream Dependencies Are Unresponsive

Graceful shutdown is meaningful only when stopping has a time bound. A thread stuck in an I/O call, a task ignoring interrupts, or an unresponsive downstream dependency can cause an application to hold connections, workers, buffers, and file descriptors until the platform forcibly terminates the process. If every cleanup phase waits indefinitely, application-level shutdown deadlines lose all effect.

Cleanup therefore requires a shared deadline partitioned into smaller budgets per phase. When budget expires, the system must stop waiting, cancel remaining work within API capabilities, close resources that can be closed safely, and let the supervisor terminate the process once the termination grace period expires. Interruption and cancellation are cooperative requests; they cannot guarantee stopping a thread stuck in a native call, deadlock, or library lacking cancellation support.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson focuses on time bounds when stopping an application: draining requests and messages, stopping executors, handling unresponsive threads, closing downstream clients, releasing pools/buffers, and preserving enough time for the JVM to exit. The goal is avoiding unbounded cleanup while avoiding cutting off active data writes without recovery mechanisms.

## Learning Objectives

After this lesson, learners can:

- Design a shared shutdown deadline and allocate cleanup budgets by phase.
- Distinguish graceful draining, cancellation, interruption, and forced termination.
- Understand limits of `Thread.interrupt()`, `Future.cancel(true)`, and `ExecutorService.shutdownNow()`.
- Stop executors with timed `awaitTermination` and handle unstarted tasks.
- Handle tasks blocked on I/O, locks, or native code.
- Set deadlines for pool acquire, connect, TLS, response, read, and close.
- Stop retries, consumers, and schedulers before closing dependencies.
- Close resources in dependency and ownership order.
- Understand JVM shutdown hooks and container termination grace periods.
- Design recovery for tasks interrupted mid-flight.
- Measure per-phase cleanup duration and detect hung shutdowns.
- Test unresponsive threads/downstreams while still honoring stop limits.

## 1. Why Does Cleanup Need a Deadline?

When a process receives a stop signal, many kinds of work may still be running:

- HTTP requests awaiting responses or streaming bodies.
- Workers processing messages and holding database connections.
- Scheduled tasks running or about to run.
- Executor queues holding unstarted tasks.
- Clients retrying a disconnected downstream.
- Threads waiting on locks, sockets, file I/O, or native libraries.
- Buffers/direct memory held by callbacks or unfinished tasks.

If shutdown merely calls `close()` or `awaitTermination()` without time limits, one unresponsive component can keep the entire process alive indefinitely. In containers, this typically ends with `SIGKILL` when the termination grace period expires; the JVM never gets to run remaining cleanup.

### 1.1. Three Types of Termination

| Mechanism | Meaning | Limit |
|---|---|---|
| Graceful drain | Stop admitting new work, let running work finish | May not complete before deadline |
| Cooperative cancellation | Signal tasks to stop via interrupt/token/cancel | Tasks must check and respond |
| Forced termination | Supervisor ends process after grace period | `finally`/shutdown hooks do not run on `SIGKILL` |

Graceful shutdown is a deadline-bounded procedure, not a promise that every task will finish.

### 1.2. The Deadline Must Cover All Phases

If each phase has its own 10-second timeout across 6 sequential phases, total time can reach 60 seconds. If the platform only grants 30 seconds, the application still gets killed mid-cleanup.

Use one absolute deadline for the entire shutdown. Each phase may consume only the remaining time after subtracting elapsed time and safety margin.

### 1.3. Caller Timeouts Do Not Automatically Close Resources

Caller timeouts waiting on a `Future` do not necessarily stop the underlying operation. While the operation keeps running, it can continue holding sockets, connections, buffers, and permits. Timeouts must connect to resource-owner cancellation/closing or transport/downstream deadlines.

## 2. Defining a Shared Shutdown Budget

### 2.1. Identifying the Hard Deadline

The hard deadline usually comes from the execution environment:

- Kubernetes `terminationGracePeriodSeconds`.
- Docker/container runtime stop timeout.
- `systemd` `TimeoutStopSec`.
- Orchestrator or service manager policies.
- Application internal operational deadlines.

The application should finish before the hard deadline by a safety reserve so logs/metrics flush, the JVM exits, and the supervisor does not have to kill the process under normal circumstances.

### 2.2. Calculating Remaining Time

Use a monotonic clock like `System.nanoTime()` to measure durations. Wall clocks can jump due to NTP or system time changes.

\[
T_{\text{remaining}} = T_{\text{deadline}} - T_{\text{now}}
\]

Every phase must receive remaining time; never re-grant the initial full timeout to each phase.

### 2.3. Budget Allocation Example

Suppose the termination grace period is 30 seconds and the `preStop` hook consumes 3 seconds. The application has roughly 27 seconds after receiving `SIGTERM`. Reserving a 2-second safety margin, an illustrative shutdown coordinator budget looks like:

| Phase | Budget |
|---|---:|
| Stop admitting new requests and mark not-ready | 1 second |
| Stop consumers, schedulers, and producers | 2 seconds |
| Drain in-flight requests/tasks | 12 seconds |
| Cancel and interrupt remaining work | 3 seconds |
| Close downstream clients and resource pools | 5 seconds |
| Flush telemetry and logs | 1 second |
| Safety margin | 2 seconds |
| **Total** | **26 seconds** |

The remaining 1 second buffers coordination and variance. This is only an example; measure real startup/shutdown, drain durations, and individual client contracts.

### 2.4. Allocating by Dependency

Do not divide timeouts equally across all resources. Prioritize in order:

- Stop generating new work.
- Finish work with side effects needing commit/ack.
- Cancel work that can be safely retried.
- Close connections/buffers/files by owner.
- Flush logs/metrics.

A critical yet hang-prone downstream can receive a shorter budget paired with stronger cancellation. Never allow one dependency to consume the entire shutdown window.

### 2.5. Using an Absolute Deadline in Code

Helper example:

~~~java
import java.time.Duration;

final class ShutdownDeadline {
    private final long deadlineNanos;

    ShutdownDeadline(Duration budget) {
        this.deadlineNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
~~~

Phases use `remainingNanos()` to wait. Once the deadline expires, skip new waits and proceed to the next mitigation step. With realistic short budgets, deadline addition must guard against overflow from huge durations; validate inputs or store start time and compare elapsed time.

## 3. Controlled Shutdown Sequence

Cleanup order directly impacts drainability. Closing the database pool before workers stop can cause running tasks to fail en masse; letting consumers keep receiving messages while the executor is shutting down eliminates processing capacity.

### 3.1. Typical Sequence

~~~mermaid
flowchart TD
    A["Receive SIGTERM / stop request"] --> B["Set state STOPPING"]
    B --> C["Readiness false, stop admitting new work"]
    C --> D["Stop listeners, consumers and schedulers"]
    D --> E["Drain in-flight work until deadline"]
    E --> F{"Tasks left after deadline?"}
    F -->|No| G["Bounded executor shutdown"]
    F -->|Yes| H["Cancel / interrupt remaining tasks"]
    H --> G
    G --> I["Close downstream clients and resource pools"]
    I --> J["Flush telemetry / logs"]
    J --> K["JVM exits before hard deadline"]
~~~

The diagram shows logical order; independent components can run cleanup concurrently while still sharing the same deadline.

### 3.2. Stop Admitting New Work

First:

- Mark readiness false.
- Stop accepting new connections/requests.
- Stop consumer polling or pause subscriptions.
- Stop schedulers from spawning new tasks.
- Disable retry loops and background producers.
- Reject new admissions with an appropriate response/ack policy.

False readiness does not guarantee all load balancers stop sending requests immediately. Listeners may still need to drain and handle arriving requests during propagation.

### 3.3. Draining Running Work

Let in-flight operations complete within a portion of the deadline. Monitor:

- Active request/task counts.
- Age of the oldest task.
- Queue depth and oldest queued age.
- DB/HTTP pool leases.
- In-flight messages and ack states.
- Pending bytes/direct buffers.

Never wait for a queue to empty if producers have not stopped; the queue may keep refilling forever.

### 3.4. Cancelling the Remainder

When the drain budget expires:

- Cancel `Future`s or task tokens.
- Interrupt workers where supported by APIs.
- Close channels/sockets to unblock I/O if ownership allows.
- Stop retries and release reservations.
- Return uncommitted/unacked messages to the appropriate redelivery mechanism.

Cancellation must be idempotent because tasks may finish concurrently with the cancel command.

### 3.5. Closing Dependencies After Draining

Close clients/pools after workers have stopped or been cancelled per policy. Closing dependencies too early causes running operations to fail mid-transaction. Waiting forever allows unresponsive downstreams to hold the process indefinitely.

Use timeouts for close/await, and define explicit behavior when clean closure cannot finish before the deadline.

## 4. `Thread.interrupt()` Is a Cooperative Request

### 4.1. Interrupts Do Not Kill Threads

`Thread.interrupt()` sets the interrupt status or causes certain blocking methods to throw `InterruptedException`. It does not forcibly terminate a thread running a CPU loop, waiting on a monitor, or executing uninterruptible native code.

Tasks must check interruption:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    doOneBoundedUnitOfWork();
}
~~~

Each unit of work should be bounded in time/volume so tasks regularly have opportunities to observe cancellation.

### 4.2. Handling `InterruptedException`

Methods like `sleep()`, `wait()`, and several blocking queue operations throw `InterruptedException` and usually clear the interrupt status when throwing. If a method cannot propagate the exception to its caller, restore the status:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Never catch and ignore `InterruptedException` and keep looping as if nothing happened. Doing so loses the shutdown signal.

### 4.3. Interruption Does Not Break `synchronized` Lock Waits

Threads blocked entering an intrinsic monitor via `synchronized` are not guaranteed to wake up merely from interruption. Deadlocked threads also will not self-recover. Use thread dumps, lock ownership analysis, and timeout/lock-ordering designs; never treat interruption as a cure for deadlocks.

### 4.4. Interruptible I/O Depends on the API

Some NIO `InterruptibleChannel`s close the channel when a blocked thread is interrupted and throw `ClosedByInterruptException`. Other APIs require socket timeouts, request cancellation, or owner-initiated channel closing. Native calls and custom drivers may ignore interrupts altogether.

Read the contract of your specific transport/driver. Never assume all blocking I/O interrupts safely.

### 4.5. `Thread.stop()` Is Not a Cleanup Strategy

`Thread.stop()` has long been deprecated because it can stop a thread at any arbitrary point, leaving objects/locks inconsistent. Never use `Thread.stop()` to force cleanup. If a thread cannot stop safely, bound process lifetime and use the supervisor as the final boundary.

## 5. `Future`, `CompletableFuture`, and Cancellation

### 5.1. `Future.cancel(true)`

`cancel(true)` requests interrupting the executing thread if the implementation supports doing so. It does not guarantee the task stops; the task may ignore interrupts or sit inside non-interruptible APIs.

After cancelling, verify:

- `Future` state.
- Whether the task genuinely stopped running.
- Whether resources were released.
- Whether callbacks or continuations still hold references.

### 5.2. `CompletableFuture.cancel(true)`

`CompletableFuture.cancel()` does not use interruption to control running computations; the `mayInterruptIfRunning` flag does not guarantee interrupting underlying tasks. To stop I/O or background work, retain a handle to the actual transport operation/task and call its matching cancellation API.

### 5.3. `Future` Timeouts Are Not Operation Timeouts

`Future.get(timeout)` only bounds how long the caller waits for a result. Upon timeout, the task may keep running. Issue `cancel` or propagate the deadline down to the operation.

~~~java
try {
    return future.get(remaining, TimeUnit.NANOSECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
~~~

This snippet only requests cancellation. Callers still must observe tasks/resources to confirm termination.

### 5.4. Structured Concurrency and Task Scopes

When using structured concurrency or JDK/framework task scopes, close the scope and cancel child tasks per API contract. Closing scopes still requires an application-level deadline; child tasks stuck in non-interruptible operations can delay completion.

## 6. Stopping `ExecutorService` with Bounds

### 6.1. `shutdown()`

`shutdown()` stops admitting new tasks while allowing already-submitted tasks to continue. It does not wait for the executor to terminate.

### 6.2. `shutdownNow()`

`shutdownNow()` attempts to interrupt active workers and drains unstarted tasks from the queue. It does not guarantee workers stop. The returned list contains tasks that never started executing; the application must decide how to cancel them and release their reservations.

### 6.3. `awaitTermination()`

`awaitTermination(timeout, unit)` waits for the executor to terminate within a finite time. If timeout expires and it returns `false`, the executor has not terminated. Never call `awaitTermination()` with an infinite timeout on shutdown paths.

### 6.4. Bounded Shutdown Example

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

static boolean stopExecutor(
        ExecutorService executor,
        long graceNanos,
        long forceWaitNanos) {
    executor.shutdown();
    try {
        if (executor.awaitTermination(
                graceNanos, TimeUnit.NANOSECONDS)) {
            return true;
        }

        List<Runnable> neverStarted = executor.shutdownNow();
        cancelQueuedTasks(neverStarted);

        return executor.awaitTermination(
                forceWaitNanos, TimeUnit.NANOSECONDS);
    } catch (InterruptedException interrupted) {
        List<Runnable> neverStarted = executor.shutdownNow();
        cancelQueuedTasks(neverStarted);
        Thread.currentThread().interrupt();
        return false;
    }
}

static void cancelQueuedTasks(List<Runnable> tasks) {
    for (Runnable task : tasks) {
        if (task instanceof Future<?> future) {
            future.cancel(false);
        }
        // Custom task wrappers must also release their own
        // queue slots, byte reservations and application leases.
    }
}
~~~

This example uses two finite budgets. In real implementations, `graceNanos` and `forceWaitNanos` must come from the same shared shutdown deadline rather than re-granting full timeouts to every executor.

### 6.5. `ExecutorService.close()` and Time Bounds

Since JDK 19, `ExecutorService` implements `AutoCloseable` with a `close()` method that performs orderly shutdown and waits for termination. `close()` takes no timeout. If tasks ignore interrupts or block inside I/O/native calls, `close()` can wait longer than the application's shutdown budget. When a hard deadline is needed, use `shutdown()`, timed `awaitTermination()`, and `shutdownNow()` with remaining time instead of relying solely on `close()`.

### 6.6. Tasks Returned from the Queue

Unstarted tasks may hold:

- Queue slots.
- Byte reservations.
- Semaphore permits.
- Message delivery/ack handles.
- Trace/span or request contexts.

When `shutdownNow()` removes tasks from the queue, the executor does not automatically know how to release application-level reservations. Use wrappers with idempotent cancel/cleanup or a task registry to reclaim these resources.

### 6.7. Multiple Executors

Do not sequentially shut down each executor with the same full grace timeout. Compute a shared deadline; independent executors can shut down concurrently while still bounding total cleanup time. Stop producers before consumer workers and dependency pools.

## 7. Unresponsive Threads

### 7.1. State Classification

| State/scenario | Symptom | Remediation |
|---|---|---|
| RUNNABLE CPU loop | High CPU, ignores interrupts | Chunk work, poll cancellation |
| WAITING/TIMED_WAITING | Waiting on queue/condition/future | Interrupt/cancel per contract |
| BLOCKED | Waiting on monitor | Identify lock owner, shrink critical sections |
| Socket read | Thread waiting on I/O | Read timeout, close/cancel transport |
| Native call | Stack inside native method | API-specific timeout or process boundary |
| Deadlock | Circular lock wait | Thread dump, lock ordering, timeouts |

Thread states are snapshots; take multiple thread dumps spaced apart to tell whether threads are progressing or stationary.

### 7.2. Thread Dumps Before Forced Termination

If shutdown hangs and time remains, capture thread dumps to determine:

- Which threads fail to exit.
- Whether stacks sit in downstream clients, locks, or native code.
- Which threads hold connections/buffers.
- Whether deadlocks or lock contention exist.

Do not let dump collection consume the entire shutdown budget. If dumps cannot be captured quickly, log a timeout and continue the termination path.

### 7.3. Threads Cannot Be Safely Force-Stopped

Java offers no safe API to forcibly kill an arbitrary individual thread. When a library lacks timeout/cancel support and a thread is unresponsive, the reliable last resort is terminating the process via the supervisor/container runtime after the grace period.

Design idempotent side effects and durable checkpoints so a fresh process can recover the work.

## 8. Bounding Downstream Cleanup

### 8.1. A Single Request Spans Multiple Wait Stages

Overall timeouts must cover:

- Connection pool acquisition.
- DNS resolution.
- TCP connect.
- TLS handshake.
- Request write.
- Time to first byte/response headers.
- Response body read/stream.
- Decoding or callbacks.

Setting only a read timeout does not guarantee the operation finishes by its deadline if pool acquisition or retries lack timeouts.

### 8.2. Deadline Propagation

Propagate remaining deadlines downstream instead of fixed per-hop timeouts. Each hop must use remaining time while keeping a reserve for response/cleanup.

If the caller has 500 ms left while downstream gets a 2-second timeout, work may continue long after the caller abandoned the request.

### 8.3. Stop Retries During Shutdown

Once process state moves to `STOPPING`:

- Start no new retries.
- Cancel unstarted scheduled retries.
- Open no new connections solely to retry.
- Let idempotent operations continue on another worker per policy.
- Release retry budgets and timers.

Retry storms during shutdown amplify load on already-struggling downstreams.

### 8.4. Client Close Can Block

Some clients close synchronously, some return `Future`/`CompletionStage`, and some wait for connections/streams to end. Verify the actual contract of the client version in use.

If closing can block, run it inside a deadline-bounded cleanup coordinator and never let one close call stall the entire shutdown path. Cancelling the wait does not mean the underlying close stopped; the process still needs a hard deadline.

### 8.5. Connection Pool Acquisition

Pool acquire timeouts must be shorter than overall request deadlines. During shutdown, stop new acquisitions and release held leases. Do not close the pool while tasks still use connections unless the drain budget has expired and aborting operations is acceptable.

### 8.6. Response Bodies and Streams

Fully consume or close response bodies per contract so connections return to pools or are reused. For streaming, cancellation must close streams and release buffers. A caller `Future` that timed out while a body consumer keeps running can retain sockets and direct memory.

### 8.7. Database Transactions

Do not kill a process mid-commit and assume the transaction definitely rolled back. On deadline expiration:

- Start no new transactions.
- Let brief running transactions finish if budget remains.
- Close/cancel statements per driver API if required.
- Use transaction timeouts and idempotency keys for retryable operations.
- Let database recovery handle lost connections per contract.

Verify whether the driver responds to statement cancellation and socket closure when queries hang.

## 9. Closing Resources by Dependency Graph

### 9.1. Close in Reverse Dependency Order

For example, a service with HTTP server → application workers → database/HTTP clients → metrics exporter:

1. Stop admitting new requests.
2. Stop producers/consumers/schedulers.
3. Drain application workers.
4. Cancel remaining work.
5. Close database/HTTP clients and buffer allocators.
6. Flush metrics/logging.
7. Close telemetry exporters last.

If the metrics exporter closes first, later cleanup phases cannot emit shutdown metrics.

### 9.2. Idempotent Close

Cleanup may be invoked from signal handlers, shutdown hooks, and application lifecycle callbacks. Ensure only one coordinator executes or close actions are idempotent:

- Transition state `RUNNING` → `STOPPING` → `TERMINATED`.
- Only one caller wins the transition to `STOPPING`.
- Subsequent callers await the result within deadline or return stopping status.
- Never close the same resource multiple times if the API does not support it.

### 9.3. Close Can Throw Exceptions

One failing resource close must not prevent remaining independent resources from cleaning up. Record the failure, continue independent actions, and aggregate final outcomes. Never swallow exceptions without metrics/logs.

### 9.4. Parallel Cleanup

Independent resources can close concurrently to save time. However, never parallelize dependent operations—such as closing the connection pool while workers still need it to finish transactions.

Parallel cleanup tasks must share the deadline and enforce concurrency caps; never spawn unbounded threads merely for cleanup.

## 10. JVM Shutdown Hooks

### 10.1. Hooks Run on Normal JVM Shutdown

`Runtime.addShutdownHook` registers threads executed when the JVM begins normal shutdown, such as `SIGTERM` handled by the JVM. Hooks can run concurrently, and order across multiple hooks is not guaranteed.

Never design Hook A assuming Hook B runs first. Prefer a single shutdown coordinator managing component ordering.

### 10.2. Hung Hooks Keep the JVM Alive

The JVM waits for shutdown hooks to finish. A hook waiting indefinitely on a downstream can prevent the JVM from exiting before the container grace period expires. Every hook must call a shared-deadline cleanup coordinator and return on time.

### 10.3. Hooks Do Not Run in Every Situation

`SIGKILL`, process crashes, OOM kills, or node failures do not guarantee shutdown hooks execute. Never rely on hooks to write sole durable records or release leases lacking external TTLs/recovery.

### 10.4. Do Not Spawn Unbounded Work Inside Hooks

Hooks must not:

- Spawn new background threads and wait indefinitely.
- Start retry loops.
- Wait on untimed network calls.
- Call `System.exit()` to control other hooks.
- Use `System.gc()` as mandatory cleanup.

Hooks should tell the coordinator to stop known components and finish within budget.

### 10.5. Non-Daemon Threads

Lingering non-daemon threads can keep the JVM from exiting after the main thread finishes. Daemon threads do not keep the JVM alive, yet daemons are not a cleanup strategy: the process may exit before work flushes/closes. Stop threads deliberately with deadlines.

## 11. Kubernetes Termination Grace Periods

### 11.1. `preStop` and `SIGTERM` Share the Same Budget

Kubernetes executes Pod termination per Pod configuration. `preStop` hooks run before the container process receives the stop signal, and time spent in the hook counts toward the termination grace period. Then the runtime sends the signal (commonly `SIGTERM` by default); once the grace period expires, surviving processes may receive `SIGKILL`.

Therefore, `preStop` must never be treated as free time outside the shutdown budget.

### 11.2. Calculating the Application Budget

Example:

- `terminationGracePeriodSeconds`: 40 seconds.
- `preStop` drain/wait: 5 seconds.
- Safety margin: 3 seconds.

The application has about 32 seconds left for shutdown after receiving `SIGTERM`. Real numbers also depend on hook start timing, runtime overhead, and other lifecycle delays; measure in a real cluster.

### 11.3. PID 1 and Signal Forwarding

Ensure `SIGTERM` reaches the JVM. Use an exec-form entrypoint or an appropriate init process; shell wrappers that fail to forward signals can prevent the JVM from receiving shutdown signals on time.

### 11.4. Readiness and Endpoint Draining

Set readiness false and stop accepting new requests. Endpoint propagation and load balancers may have latency; the server still must handle arriving requests during the transition per policy.

Avoid long `preStop` sleeps omitted from the grace period calculation. Draining should rely on state signals and deadlines rather than fixed delays alone.

### 11.5. `SIGKILL` Is a Hard Stop

When the grace period expires, `SIGKILL` prevents the JVM from running `finally`, shutdown hooks, or close callbacks. Critical data requires durable commits/checkpoints beforehand or recovery on abrupt process loss.

## 12. Recovery When Tasks Are Cut Off Mid-Flight

### 12.1. Idempotency

Tasks may be re-executed after a crash. Use idempotency keys or deduplication so retries do not create duplicate side effects.

### 12.2. Message Acknowledgements

Consumers ack only after processing/committing per contract. During shutdown:

- Stop polling new messages.
- Complete in-flight messages within budget.
- Ack committed messages.
- Never ack incomplete messages.
- Let the broker redeliver via visibility/lease timeouts.

Ensure ack states align with transactions and never hold message leases indefinitely.

### 12.3. Checkpoints and Resumable Work

Long jobs should write checkpoints at safe boundaries. When cancelled, persist committed progress so a new worker can resume. Never checkpoint mid-inconsistent state.

### 12.4. Distributed Locks/Leases

If a process dies holding a lease, TTL expiration can reclaim the lease. Yet lease expiry does not automatically stop the old owner; use fencing tokens downstream to prevent stale owners from writing after a lease moves to a new owner.

### 12.5. Resource Reservations

Queue slots, byte budgets, semaphore permits, and connection leases must be released when tasks cancel or processes die. Process-local resources are reclaimed by OS/JVM on exit; external reservations require lease TTLs/recovery.

## 13. Shutdown Coordinator Example

The simple example below illustrates a shared deadline and finite phases. Production code must connect stop/drain/close callbacks to real server, consumer, and client APIs.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class ShutdownCoordinator {
    private final long deadlineNanos;

    ShutdownCoordinator(Duration totalBudget) {
        this.deadlineNanos = System.nanoTime() + totalBudget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean hasTime() {
        return remainingNanos() > 0L;
    }

    boolean await(java.util.concurrent.CountDownLatch latch) {
        long remaining = remainingNanos();
        if (remaining == 0L) {
            return latch.getCount() == 0L;
        }
        try {
            return latch.await(remaining, TimeUnit.NANOSECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
~~~

Each phase checks `hasTime()` before starting and passes `remainingNanos()` to wait APIs. Never pass a fresh timeout equal to `totalBudget` to each component.

### 13.1. Recording Per-Phase Outcomes

Cleanup results should capture:

- Phase name.
- Start/end timestamps and elapsed duration.
- Allocated budget and remaining budget.
- Success, timeout, interrupted, or exception status.
- Remaining task count.
- Count of unclosed resources.

The coordinator may proceed with cleaning up independent resources when a phase times out, without exceeding the hard deadline.

## 14. Unresponsive Downstream Example

Suppose a service calls an HTTP downstream. When `SIGTERM` arrives:

1. Readiness flips false and the server stops accepting new requests.
2. The HTTP client must not initiate new retries.
3. In-flight calls are awaited for up to 4 seconds.
4. Overdue calls are cancelled and requests/streams are closed via client APIs.
5. The worker executor shuts down and awaits termination within remaining deadline.
6. The client pool closes inside the final cleanup budget.
7. If transport threads still remain unresponsive, the coordinator logs the timeout and the process exits before the hard deadline so the supervisor does not need `SIGKILL` under normal conditions.

Crucially, `Future` timeouts do not replace HTTP client connect/read/overall timeouts. If socket reads stay blocked, cancellation must reach the transport or socket owner.

## 15. Interrupt-Ignoring Thread Example

A worker runs a CPU loop without checking interrupts:

~~~java
while (true) {
    calculateLargeBatch();
}
~~~

`shutdownNow()` may send an interrupt, yet the worker keeps running. Fix:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    calculateOneBoundedChunk();
}
~~~

Each chunk should have a cancellation checkpoint. If a chunk invokes native methods that can hang, apply API-specific timeouts or isolate the work in a separate process.

## 16. Observing Shutdown

### 16.1. Metrics

Monitor:

- Shutdown phase duration.
- Remaining shutdown budget.
- In-flight request/task count.
- Executor active count, queue depth, and completed count.
- Cancelled/interrupted task count.
- Tasks not stopping after interrupt.
- Downstream close/await timeouts.
- Connections/leases still held at shutdown end.
- Dropped queued task count.
- Shutdown hook duration.
- `SIGKILL`/forced termination/restart counts.

### 16.2. Logs

Log events per phase: started, completed, timed out, forced action. Include PID, instance, phase, budget, and elapsed time. Never log payloads or secrets.

### 16.3. Alerts

Alert when:

- Shutdown frequently consumes most of the grace period.
- A phase times out repeatedly.
- Pods frequently receive `SIGKILL` after `SIGTERM`.
- Executors still have active workers after forced wait.
- Downstream close/acquire timeouts spike.
- Message redeliveries or duplicate side effects increase after rollouts.

## 17. Testing Cleanup Bounds

Do not test only normal shutdown paths. Simulate:

- Fast-finishing workers.
- Workers waiting on interruptible queues.
- Workers ignoring interrupts.
- Workers blocked on sockets with read timeouts.
- Downstreams returning no response.
- Pool acquires with no available connections.
- Database queries that never terminate.
- Slow or hung client closes.
- Executor queues holding unstarted tasks.
- Shutdown interrupted a second time.
- Two shutdown callbacks running concurrently.
- Process receiving `SIGKILL` before cleanup finishes.

Measure elapsed time from `SIGTERM` to process exit and verify it never exceeds the hard deadline. Also inspect resources and side effects after restart.

### 17.1. Testing Real Cancellation

After `Future.cancel(true)`, verify the thread/task stops and connections/buffers/permits are released. Do not merely assert `Future.isCancelled()`.

### 17.2. Testing Queue Cleanup

After `shutdownNow()`, verify every returned task is cancelled or marked dropped, queue reservations are returned, and unacked messages remain redeliverable.

### 17.3. Testing Kubernetes

Run rollouts or Pod deletions in staging with realistic grace periods. Verify `preStop`, signal forwarding, readiness, draining, shutdown hooks, and `SIGKILL` events.

## 18. Common Mistakes

- **Unbounded `awaitTermination`:** one hung worker keeps the process alive.
- **Full timeouts per phase:** total cleanup exceeds the grace period.
- **Treating `Future.get(timeout)` as cancellation:** underlying tasks may keep running.
- **Treating `CompletableFuture.cancel(true)` as interruption:** it does not guarantee interrupting the computation.
- **Treating `shutdownNow()` as force-kill:** it only issues best-effort interrupts and returns unstarted queued tasks.
- **Ignoring tasks returned from queues:** reservations and message states leak.
- **Swallowing `InterruptedException`:** workers lose stop signals.
- **`Thread.stop()`:** breaks invariants and lock/object state.
- **Closing DB pools before draining:** running requests fail mid-transaction.
- **Closing telemetry before cleanup:** shutdown logs/metrics are lost.
- **Untimed client closes:** unresponsive downstreams keep the JVM alive.
- **Retrying during shutdown:** generates new load while dependencies fail.
- **Caller-only timeouts:** socket/native operations keep running.
- **Using daemon threads to bypass shutdown:** cleanup may be skipped.
- **Shutdown hooks depending on other hook order:** execution order is unguaranteed.
- **Assuming `SIGKILL` runs `finally`:** forced termination skips Java cleanup.
- **Lacking idempotency/checkpoints:** re-executed tasks produce duplicate side effects.

## 19. Bounded Shutdown Procedure

**1. Receive stop signal.** Transition lifecycle state to `STOPPING` exactly once.

**2. Set deadline.** Compute budget from the hard grace period, minus `preStop` and safety margin.

**3. Stop admission.** Set readiness false, stop listeners, consumers, schedulers, and retry producers.

**4. Drain.** Await in-flight requests/tasks within the allocated budget.

**5. Cancel.** Cancel `Future`s/task tokens, interrupt workers, and close I/O by ownership when the drain budget expires.

**6. Shut down executors.** Call `shutdown`, bounded `await`, then `shutdownNow` and bounded forced wait.

**7. Release queued work.** Cancel unstarted tasks, return queue/byte/permit reservations, and leave unacked messages for redelivery.

**8. Close dependencies.** Close clients, pools, channels, and allocators in reverse dependency order, each with a deadline.

**9. Flush telemetry.** Emit shutdown outcomes and logs within remaining time.

**10. Exit or allow supervisor force-stop.** Never extend cleanup past the hard deadline; rely on durable state so the new process recovers.

## 20. Operational Checklist

- [ ] A hard shutdown deadline and safety margin exist.
- [ ] `preStop`/runtime stop times are counted inside the grace period.
- [ ] Every phase draws remaining budget from the same deadline.
- [ ] Readiness/admission stop before draining.
- [ ] Consumers, schedulers, producers, and retries stop.
- [ ] In-flight work has deadlines and cancellation paths.
- [ ] Threaded tasks check interrupts and never swallow `InterruptedException`.
- [ ] Downstreams have acquire/connect/TLS/read/overall timeouts.
- [ ] `Future` timeouts are not mistaken for stopped operations.
- [ ] Executors use bounded `shutdown`/`awaitTermination`/`shutdownNow`.
- [ ] Unstarted tasks are cancelled and reservations released.
- [ ] Resources close in dependency and ownership order.
- [ ] Shutdown hooks are brief and independent of other hook order.
- [ ] `SIGTERM` forwards properly to the JVM.
- [ ] Recovery includes idempotency, checkpoints, and message redelivery.
- [ ] Metrics/logs track per-phase durations and remaining budgets.
- [ ] Unresponsive threads and non-responding downstreams are tested.
- [ ] Forced termination and post-restart recovery are tested.

Bounded cleanup must be governed by one shared deadline allocating budget across drain, cancellation, executor shutdown, downstream close, and telemetry. Interruption, `Future` cancellation, and `shutdownNow` are cooperative mechanisms; they cannot guarantee stopping threads stuck in native calls or unresponsive code. When budget expires, the application must finish cleanup in a controlled manner, let the supervisor apply a hard stop if needed, and rely on idempotency, checkpoints, and redelivery to recover work after restart.
