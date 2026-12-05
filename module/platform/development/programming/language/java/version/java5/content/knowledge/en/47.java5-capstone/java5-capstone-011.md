# Testing Task Cancellation, Executor Shutdown, and Rejection Handling

In real-world Java applications, not every task submitted to a thread pool completes on time. Requests may time out, users may cancel operations, services may start shutting down, or an executor's queue may fill up. When that happens, the system must have clear behavior: **which tasks to cancel**, **when to stop the executor**, **how to handle rejected tasks**, and **how to test those asynchronous behaviors**.

This comprehensive lab focuses on three lifecycle axes:

1. `Future.cancel(false/true)` and task cooperation with interruption.
2. `ExecutorService.shutdown()`, `shutdownNow()`, and `awaitTermination()`.
3. `RejectedExecutionException` and `RejectedExecutionHandler` policies when the executor is shut down or saturated.

These APIs belong to `java.util.concurrent`, date back to Java 5, and still apply in modern Java. This lesson uses Java 5-compatible syntax without relying on `Thread.stop()`, busy-waiting, dangerous thread-killing techniques, or deprecated APIs. It also highlights the difference between `Future` state and whether a worker has actually stopped.

## 1. Context: Tasks Have Their Own Lifecycle Separate from the Executor

An executor manages worker threads and a queue; a `Future` represents the result or state of a single submission. The two objects have different lifecycles:

```text
Application / request
         |
         | submit Runnable / Callable
         v
  ThreadPoolExecutor
       /        \
 running task   queued task
       \        /
        \      /
         Future
           |
        get / cancel

Executor lifecycle: RUNNING -> SHUTDOWN / STOP -> TERMINATED
Task outcome: completed / failed / cancelled
```

A request can cancel its own Future without having permission to shut down a shared pool. Conversely, when the component owning the pool stops, it can reject all new tasks and ask running tasks to finish. These are two distinct decisions and must be designed and tested independently.

### Output Objectives

After this lesson, learners can:

- Explain accurately the meaning of `cancel(false)`, `cancel(true)`, `isCancelled()`, and `isDone()`.
- Write tasks that handle `InterruptedException`, keep state consistent, and release resources.
- Distinguish orderly shutdown from immediate stop requests.
- Create a `ThreadPoolExecutor` with a bounded queue and observe rejection errors deterministically.
- Test concurrency using `CountDownLatch` and bounded timeouts instead of `Thread.sleep()` to guess execution order.
- Ensure tests never leak worker threads when assertions fail.

## 2. States and Methods to Distinguish

| Component | API | Meaning |
| --- | --- | --- |
| Task | `Future.isDone()` | Future has finished in state: completed, failed, or cancelled |
| Task | `Future.isCancelled()` | Future has been marked as cancelled |
| Task | `Future.cancel(false)` | Attempt to cancel Future; does not request interrupting a running thread |
| Task | `Future.cancel(true)` | Attempt to cancel Future and permit interrupting a running thread |
| Task | `Future.get()` | Retrieve result; may throw ExecutionException, CancellationException, or InterruptedException |
| Pool | `ExecutorService.shutdown()` | Stop accepting new tasks; continue running already accepted tasks |
| Pool | `ExecutorService.shutdownNow()` | Attempt to interrupt running tasks and return unstarted queued tasks |
| Pool | `ExecutorService.awaitTermination()` | Wait up to a specified duration for the pool to terminate |
| Pool | `ExecutorService.isShutdown()` | Shutdown process has started |
| Pool | `ExecutorService.isTerminated()` | All tasks have finished after shutdown request |

Never infer `future.isDone() == true` to mean "the thread has stopped running". After a successful `cancel(true)` or `cancel(false)`, the Future may report done/cancelled while the task's code is still handling the cancellation signal or executing its `finally` block.

Similarly, `executor.isShutdown()` does not mean `executor.isTerminated()`. A shut-down pool can still have tasks running or waiting in its queue.

## 3. Cancellation Is a Cooperative Request, Not Forcible Termination

Two common cancellation forms:

```java
Future<String> future = executor.submit(task);

boolean cancelled = future.cancel(false);
// Không yêu cầu ngắt thread đang chạy.

// Hoặc trong một nhánh xử lý khác:
boolean requestedInterrupt = future.cancel(true);
// Cho phép ngắt thread nếu task đang chạy.
```

The boolean return indicates whether the cancel call transitioned the Future into the cancelled state. `cancel()` can return `false` if computation already finished or was already cancelled. Upon successful cancellation, `isCancelled()` and `isDone()` return true; `get()` throws `CancellationException`.

However, `cancel(true)` does not guarantee the task has stopped by the time the method returns:

- The task might be executing steps after receiving the interrupt.
- The task might fail to check the interrupt flag.
- Some I/O operations or external libraries do not react immediately to interrupts.
- The task might need to finish `finally` or close resources.

`cancel(false)` can cancel the Future of a submitted task that has not yet started; if the task is already running, the call can still mark the Future cancelled while computation keeps running because no interrupt was requested. Therefore, never use `isCancelled()` to prove the underlying work has stopped.

## 4. Designing Tasks That Respect Interruption

A cooperative cancellable task should have interruptible wait points or periodic interrupt checks:

```java
public final class CooperativeTask implements Callable<String> {

    public String call() throws Exception {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doSmallChunk();
                TimeUnit.MILLISECONDS.sleep(10L);
            }
            return "stopped";
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return "interrupted";
        } finally {
            releaseResources();
        }
    }

    private void doSmallChunk() {
        // Công việc nhỏ có thể tạm dừng an toàn.
    }

    private void releaseResources() {
        // Đóng tài nguyên do task sở hữu.
    }
}
```

This is an example explaining lifecycle, not advice to use sleep for production coordination. In real applications, prefer blocking APIs with timeouts, bounded polling, or cancellation mechanisms suited to the libraries in use.

If `InterruptedException` is handled where it cannot be propagated, call `Thread.currentThread().interrupt()` to restore the signal and exit the processing loop. If the signature allows, propagate the exception to the caller instead of swallowing/handling it locally. Never catch and ignore interrupts.

For CPU-bound loops running long computations, check `Thread.currentThread().isInterrupted()` frequently enough. If a task writes external data, design idempotency/transactions and inspect commit boundaries: cancelling a Future does not mean side effects were rolled back.

## 5. How Does shutdown Differ from shutdownNow?

### shutdown() — Orderly Shutdown

`shutdown()`:

- Stops accepting new tasks.
- Retains already submitted tasks, both running and queued.
- Allows them to finish per the executor mechanism.
- Does not automatically send interrupts to running tasks.

```java
executor.shutdown();

if (!executor.awaitTermination(5L, TimeUnit.SECONDS)) {
    System.out.println("Van con task chua ket thuc");
}
```

### shutdownNow() — Request Immediate Stop

`shutdownNow()`:

- Attempts to interrupt running workers.
- Stops processing further queued waiting tasks.
- Returns `List<Runnable>` containing tasks that had not started execution.
- Does not guarantee running tasks stop immediately.

```java
List<Runnable> neverStarted = executor.shutdownNow();
System.out.println("Chua bat dau: " + neverStarted.size());
```

An important point: when using `submit()`, queued tasks are usually wrapped in `FutureTask`. `shutdownNow()` returns the wrappers remaining in the queue, yet **does not guarantee marking every corresponding Future as cancelled**. If the caller still holds Futures of unstarted tasks, manage/cancel those Futures per policy so waiters calling `get()` do not hang forever.

If the pool belongs to a shared component, requests must never call `shutdown()` or `shutdownNow()`. Requests should only cancel Futures they own; the component owner manages executor lifecycle.

## 6. When Does RejectedExecutionException Occur?

`ThreadPoolExecutor` can reject tasks when:

1. The pool has started shutting down, so it accepts no new tasks.
2. The pool is RUNNING but has reached max workers and the queue is full, under a rejecting policy.

Example pool intentionally bounded to 1 worker, 1 queue slot:

```java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
        1,
        1,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(1),
        new ThreadPoolExecutor.AbortPolicy());
```

When one task is running and another sits in the queue, a third task is rejected by `AbortPolicy` with `RejectedExecutionException`.

