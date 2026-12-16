# Synchronous Variants, Asynchronous Variants, and Executor Selection

In **dataflow programming**, a pipeline typically consists of sequential or parallel steps. Java's `CompletableFuture` lets you represent a future result and compose processing steps without holding a thread to wait for each result. However, `CompletableFuture` methods come in multiple variants: methods without the `Async` suffix, methods with `Async`, and methods with `Async` plus an `Executor`. Choosing the wrong variant can cause blocking tasks to run on unsuitable threads, stall an event loop, or contend for shared resources with unrelated work.

The crucial point is that **asynchronous does not automatically mean running on a dedicated thread pool**. `thenApply` may execute immediately on the thread completing the previous stage; `thenApplyAsync` without an executor usually uses the common pool; whereas `thenApplyAsync(..., executor)` dispatches the continuation to the chosen executor. Each choice has distinct overhead and execution semantics.

This lesson explains the execution rules of these method groups, how to compose `CompletionStage` instances, how to choose executors for CPU-bound and blocking I/O workloads, queue/concurrency bounds, error handling, timeouts, and cancellation. The Java 17 example at the end prints thread names to observe these execution choices.

## 1. CompletableFuture and the Execution Model

`CompletableFuture<T>` acts simultaneously as:

- A `Future<T>` representing a result that may not yet be ready.
- A `CompletionStage<T>` allowing registration of steps dependent on that result.
- An object that can be completed with a value, exception, or cancellation.

Example of a task producing an asynchronous result:

```java
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(() -> calculate());

future.thenApply(value -> value * 2);
```

`supplyAsync` launches a `Supplier` and returns a future. `thenApply` registers a transformation dependent on the result. The caller can continue other work while the future remains incomplete.

### 1.1. A Stage Is Not a Thread

`CompletableFuture` models dependencies between results. It does not bind each future to a fixed thread. A stage can be completed by:

- The thread running the initial supplier.
- A thread performing an I/O operation and calling `complete`.
- Another thread calling `complete`, `completeExceptionally`, or a completion method.
- A thread executing a registered continuation.

Therefore, when reading code, distinguish:

- **Stage dependency:** which step must wait for which step's result.
- **Execution policy:** which thread/executor may run the callback.
- **Resource policy:** how many tasks are allowed to run or queue simultaneously.

These three concepts are related yet do not replace one another. Choosing the right executor does not bound in-flight requests; defining dependencies does not guarantee bounded queues.

## 2. Three Variant Groups of CompletionStage

Most stage transformation or combination methods come in three forms:

| Variant | Example | Execution Rule |
| --- | --- | --- |
| Without `Async` | `thenApply(fn)` | Callback may run on the thread completing the prior stage or the thread calling the completion method |
| With `Async` | `thenApplyAsync(fn)` | Callback is dispatched to the default asynchronous execution facility, usually `ForkJoinPool.commonPool()` |
| With `Async` and `Executor` | `thenApplyAsync(fn, executor)` | Callback is dispatched to the passed executor |

### 2.1. Methods Without Async

Example:

```java
CompletableFuture<Integer> result =
        source.thenApply(value -> value * 2);
```

The callback is not guaranteed to run on a specific thread. It may run:

- On the thread that just completed `source`.
- On the thread calling `thenApply` if `source` is already complete.
- On a thread performing a related completion operation.

This reduces dispatch overhead when callbacks are small and fast. Yet if the callback blocks or performs heavy CPU work, it can hold the thread that completed the prior stage.

**Use when:** the callback is short, non-blocking, needs no separate thread pool, and running inline on the completion thread is acceptable.

### 2.2. Methods with Async Without an Executor

Example:

```java
CompletableFuture<Integer> result =
        source.thenApplyAsync(value -> expensiveTransform(value));
```

The callback is dispatched to `CompletableFuture`'s default asynchronous execution facility. In typical configurations, this facility is `ForkJoinPool.commonPool()`.

