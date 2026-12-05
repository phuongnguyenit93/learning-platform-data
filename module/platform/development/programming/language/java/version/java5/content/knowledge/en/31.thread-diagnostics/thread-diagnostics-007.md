# Distinguishing Uncaught Thread Exceptions from Future Failures

## 1. Task exceptions have two different observation paths

When running work via threads or executors, an exception raised inside a task is not necessarily reported back to where the task was submitted. How the work is submitted determines the error observation mechanism:

- With `Thread.start()` or `Executor.execute(Runnable)`, an uncaught exception can escape `run()` and terminate the executing thread. With standard thread pools, this error can reach the worker's `UncaughtExceptionHandler`.
- With `ExecutorService.submit(Runnable)` or `submit(Callable)`, the task is usually wrapped in a `FutureTask`. FutureTask catches the error, stores the failure state, and causes `Future.get()` to throw `ExecutionException` when the caller reads the result.

These two paths differ in where the error is stored and how the coordinator learns of it. Calling submit does not make the exception automatically appear on the submitting thread; if the Future is ignored, the error may go unobserved even though the task failed.

These APIs belong to the Java 5 concurrency foundation and remain standard tools in modern Java. This lesson focuses on how to choose between execute and submit, configure handlers, read Futures properly, and ensure errors do not vanish from the monitoring system.

After this lesson, you will be able to:

- Distinguish an exception escaping Runnable from an exception stored by FutureTask.
- Explain the role of UncaughtExceptionHandler.
- Handle failures from execute and submit through the proper channel.
- Distinguish ExecutionException, CancellationException, InterruptedException, and RejectedExecutionException.
- Understand why Future.get() must be called to observe errors from submitted tasks.
- Customize ThreadFactory and ThreadPoolExecutor to record failures.
- Understand limitations of afterExecute and ScheduledExecutorService.
- Design logging, metrics, and failure policies for task groups.

## 2. Two paths of an exception

~~~text
Đường execute(Runnable)
-----------------------
Coordinator
    |
    | executor.execute(task)
    v
Worker thread -> task.run()
                    |
                    | RuntimeException/Error thoát ra
                    v
              afterExecute(task, cause)
                    |
                    v
              worker thread kết thúc
                    |
                    v
              UncaughtExceptionHandler


Đường submit(Runnable/Callable)
-------------------------------
Coordinator
    |
    | Future = executor.submit(task)
    v
Worker thread -> FutureTask.run()
                    |
                    | task.run()/call() ném Throwable
                    v
              FutureTask lưu exception
                    |
                    v
              worker tiếp tục vòng lặp pool
                    |
                    v
Coordinator gọi Future.get()
                    |
                    v
              ExecutionException(cause)
~~~

The diagram describes the common behavior of `ThreadPoolExecutor`. Other executors may implement their own task-handling mechanisms; check the implementation in use if relying on internal hooks.

Core points:

- `execute()` does not return a Future. If the task fails, the coordinator needs a handler or another error-reporting channel.
- `submit()` returns a Future. The error is stored in the Future and must be read via `get()` for the caller to know.
- A task exception is not automatically thrown synchronously on the thread that called execute or submit.
- Task submission rejection is a different case: `RejectedExecutionException` is usually thrown immediately at the submission call.

## 3. execute: uncaught exceptions escape the task

`Executor.execute(Runnable)` accepts a Runnable and does not return a Future. If the Runnable throws an uncaught RuntimeException or Error, the exception escapes `run()` on the worker thread.

With standard `ThreadPoolExecutor`, an exception escaping the task passes through the `afterExecute(runnable, throwable)` hook and then the worker may terminate abnormally. ThreadPoolExecutor manages worker count and can create a replacement worker when needed to continue serving the queue and pool configuration.

That exception is not thrown back onto the thread that called execute as a synchronous exception. To record it at the thread level, configure `Thread.UncaughtExceptionHandler`.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("processing failed");
    }
});
~~~