The error is thrown immediately at `execute()` or `submit()`, **not** as an `ExecutionException` surfacing only when calling `Future.get()`. Callers must catch the failure at submission time to return an error or route to an appropriate fallback/backpressure path.

A thread pool with a bounded queue and explicit rejection policy bounds load; `Executors.newFixedThreadPool(n)` uses an unbounded queue by default, so it is unsuitable for demonstrating saturation tests via a full queue.

## 7. Rejection Policies and Behaviors to Test

| RejectedExecutionHandler | Behavior | Notes |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Easy to observe, suitable when callers must handle overload |
| `CallerRunsPolicy` | If executor is RUNNING, executes task on the calling submit thread | Creates backpressure but can block request/event-loop threads; during shutdown may drop tasks |
| `DiscardPolicy` | Silently drops task without error | Easily loses work, especially dangerous if callers await Futures |
| `DiscardOldestPolicy` | Drops head of queue and retries submit | Can drop older tasks; unsuitable for mandatory work |

These policies have existed since Java 5, yet **silent policies should not be defaults** for work requiring results or integrity. With `submit()`, discarding mechanisms can leave a Future orphaned forever; callers block on `get()` without timeouts and bookkeeping.

In this lab, `AbortPolicy` is used because it is easy to prove: submission either succeeds or throws a specific exception. Production systems must explicitly decide between returning overload errors, bounded retries, input throttling, or deliberate synchronous execution.

## 8. Concurrency Testing: Use Latches Instead of Sleep Timing Guesses

An asynchronous test should never rely on:

```java
pool.submit(task);
Thread.sleep(100L);
// Hy vọng task đã bắt đầu đúng lúc.
```

On slow machines or loaded CI runners, 100 ms does not guarantee the task has started. On fast machines, sleep merely slows tests needlessly.

`CountDownLatch` is the Java 5 tool suited for coordinating test scenarios:

```java
final CountDownLatch started = new CountDownLatch(1);
final CountDownLatch release = new CountDownLatch(1);

Future<?> future = pool.submit(new Runnable() {
    public void run() {
        started.countDown();
        try {
            release.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
});

if (!started.await(2L, TimeUnit.SECONDS)) {
    throw new AssertionError("Task did not start");
}

// Từ đây biết chắc task đã đi tới started.countDown().
release.countDown();
```

In real tests, always place `release.countDown()` in `finally` so workers never hang if an assertion fails. Every `await()` in tests should have a finite timeout; tests must never wait indefinitely.

Latches verify event ordering relationships rather than relying on CPU speed. However, even latch-based tests must account for races between cancellation timing and worker completion timing.

## 9. Complete Capstone Test Suite (Java 5)

The following program tests six scenarios:

1. Cancelling a running task with `cancel(true)` and verifying the worker received the interrupt.
2. Calling `cancel(false)` on a running task marks the Future cancelled yet **does not** stop the worker.
3. Cancelling a task still sitting in the queue before it starts.
4. `shutdown()` continues executing accepted tasks while rejecting new tasks.
5. `shutdownNow()` interrupts the worker, returns unstarted tasks, and does not auto-cancel Futures of returned tasks.
6. A saturated pool rejects new tasks with `RejectedExecutionException`.

Every test performs cleanup in `finally`, bounds all wait durations, and uses no sleep for synchronization.

Create the illustrative file `ExecutorLifecycleCapstone.java` with this content:

```java
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ExecutorLifecycleCapstone {

    private ExecutorLifecycleCapstone() {
    }

    public static void main(String[] args) throws Exception {
        testCancelRunningWithInterrupt();
        testCancelRunningWithoutInterrupt();
        testCancelQueuedBeforeStart();
        testGracefulShutdownAndRejection();
        testShutdownNowDrainsQueue();
        testRejectionWhenSaturated();
        System.out.println("ALL LIFECYCLE TESTS PASSED");
    }

    private static ThreadPoolExecutor newPool() {
        return new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<Runnable>(1),
                new ThreadPoolExecutor.AbortPolicy());
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void await(CountDownLatch latch, String name)
            throws InterruptedException {
        check(latch.await(2L, TimeUnit.SECONDS),
                "Timeout waiting for " + name);
    }

    private static void cleanup(ThreadPoolExecutor pool)
            throws InterruptedException {
        pool.shutdownNow();
        check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                "Executor did not terminate");
    }

    private static void testCancelRunningWithInterrupt()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final CountDownLatch interrupted = new CountDownLatch(1);

        try {
            Future<String> future = pool.submit(
                    new Callable<String>() {
                public String call() {
                    entered.countDown();
                    try {
                        gate.await();
                        return "normally-completed";
                    } catch (InterruptedException e) {
                        interrupted.countDown();
                        Thread.currentThread().interrupt();
                        return "interrupted";
                    }
                }
            });

            await(entered, "running task");
            check(future.cancel(true),
                    "cancel(true) must succeed while blocked");
            check(future.isCancelled() && future.isDone(),
                    "Future should be cancelled and done");

            try {
                future.get();
                throw new AssertionError(
                        "Cancelled Future.get must fail");
            } catch (CancellationException expected) {
                // Expected: cancellation is visible to the caller.
            }

            await(interrupted, "worker interrupt");
            System.out.println("PASS cancel(true)");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testCancelRunningWithoutInterrupt()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final CountDownLatch exited = new CountDownLatch(1);

        try {
            Future<?> future = pool.submit(new Runnable() {
                public void run() {
                    entered.countDown();
                    try {
                        gate.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    } finally {
                        exited.countDown();
                    }
                }
            });

            await(entered, "non-interruptible cancellation case");
            check(future.cancel(false),
                    "cancel(false) should mark Future cancelled");
            check(future.isDone() && future.isCancelled(),
                    "Future should report cancelled");
            check(exited.getCount() == 1L,
                    "Worker should still be blocked at the gate");

            gate.countDown();
            await(exited, "task exit after releasing gate");
            System.out.println("PASS cancel(false) while running");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testCancelQueuedBeforeStart()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final AtomicInteger queuedRuns = new AtomicInteger(0);

        try {
            Future<?> first = pool.submit(new Runnable() {
                public void run() {
                    entered.countDown();
                    try {
                        gate.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            await(entered, "first task");
            Future<?> queued = pool.submit(new Runnable() {
                public void run() {
                    queuedRuns.incrementAndGet();
                }
            });

            check(queued.cancel(false),
                    "Queued Future should be cancellable");
            gate.countDown();
            pool.shutdown();
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool must finish accepted work");
            check(queued.isCancelled() && queued.isDone(),
                    "Queued Future should remain cancelled");
            check(queuedRuns.get() == 0,
                    "Cancelled queued task must not run");
            first.get(2L, TimeUnit.SECONDS);
            System.out.println("PASS cancel queued task");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testGracefulShutdownAndRejection()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);

        try {
            Future<String> first = pool.submit(
                    new Callable<String>() {
                public String call() throws Exception {
                    entered.countDown();
                    gate.await();
                    return "first";
                }
            });

            await(entered, "graceful-shutdown worker");
            Future<String> second = pool.submit(
                    new Callable<String>() {
                public String call() {
                    return "second";
                }
            });

            pool.shutdown();
            check(pool.isShutdown(),
                    "shutdown state should be visible");
            check(!pool.isTerminated(),
                    "Running task has not finished");

            try {
                pool.execute(new Runnable() {
                    public void run() {
                        throw new AssertionError("Must not execute");
                    }
                });
                throw new AssertionError(
                        "Submission after shutdown must reject");
            } catch (RejectedExecutionException expected) {
                // Expected: executor no longer accepts new tasks.
            }

            gate.countDown();
            check("first".equals(
                    first.get(2L, TimeUnit.SECONDS)),
                    "First accepted task must finish");
            check("second".equals(
                    second.get(2L, TimeUnit.SECONDS)),
                    "Queued accepted task must finish");
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool should terminate after accepted tasks");
            check(pool.isTerminated(),
                    "Pool should be terminated");
            System.out.println("PASS graceful shutdown");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testShutdownNowDrainsQueue()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final CountDownLatch interrupted = new CountDownLatch(1);
        final AtomicInteger queuedRuns = new AtomicInteger(0);

        try {
            Future<String> running = pool.submit(
                    new Callable<String>() {
                public String call() {
                    entered.countDown();
                    try {
                        gate.await();
                        return "released";
                    } catch (InterruptedException e) {
                        interrupted.countDown();
                        Thread.currentThread().interrupt();
                        return "interrupted";
                    }
                }
            });

            await(entered, "worker before shutdownNow");
            Future<String> queued = pool.submit(
                    new Callable<String>() {
                public String call() {
                    queuedRuns.incrementAndGet();
                    return "queued";
                }
            });

            List<Runnable> neverStarted = pool.shutdownNow();
            check(neverStarted.size() == 1,
                    "One queued task should be drained");
            await(interrupted, "shutdownNow interrupt");
            check(queuedRuns.get() == 0,
                    "Drained task must not execute");
            check(!queued.isDone(),
                    "Drained Future is not auto-cancelled");
            check(queued.cancel(false),
                    "Caller must settle drained Future");
            check(queued.isCancelled(),
                    "Drained Future should now be cancelled");
            check("interrupted".equals(
                    running.get(2L, TimeUnit.SECONDS)),
                    "Worker should have observed interrupt");
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool should finish interrupt handling");
            System.out.println("PASS shutdownNow drains queue");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testRejectionWhenSaturated()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final AtomicInteger queuedRuns = new AtomicInteger(0);

        try {
            Future<?> running = pool.submit(new Runnable() {
                public void run() {
                    entered.countDown();
                    try {
                        gate.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            await(entered, "worker occupying sole thread");
            Future<?> queued = pool.submit(new Runnable() {
                public void run() {
                    queuedRuns.incrementAndGet();
                }
            });

            try {
                pool.submit(new Runnable() {
                    public void run() {
                        throw new AssertionError("Must be rejected");
                    }
                });
                throw new AssertionError(
                        "Saturated pool must reject third task");
            } catch (RejectedExecutionException expected) {
                // AbortPolicy rejects at submit time.
            }

            check(!pool.isShutdown(),
                    "Saturation rejection is not shutdown");
            gate.countDown();
            running.get(2L, TimeUnit.SECONDS);
            queued.get(2L, TimeUnit.SECONDS);
            check(queuedRuns.get() == 1,
                    "Previously accepted queued task must run");
            pool.shutdown();
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool should terminate after accepted tasks");
            System.out.println("PASS saturation rejection");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }
}
```