The common pool is shared across the JVM with other tasks using that pool. Consequently:

- A long blocking task can occupy shared workers.
- Load from multiple modules can contend on the same pool.
- You cannot configure per-pipeline queues, thread names, or rejection policies.
- Execution order and exact threads are not guaranteed.

**Use when:** tasks are short, independent, do not block long, and sharing the common pool is appropriate.

### 2.3. Async Methods with an Explicit Executor

Example:

```java
CompletableFuture<Integer> result =
        source.thenApplyAsync(
                value -> callRemoteService(value),
                ioExecutor);
```

The continuation is dispatched to `ioExecutor`. The application controls pool configuration, worker counts, queues, and overload rejection behavior.

An explicit executor fits when:

- Work has resource characteristics distinct from the common pool.
- CPU-bound work and blocking I/O must be isolated.
- Concurrency to a database or API must be bounded.
- Load needs to be monitored per task group.
- Behavior when queues fill up must be explicitly defined.

The executor governs where tasks are dispatched; it does not by itself guarantee a specific thread, completion order, or cluster-wide limits. In a multi-worker pool, callbacks can run on any worker in that pool.

If you pass a direct executor whose `execute()` runs `Runnable.run()` inline, the callback still executes inline on the calling thread. The `Async` suffix means using executor-based dispatch; it does not guarantee spawning a new thread.

## 3. Why Can a Non-Async Method Run on the Calling Thread?

Consider:

```java
CompletableFuture<String> ready =
        CompletableFuture.completedFuture("ready");

ready.thenApply(value -> {
    System.out.println(Thread.currentThread().getName());
    return value.toUpperCase();
});
```

Because `ready` is already complete, the callback can execute immediately during continuation registration. Typically, the printed thread name is the thread executing this snippet.

Conversely:

```java
ready.thenApplyAsync(value -> {
    System.out.println(Thread.currentThread().getName());
    return value.toUpperCase();
});
```

The callback is dispatched to the default asynchronous facility. It does not run inline under the same rules as the non-`Async` method.

Do not write tests asserting that every `thenApply` always runs on the completing thread or always runs on the calling thread. The contract permits either execution path; the actual thread depends on future state and how completion occurs.

### 3.1. Consequences for Event Loops

An HTTP client or reactive framework may invoke callbacks on an event-loop thread. If a callback uses `thenApply` and performs a blocking JDBC query, the event loop can stall. Other requests sharing that event loop are delayed as well.

When blocking I/O is needed, offload that step to a suitable executor:

```java
responseFuture.thenApplyAsync(
        response -> jdbcRepository.load(response.id()),
        databaseExecutor);
```

For very short, non-blocking callbacks, non-`Async` methods avoid unnecessary scheduling trips.

## 4. Initial Task Factory Methods

Factory methods govern how the initial task runs:

| Method | Result | Execution Behavior |
| --- | --- | --- |
| `completedFuture(value)` | Already completed future | Spawns no task |
| `failedFuture(error)` | Exceptionally completed future | Spawns no task |
| `supplyAsync(supplier)` | Future holding supplier's return value | Default async facility |
| `supplyAsync(supplier, executor)` | Future holding supplier's return value | Passed executor |
| `runAsync(runnable)` | `Void` future | Default async facility |
| `runAsync(runnable, executor)` | `Void` future | Passed executor |

### 4.1. supplyAsync

Use when the task returns a value:

```java
CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> repository.findCustomer(customerId),
                databaseExecutor);
```

If `findCustomer` performs blocking JDBC, a dedicated executor prevents placing the task into the common pool.

### 4.2. runAsync

Use when the task produces only side effects and no business return value:

```java
CompletableFuture<Void> writeFuture =
        CompletableFuture.runAsync(
                () -> auditSink.write(event),
                fileExecutor);
```

If an ID or metadata must be returned after writing, use `supplyAsync` or have the sink return `CompletionStage<Result>`.

