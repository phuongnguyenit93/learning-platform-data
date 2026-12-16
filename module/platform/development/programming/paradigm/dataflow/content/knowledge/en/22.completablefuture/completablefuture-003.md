# Transforming Results with thenApply

## 1. What Problem Does thenApply Solve?

In an asynchronous program, a task may return a result after some delay. Once the result is ready, the program often needs to transform it: validate data, normalize fields, compute derived values, build a DTO, or format content before passing it to the next step.

`CompletableFuture` provides the **thenApply** method to describe a transformation step that depends on the result of a previous stage. Instead of blocking for the result and calling a function sequentially, you register a continuation. When the previous stage completes normally, the continuation receives that value, produces a new value, and completes the next future.

Short example:

```java
CompletableFuture<String> nameFuture =
    CompletableFuture.supplyAsync(() -> "  dataflow  ");

CompletableFuture<Integer> lengthFuture =
    nameFuture
        .thenApply(String::trim)
        .thenApply(String::length);

System.out.println(lengthFuture.join());
```

The pipeline reads as a dependency chain:

1. The first task produces a string.
2. The first `thenApply` trims leading and trailing whitespace.
3. The second `thenApply` computes the length.
4. `join` obtains the final result where the program needs to wait.

Each `thenApply` transforms data from an input type to an output type. It does not require calling `get` or `join` between steps.

This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module. We will explore the signature and semantics of `thenApply`, how to connect stages into a dependency graph, how to choose between `thenApply` and `thenApplyAsync`, error handling, combining results, and avoiding common pitfalls in asynchronous pipelines.

After this lesson, you will be able to:

1. Explain how `thenApply` receives the previous stage's result and produces a new stage.
2. Read the generic type mapping `T` to `U` in the signature of `thenApply`.
3. Chain multiple transformations without blocking between stages.
4. Distinguish `thenApply`, `thenApplyAsync`, and `thenCompose`.
5. Understand which thread may execute a `thenApply` continuation.
6. Combine independent branches using `thenCombine`.
7. Handle exceptions along a `CompletionStage` chain.
8. Design transformations that are short, deterministic, and concurrency-safe.
9. Recognize the limitations of `CompletableFuture` regarding backpressure, retries, and durable recovery.

## 2. CompletableFuture Is a Result That Completes in the Future

`CompletableFuture<T>` represents a result of type `T` that may not be ready yet. It can complete normally with a value, complete exceptionally with an exception, or be cancelled.

Common ways to create a future:

| Creation Method | Meaning |
|---|---|
| `completedFuture(value)` | Creates an already completed future with a value |
| `supplyAsync(supplier)` | Runs a value-returning task asynchronously |
| `runAsync(runnable)` | Runs a task that returns no value |
| `new CompletableFuture()` | Creates a future for another component to complete manually |
| `failedFuture(error)` | Creates an already exceptionally completed future |

Example:

```java
CompletableFuture<Integer> ready =
    CompletableFuture.completedFuture(42);

CompletableFuture<String> pending =
    CompletableFuture.supplyAsync(() -> loadName());
```

The first future already has its result. The second future depends on when the supplier finishes. Both can be chained with `thenApply`.

### 2.1. CompletableFuture and CompletionStage

`CompletableFuture` implements `CompletionStage`. `CompletionStage` defines operations for chaining, combining, and handling stage completion. Many `CompletableFuture` methods return a new `CompletableFuture` representing the dependent stage.

Key point: a future is an abstraction for a single-completion result. It is neither a `Collection` holding multiple results nor an unbounded stream of events.

## 3. Signature of thenApply

The general signature of the method is:

```java
<U> CompletableFuture<U> thenApply(
    Function<? super T, ? extends U> fn
)
```

Where:

- `T` is the result type of the current future.
- `U` is the result type produced by the function.
- `fn` is a function taking a value of type `T` and returning a value of type `U`.
- The method returns `CompletableFuture<U>`, representing the new transformation step.

Example:

```java
CompletableFuture<Integer> quantity =
    CompletableFuture.completedFuture(5);

CompletableFuture<BigDecimal> subtotal =
    quantity.thenApply(count ->
        new BigDecimal("12.50").multiply(BigDecimal.valueOf(count))
    );
```

The data type changes from `Integer` to `BigDecimal`. The resulting future completes normally only after the `quantity` future completes and the transformation function returns successfully.

