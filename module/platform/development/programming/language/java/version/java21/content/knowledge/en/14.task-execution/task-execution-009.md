# Fanning Out Multiple Tasks with Stable ExecutorService APIs

Fan-out is the pattern of splitting a single request into multiple independent tasks to run concurrently; fan-in is the step of collecting and aggregating the results. In Java 21, this pattern can be built using the stable APIs of `ExecutorService`, `Callable`, `Future`, `invokeAll()`, and `invokeAny()`. When results must be processed in completion order, combine with `ExecutorCompletionService`.

Choose an executor based on workload characteristics: a virtual-thread-per-task executor fits many tasks that frequently wait on I/O; a fixed-size platform-thread executor fits CPU-bound tasks or when worker counts must be bounded. Regardless of the choice, fan-out still requires bounding active work, handling errors, and cancelling tasks properly.

## 1. The Fan-Out/Fan-In Pattern

A request aggregating data from multiple sources typically follows these steps:

1. Receive the common input.
2. Create a task for each data source or independent unit of work.
3. Submit the tasks to the executor.
4. Wait for results, handling errors and timeouts.
5. Aggregate the results into a combined response.

For example, a dashboard page may call order, payment, and shipping services concurrently and then assemble the results into a `Dashboard`.

```text
                         Request
                            |
                     Fan-out tasks
                    /       |       \
             Orders API  Payment API  Shipping API
                    \       |       /
                     Fan-in results
                            |
                        Dashboard
```

Tasks should run in parallel only when they do not depend on each other's results. If task B needs task A's result, express that dependency explicitly rather than submitting both as independent jobs.

## 2. Choosing the Right ExecutorService

`ExecutorService` separates task submission from how the executor organizes threads and scheduling. Java 21 provides common factories:

| Executor | Suitable for | Key characteristics |
|---|---|---|
| `Executors.newVirtualThreadPerTaskExecutor()` | Many I/O tasks with significant wait time | Each task runs on its own virtual thread; task count is not bounded by the executor |
| `Executors.newFixedThreadPool(n)` | CPU-bound tasks or workloads needing a fixed worker count | Fixed number of workers, though the default queue is unbounded |
| `Executors.newWorkStealingPool()` | Work split into many CPU tasks eligible for work-stealing | Based on work-stealing; not an input load limiter |
| `ThreadPoolExecutor` with bounded queue | Systems needing limits on both workers and backlog | Configurable bounded queue and rejection policy |

For tasks waiting on HTTP or JDBC, virtual threads increase concurrent serving capacity. For sustained CPU-bound calculations, increasing virtual threads does not increase CPU capacity; bound workers to machine capacity and measure empirically.

## 3. Submitting Individual Tasks with submit() and Receiving Future

`submit()` accepts a `Runnable` or `Callable` and returns a `Future`. `Runnable` returns no result; `Callable<V>` returns a value of type `V` and can throw checked exceptions.

```java
record Quote(String supplier, BigDecimal price) { }

static Quote fetchQuote(String supplier) throws IOException {
    // Call the supplier's quoting service.
    return new Quote(supplier, remotePrice(supplier));
}

static List<Quote> loadQuotes(List<String> suppliers)
        throws InterruptedException, ExecutionException {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        List<Future<Quote>> futures = new ArrayList<>();

        for (String supplier : suppliers) {
            futures.add(executor.submit(() -> fetchQuote(supplier)));
        }

        List<Quote> quotes = new ArrayList<>();
        for (Future<Quote> future : futures) {
            quotes.add(future.get());
        }

        return quotes;
    }
}
```

The `submit()` calls dispatch tasks for executor execution. `future.get()` waits for the corresponding task to finish and returns its result. If a task throws an exception, `get()` throws `ExecutionException` with the original exception in `getCause()`.

The `Future` list in the example is iterated in task submission order. If the last task finishes before the first, the code still waits on the first `Future` before reading the next result. This can introduce head-of-line waiting at the fan-in step, even though the tasks run concurrently.

`submit()` does not throw task exceptions directly at submission time. Exceptions are stored in the `Future` and only observed when calling `get()`. Do not discard the `Future` if task results or errors matter.

## 4. Using invokeAll() When All Results Are Needed

`invokeAll()` accepts a collection of `Callable` instances and returns a list of `Future` objects after all tasks have completed or been cancelled. The `Future` list matches the iteration order of the input task collection.

