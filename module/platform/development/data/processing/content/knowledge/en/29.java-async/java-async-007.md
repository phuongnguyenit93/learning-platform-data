# Passing Explicit Executors for Resource-Bounded Work

## 1. Why Choose an Executor Instead of Letting Java Decide?

In the **DATA_PROCESSING** module, a pipeline typically reads data, normalizes, filters, transforms, joins, groups, and aggregates results using **Java Collections and the Stream API**. When moving stages to asynchronous execution, the system must decide **where work runs**, **how many tasks run concurrently**, and **what happens under overload**.

Java allows writing:

```java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> calculate());
```

Without passing an `Executor`, asynchronous tasks usually run on `ForkJoinPool.commonPool()`. This is a shared process-wide resource pool. If `calculate()` reads large files, makes blocking HTTP calls, or performs heavy computations, it can contend with unrelated work, making measurement and load isolation difficult. Depending on runtime configuration, Java may use a different fallback mechanism instead of the common pool; never build a resource contract on this default.

By **passing an explicit `Executor`**, you declare directly in code: "how many threads this stage may use and how tasks queue." This is a foundational technique for load control in batch pipelines, reducing cross-task interference, and clarifying lifecycle ownership.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `Executor`, `ExecutorService`, and `ThreadPoolExecutor`.
2. Choose the exact overloads accepting an `Executor` in `CompletableFuture`.
3. Configure thread bounds, queue capacities, and rejection behaviors.
4. Separate thread pools for blocking I/O and CPU computation; bound in-flight requests further when needed.
5. Handle overload, exceptions, cancellation, timeouts, shutdown, and pipeline result verification.

## 2. Distinguishing Three Execution Management Components

| Component | Role | Key Point |
| --- | --- | --- |
| `Executor` | Minimal `execute(Runnable)` contract to submit work | Specifies nothing about thread count, queue, or lifecycle |
| `ExecutorService` | Extends `Executor` with `submit`, `shutdown`, `awaitTermination`, ... | Suitable for worker pools that must be created, used, and shut down cleanly |
| `ThreadPoolExecutor` | Implementation configuring `corePoolSize`, `maximumPoolSize`, queue, thread factory, and rejection policy | Useful when exact thread bounds and queue capacities are needed |

An `Executor` defines **how callbacks execute**, not the number of concurrent HTTP requests, database connections, or memory usage. For example, an async non-blocking HTTP API may dispatch requests and wait for responses without holding a thread continuously; limiting callback threads to 4 **does not mean** only 4 requests are in flight. To bound external resources, combine executors with connection pools, semaphores, rate limiters, or appropriate coordination.

## 3. `CompletableFuture` Methods Accepting an Explicit Executor

```java
Executor ioExecutor = ...;
Executor cpuExecutor = ...;

CompletableFuture<Input> source =
        CompletableFuture.supplyAsync(() -> readBlocking(), ioExecutor);

CompletableFuture<Output> processed =
        source.thenApplyAsync(input -> compute(input), cpuExecutor);
```

Key API methods:

| API | Usage with Executor |
| --- | --- |
| `supplyAsync(supplier, executor)` | Schedules a value-producing function |
| `runAsync(runnable, executor)` | Schedules a task that returns no value |
| `thenApplyAsync(fn, executor)` | Passes the result to a transformation step on the chosen executor |
| `thenAcceptAsync(consumer, executor)` | Consumes the result without returning a value |
| `thenRunAsync(action, executor)` | Runs a follow-up action without using the previous value |
| `thenComposeAsync(fn, executor)` | Schedules the function that creates and flattens a new stage into the pipeline |
| `thenCombineAsync(other, fn, executor)` | Combines two stages once both complete, scheduling the combiner on the executor |
| `handleAsync(fn, executor)` | Handles both success and failure on the chosen executor |
| `whenCompleteAsync(action, executor)` | Runs the observation callback for result or error on the chosen executor |

