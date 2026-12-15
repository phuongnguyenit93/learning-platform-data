# Executors.newWorkStealingPool in Java — Work Stealing Mechanism and Usage

## 1. Introduction

When there are many independent tasks or computations that can be split into subtasks, a Java program needs a way to dispatch work to multiple workers rather than creating a `Thread` for each job. **Executors.newWorkStealingPool()** is a factory method in `java.util.concurrent.Executors`, introduced in Java 8 and **still supported on modern JDKs**. It returns an **ExecutorService** with a **work stealing** mechanism — an idle worker can take queued work from another worker's queue.

This lesson belongs to the **Fork/Join** topic and presents only currently applicable APIs. The standalone programs use Java 17+, compiled with **javac --release 17**, with verified stdout. You will learn:

1. The two overloads `newWorkStealingPool()` and `newWorkStealingPool(int parallelism)`.
2. The goal of work stealing and its relationship to `ForkJoinPool`.
3. Why **parallelism is a target level, not a hard count of Thread objects**.
4. Why the pool **does not guarantee execution order** of tasks.
5. How to use `submit`, `execute`, `invokeAll`, `CompletionService`, and `Future.get`.
6. How to split a computation yourself using `RecursiveTask`, `fork`, and `join`.
7. Lifecycle `shutdown`/`awaitTermination`, exceptions, cancellation, and blocking issues.
8. Comparisons with fixed thread pools, `commonPool`, and virtual-thread executors.
9. Multithreaded result correctness, context propagation, and latch-based testing.
10. When to choose and when not to choose a work-stealing executor.

## 2. How Does Work Stealing Work?

A worker may create or receive multiple tasks. If another worker has finished its own work, it does not necessarily sit idle while the first worker still has a long queue. **Work stealing** allows an idle worker to find and take executable work from another worker, helping balance load when branches have uneven sizes.

~~~text
Large task split into smaller subtasks

  Worker A: [A1][A2][A3][A4]     Worker B: [B1]
              |                          |
             run A1                     run B1
              |                          |
             A2,A3,A4 left         B runs out of work
              |                          |
              +-------- steal A4 <-------+
              |                          |
             A2,A3                  process A4

Goal: idle workers help process pending work.
~~~

The diagram is a **conceptual model**, not a contract on queue counts, ordering, or which specific task is stolen. Javadoc does not promise that a task always runs on the same worker, nor does it promise FIFO ordering among submitted tasks.

**Work stealing does not automatically split a large `Callable`.** If you submit a `Callable` containing a loop running a million calculations without creating subtasks, it remains a single task. To have multiple cores participate in the **same problem**, the algorithm must decompose the work (`RecursiveTask`, parallel decomposition, or an equivalent tool) and pick an appropriate split threshold.

The mechanism helps with divide-and-conquer, many short tasks, and uneven loads; however, it does not turn blocking workloads, ordered transactions, or exclusive-resource access into efficient parallel execution.

## 3. Two Ways to Create the Pool

### Without Passing Parallelism

~~~java
// Code snippet; requires import java.util.concurrent.*.
ExecutorService pool = Executors.newWorkStealingPool();
~~~

This overload picks the **number of available processors** as the **target parallelism level**. The processor count seen by the JVM can depend on container quotas or runtime configuration, and does not necessarily equal the host's physical core count.

### Passing a Target Parallelism Level

~~~java
// Code snippet.
ExecutorService pool = Executors.newWorkStealingPool(4);
~~~

According to Javadoc:

- `parallelism` must be greater than 0; `0` or negative values throw **IllegalArgumentException**.
- `parallelism` is the **target parallelism level**, i.e., the desired processing participation level.
- Internal workers and threads may be created, parked, or adjusted dynamically. **Actual thread count is not a constant equal to this parameter**.
- A work-stealing pool may use multiple queues to reduce contention.
- **No guarantees are made about the execution order of submitted tasks.**
- Target parallelism **is not a hard quota** on total concurrent tasks when thread compensation applies; nor does it replace `Semaphore`/connection pools/rate limiters when resource limits are needed.

Creating a pool with `parallelism=1` is valid, but with only one worker processing CPU work, you cannot expect multiple CPU calculations to run truly in parallel just because of the name "work stealing."

**Class relationship:** The factory method returns **ExecutorService**. Common JDKs use **ForkJoinPool** underneath; if you only need `submit`/`get`/`shutdown`, code to the interface. Do not blindly cast to `ForkJoinPool` to use specific APIs. If internal metrics like `getStealCount` must be inspected, check `instanceof` and treat those metrics as observability/tuning data rather than transactional facts.

`ForkJoinPool.commonPool()` is the JVM-wide shared pool; a pool created via `newWorkStealingPool` is **a private pool** whose lifecycle must be managed. Do not assume shutting down a private pool shuts down the common pool or vice versa.
## 4. `ExecutorService` API: `submit`, `execute`, `invokeAll`

A work-stealing pool still provides the `ExecutorService` contract, so applications do not need to write a custom task-submission protocol.

| Method | Result | Notes |
|---|---|---|
| `execute(Runnable)` | `void` | Submits work without returning a `Future` directly |
| `submit(Runnable)` | `Future<?>` | Can await completion/cancel and observe errors via `Future` |
| `submit(Callable<T>)` | `Future<T>` | Retrieves value `T` upon completion |
| `invokeAll(Collection<Callable<T>>)` | `List<Future<T>>` | Waits for all; `Future` list matches input iterator order |
| `invokeAny(Collection<Callable<T>>)` | `T` | Returns one successful result; other tasks may be cancelled |
| `Future.get()` | `T` or exception | Waits for a task; may block the caller |
| `Future.get(timeout, unit)` | `T` or `TimeoutException` | Timeout on **waiting**, does not guarantee stopping the work |
| `shutdown()` | `void` | Rejects new tasks, lets already-accepted tasks continue running |
| `shutdownNow()` | `List<Runnable>` | Attempts to prevent waiting tasks and interrupt running ones, **best effort** |
| `awaitTermination(timeout, unit)` | `boolean` | Waits for pool termination after `shutdown` |

