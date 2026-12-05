# Tracking Completion According to Each Scheduler's Contract

Saying a task is "done" can mean several things: the schedule tick was handled, the task was handed off to an executor, the business method returned, or the data was durably persisted. Choosing the wrong signal can cause an application to report success while a report is still running, release a lock too early, or shut down while a worker is still writing data.

In Spring Concurrency, completion tracking must reflect **what the scheduler actually manages**. `ThreadPoolTaskScheduler` typically runs task bodies on its own scheduler workers. `SimpleAsyncTaskScheduler` can manage only triggering and dispatch the task body onto another thread. A `ScheduledFuture` from those two models must not be treated as making the same promise about business outcomes.

This lesson guides choosing completion signals for one-shot tasks, recurring jobs, and multi-layered async flows—while distinguishing success, failure, timeout, cancellation, and actual termination.

## 1. Define What Must Be Awaited Before Choosing an API

Before writing `get()`, `isDone()`, or `cancel()`, answer: **which event allows the next business step to proceed?**

Consider report generation:

```text
Register schedule
   → due
      → dispatch task
         → start reading data
            → generate file
               → file saved successfully
                  → mark report status succeeded
```

If the next step is sending a download link, waiting only for "task dispatched" is too early. If the next step is merely displaying "request scheduled," waiting for the file to finish generating is unnecessary.

Name signals after what they actually prove:

- `scheduled`: the request was accepted by the scheduler.
- `started`: business code actually began running.
- `businessCompleted`: defined business work finished.
- `persisted`: results were confirmed durably stored.
- `terminated`: the worker has exited the protected processing scope.

Never overload a single `done` flag for all of these meanings. Specific names expose immediately when an early signal is being misused to authorize a critical follow-up action.

## 2. What Work Does ScheduledFuture Track?

`ScheduledFuture` combines `Future`'s waiting, cancellation, and status inspection with delay timing for a scheduled task. Yet the decisive question remains: **does the Runnable represented by that future execute the full business work or only perform dispatch?**

Compare the two models:

```text
Direct execution model

ScheduledFuture ── tracks ──► Runnable executing business logic
                                 |
                                 └── returns after work finishes

Handoff model

ScheduledFuture ── tracks ──► Runnable triggering/dispatching
                                 |
                                 └── another executor accepts task
                                        |
                                        └── business work still running
```

In the second model, you cannot stretch the future's meaning from "dispatch finished" to "worker finished." To obtain that guarantee, a signal must connect directly from the real worker back to the observer.

This is also why `Future.get()` is not a universal barrier for all related background activity. It only provides guarantees for the task that future directly represents, not every thread that task spawned.

## 3. ThreadPoolTaskScheduler: Task Bodies Typically Run on Scheduler Workers

`ThreadPoolTaskScheduler` wraps a pooled scheduling mechanism. For a regular synchronous `Runnable`, a scheduler worker runs the body of that `Runnable` itself.

One-shot example:

```java
ScheduledFuture<?> scheduled = scheduler.schedule(
    () -> reportService.generateAndStore(),
    Instant.now().plusSeconds(10)
);
```

If `generateAndStore()` returns only after all awaited business work completes, normal completion of the one-shot task signals that the call finished. `scheduled.get()` is then a valid way to wait for that represented task to finish.

Check two additional conditions:

1. `generateAndStore()` does not dispatch work elsewhere and return early.
2. The scheduler's error-handling policy does not swallow an error the caller needs to distinguish from success.

The next snippet completely shifts that boundary:

```java
ScheduledFuture<?> scheduled = scheduler.schedule(
    () -> asyncReportService.generate(),
    Instant.now().plusSeconds(10)
);
```

If `generate()` passes through an `@Async` proxy, the `Runnable` run by the scheduler may finish as soon as the async call is submitted. The scheduler's future does not automatically become the result future of the async task.

Therefore, even with `ThreadPoolTaskScheduler`, trace execution all the way to the real business completion point.

## 4. ConcurrentTaskScheduler: Inspect the Wrapped Executor

`ConcurrentTaskScheduler` is an adapter that can wrap a `ScheduledExecutorService`. When wrapping a standard JDK implementation with a synchronous `Runnable`, the returned future reflects task execution under the wrapped executor's contract.

Do not conclude from the adapter name alone that an independent async execution layer exists, or that it shares a pool size with another scheduler in the application.

When evaluating a configuration, verify:

- Which `ScheduledExecutorService` is provided?
- Does the `Runnable` execute the entire business flow?
- Are wrappers altering exception propagation?
- Does any layer down the chain delegate further to another executor?

If using a custom `TaskScheduler` or third-party implementation, verify its exact contract. A shared interface does not allow assuming identical execution, lifecycle, and error semantics across all implementations.

## 5. SimpleAsyncTaskScheduler: Separate Schedule Futures from Worker Completion

`SimpleAsyncTaskScheduler` was introduced in Spring Framework 6.1. For fixed-rate and trigger schedules such as cron, it separates triggering from running the task body; under typical configuration, each run moves onto a separate thread. On Java 21+, it can be configured to use virtual threads.

Consequently, the schedule-managed step may finish dispatch while business work is still in flight. Never use the schedule's future as general proof that a worker finished, a file exists, or a transaction committed.

An important exception is fixed delay: this scheduler runs fixed-delay jobs on a dedicated fixed-delay thread to preserve the pause after the previous invocation completes. That branch differs in execution semantics from the fixed-rate or cron dispatch branch.

Still, even on the fixed-delay branch, if the `Runnable` calls an async API and returns early, the scheduler's completion boundary stops at that synchronous call. No scheduler automatically tracks background work your application spawned elsewhere.

With `SimpleAsyncTaskScheduler`, when business outcomes must be tracked, place completion signals around **the actual task body** rather than inferring them from schedule firing.

## 6. A One-Shot Run and a Recurring Schedule Are Different Objects

A one-shot task has one natural endpoint: that single execution returns or fails.

A recurring schedule has at least two distinct entities to track:

```text
Recurring schedule: persists across many triggers
    ├── run 101: succeeded
    ├── run 102: failed
    ├── run 103: running
    └── run 104: not yet due
```

The future representing a recurring schedule is not a result future for run 101 alone. With `ScheduledExecutorService` periodic tasks, calling `get()` is not a per-cycle result channel; the schedule keeps running until cancelled or abnormally terminated.

Do not write code like the following to "wait for the next run to finish":

```java
ScheduledFuture<?> recurring = scheduler.scheduleAtFixedRate(
    this::refresh,
    Duration.ofSeconds(30)
);

recurring.get(); // Not a per-run signal for the next refresh cycle.
```

To track individual runs, create a `runId`, status, and dedicated signal per run. To know whether the entire schedule was stopped, inspect the schedule handle—yet still track already-dispatched runs that may still be executing.

For `Trigger`-based schedules, triggers can also stop providing next execution times. When registering with `TaskScheduler.schedule(Runnable, Trigger)`, account for the possibility of no scheduled execution rather than assuming a usable handle is always returned.

## 7. Choosing a Signal by Objective

| Objective to Prove | Signal to Use | Extra Checks Required |
|---|---|---|
| Schedule registered successfully | Registration API returned without admission error | Does not prove task body ran |
| Synchronous one-shot Runnable ended | Task's future, if scheduler contract covers the Runnable body | No hidden async handoff; understand error policy |
| Worker in another layer finished | Future, completion stage, or callback completed by worker | Completed at the exact end of business work |
| One run of a recurring schedule finished | Dedicated signal tied to `runId` | Do not confuse with the recurring schedule handle |
| Results committed / persisted durably | Confirmation from transaction or storage boundary | In-memory computation finishing is insufficient |
| Work no longer uses resources | Confirmation that worker exited the protected scope | Timeout or cancel request alone is insufficient |
| All awaited tasks completed | Aggregation of all relevant completion signals | Task set must be bounded and not still growing |

Usually the cleanest choice separates the schedule-control handle from the business-outcome signal. Those two objects carry distinct responsibilities and reach terminal states at different times.

## 8. Example: Emitting Signals from the Real Task Body

The example below creates a handle for a single run, separating scheduling control from business outcome. It uses Java 17+ `record` syntax.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ScheduledFuture;
import org.springframework.scheduling.TaskScheduler;

public class ReportRunService {
    private final TaskScheduler scheduler;
    private final ReportWork work;

    public ReportRunService(TaskScheduler scheduler, ReportWork work) {
        this.scheduler = scheduler;
        this.work = work;
    }