### 3.1. thenApply Is a Single-Value Transformation

Conceptually:

\[
T \xrightarrow{f(T)} U
\]

With futures:

\[
CompletableFuture<T>
\xrightarrow{thenApply(f)}
CompletableFuture<U>
\]

This represents a `map` operation over an asynchronous result. The function `f` receives only the value `T`; it does not receive the `CompletableFuture<T>` itself.

### 3.2. Null Values

If the function returns `null`, the new future can still complete normally with a `null` result. However, `null` makes downstream stages harder to reason about. Prefer an explicit result type, `Optional`, or a domain type representing missing data.

## 4. thenApply Does Not Block to Retrieve the Result

`thenApply` registers a transformation dependent on the prior stage. This call is not equivalent to `get` or `join`.

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(1001);

CompletableFuture<String> summaryFuture =
    orderFuture.thenApply(order ->
        order.id() + " / " + order.accountId()
    );

// Additional stages can continue to be configured here.
```

If `orderFuture` has not completed, `summaryFuture` waits for its dependency via completion mechanics rather than blocking the thread calling `thenApply` to wait for the order.

### 4.1. Avoid get or join Mid-Pipeline

An approach that sacrifices asynchronous benefits:

```java
Order order = fetchOrderAsync(1001).join();
String summary = format(order);
Receipt receipt = saveSummary(summary).join();
```

Expressing dependencies using stages:

```java
CompletableFuture<Receipt> receiptFuture =
    fetchOrderAsync(1001)
        .thenApply(YourService::format)
        .thenCompose(YourService::saveSummary);
```

In the second example, steps are connected by dependency. Wait only at the boundary where the caller genuinely needs the value, such as a UI layer or the `main` method of a demo program.

### 4.2. join Can Still Make Sense at Boundaries

`join` is useful when a synchronous layer needs a result or when a test/demo waits for a pipeline to finish. What to avoid is calling `join` inside every lambda to wait for another future; that turns asynchronous dependencies into blocking calls and easily exhausts workers.

## 5. Continuation Registration and When the Function Runs

When `thenApply` is called, the function is registered as a continuation of the current future. It does not necessarily execute right at that line. This is not lazy evaluation like Java `Stream`: if the source was created via `supplyAsync`, the supplier was already scheduled when `supplyAsync` was called; `thenApply` simply attaches a dependent step to the source's result.

- If the upstream future has not completed, the function is triggered when that future completes normally.
- If the upstream future has already completed, the function may execute immediately during continuation registration.
- For methods without the `Async` suffix, the function may run on the thread completing the previous future or another thread invoking the relevant completion method.
- Therefore, do not rely on thread names or assume `thenApply` always runs on a separate executor.

Observation example:

```java
CompletableFuture<Integer> source =
    CompletableFuture.supplyAsync(() -> {
        System.out.println("source: " + Thread.currentThread().getName());
        return 10;
    });

CompletableFuture<Integer> mapped = source.thenApply(value -> {
    System.out.println("thenApply: " + Thread.currentThread().getName());
    return value * 2;
});

System.out.println(mapped.join());
```

Thread names can vary across runs or environments. Use the example for observation, not as an application contract on thread-name output.

## 6. Chaining Multiple Transformations with thenApply

Synchronous transformations can be chained together. The result type of one stage becomes the input type of the next.

```java
CompletableFuture<String> displayName =
    fetchUserAsync(42)
        .thenApply(User::fullName)
        .thenApply(String::trim)
        .thenApply(String::toUpperCase);
```

Data type flow:

```text
CompletableFuture<User>
    -> CompletableFuture<String>  // fullName
    -> CompletableFuture<String>  // trim
    -> CompletableFuture<String>  // uppercase
```

### 6.1. Each Stage Should Have One Clear Meaning

You can chain multiple `thenApply` calls, but each lambda should express a single named or easily understood transformation. If a lambda contains multiple business branches, accesses several services, or mutates multiple states, extract a dedicated function for easier testing and observability.

### 6.2. Reusing Transformation Functions

A pure `Function` can be reused:

```java
Function<Order, OrderSummary> toSummary = order ->
    new OrderSummary(order.id(), order.accountId(), order.total());

CompletableFuture<OrderSummary> first =
    firstOrderFuture.thenApply(toSummary);

