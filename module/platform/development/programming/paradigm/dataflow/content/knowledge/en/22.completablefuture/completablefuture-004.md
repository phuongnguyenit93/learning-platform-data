# Chaining Asynchronous Tasks with thenCompose

## 1. Why Do We Need thenCompose?

In **Dataflow Programming**, a task often produces input data for the next task. With asynchronous execution, the first task may return a future result rather than an immediate value. The subsequent task can start only once that result is ready.

Consider an order-processing flow:

1. Find the customer by ID.
2. Use the customer info to load their order list.
3. Use the order list to load details for each order.
4. Compute total revenue and return the result.

If each operation returns a `CompletableFuture`, we need to chain the tasks by dependency without blocking threads to wait for results.

**thenCompose** chains an asynchronous task onto the previous one and flattens the nested future result. It helps express dependency chains as a clean pipeline.

```mermaid
flowchart LR
    A["findCustomer(id)"] -->|"Customer"| B["loadOrders(customer)"]
    B -->|"List<Order>"| C["loadDetails(orders)"]
    C -->|"Details"| D["calculateSummary(details)"]
```

Each step starts only after the previous step's data is available. Independent steps can run in parallel; dependent steps must be chained using `thenCompose`.

## 2. How Are thenApply and thenCompose Different?

Both methods create a subsequent stage when the current stage completes, but their result types differ:

| Method | Callback Function | Result Type |
| --- | --- | --- |
| `thenApply` | `T -> U` | `CompletableFuture<U>` |
| `thenCompose` | `T -> CompletionStage<U>` | `CompletableFuture<U>` |

`thenApply` fits when the callback computes a synchronous value. `thenCompose` fits when the callback starts or returns another asynchronous task.

### 2.1. thenApply with a Synchronous Result

```java
CompletableFuture<String> nameFuture = loadUserAsync(42)
        .thenApply(User::name);
```

`loadUserAsync` returns `CompletableFuture<User>`. When `User` is ready, `thenApply` invokes `User::name` and produces a `CompletableFuture<String>`.

### 2.2. thenApply Produces a Nested Future

Suppose `loadOrdersAsync` takes a `Customer` and returns `CompletableFuture<List<Order>>`:

```java
CompletableFuture<CompletableFuture<List<Order>>> nested =
        loadCustomerAsync(42)
                .thenApply(customer -> loadOrdersAsync(customer));
```

The result type is a future containing another future. The outer future completes once the callback returns the inner future; it does not automatically wait for the inner future's list of orders.

### 2.3. thenCompose Flattens the Future

```java
CompletableFuture<List<Order>> orders =
        loadCustomerAsync(42)
                .thenCompose(customer -> loadOrdersAsync(customer));
```

`thenCompose` connects the stage returned by the callback into the current pipeline. The result is a single `CompletableFuture<List<Order>>`, representing the entire chain of work.

```mermaid
flowchart TB
    A["CompletableFuture<Customer>"] --> B["thenApply"]
    B --> C["CompletableFuture<CompletableFuture<List<Order>>>" ]
    A --> D["thenCompose"]
    D --> E["CompletableFuture<List<Order>>"]
```

Remember:

- `thenApply`: transforms value `T` into `U`.
- `thenCompose`: transforms value `T` into another stage `U` and chains that stage into the sequence.

## 3. Signature and How It Works

Conceptually, `thenCompose` takes a function:

```java
Function<? super T, ? extends CompletionStage<U>>
```

And returns a `CompletableFuture<U>` when called on a `CompletableFuture`. The callback receives the result `T` of the previous stage and returns the next `CompletionStage<U>`.

Visualized:

```text
source: CompletableFuture<T>
function: T -> CompletionStage<U>

result = source.thenCompose(function)

result completes when:
  - source completed successfully,
  - function produced the next stage,
  - the next stage completed.
```

If `source` completes normally, the callback is invoked. If the callback returns a valid stage, the resulting stage tracks that stage's completion.

If `source` completes exceptionally, the callback is not invoked; the error propagates to the resulting stage. If the callback throws an exception or returns `null`, the resulting stage completes exceptionally.