    public RunHandle scheduleOne(Instant when) {
        String runId = UUID.randomUUID().toString();
        CompletableFuture<RunResult> outcome = new CompletableFuture<>();

        Runnable observedWork = () -> {
            long started = System.nanoTime();
            try {
                // Must return only after awaited business work finishes.
                work.generateAndStore(runId);
                Duration elapsed = Duration.ofNanos(
                        System.nanoTime() - started
                );
                outcome.complete(new RunResult(runId, elapsed));
            } catch (RuntimeException | Error ex) {
                outcome.completeExceptionally(ex);
                throw ex;
            }
        };

        try {
            ScheduledFuture<?> scheduled =
                    scheduler.schedule(observedWork, when);
            return new RunHandle(
                    runId,
                    scheduled,
                    outcome.minimalCompletionStage()
            );
        } catch (RuntimeException ex) {
            outcome.completeExceptionally(ex);
            throw ex;
        }
    }

    public interface ReportWork {
        void generateAndStore(String runId);
    }

    public record RunResult(String runId, Duration elapsed) {}

    public record RunHandle(
            String runId,
            ScheduledFuture<?> scheduled,
            CompletionStage<RunResult> outcome) {}
}
```

`outcome` is completed inside the wrapper surrounding business logic. It therefore does not signal success when dispatch finishes. `minimalCompletionStage()` exposes an observation stage without granting callers permission to call `complete()` on the internal future.

This snippet demonstrates **observing work once the wrapper executes**, not a complete job-management system. Cases exist where the wrapper never executes:

- The schedule is cancelled before becoming due.
- The scheduler or target executor rejects dispatch when triggered.
- The application shuts down before execution starts.

In those cases, no worker ever calls `outcome.complete(...)`. A system guaranteeing terminal status for every run must handle cancellation coordination, dispatch failures, and unstarted-run detection. Wrapping a function body with `CompletableFuture` alone does not cover every lifecycle state.

Similarly, never replace `generateAndStore()` with a method that merely submits work to another executor. If business logic continues asynchronously, chain `outcome` to the actual business future rather than completing right after submission.

## 9. Observe Asynchronously Instead of Blocking Scheduler Threads

Once you have a stage accurately representing business outcomes, attach a callback:

```java
ReportRunService.RunHandle handle = service.scheduleOne(
    Instant.now().plusSeconds(5)
);

handle.outcome().whenComplete((result, error) -> {
    if (error != null) {
        log.error("Run {} failed", handle.runId(), error);
    } else {
        log.info("Run {} completed in {} ms",
                result.runId(), result.elapsed().toMillis());
    }
});
```

Callbacks without the `Async` suffix may execute on whichever thread completes the stage. Keep them brief; if heavy follow-up work is required, run it on an explicitly chosen executor and track that step's result as well.

Avoid blocking workers of a bounded pool while waiting for subtasks needing that exact same pool:

```text
Worker 1: waiting on subtask in the same pool
Worker 2: waiting on subtask in the same pool
Queue:    subtasks with no free worker to run them
```

A semantically valid future can still stall progress if waiting starves execution capacity. For dependent steps, chaining completion stages or restructuring flow is safer than calling `get()` inside scheduled tasks.

## 10. isDone Does Not Mean Succeeded

`Future.isDone()` only indicates the future terminated in one of its terminal modes: normal completion, failure, or cancellation.

Therefore:

```java
if (future.isDone()) {
    // Never infer business success from this alone.
}
```

To distinguish outcomes on a meaningful future, retrieve results and handle exceptions via the appropriate API. On a standard task `Future`, `get()` can:

- Return normally.
- Throw `ExecutionException` if the task failed and propagated the error through the future.
- Throw `CancellationException` if the future was cancelled.
- Throw `InterruptedException` if the waiting thread was interrupted.
- With a timeout overload, throw `TimeoutException` when the wait expires.

When catching `InterruptedException` without rethrowing, restore the interrupt status per application policy. Never collapse all terminal states into a single "job completed" message.

Even a normal return from `get()` proves only what that future represents. If it tracked dispatch or wrapped code that swallowed errors, adjust business conclusions accordingly.

## 11. Exception Policies Change How Outcomes Are Observed

In Spring scheduling, task errors can flow through an `ErrorHandler`. Under common default handling, recurring tasks log errors so the schedule can continue, whereas one-shot tasks propagate errors differently. Custom configurations alter this behavior.

This creates two separate questions:

1. Did the current run fail?
2. Will the schedule continue triggering future runs?

A schedule still running does not prove prior runs succeeded. Conversely, allowing an error to terminate repetition can silently halt critical jobs if no alert fires.

Record per-run outcomes at business boundaries and configure the scheduler's error policy intentionally—do not watch only overall schedule liveness.

In handoff architectures, business failures may happen after the trigger step finishes. Do not expect a trigger-step future to capture errors from a worker it does not represent.

## 12. Timeout and Cancellation Do Not Prove the Worker Stopped

Suppose a caller waits at most 500 ms. Upon expiration, two realities can hold simultaneously:

```text
Caller: timed out, stopped waiting
Worker: still querying the database or writing a file
```

An observer's timeout only caps how long the observer waits. It does not roll back a transaction, delete a partial file, or close a network call.

Similarly, `cancel(true)` is a cancellation request that may send an interrupt via the future mechanism. It does not guarantee running code stops immediately. With handoff schedules, cancelling the schedule handle does not automatically cancel already-dispatched tasks.

If you need to know when a business lock can be released or the next run permitted, track a signal proving the worker exited the protected scope. Model lifecycle explicitly:

```text
RUNNING
   ├── finished work    → SUCCEEDED
   ├── error            → FAILED
   └── cancel requested → CANCEL_REQUESTED
                              |
                              └── worker confirms exit → actual termination