### Running the Example

Save the class to `ExecutorLifecycleCapstone.java`, then compile and run on a compatible JDK:

```text
javac ExecutorLifecycleCapstone.java
java ExecutorLifecycleCapstone
```

Expected output in a normal runtime environment:

```text
PASS cancel(true)
PASS cancel(false) while running
PASS cancel queued task
PASS graceful shutdown
PASS shutdownNow drains queue
PASS saturation rejection
ALL LIFECYCLE TESTS PASSED
```

The 2-second marks in the example are safety bounds for the test, not mandatory values for every system. On heavily loaded CI, tests can time out even when code is correct; pick sensible test timeouts for the environment and investigate root causes instead of adding fixed sleeps to "patch" races.

## 10. Analyzing Key Assertions

### Test cancel(true)

`entered` ensures the task has started and reached the wait point. `cancel(true)` transitions the Future into the cancelled state, while `interrupted` confirms the worker actually caught `InterruptedException`. The two assertions are separate because Future state and worker lifecycle differ.

`future.get()` throwing `CancellationException` proves callers cannot receive a normal value from a cancelled Future, even if `call()` later tries to return a string.

### Test cancel(false) While Task Is Running

`gate` has not been released so the task remains inside `await()`. After `cancel(false)` succeeds, `Future.isDone()` and `isCancelled()` are true while `exited.getCount() == 1` still holds. This directly tests against assuming "cancelled Future means worker stopped".

### Test Queued Task Waiting in Queue

One worker is intentionally blocked, so the second task is guaranteed to be in the queue because the pool has only one worker. `cancel(false)` prevents the second task's wrapper from running `Runnable.run()`. After opening the gate and graceful shutdown, `queuedRuns` must remain 0.