CompletableFuture<OrderSummary> second =
    secondOrderFuture.thenApply(toSummary);
```

Transformation functions should avoid depending on shared mutable state. When the same function is invoked from multiple completion threads, shared mutable state can introduce race conditions.

## 7. thenApply, thenApplyAsync, and Executor Selection

Common forms:

```java
future.thenApply(value -> transform(value));

future.thenApplyAsync(value -> transform(value));

future.thenApplyAsync(value -> transform(value), executor);
```

| Method | Execution Behavior |
|---|---|
| `thenApply` | Continuation does not require switching to a separate async executor |
| `thenApplyAsync` | Schedules continuation via the default async facility |
| `thenApplyAsync(fn, executor)` | Schedules continuation on the specified executor |

`Async` methods without an explicit executor typically use `CompletableFuture`'s default asynchronous execution facility, usually `ForkJoinPool.commonPool()`. Runtime configuration can affect this detail.

### 7.1. When to Use thenApply?

Use `thenApply` for short, low-CPU, non-blocking transformations that can safely run on the thread completing the prior stage. Examples:
- Checking fields.
- Normalizing strings.
- Computing derived values.
- Mapping domain objects to DTOs.
- Creating small summaries.

### 7.2. When to Use thenApplyAsync?

Use `thenApplyAsync` when you want the continuation scheduled asynchronously or decoupled from the thread completing the previous stage. If the transformation is CPU-intensive, specify an appropriate executor.

```java
ExecutorService cpuExecutor = Executors.newFixedThreadPool(4);

try {
    CompletableFuture<Report> reportFuture =
        fetchOrdersAsync()
            .thenApplyAsync(
                OrderAnalytics::buildReport,
                cpuExecutor
            );

    Report report = reportFuture.join();
    System.out.println(report);
} finally {
    cpuExecutor.shutdown();
}
```

The example calls `join` at the boundary before shutting down the executor. In server applications, executors typically have lifecycles managed by dependency injection or an application container; do not create and shut down a pool per request.

### 7.3. Do Not Convert Every thenApply into thenApplyAsync

Each executor handoff introduces scheduling overhead and queueing. A chain of small transformations usually does not need to switch threads at every step. Create a boundary only when justified by CPU load, blocking, isolation, or scheduling needs.

## 8. How thenApply Differs from thenCompose

This is a critical distinction when building dependency graphs.

- `thenApply` takes `T` and returns `U`.
- `thenCompose` takes `T` and returns a `CompletionStage<U>`, then flattens the result into `CompletionStage<U>`.

### 8.1. Use thenApply When the Function Returns a Direct Value

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(1001);

CompletableFuture<String> idFuture =
    orderFuture.thenApply(order -> Long.toString(order.id()));
```

The result is a future containing a `String`.

### 8.2. Use thenCompose When the Function Returns Another Future

```java
CompletableFuture<OrderView> viewFuture =
    fetchOrderAsync(1001)
        .thenCompose(order ->
            fetchCustomerAsync(order.accountId())
                .thenApply(customer ->
                    new OrderView(order.id(), customer.name())
                )
        );
```

`fetchCustomerAsync` returns a future. `thenCompose` chains that future into the sequence instead of keeping it as a nested value.

### 8.3. What Happens If You Use thenApply Instead?

```java
CompletableFuture<CompletableFuture<Customer>> nested =
    fetchOrderAsync(1001)
        .thenApply(order ->
            fetchCustomerAsync(order.accountId())
        );
```

The result type is a nested future. Callers must deal with two levels of completion. If the goal is to await the inner async task and continue with `Customer`, `thenCompose` expresses the dependency properly.

### 8.4. Quick Selection Rule

| Transformation Function | Choose |
|---|---|
| `T -> U` | `thenApply` |
| `T -> CompletionStage<U>` | `thenCompose` |
| `T -> U` and want to switch executor | `thenApplyAsync` |
| `T -> CompletionStage<U>` and want to switch executor | `thenComposeAsync` |

## 9. Representing a Dependency Graph

A chain of `thenApply` calls represents sequentially dependent stages. Multiple futures can form independent branches that are later combined.

```mermaid
flowchart TD
    A["fetchOrder()"] --> B["thenApply: validate"]
    B --> C["thenApply: normalize"]
    C --> D["thenApply: calculate"]
    D --> E["thenApply: toReceipt"]
    E --> F["CompletableFuture<Receipt>"]
```