## 4. Chaining Multiple Dependent Tasks

Example:

```java
CompletableFuture<Receipt> receiptFuture =
        findCustomerAsync(customerId)
                .thenCompose(customer ->
                        loadCartAsync(customer.id()))
                .thenCompose(cart ->
                        calculatePriceAsync(cart))
                .thenCompose(price ->
                        createReceiptAsync(price));
```

Dependency flow:

1. `findCustomerAsync` returns `Customer`.
2. `loadCartAsync` needs `customer.id()`.
3. `calculatePriceAsync` needs `Cart`.
4. `createReceiptAsync` needs `Price`.

Each callback returns a `CompletionStage`. `thenCompose` flattens the stages so the final result is simply `CompletableFuture<Receipt>`.

### 4.1. No Need to Call get() or join() Between Steps

A blocking-prone style:

```java
Receipt receipt = createReceiptAsync(
        calculatePriceAsync(
                loadCartAsync(
                        findCustomerAsync(customerId).join()
                ).join()
        ).join()
).join();
```

This code blocks a thread at every `join` and forfeits the benefits of an asynchronous pipeline. It can also cause starvation if run on an executor with few threads where tasks depend on that same executor to complete.

Use `thenCompose` to chain dependencies without blocking:

```java
CompletableFuture<Receipt> receiptFuture =
        findCustomerAsync(customerId)
                .thenCompose(customer -> loadCartAsync(customer.id()))
                .thenCompose(this::calculatePriceAsync)
                .thenCompose(this::createReceiptAsync);
```

Call `get()`/`join()` only at boundaries that truly require a synchronous result, such as a small application's `main` method or controlled tests.

## 5. Distinguishing Dependency Chains from Independent Tasks

`thenCompose` expresses that a later step depends on the result of an earlier step. If two tasks do not depend on one another, do not chain them sequentially merely to wait.

For example, loading a customer profile and product catalog independently:

```java
CompletableFuture<Customer> customerFuture =
        loadCustomerAsync(customerId);
CompletableFuture<Catalog> catalogFuture =
        loadCatalogAsync();

CompletableFuture<PageData> pageFuture =
        customerFuture.thenCombine(
                catalogFuture,
                PageData::new
        );
```

Both tasks start independently. `thenCombine` waits for both to succeed and combines the two results.

| Situation | Appropriate Method |
| --- | --- |
| Step B needs A's result and B is async | `thenCompose` |
| Step B computes a synchronous value from A's result | `thenApply` |
| A and B are independent and both results must be combined | `thenCombine` |
| Only need to run an action when A completes | `thenAccept` or `thenRun` |
| Wait for many futures to complete | `allOf` |

### 5.1. thenCompose Does Not Create Parallelism by Itself

A chain `A -> B -> C` remains sequential along its dependencies. `thenCompose` does not create extra threads or increase parallelism; it only attaches the next stage once the prior stage produces a result.

To run independent branches in parallel, initialize separate futures upfront and combine them with `thenCombine`/`allOf`.

## 6. Chaining a Conditional Task

A result can determine the next asynchronous task:

```java
CompletableFuture<AccountStatus> statusFuture =
        loadAccountAsync(accountId)
                .thenCompose(account -> {
                    if (account.isActive()) {
                        return verifyAccountAsync(account);
                    }
                    return CompletableFuture.completedFuture(
                            AccountStatus.INACTIVE
                    );
                });
```

Both branches return `CompletionStage<AccountStatus>`, so `thenCompose` can unify them into a single result.

### 6.1. completedFuture for an Already Available Result

When one branch already has a synchronous result, use `completedFuture` to maintain the same type:

```java
return CompletableFuture.completedFuture(AccountStatus.INACTIVE);
```

There is no need to create an executor or new task just to wrap an existing value.

### 6.2. failedFuture for an Intentional Error Branch

Java 9+ provides `failedFuture`:

```java
return CompletableFuture.failedFuture(
        new IllegalStateException("Account is blocked")
);
```

This branch returns a future already completed exceptionally. The error flows along the pipeline and can be handled at a later stage.

