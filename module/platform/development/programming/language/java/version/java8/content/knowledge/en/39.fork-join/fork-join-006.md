# Limitations When Fork/Join Tasks Block or Perform I/O (Java 8+)

> **Parent topic:** Fork/Join. `ForkJoinPool` supports *work-stealing* parallel execution, well suited when work is primarily **CPU-bound** and splittable into small compute tasks whose results are combined. When tasks must wait on **network, JDBC, file I/O, locks, latches, queues, or Futures**, workers can become occupied without performing useful computation. This lesson explains those limits, how to use `ForkJoinPool.ManagedBlocker`, how to separate CPU and I/O, and modern API choices still appropriate on newer JDKs.

## 1. Learning Objectives

Upon completion, you can:

1. Explain why work-stealing works well for CPU-bound divide-and-conquer.
2. Distinguish `ForkJoinTask.join()` from arbitrary I/O or blocking waits inside a pool.
3. Recognize *thread starvation*, cross-dependencies within the same pool, and impacts on the common pool.
4. Assess how `parallelStream` / `CompletableFuture.supplyAsync` can tie up workers when callbacks block.
5. Write `ForkJoinPool.ManagedBlocker` adhering to the `isReleasable()` and `block()` contract.
6. Offload blocking I/O to dedicated executors, managing concurrency caps, timeouts, backpressure, and shutdown.
7. Know when to use true async I/O APIs or **Java 21+** virtual threads without confusing them with Java 8 APIs.
8. Run a complete Java 8 program illustrating divide-and-conquer, blocking I/O on a dedicated executor, and managed blocking.

## 2. Why Does Fork/Join Particularly Suit CPU-Bound Tasks?

A `RecursiveTask<V>` can split a large problem into smaller parts; a worker creates a child task via `fork()`, computes a portion directly via `compute()`, and combines results with `join()`. Other workers can *steal* subtasks and utilize idle CPU cores.

```java
class SumTask extends RecursiveTask<Long> {
    // compute() splits the problem, forks one half,
    // computes the other directly, and joins to combine results.
}
```

This is a **class sketch**, not a standalone compilable file. The program in Section 9 provides a complete `RangeSum`.

### 2.1. Work-Stealing Does Not Make Every Wait Harmless

`ForkJoinTask.join()` coordinates with `ForkJoinPool`; when a worker waits for a child task, the pool can employ strategies to help execute subtasks. By contrast, **`Thread.sleep`, `CountDownLatch.await`, `BlockingQueue.take`, socket reads, JDBC queries, or external blocking APIs** are not necessarily recognized by the runtime as wait points eligible for worker compensation.

When a worker holds a task waiting on I/O, that worker cannot simultaneously steal and run ready CPU tasks. If many workers block simultaneously, throughput drops even while machine CPUs may sit idle.

### 2.2. Parallelism Is a Target, Not an Absolute Thread Cap

```java
ForkJoinPool cpuPool = new ForkJoinPool(2);
```

`2` is the **target parallelism**, not necessarily the absolute maximum thread count in every scenario. For certain managed blocking points, the pool may arrange spare workers; doing so is bounded, resource-intensive, and **not a guarantee of unlimited thread creation**. Never pick `ForkJoinPool(1000)` to handle 1,000 waiting network connections.

## 3. Blocking Types and Risks

| Work | Characteristics | Inside `ForkJoinPool` |
| --- | --- | --- |
| CPU compute, divide-and-conquer | Useful computation with subtasks | Well suited if task sizes are appropriate |
| `ForkJoinTask.join()` | Awaits child task per Fork/Join protocol | Pool has task-helping mechanisms |
| `CountDownLatch.await()` | Awaits external signal | Worker may be held, starving signaling tasks |
| `BlockingQueue.take()` | Awaits producer data | Can cause starvation if producer shares the pool |
| `Thread.sleep(...)` | Halts execution while holding worker | Reduces useful parallelism |
| `Future.get()` / `CompletableFuture.join()` | Awaits another task's result | Must check dependencies, executors, and blocking nature |
| Sockets, sync HTTP/JDBC, file I/O | Awaits external resources | Work-stealing does not turn I/O nonblocking |

Do not say every `Future.get` has identical implementation behavior: the JDK has internal coordination mechanisms for some task/future kinds. **The design rule remains: do not rely on automatic worker compensation for arbitrary blocking I/O.**

