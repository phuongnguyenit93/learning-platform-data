# Future Values and Task Dependencies

In a dataflow program, a task can start when the required data is ready. A task that reads a customer profile and a task that checks inventory can run independently; the step that computes the order decision must run only after both complete. We need to represent both the not-yet-available result and the dependency relationships between steps.

In Java, `Future` represents a result that will be available in the future. `CompletableFuture` extends that idea with manual completion, callback registration, and composition of multiple asynchronous steps into a dependency chain. `CompletionStage` provides an interface to describe continuation computations without forcing callers to depend on how a future is completed.

This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module. It explains completion states, how to build a dependency graph, the differences among `thenApply`, `thenCompose`, `thenCombine`, `allOf`, and `anyOf`, how to choose an executor, exception/cancellation/timeout handling, threading and memory visibility rules, as well as backpressure limits. The Java 17 example builds an order-processing pipeline with two independent branches, a combining step, and a subsequent asynchronous step.

## 1. From Future to CompletableFuture

An asynchronous operation typically returns before the final result is ready. The caller needs an object representing that result so it can:
- Check whether the task has completed.
- Retrieve the result when it is ready.
- Wait for a bounded duration.
- Receive the error if the task fails.
- Register the next processing step without blocking the current thread.

`Future<T>` provides this basic model. However, with `Future` alone, callers often have to call `get()` to wait and manually coordinate subsequent steps. That easily leads to blocking code and makes it difficult to express a graph with multiple branches.

`CompletableFuture<T>` is both a `Future` holding a result of type `T` and a stage that can be completed and chained to other stages. A stage can:
- Receive the previous result and transform it.
- Wait for another stage and combine the results.
- Run an independent action.
- Transition to another asynchronous stage.
- Turn an error into a fallback value or propagate the error further.

### 1.1. Future and CompletionStage

| API | Role |
| --- | --- |
| `Future<T>` | Represents a future result; supports get, timeout, cancel, and status checks |
| `CompletionStage<T>` | Describes a continuation computation after a stage completes |
| `CompletableFuture<T>` | Implements both Future and CompletionStage; supports manual completion and callback composition |

When designing a library API, returning `CompletionStage<T>` can help restrict the caller's control. When you need manual completion, integration with an executor, or internal pipeline construction, use `CompletableFuture<T>`.

### 1.2. An Unavailable Value Is Not Null

An incomplete future is a distinct state. It does not mean the result is `null`. When a future completes normally, the result may be `null` if the type and contract allow it; while incomplete, there is no result yet to read.

Distinguish between:
- Incomplete: the computation is running or waiting on dependencies.
- Completed with a value: the result is ready.
- Completed with `null`: the computation succeeded and its value is `null`.
- Completed exceptionally: the computation ended with an error.
- Cancelled: the future was completed in the cancelled state.

## 2. CompletableFuture as a Node in a Dataflow Graph

Each future represents an asynchronous value or outcome. A callback establishes a dependency from an upstream stage to a downstream stage.

~~~mermaid
flowchart TD
    O["Order"]
    C["Load customer"]
    I["Check inventory"]
    E["Combine customer + inventory"]
    V["Validate order"]
    P["Authorize payment"]
    R["Build result"]

    O --> C
    O --> I
    C --> E
    I --> E
    E --> V
    V --> P
    P --> R
~~~

The customer and inventory branches are independent, so they can run in parallel. The combine node requires both results. The payment node depends on the validation result. This is a data dependency graph, not a sequential list of statements.

### 2.1. Dependencies Determine When a Stage Runs

A stage can run only when its required dependencies have completed:
- A unary stage waits for one upstream stage.
- A binary stage waits for two upstream stages.
- A barrier such as `allOf` waits for all provided stages.
- A race such as `anyOf` completes when any one stage completes.

The runtime is free to choose the thread executing callbacks according to the API and executor rules. You should not infer completion order solely from callback registration order.

### 2.2. Data Dependency and Control Dependency

A data dependency occurs when a callback needs the value of the previous stage. A control dependency only requires a stage to complete before running the next step, without necessarily using its result.

