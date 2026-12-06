# Splitting Work into `Callable` Tasks and Receiving Results via `Future`

In the **Java Async** chapter of the **DATA_PROCESSING** module, we learn how to split a dataset into independent parts, process them on a thread pool, and collect results for aggregation. This technique is especially effective for normalization, filtering, transformation, data validation, and batch computations. It also lays the foundation for understanding task orchestration, state, error handling, and load control in more complex data processing pipelines.

After this lesson, you will be able to:

- Distinguish `Runnable`, `Callable<V>`, `ExecutorService`, and `Future<V>`.
- Split a batch into independent tasks, submit them to a thread pool, and safely gather results.
- Handle `InterruptedException`, `ExecutionException`, `TimeoutException`, and task cancellation.
- Recognize when `Future.get()` blocks the calling thread, how to apply timeouts, and how to shut down an executor.
- Evaluate the limits of this approach when data is large, load is unstable, or streaming/distributed processing is required.

## 1. Why Split Work into Tasks?

Suppose a service receives 100,000 transactions per hour. Each transaction must be validated, normalized, computed, and then combined into a report. A sequential approach is simple:

```text
Read data → validate each transaction → compute each transaction → sum totals → export report
```

When transactions are independent, we can split the list into smaller batches. Each batch is processed by a task returning a local result; the coordinator thread simply collects and merges those results:

```mermaid
flowchart LR
    A["Input batch"] --> B["Split into sub-batches"]
    B --> C1["Callable batch 1"]
    B --> C2["Callable batch 2"]
    B --> C3["Callable batch 3"]
    C1 --> F1["Result Future 1"]
    C2 --> F2["Result Future 2"]
    C3 --> F3["Result Future 3"]
    F1 --> R["Aggregate"]
    F2 --> R
    F3 --> R
    R --> O["Final result"]
```

**Crucial condition:** Tasks must have clear data boundaries. If two tasks increment a shared counter or mutate a shared list together, they can cause race conditions. To start safely, let each task **read immutable data** and **return its own result**, then merge results on a single thread.

Concurrent processing is not always faster: creating many tasks incurs overhead, and the aggregation step can still become a bottleneck. Batch splitting pays off when processing volume is large enough and the parts are genuinely independent.

## 2. Four Core Components to Understand

| Component | Role | Key Detail |
| --- | --- | --- |
| `Runnable` | Describes work with no return value via `run()` | `run()` cannot declare checked exceptions |
| `Callable<V>` | Describes work producing a result of type `V` via `call()` | `call()` may declare `throws Exception` |
| `ExecutorService` | Accepts, schedules, and runs tasks on worker threads | Thread count and executor lifecycle must be managed |
| `Future<V>` | Represents a result that may become available in the future | `get()` waits for completion; supports inspection, cancellation, and timeouts |

Minimal definition:

```java
@FunctionalInterface
public interface Callable<V> {
    V call() throws Exception;
}
```

Example computation:

```java
Callable<Integer> calculate = () -> 20 + 22;

ExecutorService pool = Executors.newSingleThreadExecutor();
try {
    Future<Integer> result = pool.submit(calculate);
    System.out.println(result.get()); // 42
} finally {
    pool.shutdown();
}
```

This snippet resides inside a method declaring `throws InterruptedException, ExecutionException` or wrapping it in appropriate `catch` blocks. `submit` returns a `Future` almost immediately, whereas `get` waits for the task to complete if the result is not yet ready.

**Distinguishing `execute` and `submit`:**

- `execute(Runnable)` submits a task for execution and returns no `Future`.
- `submit(Callable<V>)` returns `Future<V>`, enabling retrieval of the value or exception.
- `submit(Runnable)` returns `Future<?>`, where `get()` normally returns `null` upon success; observing failures still requires calling `get()`.

`Callable` does not create a new thread by itself. A task runs only when invoked directly or accepted by an executor. In this lesson we use an executor to bound thread count and avoid creating a new `Thread` per record.

## 3. How Does `Future` Work?

`Future` is a *handle* for tracking the result of a submitted task. Common operations:

| Method | Meaning | Note |
| --- | --- | --- |
| `get()` | Waits until a result or error is available | Can block indefinitely |
| `get(timeout, unit)` | Waits up to a bounded duration | Throws `TimeoutException` when expired; **does not cancel** the task |
| `isDone()` | Finished via success, failure, or cancellation | Does not mean the outcome succeeded |
| `isCancelled()` | Cancellation request was accepted | Does not guarantee running code stopped immediately |
| `cancel(true)` | Requests cancellation, optionally interrupting the running thread | Task must cooperate with interruption |

Typical lifecycle:

```text
submit(task)
    └─ Future not yet complete
         ├─ task succeeds → get() returns value
         ├─ task throws error → get() throws ExecutionException
         └─ cancelled successfully → get() throws CancellationException
```

`isDone() == false` does not tell whether the task is queued or actively running. `isDone() == true` likewise does not indicate the cause of termination; to retrieve the value or exception, call `get()` (or check `isCancelled()` first if needed).

When `Future.get()` returns normally, memory writes made by the task before completion have a *happens-before* relationship with actions in the calling thread after `get()`. However, this does not make concurrent updates to a shared object safe; you still need to avoid sharing mutable state or apply proper synchronization.

## 4. Complete Example: Batch Revenue Processing

Suppose the pipeline has normalized transactions into records with `id` and `amountVnd`. We split the list into batches of two elements, each `Callable<Long>` summing one batch. All partial totals are combined on the main thread using `Math.addExact` to detect integer overflow.

The code below runs on **JDK 17 or higher** using only the Java standard library:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BatchRevenueExample {
    record Transaction(String id, long amountVnd) {}

    public static void main(String[] args) {
        List<Transaction> transactions = List.of(
            new Transaction("A01", 125_000),
            new Transaction("A02", 75_000),
            new Transaction("A03", 200_000),
            new Transaction("A04", 50_000),
            new Transaction("A05", 40_000)
        );

        ExecutorService executor = Executors.newFixedThreadPool(3);
        List<Future<Long>> futures = new ArrayList<>();
        boolean completed = false;

        try {
            int batchSize = 2;
            for (int start = 0; start < transactions.size(); start += batchSize) {
                int end = Math.min(start + batchSize, transactions.size());
                List<Transaction> batch =
                    List.copyOf(transactions.subList(start, end));

                Callable<Long> task = () -> {
                    long batchTotal = 0L;
                    for (Transaction transaction : batch) {
                        if (Thread.currentThread().isInterrupted()) {
                            throw new InterruptedException("Task was requested to stop");
                        }
                        if (transaction.amountVnd() < 0) {
                            throw new IllegalArgumentException(
                                "Negative amount at " + transaction.id()
                            );
                        }
                        batchTotal = Math.addExact(
                            batchTotal, transaction.amountVnd()
                        );
                    }
                    return batchTotal;
                };

                futures.add(executor.submit(task));
            }

            long grandTotal = 0L;
            for (Future<Long> future : futures) {
                long partialTotal = future.get(2, TimeUnit.SECONDS);
                grandTotal = Math.addExact(grandTotal, partialTotal);
            }

            completed = true;
            System.out.println("Total revenue = " + grandTotal + " VND");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Result collection thread interrupted");
        } catch (TimeoutException e) {
            System.err.println("Timed out waiting for a batch result");
        } catch (ExecutionException e) {
            System.err.println("Batch processing failed: " + e.getCause());
        } finally {
            if (!completed) {
                for (Future<Long> future : futures) {
                    future.cancel(true);
                }
            }

            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

With the sample data, the program prints:

```text
Total revenue = 490000 VND
```

Execution flow:

1. `newFixedThreadPool(3)` creates an executor with up to three concurrently running workers.
2. The loop partitions 5 transactions into 3 batches: two batches of 2 transactions and one batch of 1 transaction.
3. `List.copyOf` produces an unmodifiable batch list so tasks only read their input. The `Transaction` record has immutable fields.
4. `submit(task)` submits three `Callable` tasks to the executor and stores each `Future<Long>`.
5. Each task computes its own subtotal: `200000`, `250000`, and `40000`. Tasks can complete in any order.
6. The main thread calls `get` on each `Future` to gather all results, summing them to `490000`. Reading `futures` in list order does **not** mean the tasks ran sequentially.
7. On success, the executor is shut down cleanly; on error or timeout, `Future` instances are requested to cancel before shutdown.

**Design point:** Do not use a shared `grandTotal` variable mutated concurrently by workers. Each task returns its own result, and the merge step runs on a single thread. This *map (per batch) → reduce (merge results)* pattern fits batch processing well.

**Exception note:** In this example, execution errors inside `Callable` are wrapped in `ExecutionException`, with the cause obtained via `getCause()`. Other unchecked errors, such as `ArithmeticException` when summing overflows on the main thread, can still propagate directly. Real systems should log batch IDs, mark the batch failed, and decide whether to retry or route to an error handler; never treat a partial sum as the official result.

## 5. Timeouts, Cancellation, and Thread Interruption

### `get()` Can Block the Calling Thread

`Future` lets work run on another thread, yet `future.get()` **is still a blocking call**. Calling it immediately after each `submit` in the same loop unintentionally eliminates concurrency:

```java
// Inefficient: waits for the first task to finish before submitting the second.
for (Callable<Long> task : tasks) {
    Future<Long> future = executor.submit(task);
    process(future.get());
}

// Better for independent tasks: submit all first, then collect results.
List<Future<Long>> futures = new ArrayList<>();
for (Callable<Long> task : tasks) {
    futures.add(executor.submit(task));
}
for (Future<Long> future : futures) {
    process(future.get());
}
```

These illustrative snippets belong inside a method where `executor`, `tasks`, `process`, and required exception handling are already present.

### Per-Task Timeout Differs from Whole-Batch Timeout

In the full example, each `future.get(2, TimeUnit.SECONDS)` allows up to 2 seconds **from the moment `get` is called**. If you need to bound **the total result-collection time for the whole batch**, use a shared deadline:

```java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);
long grandTotal = 0L;

for (Future<Long> future : futures) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new TimeoutException("Batch exceeded 2 seconds");
    }
    grandTotal = Math.addExact(
        grandTotal, future.get(remaining, TimeUnit.NANOSECONDS)
    );
}
```

`System.nanoTime()` is suitable for measuring elapsed intervals without being affected by wall-clock adjustments. For short practical deadlines like this example, this addition and subtraction serves relative timing properly.

### Cancellation Is Cooperative

`future.cancel(true)` can send an interrupt signal to the executing thread; it does not forcibly kill arbitrary Java code. Long-running compute tasks should check `Thread.currentThread().isInterrupted()` or handle `InterruptedException` from blocking calls. If you catch `InterruptedException` and cannot rethrow it, restore the flag via `Thread.currentThread().interrupt()` and exit cleanly.

For I/O tasks, interrupt latency and cancellability depend on the library, I/O type, and timeouts on the operation itself. `Future.cancel` does not replace timeouts for network, database, or external API calls.

## 6. Reading and Handling Errors Properly

| Situation | Behavior on `get` | Handling Approach |
| --- | --- | --- |
| Task succeeds | Returns `V` | Validate result, merge into batch |
| `Callable.call()` throws exception | `ExecutionException` | Inspect `getCause()`, attach batch ID, record failure, consider retry |
| Waiting thread is interrupted | `InterruptedException` | Restore interrupt flag, stop waiting, cancel remaining work as needed |
| Wait exceeds timeout | `TimeoutException` | Handle SLA violation, proactively call `cancel(true)` if result is no longer needed |
| `Future` was cancelled | `CancellationException` (unchecked) | Treat result as unusable; apply cancellation policy |

Key principles:

- Do not catch `Exception` and return a default `0` or empty list: real errors can silently turn into incorrect report data.
- Retries need bounded attempt counts, backoff intervals, and recoverable error conditions. When tasks have side effects such as DB writes, account for idempotency to avoid duplicate writes.
- If one batch fails, explicitly decide whether the entire batch fails or partial results are permitted by policy. Never silently treat a sum missing batches as a valid total.
- Do not ignore `InterruptedException`: the coordinator thread may be receiving a stop signal due to system shutdown or request cancellation.
- For a cancelled `Future`, `isDone()` still returns `true`; never use it alone to conclude successful completion.

## 7. In What Order Should Results Be Collected?

When collecting via a loop over `List<Future<V>>`, you **wait in submission order**, even if task B actually finishes before task A. This is convenient when results must align positionally with input data, though it can delay processing results that are already ready.

Java offers alternatives:

| API | Characteristic | When to Use |
| --- | --- | --- |
| `submit` + list of `Future` | Submit individually, manage each result directly | Need to associate tasks with IDs and per-task cancellation policies |
| `invokeAll(tasks)` | Submit entire group, wait for all to finish, return `Future` list in input order | Batch must finish completely before merging; inspect each `get()` to see errors |
| `invokeAll(tasks, timeout, unit)` | Wait up to a group deadline; request cancellation for unfinished tasks on expiration | Want to bound total runtime of the entire group |
| `ExecutorCompletionService<V>` | Retrieve `Future` in **completion order** via `take()`/`poll()` | Want to process fast batch results as soon as each finishes |
| `CompletableFuture<V>` | Supports composing and chaining result-processing stages | Pipelines with dependent steps needing composition |

Example using `invokeAll` inside a method with an existing executor and job list:

```java
List<Callable<Long>> jobs = List.of(
    () -> 100L,
    () -> 250L,
    () -> 50L
);
List<Future<Long>> results = executor.invokeAll(jobs);

long total = 0L;
for (Future<Long> future : results) {
    total = Math.addExact(total, future.get());
}
// total = 400
```

`invokeAll` waits for all tasks in the group to complete or be cancelled; it does not directly throw exceptions raised inside individual `Callable` tasks. Those failures still surface when calling `get()` on the corresponding `Future`.

To process results as soon as each finishes, use `ExecutorCompletionService`:

```java
ExecutorCompletionService<Long> completion =
    new ExecutorCompletionService<>(executor);

for (Callable<Long> job : jobs) {
    completion.submit(job);
}
for (int i = 0; i < jobs.size(); i++) {
    Future<Long> finished = completion.take();
    process(finished.get());
}
```

`take()` blocks until one task completes. This does not preserve input order; if you need to correlate back to transactions or batches, include a `batchId` in the result and reconcile by ID.

## 8. Designing for Large-Scale Data Processing

### Choosing Batch Size and Thread Pool Size

One task per record usually creates excessive object allocation and scheduling overhead. Conversely, splitting into too few batches leaves workers idle. Start with a meaningful batch size (e.g., hundreds or thousands of records depending on per-record cost), benchmark, and tune.

- **CPU-bound** (parsing, normalization, heavy math): worker count should generally stay near usable CPU cores, tuned by real measurements.
- **I/O-bound** (service calls, DB queries): may need more concurrent waiting tasks than cores, while respecting DB/API and connection pool limits.
- **Memory-bound**: increasing concurrency can increase memory usage or GC pressure; monitor data retained across `Future` objects and queues.

`Executors.newFixedThreadPool(n)` bounds worker threads, yet uses an unbounded task queue by default. If the producer submits faster than workers drain over a long period, the queue can grow uncontrollably. In production, consider `ThreadPoolExecutor` with a bounded queue, rejection policy, or backpressure:

```java
ExecutorService boundedExecutor = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

This snippet requires importing `java.util.concurrent.ThreadPoolExecutor` and `java.util.concurrent.ArrayBlockingQueue`. `CallerRunsPolicy` lets the submitting thread execute the task itself when both pool and queue are saturated (while the executor is still running), slowing the producer. You can also choose an explicit rejection policy so the caller handles overload. Always shut down the executor when finished.

### Keeping Data and State Explicit

- Validate and normalize input before batching, or have each batch return both valid records and error records in a structured result object.
- Never let multiple `Callable` tasks append to a shared `ArrayList` or update a plain `HashMap` without synchronization.
- Attach `batchId`/`partitionId` and processed record counts to results to verify completeness and detect missing or duplicate processing.
- When writing results to a DB or queue, define clear transaction boundaries, retry rules, and safe re-execution semantics.
- Never submit child tasks to the same small pool and immediately wait via `get()` inside a worker if all workers could end up blocked waiting; that design risks **thread starvation deadlock**.

`Callable` and `Future` in these examples execute only on threads within **a single JVM**. They do not solve cross-machine partitioning, message delivery guarantees, checkpointing, window/event-time processing, or state recovery in streaming and distributed systems. Those capabilities require corresponding architectures or frameworks.

## 9. Verifying Results and Common Pitfalls

When implementing parallel processing, reconcile results against a sequential baseline on the same data and test these scenarios:

| Test Scenario | Expected Behavior |
| --- | --- |
| Empty input | Total equals 0, no hang, executor still shuts down |
| Single element / count not divisible by batch size | Final partial batch is not dropped |
| Large values causing `long` overflow | Error detected, never silently returns wrong result |
| Invalid record | Batch fails and follows defined error policy |
| One batch slower than timeout | Timeout signaled and resources cancelled/reclaimed appropriately |
| Coordinator thread interrupted | Signal not swallowed; interrupt restored and exits cleanly |
| Multiple tasks running concurrently | Correct result regardless of completion order |
| Input rate exceeds processing capacity | Queue/memory bounded or backpressure applied |

Mistakes to avoid include calling `get()` too early, assuming `isDone()` means success, treating `cancel(true)` as an instant kill, omitting `shutdown()`, splitting tasks too finely, and merging results via shared mutable variables.

## 10. Practice Exercises

1. **Transaction statistics:** Replace the `Long` return type with `record BatchStats(long count, long total, long rejected)`. Each `Callable<BatchStats>` validates transactions, returning valid count, rejected count, and total amount. Merge results and verify `count + rejected` equals input row count.
2. **Slow batch and timeout:** Add a task simulating delay with `TimeUnit.SECONDS.sleep(3)`. Set a 1-second timeout, observe `TimeoutException`, request task cancellation, and verify resources are cleaned up.
3. **Completion order:** Have batches sleep for varying durations and compare collecting via `List<Future<?>>` versus `ExecutorCompletionService`. Include `batchId` to ensure results still map back to the right source even when arrival order changes.

**Key takeaway:** `Callable<V>` defines value-returning work, `ExecutorService` orchestrates execution, and `Future<V>` manages waiting, retrieval, or cancellation. For data processing pipelines, split work into independent batches, return local results, merge with verification, and properly manage timeouts, errors, resources, and load control.
