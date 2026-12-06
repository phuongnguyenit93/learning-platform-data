# Separating CPU-bound Processing from I/O-waiting Operations

## 1. Why Separate the Two Types of Work?

In the **DATA_PROCESSING** module, a pipeline typically reads data from files, databases, or APIs; then **normalizes, filters, transforms, joins, groups, and aggregates** it using Java Collections and the Stream API. These steps do not consume machine resources in the same way:

- **CPU-bound work:** spends time computing, such as parsing millions of records, encrypting, validating rules, transforming objects, summing, or grouping large datasets.
- **I/O-bound work:** spends most of its time waiting for responses from files, sockets, HTTP, databases, or storage systems. When making synchronous I/O calls, a Java thread can be blocked even when the CPU has nothing to compute.

If both types of tasks are placed into the same small thread pool, threads waiting on I/O can occupy all slots needed by CPU tasks. Conversely, if too many compute tasks are started concurrently, the system may constantly context-switch, reducing efficiency and slowing down other tasks.

**Separating CPU and I/O** means establishing execution bounds and queue management policies appropriate for each kind of work. Asynchrony helps coordinate waiting and result processing; **it does not mean a single CPU task will automatically run faster**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish compute time, I/O wait time, synchronous operations, and asynchronous APIs.
2. Design a pipeline using separate `Executor` instances for I/O reading and CPU processing.
3. Use `CompletableFuture` to hand off work between stages without blocking compute threads.
4. Bound concurrent tasks, manage errors, timeouts, and thread pool lifecycles.
5. Measure and verify effectiveness in batch processing; recognize issues arising in streaming or distributed systems.

## 2. CPU-bound vs. I/O-bound: Looking at Where Time Is Actually Spent

| Criterion | CPU-bound | I/O-bound |
| --- | --- | --- |
| Most of the time spent | Executing computations on the CPU | Waiting for external systems to respond |
| Examples in a pipeline | Parsing data, computing hashes, complex normalization, aggregation | Reading files, querying DBs, calling REST APIs, writing to object storage |
| Increasing thread count | Usually only beneficial up to near the number of usable CPU cores | Can increase concurrent pending requests, if external systems can handle it |
| Risk when increased excessively | CPU contention, context switching, memory pressure | Connection exhaustion, file descriptor exhaustion, timeouts, long queues |
| Key metrics | CPU utilization, task execution time, throughput | Wait time, in-flight requests, connection pool, timeouts |

A single task can be **mixed**: reading a page of data from a DB, parsing it, filtering, and then writing the result. Therefore, the most useful way to classify work is **by stage**, rather than assigning a single fixed label to the entire pipeline.

Order processing example:

```text
Read file / call API           -> I/O wait
Parse and normalize records    -> CPU usage
Look up supplementary data     -> may wait on I/O
Join, groupingBy, sum          -> CPU and memory usage
Write results                  -> I/O wait
```

**Synchronous/asynchronous** describes how the timing of result availability is coordinated; **blocking/non-blocking** describes the waiting behavior of an operation. For example, `CompletableFuture.supplyAsync(() -> Files.readAllLines(...), ioPool)` provides an asynchronous interface to the caller, yet `Files.readAllLines` itself remains a **blocking** I/O operation on a thread from `ioPool`.

## 3. Architecture Model: Separating Two Execution Zones

A straightforward design uses two `ExecutorService` instances:

```mermaid
flowchart LR
    A["Input: path / request"] --> I["I/O executor"]
    I --> B["Read file, DB, blocking HTTP"]
    B --> F["CompletableFuture: data ready"]
    F --> C["CPU executor"]
    C --> D["Parse, normalize, filter, aggregate"]
    D --> R["Result Future"]
    R --> E["Send response / write output"]
```

The separation point lies where data from an external source is ready for the computation step:

