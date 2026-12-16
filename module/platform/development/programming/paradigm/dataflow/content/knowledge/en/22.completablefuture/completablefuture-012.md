# Avoiding join or get Blocking Progress Within the Same Thread Pool

`CompletableFuture` allows modeling asynchronous work as a graph of interdependent stages. Each stage can proceed once its inputs are ready instead of holding a thread waiting for another stage's result. However, calling `join()` or `get()` inside a worker belonging to the very thread pool needed to execute the awaited work ties up that worker while the dependent task remains queued. On executors with finite workers, this situation can halt progress across the entire pool.

This failure mode is commonly known as thread starvation or thread-starvation deadlock. It does not occur solely when one thread waits on itself. Multiple workers can simultaneously wait on tasks queued in the same executor; once no free workers remain to execute those tasks, the system cannot make forward progress. Using `get(timeout)` bounds only how long the caller waits; it neither frees the worker immediately nor stops background work.

This lesson belongs to the **CompletableFuture** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on recognizing blocking waits within the same thread pool, replacing `join`/`get` with composition, selecting executors by workload type, coordinating branches with `thenCombine`/`allOf`, controlling timeouts/cancellation, and observing thread starvation in Java 17.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `join()` and `get()` block threads when a future is not yet complete.
2. Recognize thread starvation and deadlocks caused by workers waiting on tasks in the same executor.
3. Distinguish application-boundary blocking from blocking inside pool workers.
4. Replace nested `join`/`get` with `thenCompose`, `thenCombine`, and stage composition.
5. Use `allOf` as a barrier and safely read completed results afterward.
6. Understand that non-`Async` callbacks may run on the thread completing a stage.
7. Separate executors for CPU work and blocking I/O.
8. Bound concurrency, queues, and resources when separating executors.
9. Distinguish future timeouts from cancelling actual requests or tasks.
10. Design tests reproducing starvation and metrics for early detection.

## 2. Why Can join() and get() Block Progress?

Both `join()` and `get()` wait until the future completes if the result is not yet ready. The calling thread cannot perform other work while waiting.

Simple example:

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(this::loadRemoteData);

String value = future.join();
~~~

If this call runs on a dedicated request thread with controlled concurrency, blocking may be a conscious choice at a synchronous boundary. Yet if it runs inside a worker of an executor that `loadRemoteData` or a dependent stage also needs, holding that worker can stall the very work being awaited.

### 2.1. Blocking Costs More Than CPU Time

While waiting, the thread performs no useful work. It still occupies a pool worker slot and retains stack, context, and other resources. When multiple workers wait simultaneously, the executor runs out of workers to pull subsequent tasks from the queue.

Thus, the core issue is not merely a slow call. The problem is holding a worker while graph progress depends on work requiring that same pool.

## 3. Thread Starvation in a Finite-Worker Executor

Suppose an executor has only one worker:

1. Task A runs on the single worker.
2. A creates task B and submits B to the same executor.
3. A calls `B.join()`.
4. B sits in the queue because the worker is busy running A.
5. A cannot finish because it awaits B; B cannot start because A has not yielded the worker.

~~~mermaid
sequenceDiagram
    participant Q as Executor queue
    participant W as Single worker
    W->>Q: Submit task B
    Q-->>W: B waits in queue
    W->>W: Task A calls B.join()
    Note over W: Worker blocked inside A
    Note over Q: B has no worker to run
    Note over W,Q: Zero progress
~~~

This is a starvation deadlock: the running task holds the worker needed to execute the task it is waiting for.

### 3.1. Bug Example with a Single-Thread Executor

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

CompletableFuture<String> outer =
    CompletableFuture.supplyAsync(() -> {
        CompletableFuture<String> inner =
            CompletableFuture.supplyAsync(
                () -> "completed",
                pool
            );

        return inner.join();
    }, pool);
~~~