### 4.3. Completed and Failed Tasks

`completedFuture` helps branches requiring no I/O:

```java
CompletionStage<Discount> discount =
        hasPromotion
                ? promotionClient.fetch(order)
                : CompletableFuture.completedFuture(Discount.none());
```

`failedFuture` represents errors without throwing synchronously during graph construction:

```java
CompletionStage<Order> result =
        orderId == null
                ? CompletableFuture.failedFuture(
                        new IllegalArgumentException("orderId is required"))
                : repository.loadAsync(orderId);
```

## 5. Continuation Method Groups and Their Variants

### 5.1. thenApply: Transforming One Result

`thenApply` receives the upstream stage's value and returns a new value:

```java
CompletionStage<String> name =
        customerFuture.thenApply(Customer::displayName);
```

Forms:

```java
thenApply(function)
thenApplyAsync(function)
thenApplyAsync(function, executor)
```

Pick the non-`Async` method to let short callbacks run on the completion thread. Pick `Async` when decoupling the callback from the thread completing the upstream stage.

### 5.2. thenAccept: Consuming a Result Without Returning a New Value

`thenAccept` receives the result and returns `CompletionStage<Void>`:

```java
CompletionStage<Void> logged =
        orderFuture.thenAccept(order -> logger.info(order.toString()));
```

Forms:

```java
thenAccept(action)
thenAcceptAsync(action)
thenAcceptAsync(action, executor)
```

This fits logging steps or invoking sinks where callers only need to know the stage finished. If the action persists data durably, completion must accurately reflect the sink's commit semantics.

### 5.3. thenRun: Running an Action Without Input

`thenRun` only needs to know the prior stage completed:

```java
CompletionStage<Void> finished =
        writeFuture.thenRun(() -> metrics.increment("write.completed"));
```

Forms:

```java
thenRun(action)
thenRunAsync(action)
thenRunAsync(action, executor)
```

`thenRun` receives no prior stage result. If the result is needed, use `thenAccept` or `thenApply`.

### 5.4. thenCompose: Chaining an Asynchronous Step

If a callback returns another `CompletionStage`, `thenApply` creates nested structures:

```java
CompletionStage<CompletionStage<Profile>> nested =
        userFuture.thenApply(user -> profileClient.fetch(user.id()));
```

`thenCompose` flattens the two layers into one stage:

```java
CompletionStage<Profile> profile =
        userFuture.thenCompose(user -> profileClient.fetch(user.id()));
```

Forms:

```java
thenCompose(function)
thenComposeAsync(function)
thenComposeAsync(function, executor)
```

Use `thenCompose` when a later step depends on an earlier step's result and is itself asynchronous, such as reading a user before calling an API for their profile.

### 5.5. thenCombine: Combining Two Independent Branches

When two tasks are independent, launch them in parallel and combine:

```java
CompletionStage<Order> orderFuture =
        orderRepository.loadAsync(orderId);

CompletionStage<Customer> customerFuture =
        customerRepository.loadAsync(customerId);

CompletionStage<OrderView> view =
        orderFuture.thenCombine(
                customerFuture,
                OrderView::new);
```

Forms:

```java
thenCombine(other, function)
thenCombineAsync(other, function)
thenCombineAsync(other, function, executor)
```

`thenCombine` waits for both stages to succeed before invoking the combining function. If one branch fails, the resulting stage completes exceptionally; this does not mean the other branch is automatically cancelled.

### 5.6. acceptBoth and runAfterBoth

When both branches must complete:

- `thenAcceptBoth` receives both results without producing output.
- `runAfterBoth` simply runs an action after both complete.

Each family has non-`Async`, default `Async`, and `Async` with `Executor` variants.

### 5.7. applyToEither, acceptEither, and runAfterEither

The `...Either` methods allow proceeding once either stage completes normally, fitting certain race/fallback strategies. They do not implement full hedged-request policies on their own: if the other branch keeps running, the application must decide whether to cancel or discard its result.