For example:
- `thenApply(order -> order.total())` uses upstream data.
- `thenRun(() -> audit())` only requires upstream completion.
- `thenAccept(result -> publish(result))` consumes the value without producing a new useful result.

Choosing the right callback style makes it clear in the graph which data flows across each edge.

## 3. States and Ways to Complete

A `CompletableFuture` can complete in one of the following ways:
- Normal completion via `complete(value)`.
- Exceptional completion via `completeExceptionally(error)`.
- Cancellation via `cancel(mayInterruptIfRunning)`.
- Completion by a task submitted via `supplyAsync` or `runAsync`.
- Completion by a dependent stage after its upstream completes.

Only the first successful completion determines the outcome. If one thread calls `complete(value)` while another calls `completeExceptionally(error)`, only one side wins; the method returns a boolean indicating whether the outcome was accepted.

~~~mermaid
stateDiagram-v2
    [*] --> Incomplete
    Incomplete --> Completed: complete(value)
    Incomplete --> Failed: completeExceptionally(error)
    Incomplete --> Cancelled: cancel()
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

### 3.1. Creating a Future

`completedFuture(value)` creates a future already completed normally. `failedFuture(error)` creates a future already completed exceptionally. `supplyAsync(supplier)` runs a supplier and completes with its return value. `runAsync(runnable)` runs a task that returns no value and completes with `Void`.

~~~java
CompletableFuture<String> ready =
    CompletableFuture.completedFuture("ready");

CompletableFuture<Integer> calculated =
    CompletableFuture.supplyAsync(() -> 20 + 22);

CompletableFuture<Void> logged =
    CompletableFuture.runAsync(() -> System.out.println("started"));
~~~

If the supplier or runnable throws an exception, the corresponding future completes exceptionally. The exception is not thrown directly to the caller at the time `supplyAsync` is invoked.

### 3.2. Manual Completion

You can create a future and hand completion control to an external callback:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

externalClient.fetch(value -> {
    if (value != null) {
        result.complete(value);
    } else {
        result.completeExceptionally(
            new IllegalStateException("Empty response")
        );
    }
});
~~~

This is how legacy callback APIs are bridged to `CompletionStage`. Ensure every path completes the future, including error callbacks, timeouts, or cancellation. If any path fails to call complete, consumers may wait indefinitely.

### 3.3. complete, completeExceptionally, and obtrude

`complete` and `completeExceptionally` take effect only if the future is not yet complete. `obtrudeValue` and `obtrudeException` can overwrite the observable result even after the future has completed; they easily cause dependent stages to see inconsistent outcomes. Use obtrude methods only in special recovery situations, not as a normal error-handling mechanism.

## 4. thenApply: Transforming a Value

`thenApply` receives the value from the previous stage and returns a new value:

~~~java
CompletableFuture<String> name =
    CompletableFuture.supplyAsync(() -> "  dataflow  ");

CompletableFuture<Integer> length =
    name.thenApply(String::trim)
        .thenApply(String::length);
~~~

Type relationship:

\[
CompletionStage<T> \xrightarrow{T \to U} CompletionStage<U>
\]

Use `thenApply` when the callback is a fast, synchronous transformation that does not return another future.

Examples:
- Parse JSON into a record.
- Normalize a name.
- Calculate the total amount from an order.
- Extract a field from a response.
- Map an entity to a DTO.

If the callback returns `CompletableFuture<U>`, `thenApply` produces a nested future of type `CompletableFuture<CompletableFuture<U>>`. That case typically calls for `thenCompose`.

## 5. thenCompose: Chaining a Dependent Asynchronous Task

`thenCompose` is used when the next step itself returns a `CompletionStage`. It chains the two stages into a dependency sequence and flattens the nested future.

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(() -> customerRepository.find("c-42"));

CompletableFuture<List<Order>> orders =
    customer.thenCompose(c ->
        orderRepository.findByCustomerAsync(c.id())
    );
~~~

Type relationship:

\[
CompletionStage<T> \xrightarrow{T \to CompletionStage<U>}
CompletionStage<U>
\]