The `outer` task runs on the sole worker. It submits `inner` to the same pool and then waits for `inner`. `inner` cannot execute until `outer` exits, yet `outer` exits only after `inner` completes.

This snippet illustrates the structural flaw; never call `join` inside a worker like this. If experimenting, run inside a timed test harness with isolated executor cleanup so stuck tasks cannot outlive the test.

### 3.2. Multiple Workers Can Still Starve

Increasing the pool from one to eight workers does not remove the root cause. If eight parent tasks occupy all eight workers and each waits for a child task on the same pool, every child task remains stuck in the queue.

More workers merely shift the threshold where failure strikes. They do not fix an invalid dependency between a blocking wait and an executor.

## 4. Using Composition to Release Workers

Instead of waiting on `inner` with `join()`, return that stage to the graph using `thenCompose`:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> "start", pool)
        .thenCompose(value ->
            CompletableFuture.supplyAsync(
                () -> value + "-completed",
                pool
            )
        );
~~~

The first stage completes and returns its value. `thenCompose` chains the next stage without holding the worker waiting. The initial task exits, freeing the worker to pick up the next task from the queue. The final result completes once the child stage completes.

### 4.1. Choosing the Right Combinator

| Data Relationship | Combinator |
| --- | --- |
| Synchronous value transformation | `thenApply` |
| Next step returns a `CompletionStage` | `thenCompose` |
| Two independent branches needing both results | `thenCombine` |
| Wait for both branches without needing values | `runAfterBoth` |
| Wait for many branches to complete | `allOf` |
| Take outcome of whichever branch finishes first | `anyOf` |

If a function returns a `CompletionStage`, `thenCompose` is usually the right choice. `thenApply` produces a nested future; calling `join` inside `thenApply` to unwrap the child stage injects blocking into the graph.

## 5. thenCompose Instead of Nested get/join

Suppose you must load an order and then use `customerId` to load the customer profile.

Blocking style:

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(() -> loadOrder("O-42"), ioExecutor)
        .thenApply(order ->
            CompletableFuture.supplyAsync(
                () -> loadCustomer(order.customerId()),
                ioExecutor
            ).join()
        );
~~~

The `thenApply` callback holds a thread while awaiting `loadCustomer`. If other callbacks or I/O tasks also need `ioExecutor`, the queue can stall.

Composition style:

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(() -> loadOrder("O-42"), ioExecutor)
        .thenCompose(order ->
            CompletableFuture.supplyAsync(
                () -> loadCustomer(order.customerId()),
                ioExecutor
            )
        );
~~~

`thenCompose` returns the child stage directly to the graph. The worker finishes the callback right after registering the next task rather than waiting for its outcome.

### 5.1. Do Not Unwrap Stages with join Just to Force Types

When a function already returns a `CompletionStage`, keep that type through the pipeline. Do not convert back to synchronous values mid-chain just to make code resemble ordinary imperative calls.

Chaining stages exposes dependencies to the runtime, lets workers handle other tasks during I/O waits, and gives callers a clean boundary to observe completion and errors.

## 6. thenCombine for Two Independent Branches

If two tasks do not depend on each other, launch both and combine their results:

~~~java
CompletableFuture<Customer> customer =
    loadCustomerAsync(customerId);

CompletableFuture<Inventory> inventory =
    loadInventoryAsync(productId);

CompletableFuture<Decision> decision =
    customer.thenCombine(inventory, (loadedCustomer, stock) ->
        decide(loadedCustomer, stock)
    );
~~~

No worker needs to block on `customer.join()` before calling `inventory.join()`. Both branches progress independently; `thenCombine` introduces a dependency only where both values are required.

If either branch completes exceptionally, the normal combining function does not run and the resulting stage becomes exceptional per contract.

## 7. allOf Is a Barrier; join After the Barrier Can Be Safe

`allOf` produces a stage that completes when all input futures complete. Once the barrier completes normally, every component future is ready; calling `join` inside the continuation to read values no longer waits.