**Distinguishing `thenApply` and `thenApplyAsync`:**

```java
CompletableFuture<Parsed> a =
        readFuture.thenApply(raw -> parse(raw));

CompletableFuture<Parsed> b =
        readFuture.thenApplyAsync(raw -> parse(raw), cpuExecutor);
```

With `thenApply`, the callback may run directly on the thread that completed the previous stage or the thread registering the callback. If that is an I/O thread, heavy `parse` work can tie up the I/O thread longer than intended. `thenApplyAsync(..., cpuExecutor)` explicitly expresses **scheduling the parse step on the CPU executor**.

Conversely, tiny callbacks that only increment counters or switch status often fit the non-`Async` variant. Not every step needs a thread switch. However, when **resource isolation and predictable execution placement** matter, specify the `Executor` right at the boundary of the resource-intensive step.

> **Remember:** `thenComposeAsync` controls where the *stage-creating function* executes, while the asynchronous work inside the returned stage still depends on whichever executor/client that inner stage uses.

## 4. Executors with Bounded Threads and Queues

`Executors.newFixedThreadPool(4)` limits workers to 4 threads, yet uses an unbounded task queue at the API level. Submitting work faster than workers drain can grow memory usage continuously while thread count stays at 4.

To **bound both thread count and queued tasks**, use `ThreadPoolExecutor` with a bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.ThreadFactory;

public static ExecutorService newBoundedExecutor(
        String prefix, int threads, int queuedTasks) {

    AtomicInteger sequence = new AtomicInteger();
    ThreadFactory factory = task ->
            new Thread(task, prefix + "-" + sequence.incrementAndGet());

    return new ThreadPoolExecutor(
            threads,
            threads,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queuedTasks),
            factory,
            new ThreadPoolExecutor.AbortPolicy()
    );
}
```

For example, `newBoundedExecutor("io", 4, 16)` permits at most 4 **running** tasks in the pool and at most 16 **waiting** tasks in the queue. When both fill up, `AbortPolicy` rejects new submissions with `RejectedExecutionException`. This signals overload so the system can throttle input intake.

### Why Rejection Policies Matter

| Policy | Behavior | Operational Consequence |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Appropriate when overload must be reported explicitly to callers |
| `CallerRunsPolicy` | Submitting thread executes the task itself when the pool is running and saturated | Slows down fast producers, yet dangerous if the caller is an event loop, UI thread, or latency-sensitive handler |
| `DiscardPolicy` | Silently drops rejected tasks without error | Causes silent data loss; unsuitable for pipelines requiring complete verification |
| `DiscardOldestPolicy` | Drops the oldest queued task and retries submission | Can lose earlier tasks; requires very explicit business contracts |

With `CompletableFuture`, **silent discard** policies are especially dangerous: downstream stages may never execute to complete expected results. For data processing, prefer **observable rejection** or active blocking/throttling at the intake layer.

## 5. Java 11 Example: Passing Explicit I/O and CPU Executors

Suppose `sales.csv` contains:

```csv
region,amount
HN,120000
HCM,80000
HN,250000
DN,45000
```

The job reads the file (potentially **I/O-waiting**) and then normalizes regions and sums revenue (**CPU-bound**). The code below is a self-contained **Java 11+** program that can be placed in `ExplicitExecutorDemo.java` and run:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ExplicitExecutorDemo {
    private static ExecutorService boundedPool(
            String name, int workers, int queueCapacity) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory namedFactory = task ->
                new Thread(task, name + "-" + sequence.incrementAndGet());

        return new ThreadPoolExecutor(
                workers, workers, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                namedFactory, new ThreadPoolExecutor.AbortPolicy());
    }

    private static CompletableFuture<Map<String, Long>> processFile(
            Path path, Executor ioExecutor, Executor cpuExecutor) {

        CompletableFuture<List<String>> loaded =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return Files.readAllLines(path, StandardCharsets.UTF_8);
                    } catch (IOException ex) {
                        throw new UncheckedIOException(
                                "Cannot read file " + path, ex);
                    }
                }, ioExecutor);

        return loaded.thenApplyAsync(
                ExplicitExecutorDemo::aggregateByRegion,
                cpuExecutor
        );
    }

    private static Map<String, Long> aggregateByRegion(List<String> lines) {
        Map<String, Long> totals = new HashMap<>();

        for (String line : lines) {
            String value = line.trim();
            if (value.isEmpty() ||
                    value.equalsIgnoreCase("region,amount")) {
                continue;
            }

            String[] fields = value.split(",", -1);
            if (fields.length != 2 || fields[0].trim().isEmpty()) {
                throw new IllegalArgumentException(
                        "Invalid data line: " + line);
            }

            String region = fields[0].trim().toUpperCase(Locale.ROOT);
            long amount = Long.parseLong(fields[1].trim());
            totals.merge(region, amount, Math::addExact);
        }
        return totals;
    }

    private static void stop(ExecutorService pool) {
        pool.shutdown(); // Stop accepting new tasks.
        try {
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow(); // Attempt to interrupt running tasks.
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println("Usage: java ExplicitExecutorDemo sales.csv");
            return;
        }

        int cpuWorkers = Math.max(
                1, Runtime.getRuntime().availableProcessors());
        ExecutorService ioPool = boundedPool("io", 4, 16);
        ExecutorService cpuPool = boundedPool("cpu", cpuWorkers, 32);

        try {
            CompletableFuture<Map<String, Long>> future =
                    processFile(Paths.get(args[0]), ioPool, cpuPool);

            // Wait at the outermost boundary of the batch application.
            Map<String, Long> result = future.get(30, TimeUnit.SECONDS);
            System.out.println(new TreeMap<>(result));
            // {DN=45000, HCM=80000, HN=370000}
        } finally {
            stop(ioPool);
            stop(cpuPool);
        }
    }
}
```

