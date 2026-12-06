# Extension Hooks: beforeExecute, afterExecute, and terminated

## 1. Context and goals

`ThreadPoolExecutor` is the foundational executor in package `java.util.concurrent`. In addition to managing workers, the queue, and task lifecycle, this class provides three protected methods for subclasses to add behavior at milestones in the pool's lifecycle:

- `beforeExecute(Thread, Runnable)` runs on the worker right before the worker executes a task.
- `afterExecute(Runnable, Throwable)` runs on the worker after the task's `run()` method finishes.
- `terminated()` runs when the executor has transitioned to the terminated state.

These hooks remain useful in modern Java when logging, timing execution, collecting metrics, checking task failures, or releasing resources tied to the executor are needed. They are extension points at the **executor** level, not per-task business callbacks.

After this lesson, you can:

- Identify when and by which thread each hook is invoked.
- Subclass `ThreadPoolExecutor` to measure duration, task counts, and failures.
- Understand why `afterExecute` can receive `null` even though a task submitted via `submit()` failed.
- Distinguish exceptions thrown directly by a task from exceptions stored in `Future`.
- Avoid killing workers due to hooks throwing errors or slowing down the entire pool.
- Distinguish lifecycle hooks from `ThreadFactory` and `RejectedExecutionHandler`.

## 2. The three hooks and invocation order

For a task taken by a worker for execution, the typical sequence is:

~~~text
Worker lấy Runnable từ hàng đợi
             |
             v
beforeExecute(workerThread, task)
             |
             v
task.run()
             |
             v
afterExecute(task, throwable)
             |
             v
Worker lấy tác vụ tiếp theo
~~~

When the executor completes shutdown and no active workers remain, the `terminated()` hook is called once:

~~~text
shutdown() / shutdownNow()
             |
             v
Ngừng nhận tác vụ mới
             |
             v
Tác vụ đang chạy và tác vụ chờ được xử lý
             |
             v
Không còn worker, executor chuyển sang TERMINATED
             |
             v
terminated()
~~~

The two diagrams describe the conceptual lifecycle. `beforeExecute` and `afterExecute` are called for each task that a worker actually runs; `terminated` belongs to the lifecycle of the entire executor, not a single task.

| Hook | Signature | Calling thread | Common purpose |
| --- | --- | --- | --- |
| `beforeExecute` | `protected void beforeExecute(Thread t, Runnable r)` | Worker about to run the task. | Record start time, set context, or prepare per-worker data. |
| `afterExecute` | `protected void afterExecute(Runnable r, Throwable t)` | Worker that just finished running `Runnable`. | Measure duration, log errors, clean up per-task context. |
| `terminated` | `protected void terminated()` | Thread transitioning the executor to the terminated state. | Record final metrics, close resources owned by the pool. |

These methods are `protected`, so to customize them we typically create a subclass extending `ThreadPoolExecutor` and instantiate that class directly.

## 3. `beforeExecute`: preparing right before running a task

Signature:

~~~java
protected void beforeExecute(Thread t, Runnable r)
~~~

The method is called by **the worker thread that will execute the task**, right before calling `r.run()`. Two parameters:

- `t` is the current worker thread.
- `r` is the `Runnable` object the worker is about to run.

Work suited for this hook:

- Logging the worker name and task info.
- Marking the start timestamp for timing.
- Setting per-worker context if the application has an explicit context mechanism.
- Incrementing a counter of tasks workers begin processing.

Minimal example:

~~~java
public class LoggingPool extends ThreadPoolExecutor {
    public LoggingPool() {
        super(
                2,
                2,
                0L,
                TimeUnit.MILLISECONDS,
                new LinkedBlockingQueue<Runnable>());
    }

    @Override
    protected void beforeExecute(Thread thread, Runnable task) {
        super.beforeExecute(thread, task);
        System.out.println(
                "Bắt đầu trên " + thread.getName()
                + ", task=" + task.getClass().getName());
    }
}
~~~

`beforeExecute` does not run at the moment the caller invokes `execute()` or `submit()`. It only runs when a worker has taken the task from the queue and is about to execute it.

### Note on the `Runnable` parameter