~~~java
CompletableFuture<User> user = loadUserAsync(userId);
CompletableFuture<List<Order>> orders = loadOrdersAsync(userId);
CompletableFuture<Preferences> preferences =
    loadPreferencesAsync(userId);

CompletableFuture<Dashboard> dashboard =
    CompletableFuture.allOf(user, orders, preferences)
        .thenApply(ignored ->
            new Dashboard(
                user.join(),
                orders.join(),
                preferences.join()
            )
        );
~~~

The `join` calls inside `thenApply` here simply read already-completed results rather than waiting on pending work. If `allOf` completes exceptionally, `thenApply` is not invoked.

### 7.1. allOf Does Not Make Every join Safe

This pattern is safe solely because the barrier ensures component stages completed before the continuation runs. Never apply that reasoning to a future excluded from the barrier or child stages spawned after the barrier.

When combining just two values, `thenCombine` usually expresses the dependency more directly and with stronger typing.

## 8. Blocking at Boundaries vs. Blocking Inside Workers

Not every call to `get` or `join` is a bug. What matters is which thread is waiting and which resources the awaited work requires.

| Call Site | Assessment |
| --- | --- |
| `main` thread waiting at the end of a sample program | Acceptable |
| Synchronous adapter awaiting a stage with explicit request limits | Acceptable if capacity is accounted for |
| Pool worker waiting on a task needing the same pool | High risk of starvation/deadlock |
| Callback in common pool waiting on blocking I/O | Can exhaust shared workers |
| Web server event loop waiting on a future | Extremely dangerous; stalls multiple requests |
| Test thread waiting on a future with timeout | Usually appropriate when cleanup runs |

An API server should return `CompletionStage`/`CompletableFuture` to its framework when asynchronous responses are supported. When bridging to a synchronous API, wait at a separately managed boundary rather than blocking event loops or completion workers.

## 9. Non-Async Callbacks Can Run on Stage-Completing Threads

`thenApply`, `thenCompose`, and methods without the `Async` suffix may execute callbacks on the thread completing the source stage or the thread registering the callback if the stage is already complete. Thus, long or blocking callbacks can tie up the thread completing a branch.

~~~java
source.thenApply(value -> expensiveBlockingCall(value));
~~~

If `expensiveBlockingCall` performs I/O or lengthy computation, move it to an appropriate executor:

~~~java
source.thenApplyAsync(
    value -> expensiveBlockingCall(value),
    blockingIoExecutor
);
~~~

`Async` does not mean every stage automatically gets its own thread. It means the action is scheduled via the asynchronous execution facility. Without an executor argument, `Async` methods typically use `ForkJoinPool.commonPool` in default configurations.

### 9.1. Keep Synchronous Callbacks Short

Small, pure, non-blocking transformations fit `thenApply`. Heavy CPU work or blocking I/O should be classified and dispatched to dedicated executors. Never turn a source completion thread into the runner for a long processing chain.

## 10. Common ForkJoinPool Is Not a Catch-All for Arbitrary Blocking

`CompletableFuture` `Async` methods without an executor typically use the common `ForkJoinPool`. This pool is designed for fork/join and work-stealing workloads—generally tasks that decompose cleanly and do not block indefinitely.

Mechanisms in `ForkJoinPool` can compensate workers for recognized blocking or `ManagedBlocker` declarations. However, do not rely on compensation to provision capacity for arbitrary I/O calls. Compensation cannot make an unsafe blocking dependency graph safe.

### 10.1. Keep Blocking I/O Out of the Common Pool

When stages call databases or HTTP clients synchronously:
- Prefer native asynchronous APIs where available.
- Otherwise use a dedicated, bounded I/O executor.
- Set per-call timeouts.
- Bound in-flight requests to external services.
- Handle queue saturation and rejections.
- Measure executor wait times.

