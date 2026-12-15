# CompletableFuture: Separating CPU-Bound Tasks from Blocking I/O

**Parent topic:** CompletableFuture. **Goal:** Design asynchronous pipelines in Java so that **CPU-bound computation** is not impeded by **blocking I/O** tasks; select the right `Executor` for each stage; understand the scheduling behavior of `supplyAsync`, `thenApplyAsync`, `thenCompose`, and `thenCombineAsync`; manage queues, load bounds, timeouts, errors, executor lifecycles, and testing. The final part introduces **virtual threads from Java 21+** as a modern option for blocking I/O, without confusing them with techniques available in Java 8.

The foundational `CompletableFuture`/`Executor`/`ExecutorService` APIs were introduced before or in Java 8 and **remain current APIs**. The main programs use **Java 17+**, with deterministic values/results and stdout independent of scheduling order. The virtual threads section is explicitly marked **Java 21+**, as it does not compile on Java 17.

> **Core message:** Never share a single small executor for both tasks that **wait on services/disk/databases** and tasks that **consume CPU**. When a stage waits on blocking I/O, its platform thread can be held without doing useful computation. With `CompletableFuture`, **put I/O-waiting stages on an I/O executor** and **put CPU-heavy stages on a CPU executor** using overloads accepting an `Executor`. Chaining stages without an executor or calling `join()` inside workers can break this separation.

## 1. How Do CPU-Bound and Blocking I/O Differ?

A **CPU-bound** task spends most of its time performing computation: encryption/compression, large data processing, complex parsing, running algorithms, signature verification, or simulations. Its primary bottlenecks are **CPU, caches, and memory bandwidth**; increasing thread counts indefinitely will not make the CPU faster and can even increase context switching.

A **blocking I/O** task spends much of its time **waiting** for external results: reading sockets via blocking APIs, waiting on synchronous HTTP clients, reading files with blocking APIs, waiting on JDBC queries, or waiting for connection pools. When using platform threads, one thread can remain occupied during the wait. The number of threads needed to sustain I/O throughput can differ significantly from core counts, yet real throughput remains bounded by **connection pools, downstream service capacity, latency, and queues**.

**Do not equate all I/O with blocking I/O.** APIs like `HttpClient.sendAsync(...)` (Java 11+) already return `CompletableFuture` and manage I/O asynchronously; there is no default reason to wrap it further in `supplyAsync(() -> sendAsync(...).join(), ioPool)`. That wrapper creates a worker sitting idle waiting on a future, negating the benefit of the non-blocking API.

### 1.1. Workload classification table

| Task | Typical nature | Handling approach |
| --- | --- | --- |
| Processing a million items, compressing data | CPU-bound | CPU executor, finite worker count |
| Synchronous JDBC queries, reading blocking streams | Blocking I/O | I/O executor or Java 21+ virtual threads |
| HTTP calls via `HttpClient.send(...)` | Blocking I/O | I/O executor with client timeouts |
| HTTP calls via `HttpClient.sendAsync(...)` | Asynchronous I/O | Use returned future; do not spawn a thread just to `join` |
| Short string transforms, combining a few fields | Very lightweight work | Can use non-async `thenApply` if non-blocking |
| Parsing huge JSON, computing checksums/compression | CPU-bound | `thenApplyAsync(..., cpuExecutor)` |
| Logging through an appender that may block | Potential blocking I/O | Check the library; avoid blocking critical CPU stages |
| `Thread.sleep(...)` in examples | Simulates **waiting**, not real I/O | Used in tests for illustration, not for benchmarking |

Classification must be based on **library behavior and profilers**, not just method names. A “database call” may combine waiting for a connection with CPU parsing of hundreds of thousands of rows. When a stage contains both large phases, separate them rather than treating the whole function as one category.

## 2. The Problem When All Stages Share One Executor

Suppose a pool has 4 platform threads. If all 4 threads are waiting on slow blocking HTTP calls, short CPU tasks needing that same pool will have to **wait for a slot**. Even with idle CPU cores on the machine, the pool has no free workers to launch the CPU stage.

Common scenario:

```java
CompletableFuture<String> response =
        CompletableFuture.supplyAsync(
                () -> blockingHttpCall()); // No executor passed
CompletableFuture<Result> transformed =
        response.thenApply(this::heavyParse); // No executor passed
```

**This is an illustrative counter-example inside a class**; `blockingHttpCall`/`heavyParse` and `Result` are hypothetical, **not a standalone program**.

Problems:

1. `supplyAsync` **without an executor** usually uses `ForkJoinPool.commonPool()`. This is a JVM-shared resource potentially serving many other pipelines and parallel algorithms.
2. `heavyParse` inside `thenApply` is **non-async**: it may run directly on the thread completing the prior stage or the thread registering the callback after completion. There is no guarantee it moves to a CPU pool.
3. If an I/O-waiting task runs long on the common pool, it can occupy workers needed by other work; the impact depends on JVM characteristics and settings, not a “guaranteed deadlock” in all cases.
4. Small tasks from request A can be impacted by request B, even when the two workloads are unrelated in business logic.
5. If a system simply increases thread counts without controlling queues and downstream request counts, it risks saturating connections, memory, and wait times.

**Core solution:** move blocking I/O onto a dedicated executor and heavy CPU onto another executor; manage concurrency/queue bounds and never let workers wait on each other needlessly.

## 3. Architecture Separating CPU and Blocking I/O

A typical pipeline:

```text
Request / scheduler
        |
        v
supplyAsync(blockingFetch, ioExecutor)
        |       [waits on HTTP/JDBC/disk on I/O worker]
        v
thenApplyAsync(cpuTransform, cpuExecutor)
        |       [parses/compresses/computes on CPU worker]
        v
thenCombine / allOf / next stage
        |
        v
join/get at an INTENTIONAL synchronous boundary
or return CompletionStage to an asynchronous caller
```

Design guidelines:

- **I/O executor:** receives **blocking** segments; size according to service capacity and connection pools rather than arbitrarily opening unlimited platform threads.
- **CPU executor:** receives computation heavy enough to warrant separate scheduling; worker counts around available CPU capacity are typically a starting point for measurement, not a fixed formula.
- **Coordinating stages:** very lightweight combining can use non-async `thenApply`/`thenCombine`; if combining involves significant CPU work, choose `thenCombineAsync(..., cpuExecutor)`.
- **Caller:** can return `CompletableFuture<Result>` immediately to stay asynchronous. `join`/`get` is called only at boundaries where the system **intentionally waits**, never inside a CPU worker holding a thread needed by child tasks.
- **Downstream resources:** for JDBC, the connection pool still determines how many concurrent queries can run; an executor creates no extra valid connections.