## 7. thenCompose and thenComposeAsync

`CompletableFuture` provides the variants:

- `thenCompose`
- `thenComposeAsync`
- `thenComposeAsync` with an explicit `Executor`

### 7.1. thenCompose

The callback has no separate async scheduling requirement. It may execute on the thread completing the previous stage or on the calling thread if the stage is already complete when the continuation is registered.

Therefore, do not assume the callback always runs on a fixed thread.

### 7.2. thenComposeAsync

The callback is submitted to run asynchronously, typically via `CompletableFuture`'s default asynchronous execution facility, commonly `ForkJoinPool.commonPool()`.

```java
CompletableFuture<Order> orderFuture =
        customerFuture.thenComposeAsync(
                customer -> loadOrderAsync(customer.id())
        );
```

### 7.3. thenComposeAsync with a Dedicated Executor

You can specify an executor:

```java
CompletableFuture<Report> reportFuture =
        sourceFuture.thenComposeAsync(
                this::buildReportAsync,
                ioExecutor
        );
```

This is helpful when separating I/O, CPU, or blocking workloads. For example:

| Executor | Suitable Work |
| --- | --- |
| CPU pool | Parsing, transforming, CPU-bound calculations. |
| I/O pool | Adapters calling async services/databases or bounded blocking wrappers. |
| Dedicated scheduler | Timers, deadlines, or periodic tasks. |
| Event loop | Short, non-blocking callbacks in reactive runtimes. |

Do not put long blocking tasks onto an event loop or the common pool casually.

### 7.4. thenComposeAsync Does Not Guarantee the Whole Child Task Runs on That Executor

The executor determines only where the callback is submitted. If the callback calls an async client that returns a client-managed future, the actual I/O and completion may occur on a different thread. Distinguish the thread running the callback from the thread completing the returned stage.

## 8. Error Propagation Through thenCompose

Errors can arise in several places:

1. The source future completes exceptionally.
2. The callback in `thenCompose` throws an exception.
3. The callback returns a stage that completes exceptionally.
4. A downstream task fails after several steps.

All of these cause the resulting stage to complete exceptionally unless an error-handling step recovers.

```mermaid
flowchart TB
    A["Source future"] --> D{"Completed normally?"}
    D -->|"No"| E["Propagate failure"]
    D -->|"Yes"| F["Invoke thenCompose callback"]
    F --> G{"Callback returned stage?"}
    G -->|"Throws / null"| E
    G -->|"Valid stage"| H["Wait for returned stage"]
    H --> I{"Stage success?"}
    I -->|"No"| E
    I -->|"Yes"| O["Complete composed future"]
```

### 8.1. If Source Fails, Callback Does Not Run

```java
CompletableFuture<Result> result =
        failedSource()
                .thenCompose(value -> nextAsync(value));
```

If `failedSource` failed, `nextAsync` is not called. `result` carries the exceptional completion from the source.

### 8.2. Callback Throws an Exception

```java
CompletableFuture<Result> result =
        source.thenCompose(value -> {
            if (value == null) {
                throw new IllegalArgumentException("value is null");
            }
            return nextAsync(value);
        });
```

The exception is caught by completion mechanics and completes `result` exceptionally. You do not need to wrap the callback in `try/catch` merely to propagate the error outward.

### 8.3. Returned Future Fails

```java
CompletableFuture<Result> result =
        source.thenCompose(value ->
                CompletableFuture.failedFuture(
                        new IllegalStateException("Downstream failed")
                )
        );
```

The child stage's error propagates through the composed stage.

## 9. Error Handling: exceptionally, handle, and whenComplete

These three methods serve distinct purposes:

| Method | Role | Outcome |
| --- | --- | --- |
| `exceptionally` | Recover with a replacement value on error. | Normal value if handler succeeds. |
| `handle` | Handle both successful value and error. | Produces a new value. |
| `whenComplete` | Observe result/error, usually for logging or metrics. | Preserves original result/error if observer does not throw. |

### 9.1. exceptionally

```java
CompletableFuture<Profile> profile =
        loadProfileAsync(userId)
                .exceptionally(error -> Profile.unavailable());
```