Do not use `applyToEither` as a general replacement for timeouts. Use `orTimeout` or client timeouts when the goal is bounding duration.

## 6. Variant Lookup Table

| Goal | Non-`Async` | Default `Async` | `Async` + `Executor` |
| --- | --- | --- | --- |
| Transform result | `thenApply` | `thenApplyAsync` | `thenApplyAsync(fn, ex)` |
| Consume result | `thenAccept` | `thenAcceptAsync` | `thenAcceptAsync(action, ex)` |
| Action without input | `thenRun` | `thenRunAsync` | `thenRunAsync(action, ex)` |
| Chain stage | `thenCompose` | `thenComposeAsync` | `thenComposeAsync(fn, ex)` |
| Combine two results | `thenCombine` | `thenCombineAsync` | `thenCombineAsync(other, fn, ex)` |
| Both, no output | `thenAcceptBoth` | `thenAcceptBothAsync` | `thenAcceptBothAsync(other, action, ex)` |
| After both finish | `runAfterBoth` | `runAfterBothAsync` | `runAfterBothAsync(other, action, ex)` |
| Either result | `applyToEither` | `applyToEitherAsync` | `applyToEitherAsync(other, fn, ex)` |

Error-handling methods such as `handle`, `whenComplete`, and `exceptionally` also have corresponding `Async` variants in modern Java APIs. `exceptionallyAsync` and `exceptionallyCompose` arrived in Java 12; when using them, set the minimum JDK version accordingly.

## 7. Choosing an Executor by Workload Type

Do not use a single executor for every stage. Classify tasks by the resources they consume.

### 7.1. CPU-Bound

CPU-bound work primarily consumes CPU cycles:

- Parsing/serializing large payloads.
- Computation, encryption, or compression.
- Complex data transformations.
- Hashing, scoring, or CPU inference.

Use a pool sized near available cores, then measure and tune based on contention, GC, and co-located processes.

```java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService cpuExecutor = Executors.newFixedThreadPool(workers);
```

This is a starting point, not an optimal figure for every application. When running a JVM inside a container, verify the processor count visible to the runtime and watch for CPU throttling.

### 7.2. Blocking I/O

Blocking I/O typically waits on databases, filesystems, or networks:

- JDBC queries.
- Synchronous file reads/writes.
- Synchronous HTTP clients.
- Calling legacy libraries with blocking calls.

Use a dedicated executor so CPU workers are not held while waiting. Worker counts must balance against:

- Connection pools and dependency quotas.
- Average wait time versus CPU processing time.
- Memory footprint per request.
- Deadlines and queued tasks.

Do not scale threads unboundedly to hide a slow dependency. When an API permits only 50 concurrent requests, creating 500 workers does not make the API faster; it only increases waiting threads and retained resources.

### 7.3. Lightweight, Non-Blocking Work

Short callbacks like altering a field, constructing a record, or checking a condition can use non-`Async` methods if running on the completion thread is acceptable. If a callback might run on an event loop or latency-sensitive thread, use an explicit executor.

### 7.4. Common Pool

The common pool is convenient for short, independent, non-blocking-long tasks. Limitations:

- Shared across components in the JVM.
- No per-pipeline queue or rejection policy.
- Blocking tasks can reduce available workers.
- Difficult to isolate load across dependencies.

Avoid altering global common-pool settings just to fix one local pipeline when a dedicated executor can be used for that stage instead.

### 7.5. Virtual Threads

Virtual threads arrived in Java 21, outside the Java 17 baseline of the examples here. They can structure blocking I/O in a thread-per-task style with lower thread overhead. However, virtual threads do not expand database/API quotas, replace rate limits, or eliminate the need for bounded admission. Even with virtual threads, concurrent requests and downstream resources must still be bounded.

## 8. An Executor Does Not Mean Bounded In-Flight Work