### 3.1. Why are separate executors needed?

**Resource isolation** is the primary benefit. When upstream I/O slows down, the I/O queue may grow, yet at least CPU threads are not directly tied up waiting on sockets; the CPU pool continues processing already-fetched results. Conversely, a very heavy CPU task does not automatically consume all threads reserved for waiting on external services.

This is **relative isolation**, meaning the system is not immune to cross-impact. Both pools still share physical CPU, heap, GC, network, databases, and overall queues; if many I/O tasks finish simultaneously, the CPU queue can become overloaded. Monitor **both sides**, not just executor names.

## 4. `CompletableFuture`: Which Methods Decide Where Code Runs?

| API | How is the function executed? | Points to note |
| --- | --- | --- |
| `supplyAsync(supplier)` | Uses default executor, usually common pool | Unsuitable as default for heavy blocking I/O |
| `supplyAsync(supplier, ioExecutor)` | Submits supplier to I/O executor | Clear I/O boundary |
| `runAsync(runnable, executor)` | Like `supplyAsync` without returning business value | Future result is `Void` |
| `thenApply(fn)` | Non-async; may run on completing thread or registering thread | Should not be treated as a dedicated CPU pool |
| `thenApplyAsync(fn)` | Async using default executor | Typically falls back to common pool |
| `thenApplyAsync(fn, cpuExecutor)` | Async using CPU executor | Way to isolate CPU stage |
| `thenCompose(fn)` | Function returns a `CompletionStage` and is flattened | Does not add a worker just to await child future |
| `thenComposeAsync(fn, executor)` | Submits **stage-creating function** to specified executor | The stage returned by the function still has its own executor/schedule |
| `thenCombine(other, fn)` | Combines after both stages complete | Function may run on a stage's completing thread |
| `thenCombineAsync(other, fn, cpuExecutor)` | Combines on CPU pool | Useful when merging involves heavy computation |
| `handle` / `exceptionally` | Handles result/error per stage policy | Non-async callbacks guarantee no separate pool |
| `whenComplete` | Observes result/error without swallowing errors by default | Avoid heavy blocking logging on CPU threads |

**Warning about defaults:** Async methods without an explicit `Executor` on standard `CompletableFuture` mainly run via `ForkJoinPool.commonPool()`. The Javadoc notes that if `commonPool` does not support more than one parallel worker, a new thread may be used per task; subclasses can also customize the default executor for non-static methods. Therefore, never write tests asserting thread names are always `ForkJoinPool.commonPool-worker-N`.

### 4.1. Key difference between `thenApply` and `thenApplyAsync`

On an uncompleted future, a `thenApply` callback may run immediately on the thread **completing** the preceding stage. If the future already completed before registration, the callback may run on the **currently registering thread**. Thus there is no contract that “`thenApply` always runs on the I/O thread” or “`thenApply` always runs on the caller thread.”

`thenApplyAsync(fn, cpuExecutor)` requests executing the stage via the CPU executor. This is the clear choice when `fn` is genuinely CPU-bound.

If `fn` only checks null or renames a tiny field, switching pools adds overhead. Do not force every lightweight map into async; the goal is **placing heavy stages** in the right place.

## 5. Complete Java 17+ Example: Each Work Type on Its Own Executor

Create the file **`CpuIoSeparationDemo.java`**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public class CpuIoSeparationDemo {
    record Fetched(String key, String data, boolean onIo) {}
    record Result(String key, int score, boolean io, boolean cpu) {}

    static ThreadFactory named(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task ->
                new Thread(task, prefix + sequence.incrementAndGet());
    }

    static String blockingFetch(String key) {
        // Simulates I/O wait time only so the demo runs offline.
        try {
            Thread.sleep(20);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("interrupted", ex);
        }
        return "item-" + key;
    }

    static int checksum(String data) {
        int sum = 0;
        for (int i = 1; i <= 10_000; i++) {
            sum += i;
        }
        return sum + data.charAt(data.length() - 1);
    }

    static CompletableFuture<Result> pipeline(
            String key, Executor io, Executor cpu) {
        return CompletableFuture.supplyAsync(
                () -> new Fetched(
                        key,
                        blockingFetch(key),
                        Thread.currentThread()
                                .getName().startsWith("io-")),
                io
        ).thenApplyAsync(
                fetched -> new Result(
                        fetched.key(),
                        checksum(fetched.data()),
                        fetched.onIo(),
                        Thread.currentThread()
                                .getName().startsWith("cpu-")),
                cpu
        );
    }

    public static void main(String[] args) {
        ExecutorService io = Executors.newFixedThreadPool(
                2, named("io-"));
        ExecutorService cpu = Executors.newFixedThreadPool(
                2, named("cpu-"));

        try {
            CompletableFuture<Result> first =
                    pipeline("A", io, cpu);
            CompletableFuture<Result> second =
                    pipeline("B", io, cpu);

            Result a = first.join();
            Result b = second.join();

            System.out.println("A: " + a.score()
                    + " io=" + a.io() + " cpu=" + a.cpu());
            System.out.println("B: " + b.score()
                    + " io=" + b.io() + " cpu=" + b.cpu());
            System.out.println("Total: "
                    + (a.score() + b.score()));
        } finally {
            io.shutdown();
            cpu.shutdown();
        }
    }
}
```

Run with JDK 17+:

```bash
javac --release 17 CpuIoSeparationDemo.java
java CpuIoSeparationDemo
```

**Deterministic stdout:**

```text
A: 50005065 io=true cpu=true
B: 50005066 io=true cpu=true
Total: 100010131
```

**Explanation:**

1. `blockingFetch` **uses `Thread.sleep` to simulate waiting**; it is not a real HTTP/JDBC call. The demo's goal is verifying **stage routing**, not benchmarking I/O performance.
2. `supplyAsync(..., io)` runs on threads created by the factory prefixed with `io-`; `onIo` confirms this without relying on random thread names or indices.
3. `thenApplyAsync(..., cpu)` runs the checksum step on threads prefixed with `cpu-`. Both `true` booleans prove the two pipeline phases were dispatched to the intended executors.
4. The sum from 1 to 10,000 is 50,005,000; adding character code `'A' = 65` or `'B' = 66` yields 50,005,065 and 50,005,066. Their printed sum is 100,010,131, within `int` range.
5. The two pipelines may be scheduled in varying order, but **only the main thread prints results after `join`**, so stdout line order never fluctuates.
6. `Executors.newFixedThreadPool` here merely illustrates separate executors. In production, a fixed thread pool's default queue can be **unbounded**, requiring the explicit capacity strategies covered later.
7. `shutdown` is called in `finally` to stop accepting new tasks. In this example, both results were already joined before shutdown; in production with many running tasks, combine `shutdown` and `awaitTermination` per application lifecycle.

## 6. I/O Fan-Out, CPU Fan-In: `thenCombine` and `thenCompose`

A request often needs to query two independent I/O sources and then process their combined results. There is no need to call `join` right after starting the first query, because doing so forces the caller to **wait sequentially** before even launching the second query.

**Sensible pattern:**

```java
CompletableFuture<String> left =
        CompletableFuture.supplyAsync(
                () -> fetchFromSourceA(), ioExecutor);