If `loadProfileAsync` fails, `exceptionally` returns the fallback `Profile`. Because the error has been recovered, subsequent stages can proceed as successful.

### 9.2. handle

```java
CompletableFuture<ApiResult> result =
        loadDataAsync()
                .handle((data, error) -> {
                    if (error != null) {
                        return ApiResult.failure(unwrap(error));
                    }
                    return ApiResult.success(data);
                });
```

`handle` is called with either the result or the error. It is useful when converting both outcomes into a single business result type.

### 9.3. whenComplete

```java
CompletableFuture<Data> observed =
        loadDataAsync()
                .whenComplete((data, error) -> {
                    if (error != null) {
                        logFailure(error);
                    } else {
                        recordSuccess(data);
                    }
                });
```

`whenComplete` suits observability. If the `whenComplete` callback itself throws an exception, the returned stage can complete exceptionally. Observers should be short, non-blocking, and avoid introducing unintended errors.

### 9.4. Placing Error Handling at the Right Boundary

If an error must halt the entire pipeline, do not recover prematurely with a fallback. If only an auxiliary branch can degrade gracefully, attach `exceptionally` right after that branch so main branches continue.

## 10. Combining thenCompose with thenCombine and allOf

Real-world dataflows often combine dependency chains with independent branches:

```mermaid
flowchart TB
    S["Load customer"] --> A["Load orders"]
    S --> B["Load preferences"]
    A --> C["Calculate order summary"]
    C --> D["thenCombine"]
    B --> D
    D --> O["Build customer dashboard"]
```

Example:

```java
CompletableFuture<Dashboard> dashboard =
        loadCustomerAsync(id)
                .thenCompose(customer -> {
                    CompletableFuture<OrderSummary> summary =
                            loadOrdersAsync(customer.id())
                                    .thenApply(this::summarize);
                    CompletableFuture<Preferences> preferences =
                            loadPreferencesAsync(customer.id());

                    return summary.thenCombine(
                            preferences,
                            (s, p) -> new Dashboard(customer, s, p)
                    );
                });
```

`Customer` is the shared dependency. Once `Customer` is available, the orders and preferences branches can run independently; `thenCombine` merges the results.

### 10.1. allOf Awaits Multiple Futures

`allOf` returns `CompletableFuture<Void>`. It does not collect values from individual futures:

```java
CompletableFuture<User> user = loadUserAsync(id);
CompletableFuture<List<Order>> orders = loadOrdersAsync(id);
CompletableFuture<Settings> settings = loadSettingsAsync(id);

CompletableFuture<Dashboard> dashboard =
        CompletableFuture.allOf(user, orders, settings)
                .thenApply(ignored -> new Dashboard(
                        user.join(),
                        orders.join(),
                        settings.join()
                ));
```

`join` here is called after `allOf` completes; the input futures are already complete, so there is no extra blocking wait. Even so, for two branches `thenCombine` is typically cleaner. For dynamic lists of futures, `allOf` helps await all items before collecting.

### 10.2. A Failing Future in allOf

If any component future fails, `allOf` completes exceptionally. The subsequent `thenApply` will not run. If you need to keep successful results from the remaining branches, transform each branch into a result type holding success/failure before calling `allOf`.

## 11. Chaining Tasks for Each Element in a List

Suppose you have a list of IDs and need to call an async service for each ID:

```java
List<CompletableFuture<Profile>> futures = ids.stream()
        .map(this::loadProfileAsync)
        .toList();

CompletableFuture<List<Profile>> profiles =
        CompletableFuture.allOf(
                futures.toArray(CompletableFuture[]::new)
        ).thenApply(ignored ->
                futures.stream()
                        .map(CompletableFuture::join)
                        .toList()
        );
```

Each profile loads independently. `allOf` waits for all to finish; then `join` collects the ready values.

### 11.1. Limiting Concurrency

The example above launches all requests simultaneously. If the list contains hundreds of thousands of elements, in-flight requests can overwhelm services, sockets, or memory.