```java
static List<Quote> loadAllQuotes(List<String> suppliers)
        throws InterruptedException {

    List<Callable<Quote>> tasks = suppliers.stream()
            .<Callable<Quote>>map(supplier -> () -> fetchQuote(supplier))
            .toList();

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        List<Future<Quote>> futures = executor.invokeAll(tasks);
        List<Quote> quotes = new ArrayList<>();
        List<Throwable> failures = new ArrayList<>();

        for (Future<Quote> future : futures) {
            try {
                quotes.add(future.get());
            } catch (ExecutionException failure) {
                failures.add(failure.getCause());
            }
        }

        if (!failures.isEmpty()) {
            throw new QuoteAggregationException(failures);
        }

        return quotes;
    }
}
```

`QuoteAggregationException` in the example is an application exception that can preserve each cause as a suppressed exception:

```java
static final class QuoteAggregationException extends RuntimeException {
    QuoteAggregationException(List<Throwable> failures) {
        super("Failed to retrieve complete quotes from all sources");
        failures.forEach(this::addSuppressed);
    }
}
```

In this example, `invokeAll()` waits for all tasks to finish. A single failing task does not cause `invokeAll()` to immediately throw that task's exception; the corresponding `Future` enters an exceptionally completed state, and `get()` throws `ExecutionException`. This lets fan-in collect multiple failures instead of stopping at the first error.

If the thread calling `invokeAll()` is interrupted, the method throws `InterruptedException` and cancels incomplete tasks. The caller should propagate the exception or restore the interrupt status if catching and handling it locally.

### invokeAll() with Timeout

The timeout overload waits only for the specified duration:

```java
List<Future<Quote>> futures = executor.invokeAll(
        tasks,
        2,
        TimeUnit.SECONDS
);

for (Future<Quote> future : futures) {
    if (future.isCancelled()) {
        System.out.println("Task did not complete before deadline");
        continue;
    }

    try {
        Quote quote = future.get();
        System.out.println(quote);
    } catch (ExecutionException failure) {
        System.err.println("Task failed: " + failure.getCause());
    }
}
```

When time expires, incomplete tasks are cancelled. Their `Future` objects typically have `isCancelled() == true`. The timeout covers the entire `invokeAll` call, including both queue wait time and execution time.

Cancelling tasks is a stop request, not proof that code stopped instantaneously. Tasks must react to interrupts or use I/O APIs with proper timeout/cancellation support.

## 5. Using invokeAny() When Only One Successful Result Is Needed

`invokeAny()` runs the `Callable` tasks and returns the result of one task that completes successfully. Once a successful result is obtained, remaining incomplete tasks are cancelled. If all tasks fail, the method throws `ExecutionException`.

A suitable use case is querying one of several replicas capable of returning the same data:

```java
static Product loadFromAnyReplica(String productId)
        throws InterruptedException, ExecutionException {

    List<Callable<Product>> replicas = List.of(
            () -> fetchProduct("replica-a", productId),
            () -> fetchProduct("replica-b", productId),
            () -> fetchProduct("replica-c", productId)
    );

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        return executor.invokeAny(replicas);
    }
}
```

The method returns the first successful result by completion time, not necessarily the first task in the list. An early failure in one task does not stop others from continuing; only when no task succeeds does the caller receive `ExecutionException`.

The `invokeAny(tasks, timeout, unit)` overload throws `TimeoutException` if no task succeeds within the allotted time. When the method finishes, remaining tasks are cancelled.

Only use `invokeAny()` when tasks can execute independently and obtaining any single result is business-valid. Do not use it for write operations with side effects—such as debiting funds, creating orders, or sending emails—if concurrent replicas could perform the action multiple times. Cancellation does not guarantee a task that already sent a request to an external service can retract that side effect.

## 6. Processing Results in Completion Order

If you want to handle whichever task finishes first as soon as it finishes, use `ExecutorCompletionService`. It wraps an `ExecutorService`, submits tasks via `submit()`, and places completed `Future` instances into a completion queue.

```java
static List<Quote> loadInCompletionOrder(List<String> suppliers)
        throws InterruptedException, ExecutionException {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        CompletionService<Quote> completed =
                new ExecutorCompletionService<>(executor);

        for (String supplier : suppliers) {
            completed.submit(() -> fetchQuote(supplier));
        }

        List<Quote> quotes = new ArrayList<>();
        List<Throwable> failures = new ArrayList<>();
        for (int i = 0; i < suppliers.size(); i++) {
            Future<Quote> future = completed.take();
            try {
                quotes.add(future.get());
            } catch (ExecutionException failure) {
                failures.add(failure.getCause());
            }
        }

        if (!failures.isEmpty()) {
            throw new QuoteAggregationException(failures);
        }

        return quotes;
    }
}
```