The code above has no Future for the caller to call get on. In real environments, do not let errors only appear on default stderr; configure a handler or use an error-reporting mechanism that can be observed and tested.

Runnable does not declare checked exceptions in the signature of run(). If the work needs to throw a checked exception, use Callable via submit or convert the error into an unchecked type under a clear contract.

## 4. submit: exceptions are kept inside the Future

`ExecutorService.submit(Runnable)` and `submit(Callable<T>)` return a Future. In ThreadPoolExecutor, the task is usually wrapped in a FutureTask. When the task throws a Throwable, FutureTask stores the exception and marks the Future as completed abnormally.

~~~java
Future<String> future = executor.submit(new Callable<String>() {
    public String call() throws Exception {
        throw new Exception("database unavailable");
    }
});

try {
    String value = future.get();
    System.out.println(value);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.err.println("task failed: " + cause);
}
~~~

`get()` does not throw the task's original exception directly. It throws `ExecutionException`, and the original cause is obtained via `getCause()`.

Benefits of this approach:

- The error is tied to the specific task/Future.
- The coordinator decides when to read the result.
- Errors from multiple tasks can be collected and aggregated.
- The worker thread does not need to terminate just because a single task failed.
- Can be combined with cancellation and timeout.

The risk is that the caller never calls get and nothing else observes the Future. The task has failed, yet the error sits silently inside the Future, causing logs and metrics not to reflect the true state.

## 5. UncaughtExceptionHandler receives errors at the thread level

`Thread.UncaughtExceptionHandler` is a callback invoked by the JVM when a thread is about to terminate due to an uncaught exception escaping that thread.

The interface has one method:

~~~java
public void uncaughtException(Thread thread, Throwable error)
~~~

The handler receives the abnormally terminating thread and the Throwable that escaped the thread's execution flow.

The handler is not a general callback for every failed task. If the task is wrapped by FutureTask and FutureTask catches the exception to store in the Future, the exception does not escape the worker thread, so the handler is not invoked for that error.

You can attach a handler directly to a Thread:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        throw new IllegalStateException("unexpected failure");
    }
}, "single-worker");

worker.setUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(Thread thread, Throwable error) {
                System.err.println(
                        thread.getName() + " terminated: " + error);
            }
        });

worker.start();
~~~

For applications using executors, workers are created by ThreadFactory. Therefore, configuring a handler in ThreadFactory is the appropriate way to apply the policy to workers created by the pool.

## 6. Configuring handlers via ThreadFactory

`ThreadFactory` is responsible for creating threads for an executor. It can set thread names, configure daemon policy if appropriate, and attach an UncaughtExceptionHandler.

~~~java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class ReportingThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);

    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task, "worker-" + sequence.getAndIncrement());

        thread.setUncaughtExceptionHandler(
                new Thread.UncaughtExceptionHandler() {
                    public void uncaughtException(
                            Thread failedThread, Throwable error) {
                        reportUncaught(failedThread, error);
                    }
                });

        return thread;
    }

    private void reportUncaught(Thread thread, Throwable error) {
        System.err.println(
                "uncaught in " + thread.getName() + ": " + error);
    }
}
~~~

Using the factory for a pool:

~~~java
ExecutorService executor =
        Executors.newFixedThreadPool(4, new ReportingThreadFactory());
~~~

The handler should perform brief and safe recording. Avoid blocking for long, calling back into the failing executor, or throwing another exception from the handler. In production, use bounded logger/telemetry and ensure the handler itself does not become a bottleneck when many workers terminate abnormally at once.

A ThreadFactory handler only observes errors escaping the thread. It does not replace calling Future.get() for tasks submitted via submit.

## 7. Comparing execute and submit