Do not confuse **the order of `Future`s in the `List`** with **the order workers execute tasks**. If you submit 1, 2, 3 and read `Future.get` in order 1, 2, 3, you only fix result positions — that does not prove task 1 ran before task 2.

### Order Is Not Guaranteed

The Javadoc for `newWorkStealingPool` explicitly states: "A work-stealing pool makes no guarantees about the order in which submitted tasks are executed." Therefore:

- Do not use this pool as a substitute for a strict FIFO queue.
- Do not assume an earlier-submitted task always starts or finishes earlier.
- If business ordering is required, express explicit dependencies (`CompletableFuture` chains), use a serial executor design, or use a queue system with ordering semantics.
- If output results must appear in a stable order, **map results by ID/index**, or sort after tasks complete.
- Do not turn thread names or log order from one run into a mandatory test assertion.

### Why Not Call `Future.get` Immediately After Each `submit`?

If you submit a task and immediately call `get` before submitting the next one, the caller can make submission **nearly sequential**:

~~~java
// ANTI-PATTERN: easily defeats parallel execution.
for (int i = 1; i <= 5; i++) {
    int result = pool.submit(() -> doWork()).get();
    consume(result);
}
~~~

`doWork`/`consume` are merely illustrative functions. Better practice is typically to **submit all independent tasks first**, then collect the `Future`s. This allows workers to execute different pieces of work concurrently when resources allow.

## 5. Complete Java Example 1 — Submitting Multiple `Callable`s and Collecting Results

Create **`WorkStealingBasicsDemo.java`**:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class WorkStealingBasicsDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newWorkStealingPool(3);
        try {
            List<Future<Integer>> futures = new ArrayList<>();
            for (int i = 1; i <= 5; i++) {
                final int number = i;
                futures.add(pool.submit(() -> number * number));
            }

            List<Integer> values = new ArrayList<>();
            for (Future<Integer> future : futures) {
                values.add(future.get());
            }
            int total = values.stream().mapToInt(Integer::intValue).sum();
            System.out.println("results=" + values);
            System.out.println("sum=" + total);
        } finally {
            pool.shutdown();
            System.out.println("shutdown=" + pool.isShutdown());
            System.out.println("terminated="
                    + pool.awaitTermination(10, TimeUnit.SECONDS));
        }
    }
}
~~~

Run:

~~~text
javac --release 17 WorkStealingBasicsDemo.java
java WorkStealingBasicsDemo
~~~

Stdout:

~~~text
results=[1, 4, 9, 16, 25]
sum=55
shutdown=true
terminated=true
~~~

**Part-by-part breakdown:**

1. The pool has target `parallelism=3`; 5 `Callable`s computing squares are submitted in sequence.
2. The `Future` list is stored in **submission code order**, regardless of which worker runs which task.
3. Iterating `Future`s and calling `get` produces ordered `[1,4,9,16,25]`, even though the scheduler promises no execution order.
4. Waiting for all `Future`s to finish before summing gives `55`, without guessing with `sleep`.
5. `finally` calls `shutdown` and `awaitTermination` to close the privately created pool. Printing `true` means the pool actually terminated within the timeout on the test run.

### Does the Parallelism Parameter Cap Execution?

In the example, `target=3`, yet it does not print "thread count = 3." What needs testing is **all 5 tasks complete and results are correct**. A thread pool can manage varying thread counts over time. If an application needs a hard quota, enforce work/permit limits outside target parallelism.

## 6. How to Prove Two Tasks Are Active at the Same Time?

Using `Thread.sleep` and inspecting thread counts is usually unreliable. **`CountDownLatch`** lets two workers signal they have entered processing, wait for `main` to confirm, and only then proceed. With both tasks waiting on the release latch, we know both tasks started before reading `active`.

Rules:

1. Increment `AtomicInteger active` upon entering the lambda; update `peak`.
2. Signal `started` to `main` and wait on `release`.
3. `main` waits for both `started` signals, reads `active`/`peak` before releasing.
4. `main` releases and calls `Future.get()` on both tasks.
5. `finally` always releases the latch so workers are not held indefinitely on exception.

This tests **concurrent state at a control point**, not a speed benchmark, and does not depend on specific CPU scheduling of computations.
## 7. Complete Java Example 2 — Two Concurrent Tasks Using a Latch