### 3.1. The Cross-Dependency Pitfall

```text
ForkJoinPool(parallelism = 1)

Task A occupies the sole worker
    -> latch.await() waits for Task B

Task B is submitted to the very same pool
    -> waits for a free worker to call latch.countDown()

If A performs unmanaged blocking and nothing external opens the latch,
neither can progress: starvation or deadlock.
```

This is solely a **risk diagram**, not recommended runnable code: a demo that hangs indefinitely is unsuitable for practice.

### 3.2. Symptoms When a Pool Is Congested

You may observe underutilized CPU, growing task queues, rising p95/p99 latency, many workers parked at `await`/`read`/`get` in thread dumps, and unrelated CPU computations slowing down. Inspect thread dumps, I/O latency, connection-pool saturation, queue depth, active worker counts, and `ForkJoinPool.commonPool()` load together. Low CPU alone is insufficient for diagnosis.

## 4. The Common Pool and Misleading "Async" Tasks

```java
ForkJoinPool shared = ForkJoinPool.commonPool();
```

The common pool is a JVM-wide shared resource. `CompletableFuture.supplyAsync` calls without an explicit executor and many parallel streams may use the common pool depending on context/runtime.

```java
CompletableFuture<String> f =
        CompletableFuture.supplyAsync(() -> {
            // If replaced with client.send(...) or blocking JDBC:
            // the thread running the supplier still waits on I/O.
            return "sample";
        });
```

**`supplyAsync` does not turn blocking I/O into nonblocking I/O**: it only schedules the supplier on an executor. If the supplier blocks, that executor thread remains occupied. Switching to `thenApplyAsync`/`runAsync` does not fix I/O blocking limits either.

### 4.1. Parallel Streams Are Not Default Tools for Network/DB Either

```java
List<Integer> nums = Arrays.asList(1, 2, 3, 4);
int sum = nums.parallelStream()
        .mapToInt(Integer::intValue)
        .sum();
```

This snippet performs CPU math only, and on such tiny data parallel can be slower than sequential due to overhead. Turning `map` inside a stream into synchronous RPC/JDBC calls over thousands of items makes workers wait on I/O, hurting other tasks sharing the pool. Moreover, downstream connection limits do not automatically scale with worker count.

## 5. Option 1: Separating CPU-Bound Work and Blocking I/O

A clean design:

```text
CPU compute tasks ──> ForkJoinPool / CPU executor ──> computed result
I/O wait tasks    ──> I/O-dedicated ExecutorService ──> read data
```

```java
ForkJoinPool cpuPool = new ForkJoinPool(2);
ExecutorService ioPool = Executors.newFixedThreadPool(2);
try {
    Future<String> response = ioPool.submit(() -> {
        // In real applications, replace with timeout-bounded I/O.
        return "ready";
    });
    // Submit independent CPU computations to cpuPool.
    String content = response.get();
} finally {
    ioPool.shutdownNow();
    cpuPool.shutdownNow();
}
```

This is an **executor-separation snippet**, not a standalone runnable program. In the complete example below, a simulated I/O task genuinely waits on a latch while the CPU pool still finishes computing a sum.

### 5.1. Fixed Thread Pools Can Have Unbounded Queues

`Executors.newFixedThreadPool(n)` fixes the worker count but **does not bound queue capacity**. In production, if I/O requests arrive faster than they are served, queue growth causes memory pressure and high latency. Design for:

- Concurrency limits aligned with connection pools/downstream quotas;
- Bounded queues or a `ThreadPoolExecutor` configured with finite queue capacity and clear rejection/backpressure;
- Connect/read/request timeouts, rate limits, bounded retries, and circuit breakers where suitable;
- Application-scoped executor lifecycles (do not create a new pool per request).

Do not "cure" network bottlenecks with an unbounded-thread executor. That usually just trades stalls for memory exhaustion, DB overload, or exceeding target-service quotas.

### 5.2. Compose Results Instead of Blocking Mid-Pipeline

```java
CompletableFuture<String> data =
        CompletableFuture.supplyAsync(() -> "abc", ioPool);

CompletableFuture<Integer> result =
        data.thenApply(String::length);
```

When CPU logic is heavy, `thenApplyAsync(fn, cpuExecutor)` can be used. **Chain stages forward** instead of calling `join()` inside a worker to wait on another task in the same small-thread executor. This snippet shows the mechanic; real suppliers doing blocking I/O still require proper resource bounds and timeouts.

