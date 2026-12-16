# Task Cancellation, Resource Cleanup, and Graceful Shutdown

A running dataflow holds active operators, workers, queues, timers, and external connections. When an operator stops a job, a branch fails, or an application shuts down, these activities must terminate in a controlled sequence. Killing executors or closing sockets abruptly can drop in-flight events, leave transactions half-open, and leak resources.

**Cancellation** asks running work to stop. **Resource cleanup** releases handles or objects the work opened or owned. **Graceful shutdown** coordinates both alongside draining in-flight data, flushing outputs, saving checkpoints, and stopping workers before a deadline. These three concepts are related yet distinct: a task that received a cancellation signal has not necessarily stopped, and a stopped task does not guarantee its resources are closed.

This lesson belongs to the **Failures and Recovery** chapter of the DATAFLOW_PROGRAMMING module. It focuses on task lifecycles, cancellation propagation across graphs, graceful draining, deadlines, interruption, `CompletableFuture`, `ExecutorService`, Reactive Streams, resource close ordering, and handling interrupted shutdowns.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish completion, failure, and cancellation in a task's lifecycle.
2. Design cancellation policies for a whole graph, a branch, or an individual task.
3. Explain why cancellation is normally cooperative.
4. Distinguish `Future.cancel` and `CompletableFuture.cancel` from actually halting worker execution.
5. Use interruption and cancellation tokens to stop tasks safely.
6. Design graceful shutdown sequences covering stop intake, drain, flush, checkpoint, and cleanup.
7. Close resources in dependency order and handle exceptions thrown while closing multiple resources.
8. Understand Reactive Streams cancel semantics and asynchronous resource cleanup in Reactor.
9. Configure deadlines, forced shutdowns, and policies for unresponsive tasks.
10. Test cancellation, cleanup, repeated shutdowns, and failures during close.

## 2. Completion, failure, and cancellation

Three terminal outcomes must be kept distinct:

| State | Meaning | Example |
| --- | --- | --- |
| **Completed** | Task finished successfully per contract | Batch processed and outputs committed |
| **Failed** | Task could not finish due to an error | Unrecoverable database connection error |
| **Cancelled** | Task was asked to stop before completion | Operator stopped job or branch output no longer needed |

Cancellation is a lifecycle control request. It does not prove the task stopped, transactions rolled back, or outputs flushed. A task may receive a cancellation signal while stuck in uninterruptible I/O; another task may complete just as the cancel signal arrives.

### 2.1. Cancellation is not failure

A user cancelling a query is not necessarily a system fault. A branch whose downstream subscriber disappeared may cancel cleanly. Conversely, an invariant violation is a failure so supervisors can trigger retries or fail the graph.

Conflating cancellation with failure causes systems to retry work users intentionally aborted. Conflating failure with cancellation masks real bugs.

### 2.2. Cancel request vs. cancellation completion

Distinguish at least two milestones:

- **Cancellation requested:** token, `Future`, or `Subscription` received the cancel signal.
- **Cancellation completed:** workers exited, cleanup ran, and nothing still holds the owned resources.

APIs returning immediately after issuing cancel confirm only the first milestone. Safe shutdown requires the coordinator to wait for the second milestone or a deadline expiration.

## 3. Cancellation scopes inside a dataflow graph

Cancellation can target multiple scopes:

- A single task or request.
- An operator or partition.
- One branch after a fan-out.
- The entire graph/job.
- One graph generation during a rolling version rollout.

~~~mermaid
flowchart TD
    C["Cancellation request"] --> P["Graph coordinator"]
    P --> S["Stop source intake"]
    P --> A["Cancel branch A"]
    P --> B["Drain branch B"]
    P --> D["Cancel branch C"]
    A --> R["Release owned resources"]
    B --> F["Flush and finish in-flight work"]
    D --> R
    F --> R
    R --> X["Graph stopped"]
~~~

### 3.1. Dependency-aware propagation

When a parent task cancels, child tasks should cancel only if they share the same cancellation scope or have no remaining consumers. For instance, one source may feed two independent branches; cancelling branch A must not kill the source while branch B still needs events.