### Test Graceful Shutdown

The second task was submitted while the pool was RUNNING, so it must execute even after `shutdown()` is called. A task submitted after shutdown is rejected by `AbortPolicy`. The test proves both contracts: *accepted work finishes* and *shut-down pool accepts no new work*.

### Test shutdownNow

The running task must receive an interrupt, and the queued task appears in the returned `List<Runnable>`. The queued task's Future remains unfinished until the caller explicitly calls `cancel(false)`. This is a source of hanging `Future.get()` calls if applications forget to settle it.

### Test Rejection Due to Saturation

The pool is still RUNNING, yet its sole worker is busy and its queue holds only one task. The third `submit()` immediately throws `RejectedExecutionException`. After opening the gate, the two accepted tasks still finish normally; overload rejection does not implicitly shut down the executor.

## 11. Test Matrix and Expected States

| Scenario | Task Future | Worker / Queue | What to Assert |
| --- | --- | --- | --- |
| Normal completion | Done, not cancelled | Worker finishes task | get returns result |
| Task throws exception | Done, not cancelled | Worker finishes task | get throws ExecutionException |
| Cancel queued task | Cancelled, done | Task code never runs | Side-effect counter equals 0 |
| Cancel running, mayInterrupt=true | Cancelled, done | May receive interrupt; cleanup still takes time | Latch worker observed interrupt |
| Cancel running, mayInterrupt=false | Cancelled, done | Task can keep running | Worker has not exited before gate opens |
| Graceful shutdown | Accepted Futures keep running | Queue drained by workers | isShutdown first, isTerminated later |
| ShutdownNow | Running may be interrupted; queued Future may not be done | Unstarted queued tasks returned | Caller settles/cancels pending Futures |
| Reject when saturated | No Future returned for rejected submission | Pool stays RUNNING | RejectedExecutionException on submit |
| Reject after shutdown | No Future for new task | Pool accepts no new tasks | RejectedExecutionException on execute |

The matrix must apply across realistic timing boundaries. Never assert that the executor must resolve all races in one fixed order when the specification permits multiple orderings. Use latches to enforce preconditions the test actually depends on.

## 12. Testing Failure Paths and Timeouts

Beyond the six core tests, include these checks in real projects:

- **Failing task:** `Callable` throws `IllegalStateException`; `Future.get()` throws `ExecutionException`, and `getCause()` retains the original error.
- **Consumer timeout:** `Future.get(50L, TimeUnit.MILLISECONDS)` can throw `TimeoutException`; the Future is not automatically cancelled.
- **Consumer interrupted:** a thread awaiting `get()` or `awaitTermination()` receives `InterruptedException`; the caller cleans up and preserves the interrupt signal.
- **Uncooperative task:** a task ignores interrupts; `shutdownNow()` does not guarantee immediate pool termination. Tests must provide an escape hatch so the test JVM never hangs.
- **Task with side effects:** cancellation arrives after the task commits; business state must remain consistent and have an idempotency key or appropriate transaction.
- **Concurrent submitters:** admission control/rejection does not corrupt accounting and never reports success for unaccepted tasks.
- **Repeated shutdown:** calling shutdown multiple times must not corrupt resources or cause cleanup logic to throw needless errors.

Do not test interrupt delivery merely by checking `Future.isCancelled()`. Use an explicit signal from the worker and a bounded await to verify what needs to be proven.

## 13. When Is Future.get Allowed to Wait?

An untimed `Future.get()` can block indefinitely if computation has not finished. For tasks waiting on networks, locks, or queues, this is dangerous on request threads:

```java
Future<Result> future = executor.submit(task);

try {
    Result value = future.get(200L, TimeUnit.MILLISECONDS);
    use(value);
} catch (TimeoutException e) {
    future.cancel(true);
    recordTimeout();
}
```

The example illustrates policy, not automatic timeouts for I/O inside the task. When enforcing one shared deadline across multiple Futures, capture one `nanoTime()` origin and compute remaining time rather than granting a full 200 ms per Future.