Each stage runs only after its dependency completes normally. This chain describes data ordering requirements; it does not force every stage onto a single thread.

### 9.1. Two Independent Branches

Suppose you need to load order data and promotion data independently:

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(id);
CompletableFuture<Promotion> promotionFuture = fetchPromotionAsync(id);

CompletableFuture<Checkout> checkoutFuture =
    orderFuture.thenCombine(
        promotionFuture,
        Checkout::new
    );
```

The two source futures can progress concurrently. `thenCombine` waits for both to complete normally before invoking the combining function.

### 9.2. thenApply After a Convergence Point

After combining, you can continue transforming the result:

```java
CompletableFuture<Receipt> receiptFuture =
    checkoutFuture
        .thenApply(Checkout::calculateTotal)
        .thenApply(Receipt::from);
```

Dependency graphs clarify which steps can run independently and which require the results of prior steps.

## 10. Designing Functions Passed to thenApply

Functions should focus on transforming input data into output results.

A good transformation function usually:
- Has clear inputs and outputs.
- Does not wait on network or database calls.
- Does not mutate shared mutable state.
- Produces deterministic results for the same input and configuration.
- Validates invariants and reports errors clearly.
- Does not depend on execution order across threads.

### 10.1. Pure Transformations

```java
CompletableFuture<BigDecimal> totalFuture =
    orderFuture.thenApply(order ->
        order.lines().stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add)
    );
```

The calculation depends solely on the received order and returns the total amount. No external state needs to be modified.

### 10.2. Separating Validation and Transformation

```java
static Order validate(Order order) {
    if (order.total().signum() < 0) {
        throw new IllegalArgumentException("Order total cannot be negative");
    }
    return order;
}

static OrderSummary summarize(Order order) {
    return new OrderSummary(order.id(), order.accountId(), order.total());
}

CompletableFuture<OrderSummary> summaryFuture =
    orderFuture
        .thenApply(MyService::validate)
        .thenApply(MyService::summarize);
```

Validation throws an exception if data is invalid. Subsequent stages will not run if validation fails.

### 10.3. Avoiding Blocking Inside thenApply

Do not call synchronous HTTP clients, perform slow file reads, or wait on long locks inside `thenApply`. The continuation may run on the thread completing the prior stage; blocking that thread can delay other tasks relying on the same executor.

Use asynchronous APIs with `thenCompose` to chain returned futures, or use `thenApplyAsync` with a dedicated executor when a synchronous computation is genuinely time-consuming.

## 11. Handling Exceptions in a thenApply Chain

If the previous future completes exceptionally, the `thenApply` function will not be invoked. The new future also completes exceptionally along that dependency.

If the `thenApply` function throws an exception, the new future completes exceptionally. When a caller invokes `join`, the exception is typically observed via `CompletionException`; the root cause can be retrieved from `getCause()`.

```java
CompletableFuture<Integer> result =
    CompletableFuture.completedFuture("not-a-number")
        .thenApply(Integer::parseInt)
        .thenApply(value -> value * 2);

try {
    System.out.println(result.join());
} catch (CompletionException error) {
    System.err.println("Pipeline failed: " + error.getCause());
}
```

### 11.1. exceptionally

`exceptionally` turns an error into a replacement value:

```java
CompletableFuture<String> safeName =
    fetchNameAsync()
        .thenApply(String::trim)
        .exceptionally(error -> "UNKNOWN");
```

After `exceptionally`, the future can complete normally with the fallback if the handler returns a value.

Do not use fallbacks to hide unrecoverable failures such as data corruption or invariant violations. Distinguish retryable errors, business errors, and system failures.

### 11.2. handle

`handle` receives both the result and the exception, then produces a new value:

```java
CompletableFuture<String> outcome =
    fetchNameAsync()
        .thenApply(String::trim)
        .handle((name, error) -> {
            if (error != null) {
                return "Unavailable";
            }
            return name;
        });
```

### 11.3. whenComplete

`whenComplete` observes the result or error for logging/metrics. It should not be used as the primary transformation. If the observation callback throws an exception, the dependent stage may complete exceptionally; keep the callback short and safe.

```java
CompletableFuture<Order> observed =
    fetchOrderAsync(1001)
        .whenComplete((order, error) -> {
            if (error != null) {
                logFailure(error);
            } else {
                recordSuccess(order.id());
            }
        });