During whole-graph shutdown, coordinators stop sources first to halt incoming work, then drain or cancel downstream operators per policy. When one branch fails, the graph can:
- **Fail-fast:** cancel remaining branches.
- **Isolate branch:** mark the branch failed and keep independent paths running.
- **Fallback:** switch to backup sources or default outputs.
- **Retry scope:** recover one partition/epoch instead of stopping the whole job.

### 3.2. Cancellation requires clear ownership

Every task must know who can cancel it and who awaits its termination. Prevent multiple components from closing the same resource or mutating lifecycle state without idempotent rules.

A cancellation scope can own child tasks, timers, subscriptions, and resources. Cancelling the scope signals children; each child halts safely and frees its owned resources.

## 4. Graceful shutdown workflow

A typical shutdown workflow runs in stages:

1. **Stop intake:** reject new events or pause source polling.
2. **Drain:** allow already-accepted events to flow through the pipeline within a grace period.
3. **Flush:** push buffered batches and pending outputs.
4. **Checkpoint/commit:** save state and offsets per runtime semantics.
5. **Stop workers:** wait for active tasks to finish.
6. **Close resources:** close sinks, clients, connections, schedulers, and executors.
7. **Report:** record terminal status, processed counts, and any unfinished work.

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> STOPPING_INTAKE: shutdown requested
    STOPPING_INTAKE --> DRAINING: source paused
    DRAINING --> FLUSHING: in-flight work completed
    FLUSHING --> CHECKPOINTING: output flushed
    CHECKPOINTING --> CLOSING: checkpoint committed
    CLOSING --> STOPPED: workers and resources closed
    DRAINING --> FORCING: deadline exceeded
    FLUSHING --> FORCING: deadline exceeded
    CHECKPOINTING --> FORCING: deadline exceeded
    FORCING --> STOPPED: forced stop completed
~~~

Not every application checkpoints. Simple batch jobs flush outputs and commit transactions at the end. Stateful stream processors follow engine protocols for checkpoints and offset commits.

### 4.1. Drain vs. immediate cancel

- **Drain:** stops accepting new work while letting accepted work finish.
- **Cancel:** asks running tasks to stop early.
- **Force stop:** intervenes when tasks miss deadlines.

Graceful shutdown prefers draining within a bounded window. Upon deadline expiration, the coordinator shifts to cancellation or forced stop per policy.

### 4.2. Deadlines must include cleanup time

With a 30-second total budget, never spend all 30 seconds draining before starting resource cleanup. Split the time budget across:
- Drain and flush.
- Checkpoint/commit.
- Stop workers.
- Close resources.
- Headroom for logging and confirmation.

Assign per-phase timeouts nested under the overall deadline. If a phase times out, the coordinator decides whether to proceed with degraded guarantees or fail shutdown.

## 5. Cooperative cancellation and interruption in Java

Java cannot safely forcibly terminate an arbitrary thread mid-instruction. Standard practice has tasks poll cancellation signals at safe points and run cleanup before exiting.

### 5.1. Interruption

Another thread calls `interrupt()` to ask a worker to stop. Blocking calls like `sleep` or blocking queues throw `InterruptedException`. When catching it:
- Halt current work unless safely continuable.
- Run cleanup in `finally` or `try-with-resources`.
- Unless propagating `InterruptedException`, restore the interrupt flag via `Thread.currentThread().interrupt()`.
- Never swallow interruptions inside an infinite loop.

Interruption is cooperative. CPU-bound tasks must check `Thread.currentThread().isInterrupted()` explicitly; I/O libraries may expose their own cancellation primitives.

### 5.2. Cancellation tokens

Cancellation tokens let multiple operators observe one cancellation request without relying directly on thread interrupts. Tokens carry a cancelled flag and optionally deadlines or callbacks.

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Task cancelled");
        }
    }
}
~~~

Tasks check the token before batches, before side effects, and after long calls. Tokens do not interrupt blocked threads by themselves; coordinators pair tokens with `Future.cancel(true)` or I/O client cancel hooks.

## 6. Future and CompletableFuture: cancelling a result does not always stop execution