- **I/O executor** handles calls that may block. The concurrency level must be calculated based on machine limits and external service capacity.
- **CPU executor** handles transformation and aggregation. For heavy compute tasks, thread count typically starts near the number of CPU cores allocated to the process and is tuned according to actual measurements.
- **Queues and in-flight limits** prevent input from arriving faster than it can be processed.
- **Futures** express dependencies between stages: run CPU only after I/O finishes, without holding a thread waiting on `get()` or `join()` during the handoff.

With truly asynchronous APIs, such as a non-blocking HTTP client, a dedicated thread is not necessarily required just to wait on I/O. You still need to limit concurrent requests and can use a separate executor for CPU processing when data returns.

## 4. Complete Java Example: Reading CSV on the I/O Pool, Aggregating on the CPU Pool

The following example uses **Java 11+**, suitable for batch applications reading small or bounded-size CSV files. The `sales.csv` file has the structure:

```csv
region,amount
HN,120000
HCM,80000
HN,250000
DN,45000
```

The program reads the file on the I/O executor, then normalizes regions and sums amounts on the CPU executor. It returns the result via `CompletableFuture<Map<String, Long>>` instead of blocking at the stage transition.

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
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class SeparateCpuIoDemo {
    private static CompletableFuture<Map<String, Long>> processFile(
            Path path, ExecutorService ioPool, ExecutorService cpuPool) {

        // Stage 1: may block waiting on the filesystem.
        CompletableFuture<List<String>> loaded =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return Files.readAllLines(path, StandardCharsets.UTF_8);
                    } catch (IOException ex) {
                        throw new UncheckedIOException("Cannot read " + path, ex);
                    }
                }, ioPool);

        // Stage 2: pure computation on the loaded data.
        return loaded.thenApplyAsync(SeparateCpuIoDemo::aggregate, cpuPool);
    }

    private static Map<String, Long> aggregate(List<String> lines) {
        Map<String, Long> totalByRegion = new HashMap<>();

        for (String line : lines) {
            String normalized = line.trim();
            if (normalized.isEmpty() ||
                    normalized.equalsIgnoreCase("region,amount")) {
                continue;
            }

            String[] parts = normalized.split(",", -1);
            if (parts.length != 2 || parts[0].trim().isEmpty()) {
                throw new IllegalArgumentException("Invalid CSV line: " + line);
            }

            String region = parts[0].trim().toUpperCase(Locale.ROOT);
            long amount = Long.parseLong(parts[1].trim());

            // Accumulate with long overflow check.
            totalByRegion.merge(region, amount, Math::addExact);
        }
        return totalByRegion;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println("Usage: java SeparateCpuIoDemo sales.csv");
            return;
        }

        int cpuThreads = Math.max(1,
                Runtime.getRuntime().availableProcessors());
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(cpuThreads);

        try {
            CompletableFuture<Map<String, Long>> report =
                    processFile(Paths.get(args[0]), ioPool, cpuPool);

            // Wait only at the outermost boundary of the batch application.
            Map<String, Long> totals = report.get(30, TimeUnit.SECONDS);
            System.out.println(totals);
            // Example: {HCM=80000, DN=45000, HN=370000}
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
            if (!ioPool.awaitTermination(10, TimeUnit.SECONDS)) {
                ioPool.shutdownNow();
            }
            if (!cpuPool.awaitTermination(10, TimeUnit.SECONDS)) {
                cpuPool.shutdownNow();
            }
        }
    }
}
```

The class above can be saved as `SeparateCpuIoDemo.java`, compiled with `javac SeparateCpuIoDemo.java`, and run by passing the CSV file path. This is an illustrative example; the task at this step is solely writing documentation, and creating Java files in the project is not required.

### Execution Flow Analysis

1. `supplyAsync(..., ioPool)` schedules the file read operation on `ioPool`. The thread calling `processFile` receives a `CompletableFuture` immediately without waiting for the data to finish loading.
2. `thenApplyAsync(..., cpuPool)` is triggered only after the read step completes successfully. The computation work is then scheduled on `cpuPool`.
3. If reading the file fails, the Future transitions to completed exceptionally; the aggregation stage will not run.
4. `get(30, TimeUnit.SECONDS)` waits at the **outer coordination point** for the command-line example. It may throw `InterruptedException`, `ExecutionException`, or `TimeoutException`.
5. The `finally` block requests shutdown on both executors and awaits termination with a timeout. `shutdownNow()` only **attempts to interrupt** running tasks; it does not guarantee every I/O operation will stop immediately.

**Limitation of the example:** `Files.readAllLines` loads the entire file into memory; it is unsuitable for large files or unbounded data sources. For large datasets, read **in chunks** and pass chunks to the CPU stage, or use a streaming mechanism that bounds the number of pending chunks. Even with separated executors, this example also does not bound queue size if `processFile` is called continuously for a very large number of files.

## 5. Properly Understanding `CompletableFuture` Methods

| Method | Execution Thread and Meaning |
| --- | --- |
| `supplyAsync(supplier, executor)` | Schedules a value-producing task on the specified executor |
| `thenApply(fn)` | Transforms the result when the previous step completes; the callback may run immediately on the thread that completed the previous step or the thread registering the callback |
| `thenApplyAsync(fn, executor)` | Schedules the transformation on the specified executor; suitable when switching to a CPU pool |
| `thenCompose(fn)` | Chains a function returning a `CompletionStage` into a flat asynchronous sequence, avoiding nested Futures |
| `thenCombine(other, fn)` | Combines the results of two Futures once both have completed |
| `allOf(futures...)` | Creates a completion barrier when all input Futures have finished; does not collect values by itself |
| `whenComplete((value, error) -> ...)` | Logs, records metrics, or releases permits; not the right place to mask errors |
| `exceptionally(fn)` | Recovers with a fallback value on error; use carefully when missing report data is unacceptable |
| `get()` / `join()` | **Blocks the calling thread** when the result is not yet ready; typically placed at the final synchronization boundary |

**Common pitfall:** using `thenApply(SeparateCpuIoDemo::aggregate)` instead of `thenApplyAsync(..., cpuPool)` can cause the CPU aggregation task to run directly on the **I/O thread** that just finished reading. That occupies the I/O pool with compute work, defeating the separation goal.

Similarly, `CompletableFuture.supplyAsync(task)` without an executor argument typically uses `ForkJoinPool.commonPool()` in standard environments. Long-running blocking I/O operations should not be placed onto the common pool by default because they can contend with other application tasks. When resource control is required, pass an explicit executor.

### Fan-out and Fan-in: Reading Multiple Sources Then Merging

If you need to process multiple independent files, you can create one Future per file and wait for all of them to finish:

```java
// Assume files is a List<Path>, and ioPool and cpuPool are already created.
List<CompletableFuture<Map<String, Long>>> parts = files.stream()
        .map(path -> processFile(path, ioPool, cpuPool))
        .collect(java.util.stream.Collectors.toList());

