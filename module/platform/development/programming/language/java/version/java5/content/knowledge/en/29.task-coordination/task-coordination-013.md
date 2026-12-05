# Designing Cancellation and Failure Paths for Task Groups

## 1. A task group needs an explicit termination contract

A concurrent task group typically has multiple workers running independently while serving a single business request. When everything succeeds, the coordinator collects results and moves to the next step. When a task fails, times out, or the caller is interrupted, the system must decide which tasks continue, which are cancelled, which resources must be released, and how partial results are handled.

If you merely submit tasks and wait on Futures, the happy path may work, yet the system can easily hang when a worker gets stuck or a task fails. A sound design must define **the success path, failure path, timeout path, and shutdown path**.

In modern Java, foundational APIs such as `ExecutorService`, `Future`, `CompletionService`, `Callable`, and `Thread.interrupt()` remain widely used. They date back to Java 5 and provide sufficient mechanisms to build controlled task lifecycles. This lesson focuses on those APIs without relying on forceful thread-stopping mechanisms.

After this lesson, you can:

- Define states and lifecycle ownership of a task group.
- Distinguish orderly shutdown from emergency stop requests.
- Design tasks that respond to interruption and clean up themselves.
- Propagate errors from workers back to the coordinator via Future.
- Cancel remaining tasks when one task fails or the deadline expires.
- Use CompletionService to handle results in completion order.
- Choose `invokeAll`, `invokeAny`, or `submit` according to contract.
- Set a shared deadline, await executor termination, and record non-stopping tasks.
- Avoid deadlocks, lost errors, resource leaks, and duplicate side effects on retries.

## 2. Lifecycle model of a task group

A task group can be described by states:

~~~text
CREATED
   |
   v
RUNNING  <------ task được submit và thực thi
   |
   +---- tất cả thành công ----------> COMPLETED
   |
   +---- task lỗi -------------------> FAILING
   |
   +---- hết deadline --------------> TIMED_OUT
   |
   +---- caller bị interrupt -------> INTERRUPTED
                                        |
                                        v
                                  CANCELLING
                                        |
                                        v
                                  TERMINATING
                                        |
                         +--------------+--------------+
                         v                             v
                     TERMINATED                 NOT_TERMINATED
~~~

Meanings:

- **CREATED:** the group is created, but tasks have not been submitted yet.
- **RUNNING:** the executor accepted tasks and the group is processing.
- **COMPLETED:** all required tasks completed successfully.
- **FAILING:** at least one task failed and the coordinator is applying the failure policy.
- **TIMED_OUT:** the shared deadline expired before the group finished.
- **INTERRUPTED:** the coordinator thread received a cancellation request via interruption.
- **CANCELLING:** the coordinator issues cancel requests on Futures and/or `shutdownNow` on the executor.
- **TERMINATING:** the executor is finishing workers and cleaning up.
- **TERMINATED:** the executor has terminated.
- **NOT_TERMINATED:** the cleanup wait expired while workers were still running.

Do not treat a Future in the cancelled state as proof that the task has stopped completely. Cancellation is a control request; the task can still be running if it ignores interruption or is inside an uninterruptible operation.

## 3. Who owns the executor and who is responsible for stopping it?

Executor ownership must be explicit:

- The component that creates an executor is normally responsible for shutting it down.
- A component that only receives an `ExecutorService` from outside must not arbitrarily shut down a shared executor.
- If a service creates a dedicated executor for a request group, that service must clean it up even when the request fails.
- If an executor is an application-wide shared resource, its lifecycle is usually managed by the application or container.

For example, a method receiving an `ExecutorService` from its caller:

~~~java
public Result calculate(ExecutorService executor) throws Exception {
    Future<Result> future = executor.submit(new Callable<Result>() {
        public Result call() {
            return performCalculation();
        }
    });

    return future.get();
}
~~~

This method does not own the executor, so it must not call `shutdown` after retrieving the result. Doing so could break unrelated tasks sharing the pool.