With `Future`, `cancel(true)` requests cancellation and interrupts the executing thread if supported. The task must still respond to interruption.

With `CompletableFuture`, `cancel(boolean mayInterruptIfRunning)` transitions the future's state to cancelled. The `mayInterruptIfRunning` flag does not control underlying execution; you cannot rely on `CompletableFuture.cancel(true)` to interrupt a background supplier.

Example:

~~~java
CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> {
        doLongRunningWork();
        return "done";
    });

result.cancel(true);
~~~

The future enters cancelled state, yet `doLongRunningWork()` may keep running to completion. To actually interrupt execution, retain the `Future` handle from `ExecutorService` or manage tasks with `FutureTask`.

### 6.1. Completion stages and cancellation propagation

`CompletableFuture` chains dependent stages. When one stage cancels or completes exceptionally, dependent stages observe `CompletionException` or `CancellationException` depending on composition. That does not mean independent sibling tasks across a graph have stopped.

For multi-branch graphs, coordinators should track handles for every task, define cancellation scopes, and await each task's termination. Never assume cancelling one combined future halts all background work.

## 7. Java 17: coordinating tasks, deadlines, and resource cleanup

This example implements a single-JVM mini runtime that:
- Rejects new tasks once shutdown starts.
- Grants running tasks a drain grace period.
- After the deadline, trips a cancellation token, cancels `FutureTask`s, and calls `shutdownNow`.
- Closes resources only after workers stop.
- Closes resources in reverse registration order.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Set;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.FutureTask;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DataflowRuntime implements AutoCloseable {
    @FunctionalInterface
    public interface Work<T> {
        T run(CancellationToken token) throws Exception;
    }

    private final ExecutorService executor =
        Executors.newFixedThreadPool(4);
    private final Set<FutureTask<?>> tasks =
        ConcurrentHashMap.newKeySet();
    private final Deque<AutoCloseable> resources =
        new ArrayDeque<>();
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final CancellationToken shutdownToken =
        new CancellationToken();
    private boolean closed;

    public synchronized void registerResource(AutoCloseable resource) {
        if (!accepting.get()) {
            throw new IllegalStateException("Runtime is stopping");
        }
        resources.push(resource);
    }

    public <T> CompletableFuture<T> submit(Work<T> work) {
        if (!accepting.get()) {
            throw new RejectedExecutionException("Runtime is stopping");
        }

        CompletableFuture<T> result = new CompletableFuture<>();

        FutureTask<T> task = new FutureTask<>(() ->
            work.run(shutdownToken)
        ) {
            @Override
            protected void done() {
                tasks.remove(this);
                try {
                    result.complete(get());
                } catch (CancellationException ex) {
                    result.cancel(false);
                } catch (ExecutionException ex) {
                    result.completeExceptionally(ex.getCause());
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    result.completeExceptionally(ex);
                }
            }
        };

        tasks.add(task);
        result.whenComplete((value, error) -> {
            if (result.isCancelled()) {
                task.cancel(true);
            }
        });

        try {
            executor.execute(task);
        } catch (RejectedExecutionException ex) {
            tasks.remove(task);
            result.completeExceptionally(ex);
        }

        return result;
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) {
            return;
        }

        accepting.set(false);
        executor.shutdown();

        boolean interrupted = false;
        boolean terminated = false;

        try {
            terminated = executor.awaitTermination(10, TimeUnit.SECONDS);
        } catch (InterruptedException ex) {
            interrupted = true;
        }

        if (!terminated) {
            shutdownToken.cancel();
            for (Future<?> task : tasks) {
                task.cancel(true);
            }
            executor.shutdownNow();

            try {
                terminated = executor.awaitTermination(5, TimeUnit.SECONDS);
            } catch (InterruptedException ex) {
                interrupted = true;
            }
        }

        if (!terminated) {
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
            throw new IllegalStateException(
                "Workers did not stop; dependent resources remain open"
            );
        }

        Exception closeFailure = closeResources();

        if (interrupted) {
            Thread.currentThread().interrupt();
            InterruptedException ex =
                new InterruptedException("Shutdown was interrupted");
            if (closeFailure != null) {
                ex.addSuppressed(closeFailure);
            }
            throw ex;
        }

        if (closeFailure != null) {
            throw closeFailure;
        }

        closed = true;
    }

    private Exception closeResources() {
        Exception failure = null;

        while (!resources.isEmpty()) {
            AutoCloseable resource = resources.pop();
            try {
                resource.close();
            } catch (Exception ex) {
                if (failure == null) {
                    failure = ex;
                } else {
                    failure.addSuppressed(ex);
                }
            }
        }
        return failure;
    }
}
~~~

