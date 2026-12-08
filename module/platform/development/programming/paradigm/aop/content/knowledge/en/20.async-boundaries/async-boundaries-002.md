# Measuring Asynchronous Task Creation and Completion Time with AOP

## 1. The Problem: One Call, Two Different Completion Points

When a method creates or submits an asynchronous task, **the method can return before the work actually finishes**. An *around* advice that only measures from the start of the call until the method returns reflects the task creation/submission time; it does not automatically reflect asynchronous execution time.

For example, `createTask()` returns a `CompletionStage` after submitting work to an `Executor`. The calling thread continues doing other work, while the task may be waiting in a queue, running, or waiting on I/O. Measuring a single interval makes it easy to conclude erroneously that the work is "very fast" merely because the task-creating function returned quickly.

The goal of measuring at the asynchronous boundary is to distinguish:

- **Task creation/submission latency:** the synchronous cost of calling the method that creates the task and returning the tracking object.
- **End-to-end completion latency:** from the start of the call until a completion signal of success, failure, or cancellation is observed.
- **Actual execution time:** from when the task *starts running* until the measured unit of work finishes. This figure cannot be inferred accurately solely by looking from outside the task-submission call.

The time milestones that must be kept distinct:

~~~text
Calling thread:
t0: enter advice → call method (proceed) → t1: method returns handle
                                                        |
Async thread:                queue wait → start running → finish
                                                        |
                              callback observes completion at tObserved

creation = t1 - t0
completion_observed = tObserved - t0
~~~

**Naming note:** `tObserved` is when the callback observes the completion state, not necessarily the exact moment the core task finished. If the task completes before the callback is registered, the callback may run immediately upon registration; in that case `tObserved` is later than the actual completion time. Likewise, the interval `tObserved − t1` must not be treated as "task CPU time."

Use **`System.nanoTime()`** to take monotonic elapsed time differences. Do not use `System.currentTimeMillis()` to measure durations because wall-clock time can be adjusted. Convert nanoseconds to milliseconds by dividing by `1_000_000.0`.

## 2. At Which Boundary Should Measurement Be Placed in Advice?

In AOP, a *join point* is a point where interception is possible (such as method call/execution); a *pointcut* selects which points to measure; *advice* contains the measurement behavior; *weaving* or an interceptor/proxy mechanism attaches that behavior to the call flow. The pointcut scope should target the specific APIs that create/submit tasks rather than scanning every asynchronous method in the system.

A proper *around advice* design for a method returning `CompletionStage` follows this sequence:

1. Record `t0` **before** transferring control to the original method via `proceed()`.
2. If `proceed()` throws an exception immediately, record a **synchronous** error and the elapsed time until the throw, then rethrow that exception.
3. If `proceed()` returns normally, record `t1` and the **creation** metric.
4. Attach a **non-blocking** callback to the `CompletionStage` to observe success/failure/cancellation.
5. Inside the callback, record `tObserved` and the **completion_observed** metric, along with the terminal status.
6. Return a handle whose contract matches the API's return type; never call `get()` or `join()` inside advice to wait for completion.

Measuring **creation** and **completion_observed** separately helps distinguish between "slow work submission" and "fast work submission but long wait for results." If you want to know how long the queue took, you must add a **task-start** milestone inside the executed work itself; if you want to know when a processing pipeline finishes, you must observe the handle of the **final stage** that the caller actually waits on.

### Paths That Must Be Accounted For Properly

| Path | Task creation metric | Completion metric |
| --- | --- | --- |
| Method returns an incomplete `CompletionStage` | Recorded immediately at `t1` | Recorded when the callback runs |
| Stage already completed before advice attaches callback | Still recorded at `t1` | Callback may run immediately on the registering thread |
| `proceed()` throws a synchronous error | Record `creation-failed`; no valid handle | Do not fabricate an asynchronous completion event |
| Stage completes with an exception | Record `creation` normally | Record `FAILED`, preserving original error |
| Stage is cancelled | Record `creation` normally | Record `CANCELLED` if cancellation type can be determined |
| API returns `void` / provides no handle | Can only measure submission at the call | Must instrument the task internally; do not guess when it finishes |