CompletableFuture<String> right =
        CompletableFuture.supplyAsync(
                () -> fetchFromSourceB(), ioExecutor);

CompletableFuture<Summary> summary =
        left.thenCombineAsync(
                right, this::computeSummary, cpuExecutor);
```

This is **Java pseudocode inside a class** without declaring `fetchFromSourceA/B`, `computeSummary`, `Summary`, or the two executors, so it is **not standalone runnable**. The key idea is that both I/O tasks are dispatched upfront, and the CPU combining step runs **only after both succeed**, on the specified CPU executor.

### 6.1. `thenCompose`: Do not wait on a child future inside a worker

When the second task depends on the first task's result and **itself returns a `CompletableFuture`**, use `thenCompose` to flatten:

```java
CompletableFuture<String> result =
        CompletableFuture.completedFuture("A")
            .thenCompose(id ->
                CompletableFuture.supplyAsync(
                    () -> blockingFetch(id), ioExecutor))
            .thenApplyAsync(
                    String::toUpperCase, cpuExecutor);
```

This is an **in-class illustration**; `blockingFetch` and executors must be declared. `thenCompose` produces a pipeline with final result `String`, avoiding `thenApply(id -> supplyAsync(...))` and creating `CompletableFuture<CompletableFuture<String>>`.

**Warning:** `thenComposeAsync(fn, cpuExecutor)` only moves **function `fn`** onto the CPU executor; if `fn` returns an I/O future, the I/O itself must still be dispatched to the I/O executor or use a non-blocking API. Never think passing a CPU executor to one stage automatically runs the entire underlying future tree on the CPU executor.

## 7. Java 17+ Runnable: Combining Two I/Os and a CPU Computation

Create the file **`FanOutCpuMergeDemo.java`**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FanOutCpuMergeDemo {
    static String fetch(String key) {
        // Simulates waiting on external service, not real I/O.
        try {
            Thread.sleep(10);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
        return "data-" + key;
    }

    static long digest(String a, String b) {
        long sum = 0;
        for (int i = 1; i <= 10_000; i++) {
            sum += i;
        }
        return sum + a.length() + b.length();
    }

    public static void main(String[] args) {
        ExecutorService io = Executors.newFixedThreadPool(2);
        ExecutorService cpu = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<String> left =
                    CompletableFuture.supplyAsync(
                            () -> fetch("A"), io);
            CompletableFuture<String> right =
                    CompletableFuture.supplyAsync(
                            () -> fetch("B"), io);

            CompletableFuture<Long> combined =
                    left.thenCombineAsync(
                            right,
                            FanOutCpuMergeDemo::digest,
                            cpu);

            CompletableFuture<String> composed =
                    CompletableFuture.completedFuture("A")
                            .thenCompose(id ->
                                    CompletableFuture.supplyAsync(
                                            () -> fetch(id), io))
                            .thenApplyAsync(
                                    String::toUpperCase, cpu);

            System.out.println("Combined digest: "
                    + combined.join());
            System.out.println("Composed: " + composed.join());
        } finally {
            io.shutdown();
            cpu.shutdown();
        }
    }
}
```

Run:

```bash
javac --release 17 FanOutCpuMergeDemo.java
java FanOutCpuMergeDemo
```

**Stdout:**

```text
Combined digest: 50005012
Composed: DATA-A
```

**Why:** Both `"data-A"` and `"data-B"` have length 6; `digest` returns 50,005,000 + 6 + 6 = 50,005,012. `thenCombineAsync(..., cpu)` ensures the digest calculation is dispatched to the CPU executor. `thenCompose` keeps the pipeline flat while the dependent query stays on the I/O executor.

In practice, if the combining step only adds two small numbers, non-async `thenCombine` may be cheaper; the demo uses a loop to illustrate a CPU boundary. Choose async only when task weight and isolation needs justify scheduling overhead.

## 8. Do Not Call `join()` or `get()` Inside a CPU Pipeline Unnecessarily

One of the most severe bugs is creating a task on a small executor and immediately inside that task **submitting a child task to the same executor and awaiting it**.

**Intentional deadlock-risk counter-example—never run as a sample program:**

```java
ExecutorService oneThread =
        Executors.newSingleThreadExecutor();

CompletableFuture<Integer> outer =
        CompletableFuture.supplyAsync(() -> {
            CompletableFuture<Integer> inner =
                    CompletableFuture.supplyAsync(
                            () -> 42, oneThread);
            return inner.join(); // Worker occupies the only thread.
        }, oneThread);

int value = outer.join(); // May wait forever.
```

This is an **illustrative dangerous snippet**, not runnable code: the first worker holds `oneThread`'s sole thread and waits for the second future, which sits queued **with no thread to run**. In this specific case, there is no natural progress to break the waiting cycle.

**Replace with composition:**

```java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture("start")
                .thenCompose(ignored ->
                        CompletableFuture.supplyAsync(
                                () -> 42, oneThread));
```

This is an illustrative snippet inside a method with an already-created executor. Callers should only `join` at boundaries where the system intentionally transitions from asynchronous to synchronous; never hold pool threads waiting on tasks queued in that same pool.

### 8.1. What about blocking `join` after `allOf`?

`CompletableFuture.allOf(a, b, c)` completes when all three futures complete (or completes exceptionally per contract); it returns `CompletableFuture<Void>`, **not automatically collecting a `List` of results**. After `allOf(...).join()` succeeds at a synchronous boundary, calling `a.join()`/`b.join()` to read the already-completed values is reasonable if waiting is permitted there.

However, if all `join` calls sit inside an executor worker while the child futures **need that same worker**, deadlock or severe throughput degradation can still occur. Isolate stages via composition and avoid blocking inside workers.

## 9. CPU Executor: How Many Threads Are Reasonable?

A common starting point for CPU-bound tasks is a worker count **roughly equal to available CPUs** for the process, such as `Runtime.getRuntime().availableProcessors()`. However, this is **not an optimal universal truth for every machine**: container/CPU quotas, shared hosts, SMT/hyper-threading, memory bandwidth, GC, hidden blocking, and algorithm characteristics all play a role.