Use `thenCompose` for:
- Calling the next service based on a newly received ID.
- Reading from a database after determining a partition or key.
- Calling a payment API after a validation step.
- Running an asynchronous subgraph once input data is ready.

Do not use `thenApply` returning a nested future if the caller needs the final result. A `thenCompose` chain expresses the dependency clearly and allows child-stage exceptions to propagate through the same graph.

## 6. thenCombine: Combining Two Independent Branches

`thenCombine` waits for both stages to complete normally and then invokes a function that combines the two values.

~~~java
CompletableFuture<Customer> customer =
    loadCustomerAsync("customer-7");

CompletableFuture<Inventory> inventory =
    checkInventoryAsync("sku-9");

CompletableFuture<OrderContext> context =
    customer.thenCombine(
        inventory,
        OrderContext::new
    );
~~~

Both branches can be started independently before combining. Creating the second branch inside the `thenApply` of the first branch accidentally makes them sequential.

Use `thenCombine` when:
- Both customer and inventory are needed before making a decision.
- Both profile and configuration are needed before rendering.
- Results from two independent services are required.
- Separately loaded metadata and payload need to be joined.

`thenAcceptBoth` receives both values without producing a new result. `runAfterBoth` simply runs an action after both complete, without receiving any values.

## 7. allOf and anyOf

### 7.1. allOf: Waiting for All

`CompletableFuture.allOf(f1, f2, ...)` returns a `CompletableFuture<Void>` that completes when all input futures complete. If any future completes exceptionally, `allOf` also completes exceptionally once the barrier completes according to its semantics.

`allOf` does not collect values on its own. After the barrier completes normally, read each completed future to obtain its result.

~~~java
List<CompletableFuture<String>> futures = ids.stream()
    .map(this::loadNameAsync)
    .toList();

CompletableFuture<List<String>> allNames =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture<?>[]::new)
    ).thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
~~~

Use `allOf` when all results are required before proceeding. For large lists, bound the number of tasks created concurrently; `allOf` itself does not limit concurrency.

### 7.2. anyOf: Waiting for Any Stage

`anyOf` completes when any one of the futures completes, returning `CompletableFuture<Object>` because the input futures may have different types.

~~~java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(primary, replica);
~~~

`anyOf` is a completion race, not "first successful result". If the first future completes exceptionally, `anyOf` may complete exceptionally even if another future succeeds later. If first-success semantics are required, you must build custom logic to ignore errors and complete on the first successful result.

Do not assume the remaining futures are cancelled after `anyOf` completes. If redundant work must be stopped, manage cancellation and resources explicitly.

## 8. Choosing Callbacks With or Without Results

| Method | Receives upstream value | Returns new value | Purpose |
| --- | --- | --- | --- |
| `thenApply` | Yes | Yes | Transform |
| `thenAccept` | Yes | Void | Consume |
| `thenRun` | No | Void | Run after completion only |
| `thenCompose` | Yes | Stage U | Chain async stage |
| `thenCombine` | Two values | Yes | Combine two branches |
| `thenAcceptBoth` | Two values | Void | Consume two branches |
| `runAfterBoth` | No | Void | Control dependency of two branches |
| `applyToEither` | One value | Yes | Use the first completed stage's result per either semantics |
| `acceptEither` | One value | Void | Consume the winning stage |
| `runAfterEither` | No | Void | Run after either stage |

The `Either` methods should not be used as a retry or first-success mechanism without explicitly handling exceptional completions.

## 9. Synchronous and Async Variants

Many method groups have two forms:
- `thenApply`, `thenCompose`, `thenCombine`.
- `thenApplyAsync`, `thenComposeAsync`, `thenCombineAsync`.

For methods without the `Async` suffix, the callback may run on the thread that completes the upstream stage or on the thread registering the callback if upstream is already complete. Do not rely on a specific thread or a specific scheduling order.

For the `Async` variant:
- Without an executor argument: typically uses the default asynchronous execution facility, usually `ForkJoinPool.commonPool()`.
- With an executor argument: the callback is submitted to that executor.