CompletableFuture<Void> all = CompletableFuture.allOf(
        parts.toArray(new CompletableFuture<?>[0])
);

CompletableFuture<Map<String, Long>> combined =
        all.thenApplyAsync(ignored -> {
            Map<String, Long> merged = new HashMap<>();
            for (CompletableFuture<Map<String, Long>> part : parts) {
                // all completed successfully, so join does not have to wait.
                part.join().forEach(
                        (region, amount) ->
                                merged.merge(region, amount, Math::addExact)
                );
            }
            return merged;
        }, cpuPool);
```

This snippet is suitable when the file list is **finite and controlled**. `allOf` expresses the dependency without tying up a thread just waiting on each Future. If any Future fails, the `thenApplyAsync` step after `allOf` will not run unless errors are explicitly handled beforehand. In real systems, creating thousands of Futures at once can still overload queues.

## 6. Sizing Executors Based on Task Characteristics

There is no single thread pool configuration optimal for every application. Typical starting points are:

- **CPU pool:** approximately the number of CPU cores allocated to the process, followed by measuring throughput, CPU utilization, latency, and garbage collection impact. In containerized environments, pay attention to actual CPU limits.
- **I/O pool:** can be larger than the CPU pool when most wait time is blocking I/O, while respecting DB connection limits, API rate limits, bandwidth, and file descriptor limits.
- **Queue:** queue capacity should be bounded so that when a source pushes data too fast, the application has signals to slow down, reject, or wait for admission.
- **In-flight task count:** bounded independently from thread count, especially when each task can spawn multiple child Futures or hold significant memory.

For example, do not assume "an 8-core CPU means opening 200 compute threads will process faster." When all threads continuously use CPU, far more threads than cores typically causes CPU contention and excessive context switching. Conversely, having only 8 threads in a pool for blocking I/O where each request waits hundreds of milliseconds may underutilize external system capacity.

### Note: `newFixedThreadPool` Does Not Bound Its Queue

`Executors.newFixedThreadPool(n)` fixes the thread count, but uses a **practically unbounded queue at the API level**, so pending work can still grow and exhaust memory.

One option for applications needing stable load handling is configuring `ThreadPoolExecutor` with a bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int cpuThreads = Math.max(1, Runtime.getRuntime().availableProcessors());
ThreadPoolExecutor boundedCpuPool = new ThreadPoolExecutor(
        cpuThreads,
        cpuThreads,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.AbortPolicy()
);
```