An `Executor` decides how tasks run. It does not inherently define how many logical jobs a pipeline is permitted to admit.

For example, `Executors.newFixedThreadPool(8)` has 8 workers yet uses an unbounded queue. If a producer submits 100,000 tasks rapidly, the queue can retain nearly all of them. Active threads stay at 8 while outstanding work balloons.

### 8.1. Bounded ThreadPoolExecutor

You can configure a pool with a bounded queue:

```java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        namedThreadFactory("io"),
        new ThreadPoolExecutor.AbortPolicy());
```

In this configuration:

- At most 8 tasks execute concurrently.
- The queue holds at most 64 waiting tasks.
- When both workers and queue are full, `AbortPolicy` throws `RejectedExecutionException`.

If a continuation `...Async(..., ioExecutor)` is rejected by the executor, the dependent stage also completes exceptionally. Handle rejection errors as observable graph failures: slow down, retry within limits, or route work to a durable backlog if business rules demand it.

### 8.2. Rejection Policies

| Policy | Behavior | Notes |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller must handle rejection, retry, or fail |
| `CallerRunsPolicy` | Submitting thread executes the task | Can apply backpressure, yet dangerous if caller is an event loop |
| `DiscardPolicy` | Drops the new task | Use only when data loss is explicitly permitted |
| `DiscardOldestPolicy` | Drops head of queue and retries submit | Can lose older tasks; evaluate semantics carefully |

For dataflows that must preserve data, rejections should become observable and handled signals. Never silently drop tasks just to make the system appear error-free.

### 8.3. Global and Per-Dependency Limits

Local executors do not enforce cluster-wide limits. If 10 processes each have 8 workers, downstream may receive up to 80 concurrent requests. If a dependency handles only 30, enforce a global budget or partition quotas so the sum stays under 30.

A pipeline may need:

- Local worker limits per process.
- Bounded queues per executor.
- Global concurrency limits per shared dependency.
- Rate limits capping requests per unit of time.

## 9. Exception Handling in CompletionStage

Errors in one stage typically cause dependent stages to complete exceptionally. Choose methods based on intent.

### 9.1. exceptionally: Recovering with a Fallback

```java
CompletionStage<Customer> safeCustomer =
        customerFuture.exceptionally(error -> Customer.unknown());
```

`exceptionally` is invoked only when the previous stage fails and produces a replacement value. Fallbacks must be business-valid; never turn every database failure into a default object and continue persisting it as success.

### 9.2. handle: Handling Both Success and Failure

```java
CompletionStage<Result> result =
        source.handle((value, error) -> {
            if (error != null) {
                return Result.failed(unwrap(error));
            }
            return Result.success(value);
        });
```

`handle` is always called upon stage completion, whether successful or failed, and can transform the outcome into a new type.

### 9.3. whenComplete: Observing While Preserving Outcome

```java
CompletionStage<Order> observed =
        orderFuture.whenComplete((order, error) -> {
            if (error != null) {
                metrics.increment("order.load.failure");
            } else {
                metrics.increment("order.load.success");
            }
        });
```

`whenComplete` suits metrics, tracing, or logging. If the `whenComplete` callback itself throws an exception, the dependent stage may become exceptional; instrumentation callbacks should therefore be safe and free of unintended errors.

### 9.4. Async Error Handlers

When error handling requires blocking I/O or CPU work, pick an `Async` variant:

```java
source.handleAsync(
        (value, error) -> recoveryService.recover(value, error),
        recoveryExecutor);
```

Do not assume error callbacks always run on the original executor. Choose an executor for the recovery step itself when thread control is needed.

### 9.5. Unwrapping CompletionException

Callbacks may wrap original errors in `CompletionException` or `ExecutionException`. When classifying errors, walk to the root cause:

```java
static Throwable unwrap(Throwable error) {
    while ((error instanceof CompletionException
            || error instanceof java.util.concurrent.ExecutionException)
            && error.getCause() != null) {
        error = error.getCause();
    }
    return error;
}
```