~~~java
ExecutorService cpuPool = Executors.newFixedThreadPool(4);

CompletableFuture<Result> result =
    loadAsync()
        .thenApplyAsync(this::parse, cpuPool)
        .thenApplyAsync(this::calculate, cpuPool);
~~~

### 9.1. When to Use Async?

Use `Async` when:
- The callback is CPU-intensive and must be offloaded from an I/O completion thread.
- The callback may block and needs a separately managed executor.
- Resources must be bounded by an executor with a bounded queue.
- Workloads need isolation so heavy callbacks do not slow down upstream completion threads.

There is no need to add `Async` to every callback. Every additional task submission adds overhead and can make the graph harder to observe. Small, fast mappings can use `thenApply` if the current execution thread is appropriate.

### 9.2. Choosing an Executor by Workload Type

| Workload | Typical suitable executor | Notes |
| --- | --- | --- |
| Blocking I/O | Dedicated I/O pool | Limit thread and connection counts |
| CPU-bound | Fixed pool near core count | Avoid oversubscription |
| Short callback | Controlled inline continuation | Do not block completion threads |
| Workload needing isolation | Per-dependency dedicated executor | Measure queue depth and rejections |
| Scheduled timeout | Scheduler/runtime timeout facility | Do not use for running business work |

`ForkJoinPool.commonPool()` is a process-wide shared resource. Blocking I/O or long callbacks can exhaust its workers and impact unrelated tasks. For blocking I/O, use a dedicated executor or an appropriate I/O mechanism.

### 9.3. Executor Rejection

If an executor has been shut down or its queue is full, task submission may be rejected. With async stages, submission errors typically cause the dependent stage to complete exceptionally. Define who owns the executor, when it shuts down, and handle rejections as observable failures.

## 10. Exceptions in a Completion Graph

If a supplier or callback throws an exception, the corresponding stage completes exceptionally. Normal dependent stages do not run their value-processing callbacks; the error propagates downstream until a stage handles it.

Three key methods:

### 10.1. exceptionally

`exceptionally` receives the error and returns a replacement value:

~~~java
CompletableFuture<User> safeUser =
    loadUserAsync(id)
        .exceptionally(error -> User.guest());
~~~

Use this when a valid fallback exists. Do not turn every error into a default value if doing so hides data or system failures.

### 10.2. handle

`handle` is invoked whether upstream succeeds or fails and can transform both cases into a single result:

~~~java
CompletableFuture<Result> result =
    loadAsync().handle((value, error) -> {
        if (error != null) {
            return Result.failed(error.getMessage());
        }
        return Result.success(value);
    });
~~~

This is a general transformation from a `(value, error)` pair to a new result. If the `handle` callback itself throws an exception, the new stage also completes exceptionally.

### 10.3. whenComplete

`whenComplete` observes the result for logging/metrics/cleanup while preserving the upstream outcome if the callback does not throw:

~~~java
CompletableFuture<Response> observed =
    requestAsync()
        .whenComplete((value, error) ->
            metrics.record(value, error)
        );
~~~

If the `whenComplete` callback itself throws an error, the dependent stage may complete exceptionally. Observation callbacks should be short, safe, and not corrupt the main completion path.

### 10.4. Exception Wrapping

When using `get()`, errors are typically wrapped in `ExecutionException`. When using `join()`, errors are typically wrapped in `CompletionException`. Unwrap the cause when logging or mapping errors, while preserving the original error type to distinguish timeouts, cancellations, validation errors, and infrastructure failures.

## 11. Cancellation and Timeout

### 11.1. Cancellation

Calling `cancel(true)` on a `CompletableFuture` completes the future exceptionally with `CancellationException`. The `mayInterruptIfRunning` parameter does not guarantee interrupting an actively running computation the way a typical `FutureTask` does. `CompletableFuture` does not directly own every underlying task or I/O resource behind it.