`CompletionStage.whenComplete()` receives both the result value and the error; it is **not a blocking wait operation**. The callback may run on the thread completing the stage or immediately upon registration if the stage is already done. Therefore, the callback should be ultra-short and avoid slow I/O or heavy work; metric recording should go through a low-overhead collector.

## 3. Standalone Java 17 Example: Simulating Around Advice

The following program uses a wrapper class serving the exact role of *around advice*: wrapping the `createTask()` call, measuring when the method returns, and attaching an observer to the `CompletionStage`. This illustrates the AOP mechanism in plain Java so it can be compiled directly; in a real AOP system, pointcuts and weaving can attach the same logic to join points without manually creating wrappers for every service.

Create **`AsyncTimingDemo.java`**:

~~~java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class AsyncTimingDemo {
    interface TaskService {
        CompletionStage<String> createTask(String id);
    }

    static final class AsyncTaskService implements TaskService {
        private final Executor executor;
        private final CountDownLatch release;

        AsyncTaskService(Executor executor, CountDownLatch release) {
            this.executor = executor;
            this.release = release;
        }

        @Override
        public CompletionStage<String> createTask(String id) {
            return CompletableFuture.supplyAsync(() -> {
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new CompletionException(e);
                }
                return "done:" + id;
            }, executor);
        }
    }

    // Wrapper simulating "around" advice; no AOP library required.
    static final class TimingAspect implements TaskService {
        private final TaskService target;

        TimingAspect(TaskService target) {
            this.target = target;
        }

        @Override
        public CompletionStage<String> createTask(String id) {
            long entered = System.nanoTime();
            CompletionStage<String> stage;
            try {
                stage = target.createTask(id); // equivalent to proceed()
            } catch (RuntimeException | Error ex) {
                emit("creation failed", System.nanoTime() - entered,
                        id, "SYNC_ERROR");
                throw ex;
            }

            long returned = System.nanoTime();
            emit("creation", returned - entered, id, "RETURNED");
            if (stage == null) {
                throw new IllegalStateException(
                        "TaskService must return a CompletionStage");
            }

            // Do not call join()/get(): calling thread is not blocked.
            return stage.whenComplete((value, error) -> {
                long finished = System.nanoTime();
                emit("completion", finished - entered, id,
                        error == null ? "SUCCESS" : "FAILED_OR_CANCELLED");
            });
        }

        private static void emit(
                String phase, long nanos, String id, String state) {
            System.out.printf(Locale.ROOT,
                    "%s id=%s state=%s duration=%.3f ms%n",
                    phase, id, state, nanos / 1_000_000.0);
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch release = new CountDownLatch(1);
        try {
            TaskService service =
                    new TimingAspect(new AsyncTaskService(executor, release));
            CompletionStage<String> result = service.createTask("A");
            System.out.println("caller: continues other work");
            release.countDown();
            System.out.println(
                    "result: " + result.toCompletableFuture().join());
        } finally {
            release.countDown();
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AsyncTimingDemo.java
java AsyncTimingDemo
~~~

Sample run output (durations are **variable**, not fixed values):

~~~text
creation id=A state=RETURNED duration=2.478 ms
caller: continues other work
completion id=A state=SUCCESS duration=25.900 ms
result: done:A
~~~

**Why is the measurement meaningful?** `CountDownLatch` prevents the task from finishing until the calling thread prints the `"caller"` line. Therefore, creation time is printed first, and completion time appears after the latch is released. The completion interval includes the time spent waiting on the latch; there is no basis to conclude that the task body spent CPU cycles for that entire interval. This example was compiled in Java 17 mode and ran successfully.

**Why return `stage.whenComplete()`?** The illustrative snippet returns the dependent stage so the caller only prints the result after the metric-recording callback finishes. This is an intentional choice to observe ordering in the lab exercise. In production advice, if you must preserve **the exact `Future`/`CompletionStage` object returned**, cancellation capability, or a concrete return type such as `CompletableFuture`, register the observation via `stage.whenComplete(...)` and then **return the original stage**. A dependent stage does not necessarily preserve the identity or cancellation semantics of the original stage. The metric recorder must also avoid throwing exceptions so it does not alter the business outcome.

### Measure Errors Where They Occur

- **Synchronous errors:** executor rejects the task, invalid arguments, or the method throws a `RuntimeException` before returning a handle. Advice catches it, records `creation-failed`, and rethrows; do not wait for completion.
- **Asynchronous errors:** a `CompletionStage` was already returned, but the task fails later. The callback receives `error`; do not confuse it with an error during task creation. If root-cause classification is needed, unwrap `CompletionException` layers according to the API rules and preserve the original error trace.
- **Cancellation:** `CompletionStage` is an abstract interface; cancellation typically goes through `CompletableFuture` or a concrete task API. Do not assume every `error` is a business error. The example groups the state as `FAILED_OR_CANCELLED` to avoid assigning an unverified cancellation label.
- **Valid null results:** a callback with `value == null` can still carry `SUCCESS` if `error == null`. Avoid using `value == null` to detect failure.

## 4. When the API Does Not Return a `CompletionStage`

Not every task provides a `CompletionStage`. With **`Executor.execute(Runnable)`**, `execute()` itself returns `void` and usually only guarantees that submission was accepted or rejected. An around advice placed around `execute()` only measures task submission. To observe when the task **starts and finishes**, you must wrap the `Runnable` at submission time:

~~~java
long submitted = System.nanoTime();
Runnable observed = () -> {
    long started = System.nanoTime();
    try {
        originalRunnable.run();
    } finally {
        long finished = System.nanoTime();
        recordQueueDelay(started - submitted);
        recordExecutionTime(finished - started);
        recordTotalTime(finished - submitted);
    }
};
executor.execute(observed);
~~~

This is an **illustrative snippet**, assuming `originalRunnable`, `executor`, and the `record...` functions are provided externally; it is not a standalone Java program. Task wrapping must happen on the exact submission path into the executor, and you must separate "rejected immediately on submission" errors from "occurred during `run()`" errors. If the queue cancels the task before `run()` is invoked, this `finally` block does not execute: to accurately count pre-execution cancellations, you must also observe the lifecycle of the executor's `Future`/task.

With **`ExecutorService.submit(Callable)`** returning a `Future` rather than a `CompletionStage`, you should not spawn a thread solely to call `Future.get()` and wait; that consumes extra resources and can lead to contention or deadlock. You can wrap the `Callable` or use an appropriate task/`FutureTask` lifecycle tracking mechanism. When a `Future` ends, distinguish among success, failure, cancellation, and removal from the queue.

For **fire-and-forget** tasks, if you only hold a submission call with no handle, external AOP cannot infer "entire process completed" when the submission method returns. You need an observation point inside the task or a correlated completion signal (`correlation ID`).

## 5. Multi-Stage Measurement and Async Chain Boundaries

Suppose an API creates task A, then combines steps B and C. If the method returns a handle representing only A, the advice callback will report A completed even though B and C are still running. If the API returns **the final stage of the chain**, the callback measures when that chain finishes according to its contract. Detached steps not included in the returned stage are not automatically within the measurement scope.

There are four timing groups commonly recorded:

| Measurement interval | Start | End | Question answered |
| --- | --- | --- | --- |
| submission | Advice entry | `proceed()` returns | Is creating/submitting the work slow? |
| queue wait | Task submitted | Task actually starts | How long did the work wait in the queue? |
| execution | Task starts | Measured unit of work finishes | How long did the task body run? |
| end-to-end observed | Advice entry | Callback on contract handle finishes | How long did the caller wait until the completion signal? |

Do not mechanically assume **end-to-end = submission + queue wait + execution**: intervals can overlap, callbacks can be delayed, and stage chains also include I/O time or additional steps. When diagnosing performance bottlenecks, record the actual milestones right where they occur.

If a `CompletionStage` already finished before advice registers the callback, the `completion_observed` metric measures **detection latency** (when the callback executes) and cannot retroactively recover the stage's absolute completion time from this API. To be more accurate, instrument the completion signal emitter.

## 6. Reliable AOP Design in Real Applications

**Choose pointcuts carefully:** target the exact methods responsible for creating/submitting tasks with a well-defined return contract. An overly broad pointcut can measure the same work repeatedly across multiple wrapper layers, generating duplicate metrics and extra overhead. Distinguish the "work-submission method" join point from the "Runnable/Callable body execution" join point to avoid conflating the two phases.

**Preserve business contracts:** call `proceed()` **exactly once**. Advice must return the exact type of object the caller expects; do not block and wait, alter exceptions, swallow errors, change the execution thread, or turn a business timeout into an observation timeout. If the metric-recording callback encounters an error, metric recording must not corrupt the task result.

**Propagate context across threads:** request/trace IDs and metric labels should be captured before leaving the calling thread; do not assume `ThreadLocal` on the callback thread matches `ThreadLocal` on the submitting thread. Be careful if the context holds resources that need cleanup upon completion or cancellation.

**Emit operable metrics:** use histograms/timers for creation and completion, and counters for `SUCCESS`, `FAILED`, `CANCELLED`, and `SYNC_ERROR`. Name them consistently, such as `async.task.creation.duration` and `async.task.completion.duration`; labels should have bounded cardinality such as task type or endpoint. Never put unique request IDs, usernames, or full exception messages into labels because that causes metric time-series cardinality explosion.

**Limit noisy observers:** the completion callback can run directly on the task execution thread; synchronous logging, file writes, or network sends in the callback delay that thread. When pushing data to a collector, prefer fast buffering; if using a callback that switches executors, explicitly document whether the metric measures callback execution time or completion signal time.

**Understand AOP tool limits:** advice only observes join points actually applied by the weaving/interception mechanism. Self-invocations bypassing interceptors or tasks created elsewhere will not appear in measurements unless the corresponding AOP mechanism covers them. Do not treat missing metrics as proof that a task did not run.

## 7. Testing and Common Pitfalls

Measurements can be verified with four concrete scenarios:

1. **Block the task with a latch:** the method returns the handle quickly; while the latch is closed there must be no completion metric; once opened there must be exactly one completion.
2. **Throw immediately on submit:** replace the executor with one that rejects submissions; there must be `creation-failed`, the exception must propagate, and no spurious completion report may occur.
3. **Complete asynchronously with error:** return a `CompletableFuture` completed with `completeExceptionally`; there must be creation followed by one error completion, and the caller still receives the failure.
4. **Already-completed or cancelled stage:** the callback must still observe termination; error/cancelled state is classified based on actual API data, and do not assume the callback runs on a worker thread.

Common mistakes to avoid:

- **Stopping the timer right after `proceed()` and calling that number task execution time:** only measures the synchronous call path.
- **Using `join()`/`get()` inside advice:** turns an asynchronous call into a synchronous wait and distorts both behavior and metrics.
- **Treating callback time as CPU execution:** the end-to-end interval includes queue wait, I/O, callback delay, and secondary stages.
- **Using `currentTimeMillis()` for elapsed time:** can be wrong when the system clock changes; use `nanoTime()` for differences.
- **Returning a different `Future` without checking the contract:** can alter cancellation capability, return type, and how exceptions are received.
- **Attaching multiple observers across multiple aspect layers:** easily double-counts the same task.
- **Counting success by checking `result != null`:** a `null` result can still be a success.

Useful AOP measurement must answer precisely **which boundary was measured**: return after submitting work, start/finish of the task body, or receiving the completion signal on the returned handle. Naming metrics and placing advice according to that boundary makes numbers accurately comparable, pinpoints bottlenecks in the right phase, and preserves the asynchronous nature of the program.