Do not create unbounded pools simply to dodge starvation. Scaling threads without bounding concurrency can overload databases, sockets, or downstream services.

## 11. Separating CPU and I/O Executors

A pipeline can contain both I/O and CPU steps:

- I/O: database queries, HTTP calls, file reads.
- CPU: parsing, validation, calculation, encryption.
- Persist: database writes or message publishing.

Separate executors allow bounding and observing each workload class:

~~~mermaid
flowchart LR
    A["Start stage"] --> I["Bounded I/O executor"]
    I --> C["CPU executor"]
    C --> W["Bounded I/O executor"]
    W --> R["Completion"]
~~~

Examples:
- I/O executor concurrency sized to match connection pools and downstream limits.
- CPU executor worker count near available cores, tuned by workload.
- Bounded queues so overload produces explicit rejections or backpressure.

### 11.1. Bounded Queues and Rejections

`Executors.newFixedThreadPool` fixes worker count yet uses an unbounded queue by default. If producers submit faster than workers process, queues can grow continuously and exhaust memory.

For production services, prefer `ThreadPoolExecutor` with bounded queues and explicit rejection policies. On rejection, stages should complete exceptionally or callers must handle admission failures. Never silently drop required tasks.

### 11.2. Downstream Resource Limits

Having 50 I/O workers does not mean the database can handle 50 concurrent queries. Cap concurrency to match connection pools, API quotas, and downstream capacity.

Semaphores or bulkheads can limit concurrent calls. When permits run out, choose bounded waiting with timeout, fail-fast rejection, or bounded queueing per SLA.

## 12. get(timeout) Only Limits Wait Time

`get(timeout, unit)` prevents callers from waiting forever:

~~~java
try {
    Result result = future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Caller wait time expired.
}
~~~

`TimeoutException` indicates the caller stopped waiting. It does not cancel the future, interrupt the supplier, or stop running HTTP/database requests.

If a caller catches `TimeoutException` and ignores the future, background work can keep running and holding resources.

### 12.1. orTimeout and completeOnTimeout

`orTimeout` completes the `CompletableFuture` exceptionally with `TimeoutException` when the deadline passes. `completeOnTimeout` completes the future with a fallback value. Both govern the future's outcome; do not treat them as cancellation APIs for underlying resources.

To stop an HTTP call, use the HTTP client's cancellation handle. To interrupt a Java task, retain the executing `Future`/`FutureTask` or use a cancellation token checked proactively by the task.

## 13. Differences Between get() and join() on Interruption

| Method | While waiting | Interruption handling |
| --- | --- | --- |
| `get()` | Blocks until complete | Throws `InterruptedException` |
| `get(timeout, unit)` | Blocks up to deadline | Throws `InterruptedException` or `TimeoutException` |
| `join()` | Blocks until complete | Does not declare `InterruptedException`; do not use it as an interruptible wait |
| `getNow(value)` | Non-blocking | Returns fallback if not completed normally |

When catching `InterruptedException`, perform appropriate stopping/cleanup and restore the interrupt status if not rethrowing the exception:

~~~java
try {
    return future.get();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting was interrupted", interrupted);
}
~~~

Never catch `InterruptedException` and keep waiting or looping as if nothing happened. With `join`, callers do not receive `InterruptedException`; therefore avoid `join` inside workers that must react promptly to shutdown/interruption.

## 14. Do Not Poll Futures with isDone()

An anti-pattern is spinning in a loop:

~~~java
while (!future.isDone()) {
    // wait
}
~~~

This is busy waiting: the thread burns CPU polling status instead of performing other work. It also hides dependency relationships.

Chain a callback instead:

~~~java
future.thenAccept(this::processResult);
~~~

Or use `allOf`/`thenCombine` when awaiting multiple results. When genuinely waiting at a synchronous boundary, use timed `get` instead of a polling loop.

## 15. Cancellation Must Reach the Actual Task