```

### 11.4. Choosing the Right Handler

| Operation | Role |
|---|---|
| `thenApply` | Transform on success |
| `exceptionally` | Recover from error with a replacement value |
| `handle` | Transform both success and failure |
| `whenComplete` | Observe result/error, preserving original outcome if callback does not throw |

## 12. Combining thenApply with Timeouts and Cancellation

A future may fail to complete on time due to a slow service or hung dependency.

Java 9+ provides:
- `orTimeout`: completes the future exceptionally with `TimeoutException` on deadline expiration.
- `completeOnTimeout`: completes the future with a fallback value on deadline expiration.

```java
CompletableFuture<String> name =
    fetchNameAsync()
        .orTimeout(2, TimeUnit.SECONDS)
        .thenApply(String::trim);
```

If a timeout occurs, `thenApply` does not run because the prior stage did not complete normally.

### 12.1. Cancellation

You can call `cancel` on a `CompletableFuture`, but `CompletableFuture` cancellation does not guarantee stopping underlying I/O or external tasks. If an actual HTTP request or database query must be cancelled, integrate with the corresponding client's/executor's cancellation API.

### 12.2. Timeout at the Right Boundary

Set timeouts per dependency or for the whole workflow depending on your goal. Timeouts that are too short trigger unnecessary retries; timeouts that are too long hold resources and increase tail latency.

## 13. thenApply in a Business Pipeline

Consider an order-processing workflow:

1. Load the order from the repository.
2. Validate the order.
3. Normalize amount and currency.
4. Calculate fees.
5. Build a summary.
6. Pass the summary to a persistence or notification step.

Steps 2 through 5 are synchronous transformations over already-loaded data, so they can be expressed with `thenApply`. If loading the customer or writing to the database returns a future, use `thenCompose` or combine branches accordingly.

```mermaid
flowchart TD
    A["fetchOrderAsync"] --> B["thenApply: validate"]
    B --> C["thenApply: normalize"]
    C --> D["thenApply: calculateFee"]
    D --> E["thenApply: buildSummary"]
    E --> F["thenCompose: saveAsync"]
    F --> G["CompletableFuture<Receipt>"]
```

The diagram separates local transformations from asynchronous operations that return another future.

## 14. Java 17 Example: Order Pipeline with thenApply

The complete example below simulates loading an order asynchronously, then validating and transforming the result into a receipt.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class ThenApplyOrderDemo {
    record Order(
        long id,
        String accountId,
        BigDecimal subtotal,
        String currency
    ) {}

    record Receipt(
        long orderId,
        String accountId,
        BigDecimal total,
        String currency,
        String status
    ) {}

    static CompletableFuture<Order> fetchOrderAsync(long id) {
        return CompletableFuture.supplyAsync(() ->
            new Order(
                id,
                "ACC-42",
                new BigDecimal("125.50"),
                "USD"
            )
        );
    }

    static Order validate(Order order) {
        if (order.subtotal().signum() < 0) {
            throw new IllegalArgumentException("Subtotal cannot be negative");
        }
        if (order.accountId() == null || order.accountId().isBlank()) {
            throw new IllegalArgumentException("Account is required");
        }
        return order;
    }

    static Order normalize(Order order) {
        BigDecimal normalized = order.subtotal()
            .setScale(2, RoundingMode.HALF_UP);

        return new Order(
            order.id(),
            order.accountId().trim(),
            normalized,
            order.currency().toUpperCase(Locale.ROOT)
        );
    }

    static Receipt createReceipt(Order order) {
        BigDecimal fee = order.subtotal()
            .multiply(new BigDecimal("0.02"))
            .setScale(2, RoundingMode.HALF_UP);

        BigDecimal total = order.subtotal().add(fee);

        return new Receipt(
            order.id(),
            order.accountId(),
            total,
            order.currency(),
            "READY"
        );
    }

    public static void main(String[] args) {
        CompletableFuture<Receipt> receiptFuture =
            fetchOrderAsync(1001)
                .thenApply(ThenApplyOrderDemo::validate)
                .thenApply(ThenApplyOrderDemo::normalize)
                .thenApply(ThenApplyOrderDemo::createReceipt);

        try {
            Receipt receipt = receiptFuture.join();
            System.out.println(receipt);
        } catch (CompletionException error) {
            System.err.println("Could not create receipt: " + error.getCause());
        }
    }
}
```