`AbortPolicy` throws `RejectedExecutionException` when the queue is full and no more work can be accepted. This is an **overload signal to handle**, not an error to ignore. For example, a request-receiving layer can return a controlled overload response; a batch layer can pause reading input and retry appropriately. Avoid infinite immediate retries, as that worsens the load.

### Limiting Concurrent Pipelines with a Semaphore

When reading many files, you can throttle at the **coordination layer** before creating too many pipelines:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Semaphore;
import java.util.concurrent.CompletableFuture;

Semaphore slots = new Semaphore(32);
List<CompletableFuture<Map<String, Long>>> tasks = new ArrayList<>();

for (Path path : files) {
    slots.acquire(); // Wait when 32 pipelines are already active.
    try {
        CompletableFuture<Map<String, Long>> task =
                processFile(path, ioPool, cpuPool);
        task.whenComplete((value, error) -> slots.release());
        tasks.add(task);
    } catch (RuntimeException ex) {
        // If creating/scheduling the Future fails immediately.
        slots.release();
        throw ex;
    }
}
```

This example limits the system to **32 incomplete pipelines** at a time. It assumes `files` is a finite list and coordination is performed by a thread responsible for intake; `slots.acquire()` intentionally blocks the **coordinator thread**, not CPU workers. In a real application, you must still await created Futures, manage errors, and shut down executors in the outer lifecycle. The number `32` is only an example parameter and must be tuned based on memory and data source capacity.

## 7. Error Handling, Timeouts, and Task Cancellation

Separating stages helps identify where an error originated, but does not by itself guarantee a task will complete:

| Scenario | Behavior to Understand | Resolution Approach |
| --- | --- | --- |
| File missing, read permission lost | `Files.readAllLines` throws `IOException` inside the I/O worker | Wrap or propagate the error with source context and let the Future complete exceptionally |
| Malformed CSV line | CPU stage throws `IllegalArgumentException` or `NumberFormatException` | Apply a rejection policy, record bad lines, or quarantine corrupted data |
| Waiting too long on source | Future may fail to complete within the expected time | Configure timeouts on I/O operations if supported by the API and set pipeline-level deadlines |
| CPU pool or I/O pool overloaded | Executor rejects submission or queue grows | Bound in-flight tasks, use bounded queues, return overload feedback |
| Cancelling `CompletableFuture` | Future is marked cancelled, but work already submitted to the executor may continue | Design cooperative cancellation, client timeouts, and resource cleanup |

Since Java 9, you can add a deadline to a Future:

```java
CompletableFuture<Map<String, Long>> timed =
        processFile(path, ioPool, cpuPool)
                .orTimeout(5, TimeUnit.SECONDS);