| Criterion | execute(Runnable) | submit(Runnable/Callable) |
| --- | --- | --- |
| Return value | void | Future |
| Task failure | Can escape the worker thread | Kept inside FutureTask/Future |
| Observation channel | UncaughtExceptionHandler, afterExecute, or custom channel | Future.get(), CompletionService, or hook inspecting Future |
| Checked exceptions | Runnable cannot declare checked exceptions | Callable.call() can declare Exception |
| Task cancellation | No Future returned by the call | Future.cancel(...) |
| Timeout on getting result | No API to wait for result | get(timeout, unit) |
| Risk | Errors only land in handler or stderr | Forgetting get hides errors from the coordinator |

Choose execute when the caller does not need a Future and the system already has a clear error-observation policy. Choose submit when needing a result, cancellation, timeout, or propagating errors back to the coordinator.

Do not choose submit and discard the Future if the goal is just background execution without needing a result and without anywhere recording errors. Use execute with a handler, or retain Futures in a dedicated monitoring component.

## 8. Distinguishing task execution errors from task submission errors

There are two points in time when exceptions can occur.

**Errors when submitting a task**

- The executor has already been shut down.
- The bounded queue is full and the rejection policy refuses it.
- The executor no longer accepts tasks under the current policy.

In these cases, `execute()` or `submit()` may throw `RejectedExecutionException` immediately on the submitting thread. The task may not have started running at all.

**Errors while the task executes**

- Runnable throws RuntimeException/Error.
- Callable throws checked or unchecked exception.
- The task is cancelled or interrupted.

Execution errors are handled along the execute/submit paths already described. Do not catch RejectedExecutionException as if it were an ExecutionException from a Future; an exception occurring before a valid Future exists cannot be read via Future.get().

## 9. Reading Future.get and distinguishing states

`Future.get()` has four situations to distinguish:

| Outcome | Meaning | Handling |
| --- | --- | --- |
| Returns result | Task completed normally | Use result |
| ExecutionException | Task ended with an exception | Read cause, classify, and report error |
| CancellationException | Future was cancelled | Handle as cancellation state |
| InterruptedException | Calling thread was interrupted while waiting | Cancel/cleanup per policy, propagate or restore interrupt |

The `get(timeout, unit)` overload can also throw `TimeoutException` if the wait time for the result expires. Timeout does not automatically cancel the task.

~~~java
Future<Result> future = executor.submit(task);

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    consume(result);
} catch (ExecutionException e) {
    reportTaskFailure(e.getCause());
} catch (TimeoutException e) {
    future.cancel(true);
    reportTimeout(e);
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
}
~~~

If catching InterruptedException without propagating it, restore interrupt status via `Thread.currentThread().interrupt()`. The caller being interrupted does not automatically cancel the task; the example above actively calls cancel per policy.

## 10. Why does submit not trigger the uncaught handler?

In common implementations, submit creates a FutureTask and submits that FutureTask to the executor. FutureTask.run() invokes the inner task and catches Throwable to store it in the abnormal completion state.

Because the exception was caught inside FutureTask:

- The worker thread sees no exception escaping the FutureTask Runnable.
- The worker can return to take another task.
- The worker's UncaughtExceptionHandler is not called because of task failure.
- Future.get() is the standard channel for the caller to receive ExecutionException.

This applies to both `submit(Runnable)` and `submit(Callable)`. With Runnable having a default null result, errors are still stored in the Future.

If the application needs to log every task failure even when callers might forget get, a Future-monitoring mechanism or task wrapper is required. Do not assume the ThreadFactory handler covers all task failures in the pool.

## 11. ThreadPoolExecutor.afterExecute and errors in Future

`ThreadPoolExecutor` provides the `afterExecute(Runnable r, Throwable t)` hook that runs after a task finishes. For tasks submitted via execute where an exception escapes run(), parameter t usually holds that error.

For tasks submitted via submit, r is usually a FutureTask. FutureTask already holds the exception, so `t` is usually null. If you only log when t is non-null, the system will miss failures from submit.