When a caller cancels a `CompletableFuture`, do not assume the supplier running on an executor stopped. `CompletableFuture.cancel(true)` does not use `mayInterruptIfRunning` to control running computations.

A sound cancellation design:
- Ties a cancellation scope to the request or graph.
- Retains handles for HTTP requests, database queries, or `FutureTask`s.
- Passes cancellation tokens to long CPU steps so they check at safe points.
- Configures timeouts on I/O clients.
- Cleans up resources and releases semaphores in `finally`.
- Records both tasks signaled for cancellation and tasks actually stopped.

Cancelling a downstream stage does not automatically cancel siblings or upstream stages. In multi-branch graphs, coordinators must track which branches share a cancellation scope.

## 16. Java 17: Pipeline That Never Blocks Workers Waiting on Dependencies

The following example:
- Loads the order on an I/O executor.
- Once `customerId` is known, loads customer and product price independently.
- Uses `thenCombine` to merge both branches.
- Offloads CPU calculations to a CPU executor.
- Persists the quote via the I/O executor.
- Returns `CompletableFuture` to the caller for further composition.

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class NonBlockingQuotePipeline {
    record Order(String id, String customerId, String productId,
                 BigDecimal quantity) {}
    record Customer(String id, String tier) {}
    record Price(BigDecimal unitPrice, BigDecimal taxRate) {}
    record Inputs(Order order, Customer customer, Price price) {}
    record Quote(String orderId, BigDecimal total) {}

    static CompletableFuture<Quote> createQuote(
            String orderId,
            Executor ioExecutor,
            Executor cpuExecutor) {

        CompletableFuture<Order> orderFuture =
            CompletableFuture.supplyAsync(
                () -> loadOrder(orderId),
                ioExecutor
            );

        return orderFuture.thenCompose(order -> {
            CompletableFuture<Customer> customerFuture =
                CompletableFuture.supplyAsync(
                    () -> loadCustomer(order.customerId()),
                    ioExecutor
                );

            CompletableFuture<Price> priceFuture =
                CompletableFuture.supplyAsync(
                    () -> loadPrice(order.productId()),
                    ioExecutor
                );

            return customerFuture
                .thenCombine(priceFuture,
                    (customer, price) ->
                        new Inputs(order, customer, price)
                )
                .thenApplyAsync(
                    inputs -> calculate(inputs),
                    cpuExecutor
                )
                .thenCompose(quote ->
                    CompletableFuture.supplyAsync(() -> {
                        saveQuote(quote);
                        return quote;
                    }, ioExecutor)
                );
        });
    }

    static Quote calculate(Inputs inputs) {
        BigDecimal subtotal =
            inputs.price().unitPrice()
                .multiply(inputs.order().quantity());

        BigDecimal discountRate =
            discountForTier(inputs.customer().tier());

        BigDecimal discounted =
            subtotal.multiply(BigDecimal.ONE.subtract(discountRate));

        BigDecimal total =
            discounted.multiply(
                BigDecimal.ONE.add(inputs.price().taxRate())
            );

        return new Quote(inputs.order().id(), total);
    }

    static void shutdown(ExecutorService executor)
            throws InterruptedException {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    // Replace these adapters with real repository operations.
    static Order loadOrder(String id) {
        throw new UnsupportedOperationException("Implement repository");
    }

    static Customer loadCustomer(String id) {
        throw new UnsupportedOperationException("Implement repository");
    }

    static Price loadPrice(String productId) {
        throw new UnsupportedOperationException("Implement repository");
    }

    static BigDecimal discountForTier(String tier) {
        throw new UnsupportedOperationException("Implement policy");
    }

    static void saveQuote(Quote quote) {
        throw new UnsupportedOperationException("Implement repository");
    }

    public static void main(String[] args) throws Exception {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(16);
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(
            Math.max(1, Runtime.getRuntime().availableProcessors())
        );

        try {
            CompletableFuture<Quote> result =
                createQuote("O-42", ioExecutor, cpuExecutor);

            // This is the synchronous application boundary, not a pool worker.
            Quote quote = result.get(10, TimeUnit.SECONDS);
            System.out.println(quote);
        } finally {
            try {
                shutdown(ioExecutor);
            } finally {
                shutdown(cpuExecutor);
            }
        }
    }
}
~~~

In real applications, repository adapters must define their own timeouts and cancellation. The two executors here demonstrate workload separation; production requires bounded queues, concurrency limits, rejection policies, and metrics. The `main` thread blocks only at the demo program's boundary. If this were a request handler inside an event loop or bounded worker pool, return the stage to the framework instead of calling `get`.

### 16.1. Setting Timeouts Without Mistaking Them for I/O Cancellation

Callers can bound wait time:

~~~java
CompletableFuture<Quote> bounded =
    createQuote(orderId, ioExecutor, cpuExecutor)
        .orTimeout(3, TimeUnit.SECONDS);
~~~

If `bounded` times out, the caller receives `TimeoutException`. Already-started repository operations may keep running. Propagate a cancellation scope to the relevant clients if child requests must stop and release resources.

## 17. Valid Uses of allOf and join

Some workflows must await multiple branches and process their results together. Use `allOf` as a barrier:

~~~java
CompletableFuture<A> a = loadAAsync();
CompletableFuture<B> b = loadBAsync();
CompletableFuture<C> c = loadCAsync();

CompletableFuture<Result> result =
    CompletableFuture.allOf(a, b, c)
        .thenApply(ignored ->
            combine(a.join(), b.join(), c.join())
        );
~~~

The `join` calls inside this continuation merely read already-completed results after the barrier. This is intentional usage, distinct from a worker submitting a task to the same pool and joining a pending task.

When combining two stages, `thenCombine` is usually cleaner. When aggregating a dynamic number of stages, `allOf` helps, though you must manually map results into a typed collection.

## 18. Deterministically Testing Thread Starvation

Do not rely on long sleeps hoping a race condition surfaces. Test using a single-thread executor and manually controlled futures.

Useful tests:
- Reproduce an outer task submitting an inner task to the same single-thread pool and waiting for it.
- Verify the `thenCompose` version finishes without requiring an extra worker.
- Verify `thenCombine` runs only after both branches complete.
- Verify timeouts are not misinterpreted as stopping background tasks.
- Verify executor rejections propagate as exceptional completions.
- Verify shutdown leaves no orphaned workers or leaked resources.

Use short test timeouts so suites do not hang. Always clean up executors after tests; if a test intentionally creates stuck tasks, isolate them in a dedicated executor and ensure tests leave no non-daemon workers behind.

## 19. Observing Starvation in Production

Warning signs:
- Queue depth rises while throughput drops.
- Active worker count stays pinned at maximum.
- Many thread stacks sit inside `CompletableFuture.join` or `waitingGet`.
- Child tasks sit in queues with no worker running them.
- Latency rises even while CPU utilization stays low.
- Timeouts and rejections climb together.
- Completion callbacks get delayed because completing threads are running blocking work.

Thread dumps reveal where workers are waiting. JFR can expose thread parks, monitor contention, and execution durations. Tag metrics by executor, operation, and stage name to identify which pool is congested.

### 19.1. Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Active worker count | Currently busy workers |
| Queue depth | Tasks waiting in queue |
| Task wait time | Time from submission to start |
| Task execution time | Actual run duration |
| Rejected task count | Tasks rejected on overload |
| Completion latency | Time from stage creation to completion |
| Timeout/cancellation count | Requests expired or cancelled |
| Blocking wait count | Worker waits on futures if instrumented |
| Downstream in-flight | Active calls to databases/APIs |

## 20. Common Design Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Pool stalls with queued tasks | Workers waiting on child tasks in the same pool | Replace `join`/`get` with composition |
| Fails only under heavy load | Multiple parent tasks occupy all workers | Test with small pools and bound concurrency |
| `get(timeout)` expires yet server stays busy | Timeout ends only the caller's wait | Send cancellation to real tasks/clients |
| Common pool slows entire app | Blocking I/O occupies shared workers | Separate I/O executors or use async APIs |
| Callbacks delay other stages | Non-`Async` callbacks run lengthy work | Use `Async` with suitable executors |
| Unbounded queue growth | Fixed thread pool has unbounded queue | Bounded queues, admission control, and rejections |
| Adding threads brings no improvement | Downstream already overloaded or dependencies block | Limit concurrency and fix graph |
| Threads held after cancellation | Future state changed yet I/O did not stop | Client cancellation, timeouts, and cleanup |
| Calling `join` per branch sequentially | Fails to model independence | `thenCombine` or `allOf` |
| Polling `isDone` burns CPU | Busy waiting | Composition or timed boundary waits |

## 21. Practice Exercise

An order service uses a fixed thread pool with 4 workers. Each request launches a parent task on this pool. The parent task:
1. Loads the order.
2. Submits two child tasks to load customer and inventory onto the same pool.
3. Calls `join()` on both child tasks.
4. Computes the decision and returns the result.

With four concurrent requests, all four workers may run parent tasks waiting on child tasks.

Requirements:

1. Draw the dependency graph and indicate which workers hold slots.
2. Explain why child tasks cannot start even though they were submitted.
3. Rewrite using `thenCompose` to load the order and then launch customer and inventory.
4. Use `thenCombine` to combine customer and inventory.
5. Offload CPU calculation to a separate executor.
6. Identify where `get()` is acceptable at the application boundary.
7. Explain why `get(timeout)` does not cure pool starvation.
8. Propose bounded queues, rejection policies, and downstream request limits.
9. Design cancellation when an HTTP client disconnects.
10. List metrics and thread dump evidence confirming thread starvation.

### Reference Hints

- Four parent tasks occupy all four workers; child tasks sit queued in the same executor.
- Zero free workers remain to execute child tasks, so parent tasks can never finish.
- `thenCompose` hands the child stage to the graph and frees the worker after the callback.
- `thenCombine` joins both independent results without blocking threads.
- `get(timeout)` bounds only caller wait time; the worker remains occupied until the wait ends.
- Server APIs should return `CompletionStage` if the framework supports it; never block event loops.
- Cancellation needs scopes, HTTP request handles, timeouts, and cleanup.
- Monitor active workers, queue depth, task wait time, completion latency, rejections, and stacks blocked in `join`/`get`.

## 22. Key Takeaways

- `join()` and `get()` block threads if the future is incomplete.
- Waiting on tasks needing the same executor causes thread starvation or deadlock.
- Increasing worker counts shifts the threshold without fixing flawed blocking dependencies.
- `thenCompose` chains asynchronous stages without holding waiting workers.
- `thenCombine` merges two independent branches; `allOf` forms a multi-branch barrier.
- `join` after `allOf` is safe when the barrier completed normally and all component futures are ready.
- Non-`Async` callbacks may run on stage-completing threads; keep them short and non-blocking.
- Separate CPU and I/O executors, and bound queues and downstream concurrency.
- Common `ForkJoinPool` uses work-stealing; do not rely on it to absorb arbitrary blocking I/O.
- `get(timeout)`, `orTimeout`, and `completeOnTimeout` bound wait/outcome without automatically stopping background work.
- Cancellation must propagate to tasks or clients owning underlying resources.
- Use thread dumps, queue metrics, and task wait times to detect starvation.

When designing a `CompletableFuture` pipeline, verify **which thread runs each callback, whether awaited tasks need that same executor, and whether dependencies can be expressed as stages instead of holding workers**. This structure keeps graphs progressing smoothly even while branches await I/O.