Guidelines:

1. Use an **executor dedicated to genuine CPU tasks**, so socket-waiting tasks cannot occupy slots.
2. Start with finite parallelism, then benchmark and observe. Never scale CPU thread counts with request volume.
3. For tiny CPU work under a few microseconds/milliseconds, weigh scheduling overhead; a separate async stage may not be warranted.
4. If a pipeline has **multiple heavy CPU stages**, they can share the CPU executor or use separate groups per SLA/priority, without fragmenting into too many pools without evidence.
5. If a CPU task needs an I/O result, **never block the CPU thread with `get/join`**; use dependent stages.
6. Bound tasks **waiting in the CPU queue**, since a small-thread executor with an unbounded queue can still cause OOM or uncontrolled latency.

Illustrative configuration example for an application managing its own lifecycle:

```java
int workers = Math.max(
        1, Runtime.getRuntime().availableProcessors());
ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(workers);
```

This is an **in-method snippet**, not a mandatory configuration. `newFixedThreadPool` has an **unbounded queue** in the default factory; in high-load systems, add queue/submission bounds or a bounded `ThreadPoolExecutor`.

### 9.1. Is `ForkJoinPool` always best for CPU?

`ForkJoinPool` and the common pool are usefully designed for splittable/work-stealing tasks; however, the **common pool** is a **shared** resource offering no workload isolation. Default `CompletableFuture.supplyAsync(...)` typically uses the common pool. For a multi-source service needing stable latency, a dedicated CPU executor can be easier to operate and monitor.

If an application already has a library managing CPU scheduling or well-suited splittable workloads, you can use that specialized pool. There is no rule that **every** pipeline must use `Executors.newFixedThreadPool`; what matters is **isolating from long blocking I/O** and bounding capacity.

## 10. Platform-Thread I/O Executor: Bounding by Downstream Resources

For blocking I/O running on **platform threads**, worker counts can exceed CPU pool size because many workers are simply waiting. However, putting 1,000 workers in front of a database allowing only 20 connections **does not increase database capacity**; it mostly increases threads waiting on connections or queues.

Observe:

- **Connection pools**: in-use connections, idle connections, acquisition wait time.
- **I/O latency**: p50/p95/p99 and timeout rates.
- **Executor queues**: size, task age, rejection counts.
- **Concurrent requests** and downstream capacity.
- **Blocked/waiting threads** and memory overhead.
- **Retries/circuit breakers**: synchronized retries can worsen overload storms.

Set a **finite queue size** and choose an overflow policy. `Executors.newFixedThreadPool(n)` is convenient for learning, yet uses an unbounded `LinkedBlockingQueue` in its factory configuration; under sustained load, tasks can accumulate excessively. Never implicitly assume “fixed n threads” means memory/queues are bounded.

### 10.1. Policies when the I/O pool is overloaded

A `ThreadPoolExecutor` with an `ArrayBlockingQueue` bounds **running + queued** tasks. When full, options include:

- **AbortPolicy**: throws `RejectedExecutionException`, suitable when callers can return “busy / 503 / retry later.”
- **CallerRunsPolicy**: runs the task on the submitting thread; creates backpressure, **yet can block request/event-loop threads**, so it is not safe by default.
- **Custom rejection policy**: can control admission, though it must avoid dropping a task while leaving its future uncompleted forever.
- **Semaphore/Rate limiter**: blocks or rejects before submission, suitable when resources require limiting concurrent requests.

Choose policies per SLA and system requirements. Never let the system silently drop critical work while callers assume success.

## 11. Java 17+ Runnable: Bounded I/O Queue and Overload Rejection

Create the file **`BoundedIoExecutorDemo.java`**:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedIoExecutorDemo {
    static int waitForRelease(
            CountDownLatch started, CountDownLatch release) {
        started.countDown();
        try {
            release.await();
            return 1;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("interrupted", ex);
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        ThreadPoolExecutor io = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            CompletableFuture<Integer> first =
                    CompletableFuture.supplyAsync(
                            () -> waitForRelease(
                                    started, release), io);

            // Ensure the worker is already occupied by first.
            started.await();

            // Second task queues, waiting for the sole worker.
            CompletableFuture<Integer> second =
                    CompletableFuture.supplyAsync(
                            () -> 2, io);

            boolean rejected = false;
            try {
                CompletableFuture.supplyAsync(
                        () -> 3, io);
            } catch (RejectedExecutionException ex) {
                rejected = true;
            }

            System.out.println("Third rejected: " + rejected);
            release.countDown();
            System.out.println("Results: "
                    + first.join() + ", " + second.join());
        } finally {
            release.countDown();
            io.shutdown();
            if (!io.awaitTermination(3, TimeUnit.SECONDS)) {
                io.shutdownNow();
            }
        }
    }
}
```

Run:

```bash
javac --release 17 BoundedIoExecutorDemo.java
java BoundedIoExecutorDemo
```

**Stdout:**

```text
Third rejected: true
Results: 1, 2
```

**Why is the test deterministic?**

- `started.await()` guarantees the first task **is occupying the worker** before proceeding.
- `ArrayBlockingQueue<>(1)` holds the second task, leaving the pool full for the third task.
- `AbortPolicy` causes the third `supplyAsync` call to throw `RejectedExecutionException` at submission time; the code catches it and prints `true`.
- `release.countDown()` unblocks the first task; the second task runs and returns 2.
- `finally` opens the latch even on error, then calls `shutdown` and `awaitTermination` to prevent JVM hangs.
- Pool/queue sizes here are **demo** configurations, not production capacity targets.

**Lesson:** Separating CPU/I/O pools is necessary but not sufficient; you must also handle requests exceeding capacity. In API services, turn rejections into meaningful overload responses rather than letting requests proceed as if accepted.

## 12. Timeouts, Exceptions, and Cancellation: Completing a Future Does Not Stop I/O

A blocking I/O task may fail to respond or take many seconds. Distinguish the available tools:

| API / Strategy | Role | Warning |
| --- | --- | --- |
| HTTP/JDBC/socket connect/read/query timeout | Bounds actual I/O at the source | Usually the primary way to release resources |
| `CompletableFuture.orTimeout(t, unit)` | Completes future **exceptionally** with `TimeoutException` past deadline | **Does not guarantee running I/O is interrupted** |
| `completeOnTimeout(value, t, unit)` | Completes future with fallback value past deadline | Can mask failures if fallback looks like complete data to users |
| `future.get(t, unit)` | Caller waits up to a duration before throwing `TimeoutException` | Does not implicitly cancel/stop background task |
| `exceptionally(fn)` | Converts failure into fallback result | Runs non-async; keep handler lightweight |
| `handle((value,error)->...)` | Branches on success/failure | Never swallow real errors silently |
| `whenComplete((value,error)->...)` | Observes for logging/metrics | Does not turn errors into success |
| `cancel(true)` on `CompletableFuture` | Requests cancelled completion | Interrupt flag **has no effect** on standard `CompletableFuture` |

**Easy-to-miss trap:** `CompletableFuture.cancel(true)` is not like `FutureTask.cancel(true)` for an interrupt-managed worker. The `CompletableFuture` Javadoc explicitly states `mayInterruptIfRunning` **has no effect** on this future type because interrupts are not used to control processing. `orTimeout` also does not immediately close sockets or return connections to pools.

Therefore, **configuring timeouts on the source I/O library** is mandatory if resources must be freed on time. Depending on the API, you may need explicit HTTP request/JDBC statement cancellation, closing resources, or proper cooperative cancellation/interruption.

### 12.1. Exceptions propagate through the chain

If `supplyAsync` throws `IllegalStateException`, normal dependent stages do not execute. The future completes exceptionally; `join` at the boundary throws `CompletionException` wrapping the cause. `get` throws `ExecutionException` and may throw `InterruptedException`. In handlers, record the **root cause** without losing stack traces or treating every failure as a timeout.

Never re-run the entire I/O task inside `exceptionally` for unbounded retries: that can create retry storms when downstream is failing. Retries need max attempts, appropriate exponential backoff/jitter, an overall deadline, and **idempotent** operations.

## 13. Java 17+ Runnable: `CompletableFuture` Failure and Timeout

Create the file **`CompletableFutureFailureDemo.java`**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class CompletableFutureFailureDemo {
    public static void main(String[] args) {
        ExecutorService io =
                Executors.newSingleThreadExecutor();

        try {
            CompletableFuture<String> failed =
                    CompletableFuture.supplyAsync(() -> {
                        throw new IllegalStateException(
                                "downstream failure");
                    }, io);

            CompletableFuture<String> handled =
                    failed.exceptionally(ex -> "fallback");

            System.out.println("Fallback: "
                    + handled.join());

            // Uncompleted future: illustrates timeout,
            // does not represent a cancelled I/O operation.
            CompletableFuture<String> never =
                    new CompletableFuture<>();

            CompletableFuture<String> timeout =
                    never.orTimeout(
                            25, TimeUnit.MILLISECONDS)
                            .exceptionally(ex -> "timed-out");

            System.out.println("Timeout: "
                    + timeout.join());
            System.out.println("Source failed: "
                    + failed.isCompletedExceptionally());
        } finally {
            io.shutdown();
        }
    }
}
```