Create **`ConcurrentTasksDemo.java`**:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentTasksDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newWorkStealingPool(2);
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Callable<String> first = () -> {
            int current = active.incrementAndGet();
            peak.accumulateAndGet(current, Math::max);
            started.countDown();
            try {
                release.await();
                return "alpha";
            } finally {
                active.decrementAndGet();
            }
        };
        Callable<String> second = () -> {
            int current = active.incrementAndGet();
            peak.accumulateAndGet(current, Math::max);
            started.countDown();
            try {
                release.await();
                return "beta";
            } finally {
                active.decrementAndGet();
            }
        };

        try {
            Future<String> a = pool.submit(first);
            Future<String> b = pool.submit(second);
            if (!started.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Tasks did not start");
            }
            System.out.println("activeBeforeRelease=" + active.get());
            System.out.println("peak=" + peak.get());
            release.countDown();
            System.out.println("results=" + a.get() + "," + b.get());
            System.out.println("activeAfter=" + active.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 ConcurrentTasksDemo.java
java ConcurrentTasksDemo
~~~

Verified stdout on JDK 17:

~~~text
activeBeforeRelease=2
peak=2
results=alpha,beta
activeAfter=0
~~~

**Explanation:**

- Pool `target=2`, `main` submits two `Callable`s. Each increments `active`, signals `started`, and waits.
- `main` prints `active` only after both tasks have signaled `started`; at that moment `active=2` and `peak=2`.
- After `release`, both tasks finish, and `Future.get` is read in order `a` then `b`: `alpha,beta` **does not promise `alpha` ran before `beta`**.
- `activeAfter=0` because both tasks finished and executed their `finally` blocks decrementing `active`.
- If the environment fails to start both tasks within 30 seconds, the demo throws an explicit error rather than waiting forever.
- This is a concurrency test, **not a CPU speedup measurement**. Two tasks existing/waiting concurrently does not prove they use CPUs on the exact same machine cycle.

## 8. Fork/Join: Splitting the Problem Yourself to Exploit Work Stealing

For summing `1..N`, a long independent loop can be split into two halves. **`RecursiveTask<V>`** allows a task to return a value `V`, executed by the Fork/Join mechanism.

Common algorithm:

~~~text
RangeSum(1..10000)
        |
     split in half
        |
        +-------- RangeSum(1..5000)
        |
        +-------- RangeSum(5001..10000)
                       |
                 keep splitting
                       |
                branch small enough
                       |
                 sum sequentially
                       |
                 join branches
~~~

At each `compute`:

1. If the element count is below the threshold, compute sequentially and return the result.
2. If still large, create two `RecursiveTask`s representing the left/right halves.
3. **`fork` one branch**, and compute the other branch directly on the current worker.
4. **`join` the forked branch** and add the results.

The **fork one, compute one, join** strategy reduces overhead compared to forking both branches and merely waiting. Still, there is no guarantee every branch runs on a different worker. Idle workers may steal a subtask depending on load conditions.

### Choosing a Task Split Threshold

**Too small a threshold** generates countless tiny tasks, wasting overhead on object creation and queue/scheduling/join operations. **Too large a threshold** produces too few branches for parallel execution and loses load balancing. The right threshold depends on per-item work cost, data, cache, core count, and workload; there is no single universal optimum. The example uses `1,000` elements for readability, **not as a benchmarked optimal threshold**.

### Using `RecursiveTask` in a Pool Created by `newWorkStealingPool`

Because the factory API returns `ExecutorService`, the program below submits a `Callable`. The `Callable` runs on a pool worker and calls **`RangeSum.invoke()`**. In JDK 17's `ForkJoinPool` implementation, forked branches execute within the current pool. Avoid casting `ExecutorService` to `ForkJoinPool` unnecessarily.

If a specialized program needs `ForkJoinPool` APIs such as `invoke(ForkJoinTask)`, it can declare **`new ForkJoinPool(target)`** directly so the implementation dependency is explicit. With the `newWorkStealingPool` factory, stick to the `ExecutorService` contract whenever possible.

## 9. Complete Java Example 3 — Divide and Conquer with `RecursiveTask`

Create **`RecursiveRangeSumDemo.java`**:

~~~java
import java.util.concurrent.*;

public class RecursiveRangeSumDemo {
    static final class RangeSum extends RecursiveTask<Long> {
        private final int first;
        private final int last;

        RangeSum(int first, int last) {
            this.first = first;
            this.last = last;
        }

        @Override
        protected Long compute() {
            if (last - first < 1000) {
                long sum = 0;
                for (int n = first; n <= last; n++) {
                    sum += n;
                }
                return sum;
            }
            int middle = first + (last - first) / 2;
            RangeSum left = new RangeSum(first, middle);
            RangeSum right = new RangeSum(middle + 1, last);
            left.fork();
            long rightTotal = right.compute();
            return left.join() + rightTotal;
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newWorkStealingPool(4);
        try {
            Future<Long> total = pool.submit(
                    () -> new RangeSum(1, 10_000).invoke());
            System.out.println("sum1to10000=" + total.get());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Pool did not terminate");
            }
        }
    }
}
~~~

Run:

~~~text
javac --release 17 RecursiveRangeSumDemo.java
java RecursiveRangeSumDemo
~~~

Stdout:

~~~text
sum1to10000=50005000
~~~

**Proper reading:** The sum `1 + ... + 10,000` is `10,000 × 10,001 / 2 = 50,005,000`. The computation is split across `RecursiveTask`s; which worker executes which branch is not printed because scheduling is not fixed. Do not use this result to claim fork/join is faster than a 10,000-element loop: for small data, fork/join overhead can make it **slower than sequential**.

### When Not to Split into `RecursiveTask`?

- The task is a synchronous I/O call that cannot be split into independent work.
- Per-subtask cost is much smaller than scheduling overhead.
- Subtasks must update a shared mutable object under a coarse lock, serializing execution anyway.
- The algorithm has no clear join relationship or has order-dependent side effects.
- There is a risk of each task waiting on another task in the same pool via `Future.get`, causing poor liveness.
## 10. Collecting Results: Submission Order vs. Completion Order

For independent tasks with varying execution times, you may want to read results **in input order** or **as soon as each task completes**. These are two different contracts.

### `invokeAll` Returns a `Future` List in Input Order

~~~java
// Code snippet; jobs is List<Callable<String>>.
List<Future<String>> futures = pool.invokeAll(jobs);
for (Future<String> future : futures) {
    System.out.println(future.get());
}
~~~

`invokeAll` waits for all tasks to complete, and each `Future` in the returned list corresponds to the input collection's iterator order. That **does not** mean tasks executed in that order. When a task throws an error, its `Future` finishes exceptionally and `get` throws `ExecutionException`.

### `ExecutorCompletionService` Returns in Completion Order

~~~java
// Code snippet; imports java.util.concurrent.*.
CompletionService<Integer> results =
        new ExecutorCompletionService<>(pool);
results.submit(() -> 10);
Future<Integer> firstCompleted = results.take();
~~~

`take()` waits for a **completed** `Future`. If multiple tasks finish before the consumer polls, retrieval order reflects the completion queue, not the submission list. **Do not assume `firstCompleted` is the first submitted task**, nor use completion order as a stable business ordering.

If you want both early processing and ordered reporting, attach an **ID/input index** to each result and sort or populate an index-keyed map after completion. Sorting makes output deterministic without altering pool scheduling.

## 11. Complete Java Example 4 — `invokeAll` and `CompletionService`

Create **`InvokeAllResultsDemo.java`**:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class InvokeAllResultsDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newWorkStealingPool(3);
        try {
            List<Callable<String>> jobs = List.of(
                    () -> "task-A",
                    () -> "task-B",
                    () -> "task-C"
            );
            List<Future<String>> futures = pool.invokeAll(jobs);
            List<String> results = new ArrayList<>();
            for (Future<String> future : futures) {
                results.add(future.get());
            }
            System.out.println("submissionMappedResults=" + results);

            CompletionService<Integer> completion =
                    new ExecutorCompletionService<>(pool);
            for (int n : new int[]{5, 2, 8}) {
                final int value = n;
                completion.submit(() -> value * 10);
            }
            List<Integer> completed = new ArrayList<>();
            for (int i = 0; i < 3; i++) {
                completed.add(completion.take().get());
            }
            Collections.sort(completed);
            System.out.println("sortedCompleted=" + completed);
        } finally {
            pool.shutdown();
            pool.awaitTermination(10, TimeUnit.SECONDS);
        }
    }
}
~~~