## 6. Option 2: `ForkJoinPool.managedBlock` for Controlled Blocking Points

`ForkJoinPool.managedBlock(ForkJoinPool.ManagedBlocker)` informs the pool that a task **may need to block**. When executing inside a `ForkJoinPool`, the runtime **may** activate or arrange additional workers to preserve parallelism if needed. It **does not guarantee** unbounded worker spawning or compensation in every case.

The `ForkJoinPool.ManagedBlocker` interface has two methods:

```java
boolean isReleasable();                      // Can proceed immediately?
boolean block() throws InterruptedException; // Wait if necessary.
```

- `isReleasable()` may be called **multiple times**; it must be lightweight, thread-safe, side-effect-free, and generally non-blocking.
- `block()` blocks if needed and returns `true` when no further blocking is needed; it may throw `InterruptedException`.
- `managedBlock` checks and invokes these methods per contract until releasable. When called **outside a `ForkJoinPool`**, it still executes the waiting protocol **without triggering the pool's worker-compensation mechanism**.

### 6.1. `ManagedBlocker` for `CountDownLatch`

```java
static final class LatchBlocker implements ForkJoinPool.ManagedBlocker {
    private final CountDownLatch gate;

    LatchBlocker(CountDownLatch gate) {
        this.gate = gate;
    }

    @Override
    public boolean isReleasable() {
        return gate.getCount() == 0L;
    }

    @Override
    public boolean block() throws InterruptedException {
        gate.await();
        return true;
    }
}
```

This is an **inner class** requiring the corresponding two imports, both present in the full program below. `gate.await` still blocks the worker; `managedBlock` merely gives the pool an opportunity to compensate. Do not treat this as an asynchronous I/O API.

### 6.2. When Does `managedBlock` Make Sense?

- You must wait on a condition **inside the `ForkJoinTask` itself** and explicitly control the blocking point;
- `isReleasable` can be written as a fast check (e.g., queue poll or latch) and `block` can wait cleanly;
- Extra-worker cost, resource limits, interruption/cancellation, and failure cases have been evaluated.

Do not blindly wrap every `InputStream.read`/JDBC/HTTP call in managed blocking. Wrapping a slow I/O operation only **signals the blocking point**; it does not speed up DB queries, raise connection limits, or replace timeouts. If the workload is predominantly synchronous network I/O, an I/O executor or virtual threads are usually simpler than a `ForkJoinPool` constantly compensating workers.

## 7. Option 3: Truly Asynchronous I/O and Virtual Threads

**Truly async I/O APIs:** For instance, `HttpClient.sendAsync` from Java 11 returns a `CompletableFuture` for asynchronous I/O management, unlike running synchronous `HttpClient.send` inside `supplyAsync`. Timeouts, retries, resource limits, and error handling are still required.

**Virtual threads on Java 21+:** `Executors.newVirtualThreadPerTaskExecutor()` fits very many synchronously written blocking I/O tasks, avoiding tying up a dedicated platform thread per task in many scenarios. Example **for Java 21+ only**, excluded from the Java 8 program:

```java
try (ExecutorService io =
        Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result = io.submit(() -> {
        // Replace with real application blocking I/O.
        return "ok";
    });
    System.out.println(result.get());
}
```

Virtual threads **do not make CPU computations faster**, do not create infinite DB connections, do not provide automatic backpressure, and do not eliminate request limits. Java 8 projects can still use I/O executors, `ManagedBlocker`, or version-compatible async libraries; do not copy `newVirtualThreadPerTaskExecutor` into a Java 8 project.

## 8. Choosing an Approach by Requirement

| Scenario | Recommended Approach |
| --- | --- |
| Divide-and-conquer computation, CPU-bound, minimal blocking | `RecursiveTask`/`RecursiveAction` in `ForkJoinPool` |
| Workload dominated by blocking I/O on Java 8 | Dedicated I/O `ExecutorService`, resource-bounded |
| Unavoidable short wait/queue wait inside `ForkJoinTask`, controlled blocker | `ForkJoinPool.managedBlock` |
| Library supports true async I/O | Use async API, compose results |
| Heavy blocking I/O on Java 21+ | Virtual threads with downstream limits |
| Tasks needing CPU work after I/O completes | Offload CPU callback to an appropriate compute executor |
| Need stable latency, preventing one I/O group from hurting another | Separate executors/resource pools, set timeouts/backpressure |
| Wanting "parallel to be faster" on tiny data | Measure first; sequential may win |