### Execution Flow Analysis

1. `supplyAsync(..., ioExecutor)` schedules reading on the `io` pool. `Files.readAllLines` is blocking even though the outer API returns a `CompletableFuture`.
2. `thenApplyAsync(..., cpuExecutor)` places normalization and aggregation on the `cpu` pool once reading succeeds. If reading fails, aggregation does not run.
3. `Math.addExact` detects `long` overflow instead of silently returning wrapped totals.
4. `get(30, TimeUnit.SECONDS)` can block the **`main` thread**; this is acceptable at the final boundary of a batch example, yet never call `get()` inside a worker to await a child task.
5. Both pools are shut down in `finally`. `shutdownNow()` makes a best-effort interrupt request and does not guarantee immediate cancellation of all I/O.

In this example, reading the whole file keeps the focus on passing executors. For large files, `Files.readAllLines` consumes too much memory; switch to reading in **small batches** and bounding the number of batches awaiting computation. Limiting threads and queues alone is insufficient if each task retains huge intermediate objects.

### Resource Zone Diagram

```mermaid
flowchart LR
    A["File source / request"] --> B["I/O pool<br/>4 workers; queue 16"]
    B --> C["Blocking data read"]
    C --> D["CompletableFuture completes"]
    D --> E["CPU pool<br/>workers ~ cores; queue 32"]
    E --> F["Normalize, filter, grouping/aggregate"]
    F --> G["Result or error"]
    B -. "Queue full" .-> H["RejectedExecutionException"]
    E -. "Queue full" .-> H
```

In real pipelines, results may be collected using `Collectors.groupingBy(..., Collectors.summingLong(...))` once in memory, yet `collect()` itself should still execute on the CPU zone if the aggregation is heavy.

## 6. Two Distinct Bounds: Thread Pools and In-Flight Work

A common misconception is treating `newFixedThreadPool(4)` as capping total pending work at 4 requests. In reality, 4 requests can be executing while **vastly more** sit queued.