`take()` waits for the next `Future` to complete; `poll()` checks immediately without waiting; `poll(timeout, unit)` waits up to the specified duration. Retrieval order depends on task completion time rather than submission order.

`ExecutorCompletionService` is useful when you can process and persist each result as soon as it becomes ready, such as displaying search results from individual sources or updating progress. If input order must be preserved, attach an index to each task and sort results after collection.

## 7. Limiting the Number of Active Tasks

Fan-out does not mean dumping all work into an executor at once. Both common factories can accumulate large backlogs:

- `newVirtualThreadPerTaskExecutor()` creates one virtual thread per task without bounding thread counts.
- `newFixedThreadPool(n)` bounds the worker count yet uses an unbounded shared queue.

If the input list is huge, submitting every task can consume excessive memory, hold too many pending requests, and overload downstream services. You can process in batches to cap how many tasks are submitted per round:

```java
static List<Quote> loadInBatches(List<String> suppliers, int batchSize)
        throws InterruptedException, ExecutionException {

    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }

    List<Quote> result = new ArrayList<>();

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        for (int start = 0; start < suppliers.size(); start += batchSize) {
            int end = Math.min(start + batchSize, suppliers.size());
            List<Callable<Quote>> batch = suppliers.subList(start, end).stream()
                    .<Callable<Quote>>map(supplier -> () -> fetchQuote(supplier))
                    .toList();

            for (Future<Quote> future : executor.invokeAll(batch)) {
                result.add(future.get());
            }
        }
    }

    return result;
}
```

Batching bounds tasks per round and only submits the next round once the current round finishes. The trade-off is that one slow task in a batch delays starting the next batch. If you need continuous resource utilization and immediate processing on completion, combine `ExecutorCompletionService` with an in-flight task limit.

### Using ThreadPoolExecutor with a Bounded Queue

When you need to cap both workers and backlog, create a `ThreadPoolExecutor` with a bounded queue:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        Thread.ofPlatform().name("cpu-worker-", 0).factory(),
        new ThreadPoolExecutor.AbortPolicy()
);

try (executor) {
    Future<Result> future = executor.submit(this::calculate);
    Result result = future.get();
}
```

When all 8 workers are busy and the queue is full, `AbortPolicy` rejects new tasks with `RejectedExecutionException`. The caller must translate overload into an appropriate response, bounded retry, or offload work to an external queuing system. Do not retry infinitely, as that can worsen system overload.

`CallerRunsPolicy` is another backpressure option: while the executor is still active yet saturated, the task runs on the thread calling `execute()`. This slows down the submitter, though it can force request-handling threads to run heavy work; use it only when that behavior aligns with your architecture.

## 8. Timeouts, Cancellation, and Interruption

`Future` provides essential methods:

| API | Effect |
|---|---|
| `get()` | Waits for completion and retrieves the result |
| `get(timeout, unit)` | Bounded wait; throws `TimeoutException` on expiration |
| `cancel(true)` | Requests cancellation and permits interrupting the running thread |
| `isDone()` | Checks whether the `Future` completed, failed, or was cancelled |
| `isCancelled()` | Checks whether the `Future` was cancelled |

When a task is interrupted, code should stop cooperatively and release resources using `try-with-resources`. Do not catch `InterruptedException` and ignore it; if you cannot propagate the exception, restore the interrupt flag via `Thread.currentThread().interrupt()`.

Example waiting with a deadline:

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Response> future = executor.submit(this::callRemoteService);

    try {
        Response response = future.get(2, TimeUnit.SECONDS);
        process(response);
    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new ServiceTimeoutException(timeout);
    } catch (ExecutionException failure) {
        throw new ServiceCallException(failure.getCause());
    }
}
```

`get(timeout)` only limits how long the caller waits for the result. Upon timeout, the task can keep running unless `cancel(true)` is called. Even after calling cancel, the task or I/O library may need time to react to the interrupt. Configure timeouts on specific I/O APIs and use an overall request deadline; do not rely solely on `Future` timeouts.

If the thread waiting on `invokeAll`, `invokeAny`, or `CompletionService.take()` is interrupted, propagate `InterruptedException` whenever possible. This is a cancellation signal from the caller and should not be converted into a routine business error.