## 9. Complete Java 8 Program and Actual Output

The practice program covers three scenarios:

1. **CPU Fork/Join:** sum `1..10000` with `RecursiveTask<Long>`, using `left.fork()`, `right.compute()`, `left.join()`.
2. **Dedicated I/O executor:** a task waits on `CountDownLatch.await()` to simulate an unfinished I/O call. Meanwhile, the CPU pool **is not blocked** and still sums `1..1000`; `main` later releases the latch so the I/O task finishes.
3. **Managed blocking in a small pool:** a task in `ForkJoinPool(1)` calls `managedBlock` to wait on a signal; another task submitted to the same pool releases the signal. This shows the runtime can compensate with a worker upon recognizing the block, **not a promise of infinite compensation**.

`get(..., 10, TimeUnit.SECONDS)` and `finally` ensure the test does not hang forever if demo conditions fail. These timeouts are defensive test guards, not replacements for network/DB protocol timeouts in real apps.

**Save file `ForkJoinBlockingDemo.java`:**


```java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ForkJoinTask;
import java.util.concurrent.Future;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;

public class ForkJoinBlockingDemo {
    static final class RangeSum extends RecursiveTask<Long> {
        private final long from;
        private final long toExclusive;

        RangeSum(long from, long toExclusive) {
            this.from = from;
            this.toExclusive = toExclusive;
        }

        @Override
        protected Long compute() {
            if (toExclusive - from <= 1_000L) {
                long sum = 0L;
                for (long i = from; i < toExclusive; i++) {
                    sum += i;
                }
                return sum;
            }
            long middle = from + (toExclusive - from) / 2L;
            RangeSum left = new RangeSum(from, middle);
            left.fork();
            long right = new RangeSum(middle, toExclusive).compute();
            return left.join() + right;
        }
    }

    static final class LatchBlocker implements ForkJoinPool.ManagedBlocker {
        private final CountDownLatch gate;

        LatchBlocker(CountDownLatch gate) {
            this.gate = gate;
        }

        @Override
        public boolean isReleasable() {
            return gate.getCount() == 0L;
        }

        @Override
        public boolean block() throws InterruptedException {
            gate.await();
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool cpuPool = new ForkJoinPool(2);
        ExecutorService ioPool = Executors.newFixedThreadPool(2);
        ForkJoinPool managedPool = new ForkJoinPool(1);
        CountDownLatch ioGate = new CountDownLatch(1);
        CountDownLatch managedGate = new CountDownLatch(1);

        try {
            long cpuSum = cpuPool.invoke(new RangeSum(1, 10_001));
            System.out.println("CPU fork/join sum 1..10000: " + cpuSum);

            CountDownLatch ioStarted = new CountDownLatch(1);
            Future<String> response = ioPool.submit((Callable<String>) () -> {
                ioStarted.countDown();
                ioGate.await();
                return "ready";
            });
            if (!ioStarted.await(10, TimeUnit.SECONDS)) {
                throw new AssertionError("I/O task not started");
            }
            long independent = cpuPool.invoke(new RangeSum(1, 1_001));
            System.out.println("CPU finished while I/O waits: " + independent);
            ioGate.countDown();
            System.out.println("I/O response after release: "
                    + response.get(10, TimeUnit.SECONDS));

            CountDownLatch managedStarted = new CountDownLatch(1);
            ForkJoinTask<String> blocked = managedPool.submit(() -> {
                managedStarted.countDown();
                ForkJoinPool.managedBlock(new LatchBlocker(managedGate));
                return "released";
            });
            if (!managedStarted.await(10, TimeUnit.SECONDS)) {
                throw new AssertionError("Managed worker not started");
            }
            ForkJoinTask<?> unlocker = managedPool.submit(
                    () -> managedGate.countDown());
            unlocker.get(10, TimeUnit.SECONDS);
            System.out.println("Managed unblock task: done");
            System.out.println("Managed blocked task: "
                    + blocked.get(10, TimeUnit.SECONDS));

            if (cpuSum != 50_005_000L || independent != 500_500L
                    || !response.isDone() || !blocked.isDone()
                    || managedGate.getCount() != 0L) {
                throw new AssertionError("Unexpected result");
            }
            System.out.println("Checks passed.");
        } finally {
            ioGate.countDown();
            managedGate.countDown();
            ioPool.shutdownNow();
            managedPool.shutdownNow();
            cpuPool.shutdownNow();
        }
    }
}
```