timed.whenComplete((result, error) -> {
    if (error != null) {
        System.err.println("Pipeline failed or timed out: " + error);
    }
});
```

`orTimeout` completes the Future exceptionally when the deadline is exceeded; **it does not guarantee immediate interruption or closing of a running blocking I/O call**. For HTTP/DB, configure client, query, and connection timeouts as well as limits at the source layer. For files, manage stream/reader lifecycles and how work stops when results are no longer needed.

### Do Not Mask Errors with Default Data

The following snippet can cause a report to silently miss data while looking successful:

```java
// Dangerous if used for financial reporting:
CompletableFuture<Map<String, Long>> unsafe =
        processFile(path, ioPool, cpuPool)
                .exceptionally(error -> java.util.Collections.emptyMap());
```

An empty map due to **no orders** is different from an empty map due to **failing to read the source**. When processing critical data, propagate errors to the coordination layer or return a result type containing `success`, `errors`, and valid/invalid record counts. Fall back only when business requirements explicitly accept partial data and provide clear indicators for verification.

## 8. Common Design Mistakes

### 8.1. Blocking the CPU Pool with I/O Calls

```java
// Defeats separation: blocking work runs on cpuPool.
CompletableFuture<List<String>> lines =
        CompletableFuture.supplyAsync(() -> {
            try {
                return Files.readAllLines(path, StandardCharsets.UTF_8);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        }, cpuPool);
```

If `readBlockingFile` is a synchronous I/O read function, CPU threads can sit idle waiting on files. Place the read on the I/O executor and use `thenApplyAsync(..., cpuPool)` for computation.

### 8.2. Calling `join()` Inside a CPU Worker to Wait on I/O

```java
// Avoid: ties up a CPU thread while the I/O Future is not ready.
CompletableFuture<Map<String, Long>> blocked =
        CompletableFuture.supplyAsync(() -> {
            List<String> lines = readFuture.join();
            return aggregate(lines);
        }, cpuPool);

// Prefer: express the dependency between the two stages.
CompletableFuture<Map<String, Long>> composed =
        readFuture.thenApplyAsync(SeparateCpuIoDemo::aggregate, cpuPool);
```

In this illustration, `readFuture` is an already-created read Future; the second approach schedules the CPU stage only when data is ready. For multi-step dependency chains where each step returns a Future, `thenCompose` avoids creating `CompletableFuture<CompletableFuture<T>>`.

### 8.3. Using `parallelStream` as a Substitute for Async I/O

`parallelStream()` splits and processes elements in parallel, typically backed by fork/join; it **does not turn blocking I/O APIs into non-blocking ones**, nor does it provide connection management, deadlines, or business-level in-flight limits. For workloads with many I/O calls, use concurrency and resource management dedicated to I/O; once data is in memory, `parallelStream` should also be carefully benchmarked before use in compute stages.

### 8.4. Creating Too Many Executors or Mismanaging Lifecycle

You do not need a new thread pool per record or per request: continuously creating and destroying threads wastes resources. Executors typically belong to the **service or batch job lifecycle**, created in small numbers, reused, and shut down cleanly when no work remains. Do not call `shutdown()` right after every `submit` if downstream stages still need to be scheduled on that pool.

### 8.5. Ignoring the Size of Intermediate Objects

Reading 100 files simultaneously and holding a `List<String>` for each file to pass to CPU processing can exhaust the heap even if the CPU pool only has 4 threads. Bound total pipelines, batch sizes, queues, and result memory. For unbounded sources, use a streaming model supporting **backpressure** instead of continuously loading data.

## 9. Java 21+: What Do Virtual Threads Solve?

**Virtual threads** (stabilized in Java 21) allow writing large numbers of synchronous I/O tasks in a style close to regular threads while reducing the cost of maintaining a platform thread per waiting task. For example:

```java
// Java 21+
try (var ioExecutor = java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    var future = ioExecutor.submit(
            () -> Files.readAllLines(path, StandardCharsets.UTF_8));
    var lines = future.get();
    // Heavy compute work still needs CPU-bounded parallelism control.
}
```

Virtual threads help scale the **number of I/O-waiting tasks**, but do not increase CPU cores; neither do they increase DB connection limits, remove rate limits, or prevent out-of-memory errors. They are not a way to speed up CPU algorithms. Even with virtual-thread I/O, you should still bound concurrent requests using connection pools, semaphores, or appropriate mechanisms; heavy CPU work should still be scheduled with bounded parallelism.

Virtual threads are not required to apply this lesson: the main example above uses `CompletableFuture` and traditional executors, working on Java 11.

## 10. Measuring Performance and Verifying Results

Never conclude a design is faster simply because it switched to async. Measure under realistic data volumes and characteristics:

| Metric | What to Observe |
| --- | --- |
| **Throughput** | Files or records completed per second |
| **Latency** | Time from receiving request to producing result; watch p95/p99 |
| **CPU utilization** | Is the CPU actually busy, or are threads mostly waiting on I/O? |
| **Queue depth / active threads** | Is the queue growing continuously or is the executor saturated? |
| **I/O wait time** | DB/HTTP latency, timeouts, file open/read/write times |
| **Heap and GC** | Size of intermediate data, memory growth with many tasks |
| **Correctness** | Input/output totals, error record counts, reconcilable groups and sums |

A meaningful test compares at least three configurations: a sequential synchronous pipeline; a pipeline with separate executors running a small task load; and a pipeline with properly tuned in-flight and queue bounds. Keep data, environment, and result criteria constant for comparison; distinguish queue wait time from actual processing time.

**Correctness verification** is just as important as performance. The CSV example in Section 4 must produce `HN=370000`, `HCM=80000`, `DN=45000`. Results must not depend on Future completion order or `HashMap` iteration order. When merging parallel groups, avoid mutating a shared `HashMap` from multiple tasks; produce independent per-file results and merge in a controlled step or use an appropriate concurrent structure.

## 11. Distinguishing Batch, Streaming, and Distributed Processing

- **Batch:** has a finite set of files or records. I/O and CPU tasks can be created in waves, results finalized once all stages complete, errors handled, and final reports written.
- **Streaming:** data arrives continuously. CPU/I/O separation is still needed, along with bounded buffers, **backpressure**, state policies, time *windows*, and late-event handling. `CompletableFuture` alone does not provide all of those mechanisms.
- **Distributed:** one or more machines process data partitions. Beyond local CPU/I/O separation, consider network transfer cost, load partitioning, event ordering, retries, duplicates, idempotency, and cross-node result verification.

In pipelines with a **join** step, data from two sources may arrive at different rates. You must define whether the join waits for both sources, whether timeouts apply, how long state is retained, and the policy when one side lags. Assigning different executors solves only part of that coordination problem.

## 12. Design Checklist

1. **Separate stages:** which step executes CPU work, which calls I/O, and does any step do both?
2. **Choose executors explicitly:** blocking reads use an I/O executor; heavy transforms/aggregations use a CPU executor.
3. **Express dependencies via Futures:** use `thenApplyAsync` and `thenCompose`, avoiding `get()/join()` inside workers.
4. **Bound load:** determine thread counts, queues, in-flight requests, connection pools, and intermediate data memory.
5. **Handle errors and deadlines:** separate I/O errors, data errors, and overload errors; place timeouts at the right layers and define cleanup rules.
6. **Manage lifecycles:** share executors within the proper scope and shut them down when the job or service terminates.
7. **Verify:** measure throughput, latency, and resource usage; reconcile aggregated results against source data in both normal and failure cases.

**Key takeaway:** separating CPU-bound from I/O-bound work is how you **place each stage onto the right execution mechanism**. `CompletableFuture` connects stages asynchronously; executors and load limits keep resource usage under control. Result correctness, error-handling rules, and real-world measurements determine whether a pipeline is reliable in production.