A subclass can check completed Futures:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class ReportingExecutor extends ThreadPoolExecutor {
    public ReportingExecutor(
            int coreSize,
            int maxSize,
            long keepAlive,
            TimeUnit unit,
            BlockingQueue<Runnable> queue,
            ThreadFactory factory) {
        super(coreSize, maxSize, keepAlive, unit, queue, factory);
    }

    protected void afterExecute(Runnable task, Throwable error) {
        super.afterExecute(task, error);

        Throwable failure = error;

        if (failure == null && task instanceof Future<?>) {
            Future<?> future = (Future<?>) task;

            if (future.isDone()) {
                try {
                    future.get();
                } catch (CancellationException cancelled) {
                    // Cancellation là trạng thái riêng.
                } catch (ExecutionException failed) {
                    failure = failed.getCause();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            }
        }

        if (failure != null) {
            reportFailure(task, failure);
        }
    }

    private void reportFailure(Runnable task, Throwable failure) {
        System.err.println("task failed: " + failure);
    }
}
~~~

The code uses the imports needed for the constructor. Calling get on an already-done Future does not wait further for the task; it merely retrieves the existing status/result.

CancellationException should be handled separately so intentional cancellation is not miscounted as a failure. Logging logic inside afterExecute should also not throw exceptions; this hook lies directly in the worker's operational path.

## 12. ScheduledExecutorService also retains errors from periodic tasks

With `ScheduledExecutorService`, schedule methods return a ScheduledFuture. If a one-shot task fails, the error is stored in the Future and can be read via get().

With `scheduleAtFixedRate()` or `scheduleWithFixedDelay()`, if one execution throws an exception, subsequent executions of that periodic task are prevented from running. The ScheduledFuture completes abnormally; calling get() throws ExecutionException.

~~~java
ScheduledFuture<?> scheduled = scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                refreshCache();
            }
        },
        0,
        30,
        TimeUnit.SECONDS);
~~~

If the ScheduledFuture is ignored, a periodic task can stop running after an error without the system noticing. Keep the Future and monitor its state/errors, or wrap the task to record errors before deciding whether to rethrow or continue the schedule.

If the task catches the exception, handles it successfully per policy, and does not rethrow, the scheduler does not consider that execution failed; subsequent cycles can still execute. Only catch errors when there is real recovery action—do not catch and stay silent.

## 13. CompletableFuture in modern Java

`CompletableFuture` was added in Java 8 and remains the standard API for asynchronous pipelines. It represents normal or exceptional completion; exceptions are usually propagated through dependent stages.

Some APIs:

- `whenComplete(action)` observes result or error without turning an error into success.
- `exceptionally(function)` produces a replacement value when the previous stage fails.
- `handle(function)` receives both result and error to transform into a new result.
- `join()` waits for the result and usually throws CompletionException when the stage fails.
- `get()` uses the Future contract, throwing ExecutionException for exceptional errors.

~~~java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                new java.util.function.Supplier<String>() {
                    public String get() {
                        throw new IllegalStateException("remote failed");
                    }
                });

try {
    result.join();
} catch (CompletionException e) {
    reportTaskFailure(e.getCause());
}
~~~

CompletableFuture does not make errors automatically appear at the executing thread's UncaughtExceptionHandler. Errors belong to the completion stage; attach an error-handling stage or observe the result at an appropriate point.

When using this API, note that exceptions can be wrapped across multiple stages. Preserve the original cause when logging and avoid creating fallbacks that hide errors if business logic needs to distinguish partial failures.

## 14. Thread handlers do not replace logging and error policy

UncaughtExceptionHandler is the last backstop when a thread terminates due to an uncaught error. It is suitable for recording unexpected thread-level errors, but should not become the place deciding all business logic.

A good handler should:

- Log thread name, ID, task type if possible, and stack trace.
- Attach correlation ID or request ID from safely propagated context.
- Emit metrics for thread-level errors.
- Avoid calling code that could block indefinitely.
- Not throw new exceptions.
- Not attempt to keep using a terminated thread.
- Not assume the handler receives errors already retained by Futures.