```

Never mark status succeeded or "safely stopped" merely because a wait timer elapsed. When tasks may finish late, business state must tolerate that possibility, especially around side effects and retries.

## 13. Method Return Does Not Guarantee Data Committed

Where a completion signal is emitted relative to transaction boundaries is critical.

If an outer wrapper invokes a bean through a `@Transactional` proxy, and the call returns only after the transaction interceptor commits, emitting the completion signal after that call returns reflects the commit boundary appropriately.

Conversely, if code inside the transactional method calls `outcome.complete(...)` before returning, callbacks may fire while the transaction has not yet committed. Commit can still fail afterward.

Depending on requirements, emit signals outside the transaction boundary or use an appropriate post-commit hook. When propagating durable events to external systems, also address process crashes and the gap between database commit and event emission.

Never treat a "done" log line or an entry in an in-memory `ConcurrentHashMap` as proof of durable storage. In-memory futures vanish when the JVM stops. Jobs needing restart recovery require persisted state records and out-of-process reconciliation.

## 14. Tracking the Full Lifecycle of Schedules and Runs

A recurring system often needs two datasets:

| Schedule Metadata | Per-Run Metadata |
|---|---|
| Schedule ID, cron expression, or period | `runId`, source schedule ID |
| Schedule enabled or stopped | Due, started, and finished timestamps |
| Most recent trigger timestamp | Succeeded, failed, skipped, or waiting status |
| Handle to cancel the schedule | Result, error type, and progress |
| Post-error continuation policy | Cancellation request and worker exit confirmation |

At application shutdown, stop emitting new runs and then track active runs. Closing a scheduler does not always mean waiting for every handed-off task; if a target executor exists, manage its lifecycle too.

With multiple replicas, local state reflects only one JVM. Tracking "all work finished" requires defining scope: one schedule on one instance, all replicas, or an entire batch backed by durable work items.

Examples in this lesson use synchronous `Runnable`s. For reactive workloads or APIs with subscription lifecycles, observe completion of that reactive pipeline; simply creating or returning a `Publisher` does not prove data finished processing.

## 15. Selection Workflow in a Real Scenario

Suppose an application generates reports every minute and lets users download files upon completion:

1. Identify the exact scheduler and whether it runs task bodies or hands off to workers.
2. Identify each report run uniquely with a `runId`; never use the recurring schedule future to represent individual reports.
3. Emit the success signal after file persistence and required status-update boundaries.
4. Record failures at the business boundary while intentionally configuring whether the schedule continues after errors.
5. Define observer timeouts, resource timeouts, and cooperative worker-stop signaling.
6. Model states for runs that failed to start, were rejected, or were cancelled before starting.
7. Persist state outside the JVM if users query history or recovery across restarts is required.

Validate the design against key failure cases: a run lasting longer than the period, failure after handoff, observer timeout while a worker still runs, cancellation prior to start, and mid-run application shutdown. Every signal must continue proving only the exact milestone it was named for.

A reliable completion signal is emitted at the boundary of the work the business truly needs to await. The scheduler decides when and how triggers fire; the application must wire completion signals accurately from execution back to decision points.