With `execute(runnable)`, the hook parameter is usually the submitted object itself. With `submit(callable)` or `submit(runnable)`, the executor usually wraps the task in a `FutureTask` object. Thus, `r` may be a wrapper created by the executor rather than the original `Callable` or `Runnable` object.

Do not cast `r` to a business task class if the submission API may wrap it. If stable metadata is needed, create the application's own task wrapper or use a task type with an explicit contract.

## 4. `afterExecute`: observing execution outcomes

Signature:

~~~java
protected void afterExecute(Runnable r, Throwable t)
~~~

The hook runs on the worker after `r.run()` finishes. Meaning of `t`:

- If the task finishes normally, `t` is `null`.
- If the task terminates abnormally due to an exception/error escaping `run()`, `t` holds that cause.

Example when using `execute`:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("Task failed");
    }
});
~~~

With `ThreadPoolExecutor`, an exception escaping `Runnable.run()` is passed to `afterExecute` as `t`. Afterward the worker may terminate abnormally and the pool creates a replacement worker to continue processing if needed.

### Why can tasks submitted with `submit` still leave `t` as `null`?

`submit()` returns a `Future`. The executor usually wraps the task in a `FutureTask`; this wrapper catches the task's exceptions and stores them in `Future` state. Because the exception does not escape `FutureTask.run()`, `afterExecute` receives `t == null` even when the body of `Callable.call()` failed.

To detect failures of tasks submitted by both `execute` and `submit`, additionally check the case where `r` is a `Future<?>`:

~~~java
protected void afterExecute(Runnable task, Throwable failure) {
    super.afterExecute(task, failure);

    Throwable actualFailure = failure;
    if (actualFailure == null && task instanceof Future<?>) {
        Future<?> future = (Future<?>) task;
        if (future.isDone()) {
            try {
                future.get();
            } catch (CancellationException e) {
                // Tác vụ bị hủy, không phải exception nghiệp vụ thông thường.
            } catch (ExecutionException e) {
                actualFailure = e.getCause();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }

    if (actualFailure != null) {
        System.err.println("Task thất bại: " + actualFailure);
    }
}
~~~

Inside the hook, `Future.get()` is called only after checking `isDone()`. With a standard `FutureTask` executed by a worker, the result is already complete so `get()` does not wait again for the task to finish. `ExecutionException` indicates the task failed; `CancellationException` indicates it was cancelled. If `get()` is interrupted, restore the interrupt flag so the worker's signal is not swallowed.

Do not simply check `t != null` and conclude all `submit` tasks succeeded. That is a common bug when recording exceptions from `afterExecute`.

## 5. Complete example: measuring time and collecting outcome statistics

The example below creates a pool with finite worker count and queue. The subclass:

- Counts tasks workers begin processing.
- Counts how many times `afterExecute` is called.
- Collects failed tasks, cancelled tasks, and total execution time.
- Logs final statistics in `terminated`.

The counters use `AtomicLong` and timing uses `System.nanoTime()`; these are standard APIs compatible with Java 5 and up.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public class InstrumentedPoolDemo {

    static final class InstrumentedPool extends ThreadPoolExecutor {
        private final AtomicLong started = new AtomicLong();
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong failed = new AtomicLong();
        private final AtomicLong cancelled = new AtomicLong();
        private final AtomicLong totalNanos = new AtomicLong();
        private final ThreadLocal<Long> startTime =
                new ThreadLocal<Long>();

        InstrumentedPool(int workers, int queueCapacity) {
            super(
                    workers,
                    workers,
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<Runnable>(queueCapacity));
        }

        @Override
        protected void beforeExecute(Thread thread, Runnable task) {
            super.beforeExecute(thread, task);
            startTime.set(Long.valueOf(System.nanoTime()));
            started.incrementAndGet();
        }

        @Override
        protected void afterExecute(Runnable task, Throwable failure) {
            try {
                super.afterExecute(task, failure);

                Throwable actualFailure = failure;
                if (actualFailure == null && task instanceof Future<?>) {
                    Future<?> future = (Future<?>) task;
                    if (future.isDone()) {
                        try {
                            future.get();
                        } catch (CancellationException e) {
                            cancelled.incrementAndGet();
                        } catch (ExecutionException e) {
                            actualFailure = e.getCause();
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        }
                    }
                }

                if (actualFailure != null) {
                    failed.incrementAndGet();
                    System.err.println("Task thất bại: " + actualFailure);
                }
            } finally {
                Long start = startTime.get();
                if (start != null) {
                    totalNanos.addAndGet(
                            System.nanoTime() - start.longValue());
                }
                startTime.remove();
                completed.incrementAndGet();
            }
        }

        @Override
        protected void terminated() {
            try {
                System.out.println("Executor đã kết thúc");
                System.out.println("Worker bắt đầu task: " + started.get());
                System.out.println("Task qua afterExecute: " + completed.get());
                System.out.println("Task thất bại: " + failed.get());
                System.out.println("Task bị hủy: " + cancelled.get());
                System.out.println("Tổng thời gian (ns): " + totalNanos.get());
            } finally {
                super.terminated();
            }
        }
    }

    public static void main(String[] args) {
        InstrumentedPool pool = new InstrumentedPool(2, 10);
        try {
            Future<Integer> success = pool.submit(new java.util.concurrent.Callable<Integer>() {
                public Integer call() {
                    return Integer.valueOf(42);
                }
            });

            Future<?> failure = pool.submit(new Runnable() {
                public void run() {
                    throw new IllegalStateException("Lỗi minh họa");
                }
            });

            try {
                System.out.println("Kết quả: " + success.get());
                failure.get();
            } catch (ExecutionException e) {
                System.out.println("Caller nhận lỗi: " + e.getCause());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        } finally {
            pool.shutdown();
        }
    }
}
~~~

### How to read the metrics

| Counter | Meaning in the example |
| --- | --- |
| `started` | Number of times workers entered `beforeExecute`. |
| `completed` | Number of times workers passed through `afterExecute`. Includes tasks that finished normally, failed, or were cancelled after a worker took them to run. |
| `failed` | Number of tasks for which the hook detected an escaping exception or an exception stored in `Future`. |
| `cancelled` | Number of `Future`s the hook observed as cancelled. |
| `totalNanos` | Total duration from `beforeExecute` to `afterExecute` across workers. |

The counters above describe hook activity, not a complete business report. For example, a task sitting in the queue and then returned by `shutdownNow()` before a worker takes it will not pass through `beforeExecute`/`afterExecute`. `totalNanos` is the time tasks occupied workers, including I/O wait or sleep inside the task; it is not CPU time.

The example also illustrates why `submit` requires reading the `Future`: failed tasks can still be counted even though the `failure` parameter passed to `afterExecute` is `null`.

## 6. `terminated`: cleaning up after the pool ends

Signature:

~~~java
protected void terminated()
~~~

`terminated` is called when the executor has completed the termination process: accepting no new tasks, having no running tasks left, and having all workers stopped. This hook is suitable for:

- Writing final statistics.
- Closing auxiliary resources owned by the pool class itself.
- Completing a shutdown signal for a managing component.
- Emitting a lifecycle event at the executor level.

This hook is not called after each task. Nor is it called merely because the caller just invoked `shutdown()`; if tasks are still running or waiting, the executor is not yet in the terminated state.

Minimal example:

~~~java
@Override
protected void terminated() {
    try {
        metricsReporter.flush();
    } finally {
        super.terminated();
    }
}
~~~

Here `metricsReporter` is a resource managed by the subclass. In a real application, the flush operation should have a time limit and not depend on submitting additional tasks into the already-terminated executor itself.

### Distinguishing `shutdown` and `terminated`

| State/operation | Meaning |
| --- | --- |
| `shutdown()` | Begins orderly closure: rejects new tasks, continues processing already-accepted tasks. |
| `shutdownNow()` | Attempts to interrupt workers and returns unstarted tasks; does not guarantee running tasks stop immediately. |
| `isShutdown()` | Executor has begun shutting down. |
| `isTerminated()` | Executor has completed termination. |
| `terminated()` | Hook called when the executor transitions to the terminated state. |

If a task ignores interrupts or blocks indefinitely, `shutdownNow()` cannot force it to stop. In that case `terminated()` cannot run either until the worker actually finishes.

## 7. Concurrent hook execution: protecting metrics and context

In a multi-worker pool, `beforeExecute` and `afterExecute` can be called concurrently on different workers. Therefore, shared fields in the subclass must be thread-safe.

Do not write a counter by incrementing a plain `long` variable:

~~~java
private long completed;

protected void afterExecute(Runnable task, Throwable failure) {
    completed++; // Có thể mất cập nhật khi nhiều worker chạy đồng thời
}
~~~

Use `AtomicLong`, `LongAdder` (Java 8+), or appropriate locks. The example above uses `AtomicLong` for compatibility with Java 5.

### Using ThreadLocal within the right scope

If per-task start timestamps need to be stored, `ThreadLocal` fits because `beforeExecute` and `afterExecute` for the same task run on the same worker. Always clean up data in `finally`:

~~~java
private final ThreadLocal<Long> startedAt =
        new ThreadLocal<Long>();

protected void beforeExecute(Thread thread, Runnable task) {
    startedAt.set(Long.valueOf(System.nanoTime()));
}

protected void afterExecute(Runnable task, Throwable failure) {
    try {
        Long start = startedAt.get();
        if (start != null) {
            recordDuration(System.nanoTime() - start.longValue());
        }
    } finally {
        startedAt.remove();
    }
}
~~~

Workers are reused across many tasks. Without calling `remove()`, the previous task's context can linger and be misread by the next task. The same principle applies to request context, tenant context, or tracing context managed by the application.

Do not use `ThreadLocal` as a place to store business state that needs to be passed between tasks. Workers can change, tasks can run on different workers, and tasks can be handed off across different executors.

## 8. Exceptions inside hooks can cause workers to terminate abnormally

Hooks run inside the worker loop. If overridden code throws an unhandled exception, the worker can terminate abnormally:

- `beforeExecute` throwing an error can prevent the task from running.
- `afterExecute` throwing an error can terminate the worker after the task has run.
- Errors in statistics, logging, callback, or cleanup code can cause the same problem.

Therefore:

1. Keep hooks short, low-cost, and avoid slow I/O operations.
2. Catch and handle instrumentation errors whenever possible; do not let logging errors break task execution.
3. Do not wait on another task in the same pool from inside a hook; that can exhaust workers or deadlock.
4. Do not arbitrarily call `shutdown()` or submit new tasks into the executor from inside a hook.
5. In `terminated`, always keep cleanup concise and call `super.terminated()` when overriding.

An example of a defensive hook:

~~~java
@Override
protected void beforeExecute(Thread thread, Runnable task) {
    super.beforeExecute(thread, task);
    try {
        recordStart(thread, task);
    } catch (RuntimeException instrumentationError) {
        System.err.println("Không ghi được start metric: "
                + instrumentationError);
    }
}
~~~

Do not catch every `Throwable` and silently ignore it. An `Error` can indicate a serious JVM or resource condition; handling policy must be appropriate. The goal is to prevent a secondary instrumentation bug from accidentally breaking the pool, while still recording significant failures.

## 9. Distinguishing hooks from other extension points

`ThreadPoolExecutor` also has other extension points. They address different moments:

| API | When is it called? | Responsibility |
| --- | --- | --- |
| `ThreadFactory.newThread(Runnable)` | When the executor needs to create a worker thread. | Create and configure threads, e.g., naming or thread group. |
| `RejectedExecutionHandler.rejectedExecution(Runnable, ThreadPoolExecutor)` | When the executor cannot accept a new task. | Decide to reject, run on caller, or handle under another policy. |
| `beforeExecute` | Worker has taken task, right before running. | Prepare context and record start time. |
| `afterExecute` | After `Runnable.run()` finishes. | Collect execution results and clean up context. |
| `terminated` | When the executor has completely terminated. | Cleanup and pool lifecycle reporting. |

Do not use `afterExecute` to detect all rejected tasks: tasks rejected before being accepted into the pool never pass through a worker and have no `afterExecute` callback. Use `RejectedExecutionHandler` for that scenario.

Similarly, `ThreadFactory` is not the place to time individual tasks. A worker thread can process very many tasks over its lifetime.

## 10. When should you subclass ThreadPoolExecutor?

If only an ordinary pool is needed, prefer factory APIs or configuring the built-in executor. Subclass only when hooks or pool-level extended behavior are genuinely needed.

Points to consider:

- `Executors.newFixedThreadPool(...)` returns type `ExecutorService`. Do not rely on casting the returned object to `ThreadPoolExecutor` to override hooks; instantiate a subclass of `ThreadPoolExecutor` directly.
- `ThreadPoolExecutor` constructors allow configuring core size, maximum size, keep-alive, queue, `ThreadFactory`, and rejection handler.
- Bounded queues help control backlog; hooks do not replace backpressure policy.
- Hooks are code running on the pool's execution path. A slow hook can lower throughput and raise latency.
- When an executor is shared among multiple components, clearly define which component owns the lifecycle and is allowed to call shutdown.

## 11. Common mistakes

| False assumption | Reality |
| --- | --- |
| `afterExecute` always receives task exceptions. | Tasks submitted via `submit` usually store exceptions in `FutureTask`, making the `Throwable` parameter `null`. |
| `beforeExecute` runs immediately when calling `submit`. | The hook only runs when a worker takes the task from the queue and is about to execute it. |
| `terminated` runs immediately when calling `shutdown`. | It only runs after the executor actually terminates. |
| `afterExecute` is called for rejected tasks. | Rejected tasks never reach a worker; handle them in `RejectedExecutionHandler`. |
| All hooks run on a single thread. | Before/after hooks run concurrently on different workers. |
| `Runnable` in hooks is always the object the caller submitted. | With `submit`, it may be a `FutureTask` wrapper. |
| Hooks throwing exceptions do not affect the pool. | Workers can terminate abnormally; tasks may not run or workers get replaced. |
| `ThreadLocal` is automatically cleared after each task. | Workers are reused; `remove()` must be called explicitly. |

## 12. Self-check exercises

**Question 1.** When and by which thread is `beforeExecute` called?

**Answer:** By the worker thread that took the task from the queue, right before calling `Runnable.run()`.

**Question 2.** A `Callable` submitted with `submit()` throws `IllegalStateException`. Why might `afterExecute(task, throwable)` receive `throwable == null`?

**Answer:** `submit` wraps the task in `FutureTask`; the wrapper catches the exception and stores it in the `Future`. The hook needs to inspect `Future.get()` after `isDone()` to detect the failure.

**Question 3.** Does `terminated` run immediately after `shutdownNow()`?

**Answer:** No. `shutdownNow` only attempts to interrupt workers and returns unstarted tasks; the executor is only terminated when workers actually stop.

**Question 4.** Why is a `long completed++` counter inside `afterExecute` unsafe when the pool has multiple workers?

**Answer:** Multiple workers can update concurrently and lose increments. Use `AtomicLong`, `LongAdder`, or locks.

**Question 5.** Can `afterExecute` be used to handle tasks that hit `RejectedExecutionException`?

**Answer:** No. Rejected tasks are not executed by workers; use `RejectedExecutionHandler`.

**Question 6.** Why must `ThreadLocal.remove()` be called after each task?

**Answer:** Workers are reused. If not cleared, stale context can leak into the next task and retain unnecessary references.

**Question 7.** If `beforeExecute` throws an exception, should you assume `afterExecute` will still be called?

**Answer:** No. The task has not entered `run()`; a hook error can cause the worker to terminate abnormally. Hooks should handle instrumentation errors and not throw outward.

## Key takeaways

`beforeExecute` and `afterExecute` form a hook pair around a worker running a `Runnable`; `terminated` signals that the executor has completely terminated. Use them for timing, statistics, and pool-level context management. When reading errors, remember that exceptions from `execute` may be passed via the `Throwable` parameter, whereas exceptions from `submit` usually reside in `Future` and must be read with `get()` after `isDone()`. Workers invoke hooks concurrently, so shared data must be thread-safe; hooks must be short, clean up `ThreadLocal`, and not let secondary exceptions cause unintended worker termination.

### References

- [Java SE API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): the `beforeExecute`, `afterExecute`, `terminated` hooks and worker behavior.
- [Java SE API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): task submission, `Future`, shutdown, and memory effects.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): completion status, retrieving results, cancellation, and exceptions.
- [Java SE API — `ThreadFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html): creating worker threads.
- [Java SE API — `RejectedExecutionHandler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html): handling rejected tasks.