Save as **ThenApplyOrderDemo.java**, compile with **javac ThenApplyOrderDemo.java**, and run **java ThenApplyOrderDemo** on JDK 17 or later.

### 14.1. Reading the Data Flow

- `fetchOrderAsync` creates a `CompletableFuture<Order>`.
- `validate` receives `Order` and returns the validated `Order`.
- `normalize` receives `Order` and returns an `Order` with normalized account/currency.
- `createReceipt` receives `Order` and returns `Receipt`.
- Each `thenApply` creates a `CompletableFuture` for the function's output type.
- `join` is called only in `main` to await the example's final result.

### 14.2. Why Do Functions Return New Objects?

`Order` is an immutable record. `normalize` creates a new `Order` rather than mutating a shared object. This reduces risk when the same result is read by multiple branches or when continuations execute on different threads.

## 15. Combining Two Data Sources and Transforming

A pipeline often needs data from multiple dependencies. If two tasks are independent, launch them separately and combine them using `thenCombine`.

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(1001);
CompletableFuture<Customer> customerFuture = fetchCustomerAsync("ACC-42");

CompletableFuture<OrderView> viewFuture =
    orderFuture.thenCombine(
        customerFuture,
        (order, customer) ->
            new OrderView(
                order.id(),
                customer.displayName(),
                order.subtotal()
            )
    )
    .thenApply(OrderView::withFormattedTotal);