Run:

~~~text
javac --release 17 InvokeAllResultsDemo.java
java InvokeAllResultsDemo
~~~

Stdout:

~~~text
submissionMappedResults=[task-A, task-B, task-C]
sortedCompleted=[20, 50, 80]
~~~

Explanation:

1. `invokeAll` guarantees the `Future` list matches the order of `jobs`, so output is ordered `A,B,C`.
2. `CompletionService` collects three values via `take` in actual completion order, then the code **sorts** them before printing, making `[20,50,80]` deterministic.
3. Without sorting, the printed list order may differ across runs. That is **valid behavior**, not a bug.
4. The `Callable`s are small and have no order-dependent side effects.
5. `finally` closes the pool rather than relying on daemon workers vanishing on their own.

### Is `invokeAny` Guaranteed to Be the "First Submitted Task"?

No. `invokeAny` returns one successful result from among the tasks. Which one wins can depend on completion timing. If you need the result from the task with **highest business priority** or **lowest index**, do not use `invokeAny` instead of comparing results.

## 12. Exceptional Completion: `Future.get` and `RejectedExecutionException`

Concurrent tasks can throw exceptions. With **`submit(Callable<T>)`**, the exception is captured in the `Future`. Calling **`get()`** delivers **`ExecutionException`** to the caller, with the original cause in **`getCause()`**.

~~~java
// Code snippet: a Callable throws IllegalStateException.
Future<String> failure = pool.submit(() -> {
    throw new IllegalStateException("bad input");
});
try {
    failure.get();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    // Log/handle cause per policy.
}
~~~

Once the pool is **shut down**, it accepts no new tasks. Calling `submit` typically throws **`RejectedExecutionException`**. If the system uses custom rejection policies or hits saturation, rejections under insufficient resources must also be handled.

### Does One Task Failing Completely Stop the Pool?

Do not assume so. A `Callable`'s exception becomes an exceptional completion on its `Future`; the pool can continue executing other tasks. Applications must call `get`/inspect errors on every important `Future` and decide on retry, fail-fast, or partial success. Never discard a `Future` assuming its exception will surface automatically on `main`.

### Timeouts Do Not Automatically Kill Work

`Future.get(1, SECONDS)` can throw `TimeoutException` when the caller waits too long. It does not prove the underlying task has stopped. `Future.cancel(true)` requests cancellation and may send an interrupt per implementation, though a task might not respond to interruption. Design timeouts at the I/O layer, cooperative cancellation, and resource cleanup. Do not use `shutdownNow` as a guarantee of forcibly halting every `Runnable`.

## 13. Complete Java Example 5 — Error Handling and Pool Shutdown

Create **`FailureAndLifecycleDemo.java`**:

~~~java
import java.util.concurrent.*;

public class FailureAndLifecycleDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newWorkStealingPool(2);
        try {
            Future<String> good = pool.submit(() -> "ok");
            Future<String> bad = pool.submit(() -> {
                throw new IllegalStateException("failed");
            });
            System.out.println("good=" + good.get());
            try {
                bad.get();
            } catch (ExecutionException expected) {
                System.out.println("errorType="
                        + expected.getCause().getClass().getSimpleName());
            }
        } finally {
            pool.shutdown();
        }
        try {
            pool.submit(() -> 99);
        } catch (RejectedExecutionException expected) {
            System.out.println("submitAfterShutdown=RejectedExecutionException");
        }
        System.out.println("terminated="
                + pool.awaitTermination(10, TimeUnit.SECONDS));
    }
}
~~~

Run:

~~~text
javac --release 17 FailureAndLifecycleDemo.java
java FailureAndLifecycleDemo
~~~

Stdout:

~~~text
good=ok
errorType=IllegalStateException
submitAfterShutdown=RejectedExecutionException
terminated=true
~~~

**Result:** One failing task does not erase the `good` task's result; the error is retrieved via `Future.get`. After `shutdown`, the pool rejects new submissions. The program calls `awaitTermination` to wait for termination, avoiding resource leaks. This is a demo with finite tasks; in production, timeouts, escalation, logging, and handling when `awaitTermination` returns `false` may be needed.

### Standard Shutdown Strategy