For tasks using submit, logging should reside where Futures are read or in a wrapper/hook monitoring Futures. Separate task failure metrics from worker thread termination metrics so dashboards do not miscount the two event types.

## 15. Collecting errors from multiple tasks

A group of tasks can use Futures to collect errors under different policies:

- **Fail-fast:** the first failed task renders the group result invalid; the coordinator cancels remaining tasks.
- **Fail-after-all:** wait for all tasks to finish, then aggregate all results and errors.
- **Partial success:** return successful results alongside the corresponding error list.
- **Quorum/first-success:** only need a subset of results or one satisfactory result; cancel the rest once the condition is met.

CompletionService helps retrieve Futures in completion order, so fast failures do not wait behind Futures submitted earlier. However, the coordinator still needs to retain the Future list if it wants to cancel siblings.

~~~java
CompletionService<Result> completion =
        new ExecutorCompletionService<Result>(executor);

List<Future<Result>> futures = new ArrayList<Future<Result>>();

for (Callable<Result> task : tasks) {
    futures.add(completion.submit(task));
}

try {
    for (int i = 0; i < tasks.size(); i++) {
        Future<Result> finished = completion.take();

        try {
            consume(finished.get());
        } catch (ExecutionException e) {
            cancelAll(futures);
            throw new IllegalStateException("group failed", e.getCause());
        }
    }
} catch (InterruptedException e) {
    cancelAll(futures);
    Thread.currentThread().interrupt();
}
~~~

This pattern illustrates fail-fast. In real code, define the return result type, how original errors are preserved, and executor cleanup according to ownership. Do not ignore ExecutionException and continue as if the group succeeded if the combined result depends on all tasks.

## 16. RejectedExecutionException is not a task exception

When the executor is already shut down or cannot accept more tasks per the rejection policy, calling execute/submit can throw `RejectedExecutionException` immediately on the submitting thread.

Differences:

| Exception | Occurs when | Observation source |
| --- | --- | --- |
| RejectedExecutionException | Task submission is rejected | Catch directly around execute/submit |
| ExecutionException | Submitted task finished with an error and caller calls get | Future.get |
| CancellationException | Future was cancelled | Future.get or status check |
| InterruptedException | Caller thread interrupted while waiting | interruptible await/get/acquire |
| TimeoutException | Wait duration of a timed API expired | get(timeout), invokeAny(timeout) |

Do not include RejectedExecutionException in the list of tasks that ran and failed if the task was never accepted. This is an overload or executor lifecycle signal; metrics should distinguish rejections from task failures.

If using a custom rejection policy, document clearly whether the task is rejected, run on the caller thread, or discarded. Some policies can make execution behavior differ from expectations if callers assume tasks always run in the worker pool.

## 17. Common mistakes when observing exceptions

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Thinking exceptions in execute are thrown back to caller | Caller does not receive task exceptions synchronously | Configure UncaughtExceptionHandler/afterExecute or use submit |
| Thinking submit automatically calls UncaughtExceptionHandler | Errors are retained by FutureTask | Read Future.get or monitor Futures |
| Ignoring the Future returned by submit | Task failures may go unobserved | Store Future and read result |
| Checking only Throwable in afterExecute | Missing errors inside FutureTask | Check if Future is done and call get |
| Catching ExecutionException but discarding cause | Losing original root cause | Log/report getCause |
| Treating InterruptedException as a task failure | Confusing interrupted caller with executing task | Distinguish waiting thread and task |
| Treating TimeoutException as task stopped | Task may continue running | Cancel per policy and await cleanup |
| Treating RejectedExecutionException as task exception | Inaccurate failed-task count metrics | Record rejections separately |
| Catching periodic exceptions silently | Business errors hidden and schedule may continue wrongly | Recover only when taking concrete action |
| Using handler as business-logic handler | Handler blocks or loses information | Handler only records thread-level errors |
| Not monitoring ScheduledFuture | Periodic task may stop after a single error | Inspect Future and report failures |
| Logging the same error across layers without correlation | Dashboards double-count and tracing is hard | Standardize event IDs and log ownership |