Conversely, if a method creates a local executor, it must have a cleanup path in `finally`. API documentation should state clearly who creates it, who closes it, whether the executor is shared, and whether tasks may continue running after the method returns.

## 4. shutdown: stop accepting new work and finish accepted work

`ExecutorService.shutdown()` starts an orderly shutdown:

- Stops accepting new tasks.
- Previously submitted tasks are still allowed to run.
- The method returns immediately without waiting for all tasks to finish.
- You can call `awaitTermination(timeout, unit)` to wait for the executor to terminate.

Basic pattern:

~~~java
executor.shutdown();

if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

`shutdown` does not mean running tasks are interrupted. If a task hangs, `awaitTermination` can time out. The coordinator must decide whether to escalate to `shutdownNow`, report timeout, or continue waiting.

An orderly shutdown path suits normal application shutdown, accepted batches that must finish, or services that must stop taking new requests while draining accepted backlog.

## 5. shutdownNow: best-effort emergency stop request

`ExecutorService.shutdownNow()` attempts to stop running tasks by interrupting worker threads and returns the list of tasks that had not started executing. This is a best-effort request, not a command that forcefully kills threads.

Key points to remember:

- Running tasks stop only if code responds to interruption or its blocking operation is interrupted.
- Queued tasks that have not run are returned in the list.
- There is no guarantee all running tasks have exited when `shutdownNow` returns.
- Side effects already performed do not roll back automatically.
- Resources owned by a task must still be cleaned up by that task.

Do not rely on `shutdownNow` to guarantee a network request, CPU loop, or native code section stops immediately. Tasks must implement a cooperative cancellation protocol, and I/O operations need timeouts or appropriate resource-closing mechanisms.

## 6. awaitTermination only waits for executor termination

`awaitTermination(timeout, unit)` waits for the executor to reach the terminated state after shutdown was initiated. The method returns `true` if the executor terminated within the deadline, `false` if time expired while the executor had not yet terminated. It can throw `InterruptedException` if the waiting thread is interrupted.

Complete shutdown pattern:

~~~java
private static void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

This pattern favors normal completion within 10 seconds, then requests an emergency stop and waits an additional 5 seconds. If still not terminated, the application should record the condition and decide operational handling.

Do not call `awaitTermination` before `shutdown` expecting the executor to close on its own. Do not use an infinite timeout in a server cleanup path if that could hang shutdown forever.

## 7. Interruption is a cooperative cancellation protocol

`Thread.interrupt()` sets the thread's interrupt status. It does not kill the thread and does not roll back work automatically.

A task should check interruption at safe checkpoints:

~~~java
public void run() {
    while (!Thread.currentThread().isInterrupted()) {
        processNextItem();
    }
}
~~~

For blocking operations that can throw `InterruptedException`, the task should clean up and exit, or propagate the exception to an appropriate caller.

When a method catches `InterruptedException`, the interrupt status has usually been cleared. If not propagating the exception further, restore the status:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    cleanup();
    Thread.currentThread().interrupt();
    return;
}
~~~

Do not catch `InterruptedException`, ignore it, and continue looping normally. Doing so prevents the coordinator from reliably asking tasks to stop.

If a method can declare `throws InterruptedException`, it is usually best to propagate the exception upward so the layer owning the lifecycle can decide whether to stop, retry, or report failure.

## 8. Designing tasks with checkpoints and cleanup

Tasks need cancellation checkpoints appropriate to processing time and cleanup cost.

~~~java
public final class ImportTask implements Runnable {
    public void run() {
        Resource resource = null;

        try {
            resource = openResource();

            while (hasMoreData()) {
                if (Thread.currentThread().isInterrupted()) {
                    return;
                }

                importNextChunk(resource);
            }
        } finally {
            closeQuietly(resource);
        }
    }

    private Resource openResource() {
        return new Resource();
    }

    private boolean hasMoreData() {
        return false;
    }

    private void importNextChunk(Resource resource) {
        // Xử lý một chunk có giới hạn.
    }

    private void closeQuietly(Resource resource) {
        if (resource != null) {
            resource.close();
        }
    }