Compile on JDK 17+ targeting the Java 8 language/API level (or use a JDK 8 compiler):

```bash
javac --release 8 ForkJoinBlockingDemo.java
java ForkJoinBlockingDemo
```

**Verified stdout on OpenJDK 24:**


```text
CPU fork/join sum 1..10000: 50005000
CPU finished while I/O waits: 500500
I/O response after release: ready
Managed unblock task: done
Managed blocked task: released
Checks passed.
```

### 9.1. Reading the Results

- `CPU fork/join sum 1..10000` is the sum from 1 to 10000: `50,005,000`. That is a CPU workload split into smaller tasks.
- `CPU finished while I/O waits` equals `500,500` for `1..1000`. Because I/O waits on a separate executor, the CPU pool keeps progressing without waiting for `ioGate` to open.
- `I/O response after release` is `ready` once the main thread opens the latch; without opening the latch, the simulated task stays waiting.
- `Managed unblock task` and `Managed blocked task` confirm the `managedBlock` scenario on a pool with target parallelism `1` succeeded on the test runtime. **Do not infer** that every configuration will spawn extra workers when resources are exhausted.
- `Checks passed` prints only if every assertion holds.

### 9.2. Why Is This Not a Benchmark?

The printed lines are repeatable **logical** results, not measurements of actual speed or throughput. Real scheduling varies across JDKs, CPUs, OSes, and machine loads. The program proves the mechanism in a test environment, not that `ManagedBlocker` gives the best performance for every system.

### 9.3. Handling Interruption and Task Cancellation

`ManagedBlocker.block()` can throw `InterruptedException`. In the example, the `Callable` lambda allows propagating the exception to the `Future`, `main` waits with a timeout, and `finally` opens latches and shuts down the executors.

In production, decide explicitly:
- When a request is cancelled, are the task cancelled and I/O resources closed?
- `Future.get(timeout)` throwing `TimeoutException` **does not mean** background work is automatically cancelled.
- If catching `InterruptedException` in a layer that cannot throw it, typically restore the interruption flag with `Thread.currentThread().interrupt()` and exit/propagate cleanly.
- Network/DB/connection timeouts and queue bounds must exist independently of `Future` wait timeouts.

`shutdownNow()` only requests interruption of tasks and returns unstarted ones; it does not guarantee I/O exits immediately if the underlying library ignores interruption/cancellation. In real services, coordinate shutdown lifecycles with proper `awaitTermination`. In the demo, latches are opened in `finally` to let waiting tasks exit.

## 10. Design Checklist Before Choosing `ForkJoinPool`

| Question | Design Implication |
| --- | --- |
| Is the task mostly CPU or waiting on I/O? | CPU → Fork/Join, blocking I/O → consider executor/virtual threads |
| Are awaited source tasks inside the **same pool**? | Avoid cross-dependencies starving workers |
| Can callbacks block indefinitely? | Set timeouts and cancellation mechanisms |
| Can `ManagedBlocker` be used per contract? | Pool may compensate workers if needed |
| Which modules share the common pool? | Prevent one blocking RPC from slowing other modules |
| How many downstream I/O connections are allowed? | Do not raise parallelism past quota |
| Does the I/O executor have an unbounded queue? | Add capacity, backpressure, and rejection policy |
| Are CPU operations large enough to justify splitting? | Measure overhead and target parallelism |
| Must results be processed in a specific order? | Build explicit dependencies; never rely on scheduling |
| Can true async I/O or virtual threads be used? | Check real JDK version and library capabilities |