## 18. Scenario exercise

A service has two types of work:

- Task A is submitted via execute to refresh a background cache, needing no return value.
- Task B is submitted via submit to call a partner service and return a response.
- Both run in the same ThreadPoolExecutor with a ThreadFactory attaching an UncaughtExceptionHandler.

**Questions:**

1. If Task A throws an uncaught IllegalStateException, which points does the error pass through?
2. If Task B throws IllegalStateException, where does the coordinator receive the error?
3. Does UncaughtExceptionHandler receive Task B's error? Why?
4. If the coordinator does not call Future.get() for Task B, does the error automatically appear on the handler?
5. If submit is rejected because the executor is already shut down, which exception occurs and on which thread?
6. If Task A fails, does ThreadPoolExecutor necessarily shut down the entire pool?
7. Which throwable parameter does afterExecute receive when Task B fails via FutureTask?
8. If the ScheduledFuture of a periodic task completes abnormally, do subsequent runs continue?
9. If the coordinator is interrupted during Future.get(), is Task B automatically cancelled?
10. Which metrics should be separated to distinguish task failures, worker terminations, and task rejections?

### Guided answers

1. The exception escapes Runnable, passes through ThreadPoolExecutor's afterExecute, and may reach the worker's UncaughtExceptionHandler when the worker terminates abnormally.
2. Future.get() throws ExecutionException; the original cause is in getCause().
3. No. FutureTask catches and stores the exception, so it does not escape the worker thread.
4. No. The exception stays inside the Future until code observes it.
5. RejectedExecutionException is thrown immediately on the thread calling submit.
6. No. The executing worker may terminate abnormally; the pool can create a replacement worker to maintain operation per configuration.
7. Usually null because FutureTask kept the exception inside.
8. No. With scheduleAtFixedRate/scheduleWithFixedDelay, an exception on one execution prevents subsequent executions of that task.
9. No. The caller was interrupted; if wanting to cancel the task, the caller must call Future.cancel per policy.
10. Task failures, uncaught worker terminations, and rejected submissions need separate metrics.

## 19. Error-reporting channel design checklist

Before deploying an executor to production, verify:

1. **Submission API:** use execute or submit and why?
2. **Error owner:** who is responsible for reading Futures or receiving uncaught exceptions?
3. **Handler:** does ThreadFactory configure an appropriate UncaughtExceptionHandler?
4. **Future observation:** are all important Futures retrieved with get or monitored?
5. **Cause:** do logs preserve the original exception and stack trace?
6. **Cancellation:** is cancellation distinguished from failure?
7. **Interruption:** does an interrupted caller propagate or restore status?
8. **Timeout:** does get timeout have a clear cancel/cleanup policy?
9. **Rejection:** does RejectedExecutionException have a dedicated metric?
10. **afterExecute:** if using the hook, does it inspect FutureTask failures?
11. **Scheduled task:** do periodic tasks monitor ScheduledFuture?
12. **Aggregation:** fail-fast, fail-after-all, partial success, or quorum?
13. **Logging:** do errors have correlation IDs and avoid duplicate logging?
14. **Handler safety:** does the handler avoid blocking and avoid throwing new exceptions?
15. **Tests:** have execute failure, submit failure, rejection, cancellation, timeout, and scheduled failure been tested?

With execute, uncaught exceptions can escape the worker thread and reach UncaughtExceptionHandler; with submit, FutureTask retains the exception in the Future and the caller must read via get to receive ExecutionException. Thread handlers do not replace Future observation, and afterExecute must inspect the Future if recording failures from submitted tasks. Distinguish task failures, worker terminations, cancellations, and rejections, and tie each type to a logging/metrics channel with clear ownership. This remains the proper way to diagnose and operate executors in modern Java.