Usage illustration:

~~~java
try (DataflowRuntime runtime = new DataflowRuntime()) {
    runtime.registerResource(databaseClient);
    runtime.registerResource(messageProducer);

    CompletableFuture<Integer> task = runtime.submit(token -> {
        int processed = 0;

        while (hasNextBatch()) {
            token.throwIfCancelled();
            processNextBatch();
            processed++;
        }

        return processed;
    });

    System.out.println(task.join());
}
~~~

Here, `messageProducer` is registered after `databaseClient` and therefore closed first. Tasks poll `token` between batches to stop at clean points.

### 7.1. Limitations and production notes

- Single-process illustrative coordinator; does not replace distributed checkpoint coordinators or job managers.
- `submit` and `close` can race; the executor may reject submissions if shutdown wins. Callers must handle exceptional completion.
- If tasks ignore interruption, the executor may fail to terminate. This example intentionally leaves resources open in that case because workers may still touch them.
- The cancellation token trips only once drain time expires, giving tasks inside the drain window a chance to finish.
- In production, make deadlines configurable, wire metrics and retry/rollback policies, and avoid hardcoding 10s/5s timeouts everywhere.

## 8. Closing resources in the right order

Resources carry dependencies. A consumer relies on a connection pool; an operator relies on a scheduler; a sink must flush before its producer client closes.

Standard rule: close in reverse order of creation or acquisition:
- Stop upstream data feeders first.
- Drain active operators.
- Flush and commit sinks.
- Close consumers/producers/clients.
- Close connection pools, schedulers, and executors last.

### 8.1. `try-with-resources`

Java's `AutoCloseable` and `try-with-resources` close resources automatically even when exceptions occur:

~~~java
try (var input = openInput();
     var output = openOutput()) {
    transfer(input, output);
}
~~~

Resources close in reverse declaration order (`output` before `input`). If both the body and `close()` throw, Java preserves the primary exception and attaches close exceptions as suppressed exceptions.

### 8.2. Cleanup must be idempotent

A resource may receive multiple close calls from shutdown hooks, cancellation callbacks, or repeated errors. `close()` should tolerate repeated calls safely, or coordinators must enforce single-owner close.

Avoid:
- Committing the same batch twice without idempotency.
- Flushing buffers after closing the underlying client.
- Shutting down schedulers before cleanup timers execute.
- Closing connection pools while workers still hold active connections.
- Swallowing cleanup exceptions without logging or status reporting.

### 8.3. Closing resources when tasks fail

Wrap owned resources in `try-with-resources` inside task scope so failed or interrupted tasks still clean up:

~~~java
try (var transaction = database.beginTransaction()) {
    token.throwIfCancelled();
    writeRows(transaction);
    token.throwIfCancelled();
    transaction.commit();
}
~~~

If cancelled before commit, the transaction implementation must roll back on close or the caller must explicitly roll back. Never assume every `AutoCloseable` rolls back automatically; verify each resource's contract.

## 9. Drain, checkpoint, and commit on shutdown

In stream processing, shutdown can interrupt between reading sources and writing sinks. To prevent losing or duplicating data, coordinate:
- Source offsets/acknowledgements.
- Operator state.
- Pending outputs.
- Sink transactions or idempotency.
- Checkpoint epochs and commit status.

### 9.1. Safe sequence

Typical order:
1. Stop accepting new records or pause sources.
2. Let in-flight records finish traversing the graph.
3. Flush sinks and await commits.
4. Capture state and offset checkpoints per runtime protocol.
5. Confirm checkpoint/commit completion.
6. Close clients and workers.