`CompletableFuture` does not automatically provide backpressure for unbounded sources. Limit concurrency with a semaphore, bounded executor, batching, or use Reactive Streams when demand-based flow control is needed.

### 11.2. Do Not Create a Future for Every Element Unnecessarily

For large inputs, process in batches or bound active tasks. Balance throughput, latency, and downstream dependency limits.

## 12. Timeouts and Deadlines

A stage may fail to complete because a remote service is slow or hung. Java 9+ provides:

- `orTimeout`: completes the future exceptionally with `TimeoutException` if the deadline expires.
- `completeOnTimeout`: completes the future with a default value if the deadline expires.

```java
CompletableFuture<Profile> profile =
        loadProfileAsync(userId)
                .orTimeout(2, TimeUnit.SECONDS);

CompletableFuture<Profile> fallbackProfile =
        loadProfileAsync(userId)
                .completeOnTimeout(
                        Profile.unavailable(),
                        2,
                        TimeUnit.SECONDS
                );
```

Both methods mutate the state of the `CompletableFuture` on which they are called. If the same future is shared across multiple consumers, applying a timeout in one consumer can affect the others. Create a separate dependent/copy stage before applying a timeout for a single branch.

### 12.1. Deadlines Across the Pipeline

If each step sets a 2-second timeout, a 5-step chain could run nearly 10 seconds. For an overall deadline, pass the expiration timestamp or remaining budget through each step and compute the remaining timeout.

### 12.2. Timeouts Do Not Necessarily Stop Underlying I/O

Completing a `CompletableFuture` via timeout does not mean the socket request or database query was cancelled. You need the client's cancellation API, transport-level request timeouts, or a separate cancellation token.

## 13. Cancellation and Child Task Lifecycle

`CompletableFuture` supports `cancel`, but cancelling a stage does not automatically guarantee stopping all upstream/downstream work.

```java
CompletableFuture<Report> report =
        loadInputAsync()
                .thenCompose(this::generateReportAsync);

report.cancel(true);
```

This marks `report` as cancelled. It does not guarantee that I/O work inside `generateReportAsync` or the source has stopped. Child tasks must support cancellation via client APIs or custom mechanisms.

When designing adapters, determine:

- Who owns the source future and child futures?
- Cancelling which stage requires cancelling which requests?
- If a stage already committed side effects, can cancellation undo them?
- Which resources need closing?
- Should a cancellation token be propagated throughout the pipeline?

Cancellation is part of the execution contract, not just a boolean flag.

## 14. Retrying an Asynchronous Task

Retries can be expressed with a function returning a new future:

```java
CompletableFuture<Response> callWithRetry(int attempt) {
    return callRemoteAsync()
            .exceptionallyCompose(error -> {
                if (attempt >= 3 || !isTransient(error)) {
                    return CompletableFuture.failedFuture(error);
                }
                return delayAsync(backoff(attempt))
                        .thenCompose(ignored ->
                                callWithRetry(attempt + 1));
            });
}
```

`exceptionallyCompose` has been available since Java 12, enabling recovery with another `CompletionStage`. On Java 9 or 11, an equivalent can be implemented with `handle`/`thenCompose` or a helper method.

### 14.1. Retry Only Appropriate Errors

Do not blindly retry validation, authorization, or malformed-payload errors. Retry only transient failures such as timeouts, connection resets, or rate limits according to policy.

### 14.2. Backoff and Jitter

Wait intervals can grow with exponential backoff plus jitter to avoid many clients retrying in lockstep. Cap retry count and total duration, and honor `Retry-After` if provided by the remote API.

### 14.3. Idempotency During Retries

If a remote call creates a payment, order, or notification, retries may duplicate side effects. Use a stable idempotency key across all attempts or server-side deduplication.

## 15. Thread Execution and Avoiding Blocking

`CompletableFuture` decouples dependency completion from specific threads, yet callbacks still run on some thread. Choosing the wrong executor can stall the pipeline.

Guidelines:

- Non-async callbacks should be short and non-blocking.
- CPU-bound work uses a CPU executor with appropriate bounds.
- Blocking I/O requires a dedicated bounded executor or genuine async I/O APIs.
- Do not use the common pool as a dumping ground for every workload.
- Do not call `join`/`get` inside a callback if that stage depends on work needing the same executor.