Preserve the cause and stage context in logs rather than logging a generic `"async failed"` message.

## 10. Timeouts, Cancellation, and Propagation

### 10.1. orTimeout

`orTimeout(timeout, unit)` completes the future with `TimeoutException` if the deadline expires before a result arrives:

```java
CompletableFuture<Response> response =
        client.callAsync(request).toCompletableFuture()
              .orTimeout(2, TimeUnit.SECONDS);
```

### 10.2. completeOnTimeout

`completeOnTimeout(value, timeout, unit)` completes with a fallback value on timeout:

```java
CompletableFuture<Config> config =
        loader.loadAsync().toCompletableFuture()
              .completeOnTimeout(Config.defaults(), 500, TimeUnit.MILLISECONDS);
```

Both methods arrived in Java 9. They modify the completion of the target future itself and do not guarantee stopping the underlying I/O operation.

### 10.3. Cancellation

Calling `cancel(true)` on `CompletableFuture` completes the future in the cancelled state. In the `CompletableFuture` implementation, `mayInterruptIfRunning` does not control running computations and does not stop in-progress tasks. To cancel HTTP requests, JDBC queries, or file operations, adapters must support explicit cancellation.

Cancelling one stage does not automatically cancel all upstream/downstream stages. Design tokens or cancellation handles at adapter boundaries and signal actual resources.

### 10.4. Deadlines Across the Pipeline

If each stage sets a 2-second timeout, a 5-stage pipeline can run longer than 2 seconds. Often needed:

- An overall deadline from event receipt.
- Per-dependency timeouts.
- Remaining time propagated down to subsequent stages.
- Cancelling or shedding work once the deadline expires.

## 11. Context Propagation and Logging

`CompletableFuture` can shift callbacks across threads. `ThreadLocal` does not automatically propagate to other workers. This affects:

- MDC/log correlation IDs.
- Trace/span contexts.
- Security contexts.
- Tenant/request contexts.

Do not assume the next thread retains the calling thread's context. Capture context prior to submission and restore it in a wrapper, or use a tracing/context-propagation library compatible with your framework.

Conceptual wrapper example:

```java
Executor contextualExecutor(
        Executor delegate,
        Map<String, String> capturedContext) {
    return task -> delegate.execute(() -> {
        Map<String, String> previous = captureCurrentContext();
        try {
            installContext(capturedContext);
            task.run();
        } finally {
            installContext(previous);
        }
    });
}
```

This is pseudo-code because context APIs vary by logging/tracing framework. The key is restoring the prior context in `finally` to prevent context leakage between tasks sharing a worker.

## 12. Java 17 Example: Observing Three Execution Choices

The following example:

- Runs an initial task on a CPU executor.
- Compares `thenApply`, `thenApplyAsync`, and `thenApplyAsync` with an executor.
- Observes continuations running on the common pool and an I/O executor.
- Combines results with `thenCombine`.
- Prints thread names to show where callbacks run.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class CompletableFutureExecutorDemo {
    private static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
                task, prefix + "-" + sequence.incrementAndGet());
    }

    private static ThreadPoolExecutor boundedPool(
            String name,
            int workers,
            int queueCapacity) {
        return new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                namedFactory(name),
                new ThreadPoolExecutor.AbortPolicy());
    }

    private static void log(String label) {
        System.out.printf(
                "%-28s thread=%s%n",
                label,
                Thread.currentThread().getName());
    }

    public static void main(String[] args) {
        ExecutorService cpuExecutor = boundedPool("cpu", 2, 16);
        ExecutorService ioExecutor = boundedPool("io", 4, 32);

        try {
            CompletableFuture<Integer> source =
                    CompletableFuture.supplyAsync(() -> {
                        log("supplyAsync / CPU");
                        return 21;
                    }, cpuExecutor);

            CompletableFuture<Integer> inline =
                    source.thenApply(value -> {
                        log("thenApply / non-Async");
                        return value + 1;
                    });

            CompletableFuture<Integer> commonPool =
                    source.thenApplyAsync(value -> {
                        log("thenApplyAsync / default");
                        return value + 2;
                    });

            CompletableFuture<Integer> explicitExecutor =
                    source.thenApplyAsync(value -> {
                        log("thenApplyAsync / IO pool");
                        return value + 3;
                    }, ioExecutor);

            CompletableFuture<Void> report =
                    inline.thenCombine(commonPool, Integer::sum)
                            .thenCombine(explicitExecutor, Integer::sum)
                            .thenAcceptAsync(
                                    total -> log("combined total=" + total),
                                    ioExecutor);

            report.join();

            CompletableFuture.completedFuture("ready")
                    .thenApply(value -> {
                        log("already-completed stage");
                        return value.toUpperCase();
                    })
                    .join();

            System.out.println("PIPELINE completed");
        } finally {
            shutdown(cpuExecutor);
            shutdown(ioExecutor);
        }
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Save as `CompletableFutureExecutorDemo.java`, compile, and run on JDK 17+:

```text
javac CompletableFutureExecutorDemo.java
java CompletableFutureExecutorDemo
```

A run may produce output similar to:

```text
supplyAsync / CPU            thread=cpu-1
thenApply / non-Async        thread=cpu-1
thenApplyAsync / default     thread=ForkJoinPool.commonPool-worker-1
thenApplyAsync / IO pool     thread=io-1
combined total=69            thread=io-2
already-completed stage      thread=main
PIPELINE completed
```

Thread names and line ordering can vary across runs. Specifically, continuations sharing `source` as a dependency may run in any order. Key observations:

- `supplyAsync` runs on the supplied executor.
- `thenApply` does not require dispatching to a new executor; it may run directly on the thread completing `source`.
- `thenApplyAsync` without an executor uses the default asynchronous facility.
- `thenApplyAsync` with an executor uses the specified pool.
- A continuation on an already completed future can run directly on the thread calling the non-`Async` method.

## 13. Example Combining CPU and I/O Pipelines

A real-world pipeline may:

1. Read a record from a source.
2. Validate and perform CPU transforms.
3. Call a blocking database/API.
4. Write output.

Choose executors per step:

```java
CompletionStage<Output> pipeline =
        CompletableFuture.supplyAsync(
                source::readNext,
                sourceExecutor)
        .thenApplyAsync(
                this::validateAndTransform,
                cpuExecutor)
        .thenComposeAsync(
                value -> remoteClient.enrichAsync(value),
                orchestrationExecutor)
        .thenApplyAsync(
                this::toOutput,
                cpuExecutor)
        .thenCompose(
                sink::write);
```

In this example:

- Source reads use a dedicated executor if reading is blocking.
- Validation/transforms use the CPU executor.
- `remoteClient.enrichAsync` may manage its own I/O; the continuation's executor only determines where that method is invoked.
- Final mapping uses the CPU executor.
- The sink returns a `CompletionStage` so callers await the defined write semantics.

If `remoteClient.enrichAsync` is already a non-blocking HTTP client, do not wrap the entire network wait inside a blocking worker. If it is a synchronous wrapper, move the call to an I/O executor.

### 13.1. Do Not Add Async to Every Edge

Every `Async` usage can add scheduling overhead and queue handoffs. Small, pure, fast transformations can be chained with `thenApply` to reduce overhead.

Example:

```java
source
    .thenApply(this::normalize)
    .thenApply(this::validate)
    .thenApplyAsync(this::blockingLookup, databaseExecutor)
    .thenApply(this::toView);
```

Here, normalize/validate/toView are small operations; the blocking lookup is offloaded to the database executor. This works provided the threads completing non-`Async` callbacks can safely run that logic.

## 14. Common Executor Selection Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling blocking I/O inside `thenApply` | Holds the previous stage's completion thread | Use `Async` with an I/O executor |
| Using common pool for all tasks | CPU and blocking I/O contend | Separate executors by workload |
| Thinking `thenApplyAsync` always spawns a new thread | Misunderstands scheduling and resource usage | It dispatches via an executor; workers are reused |
| Using fixed pool with default unbounded queue | Backlog grows unboundedly | Bounded `ThreadPoolExecutor` and admission control |
| Creating cached pools for unbounded load | Threads can grow excessively | Bound workers, queues, and in-flight work |
| Scaling workers past dependency quotas | 429s, connection waits, and rising latency | Bound according to downstream capacity |
| Using `CallerRunsPolicy` on an event loop | Blocks the event loop | Pick suitable rejection/backpressure |
| Ignoring `RejectedExecutionException` | Futures may go unhandled properly | Catch submission failures and route rejections |
| Assuming `cancel(true)` stops I/O | Resources continue running | Adapters supporting real cancellation |
| Assuming `ThreadLocal` propagates automatically | Lost trace/MDC/tenant context | Context-propagation wrappers |
| Adding `Async` to every continuation | Scheduling overhead and queue traffic | Split threads only when justified |

## 15. Testing Execution Behavior

Do not test only return values. In pipelines spanning multiple executors, test dispatch and failure behavior too.

### Unit Testing Logic

- Valid inputs produce expected outputs.
- Invalid inputs throw the right exception types.
- Fallbacks run only for allowed error categories.
- `thenCompose` does not produce unintended nested futures.

### Testing Executors

- Use thread factories that name workers.
- Verify blocking stages are dispatched to the intended executor.
- Do not assert callback ordering unless guaranteed by the contract.
- Test full queues and `RejectedExecutionException`.
- Verify executors shut down per lifecycle rules.

### Testing Timeouts and Cancellation

- Timed-out futures complete exceptionally or fall back per policy.
- Adapters receive cancel signals if supported.
- Resources close across success, error, and cancel paths.
- Do not commit checkpoints before sinks complete per contract.

### Load Testing

- Measure queue depth and active counts.
- Measure p95/p99 latency per stage.
- Verify in-flight counts stay within budget.
- Monitor the common pool when multiple components share it.

## 16. Checklist for Choosing Variants and Executors

Before writing a continuation, ask:

1. Does the callback need the prior stage's result, or just to know it completed?
2. Does the callback return a value, a `CompletionStage`, or nothing?
3. Is the callback short, CPU-bound, or blocking I/O?
4. Can it run safely inline on the thread completing the prior stage?
5. If using default `Async`, is the common pool appropriate for the workload?
6. Is a separate executor needed for database, API, file, or CPU work?
7. Does the executor have a bounded queue and rejection policy?
8. How are total in-flight work and dependency concurrency bounded?
9. Do errors/rejections propagate as exceptional completions?
10. Do timeouts and cancellation affect real underlying resources?
11. Are `ThreadLocal`/trace contexts propagated across executors?
12. Do tests avoid assumptions about unguaranteed threads or ordering?

## 17. Summary

In `CompletableFuture`, non-`Async` methods allow continuations to run on the stage-completing thread or completion-calling thread; `Async` methods use the default asynchronous execution facility; `Async` methods with an `Executor` dispatch callbacks to an application-selected pool. The three forms have distinct dispatch semantics and must be chosen according to workload.

Use non-`Async` callbacks for small, fast transformations safe on completion threads. Use the common pool for short, independent tasks that do not block long. Use dedicated executors for CPU-bound or blocking I/O work requiring isolation, while bounding queues and concurrency to match actual dependency capacity.

`CompletableFuture` expresses dependencies and composes asynchronous steps; it does not by itself manage full backpressure, I/O cancellation, persistence, or exactly-once guarantees. A reliable Java pipeline must combine **proper composition, appropriate executors, bounded execution, and clear failure semantics**.