Suppose each pipeline reads a file, creates a large `List<String>`, and awaits the CPU pool. You must bound **the number of active (*in-flight*) pipelines**, not only per-pool thread counts.

A simple approach in a batch program with a **synchronous coordinator loop** uses `Semaphore`:

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Semaphore;

// Assumes processFile(...) is defined as in Section 5.
// files is a finite List<Path>, and both executors are already created.
Semaphore permits = new Semaphore(8);
List<CompletableFuture<Map<String, Long>>> futures = new ArrayList<>();

for (Path path : files) {
    permits.acquire(); // Wait on coordinator thread before creating more work.
    try {
        CompletableFuture<Map<String, Long>> task =
                processFile(path, ioPool, cpuPool);
        task.whenComplete((result, error) -> permits.release());
        futures.add(task);
    } catch (RuntimeException ex) {
        permits.release();
        throw ex;
    }
}

CompletableFuture<Void> all = CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0]));
all.join(); // Only at the coordinator boundary after submission.
```

This snippet caps **incomplete pipelines at 8**. When a pipeline finishes, its callback releases a permit so the loop can submit the next file. `whenComplete` guarantees permit release even when the Future completes with an error.

This bound is especially valuable when each pipeline retains substantial memory or holds connections. Still, `Semaphore(8)` **does not replace** database connection limits, per-second rate limits, or distributed coordination across processes. When reading from APIs or DBs, pair it with connection pools, rate limiters, or upstream backpressure signals.

**Limitation of this snippet:** if a task hangs forever, its `Semaphore` permit might never be released and the coordinator thread stalls. You need real timeouts at the I/O layer, stuck-task monitoring, and a batch cancellation strategy. On event-loop servers, never call blocking `acquire()` on the event loop; use non-blocking admission or coordinate on an appropriate thread.

## 7. Why Not Use the Default Executor for Every Step?

Compare two styles:

```java
// Lacks control over execution placement.
CompletableFuture<Summary> accidental =
        CompletableFuture.supplyAsync(() -> readFromDatabase())
                .thenApplyAsync(rows -> summarize(rows));

// Explicit resource contract.
CompletableFuture<Summary> deliberate =
        CompletableFuture.supplyAsync(
                () -> readFromDatabase(), ioExecutor)
                .thenApplyAsync(rows -> summarize(rows), cpuExecutor);
```

In the first style, both steps share the default executor for async stages; blocking DB reads can occupy workers needed elsewhere. In the second, you can independently tune threads, queues, overload handling, and metrics for each zone.

`readFromDatabase` and `summarize` are symbolic names in this comparison; a runnable complete example is in Section 5.

One nuance to note: when using **non-blocking I/O APIs** (such as an async HTTP client returning a Future without holding a worker thread during network wait), offloading the initiation lambda onto `ioPool` may not bound request concurrency as expected. Bound concurrency at the client or before dispatching the request, and shift **CPU-intensive response parsing** onto `cpuPool`:

```java
// client.sendAsync(...) performs truly asynchronous I/O.
// Per application needs, bound request count via semaphore/rate limiter
// before calling client.sendAsync(...).
CompletableFuture<Parsed> parsed =
        client.sendAsync(request, bodyHandler)
                .thenApplyAsync(
                        response -> parseBody(response.body()),
                        cpuExecutor
                );
```

Here `client`, `request`, `bodyHandler`, and `parseBody` are illustrative integration components initialized per the project's HTTP API.

## 8. Handling Overload and Executor Failures

### 8.1. `RejectedExecutionException` Can Occur at Different Times

Under `AbortPolicy`, if a pool is saturated or shut down, task submission can be rejected:

```java
try {
    CompletableFuture<Map<String, Long>> task =
            processFile(path, ioPool, cpuPool);
    // Use task or add to list awaiting results.
} catch (java.util.concurrent.RejectedExecutionException ex) {
    System.err.println("Overloaded while accepting file: " + path);
}
```

Remember: rejection during `supplyAsync` happens **synchronously**, whereas submitting a `thenApplyAsync` stage happens **later**, after the preceding stage finishes. In that delayed case, the output Future completes exceptionally. Therefore, wrapping only Future creation in `try/catch` is **not enough**.

```java
CompletableFuture<Map<String, Long>> task =
        processFile(path, ioPool, cpuPool);