## 9. Managing ExecutorService Lifecycle in Java 21

In Java 21, `ExecutorService` implements `AutoCloseable`, allowing `try-with-resources`:

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(() -> fetchText());
    System.out.println(future.get());
}
```

Upon exiting the block, `close()` initiates an orderly shutdown and waits for submitted tasks to finish. Once shut down, the executor accepts no new tasks. Therefore, do not close the executor right after submitting a task if the caller still needs to submit further work.

Lifecycle methods:

- `shutdown()` stops accepting new tasks while continuing to run already submitted tasks.
- `shutdownNow()` attempts to stop running tasks via interruption and returns a list of unstarted tasks; this is a best-effort attempt.
- `awaitTermination(timeout, unit)` waits for the executor to terminate within a bounded time.
- `close()` performs an orderly shutdown and waits for the executor to terminate. If the calling thread is interrupted while waiting, `close()` invokes behavior equivalent to `shutdownNow()`, continues waiting for active tasks to finish, and restores the interrupt status before returning.

`close()` can wait a long time if tasks fail to terminate. Thus, I/O tasks need proper timeouts, cancellation, and cleanup. Closing the executor does not automatically close sockets or connections owned by tasks; tasks must still release their own resources.

## 10. Coordinating Results and Error Handling

In a fan-out, you can choose one of three policies:

| Policy | Implementation approach | When appropriate |
|---|---|---|
| All-or-nothing | If one task fails, cancel remaining tasks and return an overall failure | Every piece of data is mandatory to build the response |
| Partial result | Collect successful results and record individual errors | A dashboard can display partially missing data |
| First successful | Use `invokeAny()` and take the first successful outcome | Multiple replicas serve identical data |

Do not assume every failing task can simply be ignored. For instance, missing shipping details might be acceptable on a dashboard, whereas a failed credit-limit check may require rejecting the transaction.

When aggregating multiple failures, preserve the original exceptions for logging and tracing. You can use an aggregate exception and attach individual failures as suppressed exceptions:

```java
RuntimeException aggregate = new RuntimeException("Some sources did not respond");

for (Throwable failure : failures) {
    aggregate.addSuppressed(failure);
}

throw aggregate;
```

If task outputs are written into a shared collection, protect the data with concurrent structures or aggregate only on the coordinating thread after Futures finish. Do not append to a shared `ArrayList` from multiple tasks without synchronization.

## 11. Common Mistakes in Fan-Out

| Mistake | Consequence | Remedy |
|---|---|---|
| Submitting too many tasks at once | Increases memory, queue size, and downstream load | Batch, cap in-flight work, or use a bounded queue |
| Calling `Future.get()` right after every `submit()` | Accidentally serializes waiting for results | Submit the entire group first, then collect; or use `CompletionService` |
| Never calling `get()` or checking the `Future` | Misses task exceptions | Collect results and handle `ExecutionException` |
| Using `invokeAny()` for tasks with side effects | Multiple copies may perform the action even though only one result is returned | Use only for safe/idempotent operations or with an idempotency key |
| Assuming `cancel(true)` stops tasks instantly | Tasks may keep running and holding resources | Design tasks to react to interrupts and I/O timeouts |
| Ignoring `InterruptedException` | Caller loses the ability to cancel the fan-out | Propagate or restore interrupt status |
| Closing the executor before finishing submissions | New tasks get rejected | Scope the executor around the entire fan-out/fan-in |
| Waiting on child tasks inside the same saturated fixed pool | Can cause deadlock/starvation | Avoid nested blocking dependencies or choose an appropriate executor |

## 12. Safe Fan-Out Design Workflow

1. Identify which tasks are independent and which depend on another task's output.
2. Choose the executor for the workload: virtual threads for I/O, bounded workers for CPU, or `ThreadPoolExecutor` with a bounded queue when backlog limits are needed.
3. Choose the orchestration API: `submit()` per `Future`, `invokeAll()` when all are needed, `invokeAny()` when one success suffices, or `CompletionService` when completion order is needed.
4. Set an overall deadline and per-I/O timeouts; define which tasks must be cancelled upon expiration.
5. Choose an error policy: all-or-nothing, partial result, or first successful.
6. Bound active task counts and load placed on databases/external services.
7. Collect results, handle exceptions and interrupts; never swallow errors or assume cancellation has already completed.
8. Close the executor at the orchestration scope using `try-with-resources` and monitor latency, queue depth, rejections, and downstream errors.

## Official References

- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html)
- [Java SE 21 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