### 15.1. Avoiding Deadlock and Starvation

Suppose an executor has only one thread. A callback running on that thread calls `join()` to wait for another future; that other future also needs the exact same executor to run. The single thread is blocked, so the future can never complete.

Replace `join` with `thenCompose`/`thenCombine` so the runtime resumes the pipeline once dependencies complete without holding a waiting thread.

### 15.2. Placing Executors at Proper Boundaries

Do not add `thenComposeAsync` at every step. Every async submission has overhead and can reduce locality. Use async variants when switching execution contexts or preventing heavy callbacks from running on completion threads.

## 16. Propagating Context Across Async Boundaries

In server applications, a request typically carries:

- Trace ID.
- Correlation ID.
- Tenant ID.
- Security/authentication context.
- Logging MDC.

Thread-local contexts do not automatically propagate across all async boundaries. If a callback runs on another thread, MDC or security context may disappear or hold stale values.

Solutions:

- Pass required context explicitly in request objects.
- Use executor wrappers to capture and restore context.
- Use tracing instrumentation compatible with `CompletableFuture`.
- Clean up `ThreadLocal` after callbacks to prevent leaks across requests.

Do not assume callbacks run on the same thread as the caller.

## 17. thenCompose in a Dataflow Graph

A logical graph can represent a dependency chain:

```mermaid
flowchart TB
    A["Load customer"] --> B["Load orders"]
    B --> C["Enrich order data"]
    C --> D["Calculate total"]
    D --> E["Write result"]
```

In Java, each async operator can return a `CompletionStage`. Adapters use `thenCompose` to wire the upstream node's output stage into the downstream node's input stage.

For a branching graph:

```mermaid
flowchart TB
    A["Load customer"] --> B["Load orders"]
    A --> C["Load preferences"]
    B --> D["Combine"]
    C --> D
    D --> E["Build dashboard"]
```

The adapter uses `thenCompose` for dependencies after loading customer and `thenCombine` for the two independent branches. This maps logical dependencies into a `CompletionStage` pipeline.

### 17.1. thenCompose Does Not Replace a Dataflow Engine's Scheduler

`thenCompose` connects stages inside a single JVM. It does not manage partitioning, distributed exchange, checkpoints, keyed state, or backpressure for unbounded streams. Those capabilities require a dedicated runtime or engine.

## 18. Java 17 Example: Processing Orders Across Multiple Async Services

The example below shows three asynchronous dependencies: loading a customer, loading orders, and fetching a pricing policy. It then calculates the total and builds a report.

**Java 17+** code, saved as **ThenComposePipelineDemo.java**:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public final class ThenComposePipelineDemo {
    record Customer(String id, String tier) {}
    record Order(String id, long amountCents) {}
    record PricePolicy(int discountPercent) {}
    record Report(String customerId, long totalCents) {}
    record OrderContext(List<Order> orders, PricePolicy policy) {}

    interface CustomerService {
        CompletionStage<Customer> find(String customerId);
    }

    interface OrderService {
        CompletionStage<List<Order>> findByCustomer(String customerId);
    }

    interface PolicyService {
        CompletionStage<PricePolicy> findForTier(String tier);
    }

    private final CustomerService customers;
    private final OrderService orders;
    private final PolicyService policies;
    private final Executor cpuExecutor;

    public ThenComposePipelineDemo(
            CustomerService customers,
            OrderService orders,
            PolicyService policies,
            Executor cpuExecutor) {
        this.customers = customers;
        this.orders = orders;
        this.policies = policies;
        this.cpuExecutor = cpuExecutor;
    }

    public CompletableFuture<Report> buildReport(String customerId) {
        return customers.find(customerId)
                .thenCompose(customer ->
                        orders.findByCustomer(customer.id())
                                .thenCombine(
                                        policies.findForTier(customer.tier()),
                                        OrderContext::new
                                )
                )
                .thenApplyAsync(context -> {
                    long gross = context.orders().stream()
                            .mapToLong(Order::amountCents)
                            .sum();
                    long net = gross
                            * (100L - context.policy().discountPercent()) / 100L;
                    return new Report(customerId, net);
                }, cpuExecutor)
                .toCompletableFuture();
    }
}
```

Processing flow:

1. Find `Customer` by `customerId`.
2. Once `Customer` is ready, load `orders` and `policy` by tier.
3. Both loading tasks are independent, so they are combined via `thenCombine`.
4. Once both complete, compute gross/net on `cpuExecutor`.
5. Return `CompletableFuture<Report>`.

### 18.1. Using an Intermediate Record to Preserve Type Safety

The example uses `OrderContext` to combine the two branches. This structure keeps data types compile-time safe instead of using `Object[]` and casting:

```java
record OrderContext(List<Order> orders, PricePolicy policy) {}