task.whenComplete((result, error) -> {
    if (error != null) {
        System.err.println("Failed to process file " + path
                + ": " + error);
    }
});
```

For systems requiring data preservation, define explicitly when to **pause intake**, **retry with bounds**, **route work to a durable queue**, or **fail explicitly**. Never treat a rejected task as successfully processed.

### 8.2. Never Turn Every Failure into an Empty Result

```java
// Dangerous for financial reporting:
CompletableFuture<Map<String, Long>> silent =
        processFile(path, ioPool, cpuPool)
                .exceptionally(error -> java.util.Collections.emptyMap());
```

An empty map can mean "the file had zero records" or "the file was never processed." Without distinguishing them, final totals miss data while looking valid. Use a result object tracking success status, error counts, and failed files, or propagate exceptions to the coordinator.

### 8.3. Timeouts Do Not Guarantee Stopping Background Tasks

```java
// Java 9+
CompletableFuture<Map<String, Long>> timed =
        processFile(path, ioPool, cpuPool)
                .orTimeout(10, TimeUnit.SECONDS);
```

`orTimeout` completes the Future exceptionally on expiry, yet does not guarantee cancelling blocking I/O or interrupting the worker. For DB and HTTP, configure **real client/query timeouts**; for files, manage reader/stream closing and stop checks. Likewise, `CompletableFuture.cancel(true)` does not guarantee interrupting tasks already running in the pool.

### 8.4. Avoid Deadlocks from Waiting on the Same Pool

```java
// Deadlock risk on a single-thread pool:
pool.submit(() -> {
    java.util.concurrent.Future<Integer> inner =
            pool.submit(() -> 42);
    return inner.get(); // Sole worker waits on work queued behind it.
});
```

This warning snippet assumes `pool` is a single-worker `ExecutorService`. The right design **expresses dependencies via stages**, avoiding blocking workers waiting on tasks submitted to their own pool. If blocking `get()` is unavoidable, ensure the waiting thread and awaited task cannot starve each other.

## 9. Managing Executor Lifecycles

Executors are typically created at the **service or batch job scope** and reused across many tasks. Creating a fresh pool per record or request causes excessive threads, queues, and uncontrolled resource churn.

### When a Batch Application Exits

Standard sequence:

1. Stop accepting or submitting new work.
2. Track in-flight Futures, waiting for completion or recording failures explicitly.
3. Call `shutdown()` to reject new submissions while letting accepted tasks finish.
4. Use `awaitTermination(timeout, unit)` for a bounded wait; on expiration, consider `shutdownNow()` and reconcile unfinished tasks.
5. Close connections, files, and clients per their resource contracts.

A subtle trap when coordinating multiple executors is **shutting down the CPU pool too early**: a still-running I/O Future might attempt to submit its `thenApplyAsync` continuation to the CPU pool. If the CPU pool is already shut down, that stage is rejected. Thus, in real services, the orchestrator must know pipelines have finished or been cancelled before shutting down downstream pools.

### Standard Shutdown Helper

```java
static void shutdownGracefully(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

In Java 21+, `ExecutorService` extends `AutoCloseable`, supporting `try-with-resources`. On Java 11 as in our main example, call `shutdown()` / `awaitTermination()` explicitly.

## 10. Java 21 Specifics: Virtual Threads and Resource Limits

Virtual threads suit high-concurrency blocking I/O, yet **`Executors.newVirtualThreadPerTaskExecutor()` does not bound submitted task counts like a fixed pool**:

```java
// Java 21+, suitable when operations mainly wait on I/O.
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> blockingDatabaseQuery());
    var rows = future.get();
}
```

`blockingDatabaseQuery()` is an illustrative stub. Virtual threads avoid keeping an OS platform thread idle per waiting task, yet do not increase database connections, network bandwidth, or memory. To protect a DB limited to 8 connections, still bound active queries (e.g., connection pool or `Semaphore(8)`).

Do not use virtual threads to "speed up" heavy CPU computations: physical core counts remain fixed. When orchestrating parallelism for large transforms or groupings, still cap concurrency by CPU or use a dedicated compute executor.

## 11. Verifying Bounds and Measuring Performance

To confirm explicit executors solved the right problem, verify both performance **and correctness**.

| What to Measure | Verification Question |
| --- | --- |
| `activeCount` | How many threads in `ThreadPoolExecutor` are actively executing? |
| `getQueue().size()` | Does the queue grow continuously or hit its cap frequently? |
| Rejection count | Are tasks being rejected? Are they retried, errored, or handled by policy? |
| Throughput | How many files or records complete per second? |
| Latency p95/p99 | How long do tasks wait in queue vs. run I/O/CPU? |
| CPU, heap, GC | Does adding threads cause CPU contention or retain excessive intermediate data? |
| Connection/rate limits | Are DB/API targets hitting connection exhaustion or rate limits? |
| Output correctness | Do regional totals, error line counts, and missing file lists match source data? |

With `ThreadPoolExecutor`, quick snapshots are available:

```java
ThreadPoolExecutor pool = (ThreadPoolExecutor) ioPool;
System.out.println("active = " + pool.getActiveCount());
System.out.println("queued = " + pool.getQueue().size());
System.out.println("completed = " + pool.getCompletedTaskCount());
```

These numbers are **instantaneous snapshots**, not a substitute for proper metrics systems. Separate queue wait time, I/O time, and CPU time when measuring; looking only at total latency hides where the bottleneck lies.

The sample dataset in Section 5 must produce `HN = 370000`, `HCM = 80000`, `DN = 45000`. Results must stay invariant when changing worker counts. Also verify missing files, malformed lines, overflowing amounts, full queues, and single-stage failures.

### Notes on Batch, Streaming, and Distributed Systems

- **Batch:** bound active files/batches, compute workers, and record memory; record which files succeeded or failed before finalizing results.
- **Streaming:** inputs arrive continuously; backpressure, bounded state, windows, and late-event policies are needed. A bounded `Executor` **does not automatically create** windowed stateful streaming.
- **Distributed:** every node has its own executors; aggregate limits across nodes can overwhelm shared DBs/APIs. Enforce shared-layer quotas or distributed coordination, alongside retries, deduplication, idempotency, and output verification.

In pipelines with **joins**, one slow source can cause intermediate data to accumulate while awaiting its join partner. Bound the volume of records awaiting joins, not merely the threads running the join function.

## 12. Quick Decision Rules

1. **Identify work needing bounds:** CPU compute, blocking I/O reads, non-blocking APIs, or DB access.
2. **Choose matching Executors:** separate pools for distinct resource domains; pass them explicitly to `supplyAsync` and resource-intensive `...Async(..., executor)` stages.
3. **Configure bounded queues:** with `ThreadPoolExecutor`, bound capacity and define full-queue policy.
4. **Bound in-flight work at the source:** use semaphores, connection pools, or rate limiters when thread pools alone cannot protect downstream resources.
5. **Handle overload explicitly:** observable rejection, intake pause, or budgeted retries per business rules; never silently drop data.
6. **Protect lifecycles:** wait for stages depending on an executor before shutting it down; release I/O and clean up resources.
7. **Measure and verify:** monitor queue wait times, throughput, p95/p99, resource utilization, and reconcile aggregated outputs.

**Key takeaway:** passing an explicit `Executor` declares **which resource pool runs each piece of work**. Achieving genuine load control requires bounding **threads, queues, active pipelines, and external resources** together. That separation keeps data pipelines stable, observable, and easy to diagnose as workload scales.