## 11. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Putting all sync HTTP/JDBC onto `commonPool` | Workers wait on network, impacting unrelated work | Dedicated I/O executor, async I/O, or virtual threads |
| Thinking `supplyAsync` makes I/O nonblocking | Blocking calls still occupy executor threads | Distinguish async scheduling from async I/O |
| Using `parallelStream()` to invoke RPC per item | Saturates common pool and downstream | Bound concurrency / add backpressure |
| Setting target parallelism = network request count | Fork/Join is not a connection scheduler | Size executors by resource limits |
| Awaiting a `Future` submitted to an exhausted pool | Starvation / dependency cycle | Async composition or separate executors |
| Calling `Thread.sleep` in `RecursiveTask` to wait for data | Worker sits idle, lowering throughput | Async mechanism or proper managed blocking |
| Thinking `ManagedBlocker` always creates new workers | It only *may* compensate, within limits | Do not depend unconditionally on compensation |
| Writing `isReleasable` with side effects | Runtime may invoke it multiple times | Keep check lightweight and thread-safe |
| Swallowing `InterruptedException` | Tasks cannot be cancelled properly | Propagate/restore flag and stop cleanly |
| Using `Future` timeout without cancelling/closing resources | Background work continues running | Cancellation/lifecycle policies |
| Using a fixed thread pool while ignoring queue capacity | Queue can bloat and raise latency | Bounded queue and rejection policy |
| Picking virtual threads to speed up CPU math | Virtual threads do not add CPU cores | Fork/Join or CPU executor |
| Benchmarking via a single demo run | Skewed by JIT, scheduling, and environment load | Measure with proper JMH / load tests |

## 12. Practice Exercises and Answers

**Exercise 1.** A `RecursiveTask` makes synchronous HTTP calls inside `compute()`, and workers frequently sit waiting. What is the first choice? — Offload blocking HTTP to an I/O executor or use an async I/O API, then pass the data to the CPU stage; use `managedBlock` only when blocking inside the pool is truly unavoidable.

**Exercise 2.** `ForkJoinPool(1)` has A waiting on a latch and B opening the latch, with B also in the pool. What can happen? — If A blocks without management, B may never run, causing starvation/deadlock.

**Exercise 3.** Does `ForkJoinPool.managedBlock` guarantee provisioning a new thread? — No. It **may** compensate with a worker when needed and when conditions/resources permit.

**Exercise 4.** Why must `isReleasable()` tolerate being called repeatedly? — The framework rechecks whether blocking is still required; never place one-time side effects inside it.

**Exercise 5.** Do `ForkJoinTask.join()` and `InputStream.read()` handle waiting the same way? — No. `join()` participates in Fork/Join coordination, whereas arbitrary blocking I/O is not necessarily recognized by the pool.

**Exercise 6.** Does `CompletableFuture.supplyAsync(() -> jdbcQuery())` mean the query is nonblocking? — No. The supplier is scheduled asynchronously, but synchronous `jdbcQuery` still blocks the worker.

**Exercise 7.** When an I/O executor `newFixedThreadPool(8)` is overloaded, is its default queue bounded? — No. Explicit capacity/backpressure must be added to control memory/latency.

**Exercise 8.** What option does Java 21+ offer for many blocking I/O tasks? — Virtual threads, while still requiring downstream limits and timeouts.

**Exercise 9.** When `Future.get(2, SECONDS)` times out, is the future automatically cancelled? — Not necessarily; explicit cancellation and resource cleanup are required.

**Exercise 10.** When can you stick with Fork/Join without `ManagedBlocker`? — When tasks are primarily CPU-bound, split/merge cleanly, and involve no significant blocking.

## 13. Official, Currently Applicable Documentation

- [Oracle Java SE 26 — `ForkJoinPool`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, target parallelism, `commonPool`, and `managedBlock`.
- [Oracle Java SE 26 — `ForkJoinPool.ManagedBlocker`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html): `isReleasable`, `block`, and how the pool can maintain parallelism.
- [Oracle Java SE 26 — `ForkJoinTask`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): forking/joining subtasks and coordination.
- [Oracle Java SE 26 — `Executors`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html): I/O executors, work-stealing pools, and the virtual-thread executor from Java 21.
- [Oracle Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): modern solution for blocking I/O with many waiting tasks.
- [Oracle Java SE 8 — `ForkJoinPool`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ForkJoinPool.html): checking core APIs (`ForkJoinPool`, `ManagedBlocker`) available since Java 8.

**Remember:** Work-stealing exploits CPUs well when subtasks remain ready; **blocking I/O occupies workers** and can cause starvation. Prefer isolating I/O or using async/virtual threads where appropriate. `managedBlock` gives `ForkJoinPool` a chance to compensate workers, yet **does not make blocking nonblocking**, does not speed up networks, and does not replace resource limits. Design timeouts, cancellation, backpressure, and load tests around real workloads.