Cancellation does not automatically cancel all upstream/downstream operations. A child stage may still be running, or an HTTP request may still be processed by the provider. If end-to-end cancellation is needed:
- Keep handles to the actual requests/tasks.
- Pass cancellation tokens or use the client's cancel API.
- When the caller cancels the graph, cancel the related operations.
- Close resources and release permits.
- Determine whether side effects may already have been committed.

### 11.2. orTimeout

`orTimeout(timeout, unit)` completes the future exceptionally with `TimeoutException` if it does not finish in time. The method returns the future itself, so the timeout affects the target instance on which it is called.

### 11.3. completeOnTimeout

`completeOnTimeout(value, timeout, unit)` completes the future normally with a fallback value on timeout. Use it only when the fallback has clear business meaning. Do not turn timeouts into fabricated successful data.

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .completeOnTimeout(Profile.unknown(), 500, TimeUnit.MILLISECONDS);
~~~

A timeout does not prove an external operation did not occur. If a payment provider already processed the request but the response was delayed, retrying may duplicate side effects. Use idempotency keys and operation status checks to resolve ambiguous outcomes.

## 12. Blocking, join, and Deadlock/Starvation

`get()` and `join()` block the calling thread until the future completes. They are useful at synchronous boundaries such as `main` methods or tests, but using them between callbacks forfeits asynchronous benefits.

Avoid:
~~~java
CompletableFuture<Result> result =
    loadAsync().thenApply(value -> {
        Other other = loadOtherAsync(value.id()).join();
        return combine(value, other);
    });
~~~

This approach blocks the thread executing the callback to wait for another task. If the callback runs on a small pool and all workers are waiting on tasks that require that same pool, the system can suffer starvation or deadlock.

Prefer:
~~~java
CompletableFuture<Result> result =
    loadAsync().thenCompose(value ->
        loadOtherAsync(value.id())
            .thenApply(other -> combine(value, other))
    );
~~~

Key rules:
- Do not block inside the common pool when avoidable.
- Do not hold locks while waiting on a future.
- Do not call `join`/`get` inside a callback merely to chain stages.
- Separate blocking I/O from CPU executors.
- Monitor queue length, active threads, rejections, and completion latency.
- Block only at boundaries where the caller genuinely needs a synchronous result.

## 13. Memory Visibility and Thread Safety

`CompletionStage` guarantees that stage results are published to dependent actions according to the API's memory-consistency rules. When a future completes, a dependent callback can observe data written before completion via the corresponding synchronization happens-before relationship.

However, `CompletableFuture` does not make mutable objects thread-safe. If multiple branches mutate a shared `ArrayList` or shared object simultaneously, race conditions still occur.

Prefer:
- Using immutable records/value objects.
- Having each branch produce its own result.
- Combining data in `thenCombine`.
- Not sharing mutable accumulators across concurrent callbacks without synchronization.
- Using concurrent collections/atomic primitives when shared state is truly needed.
- Not mutating an object after publishing it to multiple branches.

For example, two branches receiving the same mutable `OrderContext` and modifying different fields can produce inconsistent results. Instead, each branch returns an immutable `Customer` and `Inventory` separately, and a new `OrderContext` is constructed at the combine node.

## 14. CompletableFuture Does Not Provide Built-in Backpressure

`CompletableFuture` represents a single result. It is not a stream protocol and has no element-level demand concept like Reactive Streams.

If you create one million futures at once:
- One million tasks may be submitted.
- Queues can grow enormously.
- Memory retains closures, futures, and inputs.
- Downstream may not keep up.
- The executor may reject tasks or the system may hit OOM.

Ways to control load:
- Use a bounded `ThreadPoolExecutor` with a finite queue.
- Bound in-flight operations with a `Semaphore`.
- Split inputs into batches/windows.
- Create the next batch only after the current batch completes.
- Use sources that support pause/resume or demand.
- Switch to `Flow`/Reactive Streams when unbounded streams and end-to-end backpressure are required.

### 14.1. Limiting Concurrency with a Semaphore

A `Semaphore` can limit concurrent operations, but permits must be released on both success and failure paths. Avoid holding a permit after a future times out if the underlying I/O is still running; cancellation and resource lifecycle must coordinate so permits do not leak and true concurrency limits are not exceeded.