CompletionStage<OrderContext> context =
        orders.findByCustomer(customer.id())
                .thenCombine(
                        policies.findForTier(customer.tier()),
                        OrderContext::new
                );
```

In production code, named intermediate types help the compiler check types and make pipelines easier to read.

### 18.2. Chaining Dependent Tasks with thenCompose

If an invoice-creation step requires `Report`:

```java
CompletableFuture<Invoice> invoice =
        buildReport(customerId)
                .thenCompose(report -> invoiceService.createAsync(report));
```

The result is `CompletableFuture<Invoice>`, not `CompletableFuture<CompletableFuture<Invoice>>`.

## 19. Testing thenCompose Pipelines

Do not test only the happy path. Verify:

| Case | What to Verify |
| --- | --- |
| Source completes successfully | Callback runs and child stage is chained. |
| Source fails | Downstream callback does not run; error propagates. |
| Callback throws exception | Resulting stage completes exceptionally. |
| Child stage fails | Error reaches final stage. |
| Child stage completes immediately | Pipeline still returns the correct result. |
| Child stage completes late | Final stage completes only after dependency. |
| Cancellation | Cancellation behavior matches the application contract. |
| Timeout | Deadlines apply to the intended scope. |
| Multiple branches | `thenCombine`/`allOf` combine properly and handle errors clearly. |

### 19.1. Testing Without Arbitrary Sleeps

Use controllable `CompletableFuture` instances in tests:

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<Integer> result =
        source.thenCompose(value -> asyncLength(value));

source.complete("dataflow");

assertEquals(8, result.join());
```

To test ordering, use two manual futures to control completion timing. Avoid `Thread.sleep`, which makes tests flaky and slow.

### 19.2. Testing Exceptional Completion

Create sources with `failedFuture` or call `completeExceptionally` and verify the final stage fails with the expected type. When checking exceptions via `join`, note that errors are typically wrapped in `CompletionException`; inspect `getCause()` when necessary.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `thenApply` for callbacks returning futures | Creates nested `CompletableFuture`. | Use `thenCompose` to flatten. |
| Calling `join`/`get` between steps | Blocks threads and breaks async pipelines. | Chain using `thenCompose`/`thenCombine`. |
| Using `thenCompose` for two independent tasks | Unnecessary sequential execution. | Launch separately and use `thenCombine`/`allOf`. |
| Assuming `thenCompose` creates threads | Misunderstands scheduling. | Pick async variants/executors when needed. |
| Blocking callbacks on an event loop | Stalls other callbacks. | Use async APIs or a dedicated blocking executor. |
| Using common pool for every workload | CPU/I/O contention and starvation. | Separate executors by workload type. |
| Ignoring child-stage errors | Final pipeline fails unexpectedly. | Place `exceptionally`/`handle` at proper boundaries. |
| Recovering errors too early | Errors masked as fallbacks and downstream proceeds wrongly. | Fall back only when business logic permits. |
| Assuming `cancel` stops I/O | Underlying requests keep running. | Use the client's cancellation API. |
| Applying timeouts on shared futures | Affects other consumers too. | Create separate dependent/copy stages. |
| Creating too many futures at once | Overloads services and memory. | Limit concurrency/batching/backpressure. |
| Not propagating tracing/security context | Lost traces or wrong context. | Capture/propagate context via executors. |