1. Stop accepting new work with `shutdown()`.
2. Call `awaitTermination` with a reasonable timeout.
3. If timed out and business rules allow, call `shutdownNow()` to request cancellation of queued/running tasks.
4. Restore the interrupted flag if the current thread catches `InterruptedException`.
5. Track unfinished `Future`s/work so business data is not silently lost.

**JDK note:** `ExecutorService.close()` is a modern API in newer JDKs, but to keep examples compiling on Java 17, this article uses `shutdown`/`awaitTermination`. Do not put `close()` in demos labeled Java 17.
## 14. `CompletableFuture` and Choosing the Right Executor

`CompletableFuture` provides overloads **`supplyAsync(Supplier<T>, Executor)`** and **`runAsync(Runnable, Executor)`**. If you want a pipeline to use a **private pool** you created, you must pass that pool wherever needed:

~~~java
// Code snippet: compute data on a managed pool.
ExecutorService pool = Executors.newWorkStealingPool(4);
CompletableFuture<Integer> calculated =
        CompletableFuture.supplyAsync(() -> 21 * 2, pool);
~~~

If the `Executor` argument is omitted, **`CompletableFuture.supplyAsync(...)`** generally uses the default async execution facility; for standard `CompletableFuture`, that is **`ForkJoinPool.commonPool()`** (or a fallback thread when the common pool does not support parallelism of at least 2). It **does not automatically find a pool** created by `newWorkStealingPool` on another line.

Likewise, **`thenApply(...)`** does not create a scheduling boundary and may run on the upstream completing thread or another completing caller thread. If the next stage must run on a workload-specific executor, use **`thenApplyAsync(fn, pool)`** or the corresponding `Async` method taking an `Executor`.

### `ThreadLocal` Does Not Propagate Automatically Across Pools

Information placed in the caller's `ThreadLocal` — logging MDC, trace ID, tenant ID, principal, or transaction context — **does not automatically travel with a `Runnable`/`Callable`** sent to a worker:

~~~java
// Illustrative snippet:
ThreadLocal<String> trace = new ThreadLocal<>();
trace.set("request-17");

Future<String> value = pool.submit(() -> trace.get());
// Worker typically sees null unless context is set explicitly.
~~~

**Prefer** passing business context as parameters or an immutable record explicitly captured in the lambda. If a framework genuinely needs MDC/`ThreadLocal`, use the framework's propagation mechanism or snapshot/restore values inside `try`/`finally`; never allow prior request data to leak on reused workers.

Do not arbitrarily copy thread-bound transaction or security contexts via a `ThreadLocal`: they carry lifecycle, resource, and access-control bindings.

## 15. Complete Java Example 6 — `CompletableFuture` and Request Context

Create **`FutureContextDemo.java`**:

~~~java
import java.util.concurrent.*;

public class FutureContextDemo {
    private static final ThreadLocal<String> TRACE = new ThreadLocal<>();