    private interface Resource {
        void close();
    }
}
~~~

The example illustrates cleanup structure; in real applications, `close` must record errors appropriately and never silently mask the primary error. If cleanup itself can throw exceptions, design handling to preserve both the processing error and cleanup error per application conventions.

For long CPU loops, check interruption periodically. For I/O, set operation timeouts or close the resource from a safely designed control path. Do not check interruption on every tiny operation if overhead is unnecessary; pick checkpoints based on desired stop latency.

## 9. Future.cancel: requesting cancellation of a task

`Future.cancel(mayInterruptIfRunning)` attempts to cancel task execution:

- If the task has not started, successful cancellation can prevent it from running.
- If the task is running and `mayInterruptIfRunning` is `true`, the executing thread is requested to be interrupted.
- If `mayInterruptIfRunning` is `false`, the running thread is not requested to be interrupted.
- Cancellation does not undo side effects already performed.
- Future provides no guarantee that cleanup has completed the moment `cancel` returns.

`isCancelled()` indicates whether the Future was cancelled; `isDone()` indicates whether the task completed according to Future state, including normal completion, exception, or cancellation. Neither status replaces observing executor termination.

Pattern for cancelling remaining tasks:

~~~java
for (Future<?> future : futures) {
    future.cancel(true);
}
~~~

Call `cancel(true)` only when business policy permits asking remaining tasks to stop. If a task already committed data or sent an external request, cancellation does not automatically reverse that action.

## 10. submit and execute differ in error propagation

The two ways of submitting work have different error observation behavior:

| Submission method | Return value | Exception observation |
| --- | --- | --- |
| `execute(Runnable)` | Does not return a Future | Exceptions are not held in a Future; handled by the worker/thread pool uncaught exception mechanism |
| `submit(Runnable)` | Future<?> | Task failures are stored in the Future and observed via `get()` |
| `submit(Callable<T>)` | Future<T> | Results or errors are observed via `get()` |

If the coordinator needs to know when a task fails, use `submit` and keep the Future. If using `execute`, design an ErrorHandler/UncaughtExceptionHandler or a dedicated error channel; do not assume exceptions propagate back to the thread calling `execute`.

When calling `Future.get()`:

- On success, returns the result.
- If the task threw an exception, `get` throws `ExecutionException` with the original cause inside `cause`.
- If the Future was cancelled, `get` throws `CancellationException`.
- If the waiting thread was interrupted, `get` throws `InterruptedException`.
- `get(timeout, unit)` can throw `TimeoutException`; timeout does not cancel the task.

## 11. Propagating errors from tasks to the coordinator

A task should let errors be observed via Future instead of merely logging and returning a dummy value. The coordinator must distinguish business errors, infrastructure errors, cancellation, and timeout to decide whether the group can continue.

~~~java
Future<String> future = executor.submit(new Callable<String>() {
    public String call() throws Exception {
        return loadRequiredData();
    }
});

try {
    String result = future.get();
    consume(result);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    reportTaskFailure(cause);
    throw new IllegalStateException("Required task failed", cause);
}
~~~

If one task's failure invalidates the group result, the coordinator should cancel remaining tasks per policy. If tasks are independent and partial results are acceptable, the coordinator can collect all errors and results into a combined report.

Do not convert every exception into null or an empty string. Doing so prevents callers from distinguishing "no data" from "task failed".

## 12. CompletionService: handling tasks in completion order

`ExecutorCompletionService` pairs an Executor with a queue of completed Futures. The coordinator calls `take()` to get the next completed Future, or `poll(timeout, unit)` for a bounded wait.

This fits when tasks have varying durations and the coordinator wants to detect failures early instead of waiting on Futures in submission order.

~~~java
CompletionService<Result> completion =
        new ExecutorCompletionService<Result>(executor);

List<Future<Result>> futures = new ArrayList<Future<Result>>();

for (Callable<Result> task : tasks) {
    futures.add(completion.submit(task));
}

