# CompletableFuture and the CompletionStage Contract

In Java, asynchronous processing is commonly modeled as a graph of interdependent tasks. A task can start immediately, complete after I/O returns, fail, or be cancelled. Downstream tasks should run only once their dependency conditions are satisfied.

`CompletionStage` provides the contract for describing a computation step that will complete in the future along with the steps that depend on its result. `CompletableFuture` is an implementation that can be explicitly completed, combined with an `Executor`, handle errors, and integrate with `Future`. When chaining multiple stages, the program forms a dataflow graph: the output of an upstream stage becomes the input data for the next stage.

Understanding the `CompletionStage` contract helps avoid mistakes such as creating nested futures, blocking threads unnecessarily, choosing the wrong executor, swallowing exceptions, or assuming that cancelling a future stops all background work. This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module, focusing on composition, completion semantics, execution policy, exceptions, cancellation, timeouts, and a Java 17 example.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Future`, `CompletionStage`, and `CompletableFuture`.
2. Explain normal completion, exceptional completion, and cancellation states.
3. Model dependent tasks using a stage graph.
4. Choose accurately between `thenApply`, `thenCompose`, `thenCombine`, and related method groups.
5. Distinguish synchronous callbacks from callbacks with the `Async` suffix.
6. Select an appropriate `Executor` and avoid blocking the common `ForkJoinPool`.
7. Handle errors with `exceptionally`, `handle`, `whenComplete`, and `exceptionallyCompose`.
8. Combine multiple tasks using `allOf` and `anyOf`.
9. Understand the limits of cancellation and how to propagate cancel signals to actual tasks.
10. Use timeouts, `minimalCompletionStage`, and `copy` to control asynchronous APIs.
11. Design, test, and observe a `CompletableFuture` pipeline that operates safely.

## 2. Future, CompletionStage, and CompletableFuture

These three types serve distinct roles:

| Type | Role | Key Capabilities |
| --- | --- | --- |
| `Future` | Represents a result that may become available in the future | `get`, done check, `cancel` |
| `CompletionStage` | Contract for a step that can be chained to subsequent steps | `thenApply`, `thenCompose`, `thenCombine`, error handling |
| `CompletableFuture` | Implementation of both `Future` and `CompletionStage` | Stage creation, explicit completion, stage composition, timeout, and completion control |

`Future` primarily lets the caller wait for a result or request cancellation. `CompletionStage` describes dependencies without forcing the caller to block to obtain a value. `CompletableFuture` combines both and provides many ways to create, complete, and connect stages.

An API can return `CompletionStage` so callers interact only with the asynchronous contract. Internally, the implementation keeps a `CompletableFuture` to coordinate completion.

### 2.1. What Does a Stage Represent?

A stage represents the outcome of an action that may complete later. Examples:
- Reading an order from cache.
- Calling a customer service.
- Computing tax from received data.
- Writing a result to a database.

A stage can be:
- Incomplete.
- Completed normally with a value or void.
- Completed exceptionally with an error.
- Cancelled if the implementation supports cancellation.

A stage does not necessarily spawn a dedicated thread. It simply represents a completion dependency; actual execution depends on the API creating the stage, the executor, and how callbacks are attached.

## 3. Completion Contract

`CompletionStage` defines the behavior of stages that depend on an upstream stage.

~~~mermaid
stateDiagram-v2
    [*] --> Incomplete
    Incomplete --> Normal: complete(value)
    Incomplete --> Exceptional: completeExceptionally(error)
    Incomplete --> Cancelled: cancel
    Normal --> [*]
    Exceptional --> [*]
    Cancelled --> [*]
~~~

### 3.1. Normal Completion

A stage completes normally when the action produces a result successfully. Dependent stages can receive that value:

~~~java
CompletableFuture<String> name =
    CompletableFuture.completedFuture("Lan");

CompletableFuture<Integer> length =
    name.thenApply(String::length);
~~~

`length` will complete with the value `3`. There is no need to call `get` or `join` to connect the two steps.

### 3.2. Exceptional Completion

If the action creating the stage throws an exception or the stage is completed via `completeExceptionally`, that stage completes exceptionally. Callbacks that handle only normal results, such as `thenApply`, will not be invoked with a fabricated success value.

Errors can be handled in a downstream stage using `exceptionally`, `handle`, or `exceptionallyCompose`.

### 3.3. First Completion Wins

`CompletableFuture` allows multiple components to race calling `complete` or `completeExceptionally`. Only the first completion operation succeeds; subsequent `complete` calls return `false` and do not alter the finalized outcome.

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

boolean first = future.complete("ready");
boolean second = future.complete("late");

System.out.println(first);  // true
System.out.println(second); // false
~~~

This mechanism is useful when results can arrive from multiple callbacks, though callers must define who owns completion and how late results are handled.

## 4. Connecting Stages into a Dataflow Graph

Each dependent stage is a new node in the graph. Edges express relationships: a downstream stage requires the result or completion state of an upstream stage.

~~~mermaid
flowchart TD
    A["Load order"] --> B["Load customer"]
    A --> C["Calculate subtotal"]
    B --> D["Calculate discount"]
    C --> E["Calculate tax"]
    D --> F["Build quote"]
    E --> F
    F --> G["Persist quote"]
~~~

In this graph, loading the customer and calculating the subtotal can run independently after the order is loaded. Building the quote requires both discount and tax. Persisting the quote runs only after the quote has been created.

`CompletionStage` lets you express these relationships directly through combinators rather than spawning threads, awaiting each result, and coordinating manually.

### 4.1. Creating a Stage from Synchronous Work

~~~java
CompletableFuture<String> ready =
    CompletableFuture.completedFuture("order-42");
~~~

`completedFuture` creates an already completed stage. It is useful when a branch already has a value ready yet still needs to participate in a unified asynchronous API.

### 4.2. Creating a Stage from Asynchronous Work

~~~java
CompletableFuture<String> loaded =
    CompletableFuture.supplyAsync(() -> loadOrder("order-42"));
~~~

`supplyAsync` accepts a `Supplier` returning a value. `runAsync` is suitable when the work does not emit a value, resulting in `Void`.

You can pass a dedicated `Executor`:

~~~java
CompletableFuture<String> loaded =
    CompletableFuture.supplyAsync(
        () -> loadOrder("order-42"),
        ioExecutor
    );
~~~

Do not assume every call to `supplyAsync` creates a new thread. Without an `Executor`, `CompletableFuture` uses the default asynchronous facility, typically `ForkJoinPool.commonPool` in standard environments.

## 5. thenApply: Synchronous Result Transformation

`thenApply` receives the result of the previous stage and transforms it into a new value:

~~~java
CompletableFuture<Integer> amount =
    CompletableFuture.completedFuture(1200);

CompletableFuture<Integer> withTax =
    amount.thenApply(value -> value + value / 10);
~~~

If the source stage completes normally, the function is called and its return value becomes the result of the new stage. If the source stage completes exceptionally, the function is not called and the error is propagated per completion semantics.

Use `thenApply` when the next step returns a value directly rather than returning another `CompletionStage`.

Examples:
- Converting JSON into an object.
- Normalizing a string.
- Computing a sum from query results.
- Extracting a field from a response.

Do not use `thenApply` to wrap another asynchronous call and create a nested future when the goal is a flat pipeline.

## 6. thenCompose: Chaining Another Asynchronous Stage

If the next step's function itself returns a `CompletionStage`, `thenApply` creates a nested future:

~~~java
CompletableFuture<CompletableFuture<Customer>> nested =
    findOrder("O-42")
        .thenApply(order -> findCustomer(order.customerId()));
~~~

The result type is a `CompletableFuture` containing another `CompletableFuture`. `thenCompose` connects the inner stage into the graph and flattens the result:

~~~java
CompletableFuture<Customer> customer =
    findOrder("O-42")
        .thenCompose(order -> findCustomer(order.customerId()));
~~~

### 6.1. Selection Rules

| Question | Use |
| --- | --- |
| Function returns value `T` | `thenApply` |
| Function returns `CompletionStage<U>` | `thenCompose` |
| Need to wait for two independent stages and combine values | `thenCombine` |
| Need to run an action after both stages complete without needing values | `runAfterBoth` |

`thenCompose` corresponds to `flatMap` in asynchronous value abstractions: it chains work based on a previous result without adding an extra container layer.

### 6.2. Avoid Blocking with join Inside Callbacks

Avoid writing:

~~~java
CompletableFuture<Customer> customer =
    findOrder("O-42")
        .thenApply(order ->
            findCustomer(order.customerId()).join()
        );
~~~

This blocks the thread running the callback while waiting for another stage. If the executor has few workers and tasks needing completion are also waiting for workers in the same executor, starvation or deadlock can occur.

Use `thenCompose` to express dependencies without blocking threads.

## 7. thenCombine: Combining Two Independent Branches

`thenCombine` waits for two stages to complete normally, then receives both results to produce a new value.

~~~java
CompletableFuture<Order> order = loadOrderAsync("O-42");
CompletableFuture<ExchangeRate> rate = loadExchangeRateAsync("USD");

CompletableFuture<ConvertedOrder> converted =
    order.thenCombine(rate, (loadedOrder, exchangeRate) ->
        convert(loadedOrder, exchangeRate)
    );
~~~

The order and exchange rate branches do not depend on each other, so they can start in parallel. The `converted` stage runs only when both results are ready.

Related methods in this family:
- `thenAcceptBoth`: receives both results, returns no new value.
- `runAfterBoth`: waits for both to complete, then runs a `Runnable`.
- `thenCombineAsync`: executes the combining action via the async execution facility.
- `thenCombineAsync` with `Executor`: uses the specified executor.

If either stage completes exceptionally, the normal combining function is not invoked and the resulting stage completes exceptionally.

## 8. Combining Branches with Either Semantics

Methods such as `applyToEither` and `acceptEither` express cases where whichever of two stages completes normally first continues processing.

They are useful for:
- Backup sources.
- Two services providing the same type of data.
- Racing between two cache read strategies.
- Selecting the first response that satisfies a contract.

You must explicitly design what happens to the other branch. Completing the downstream stage does not guarantee the remaining upstream work stops. If the losing branch is resource-intensive, keep a cancellation handle and send a cancel signal via that task's API.

Do not use `either` as a substitute for quorum or majority logic. If two out of three responses are required, build a counter/aggregator with appropriate semantics.

## 9. Synchronous Callbacks vs. Async Callbacks

Methods with the `Async` suffix require the action to run via an asynchronous execution facility. Methods without the `Async` suffix may execute the action on the thread completing the source stage or another thread calling a completion method, depending on state and implementation.

Example:

~~~java
future.thenApply(this::transform);
future.thenApplyAsync(this::transform);
future.thenApplyAsync(this::transform, cpuExecutor);
~~~

- `thenApply`: the callback may run immediately on the thread completing the future or the thread registering the callback if the future is already complete.
- `thenApplyAsync`: the callback is scheduled via the default async facility.
- `thenApplyAsync` with `Executor`: the callback is dispatched to the specified executor.

Do not rely on method names to assume a callback always runs on a separate thread. What matters is choosing an execution policy aligned with the workload.

### 9.1. Choosing an Executor by Workload

| Workload Type | Suitable Executor/Policy |
| --- | --- |
| Small, non-blocking transformation | Synchronous callback may be suitable |
| CPU-bound computation | CPU executor with bounded worker count |
| Blocking I/O | Dedicated I/O executor with bounded concurrency and queue |
| Tenant-isolated work | Scoped executor or scheduler |
| Deadline-constrained work | Executor combined with timeouts and cancellation |

Do not use the common pool as the default place for all blocking tasks. A long database wait can occupy a worker needed by other callbacks.

### 9.2. Keep Synchronous Callbacks Short

If a callback without the `Async` suffix performs heavy work, the thread completing the source stage can be held for a long time. This delays other dependent stages or request-handling threads.

Move heavy work to an appropriate executor using `Async` methods, and reserve synchronous callbacks for short, pure, lightweight transformations.

## 10. Exception Handling in CompletionStage

Exceptions are part of the completion contract. A well-designed pipeline clearly defines which errors propagate, which convert into fallback values, and which are observed for logging.

### 10.1. exceptionally: Converting Errors to Fallback Values

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .exceptionally(error -> Profile.guest());
~~~

`exceptionally` is invoked when the source stage completes exceptionally and can turn the error into a normal value. Downstream then receives `Profile.guest()` as a successful result.

Do not apply a generic fallback to all errors if failures such as authentication, validation, or data corruption must propagate to the caller.

### 10.2. handle: Handling Both Success and Failure

~~~java
CompletableFuture<ApiResult> result =
    loadProfileAsync(userId)
        .handle((value, error) -> {
            if (error != null) {
                return ApiResult.failed(unwrap(error));
            }
            return ApiResult.success(value);
        });
~~~

`handle` is always invoked when the source stage completes, regardless of success or failure. It receives both the value and the error, then produces a new result.

Use `handle` when unifying both branches into a common result type.

### 10.3. whenComplete: Observing Completion

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .whenComplete((value, error) -> {
            if (error != null) {
                logFailure(error);
            } else {
                recordSuccess(value);
            }
        });
~~~

`whenComplete` suits logging, metrics, or auditing completion outcomes. It is not designed to turn errors into fallbacks; the dependent stage generally preserves the source stage's outcome. If the callback itself throws an exception, the dependent stage may also become exceptional per API rules.

Do not use `whenComplete` to perform recovery that callers depend on. Use `exceptionally` or `handle` for that purpose.

### 10.4. exceptionallyCompose: Recovering with Another Stage

When the fallback itself is asynchronous work:

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .exceptionallyCompose(error ->
            loadProfileFromBackupAsync(userId)
        );
~~~

`exceptionallyCompose`, available since Java 12, allows chaining another recovery stage without creating nested futures.

### 10.5. Unwrapping CompletionException and ExecutionException

Stage errors may be wrapped in `CompletionException` when using `join` or in `ExecutionException` when using `get`. When classifying root causes, you can traverse the cause chain:

~~~java
static Throwable unwrap(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Do not blindly strip every wrapper if the wrapper carries boundary or policy significance. Preserve the original exception in logs and retain the failing stage's context.

## 11. get, join, and Waiting for Results

Both `get` and `join` wait for the stage to complete, making them blocking points if the result is not yet ready.

| Method | Behavior |
| --- | --- |
| `get()` | Throws `InterruptedException` and `ExecutionException` |
| `get(timeout, unit)` | Bounded wait time; throws `TimeoutException` |
| `join()` | Throws `CompletionException` on exceptional completion |
| `getNow(valueIfAbsent)` | Returns result if completed normally; otherwise returns fallback value |

In an asynchronous pipeline, prefer chaining stages rather than calling `get` or `join` mid-graph. Block only at boundaries that genuinely need a synchronous result, such as a small example's `main` method or an adapter for a synchronous API.

### 11.1. Do Not Use join to Hide Dependencies

If B needs A's result, write `A.thenCompose(...)` or `A.thenApply(...)`. Calling `B.join()` from another callback hides dependencies inside blocking code and prevents the runtime from scheduling efficiently.

## 12. allOf and anyOf

### 12.1. allOf: Waiting for All Stages

`allOf` creates a `CompletableFuture<Void>` that completes when all input futures complete. If one or more futures complete exceptionally, the aggregate stage also completes exceptionally once all component futures have finished.

`allOf` does not automatically produce a typed list of results. Once the barrier completes normally, read each future's result:

~~~java
CompletableFuture<User> user = loadUserAsync("U-1");
CompletableFuture<List<Order>> orders = loadOrdersAsync("U-1");
CompletableFuture<Preferences> preferences = loadPreferencesAsync("U-1");

CompletableFuture<UserDashboard> dashboard =
    CompletableFuture.allOf(user, orders, preferences)
        .thenApply(ignored ->
            new UserDashboard(
                user.join(),
                orders.join(),
                preferences.join()
            )
        );
~~~

The `join` calls inside `thenApply` do not block here because `allOf` has already confirmed all stages completed normally. If `allOf` completes exceptionally, `thenApply` does not run.

### 12.2. anyOf: Getting the First Completed Stage

`anyOf` completes when any one of the input stages completes, producing a result of type `Object`. The first stage may complete normally or exceptionally.

~~~java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(
        readFromRegionA(),
        readFromRegionB()
    );
~~~

If a specific type is required, cast or inspect the type in the next stage. If you want the first successful response while ignoring errors from other replicas, build an explicit policy; `anyOf` alone does not ignore exceptional completions to wait for another successful result.

### 12.3. allOf Is Not a Transaction

`allOf` only coordinates future completion. It does not:
- Roll back side effects if one branch fails.
- Cancel remaining branches immediately when one branch fails.
- Guarantee branch results belong to the same data snapshot.
- Commit across multiple databases as a distributed transaction.

If branches write data, handle transactions, idempotency, or sagas/compensation at the business layer.

## 13. Cancellation and Its Limits

`CompletableFuture` supports `cancel`, but cancellation does not mean the underlying computation definitely stops.

With `CompletableFuture`, `cancel(boolean mayInterruptIfRunning)` completes the future in the cancelled state. The `mayInterruptIfRunning` parameter is not used to control running computations in this implementation; therefore, `cancel(true)` does not guarantee interrupting a supplier running on an executor.

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> callRemoteService());

future.cancel(true);
~~~

The future may report cancelled while `callRemoteService` continues running.

### 13.1. Cancellation Does Not Automatically Propagate Across the Graph

Cancelling a dependent stage does not necessarily cancel its source stage, siblings, or external I/O tasks. Cancellation propagation must be explicitly designed.

A coordinator can hold:
- The `Future` handle of the executing task.
- A cancellation token.
- Handles to HTTP requests or database operations.
- A list of child stages within the same scope.

When receiving a cancellation, the coordinator signals the appropriate children and waits for cleanup within a deadline.

### 13.2. Cooperative Task Stopping

If a task runs on an `ExecutorService` and needs interruption, retain the `Future` returned by `submit` or a `FutureTask`, rather than only holding a `CompletableFuture` wrapping the result. The task must also check for interruption or a cancellation token at safe points.

Do not assume cancelling an aggregate stage automatically stops every launched request.

## 14. Timeouts and Fallbacks

Java 9 added timeout methods to `CompletableFuture`:

- `orTimeout`: if not completed before the deadline, completes the future exceptionally with `TimeoutException`.
- `completeOnTimeout`: if not completed before the deadline, completes the future normally with a fallback value.
- `delayedExecutor`: creates an `Executor` that delays task execution.

Example:

~~~java
CompletableFuture<Response> response =
    callServiceAsync()
        .orTimeout(2, TimeUnit.SECONDS)
        .exceptionally(error -> Response.unavailable());
~~~

A timeout bounds how long the future is awaited. It does not guarantee the underlying network call was cancelled. If an actual request must be stopped, invoke the cancellation API of the HTTP client or task owner.

### 14.1. Timeouts and Fallbacks Have Different Meanings

Use `orTimeout` when exceeding the deadline is treated as a stage error. Use `completeOnTimeout` when a default value is a valid outcome under the contract. Do not turn timeouts into fake successes if downstream needs to know real data was absent.

### 14.2. End-to-End Deadlines Across the Graph

If each stage sets its own 5-second timeout, a 6-stage sequential graph could take nearly 30 seconds. For end-to-end requests, propagate an absolute deadline or remaining time budget across stages so total duration stays controlled.

## 15. CompletionStage API and CompletableFuture Ownership

When building a library, you should not always return a `CompletableFuture` to callers. Callers could call `complete`, `completeExceptionally`, or `cancel` on that object, interfering with how the implementation manages results.

`CompletionStage` lets you expose a composition contract without exposing full `CompletableFuture` control.

### 15.1. Returning CompletionStage

~~~java
public CompletionStage<User> findUser(String id) {
    return internalLookup(id).thenApply(this::toUser);
}
~~~

Callers can chain `thenApply`, `thenCompose`, or `thenCombine` without knowing internal implementation details.

### 15.2. minimalCompletionStage

`CompletableFuture.minimalCompletionStage()` returns a minimal stage view exposing only `CompletionStage` operations. It is useful when you want to retain completion ownership inside the implementation.

### 15.3. copy

`CompletableFuture.copy()` creates a future that depends on the result of the original future. Callers can complete or cancel the copy without directly altering the state of the original future.

`copy` is not a deep copy of the value. If the value is a mutable object, both sides still reference the same object.

### 15.4. toCompletableFuture

`CompletionStage.toCompletableFuture()` provides a corresponding `CompletableFuture` to integrate with APIs expecting that type. For a stage returned by another library, do not assume the returned object is the original internal future or shares the same control privileges; adhere to the implementation's contract.

## 16. Explicit Completion Methods

A `CompletableFuture` can be completed from a callback or a coordinating component:

- `complete(value)`: completes normally if not yet complete.
- `completeExceptionally(error)`: completes exceptionally.
- `completeAsync(supplier)`: requests computing the value using the async facility.
- `orTimeout` and `completeOnTimeout`: set the outcome when the deadline expires.

The `obtrudeValue` and `obtrudeException` methods can overwrite a future's observable outcome even after completion. These are special state-intervention tools; arbitrary use can cause callers observing earlier and later to see different outcomes. Avoid using them in regular business flows.

## 17. Java 17: Building a Typed Asynchronous Pipeline

The following example models an order-quote creation workflow:
- Load the order.
- Load customer details, then load the pricing policy for the customer's tier.
- Calculate the quote once order, customer, and pricing policy are available.
- Persist the quote.
- Normalize the outcome into `QuoteResult` at the API boundary.
- Use a dedicated executor for I/O and shut it down at the application boundary.

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class QuotePipeline {
    record Order(String id, String customerId, BigDecimal subtotal) {}
    record Customer(String id, String tier) {}
    record PricePolicy(BigDecimal discountRate, BigDecimal taxRate) {}
    record Quote(String orderId, String customerId, BigDecimal total) {}
    record QuoteResult(Quote quote, String error) {
        static QuoteResult success(Quote quote) {
            return new QuoteResult(quote, null);
        }

        static QuoteResult failure(Throwable error) {
            return new QuoteResult(null, error.getMessage());
        }
    }

    private final ExecutorService ioExecutor =
        Executors.newFixedThreadPool(8);

    CompletionStage<Order> loadOrder(String orderId) {
        return CompletableFuture.supplyAsync(
            () -> repositoryLoadOrder(orderId),
            ioExecutor
        );
    }

    CompletionStage<Customer> loadCustomer(String customerId) {
        return CompletableFuture.supplyAsync(
            () -> repositoryLoadCustomer(customerId),
            ioExecutor
        );
    }

    CompletionStage<PricePolicy> loadPolicy(Customer customer) {
        return CompletableFuture.supplyAsync(
            () -> repositoryLoadPolicy(customer.tier()),
            ioExecutor
        );
    }

    CompletionStage<Quote> calculate(
            Order order,
            Customer customer,
            PricePolicy policy) {
        BigDecimal discounted =
            order.subtotal().multiply(
                BigDecimal.ONE.subtract(policy.discountRate())
            );

        BigDecimal total =
            discounted.multiply(
                BigDecimal.ONE.add(policy.taxRate())
            );

        return CompletableFuture.completedFuture(
            new Quote(order.id(), customer.id(), total)
        );
    }

    CompletionStage<Quote> saveQuote(Quote quote) {
        return CompletableFuture.supplyAsync(() -> {
            repositorySaveQuote(quote);
            return quote;
        }, ioExecutor);
    }

    CompletionStage<Quote> createQuote(String orderId) {
        return loadOrder(orderId)
            .thenCompose(order ->
                loadCustomer(order.customerId())
                    .thenCompose(customer ->
                        loadPolicy(customer)
                            .thenCompose(policy ->
                                calculate(order, customer, policy)
                            )
                    )
            )
            .thenCompose(this::saveQuote);
    }

    CompletionStage<QuoteResult> createQuoteResult(String orderId) {
        return createQuote(orderId)
            .handle((quote, error) -> {
                if (error != null) {
                    return QuoteResult.failure(unwrap(error));
                }
                return QuoteResult.success(quote);
            });
    }

    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof java.util.concurrent.ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    void close() throws InterruptedException {
        ioExecutor.shutdown();
        try {
            if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                ioExecutor.shutdownNow();
                if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("I/O workers did not stop");
                }
            }
        } catch (InterruptedException interrupted) {
            ioExecutor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    // Repository methods are placeholders for the application's adapters.
    private Order repositoryLoadOrder(String id) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }

    private Customer repositoryLoadCustomer(String id) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }

    private PricePolicy repositoryLoadPolicy(String tier) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }

    private void repositorySaveQuote(Quote quote) {
        throw new UnsupportedOperationException("Provide repository adapter");
    }
}
~~~

The example focuses on data types and dependency relationships. The repository methods are adapters to be implemented in a real application. In production, the executor should have queue/concurrency limits, metrics, per-I/O-call timeouts, and client cancellation handles.

### 17.1. Where Is It Parallel, Where Is It Sequential?

In the pipeline above, customer and price policy depend on each other: the policy requires the customer's tier. If a pricing table were independent of the customer, both branches could be launched simultaneously and joined via `thenCombine`.

Choosing between `thenCompose` and `thenCombine` reflects true data dependencies. Do not force steps to run in parallel if a step's input is not yet available.

## 18. Testing and Observing Stage Graphs

An asynchronous pipeline needs testing for both its values and how it completes.

| Scenario | What to Verify |
| --- | --- |
| Source stage completes normally | Dependent action receives the expected value |
| Source stage fails | `thenApply` does not run and error propagates |
| `exceptionally` | Error converts to fallback per policy |
| `handle` | Both success and failure cases are handled |
| `thenCompose` | No nested futures are created |
| `thenCombine` | Waits for both branches to complete normally |
| `allOf` | Continuation runs only after all stages complete |
| `anyOf` | Receives outcome of first completed stage |
| `cancel` | Verify whether the actual task stops or only future state changes |
| `timeout` | Distinguish stage timeout from I/O cancellation |
| Executor rejects task | Error propagates to stage/caller |
| Shutdown | No orphaned workers or leaked resources remain |

### 18.1. Avoid Sleep-Based Tests

Use manually completed `CompletableFuture` instances, `CountDownLatch`, or controlled test executors to govern event ordering. This lets you test races and dependencies without relying on machine timing.

Example:
- Create two incomplete futures.
- Attach `thenCombine`.
- Complete future A and verify the combined result is not ready yet.
- Complete future B and verify the combined result.
- Complete one future exceptionally and verify error policy.

### 18.2. Recommended Metrics

- Number of running stages and completed stages.
- Completion latency per operation.
- Exceptional completion count by error category.
- Timeout and cancellation request counts.
- Executor queue depth and active worker count.
- Tasks rejected due to overload.
- Wait time between dependencies.
- Number of blocked stages or overly slow callbacks.

Do not log full sensitive payloads. Attach correlation IDs, operation names, and stage names to trace the graph end to end.

## 19. Common Design Mistakes

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Deeply nested futures | Using `thenApply` for functions returning `CompletionStage` | Use `thenCompose` |
| Blocked workers | Calling `join`/`get` mid-pipeline | Chain stages using combinators |
| Callback runs on unexpected thread | Using non-`Async` method and assuming a separate thread | Choose `Async` with an explicit `Executor` |
| Common pool congested | Running blocking I/O on the common pool | Isolate a bounded I/O executor |
| Errors masked as success | `exceptionally` returns fallback for all exceptions | Classify errors before applying fallback |
| Unobserved errors | Calling `whenComplete` only to log without propagating business state | Use `handle`/`exceptionally` when recovery is needed |
| `allOf` mistaken for a transaction | Confusing barrier completion with atomic commit | Use transactions or compensation |
| `anyOf` fails early | First stage completed exceptionally | Build a first-success policy if required |
| Cancelled yet request keeps running | `CompletableFuture.cancel` does not stop supplier or I/O | Invoke the task owner's cancellation API |
| Timed out yet resources stay busy | Timeout only changes stage outcome | Cancel the real request and clean up |
| Deadlock/starvation | Callback blocks workers needed by dependent stages | Avoid blocking and separate executors |
| Caller interferes with internal future | Returning a `CompletableFuture` with `complete` privileges to caller | Expose `CompletionStage`/`minimalCompletionStage`/`copy` |

## 20. Practice Exercise

An order service needs to:
- Read an `Order` from the database.
- Load the `Customer` profile.
- Load `Inventory` availability.
- Compute the final price once customer and inventory are available.
- Persist the reservation.
- Return the result to the API within 3 seconds at most.

Requirements:

1. Draw a stage graph showing the dependencies.
2. Choose which steps use `thenApply` and which use `thenCompose`.
3. If Customer and Inventory are independent once Order is loaded, how do you use `thenCombine` to merge the results?
4. If reservation calls another asynchronous API, why should `thenCompose` be used?
5. Design separate executors for database/network I/O and CPU calculation.
6. Handle out-of-stock inventory errors; distinguish business errors from infrastructure errors.
7. Use `allOf` or `thenCombine` to await the required branches; explain the difference.
8. If the Customer service times out, determine which fallback is valid and which corrupts business logic.
9. If the API client cancels the request, design cancellation propagation to child requests.
10. If the 3-second deadline expires, explain why `orTimeout` may not stop the I/O call.
11. Design a test confirming `thenCombine` runs only after both branches complete.
12. Propose metrics to detect congestion in the common pool or dedicated executors.

### Reference Hints

- Loading the Order is the initial stage. Once Order is available, Customer and Inventory can launch in parallel.
- `thenCombine` fits combining two independent results; `thenCompose` fits when a function produces a new stage.
- Reservation is asynchronous I/O, so chain it with `thenCompose` and give the executor/client its own cancellation mechanism.
- Insufficient inventory is a business outcome that can be represented explicitly; database/network timeouts are infrastructure errors.
- `allOf` is a barrier for multiple stages returning `Void`; `thenCombine` directly combines two typed results.
- Timeouts must be paired with the HTTP/database client's cancellation API if requests are to be stopped.
- API cancellation needs a correlation/cancellation scope to signal child requests and await cleanup.
- Test using manually completed futures rather than `sleep`.
- Monitor queue depth, active workers, latency, timeouts, rejections, and exceptional completions.

## 21. Key Takeaways

- `Future` represents a future result; `CompletionStage` describes dependencies; `CompletableFuture` implements both alongside completion control.
- A stage can complete normally, exceptionally, or be cancelled.
- `thenApply` transforms a value; `thenCompose` chains an async stage; `thenCombine` joins two independent branches.
- Non-`Async` methods may run callbacks on the thread completing the stage; `Async` methods use the default executor or an explicit one.
- Keep callbacks short; separate CPU work and blocking I/O onto appropriate executors.
- `exceptionally` converts errors into fallbacks; `handle` handles both success and failure; `whenComplete` observes outcomes; `exceptionallyCompose` chains recovery stages.
- `allOf` is a completion barrier, not a transaction; `anyOf` takes the outcome of the first completed stage.
- `get`/`join` are blocking points; prefer composition inside pipelines.
- `cancel` on `CompletableFuture` does not guarantee underlying computation or I/O stops.
- `orTimeout`/`completeOnTimeout` change future outcomes; a cancellation API is required to stop real requests.
- `CompletionStage`/`minimalCompletionStage` helps expose APIs with appropriate control boundaries.
- Deadlines, executors, cancellation scopes, cleanup, and metrics are integral parts of asynchronous design.

When designing a `CompletableFuture` pipeline, clarify **which stage produces the data, which stage depends on another, which executor runs the callback, where errors are handled, and who owns the right to cancel work**. Once those contracts are explicit, asynchronous graphs become easier to test, extend, and operate.