    public static void main(String[] args) {
        ExecutorService pool = Executors.newWorkStealingPool(2);
        try {
            TRACE.set("request-17");
            String captured = TRACE.get();

            CompletableFuture<String> without =
                    CompletableFuture.supplyAsync(
                            () -> String.valueOf(TRACE.get()), pool);
            CompletableFuture<String> with =
                    CompletableFuture.supplyAsync(
                            () -> captured + ":done", pool);

            System.out.println("mainTrace=" + TRACE.get());
            System.out.println("workerTrace=" + without.join());
            System.out.println("explicitContext=" + with.join());
        } finally {
            TRACE.remove();
            pool.shutdown();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 FutureContextDemo.java
java FutureContextDemo
~~~

Stdout:

~~~text
mainTrace=request-17
workerTrace=null
explicitContext=request-17:done
~~~

**Analysis:**

1. `main` has `TRACE=request-17`.
2. Async tasks are dispatched to workers via a private pool. Plain `ThreadLocal` on workers does not inherit `main`'s value, so `workerTrace=null`.
3. The code captures the immutable `captured` string in `main` and uses it explicitly in the lambda, giving `explicitContext=request-17:done`.
4. In `finally`, `main`'s `ThreadLocal` is removed and the pool is shut down.
5. The demo does not rely on worker names, execution order of the two futures, or exact worker counts; it verifies context semantics.

**Warning:** If context holds sensitive information, capture only the minimum required values and ensure proper access control and lifetime. This example shows only a simple trace ID, **not a recipe for copying security/session/transaction contexts**.

## 16. Is a Work-Stealing Pool Suitable for Blocking I/O?

The `ForkJoinPool` mechanism is optimized for tasks that compute, branch, and join in a structured way. If many tasks perform **unmanaged blocking I/O** like synchronous JDBC, socket reads, or long lock waits, workers can become occupied and leave too few workers to process other tasks.

`ForkJoinPool` Javadoc states that the pool may try to maintain target parallelism by adding workers in certain join/managed-blocking cases, **but does not guarantee adjustment for unmanaged blocking I/O or synchronization**.

### `ForkJoinPool.ManagedBlocker`

The **`ForkJoinPool.managedBlock(ManagedBlocker)`** API lets you describe a blocking operation so the pool can recognize it and compensate with workers in some situations. It does not turn I/O non-blocking, nor does it provide backpressure, timeouts, or a guarantee that new workers can always be created.

If using `ManagedBlocker`, properly implement **`isReleasable()`** and **`block()`**, handle `InterruptedException`, and test liveness; do not add it to a simple program merely because the pool is backed by `ForkJoinPool`.

### Wait Cycles Can Cause Starvation

An anti-pattern:

~~~java
// ANTI-PATTERN: a worker in a small pool waits for another task
// that must also be submitted to the same pool.
Future<Integer> outer = pool.submit(() -> {
    Future<Integer> inner = pool.submit(() -> 42);
    return inner.get(); // Liveness risk when workers are scarce.
});
~~~

This example only illustrates the risk and is **not meant to run as a standalone program**. Within the same pool, some nested waits may be accommodated, yet you must not rely on worker compensation to resolve every wait cycle created by the application. A chain of tasks mixing blocking I/O and `Future` waits can lead to thread starvation or deadlock depending on conditions.

**Solution:** Use structured `ForkJoinTask.fork`/`join` for divide-and-conquer problems, or `CompletableFuture.thenCompose` for asynchronous dependencies. Route blocking workloads to an appropriately managed executor (such as a bounded I/O pool or a virtual-thread executor on JDK 21+ when suitable), while setting connection limits, timeouts, and cancellation.

## 17. Choosing Between Executor Types

| Executor | Characteristics | Consider When | Does Not Automatically Guarantee |
|---|---|---|---|
| `newWorkStealingPool(n)` | Work stealing, target parallelism | Many CPU tasks or uneven fork/join | FIFO, fixed thread count |
| `newFixedThreadPool(n)` | Active workers bounded by config, shared queue | Wanting a predictable worker model for simple tasks | Bounded queue (default factory uses an unbounded queue) |
| `ForkJoinPool.commonPool()` | JVM-wide shared pool | Many small computations where shared resources are acceptable | Workload isolation or separate lifecycle |
| `newSingleThreadExecutor()` | Sequential execution, one active worker | Avoiding concurrent mutations, serial queue processing | Parallel throughput |
| `newVirtualThreadPerTaskExecutor()` (Java 21+) | Virtual thread per task, especially useful for suitable blocking I/O | High-concurrency blocking code | Bounding in-flight tasks or limiting DB connections |
| `newScheduledThreadPool(n)` | Delayed/periodic task scheduling | Timers, delayed retries, periodic jobs | Replacing work stealing for CPU fork/join |

**Version note:** Virtual threads were standardized in Java 21; the Java 17 examples here do not use them. No single executor fits every system. Choose `ForkJoinPool` directly when advanced parameter control/monitoring is needed; choose `ThreadPoolExecutor` when bounded queues and specific rejection policies are required.

### Daemon Threads Do Not Replace Shutdown

Current `ForkJoinPool` Javadoc notes that workers created by the pool are **daemon** threads. Therefore, programs must not rely on daemon workers to keep the JVM alive after `main` exits. Even so, you **still must manage lifecycle** and wait for important tasks rather than treating daemon status as resource cleanup replacing `shutdown`/`awaitTermination`.

### Do Not Use Work Stealing When Strict Ordering Is Required

If an event-processing system must write in order 1, 2, 3 to preserve business integrity, a work-stealing pool is not an ordering tool. Use a queue with an ordering contract, key-based partitioning, a serial executor, or explicit dependency chaining. Do not try to work around ordering with `sleep` or thread names.
## 18. Common Mistakes to Avoid

### 18.1. Assuming `newWorkStealingPool` Automatically Splits Every `Callable`

**False.** If a `Callable` is one large computation that creates no subtasks, a single worker may have to run the whole thing. Work stealing distributes **existing tasks**; it does not turn a sequential loop into a parallel algorithm.

### 18.2. Assuming `parallelism=n` Means an Immutable Pool of Exactly `n` Threads

**False.** It is a target parallelism level; actual thread counts vary and worker compensation may spawn extra threads. Do not use this parameter as a hard capacity cap for DB connections or concurrent requests.

### 18.3. Assuming Tasks Submitted in Order Run in Order

**False.** Javadoc states execution order is not guaranteed. Result ordering from `List<Future>` or `invokeAll` only reflects how the **caller collects results**.

### 18.4. Calling `Future.get` After Every `submit`

When the caller waits for the previous task to finish before submitting the next, submission is serialized, limiting parallelism. For independent tasks, submit as a batch and collect results as needed.

### 18.5. Thinking Fork/Join Is Always Faster Than a Sequential For-Loop

**False.** Creating, scheduling, and joining subtasks adds overhead. With small inputs or overly light tasks, a sequential algorithm can be faster. Benchmark at realistic scale and verify correctness first.

### 18.6. Forking Too Many Tiny Subtasks

Too low a threshold causes task explosion, creating allocation and scheduling overhead. Choose a threshold backed by workload analysis and performance measurement.

### 18.7. Joining/Getting Other Tasks in a Small-Worker Pool Without Checking Liveness

Nested blocking can starve workers or deadlock. Use `ForkJoinTask.fork`/`join` as designed or non-blocking composition, and manage resources.

### 18.8. Putting All Blocking I/O onto a Work-Stealing Pool

There is no guarantee of worker compensation for arbitrary blocking I/O. Use an I/O-dedicated pool, JDK 21+ virtual threads, or async I/O as appropriate, along with timeouts, backpressure, and resource caps.

### 18.9. Believing `shutdownNow` Stops Every `Runnable` Instantly

It is **best-effort** only. Tasks may ignore interrupts or remain stuck in unresponsive I/O. Cooperative cancellation and cleanup mechanisms are required.

### 18.10. Forgetting to Close Private Pools

A pool created by `newWorkStealingPool` is not the shared `commonPool` managed across the JVM lifecycle. `shutdown`, `awaitTermination`, or resource-owner management is needed; daemon workers do not guarantee important tasks finish before JVM exit.

### 18.11. Assuming `Future.get(timeout)` Cancels the Task on Expiry

A timeout ends only the **caller's wait**, without guaranteeing the computation stopped. If cancellation is needed, call `cancel` per policy and manage cleanup.

### 18.12. Discarding `Future`s Without Handling Exceptions

`Callable`s can fail and store exceptions in the `Future`. Failing to call `get` or monitor outcomes lets business errors go unnoticed.

### 18.13. Passing `ThreadLocal`/MDC Implicitly to Workers

Workers typically lack the caller's context; thread reuse across the pool can pollute context. Pass immutable context or use proper framework propagation with `finally` restore/clear.

### 18.14. Synchronizing Entire Tasks Under One Coarse Lock

Many tasks running across threads yet waiting on one lock execute nearly sequentially. Inspect **data and lock** contention, not just worker counts.

### 18.15. Using `commonPool` While Thinking It Is Your Newly Created Pool

Calling `CompletableFuture.supplyAsync` without passing an `Executor` will not automatically discover a pool you created elsewhere. Pass the pool explicitly at boundaries requiring isolation.

### 18.16. Relying on `getStealCount` as a Transaction Counter

`ForkJoinPool` metrics serve tuning and observability, not business ledgers. A `getStealCount` of 0 does not prove the pool did no useful work, and counts can change between reads.

### 18.17. Using `Thread.sleep` to Test Execution Order

The scheduler does not promise a task starts after exactly N milliseconds. Use `CountDownLatch`, `Future`, or deterministic synchronization points; assert only guaranteed outcomes.

### 18.18. Forgetting CPU Quotas and Target Parallelism Differ Across Environments

Available processors inside containers/VMs may differ from a laptop. Tuning solely on a dev machine does not guarantee similar throughput in production.

### 18.19. Using a Work-Stealing Pool to Guard Scarce Resources

Parallelism is not a system-wide quota. Use `Semaphore`, bounded connection pools, rate limiters, bounded queues, or backpressure per business constraints.

### 18.20. Relying on Internal `Thread`/`ForkJoinPool` Details When Contract Returns `ExecutorService`

The factory promises a work-stealing `ExecutorService`. On JDKs backed by `ForkJoinPool` you can introspect, but do not cast blindly without checking; program to the interface when only lifecycle and `Future` are needed.

## 19. Production Readiness Checklist for `newWorkStealingPool`

1. Is the work primarily CPU-bound and splittable, or blocking I/O?
2. Are there truly independent subtasks or `ForkJoinTask` fork/join structures?
3. Is target parallelism derived from available processors or explicitly configured?
4. Is it understood that parallelism is not a hard cap on total threads/connections?
5. Have dependencies on task execution order been avoided?
6. Are keys/indices attached to return ordered results when needed?
7. Is sequential submit-then-get per task avoided?
8. Is there a sensible threshold if using `RecursiveTask`?
9. Have `join/get` calls blocking workers needed to run the awaited work been avoided?
10. If using `CompletableFuture`, is the `Executor` passed to `supplyAsync`/`thenApplyAsync` at the right boundaries?
11. Are request/trace/tenant contexts passed explicitly and `ThreadLocal`s cleaned up properly?
12. Are high-cardinality/unbounded user-driven task submissions guarded against?
13. Are queue wait, throughput, task latency, memory, and worker saturation monitored?
14. Are timeouts/cancellation and failed-task handling defined?
15. Are `shutdown`/`awaitTermination` tied to service/container lifecycle?
16. Have tests been run under JDK versions and CPU quotas close to production?
17. If monitoring `ForkJoinPool`, is it understood that counts are estimates and implementation-dependent?
18. If strict FIFO, rate limiting, or blocking-heavy work is needed, was a more suitable executor/primitive chosen?

## 20. Measuring Performance Properly

There is no guarantee `newWorkStealingPool` is always faster than `newFixedThreadPool`. Benchmarks should accurately reflect the workload:

- **Many independent tasks:** task count, task size, and processing-time skew.
- **Divide-and-conquer:** split threshold, branch count, data size, and join overhead.
- **Read/write contention:** shared-state access, synchronization, atomic updates, and cache effects.
- **Hardware resources:** real cores, container quotas, OS, JDK, warmup/JIT, and GC.
- **Pool reuse:** do not include per-request pool creation cost if production reuses the pool.
- **End-to-end latency:** measure queue wait, processing, and completion; not just time inside `Callable`.
- **Saturation:** test load exceeding processing capacity and behavior under overload.
- **Proper tooling:** use JMH for microbenchmarks with suitable CPU measurement, warmups, forks, and dead-code-elimination avoidance.

Never claim "X times faster" without measuring. Parallel execution helps when there is **enough independent work and resources**; for small tasks, splitting and joining overhead can make it slower.

## 21. Self-Check Exercises

**Q1.** What parameter does `newWorkStealingPool()` use by default?

*Answer:* Available processor count as target parallelism, not a hard worker-thread cap.

**Q2.** Is `newWorkStealingPool(0)` valid?

*Answer:* No. Parallelism must be greater than 0, otherwise `IllegalArgumentException` is thrown.

**Q3.** Does the pool guarantee tasks run in submission order?

*Answer:* No. A work-stealing pool makes no promises about execution order.

**Q4.** Why can `List<Future>` print `A,B,C` even if tasks finish in order `C,A,B`?

*Answer:* Because the caller calls `Future.get` at fixed positions in the `Future` list rather than printing in completion order.

**Q5.** Does work stealing automatically split a large `Callable`?

*Answer:* No. The program must create subtasks itself or use an algorithm supporting work decomposition.

**Q6.** How does `RecursiveTask` typically use `fork` and `join`?

*Answer:* Split the problem, fork one branch, compute the other branch, and join to combine; stop splitting at a suitable threshold.

**Q7.** Does `CompletionService.take` retrieve the first submitted task?

*Answer:* No. It takes the `Future` of completed tasks from the queue in the order completions arrive.

**Q8.** Does `newWorkStealingPool` share the same object as `ForkJoinPool.commonPool`?

*Answer:* No. It creates a private pool whose lifecycle is owned by the application.

**Q9.** Why can heavy blocking I/O starve workers?

*Answer:* Workers wait on I/O instead of computing other tasks; worker compensation is not guaranteed for arbitrary unmanaged blocking.

**Q10.** Does `CompletableFuture.supplyAsync()` without an `Executor` automatically select an application's private pool?

*Answer:* No. Standard `CompletableFuture` uses the default async facility; to use a private pool, pass the `Executor`.

**Q11.** Why is `main`'s `ThreadLocal` not automatically present on workers?

*Answer:* `ThreadLocal` is bound to individual threads. Pass request data explicitly or use framework propagation.

**Q12.** Should `shutdownNow` be relied upon to stop all I/O immediately?

*Answer:* Not guaranteed. `shutdownNow` only attempts cancellation/interruption; cooperative handling and I/O timeouts are needed.

**Q13.** When is target parallelism insufficient to protect data?

*Answer:* When resource caps or atomic ordering are needed. Use `Semaphore`, bounded queues, locks/CAS, or dedicated business mechanisms.

**Q14.** Why is `CountDownLatch` needed in the concurrency test demo?

*Answer:* It creates a deterministic synchronization point between workers and `main`, rather than relying on `sleep` or random timing.

**Q15.** Can we conclude work stealing is faster than a for-loop based on the `1..10000` sum demo?

*Answer:* No. Controlled benchmarks are required; `ForkJoinTask` overhead can outweigh parallel gains on small problems.

## 22. Integration Patterns by Use Case

### A Batch Computation Returning Results by ID

If you receive multiple independent inputs and need results keyed by ID, create a `Future` per input, store them in an **`ID -> Future<T>`** map, then call `Future.get` at aggregation and emit results with their IDs. Use the work-stealing pool purely as an **execution mechanism**, not as the source of truth for business order. If early results are needed, use `CompletionService` while carrying IDs and managing per-task errors.

### Divide-and-Conquer Computation on Large Datasets

If a problem splits into disjoint ranges, use `RecursiveTask` with an appropriate threshold. Combining branches must be **safe under the order** the merge tree executes; for floating-point aggregations, order can affect numeric results. For shared mutable accumulators, synchronize properly or have each branch return its own value and reduce.

### Services with Many Blocking Requests

If each task mostly waits on DB or HTTP, work stealing may not be the best fit. Use a managed I/O architecture, connection caps, timeouts, and potentially a virtual-thread-per-task executor on JDK 21+ when appropriate. **Virtual threads do not automatically cap query or request counts**, so quotas and backpressure are still needed.

### Ordered Tasks or Transactional State Access

If update order must be preserved, process via an owned queue/partition or dependency chain. **Work stealing and independent tasks do not provide transactions or global ordering.** Multiple workers reading and writing non-thread-safe state cause data races even when tasks are validly managed by the pool.

### Separating Pools by Workload Type

You can maintain a private CPU work-stealing pool for splittable calculations, a concurrency-bounded I/O pool, and a scheduler for delayed tasks. This reduces the risk of one workload blocking the entire system. Never create **a new pool per request**; pools should have container/service-managed lifecycles, metrics, and shutdown.

## 23. Compatibility Notes and JDK Changes

- **`Executors.newWorkStealingPool()` and `(int)`** have existed since Java 8 and remain in modern JDK Javadocs.
- **`ForkJoinPool`** gained additional monitoring and lifecycle features in newer JDKs; the Java 17 code here relies only on compatible APIs.
- **`ExecutorService.close()`** exists in JDKs newer than Java 17. To keep commands compatible with **`--release 17`**, this article uses **`shutdown()`/`awaitTermination()`**.
- **`Executors.newVirtualThreadPerTaskExecutor()`** arrived in Java 21; it is an alternative for suitable workloads, not a reason to view work-stealing pools as legacy.
- Current `ForkJoinPool` implementation behavior does not give applications guarantees on thread names, queue internals, steal counts, or FIFO ordering.
- The factory's return type is `ExecutorService`; when a `ForkJoinPool`-specific feature is needed, prefer instantiating `ForkJoinPool` directly and documenting the dependency rather than blindly casting.

## Official, Actively Maintained References

- Oracle Java SE 25 — **Executors**, both `newWorkStealingPool` overloads and parallelism semantics: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html
- Oracle Java SE 25 — **ForkJoinPool**, work stealing, daemon workers, `managedBlock`, and monitoring: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- Oracle Java SE 25 — **ForkJoinTask**, `fork`/`join`/`invoke` and execution model: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinTask.html
- Oracle Java SE 25 — **RecursiveTask**, `compute` and results: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RecursiveTask.html
- Oracle Java SE 25 — **ExecutorService**, `shutdown`, `invokeAll`, `invokeAny`, and `Future`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html
- Oracle Java SE 25 — **Future**, `get`, `cancel`, timeouts, and outcomes: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html
- Oracle Java SE 25 — **ExecutorCompletionService**, completion-ordered result queue: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html
- Oracle Java SE 25 — **CompletableFuture**, `supplyAsync` and `Executor`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- Oracle Java SE 25 — **CountDownLatch**, deterministic wait points: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html
- Oracle Java SE 25 — **ThreadLocal**, thread-bound context: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html
- Oracle Java SE 25 — **ThreadPoolExecutor**, fixed pool model, queues, and rejection: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html

**Conclusion:** `Executors.newWorkStealingPool` is a **current** factory for a work-stealing `ExecutorService`, useful when many tasks can run in parallel and especially when fork/join branches have uneven work. **Parallelism is a target rather than a hard thread cap; execution order is not guaranteed.** Work stealing distributes existing tasks without automatically splitting a large `Callable`. Choose the right task model, explicitly define dependencies/ordering when needed, control blocking, lifecycle, and exceptions, and use `Future`/`CountDownLatch` for testing rather than guessing schedules.