Exact ordering depends on the engine. Some runtimes coordinate checkpoint barriers while jobs run; some sinks use two-phase commit after checkpoint completion. Follow framework protocols rather than inventing custom sequences.

### 9.2. If the deadline expires before checkpointing

Never save source offsets ahead of committed outputs. On restart, replay from the last consistent checkpoint/offset. Sinks must be idempotent or transactional so replayed records create no duplicate side effects.

If business tolerance allows partial loss, explicitly mark the uncommitted range and alert; never report a clean shutdown as if the entire batch completed.

## 10. Reactor and Reactive Streams: cancel is an upstream signal

In Reactive Streams, a `Subscriber` calls `Subscription.cancel()` to instruct a `Publisher` to stop emitting to that subscription. Cancel is not a terminal `onComplete` or `onError` signal; subscribers must not wait for either terminal callback to confirm cancellation finished.

In Reactor:
- `Disposable.dispose()` cancels the subscription.
- `doOnCancel` runs on cancellation.
- `doFinally` receives `SignalType.CANCEL` on cancellation (in addition to `ON_COMPLETE` and `ON_ERROR`).
- `usingWhen` manages resources with asynchronous cleanup on completion, error, or cancel.

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

record Event(long id) {}

final class RemoteSession {
    static RemoteSession open() {
        return new RemoteSession();
    }

    Flux<Event> events() {
        return Flux.interval(Duration.ofMillis(100))
            .map(Event::new);
    }

    Mono<Void> close() {
        return Mono.fromRunnable(() ->
            System.out.println("Remote session closed")
        );
    }
}

public class ReactorCancellationExample {
    public static void main(String[] args) throws InterruptedException {
        Flux<Event> events = Flux.usingWhen(
            Mono.fromSupplier(RemoteSession::open),
            RemoteSession::events,
            RemoteSession::close,
            (session, error) -> session.close(),
            RemoteSession::close
        ).doFinally(signal ->
            System.out.println("Pipeline ended: " + signal)
        );

        Disposable subscription =
            events.subscribe(event -> System.out.println(event.id()));

        Thread.sleep(500);
        subscription.dispose();
    }
}
~~~

### 10.1. Asynchronous cleanup and completion timing

`usingWhen` picks the cleanup publisher for complete, error, or cancel. Cleanup can continue asynchronously after `dispose()` returns. Therefore, if the application must ensure resources closed before exiting, coordinate lifecycle with an awaitable cleanup `Mono`/publisher inside shutdown—never assume calling `dispose()` alone proves cleanup finished.

Avoid calling `dispose()` arbitrarily from one branch on shared subscriptions. Cancelling one subscriber can affect upstream sources depending on operator sharing semantics. Define explicit ownership, reference counting, or shared publisher lifecycles.

## 11. Deadlines and forced shutdown

Graceful shutdown requires an absolute deadline or remaining time budget. On expiration:
- Stop accepting new work.
- Signal cancellation tokens.
- Cancel/interrupt running tasks.
- Stop schedulers and executors.
- Report unresponsive tasks.
- Do not close resources workers might still access if doing so risks corruption or races.

~~~mermaid
flowchart TD
    R["Shutdown requested"] --> D["Stop intake and drain"]
    D --> Q{"All work completed<br/>before deadline?"}
    Q -->|"Yes"| F["Flush / checkpoint"]
    F --> C["Close resources"]
    C --> X["Stopped"]
    Q -->|"No"| T["Cancel token and interrupt"]
    T --> W{"Workers terminated?"}
    W -->|"Yes"| C
    W -->|"No"| A["Report stuck task / keep dependent resource safe"]
~~~

### 11.1. `shutdown()` and `shutdownNow()`

- `ExecutorService.shutdown()` rejects new submissions while letting queued and running tasks finish.
- `awaitTermination()` waits up to the timeout for workers to exit.
- `shutdownNow()` attempts to interrupt active tasks and returns unstarted tasks; it does not guarantee running tasks actually exited.

Tasks must cooperate with interruption. Calling `shutdownNow()` and immediately closing a database pool while workers still hold connections triggers secondary errors and data loss.

### 11.2. Process termination and shutdown hooks