A Future returned from `submit()` may never complete if the task is silently discarded by a rejection policy or drained by `shutdownNow()` without being cancelled. Therefore, use `AbortPolicy` when submission failures must be reported immediately, and always track submitted Futures.

## 14. Maximizing Test Reliability Without Guessing CPU Scheduling

These tools support deterministic testing:

| Tool | Use When | Notes |
| --- | --- | --- |
| `CountDownLatch` | Pinning milestones "started", "allowed to proceed", "interrupted" | Use timeouts on await; open gates in finally |
| `AtomicInteger` | Counting side effects or execution count | Proves count only; does not replace lifecycle synchronization |
| `Future.get(timeout, unit)` | Waiting for results with bounds | Timeout does not auto-cancel task |
| `ExecutorService.awaitTermination()` | Verifying workers stopped after shutdown | Ensure shutdown was called first |
| `ThreadPoolExecutor` with bounded queue | Creating repeatable rejection conditions | Use AbortPolicy to observe failures |
| `RejectedExecutionException` | Testing rejection contract | Catch at submit/execute time |

Do not test scheduler context-switch counts, absolute timestamps when tasks receive CPU, or completion order when no synchronization guarantees it. Those details are outside the ExecutorService contract and can vary across JVM/OS versions.

Do not push all verification into repeated `Thread.sleep()` polling loops. When observing events, use latches or callbacks so tests establish clear happens-before relationships.

## 15. Designing Shutdown in Real Applications

Applications commonly have several kinds of executors:

- **Per-operation executor:** created and closed by a single operation. Only reasonable if creation/teardown cost is low and usage frequency is controlled.
- **Service-owned executor:** serves one component across its lifecycle. The component closes the pool when stopping the service.
- **Application-wide shared executor:** serves multiple modules. A single request must not shut it down; the app orchestrator/owner decides shutdown order.