Run with Java 17+:

```bash
javac --release 17 CompletableFutureFailureDemo.java
java CompletableFutureFailureDemo
```

**Stdout:**

```text
Fallback: fallback
Timeout: timed-out
Source failed: true
```

**Scope of the example:** `orTimeout` was added in **Java 9**, so this program cannot compile under `--release 8`. It is valid on Java 17 and current JDKs. `never` is a future with no real I/O task attached; the demo only shows **how a future completes on timeout**, not proving HTTP request cancellation.

When moving to production, configure simultaneously: I/O client timeouts, overall pipeline deadlines, resource release mechanisms, fallback policies, and error/timeout metrics. `exceptionally` does not distinguish `TimeoutException` from other errors in the demo; production code usually separates them if handling differs.

## 14. Blocking I/O vs. True Async APIs: Do Not Wrap Futures in Futures

If a library already offers an async API:

```java
CompletableFuture<HttpResponse<String>> response =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<Parsed> parsed =
        response.thenApplyAsync(
                httpResponse -> parseExpensive(
                        httpResponse.body()),
                cpuExecutor);
```

This is **architectural illustrative code, not standalone runnable**: `client`, `request`, `cpuExecutor`, and `Parsed`/`parseExpensive` are undeclared. `HttpClient.sendAsync` has existed since Java 11 and returns `CompletableFuture`. There is no need for a separate platform worker just to call `sendAsync(...)` and wait on it.

**Counter-example to avoid:**

```java
CompletableFuture<String> bad =
        CompletableFuture.supplyAsync(
                () -> client.sendAsync(
                        request,
                        HttpResponse.BodyHandlers.ofString())
                        .join()
                        .body(),
                ioExecutor);
```

This is a **counter-example depending on hypothetical client/request**, not recommended code. It uses an I/O pool thread to **block at `join`**, even though the source API already supports asynchronicity.

**When should `supplyAsync` be used for I/O?** When you genuinely must call a **blocking** API, such as a synchronous JDBC repository or synchronous `HttpClient.send`. When a library already returns a `CompletionStage` or reactive publisher with its own scheduling/backpressure, integrate according to that library's contract.

### 14.1. JDBC does not become non-blocking just via `CompletableFuture`

`CompletableFuture.supplyAsync(repository::findAll, ioExecutor)` **does not turn JDBC into non-blocking I/O**. It merely moves the blocking JDBC call from the caller onto a worker. JDBC connections and transactions must still be managed as before, and shifting operations across threads can affect thread-bound contexts (transactions, security, MDC).

Check your actual framework regarding thread-bound transactions/contexts. Never take a **non-thread-safe** transaction object or connection and use it concurrently across multiple workers. If the framework provides its own executor, transaction boundaries, or async repository APIs, respect its contract.

## 15. Java 21+: Virtual Threads for Blocking I/O

Since **Java 21**, virtual threads are an official feature. `Executors.newVirtualThreadPerTaskExecutor()` creates **one virtual thread per task**, useful for many tasks spending most of their time waiting on I/O. A virtual thread can be unmounted from its carrier platform thread by the runtime when supported blocking APIs are called, allowing the platform carrier to run other tasks.

Key points:

1. Virtual threads **do not make CPU computations run faster**. CPU-bound tasks remain limited by physical CPU.
2. A virtual-thread executor **does not bound virtual thread counts like a fixed pool**. Since there can be very many virtual threads, you still need to **bound request/connection/DB concurrency** with connection pools, `Semaphore`, rate limiters, or admission control.
3. **Never “pool virtual threads”** just to reuse them like platform threads. The recommended model is creating a virtual thread per task and bounding **real resources**.
4. Not every blocking library automatically leverages virtual threads optimally; inspect JDBC drivers, native/foreign calls, lock contention, and watch for carrier pinning if present.
5. Do not use virtual threads to wrap tight CPU loops expecting higher throughput; keep heavy CPU stages on a separate CPU executor as needed.
6. Java 17 **does not** have `Executors.newVirtualThreadPerTaskExecutor` or `Thread.isVirtual()`. The snippet below is **Java 21+ only**.