JVM shutdown hooks can catch termination signals to invoke the coordinator, though hooks provide no absolute guarantees:
- Processes can be forcibly killed (`SIGKILL`).
- Execution environments cap hook runtime.
- Multiple hooks run in unspecified order.
- Hooks must never block forever or start new graphs.

Expose explicit lifecycle/drain endpoints so platforms initiate graceful shutdown before tearing down the process; treat shutdown hooks as a last line of defense.

## 12. Failures during cleanup

Cleanup itself can fail: sink flushes error, socket closes throw, transaction rollbacks fail, or schedulers refuse to terminate.

Preserve both original errors and cleanup errors:
- If the task failed first, keep the task exception as the primary cause.
- Attach close/rollback errors as suppressed exceptions or a cleanup error list.
- Keep closing independent resources even if one close fails.
- Never report `STOPPED_CLEAN` when resources remain open or outputs uncommitted.
- Classify terminal states clearly, such as `STOPPED`, `STOPPED_WITH_ERRORS`, `FORCED`, or `FAILED_TO_TERMINATE`.

Coordinators should aggregate errors rather than aborting on the first close exception. The Java example above captures the first error and appends subsequent ones via `addSuppressed`.

## 13. Observing lifecycle and cancellation

Track metrics/logs per phase:

| Metric | Meaning |
| --- | --- |
| Active task count | Tasks currently running |
| Cancellation requested count | Tasks signaled to cancel |
| Cancellation latency | Delay from request until task exits |
| Interrupt-ignored count | Tasks failing to exit after interrupt/deadline |
| In-flight records | Accepted records not yet finished |
| Drain duration | Time spent draining |
| Flush/checkpoint duration | Time spent flushing and checkpointing |
| Resource close failures | Errors thrown during resource cleanup |
| Shutdown duration | Total shutdown time |
| Forced shutdown count | Shutdowns escalating to forced stop |

Logs should include `jobId`, `operatorId`, `taskId`, `cancellationScope`, `shutdownReason`, `deadline`, `checkpointId`, and final status. Avoid per-record logging during shutdown; focus on phase progress and stuck tasks.

## 14. Testing cancellation and shutdown

Do not test only clean normal completions. Test race conditions and cleanup failures.

| Scenario | What to verify |
| --- | --- |
| Shutdown while graph is idle | Stops intake and closes resources cleanly |
| Shutdown with active tasks | Tasks drain cleanly within deadline |
| Deadline expires | Cancellation tokens and interrupts fire |
| Task ignores interrupts | Coordinator reports stuck task rather than faking clean stop |
| Cancel one branch | Independent branches keep running if policy permits |
| Cancel whole graph | Cancellation reaches every child in scope |
| Task throws during close | Both primary and cleanup exceptions are preserved |
| Close called twice | Does not corrupt or double-close resources |
| Shutdown interrupted | Performs safe cleanup and restores interrupt flag |
| Reactor subscription disposed | Upstream receives cancel and `usingWhen` cleanup runs |
| Checkpoint/commit fails | Offsets never advance past consistent output |
| Retry after shutdown | Replayed events produce zero duplicate side effects |

### 14.1. Time-independent tests

Use latches, fake clocks, or virtual schedulers to verify:
- Tasks entered running state before shutdown starts.
- Drain finishes when tasks unblock.
- Deadline forced stop triggers on the right branch.
- Cleanup runs exact expected counts and order.
- Cancellation tokens are polled at checkpoints.

With Reactor, use `StepVerifier` and virtual time to test timeouts/cancellation without long `Thread.sleep` calls. With `ExecutorService`, use `CountDownLatch` or `Phaser` for deterministic synchronization.