for (int i = 0; i < tasks.size(); i++) {
    Future<Result> completed = completion.take();

    try {
        Result result = completed.get();
        consume(result);
    } catch (ExecutionException e) {
        cancelAll(futures);
        throw new IllegalStateException("Task group failed", e.getCause());
    }
}
~~~

In this pattern, CompletionService lets the coordinator receive whichever task completes first. If a task fails, the coordinator can cancel remaining Futures immediately. For an overall timeout, use `poll` with remaining time instead of unbounded `take`.

CompletionService does not automatically cancel sibling tasks on error. The coordinator must still retain the Future list and execute cancellation.

## 13. Shared deadline for the entire task group

If each task has a 10-second timeout and the coordinator waits sequentially on each Future, total time can be many times longer than 10 seconds. For a task group request, a single shared deadline is usually needed.

Use `System.nanoTime()` to measure elapsed time because it is a monotonic clock; do not use `currentTimeMillis` for relative deadlines since the system clock can be adjusted.

Rules:

1. Compute the deadline once when the group starts.
2. Before each wait, compute `remaining = deadline - System.nanoTime()`.
3. If `remaining <= 0`, the group has expired.
4. Pass `remaining` to the next `poll`/`get`/`await`.
5. On timeout, cancel remaining tasks and begin cleanup.

Do not reset a full timeout after each task finishes; doing so can extend total duration beyond the request's SLO.

## 14. Task group example: fail-fast, shared deadline, and cleanup