```

`thenCombine` waits for both futures to complete normally and invokes the combining function. `thenApply` continues transforming `OrderView` after the convergence point.

If one dependency fails, the combined stage completes exceptionally. If the two sources are not independent and the second requires data from the first, use `thenCompose` instead of launching both in parallel.

## 16. Testing Functions and Testing Dependencies

Separating transformation functions from I/O operations makes testing straightforward.

### 16.1. Unit Testing Functions

Test `validate`, `normalize`, and `createReceipt` with concrete inputs. Because they are synchronous functions, you do not need `CompletableFuture` to verify pure logic.

### 16.2. Testing the Success Pipeline

Create completed futures with `completedFuture` or use a controlled test executor. Verify:
- Final result has the expected type and value.
- Downstream stage receives the upstream stage's output.
- No `join`/`get` calls exist between steps.
- No unintended side effects occur.

### 16.3. Testing the Failure Pipeline

Create failed futures with `failedFuture` or have a function throw an exception. Verify:
- Subsequent `thenApply` stages are not called after failure.
- Exceptions reach the intended handler.
- Fallbacks apply only to classified errors.
- Callers observe the expected final failure.

### 16.4. Testing Ordering and Concurrency

Do not test by assuming `thenApply` always runs on a specific thread. If logic requires a specific executor, pass the executor explicitly and test that contract.

## 17. Common Mistakes When Using thenApply

**Calling join in every stage.** This blocks threads and breaks the benefits of asynchronous dependency chaining.

**Using thenApply for functions returning a future.** The result becomes a nested `CompletableFuture`; use `thenCompose` if you want flattening.

**Assuming thenApply always runs on a separate thread.** Non-async continuations can run on the thread completing the prior stage or the registering thread if the source is already complete.

**Assuming thenApplyAsync always uses a dedicated thread pool.** The overload without an executor uses the default async facility; pass an executor when you need control.

**Putting blocking I/O inside thenApply.** This can hold the completion thread and slow down other work.

**Adding too many thenApplyAsync calls.** Every scheduling boundary adds overhead and can grow executor queues.

**Using shared mutable state in lambdas.** Multiple continuations can run concurrently and cause race conditions.

**Swallowing exceptions with generic fallbacks.** This can turn data or system errors into seemingly valid results.

**Confusing whenComplete with thenApply.** `whenComplete` primarily observes outcomes rather than transforming values.

**Confusing CompletableFuture with an event stream.** A future represents a single completion; it does not provide demand/backpressure for an unbounded sequence of elements.

**Failing to manage executors.** Manually created thread pools need proper lifecycle, queue bounds, and shutdown.

## 18. Process for Designing a thenApply Chain

### Step 1 — Identify Input Results

Determine what type the source stage returns and how it can complete normally or exceptionally.

### Step 2 — List Synchronous Transformations

Separate validation, normalization, calculation, and mapping into functions with clear inputs and outputs.

### Step 3 — Identify Asynchronous Dependencies

If a step must call a service returning a `CompletableFuture`, use `thenCompose` or combine branches with `thenCombine`.

### Step 4 — Choose Execution Policy

Use `thenApply` for short, non-blocking transformations. Use `thenApplyAsync` with an appropriate executor when isolating CPU work or scheduling boundaries.

### Step 5 — Design Error Handling

Specify which errors propagate, which retry at the service-call layer, which have fallbacks, and which must fail the whole workflow.

### Step 6 — Keep Transformations Safe

Prefer immutable objects and avoid shared mutable state and non-idempotent side effects.

### Step 7 — Observe the Pipeline

Record per-stage latency, executor queues, exception types, timeouts, and final outcomes. Do not rely on thread names to infer dependencies.

### Step 8 — Check Load Limits

If creating many futures from a large list, control concurrency via bounded executors or admission control. `thenApply` does not provide backpressure automatically.

### Step 9 — Test Failure Paths

Test source failures, transformation failures, timeouts, cancellations, and slow dependencies. Verify errors are not masked and resources are released.

## 19. thenApply and the Limits of Asynchronous Dataflow

`thenApply` helps build dependency graphs for individual results. It does not automatically provide all mechanisms of a dataflow engine or reactive runtime.

| Capability | CompletableFuture + thenApply |
|---|---|
| Transform a single result T to U | Yes |
| Chain dependent stages | Yes |
| Combine independent futures | Yes, via `thenCombine` and related operations |
| Run async continuations | Yes, via `Async` methods |
| Per-element backpressure | Not built in |
| Windowing and event-time | Not built in |
| Durable state checkpoints | Not built in |
| Replay from source offsets | Not built in |
| Distributed shuffle/partitioning | Not built in |
| Durable retry management | Must be built in another layer |

### 19.1. When Do You Need Reactive Streams?

When processing many continuous elements where subscribers signal demand to limit items sent, Reactive Streams or `Flow` is a better fit. `CompletableFuture` can represent the result of an async task, not a protocol for throttling a stream of events.

### 19.2. When Do You Need a Dataflow Engine?

When you need distributed graphs, partitioning, stateful windows, watermarks, checkpoints, replay, and recovery across workers/nodes, a dedicated runtime is required. `CompletableFuture` can be used inside an operator or service, but should not be treated as a replacement for an engine's coordinator and state management.

## 20. Production Checklist for thenApply

1. **Input/output:** Are the `T` and `U` types of each stage clear?
2. **Dependency:** Does this step need a direct value or another future?
3. **Composition:** Did you pick `thenApply` or `thenCompose` with the right semantics?
4. **Blocking:** Does the function wait on I/O, locks, or `join` another future?
5. **Executor:** Is `thenApplyAsync` with a dedicated executor needed?
6. **Threading:** Are there incorrect assumptions about which thread runs non-async continuations?
7. **Purity:** Does the transformation mutate shared mutable state?
8. **Immutability:** Are new result objects created and kept safe across stages?
9. **Exceptions:** Are source/function failures propagated and classified?
10. **Fallback:** Do `exceptionally`/`handle` mask errors inappropriately?
11. **Observation:** Is `whenComplete` short and free of extra failures?
12. **Timeout:** Do dependencies have appropriate timeouts?
13. **Cancellation:** Does underlying I/O support real cancellation?
14. **Concurrency:** Is the number of active futures bounded?
15. **Backpressure:** Is admission control or reactive demand needed?
16. **Lifecycle:** Are executors created, monitored, and shut down properly?
17. **Testing:** Have success, exception, timeout, cancellation, and concurrency been tested?

`thenApply` transforms a single asynchronous result from type `T` to type `U`. It helps chain validation, normalization, calculation, and mapping into stages with explicit dependencies without blocking between steps. `thenApply` suits short, non-blocking functions; `thenApplyAsync` allows scheduling continuations via an executor; `thenCompose` is used when a function returns another future. When designing pipelines, clarify dependencies, execution threads, exceptions, and concurrency limits. `CompletableFuture` builds task dependency graphs, while per-element backpressure, checkpointing, and distributed recovery require other mechanisms.