## 15. Common design pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Future` shows cancelled while CPU spins | `CompletableFuture.cancel` does not interrupt suppliers | Track underlying `FutureTask`/handles and use cooperative cancellation |
| Shutdown loses in-flight outputs | Workers stopped before drain/flush | Stop intake, drain, flush, and commit |
| Resources closed while tasks run | Cleanup doesn't await worker termination | Wait for workers to stop before closing dependencies |
| Tasks never stop | Ignoring tokens/interrupts or un-timed blocking I/O | Add cancellation checks and I/O timeouts |
| Cancelling one branch kills another | Overly broad cancellation scope or unowned shared source | Define child scopes and reference counting |
| Sink duplicates after restart | Inconsistent commit/offset positions | Checkpoint protocol, transactions, or idempotency |
| Cleanup error skips remaining resources | Aborting on first close exception | Collect errors and keep closing independent resources |
| Shutdown hook hangs | Infinite waits or heavy logic inside hooks | Finite deadlines and lifecycle coordinators |
| Reactor `dispose` leaves resources open | Treating `dispose` as synchronous close completion | Use `usingWhen` and await cleanup publishers |
| Swallowed thread interrupts | Catching `InterruptedException` and looping onward | Halt task or restore interrupt flag |

## 16. Practice exercise

An order-processing pipeline includes:
- Source reading broker messages.
- Validator checking schemas.
- Enricher calling a customer service.
- Aggregator holding state per `orderId`.
- Sink writing results to a database.

Upon receiving a shutdown command, the system has at most 20 seconds to stop.

Requirements:

1. Determine the order of stop intake, drain, flush, checkpoint, and resource close.
2. Distinguish a task receiving cancellation from a task fully stopping.
3. If Enricher is in a slow API call, design appropriate timeouts and cancellation.
4. If Aggregator holds uncheckpointed state, decide how to drain or persist.
5. If Sink flush fails, which terminal status should the system report?
6. Explain why `CompletableFuture.cancel(true)` cannot reliably halt background work.
7. Design cancellation scopes so Enricher can cancel without stopping an audit branch that must keep running.
8. Propose close order for broker consumer, database client, and executor.
9. If shutdown itself gets interrupted, how should interrupt flags and cleanup behave?
10. Sketch pseudocode or Java for a coordinator draining within deadline then force-cancelling stragglers.

### Reference hints

- Stop the broker consumer first so no new messages enter; drain accepted messages through the graph.
- Flush the sink and checkpoint state/offsets per runtime protocol before closing clients.
- Cancellation requests are only signals; await task completion or enforce deadlines.
- Enricher should enforce I/O timeouts, HTTP client cancellation APIs, and token checks between steps.
- If Aggregator has uncheckpointed state, either persist/checkpoint it or replay from consistent offsets on restart.
- On flush failure, never claim clean shutdown; report stopped-with-errors/failed per policy.
- `CompletableFuture.cancel` updates future state without interrupting suppliers.
- Audit gets its own child scope; cancel it only when graph policy requires or after audit drains.
- Close in reverse dependency order: stop consumer, drain operators, flush sink, close clients, then close executors/schedulers per ownership.
- On `InterruptedException`, halt safely, run bounded cleanup, and restore the interrupt flag before returning.
- Combine deadlines, `CancellationToken`, `FutureTask.cancel(true)`, `awaitTermination`, and verification that workers actually terminated.

## 17. Key takeaways

- Completion, failure, and cancellation are three distinct lifecycle outcomes.
- A cancellation request does not prove a task stopped or its resources closed.
- Cancellation propagates by scope and dependency; stopping one branch need not stop the whole graph.
- Graceful shutdown steps through stop intake, drain, flush, checkpoint/commit, stop workers, and close resources.
- `CompletableFuture.cancel` does not interrupt running suppliers; track execution handles if workers must be stopped.
- Java interruption is cooperative; tasks must check interrupts or cancellation tokens and never swallow `InterruptedException`.
- Close resources only after workers finish using them, typically in reverse acquisition order.
- `try-with-resources` ensures cleanup on errors and preserves suppressed exceptions.
- Reactive Streams cancel emits no `onComplete`/`onError`; Reactor's `usingWhen` handles async cleanup across complete/error/cancel.
- Deadlines, forced stops, stuck-task metrics, and idempotent cleanup make shutdown observable and recoverable.

When designing a dataflow lifecycle, explicitly specify **who can cancel, which tasks receive cancellation, at what safe points tasks exit, which data must drain or checkpoint, and which resources close strictly after workers terminate**. Those rules keep graph shutdown controlled while preserving data consistency.