The following example uses CompletionService to process results in completion order. When the first task fails, the coordinator cancels the remaining tasks. When the deadline expires, it also cancels the group. Results are returned in completion order, not submission order.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class TaskGroupRunner {
    public static List<String> run(
            List<Callable<String>> tasks,
            int parallelism,
            long timeout,
            TimeUnit unit)
            throws InterruptedException, ExecutionException, TimeoutException {

        if (tasks == null || unit == null) {
            throw new NullPointerException();
        }
        if (parallelism <= 0 || timeout <= 0) {
            throw new IllegalArgumentException();
        }
        if (tasks.isEmpty()) {
            return new ArrayList<String>();
        }

        ExecutorService executor =
                Executors.newFixedThreadPool(parallelism);
        CompletionService<String> completion =
                new ExecutorCompletionService<String>(executor);
        List<Future<String>> futures = new ArrayList<Future<String>>();
        List<String> results = new ArrayList<String>(tasks.size());

        long deadline = System.nanoTime() + unit.toNanos(timeout);
        boolean success = false;

        try {
            for (Callable<String> task : tasks) {
                futures.add(completion.submit(task));
            }

            for (int i = 0; i < tasks.size(); i++) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    throw new TimeoutException("Task group timed out");
                }

                Future<String> finished =
                        completion.poll(remaining, TimeUnit.NANOSECONDS);

                if (finished == null) {
                    throw new TimeoutException("Task group timed out");
                }

                results.add(finished.get());
            }

            success = true;
            return results;
        } catch (CancellationException e) {
            throw e;
        } finally {
            if (!success) {
                for (Future<String> future : futures) {
                    future.cancel(true);
                }
                executor.shutdownNow();
            } else {
                executor.shutdown();
            }

            awaitTermination(executor);
        }
    }

    private static void awaitTermination(ExecutorService executor) {
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("worker threads did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Points to read carefully:

- The deadline starts before submitting tasks, so submission time is included in the group budget.
- CompletionService returns Futures in completion order.
- `get()` on a completed Future returns the result or throws ExecutionException/CancellationException.
- If `poll` expires or a task fails, `success` stays false; `finally` cancels submitted Futures and calls `shutdownNow` on the executor.
- If all tasks complete, the executor is shut down orderly.
- `awaitTermination` waits boundedly for cleanup; if workers do not stop, the example logs a warning.
- If the coordinator thread is interrupted during `poll`, `InterruptedException` propagates out after `finally` requests group cancellation.
- The cleanup helper restores the interrupt status if waiting for termination itself is interrupted.

The shared deadline in the example bounds task submission and result collection time. Cleanup has its own budget of up to two 5-second waits, because the system still needs an opportunity for workers to release resources after cancellation. Therefore, total method return time can exceed the business deadline by the cleanup duration. If an outer deadline includes cleanup as well, compute remaining time from the same deadline when calling `awaitTermination` and record cases where the budget expires while workers still have not stopped.

The example uses a fixed pool with caller-chosen parallelism. In real applications, do not create an overly large pool matching the task count; bound concurrency according to resources and SLOs. If results are needed in submission order, associate an index with each Future and place results into their exact positions rather than using completion order.

## 15. invokeAll and invokeAny: when group contracts are simpler

ExecutorService provides two useful group methods:

- `invokeAll(tasks)` submits all tasks and waits for all to finish; returns a list of Futures matching the input collection order.
- `invokeAll(tasks, timeout, unit)` waits within a deadline; unfinished tasks are cancelled when the method returns due to timeout.
- `invokeAny(tasks)` returns the result of one task that finishes successfully; remaining tasks are cancelled once a successful result is obtained.
- `invokeAny(tasks, timeout, unit)` takes a timeout and can throw `TimeoutException` if no successful result arrives within the deadline.

Use `invokeAll` when you need results/failures for the entire group. Use `invokeAny` when you only need one successful result from equivalent alternatives, such as querying multiple replicas and using the first successful response.

If all tasks in `invokeAny` fail, the method throws `ExecutionException`. These methods do not replace executor cleanup policies; if the caller owns the executor, the caller must still shut it down in `finally`.

## 16. Distinguishing timeout, cancellation, and failure

These three situations have distinct meanings:

| Situation | Meaning | Typical action needed |
| --- | --- | --- |
| Failure | Task terminated with an exception | Read cause, classify error, decide retry or fail group |
| Timeout | No result arrived within deadline | Cancel remaining tasks, record expiration, clean up |
| Cancellation | Task was requested not to continue | Task responds to interrupt and releases resources |

Timeout is a coordinator policy; `Future.get(timeout)` does not auto-cancel. Cancellation is a request; it does not guarantee the task has stopped. Failure is an execution outcome; inspect the exception to find the root cause.

Do not convert `TimeoutException` into fake success. Do not treat `CancellationException` as an infrastructure failure like `ExecutionException`. Logs and metrics should separate the three states so operations can tell whether the system is slow, tasks are failing, or the coordinator actively cancelled.

## 17. Tasks blocked in I/O need a separate exit path

Interruption works well with many Java wait operations such as `sleep`, `wait`, `join`, `BlockingQueue.take`, and interruptible concurrency operations. However, not all I/O or native calls respond to interruption identically.

For I/O:

- Set connect/read/request timeouts on the client or socket.
- If a task owns a resource, close the resource in `finally` on exit.
- If closing from another thread is needed, design ownership and thread-safety for the close operation.
- Do not hold permits, locks, or transactions longer than necessary while waiting on I/O.
- Do not rely on `shutdownNow` to interrupt a library lacking a cancellation contract.

A task holding a Semaphore permit that gets stuck in a remote call can exhaust permits. Client-level timeouts and cleanup in `finally` ensure the permit is returned when the call ends or fails.

## 18. Retries must consider side effects and idempotency

Cancelling a Future does not undo work already performed. A task may have sent a request to an external system without yet receiving a response when the coordinator times out. A retry might send the same request a second time.

Before retrying, determine:

- Has the task already caused side effects?
- Does the target system support idempotency keys or deduplication?
- Can result status be queried before resending?
- Retry the entire group or only the failed task?
- Are there attempt limits, exponential backoff, and an overall deadline?
- Should partial results be saved to avoid redoing work?

If a group includes multiple steps with side effects, cancelling sibling tasks stops only remaining stoppable work. It does not create a transactional rollback for committed steps. To achieve all-or-nothing, you need transactions in the target system or a dedicated compensation workflow.

## 19. Collecting multiple errors and deciding fail-fast vs. fail-after-all

Not every task group should stop immediately when one task fails.

- **Fail-fast:** a single failure renders the overall result useless; cancel sibling tasks as early as possible.
- **Fail-after-all:** tasks are independent; wait for all to finish to report all errors.
- **Partial success:** partial results are valuable; return successes, failures, and incomplete statuses together.
- **Quorum/first-success:** only a specific count or one valid result is needed; cancel the rest once met.

With fail-after-all, iterate through all Futures and store each `ExecutionException` into an error list. With fail-fast, use CompletionService to catch errors early and cancel siblings. With partial success, the return type should represent each item's status explicitly rather than returning only `List<T>` and ignoring errors.

Do not apply one default policy to all task groups. Policies must stem from business requirements and whether side effects can be undone.

## 20. Avoiding deadlocks when task groups have dependencies

A task group can deadlock itself if workers in a pool wait for child tasks submitted to the same pool when no free workers remain.

Example: a 2-thread pool. Two parent tasks occupy both threads; each parent submits a child task and calls `Future.get()`. The child tasks sit in the queue with no thread available to run. Parents cannot finish because they wait for children; children cannot start because the pool is out of workers.

Solutions:

- Avoid blocking waits on child tasks submitted to the same bounded pool.
- Separate executors for dependent work tiers if needed.
- Use non-blocking composition that does not tie up workers while waiting if the architecture/runtime supports it.
- Bound fan-out depth and size required worker counts.
- Set deadlines to detect hangs, remembering timeouts do not fix deadlocks on their own.

Barriers carry a similar risk: if N concurrent parties are required while the executor can run at most N-1 workers, running workers can wait for the last party that never gets a thread.

## 21. Application shutdown vs. per-task-group shutdown

A service usually has many task groups sharing one executor. Do not shut down the executor after every request. Instead:

- The request coordinator may cancel Futures belonging to its own group.
- The executor owner manages shutting down the whole pool when the service/application stops.
- Each task cleans up its own resources.
- Application shutdown stops accepting new requests before draining running work.
- Set an overall deadline for graceful shutdown and a short interval for forced shutdown.

If each request creates its own executor, the request must terminate that executor before returning or explicitly transfer ownership. If a request returns while tasks are still running, another component must own the tasks and monitor their lifecycle; never abandon a local executor.

## 22. Testing failure paths and cancellation paths

Tests verifying only the happy path are insufficient to prove a task group has a sound lifecycle. Test at least:

1. All tasks complete normally.
2. One task throws an exception immediately.
3. One task fails after another task has produced side effects.
4. One task does not respond to interruption.
5. The coordinator is interrupted while waiting on Futures.
6. The deadline expires before tasks finish.
7. A Future is cancelled before `get`.
8. Tasks blocked on a queue or semaphore receive interruption.
9. The executor has fewer workers than concurrent tasks/parties required.
10. Task cleanup throws an exception.
11. Some tasks succeed and some fail.
12. The executor does not terminate within the cleanup deadline.

Use latches/test hooks to control when tasks start and finish, avoiding concurrency tests that rely on arbitrary sleeps. Give each test an outer timeout so the test suite never hangs forever. After tests, verify the executor terminated or explicitly report surviving workers.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling shutdown without await | Unknown whether tasks finished | Wait for termination with a deadline |
| Assuming shutdownNow kills threads | Tasks ignoring interrupts keep running | Design cooperative cancellation |
| Cancelling a Future and assuming cleanup finished | Resources may still be held | Wait for tasks/executor to finish and track cleanup |
| Swallowing InterruptedException | Tasks do not stop on request | Propagate or restore interrupt |
| Using execute when error observation via Future is needed | Coordinator has no Future to get cause | Use submit or an explicit error channel |
| Waiting on Futures in submission order | Early-failing tasks are detected late | Use CompletionService when completion order matters |
| Timing out each Future independently | Total group duration exceeds deadline | Use a shared deadline based on nanoTime |
| Timing out get without cancelling | Task keeps running after caller gives up | Cancel per policy and clean up |
| Forgetting to cancel siblings under fail-fast | Wasted work keeps running | Retain the Future list and cancel remaining tasks |
| Retrying without considering side effects | Creates duplicate data/transactions | Idempotency keys and state checks |
| Shutting down a shared executor inside a request | Breaks tasks from other requests | Only the executor owner should shut it down |
| Not awaiting termination during application shutdown | Workers keep running after service stops | Bounded graceful period then bounded forced shutdown |

## 24. Case study exercise

A request aggregates data from four services. Each service is called via a Callable on a fixed thread pool. The request has a total deadline of 2 seconds. If one service fails, the aggregated result is no longer valid and remaining calls should stop early. When the client disconnects, the coordinator must also cancel the task group.

**Questions:**

1. Should you use `execute` or `submit` to observe per-task failures?
2. Should you wait on Futures in submission order or use `CompletionService` to detect errors early?
3. Should the 2-second deadline be computed once or granted anew for each task?
4. When CompletionService returns a Future with an `ExecutionException`, what should the coordinator do with the remaining Futures?
5. If client disconnection interrupts the coordinator, how should `InterruptedException` be handled?
6. When `Future.cancel(true)` returns, can you claim the HTTP call has stopped?
7. Who should shut down the executor if the pool is shared across multiple requests?
8. If a task already sent a write request before being cancelled, what problem can a retry cause?
9. Why are separate HTTP client timeouts needed even when the coordinator has a deadline?
10. When shutting down the application, should you call `shutdown` or `shutdownNow` immediately?

### Guided answers

1. Use `submit` to keep Futures and observe `ExecutionException`.
2. Use `CompletionService` to receive completed tasks as they finish, thereby detecting errors early.
3. Compute one shared deadline via `System.nanoTime` and pass remaining time to each `poll`.
4. Cancel sibling Futures under the fail-fast policy, then clean up the group.
5. Cancel the request's tasks, clean up, and propagate `InterruptedException` or restore the interrupt status at layers that cannot propagate it.
6. No. `cancel(true)` only requests an interrupt; the client and task must respond to cancellation.
7. The shared executor owner at the service/application level.
8. It may cause duplicate side effects; idempotency keys or status checks are required.
9. Because some I/O does not respond to interruption; client timeouts help release operations and permits.
10. Typically start with `shutdown` and wait within a deadline; escalate to `shutdownNow` after the deadline if tasks remain.

## 25. Cancellation and failure path design checklist

Before deploying a task group to production, confirm:

1. **Ownership:** who creates and who shuts down the executor?
2. **Success condition:** what condition marks the group successful?
3. **Failure policy:** fail-fast, fail-after-all, partial success, or quorum?
4. **Error channel:** are exceptions retrieved via Future or a dedicated error channel?
5. **Deadline:** is there one overall deadline using a monotonic clock?
6. **Cancellation:** on error/timeout/interruption, which Futures are cancelled?
7. **Cooperation:** where do tasks check interruption?
8. **Blocking I/O:** are there connect/read/request timeouts and resource-closing paths?
9. **Cleanup:** are resources, permits, locks, and transactions released in `finally`?
10. **Termination:** does the executor have bounded graceful and forced shutdown durations?
11. **Unterminated tasks:** how does the system record when workers fail to stop?
12. **Side effects:** are retries idempotent and can state be verified?
13. **Executor sizing:** does the pool have enough workers for dependencies/barriers?
14. **Observability:** are task duration, queue wait, cancellation, timeout, failure, and termination measured?
15. **Tests:** have failures, timeouts, interrupts, cancellation, cleanup, and shutdown been tested?

A reliable task group must clearly define who owns the executor, success criteria, how failures propagate to the coordinator, and cleanup time bounds. `shutdown` lets accepted work finish; `shutdownNow` and `Future.cancel(true)` only send best-effort stop requests. Tasks must cooperate with interruption, release resources, and control side effects. Use Future or CompletionService to observe errors, a shared deadline to bound total duration, and bounded termination waits to confirm whether workers actually finished. These principles apply directly to modern concurrent Java systems.