## 21. Process for Designing an Asynchronous Task Chain

### Step 1 — Draw the Dependency Graph

Determine which task needs the output of which task. Distinguish dependent chains from independent branches.

### Step 2 — Standardize Return Types

Have asynchronous APIs consistently return `CompletionStage<T>` or `CompletableFuture<T>`. Avoid mixing blocking and async APIs without explicit adapters.

### Step 3 — Use thenCompose for Async Dependencies

If a callback takes `T` and returns `CompletionStage<U>`, use `thenCompose` to produce a flat stage.

### Step 4 — Use thenApply for Synchronous Transforms

If a callback takes `T` and returns `U` directly, use `thenApply`. Avoid wrapping synchronous values in futures unnecessarily.

### Step 5 — Combine Independent Branches

Launch independent tasks and combine them with `thenCombine`/`allOf`. Control in-flight request counts.

### Step 6 — Choose Execution Contexts

Use `thenComposeAsync` with an explicit executor when callbacks require a CPU pool or blocking I/O pool. Keep non-async callbacks short.

### Step 7 — Define Errors and Timeouts

Define which errors fail the whole pipeline, which have fallbacks, overall timeouts, and retry policies.

### Step 8 — Define Cancellation and Idempotency

Clarify how child tasks can be cancelled and whether side effects are safe to retry.

### Step 9 — Propagate Context and Observe

Maintain trace/correlation IDs; measure per-stage latency, errors, timeouts, retries, and in-flight future counts.

### Step 10 — Test Completion Orders

Test source success/failure, delayed child completion, cancellation, timeouts, and different completion orders of independent branches.

## 22. Self-Assessment Exercises

**Exercise A — thenApply or thenCompose?** A callback takes a `User` and calls `loadOrdersAsync` returning `CompletableFuture<List<Order>>`. Which method should be used?

**Hint:** `thenCompose`, because the callback returns another `CompletionStage` to be chained into the pipeline.

**Exercise B — Result Type.** If the source is `CompletableFuture<User>` and the callback returns `CompletableFuture<List<Order>>`, what type does `thenApply` produce?

**Hint:** `CompletableFuture<CompletableFuture<List<Order>>>`.

**Exercise C — Flattening.** What type does `thenCompose` return in the example above?

**Hint:** `CompletableFuture<List<Order>>`.

**Exercise D — Dependency.** Loading orders requires `Customer`; loading preferences also requires `Customer`, yet the two requests are independent. How should they be coordinated?

**Hint:** `thenCompose` after loading `Customer`, launch both futures, and combine results with `thenCombine`.

**Exercise E — Executor.** Why should blocking callbacks not run on an event loop?

**Hint:** They hold the event-loop thread and prevent other callbacks from running, increasing latency or causing stalls.

**Exercise F — Error Propagation.** If the future returned by a `thenCompose` callback completes exceptionally, what is the final outcome?

**Hint:** The exceptional completion propagates to the composed future unless an error-handling/recovery stage intervenes.

**Exercise G — Cancellation.** Does cancelling the result future guarantee cancelling an in-flight HTTP request?

**Hint:** No. Cancellation must be integrated with the HTTP client or an explicit request management mechanism.

**Exercise H — Fan-Out.** You need to call 10,000 independent service requests. Why is creating 10,000 futures immediately dangerous?

**Hint:** It can exceed connection, memory, and rate limits. Use batching or concurrency limits/backpressure.

## 23. Key Takeaways

**`thenCompose` chains an asynchronous task returning a `CompletionStage` into the current pipeline and flattens nested futures.** Use `thenApply` when the callback returns a synchronous value; use `thenCompose` when the callback returns another stage; use `thenCombine`/`allOf` when joining independent branches.

`thenCompose` does not spawn threads by itself, does not replace a scheduler, and does not provide backpressure for unbounded streams. Choose explicit executors for heavy/blocking callbacks, handle errors and timeouts at proper boundaries, integrate cancellation with child tasks, bound in-flight requests, and test multiple completion orders. This keeps asynchronous dependency graphs clear without blocking threads between steps.