### 14.2. allOf Is Not Backpressure

`allOf` only waits on futures that have already been created. It does not regulate the rate of future creation and does not reduce in-flight operations. Bound work before submission rather than waiting until aggregation to deal with overload.

## 15. Context Propagation and Observability

A callback may execute on a different thread from the one that originally received the request. `ThreadLocal` values holding trace IDs, security contexts, or tenant contexts are not automatically propagated across all executors.

Recommendations:
- Pass context as an explicit parameter when appropriate.
- Use executor decorators to capture/restore context.
- Propagate trace/span context using your tracing library.
- Do not store security context in static mutable fields.
- Clear context after callbacks to avoid leaking state across requests.

Each critical stage should emit metrics:
- Started/completed/failed/cancelled counts.
- Queue wait and execution duration.
- In-flight count.
- Timeout/rejection count.
- Dependency latency.
- Failure category.
- Trace ID and correlation ID.

Do not attach unique per-event IDs to high-cardinality metric labels; use logs/traces for detailed identifiers.

## 16. Java 17: Order Processing Pipeline with Dependent Branches

The following example demonstrates:
1. Loading customer and inventory independently on an I/O executor.
2. Combining both results with `thenCombineAsync`.
3. Validating on a CPU executor.
4. Calling an asynchronous payment API via `thenComposeAsync`.
5. Applying a timeout and converting errors into a structured result.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class CompletableFutureOrderPipeline {
    public record Item(String sku, int quantity) {}

    public record Order(
        String orderId,
        String customerId,
        List<Item> items
    ) {
        public Order {
            items = List.copyOf(items);
        }
    }

    public record Customer(String id, boolean active) {}
    public record Inventory(boolean available) {}

    public record EnrichedOrder(
        Order order,
        Customer customer,
        Inventory inventory
    ) {}

    public record Payment(String paymentId, boolean authorized) {}

    public record Result(
        String orderId,
        String paymentId,
        boolean successful,
        String detail
    ) {}

    public interface CustomerClient {
        Customer find(String customerId);
    }

    public interface InventoryClient {
        Inventory check(List<Item> items);
    }

    public interface PaymentClient {
        CompletableFuture<Payment> authorize(EnrichedOrder order);
    }

    public static final class Pipeline {
        private final CustomerClient customerClient;
        private final InventoryClient inventoryClient;
        private final PaymentClient paymentClient;
        private final Executor ioExecutor;
        private final Executor cpuExecutor;

        public Pipeline(
                CustomerClient customerClient,
                InventoryClient inventoryClient,
                PaymentClient paymentClient,
                Executor ioExecutor,
                Executor cpuExecutor) {
            this.customerClient = Objects.requireNonNull(customerClient);
            this.inventoryClient = Objects.requireNonNull(inventoryClient);
            this.paymentClient = Objects.requireNonNull(paymentClient);
            this.ioExecutor = Objects.requireNonNull(ioExecutor);
            this.cpuExecutor = Objects.requireNonNull(cpuExecutor);
        }

        public CompletableFuture<Result> process(Order order) {
            CompletableFuture<Customer> customer =
                CompletableFuture.supplyAsync(
                    () -> customerClient.find(order.customerId()),
                    ioExecutor
                );

            CompletableFuture<Inventory> inventory =
                CompletableFuture.supplyAsync(
                    () -> inventoryClient.check(order.items()),
                    ioExecutor
                );

            CompletableFuture<EnrichedOrder> enriched =
                customer.thenCombineAsync(
                    inventory,
                    (c, i) -> new EnrichedOrder(order, c, i),
                    cpuExecutor
                );

            CompletableFuture<EnrichedOrder> validated =
                enriched.thenApplyAsync(this::validate, cpuExecutor);

            CompletableFuture<Result> result =
                validated.thenComposeAsync(
                    paymentClient::authorize,
                    ioExecutor
                ).thenApplyAsync(payment ->
                    new Result(
                        order.orderId(),
                        payment.paymentId(),
                        payment.authorized(),
                        payment.authorized() ? "authorized" : "declined"
                    ),
                    cpuExecutor
                );

            return result
                .orTimeout(3, TimeUnit.SECONDS)
                .exceptionally(error ->
                    new Result(
                        order.orderId(),
                        null,
                        false,
                        describeFailure(error)
                    )
                );
        }

        private EnrichedOrder validate(EnrichedOrder value) {
            if (!value.customer().active()) {
                throw new IllegalArgumentException("Customer is inactive");
            }
            if (!value.inventory().available()) {
                throw new IllegalStateException("Inventory unavailable");
            }
            return value;
        }
    }

    private static String describeFailure(Throwable error) {
        Throwable cause = error;
        while (cause.getCause() != null
                && (cause instanceof java.util.concurrent.CompletionException
                    || cause instanceof java.util.concurrent.ExecutionException)) {
            cause = cause.getCause();
        }
        return cause.getClass().getSimpleName() + ": " + cause.getMessage();
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(8);
        ExecutorService cpuPool = Executors.newFixedThreadPool(
            Math.max(2, Runtime.getRuntime().availableProcessors())
        );

        try {
            CustomerClient customers =
                customerId -> new Customer(customerId, true);

            InventoryClient inventory =
                items -> new Inventory(true);

            PaymentClient payments =
                order -> CompletableFuture.completedFuture(
                    new Payment("payment-42", true)
                );

            Pipeline pipeline = new Pipeline(
                customers,
                inventory,
                payments,
                ioPool,
                cpuPool
            );

            Order order = new Order(
                "order-42",
                "customer-7",
                List.of(new Item("sku-9", 2))
            );

            Result result = pipeline.process(order).join();
            System.out.println(result);
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
~~~

### 16.1. Reading the Dependency Graph

`customer` and `inventory` are submitted independently. There is no dependency between the two branches, so the runtime can execute them in parallel.

`thenCombineAsync` runs only after both results are ready. It creates a new `EnrichedOrder` instead of letting both branches mutate a shared mutable object.

`thenApplyAsync` validates business conditions. If `validate` throws an exception, the payment stage is not invoked and the error flows down to the result stage.

`thenComposeAsync` calls `PaymentClient` and flattens the returned `CompletionStage`. The executor governs the callback that calls `authorize`; the executor does not necessarily govern the thread the payment client uses to complete its internal future.

`orTimeout` sets a deadline on the result stage. `exceptionally` turns errors into a failed `Result` so the caller receives a uniform result type. If business logic needs to distinguish technical failures from declined payments, use a `Result` with an error code/category rather than a single `detail` string.

### 16.2. Limitations of the Example

- `CustomerClient` and `InventoryClient` are simulated synchronous calls run on the I/O pool; real implementations need timeouts and connection limits.
- `PaymentClient` returns a future; the client must have its own timeout, cancellation, and idempotency policies.
- A timeout on the result stage does not guarantee stopping an in-flight HTTP/database request.
- The example illustrates a single order; processing millions of orders requires bounded admission/concurrency.
- Executors are created and closed in `main`; in a server application, the container or component owning the pools must manage their lifecycle.
- `join()` is used only in `main` to illustrate a synchronous boundary where the result is awaited.

## 17. Testing Completion Graphs

Both results and dependency ordering should be verified:

| Scenario | Expectation |
| --- | --- |
| A supplier succeeds | Dependent stage receives the expected value |
| Supplier throws exception | Error propagates to dependent stages |
| `thenCompose` returns a failed future | Composed stage completes exceptionally |
| One `thenCombine` branch fails | Combine does not produce a normal result |
| `allOf` has one failing stage | Barrier completes exceptionally |
| `anyOf` has a failing stage complete first | Race can fail even if another branch succeeds later |
| Async callback | Runs through the specified executor |
| Executor shutdown/rejection | Dependent stage reflects the submission failure |
| Timeout | Target future completes with `TimeoutException` |
| Cancellation | Caller sees cancelled state; external operations need separate checks |
| Callback throws exception | Dependent stage completes exceptionally |
| `whenComplete` callback throws exception | Observed stage can become exceptional |

Use controllable executors or manually completed `CompletableFuture` instances to test ordering without relying on `sleep`. Tests should not assume a non-`Async` callback always runs on a specific thread.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `thenApply` when callback returns a future | Creates nested futures | Use `thenCompose` |
| Launching the second branch inside the first branch | Loses parallelism | Launch independently and `thenCombine` |
| Calling `join`/`get` inside a callback | Blocks pool, risking starvation | Chain with `thenCompose`/`thenCombine` |
| Using common pool for blocking I/O | Exhausts shared workers | Inject a dedicated I/O executor |
| Adding `Async` to every callback | Increases scheduling overhead | Split executors only when needed |
| Assuming `allOf` collects results | No list output | Keep the future list and read after the barrier |
| Assuming `anyOf` picks first success | A failing branch can win | Implement an explicit first-success policy |
| Treating timeout as stopped request | Side effects may still complete | Real cancellation and idempotency |
| Assuming `cancel(true)` always interrupts task | I/O or supplier keeps running | Use operation cancellation APIs/tokens |
| Treating `CompletableFuture` as a backpressured stream | Submits too many tasks | Bounded executor, semaphore, or Reactive Streams |
| Sharing mutable objects across branches | Race conditions | Immutable values and combine |
| Failing to shut down executors | Thread/resource leaks | Define ownership and shutdown lifecycle |
| Swallowing all errors with `exceptionally` | Masks system failures | Classify errors and apply intentional fallbacks |

## 19. Self-Practice Exercises

**Exercise 1 — Choosing a combinator.**

A step receives a `Customer` and calls `loadOrdersAsync(customer.id())`. Should you use `thenApply` or `thenCompose`?

*Hint:* `thenCompose`, because the callback returns a `CompletionStage`.

**Exercise 2 — Two independent branches.**

Reading a profile and reading configuration do not depend on each other. How do you wait for both and build a `Context`?

*Hint:* Launch two independent futures and use `thenCombine`.

**Exercise 3 — allOf.**

Why does `allOf(f1, f2)` not return `List<T>`?

*Hint:* The API is strictly a barrier returning `Void`; keep the input futures and read results after the barrier completes.

**Exercise 4 — anyOf.**

Future A completes exceptionally before future B succeeds. What outcome does `anyOf` produce?

*Hint:* `anyOf` can complete exceptionally with A; it does not search for the first successful result by default.

**Exercise 5 — Executor.**

A callback performs a blocking JDBC query. Should it run on the common pool?

*Hint:* Use a dedicated I/O executor, bound concurrency, and configure query timeouts.

**Exercise 6 — Cancellation.**

A caller cancels the pipeline future, yet the HTTP request keeps running. Why?

*Hint:* `CompletableFuture` does not automatically own/cancel every external operation; propagate cancellation to the HTTP client and release resources.

**Exercise 7 — Backpressure.**

A source creates 100,000 futures in a loop. Does `allOf` prevent queue growth?

*Hint:* No. `allOf` only waits on already-created futures; bound submission using a bounded executor, semaphore, or batching.

**Exercise 8 — Replay and side effects.**

A callback sends a payment and then times out. Why must a retry not create a new payment request with a new key?

*Hint:* The provider may already have processed the first request. Keep the idempotency key stable so retries look up the same logical operation.

## Conclusion

`CompletableFuture` represents a value that may complete in the future and lets you build a dependency graph across tasks. `thenApply` transforms one result; `thenCompose` chains another asynchronous stage; `thenCombine` joins independent branches; `allOf` creates a barrier waiting for all; and `anyOf` creates a race based on the first completion.

To keep the graph reliable, choose executors according to workload type, avoid blocking inside callbacks, handle exceptions/cancellation/timeouts deliberately, manage lifecycles, and avoid sharing mutable state without synchronization. `CompletableFuture` fits asynchronous computations with finite results; when throttling a continuous data stream by demand, add concurrency-limiting mechanisms or adopt Reactive Streams with backpressure.