### 15.1. Java 21+ runnable: Virtual I/O + platform CPU

Create the file **`VirtualThreadIoDemo.java`** (requires **JDK 21+**):

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VirtualThreadIoDemo {
    static String simulateBlockingIo() {
        try {
            Thread.sleep(15);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
        return "I/O virtual: "
                + Thread.currentThread().isVirtual();
    }

    public static void main(String[] args) {
        try (ExecutorService io =
                     Executors.newVirtualThreadPerTaskExecutor();
             ExecutorService cpu =
                     Executors.newFixedThreadPool(1)) {

            CompletableFuture<String> result =
                    CompletableFuture.supplyAsync(
                            VirtualThreadIoDemo::simulateBlockingIo,
                            io)
                            .thenApplyAsync(
                                    value -> value
                                            + ", CPU virtual: "
                                            + Thread.currentThread()
                                                    .isVirtual(),
                                    cpu);

            System.out.println(result.join());
        }
    }
}
```

Compile and run with **Java 21+**, without `--release 17`:

```bash
javac VirtualThreadIoDemo.java
java VirtualThreadIoDemo
```

**Stdout:**

```text
I/O virtual: true, CPU virtual: false
```

**Explanation:** `supplyAsync` is dispatched to the executor creating a new virtual thread for I/O; the next CPU stage is dispatched to `Executors.newFixedThreadPool(1)` using a platform thread in the example. `Thread.sleep` is still merely simulating wait time, not benchmarking virtual-thread technology. The `true/false` output checks thread types, not proving latency/throughput improvements.

**Why use `try-with-resources` in Java 21+?** `ExecutorService` has a `close` method in modern JDKs, enabling structured closing. For the Java 17 examples above, `shutdown`/`awaitTermination` are used because they must compile on Java 17.

### 15.2. Do virtual threads replace all `CompletableFuture`s?

**No.** Virtual threads make sequential-style I/O-waiting code easier to read and can scale well when many requests wait. `CompletableFuture` helps **model dependencies, fan-out/fan-in, async handling, and exception stages**. Both tools can complement each other, yet you should not force every async API to become blocking just because virtual threads exist; keep the model matching your libraries and application complexity.

Virtual threads are especially fitting if a service primarily uses blocking APIs and must serve many concurrent requests. When you already have an efficient non-blocking client, do not assume switching to virtual threads is always faster. Use **profiling, load tests, and metrics** instead of broad generalizations.

## 16. Concurrency Limits: Distinguishing Thread Counts, Queues, and Resources

Suppose a service allows only 20 database connections:

- An 8-thread CPU executor creates no extra connections.
- A 100-thread I/O executor can leave many threads **waiting for connections**.
- A virtual-thread executor can spawn thousands of concurrent tasks, yet still only 20 queries get connections to run.
- Combined application queues and connection pool queues can push latency excessively high.

A clear mechanism when using virtual threads is a **`Semaphore`** to limit downstream calls:

```java
Semaphore permits = new Semaphore(20);

String callLimitedService() throws InterruptedException {
    permits.acquire();
    try {
        return blockingCall();
    } finally {
        permits.release();
    }
}
```

This is an **illustrative method pattern inside a class**, without declaring `blockingCall()` or `permits` as a field; requires `import java.util.concurrent.Semaphore`. In real implementations, place `permits` at service-shared scope rather than creating a new semaphore per request; also handle interruption, permit-acquisition timeouts, rate limits, and other resource cases.

**You do not always need an external semaphore around a database connection pool** if the connection pool already strictly governs that exact resource. However, if a downstream API has a different quota (e.g., 10 concurrent requests) or each request takes multiple connections, a semaphore/rate limiter can be helpful.

### 16.1. Admission control and backpressure

A system that merely “sets a huge queue so requests aren't dropped” typically causes failures to arrive **later** while consuming memory. Instead:

- Bound in-flight requests/tasks.
- Have timeouts/deadlines **covering queue wait time too** if SLAs impose an overall deadline.
- Monitor queue depth, queue wait time, active workers, completion time, and rejections.
- Reject overload early and clearly, or apply retries with backoff when business semantics allow.
- Isolate queues of critical dependencies so one failing downstream cannot drag down other workloads.

When a queue is full, `RejectedExecutionException` can be thrown immediately at the `supplyAsync(..., executor)` call. It does not necessarily become an **exceptional completion inside `CompletableFuture`**, because the future may never have been created and returned. Calling code needs a strategy for **both submission errors and in-stage errors**.

## 17. Propagating Context, Transactions, and Observability Across Executors

Switching between an I/O executor and a CPU executor means stages can run on **different threads**.

**Do not automatically assume:**

- A `ThreadLocal` set on the request thread still holds its value on I/O/CPU workers.
- MDC/tracing context travels intact across every `thenApplyAsync`.
- Framework security contexts or transactions follow `CompletableFuture` automatically.
- Non-thread-safe Connections/EntityManagers/Sessions can be shared across workers without boundaries.
- Thread names are stable request IDs.

Framework-appropriate solutions:

1. Attach **correlation ID / request ID** explicitly to pipeline data or use framework-supported context propagation.
2. Separate transaction boundaries sensibly; do not push a thread-bound transaction onto another thread unless the API supports it.
3. Close connections/streams within their exact usage scope (`try-with-resources`), preventing resources from accidentally outliving requests.
4. Monitor I/O and CPU stages separately; log root causes, not just `CompletionException` messages.
5. Never write unit tests asserting `ForkJoinPool` worker index thread names, as schedulers can change.

In the opening demo, thread names were used solely to **prove which executor was chosen**; they are not a security mechanism, request tracker, or ordering guarantee.

## 18. How to Measure Effectiveness Properly: Throughput, Latency, and Fairness

When comparing “shared `commonPool`” vs. “separate CPU/I/O,” run a controlled load test:

| Metric | Analytical expectation |
| --- | --- |
| Throughput | Successful requests/s within acceptable SLA |
| End-to-end latency p50/p95/p99 | Are queues and downstreams slowing down most requests? |
| CPU utilization & run queue | Is CPU underutilized or overloaded/context-switching? |
| Active I/O workers / virtual tasks | Counts running, waiting, waiting on resources |
| CPU queue wait | Are CPU stages stalled by I/O? |
| I/O queue wait | Are slow downstreams piling up tasks? |
| Timeout/rejection/error rate | Are there overloads, retry storms, or resource leaks? |
| Heap/GC/threads | Is higher concurrency causing excessive memory cost? |
| Connection pool wait/saturation | Is the real bottleneck at the DB? |
| Fairness / isolation | Is workload A dragging down workload B? |

**Never benchmark with a `Thread.sleep(100)` loop and claim you measured real I/O.** Sleep only simulates waiting; real behavior is shaped by socket timeouts, TLS, serialization, connection pools, network variability, and server capacity. For CPU, use substantial computations, warm-up, realistic data, and tools like **JMH** for micro conclusions alongside **end-to-end load tests**.

### 18.1. Practical tuning process

Start by **classifying stages** via a profiler. Create dedicated executors with clear bounds; set I/O deadlines and rejection policies. Observe under load high enough to expose queuing. Then tune CPU executor size, I/O concurrency, queue capacity, and connection pools independently—changing one variable in a controlled manner to identify sources of improvement or regression. Test slow/failing downstreams, traffic spikes, and application shutdown as well.

Do not optimize by increasing thread counts before understanding the bottleneck. If CPU saturation is already maxed out, adding I/O threads will not solve heavy computation; if the DB connection pool is the bottleneck, a bigger CPU pool will not help either.

## 19. Common Mistakes

1. **Putting blocking I/O into `CompletableFuture.supplyAsync(...)` without an executor** and thinking it gets an isolated pool: by default it typically uses `commonPool`.
2. **Calling `thenApply(cpuHeavy)` and assuming it runs on a CPU pool:** non-async stages choose no dedicated executor.
3. **Calling `thenApplyAsync(cpuHeavy)` without an executor** and trusting it follows the previous I/O executor: it usually reverts to the default executor/`commonPool`.
4. **Sharing one small fixed pool for CPU and blocking I/O:** workers can saturate from waiting requests.
5. **Creating a new executor per request** without shutting it down: wastes threads/resources and causes management issues.
6. **Calling `join()` inside a CPU worker for a child task on the same single-thread executor:** can deadlock.
7. **Wrapping `HttpClient.sendAsync` in `supplyAsync(...join...)`:** needlessly turns non-blocking into blocking.
8. **Thinking `CompletableFuture` makes JDBC non-blocking:** it only shifts the blocking call to another thread.
9. **Scaling I/O workers infinitely to raise throughput:** downstreams, connection pools, and resources remain bounded.
10. **Thinking `newFixedThreadPool(n)` has a bounded queue:** the default factory uses an unbounded queue.
11. **Thinking a small thread pool automatically caps total requests:** queues can accumulate unboundedly if unconfigured.
12. **Using `CallerRunsPolicy` on an event loop carelessly:** the caller can get dragged into blocking work.
13. **Not catching `RejectedExecutionException` at submission time:** there may be no future yet to handle via `exceptionally`.
14. **Using `orTimeout` and thinking sockets/JDBC immediately cancel:** future timeout does not interrupt I/O.
15. **Using `cancel(true)` on `CompletableFuture` trusting it interrupts the underlying task:** this implementation does not use interrupts to control processing.
16. **Setting a timeout only on the whole future while ignoring connect/read/query timeouts:** source resources may stay held.
17. **Creating infinite retries inside `exceptionally`:** can amplify load right when downstream is overloaded.
18. **Skipping resource cleanup because the pipeline is async:** connections, streams, and statements must still close per lifecycle.
19. **Assuming non-async callbacks always run on the same thread as the previous stage:** if the future already completed, the caller may run the callback.
20. **Believing virtual threads existed in Java 8 or Java 17:** official since Java 21.
21. **Believing virtual threads speed up CPU:** they mainly help scale tasks waiting on I/O.
22. **Pooling virtual threads like platform-thread workers:** use per-task virtual threads and bound real resources.
23. **Assuming virtual threads eliminate connection pool limits:** no, connections remain finite resources.
24. **Using blocking JDBC/HTTP in stages of a non-blocking framework without checking the event loop:** can block the event loop, causing severe degradation.
25. **Assuming `commonPool` can never handle blocking:** depends on implementation and `ForkJoinPool.managedBlock`, yet never use that as an excuse to push blocking I/O onto the shared pool by default.
26. **Ignoring container CPU quotas:** `availableProcessors` is a starting point, not a rigid optimal quota.
27. **Assuming higher concurrency always lowers latency:** it can simply increase queue wait and contention.
28. **Putting heavy CPU work inside `whenComplete` just for logging:** callbacks can stall the task-completing worker.
29. **Ignoring `ThreadLocal`/MDC/transaction context across thread hops:** tracing or transactions can break.
30. **Comparing one-off timings with `Thread.sleep` and declaring an optimization:** no substitute for benchmarks and load testing.

## 20. Design and Code Review Checklist

Before merging a `CompletableFuture` pipeline combining CPU and I/O, verify:

- [ ] Are stages classified: **CPU-bound**, **blocking I/O**, **non-blocking API**, **lightweight glue**?
- [ ] Are all significant blocking calls placed on an I/O executor (or suitable virtual-thread model) instead of accidentally blocking the CPU pool/`commonPool`?
- [ ] Do all heavy CPU stages select an appropriately sized executor via `thenApplyAsync`/`thenCombineAsync` or equivalent?
- [ ] Are non-async `thenApply` callbacks kept free of prolonged computations or blocking I/O?
- [ ] Are `join/get` calls inside workers waiting on child tasks of the same executor avoided?
- [ ] Is `thenCompose` used to flatten dependent futures instead of nested futures or blocking?
- [ ] Is I/O concurrency bounded according to downstream connections/resources with bounded queues/admission control?
- [ ] Is `RejectedExecutionException` handled at submission time, not only as a stage error?
- [ ] Are real HTTP/JDBC/socket timeouts **and** end-to-end deadlines present?
- [ ] Are error/fallback/retry policies clear without losing root causes?
- [ ] Do executors have application-level lifecycles with `shutdown`/`awaitTermination` as appropriate, never created unboundedly?
- [ ] Are non-blocking APIs like `sendAsync` handled separately from blocking APIs like `send`?
- [ ] If using virtual threads, have **Java 21+** runtime, downstream resources, and CPU task scope been verified?
- [ ] Are correlation IDs and security/transaction contexts propagated per framework contract?
- [ ] Are queue depth, queue wait, active tasks, p95/p99 latency, timeouts, and rejections metered?
- [ ] Are overload, failure, timeout, shutdown, deadlock risks, and output determinism tested?
- [ ] Have benchmarks/load tests been run before claiming optimal sizing?

A code review does not just count `CompletableFuture` or `Async` in method names. It must clarify **which stage can block for how long, which executor it uses, which bounds govern it, and who cleans up resources on failure**.

## 21. Java 17+ Automated Verification for Executor Separation

Create the file **`CpuIoBoundaryChecks.java`**. The program verifies CPU/I/O execution across two separate executors via thread-name prefixes, while also checking computed results and future states; does not depend on JVM `-ea` flag:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public class CpuIoBoundaryChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static ThreadFactory named(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task ->
                new Thread(task, prefix + sequence.incrementAndGet());
    }

    public static void main(String[] args) {
        ExecutorService io =
                Executors.newSingleThreadExecutor(named("io-"));
        ExecutorService cpu =
                Executors.newSingleThreadExecutor(named("cpu-"));

        try {
            CompletableFuture<String> ioStage =
                    CompletableFuture.supplyAsync(
                            () -> Thread.currentThread().getName(),
                            io);

            CompletableFuture<String> cpuStage =
                    ioStage.thenApplyAsync(
                            threadName -> threadName + " -> "
                                    + Thread.currentThread().getName(),
                            cpu);

            String route = cpuStage.join();
            check(route.startsWith("io-"),
                    "I/O stage on wrong executor");
            check(route.contains(" -> cpu-"),
                    "CPU stage on wrong executor");
            System.out.println("Executor routing: PASS");

            CompletableFuture<Long> calculate =
                    CompletableFuture.supplyAsync(() -> {
                        long sum = 0;
                        for (int i = 1; i <= 10_000; i++) {
                            sum += i;
                        }
                        return sum;
                    }, cpu);

            check(calculate.join() == 50_005_000L,
                    "wrong CPU result");
            System.out.println("CPU result: PASS");

            CompletableFuture<String> left =
                    CompletableFuture.supplyAsync(
                            () -> "a", io);
            CompletableFuture<String> right =
                    CompletableFuture.supplyAsync(
                            () -> "b", io);
            CompletableFuture<String> combined =
                    left.thenCombineAsync(
                            right, String::concat, cpu);

            check("ab".equals(combined.join()),
                    "wrong fan-in result");
            System.out.println("Fan-in: PASS");
            System.out.println("All checks: PASS");
        } finally {
            io.shutdown();
            cpu.shutdown();
        }
    }
}
```

Run:

```bash
javac --release 17 CpuIoBoundaryChecks.java
java CpuIoBoundaryChecks
```

**Stdout:**

```text
Executor routing: PASS
CPU result: PASS
Fan-in: PASS
All checks: PASS
```

**Test limitations:** Thread-name prefixes only check that stages were submitted to the expected executors; they cannot prove the system will achieve high throughput or never deadlock under real workloads. Also test bounded queues/rejection (`BoundedIoExecutorDemo`), failure/timeout (`CompletableFutureFailureDemo`), and real load tests in an appropriate environment.

## 22. Review Questions

1. Why might `ForkJoinPool.commonPool()` not be the right place to run batches of blocking HTTP/JDBC calls?
2. How do `supplyAsync(fn)` and `supplyAsync(fn, ioExecutor)` differ?
3. Does `thenApply(fn)` always run on the thread completing the previous stage?
4. To ensure heavy CPU parsing goes onto a CPU executor, which API should be used?
5. Does `thenApplyAsync(fn)` without an executor automatically inherit the I/O executor from the preceding `supplyAsync`?
6. How does `thenCompose` differ from `thenApply` when the callback returns `CompletableFuture`?
7. What risk arises if a task on a single-thread executor creates a child task on the same executor and calls `join`?
8. Why can a fixed thread pool of `n` workers still consume unbounded memory when downstream is slow?
9. Can `RejectedExecutionException` at submission time occur before `supplyAsync` returns a future?
10. Do `CompletableFuture.orTimeout` and `cancel(true)` guarantee closing sockets immediately?
11. If an HTTP client already offers `sendAsync`, should you call `sendAsync(...).join()` inside `supplyAsync`?
12. Are virtual threads most helpful for CPU-bound work or blocking I/O?
13. Do virtual threads turn a 20-connection database pool into 200 connections?
14. If the CPU stage is isolated, yet a `whenComplete` callback performs slow blocking logging, can the system still be slowed down?
15. To measure the effectiveness of separating pools, which metrics matter beyond total runtime of one demo?
16. Will two code blocks using `ThreadLocal` automatically see the same context after switching executors?

**Answer hints:** (1) `commonPool` is a shared resource; blocking holds workers and can slow other tasks. (2) The second overload explicitly selects an executor. (3) No; if the future is already completed, the registering caller may run the callback. (4) `thenApplyAsync(fn,cpuExecutor)`. (5) No, it usually uses default/`commonPool`. (6) Compose flattens the child future rather than nesting futures. (7) Deadlock/starvation because the worker waits on a task needing that very worker. (8) The default factory uses an unbounded queue. (9) Yes. (10) No; real I/O/client cancellation and timeouts are needed. (11) No, it makes a worker block on an already-async future. (12) Blocking I/O; they do not accelerate CPU computation. (13) No, connections remain finite. (14) Yes, non-async callbacks can stall the completing thread. (15) Throughput, p95/p99, active/queue wait, rejection/timeout, CPU, memory, downstream pools. (16) Not by default; framework-appropriate context propagation is required.

**Conclusion:** Separating CPU-bound tasks from blocking I/O in `CompletableFuture` is about **managing execution placement and system capacity**, not just adding the `Async` suffix. Use `supplyAsync(..., ioExecutor)` for blocking APIs, `thenApplyAsync(..., cpuExecutor)`/`thenCombineAsync(..., cpuExecutor)` for heavy computation, `thenCompose` to keep dependency graphs non-blocking, and manage bounded queues, rejections, deadlines, errors, shutdown, and context. With **Java 21+**, virtual threads help scale blocking I/O models yet **do not make CPUs faster and do not remove resource bounds**. Deterministic tests prove routing correctness; benchmarks/load tests guide real-world sizing.

## Current Official Java Documentation

- `CompletableFuture` — async/default executor, `thenApplyAsync`, `thenCombineAsync`, `thenCompose`, `orTimeout`, `cancel`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- `CompletionStage` — synchronous/asynchronous callback rules, composition: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html
- `Executor` / `ExecutorService` — task execution, lifecycle, and shutdown: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html
- `Executors` — factories for fixed pools, thread factories, and virtual threads: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html
- `ThreadPoolExecutor` — queues, sizing, and rejection policies: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html
- `ForkJoinPool` — common pool, work stealing, and blocking warnings: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- `Semaphore` — concurrency limiting via permits: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Semaphore.html
- Java 21+ virtual threads (current Oracle documentation): https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html
- `HttpClient` — blocking `send` and `sendAsync`: https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html