Bounded shutdown sequence:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(5L, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        accountForNeverStarted(neverStarted);
        if (!executor.awaitTermination(5L, TimeUnit.SECONDS)) {
            logIncompleteShutdown();
        }
    }
} catch (InterruptedException e) {
    List<Runnable> neverStarted = executor.shutdownNow();
    accountForNeverStarted(neverStarted);
    Thread.currentThread().interrupt();
}
```

`accountForNeverStarted()` and `logIncompleteShutdown()` are illustrative business helpers, not JDK methods. In production, they must handle accepted-but-unexecuted requests, update task state, and settle pending Futures.

Never call `Thread.stop()` to force workers to stop. It is a dangerous API unsuitable for safe concurrency. Instead, rely on cooperative interruption, I/O timeouts, resource-closing hooks, and bounded shutdown windows.

## 16. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `cancel(true)` stops thread immediately | Future cancelled while side effects may continue | Design cooperative tasks, verify worker exit separately |
| Thinking `cancel(false)` cannot cancel a running task | Confuses Future state with computation | Check isCancelled and worker lifecycle independently |
| Treating `isDone()` as all resources cleaned up | Cleanup may still be running | Wait for worker exit signal or pool termination appropriately |
| Catching `InterruptedException` and ignoring it | Task fails to stop on signal | Propagate exception or restore interrupt status and exit |
| Using `shutdown()` when wanting to cancel all tasks | Already-accepted tasks keep running | Choose shutdownNow/cancel per policy |
| Thinking `shutdownNow()` forcibly kills workers | Uncooperative tasks may keep running | Separate interrupt request from guaranteed termination |
| Ignoring list returned by `shutdownNow()` | Unstarted tasks forgotten, Futures left hanging | Account for and cancel corresponding Futures |
| Calling `shutdownNow()` on a shared pool from a request | Other requests fail | Let pool owner manage shutdown |
| Testing with `Thread.sleep()` guessing scheduler | Flaky in CI | Use CountDownLatch and bounded awaits |
| Test awaiting latches unboundedly | Test suite hangs | Timeout every await; open gates in finally |
| Testing rejection only after shutdown | Misses overload when queue fills | Separately test saturated RUNNING pool |
| Using unbounded queue in saturation test | Cannot trigger full-queue rejection | Use small-capacity ArrayBlockingQueue |
| Swallowing `RejectedExecutionException` and reporting success | Unaccepted work lost | Handle immediately at submit, return backpressure/failure |
| Using `DiscardPolicy` with Futures needing results | Futures may never complete | Use a policy reporting failures explicitly |
| Growing thread count unboundedly to avoid rejection | Memory/CPU overload | Admission control and bounded queue/workers |

## 17. Extension Exercises

### Exercise 1 — Cancelling after task completion

Call `cancel(true)` after `Future.get()` has already retrieved a successful result. What is the expected return value of cancel?

**Hint:** The Future has already completed, so cancel returns false and does not transition to cancelled.

### Exercise 2 — Exception inside Callable

Modify one `Callable` in the example to throw an exception. Verify `Future.get()` throws `ExecutionException` and `getCause()` preserves the original error type.

### Exercise 3 — Uncooperative task

Add a CPU-bound task that ignores interrupts. Observe that `cancel(true)` does not forcibly stop that code. Design a test with an independent exit signal so the JVM never hangs.

### Exercise 4 — Rejection from execute and submit

In the saturation test, try both `execute()` and `submit()`. Verify `RejectedExecutionException` occurs at task submission, not when reading results.

### Exercise 5 — Shared-deadline shutdown

Write a method stopping multiple executors under one overall deadline, using `System.nanoTime()` and `awaitTermination(remaining, NANOSECONDS)` instead of granting full timeouts to each executor.

### Exercise 6 — Counting pending Futures after shutdownNow

Keep a mapping between task ID and Future. After `shutdownNow()`, update status to "not started", request cancelling Futures of unstarted tasks, and return a summary report.

### Exercise 7 — CallerRunsPolicy

Switch to `CallerRunsPolicy` in a test environment and verify a task can execute on the caller thread when the pool saturates. Then check behavior after pool shutdown and evaluate why this policy is unsuitable for event-loop threads.

### Exercise 8 — Idempotent cleanup

Invoke cleanup twice when tasks have finished or the executor has terminated. Ensure zero resource leaks, no spurious errors, and no resetting of committed business state.

## 18. Acceptance Checklist

- [ ] Tests verify `cancel(true)` and worker interrupt receipt are two separate events.
- [ ] Tests verify `cancel(false)` can mark a Future cancelled while the task has not exited.
- [ ] Cancelled queued tasks do not run their business code.
- [ ] `shutdown()` rejects new tasks while allowing accepted tasks to complete.
- [ ] `shutdownNow()` returns unstarted tasks; corresponding Futures are settled per policy.
- [ ] Saturation tests use a bounded pool/queue and catch `RejectedExecutionException`.
- [ ] All latch and Future waits in tests have timeouts.
- [ ] All gates are released in `finally`, and pools are cleaned up even if tests fail.
- [ ] `Thread.stop()` or dangerous thread-forcing operations are never used.
- [ ] Requests only cancel tasks they own, never shutting down shared pools.
- [ ] Cancellation is not confused with rolling back side effects.
- [ ] Tests do not assume scheduler ordering unless constrained by synchronization.

## Key Takeaways

- `Future.cancel()` changes Future state; `cancel(true)` only requests cooperative interruption without guaranteeing immediate thread stop.
- `cancel(false)` can make a Future report cancelled while computation continues; `isDone()` is not proof the worker has exited.
- `shutdown()` stops accepting new work while finishing accepted tasks; `shutdownNow()` attempts interrupts and returns unstarted tasks.
- `shutdownNow()` does not automatically settle every queued task's Future; callers must manage handles and business states.
- `RejectedExecutionException` happens at submit/execute time when `AbortPolicy` rejects due to shutdown or overload.
- Use bounded pools, `CountDownLatch`, `Future.get(timeout, unit)`, and `awaitTermination()` for repeatable tests.
- Every concurrency test must use finite timeouts and `finally` cleanup to avoid hanging the test suite.
- Avoid silent rejection policies for work requiring confirmation; design backpressure at the intake boundary.
- The `Future`, `ExecutorService`, `ThreadPoolExecutor`, `CountDownLatch`, and `AtomicInteger` APIs date back to Java 5 and remain valuable on modern JDKs.
