# Propagating Errors Through Graphs with exceptionally, handle, and whenComplete

## 1. Why Design the Error Path?

In **DATAFLOW_PROGRAMMING**, an asynchronous pipeline typically consists of multiple stages connected by a dependency graph. A stage may read data, validate, call external services, write to a database, or build an aggregated result. When one stage fails, dependent stages must learn of that failure so they can halt, switch to a fallback branch, or return an explicit failure status.

With Java **CompletableFuture**, errors are not propagated by throwing exceptions directly across threads as in synchronous calls. Instead, a future can complete normally or complete exceptionally. Dependent stages observe that state and decide whether to proceed, recover, or preserve the error.

Three common methods serve distinct roles:

- **exceptionally:** handles exceptional completion and can replace the error with a fallback value of the same type.
- **handle:** receives both the result and the error, then produces a new result; suitable when mapping both outcomes into a unified outcome type.
- **whenComplete:** observes the result or error for logging, metrics, or auditing; typically used when you want to preserve the original outcome.

Choosing the wrong method can swallow errors, let fallbacks mask invalid data, or let exceptions inside monitoring callbacks accidentally fail downstream stages.

```mermaid
flowchart TD
    A["supplyAsync / source"] --> B["thenApply: validate"]
    B --> C["thenCompose: async lookup"]
    C --> D["thenApply: transform"]
    D --> E{"Completion"}
    E -->|Normal| F["Value"]
    E -->|Exceptional| G["exceptionally: fallback"]
    E -->|Either| H["handle: map outcome"]
    E -->|Either| I["whenComplete: observe"]
```

This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module. The module covers the dataflow model, pipeline design, dependencies, scheduling, backpressure, and asynchronous implementations using `CompletableFuture` or Reactive Streams. This lesson focuses on propagating, observing, and recovering from errors in a `CompletableFuture` graph.

After this lesson, you will be able to:

- Explain normal and exceptional completion states of `CompletableFuture`.
- Identify causes that make a stage complete exceptionally.
- Distinguish accurately the semantics of `exceptionally`, `handle`, and `whenComplete`.
- Position error recovery so it does not mask system or data failures.
- Understand how errors propagate across `thenApply`, `thenCompose`, `allOf`, and `anyOf`.
- Unwrap `CompletionException`/`ExecutionException` while preserving the root cause.
- Handle errors in async callbacks, cancellation, and executor rejections.
- Write and test pipelines with fallbacks, outcomes, and observability in Java 17.

## 2. Completion Model of CompletableFuture

A `CompletableFuture` has only one final outcome. That outcome can be:

1. **Normal completion:** completes with a value, or `null` if the result type allows it.
2. **Exceptional completion:** completes with an error.
3. **Cancellation:** a form of exceptional completion marked as cancelled.

Once a future completes, it never reverts to pending to re-run the stage. If a retry is needed, the program must create a new computation/stage or call a function creating a new future.

### 2.1. Common Error Sources

A stage can fail when:

- The `supplyAsync` supplier throws an exception;
- A function in `thenApply`/`thenCompose`/`thenAccept` throws an exception;
- A future returned from `thenCompose` completes exceptionally;
- Code invokes `completeExceptionally`;
- An upstream stage is cancelled;
- An executor rejects an async task;
- A timeout or I/O client completes the future with an exception.

Example:

```java
CompletableFuture<Integer> result =
        CompletableFuture.supplyAsync(() -> {
            throw new IllegalStateException("source failed");
        });

System.out.println(result.isCompletedExceptionally()); // true
```

Exceptions thrown inside the supplier are stored in the future's state. They are not necessarily thrown immediately at the `supplyAsync` call site.

### 2.2. Errors Propagate Across Dependencies

If an upstream stage completes exceptionally, ordinary dependent stages such as `thenApply`, `thenAccept`, or `thenCompose` do not invoke their value-handling functions. Dependent stages also complete exceptionally with the propagated cause.

```java
CompletableFuture<String> source =
        CompletableFuture.failedFuture(
                new IllegalArgumentException("invalid input"));

CompletableFuture<Integer> length =
        source.thenApply(String::length);

System.out.println(length.isCompletedExceptionally()); // true
```

Errors can flow along multiple branches from the same future. One branch may recover with a fallback while another branch retains the failure. Attaching a handler to one branch does not modify the state of the original future or sibling branches.

## 3. How Are Exceptions Wrapped?

When an asynchronous computation throws an exception, `CompletableFuture` stores the error in exceptional state. When observing the result:

- `join()` throws `CompletionException` if the future failed;
- `get()` throws `ExecutionException` if the future failed;
- cancellation can be represented by `CancellationException`;
- `CompletionException`/`ExecutionException` typically wrap the original error in `getCause()`.

Example:

```java
CompletableFuture<String> failed =
        CompletableFuture.supplyAsync(() -> {
            throw new IllegalStateException("database unavailable");
        });

try {
    failed.join();
} catch (CompletionException wrapper) {
    Throwable rootCause = wrapper.getCause();
    System.out.println(rootCause.getMessage());
}
```

Do not log only the wrapper and ignore the cause. Log the stage, correlation ID, and underlying error type to know whether the error came from validation, database, network, or application code.

### 3.1. Do Not Assume Every Error Has the Same Wrapper Depth

An error may already be a `CompletionException` before entering another stage. When writing an unwrap helper, strip known wrappers conditionally rather than walking the cause chain endlessly or stripping a meaningful business exception.

```java
static Throwable unwrapCompletion(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

This helper unwraps only `CompletionException` and `ExecutionException`. It does not strip every `RuntimeException` and does not alter the original exception.

### 3.2. Preserve Context When Translating Errors

If stage metadata must be added, wrap the cause in a meaningful exception while preserving the original cause:

```java
throw new CompletionException(
        new OrderEnrichmentException(
                "enrich failed for order " + orderId,
                originalFailure));
```

Do not create a new `IllegalStateException` containing only the old error's message; that loses the stack trace and original exception type.

## 4. exceptionally: Recovering with a Replacement Value

`exceptionally` is called when the preceding future completes exceptionally. The handler receives a `Throwable` and returns a value of the same type as the original future:

```java
CompletableFuture<UserProfile> profile =
        loadProfile(userId)
                .exceptionally(error -> cachedProfile(userId));
```

If `loadProfile` succeeds, `exceptionally` does not run and the original value passes through. If `loadProfile` fails, the handler executes and its return value becomes the normal result of the new stage.

### 4.1. Signature and Semantics

```java
CompletableFuture<T> exceptionally(
        Function<Throwable, ? extends T> fn)
```

- Runs the handler only when the prior stage completed exceptionally.
- The handler returns `T` to recover into a normal completion.
- If the handler throws an exception, the new stage remains exceptional.
- The original future is unchanged; `exceptionally` creates a new dependent stage.
- In Java 17, `exceptionally` executes synchronously according to `CompletableFuture`'s completion execution mechanics; it has no `Executor` parameter.

### 4.2. Fall Back Only for Appropriate Errors

Never return a default value for every `Throwable`. For example, do not turn a database error into an empty list if an empty list means "no records exist." That prevents callers from distinguishing truly empty data from unreadable data.

```java
CompletableFuture<List<Order>> orders =
        loadOrders(customerId)
                .exceptionally(error -> {
                    Throwable cause = unwrapCompletion(error);
                    if (cause instanceof CatalogUnavailableException) {
                        return cachedOrders(customerId);
                    }
                    throw new CompletionException(cause);
                });
```

The example falls back to cache only when the dependency exhibits an allowed transient error. Validation failures, authorization failures, or invariant violations remain intact.

### 4.3. Fallbacks May Carry Different Meaning Than Live Data

If a fallback is a stale cache entry, the result should clearly indicate its stale status or data timestamp. If a fallback is an empty list, verify that an empty list matches business semantics. Consider using `Result`, `Either`, or a record with a status field rather than pretending a fallback is live data.

### 4.4. exceptionally Is Not for Observing Success

If you need logic to run for both success and failure, `exceptionally` does not fit because it runs only on the error branch. Use `handle` to transform both outcomes, or `whenComplete` to observe only.

## 5. handle: Transforming Both Result and Error

`handle` accepts two parameters: the value if successful and the `Throwable` if failed. It always runs when the previous stage completes, producing a stage with a new result type:

```java
CompletableFuture<ApiOutcome> outcome =
        callApi()
                .handle((value, error) -> {
                    if (error != null) {
                        return ApiOutcome.failure(
                                unwrapCompletion(error));
                    }
                    return ApiOutcome.success(value);
                });
```

Here, an error is converted into an `ApiOutcome.failure` value. Because the handler returns normally, the new stage completes normally with the outcome even though the original stage failed.

### 5.1. Signature and Semantics

```java
CompletableFuture<U> handle(
        BiFunction<? super T, Throwable, ? extends U> fn)
```

- The handler runs whether upstream completes normally or exceptionally.
- On success, `error` is `null` and `value` holds the result.
- On failure, `value` is typically `null` and `error` holds the exceptional cause.
- The handler may return a type `U` different from `T`.
- If the handler throws an exception, the new stage completes exceptionally.
- If the handler returns `null`, the new stage completes normally with `null`.

### 5.2. handle Fits Unified Outcomes

Common use cases:

- Converting results into `Success`/`Failure`;
- Mapping dependency errors into display statuses;
- Recording outcomes via a structured outcome record;
- Gathering independent results where each may succeed or fail;
- Translating exception-based APIs into an explicit result model.

### 5.3. Do Not Swallow Errors Accidentally

The snippet below always completes normally with the string `"done"`, even when upstream fails:

```java
CompletableFuture<String> hiddenFailure =
        loadData().handle((value, error) -> "done");
```

If callers need to know about failures for retries, alerts, or rollbacks, this approach drops crucial signals. When you only want to observe errors, use `whenComplete`. When you want to recover, build a fallback with clear semantics.

## 6. whenComplete: Observing While Preserving Outcome

`whenComplete` receives the result and error via a `BiConsumer`. It fits logging, metrics, tracing, or auditing when you need to inspect completion without altering the business value.

```java
CompletableFuture<Report> report =
        buildReport()
                .whenComplete((value, error) -> {
                    if (error == null) {
                        metrics.recordSuccess();
                    } else {
                        metrics.recordFailure(
                                unwrapCompletion(error));
                    }
                });
```

If the `whenComplete` callback finishes normally:

- upstream succeeded: the new stage preserves the successful value;
- upstream failed: the new stage preserves the exceptional state.

### 6.1. Signature and Semantics

```java
CompletableFuture<T> whenComplete(
        BiConsumer<? super T, ? super Throwable> action)
```

- The action runs for both normal and exceptional completions.
- The action produces no replacement value; the new stage retains type `T`.
- If the action completes normally, the upstream outcome is preserved.
- If upstream succeeded yet the action throws an exception, the new stage fails with the action's exception.
- If upstream already failed and the action also throws an exception, the upstream error remains the one used to complete the new stage per `CompletableFuture`'s contract.

### 6.2. Observation Callbacks Must Avoid Throwing Errors

Logging or metrics can occasionally fail as well, such as when an exporter closes or a logger wrapper throws a runtime exception. If upstream succeeded, an exception from the callback can fail the `whenComplete` stage. Therefore, observation callbacks should be short, non-blocking, and never throw exceptions outward.

```java
CompletableFuture<Data> observed =
        loadData().whenComplete((value, error) -> {
            try {
                auditCompletion(value, error);
            } catch (RuntimeException auditFailure) {
                safeLog(auditFailure);
            }
        });
```

In this example, `safeLog` must be a best-effort operation that does not throw back into the callback. If a logger/exporter can throw, isolate that failure as well according to the application's observability policy.

Do not catch `Throwable` indiscriminately. Serious JVM errors like `VirtualMachineError` are not business errors to swallow. To guard an observer, catch only the exception classes the observer can raise and have a clear handling policy.

### 6.3. whenComplete Is Not a Synchronous finally

`whenComplete` creates a dependent stage in the completion graph; its callback does not default to running on a dedicated thread. It executes under `CompletableFuture`'s completion policy and may run on the thread completing upstream. When using `whenComplete` to close resources, verify ownership, dependency order, and which thread may execute the callback.

## 7. Comparing the Three Methods

| Criterion | `exceptionally` | `handle` | `whenComplete` |
|---|---|---|---|
| Runs when upstream succeeds | No | Yes | Yes |
| Runs when upstream fails | Yes | Yes | Yes |
| Receives value | No | Yes | Yes |
| Receives `Throwable` | Yes | Yes | Yes |
| Returns replacement value | Yes, same type `T` | Yes, type `U` | No |
| Can recover from error | Yes | Yes | Should not be used for this |
| Can turn success into failure if callback throws | N/A when handler doesn't run | Yes | Yes |
| Primary purpose | Fallback/recovery | Transform outcome | Observe/log/metrics |

### 7.1. Quick Selection Guide

- Need only an error fallback while keeping the data type: choose `exceptionally`.
- Need to map both success and failure to one result type: choose `handle`.
- Need to log/record metrics while preserving the result or error: choose `whenComplete`.
- Need an error side effect while keeping the error for later stages: `whenComplete` expresses intent more clearly than `exceptionally`.
- Need to call another async operation to recover: use `exceptionally` plus creating a new future, or design a recovery branch via `handle`/`thenCompose`.

### 7.2. Each Handler Creates a New Stage

These methods do not mutate the source future in place. Retain the reference to the dependent stage if you want to observe the outcome after the handler runs:

```java
CompletableFuture<String> source = loadValue();
CompletableFuture<String> recovered =
        source.exceptionally(error -> "fallback");

// source retains its original state.
// recovered is the stage that may have recovered.
```

If you discard the return value of `exceptionally`/`handle`/`whenComplete`, the handler may still execute, yet downstream code continues using the old future.

## 8. Placing Recovery Boundaries in the Graph

A graph can have multiple error types and branches. Avoid attaching one `exceptionally` at the end of the graph to flatten every error into one generic value when errors have distinct semantics.

Example:

```mermaid
flowchart TD
    S["Load order"] --> V["Validate"]
    V --> P["Persist order"]
    P --> N["Send notification"]
    P --> A["Update analytics"]
    N --> NR["Notification fallback"]
    A --> AR["Analytics retry / DLQ"]
    V --> F["Validation failure"]
```

- Validation errors are typically permanent and should return to the caller.
- Notification errors may allow retries or outbox persistence for later delivery.
- Analytics errors can route to a retry topic/DLQ without rolling back the committed order.
- Persistence errors may fail the whole operation because primary data was not saved.

### 8.1. Recover Near Where Context Is Available

Place handlers near stages that hold enough context to decide whether an error is recoverable. For instance, HTTP enrichment knows status codes, endpoints, and `Retry-After` headers; a handler at the end of the graph may lack sufficient context to classify accurately.

However, do not place handlers too early if doing so makes upstream appear handled when downstream still needs to know about the failure. Recovery boundaries must match business contracts.

### 8.2. Independent Branches Can Have Different Outcomes

When two branches are independent, one branch failing does not necessarily discard the other branch's result. Use `handle` on each branch to map to an `Outcome` when aggregating partial results. If business rules demand all branches succeed, preserve exceptional propagation and handle it only at the orchestration point.

## 9. Errors in allOf and anyOf

`allOf` creates a future that completes when all input futures complete. If an input future completes exceptionally, `allOf` also completes exceptionally. It neither returns a list of results nor collects per-branch errors into a collection automatically.

```java
CompletableFuture<Void> all =
        CompletableFuture.allOf(profileFuture, ordersFuture);

CompletableFuture<Dashboard> dashboard =
        all.thenApply(ignored -> new Dashboard(
                profileFuture.join(),
                ordersFuture.join()));
```

If `all` fails, `thenApply` does not run. If you need to preserve successful results of remaining branches, transform each branch into an `Outcome` before calling `allOf`.

### 9.1. Collecting Partial Results

```java
CompletableFuture<Outcome<Profile>> safeProfile =
        profileFuture.handle(Outcome::from);
CompletableFuture<Outcome<List<Order>>> safeOrders =
        ordersFuture.handle(Outcome::from);

CompletableFuture<DashboardOutcome> combined =
        CompletableFuture.allOf(safeProfile, safeOrders)
                .thenApply(ignored -> new DashboardOutcome(
                        safeProfile.join(),
                        safeOrders.join()));
```

Here, each `safeProfile`/`safeOrders` future completes normally with an `Outcome`, even if the underlying future failed. `allOf` can wait for both and produce a combined result containing both success and failure.

### 9.2. anyOf

`anyOf` completes when any one of the input futures completes. The winning future may complete normally or exceptionally. If the first future to complete is a failure, `anyOf` can fail even if another future succeeds later.

If the requirement is "pick the first successful result," `anyOf` alone is insufficient. You must prevent errors from winning or build a first-success race that handles the case where all branches fail.

## 10. Classifying Errors and Preserving Causes

A handler should classify errors by semantics rather than matching message strings:

| Error Category | Typical Appropriate Action |
|---|---|
| Validation/business rejection | Preserve error, return relevant info to caller |
| Authentication/authorization | Do not fall back to fake data; fix credentials/permissions |
| Transient network/service error | Bounded retries with backoff and deadlines |
| Rate limit | Honor `Retry-After`, bound concurrency |
| Not found | Fall back only if business rules explicitly define it |
| Data corruption/invariant violation | Fail fast, preserve context, and alert |
| Cancellation | Propagate cancellation; do not turn into a successful fallback |
| Programming defect | Preserve stack trace; do not swallow error |

### 10.1. Use Exception Types

Define domain exception types or use explicit types from clients. Avoid classifying by string messages, which can change across versions, locales, or libraries.

### 10.2. Do Not Swallow CancellationException

Cancellation usually signals that the caller no longer wants the result or the pipeline is shutting down. If `exceptionally` returns a fallback for `CancellationException`, downstream stages might keep executing side effects after the caller requested termination.

```java
CompletableFuture<Result> safe =
        operation.exceptionally(error -> {
            Throwable cause = unwrapCompletion(error);
            if (cause instanceof CancellationException) {
                throw (CancellationException) cause;
            }
            return fallbackResult();
        });
```

### 10.3. Preserve Stack Traces

When translating an error into a domain exception:

```java
throw new CompletionException(
        new PaymentProcessingException(
                "payment stage failed",
                unwrapCompletion(error)));
```

Do not keep only `error.getMessage()`. The cause chain is essential for diagnostics.

## 11. Exceptions in Async Stages and Executors

`Async` variants like `thenApplyAsync` or `handleAsync` schedule callbacks on an executor. Without an executor argument, `CompletableFuture` typically uses `ForkJoinPool.commonPool()` for default async tasks (unless the runtime chooses another mechanism, such as when the common pool lacks sufficient parallelism).

### 11.1. Errors in Async Callbacks

If the callback throws an exception, the dependent future completes exceptionally. Downstream handlers can handle that error:

```java
CompletableFuture<String> result =
        loadData()
                .thenApplyAsync(data -> transform(data), cpuExecutor)
                .exceptionally(error -> "temporary-result");
```

### 11.2. Executor Rejection

If an executor has shut down or refuses new tasks, async operations may fail with `RejectedExecutionException`. Never assume a callback will always run simply because the source future completed. Lifecycles must keep executors alive while graphs still need callbacks.

### 11.3. Do Not Block Inside Completion Callbacks

Synchronous callbacks can run on the thread completing upstream. If a callback calls `get()`, `join()`, waits on a lock, or performs blocking I/O, it can delay other completions or cause deadlock on circular dependencies. Use `thenCompose` to chain asynchronous computations rather than blocking to wait on another future.

### 11.4. Choose Executors by Workload Type

- CPU-bound transforms: executor sized appropriately for cores and parallelism.
- Blocking I/O: dedicated pool with bounded threads, queue, and concurrency.
- Lightweight metric callbacks: fast execution without blocking completion threads.
- Do not use `commonPool` as a catch-all for every blocking task.

## 12. Timeouts and Cancellation on Error Paths

`orTimeout(timeout, unit)` completes the future exceptionally with `TimeoutException` if not completed within the deadline. `completeOnTimeout(value, timeout, unit)` completes normally with a default value when time expires. Both mutate the target `CompletableFuture` on which they are called, so be clear about which futures are shared across branches.

```java
CompletableFuture<Response> response =
        callRemoteService()
                .orTimeout(2, TimeUnit.SECONDS)
                .exceptionally(error -> {
                    Throwable cause = unwrapCompletion(error);
                    if (cause instanceof TimeoutException) {
                        return cachedResponse();
                    }
                    throw new CompletionException(cause);
                });
```

Timeouts do not necessarily stop I/O or interrupt the thread executing the request. Use the HTTP client's timeout/cancel APIs and idempotency keys when requests cause side effects.

### 12.1. completeOnTimeout and Fallbacks

`completeOnTimeout` fits data with an explicit default fallback, such as a cache or marked stale value. Do not use it to disguise every timed-out request as fake success when business logic needs to distinguish timeouts from live data.

### 12.2. Cancellation Is Also an Error Outcome

`CompletableFuture.cancel` completes the future per cancellation semantics. `exceptionally`/`handle`/`whenComplete` can observe this state as an exceptional completion. Distinguish intentional cancellation from dependency failures and avoid automatically retrying operations cancelled by the caller.

## 13. Java 17 Example: Pipeline with Fallback and Error Observation

The example below simulates an order-processing pipeline:

1. Load an order asynchronously.
2. Validate data.
3. Enrich with the catalog service.
4. Persist the result.
5. Fall back on catalog only when the dependency is temporarily unavailable.
6. Observe the final result with `whenComplete`.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

record Order(String id, String sku, int quantity) {}
record Product(String sku, String name) {}
record EnrichedOrder(Order order, Product product) {}
record Receipt(String orderId, String productName, boolean stale) {}

class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

class OrderPipeline {
    private final Executor ioExecutor;
    private final OrderRepository orders;
    private final CatalogClient catalog;
    private final ReceiptRepository receipts;
    private final Metrics metrics;

    OrderPipeline(
            Executor ioExecutor,
            OrderRepository orders,
            CatalogClient catalog,
            ReceiptRepository receipts,
            Metrics metrics) {
        this.ioExecutor = ioExecutor;
        this.orders = orders;
        this.catalog = catalog;
        this.receipts = receipts;
        this.metrics = metrics;
    }

    CompletableFuture<Receipt> process(String orderId) {
        return CompletableFuture
                .supplyAsync(() -> orders.load(orderId), ioExecutor)
                .thenApply(this::validate)
                .thenCompose(order ->
                        catalog.lookup(order.sku())
                                .handle((product, error) -> {
                                    if (error == null) {
                                        return new EnrichedOrder(
                                                order, product);
                                    }

                                    Throwable cause =
                                            unwrapCompletion(error);
                                    if (cause instanceof
                                            CatalogUnavailableException) {
                                        Product cached =
                                                catalog.cached(order.sku());
                                        return new EnrichedOrder(
                                                order, cached);
                                    }
                                    if (cause instanceof
                                            java.util.concurrent.CancellationException) {
                                        throw (java.util.concurrent.CancellationException)
                                                cause;
                                    }
                                    throw new CompletionException(cause);
                                }))
                .thenCompose(enriched ->
                        receipts.saveAsync(enriched))
                .whenComplete((receipt, error) -> {
                    try {
                        if (error == null) {
                            metrics.success();
                        } else {
                            metrics.failure(
                                    unwrapCompletion(error));
                        }
                    } catch (RuntimeException metricsFailure) {
                        // Best-effort reporting must not escape this callback.
                        try {
                            metrics.safeReport(metricsFailure);
                        } catch (RuntimeException ignored) {
                            // The original pipeline outcome remains authoritative.
                        }
                    }
                });
    }

    private Order validate(Order order) {
        if (order == null || order.quantity() <= 0) {
            throw new IllegalArgumentException("invalid order");
        }
        return order;
    }

    private static Throwable unwrapCompletion(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof java.util.concurrent.ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
```

Implementations of `OrderRepository`, `CatalogClient`, `ReceiptRepository`, and `Metrics` are omitted to focus on the error path. In a real application, `catalog.cached` must enforce explicit staleness/expiry policies; if no cached item exists, the handler must preserve the error rather than returning a fake `Product`. Saving receipts requires idempotency/transactions if stages can re-run.

## 14. Example: Using handle to Aggregate Multiple Branches into Outcome

When a dashboard can display partial data, a failing profile branch should not discard the orders branch. Each future can be mapped into an `Outcome`:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletableFuture;

record Outcome<T>(T value, Throwable error) {
    static <T> Outcome<T> from(T value, Throwable error) {
        return new Outcome<>(value,
                error == null ? null : unwrap(error));
    }

    boolean succeeded() {
        return error == null;
    }

    private static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof java.util.concurrent.ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}

record Dashboard(Outcome<Profile> profile,
                 Outcome<List<Order>> orders) {}

CompletableFuture<Dashboard> dashboard(
        CompletableFuture<Profile> profileFuture,
        CompletableFuture<List<Order>> ordersFuture) {
    CompletableFuture<Outcome<Profile>> profile =
            profileFuture.handle(Outcome::from);
    CompletableFuture<Outcome<List<Order>>> orders =
            ordersFuture.handle(Outcome::from);

    return CompletableFuture.allOf(profile, orders)
            .thenApply(ignored ->
                    new Dashboard(profile.join(), orders.join()));
}
```

Because each branch converts exceptional completion into a normal `Outcome`, `allOf` can wait for both branches. The caller decides how to render the successful part and report the failed part. If the error is `CancellationException`, `Outcome` should also preserve the exact error type so UI or orchestration layers can distinguish cancellation from dependency failures.

## 15. Common Design Mistakes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Using `exceptionally` for both success and failure | Handler never runs on success | Use `handle` or `whenComplete` |
| Using `handle` solely for logging | Easily turns errors into normal results unintentionally | Use `whenComplete` |
| Using `whenComplete` for fallback | Callback cannot replace the result value | Use `exceptionally` or `handle` |
| Returning empty/`null` on all errors | Masks real failures and produces misleading data | Classify errors, use `Outcome`, or preserve exceptional state |
| Ignoring the future returned by handlers | Downstream code keeps using the original future | Wire the dependent stage into the graph |
| Swallowing `CancellationException` | Pipeline keeps running after caller cancelled | Preserve cancellation and stop side effects |
| Logging only wrapper exceptions | Loses root error type and context | Unwrap carefully, preserve cause |
| `whenComplete` callback throwing errors | Can turn stage exceptional | Guard observers, keep non-blocking |
| `join`/`get` inside callbacks | Blocks completion threads and risks deadlock | Use `thenCompose`/async composition |
| Assuming `allOf` returns a result list | No automatic aggregate value | Keep per-future references and join afterward |
| Assuming `anyOf` picks first success | Earlier failing branch makes `anyOf` exceptional | Design a first-success race handling all-fail |
| Retrying every exception | Retries permanent errors or cancellations | Classify exceptions and bound retries |

## 16. Testing Error Paths

A thorough test suite verifies both source future states and dependent stages.

1. Supplier succeeds: `thenApply` runs and produces expected result.
2. Supplier throws exception: subsequent stage skips value function and stays exceptional.
3. `exceptionally`: handler runs only when upstream fails, and fallback creates normal completion.
4. `exceptionally`: handler throws a new error, so the new stage stays exceptional.
5. `handle`: handler runs on both success and failure.
6. `handle`: returning `Outcome.failure` completes the new stage normally.
7. `whenComplete`: observes success while preserving the value.
8. `whenComplete`: observes failure while preserving the upstream error.
9. `whenComplete`: action throwing when upstream succeeded makes the new stage exceptional.
10. `whenComplete`: action throwing when upstream already failed preserves the upstream error.
11. `thenCompose`: inner future fails, propagating failure to the dependent stage.
12. `allOf`: one failing branch makes `allOf` exceptional.
13. Partial result: handling each branch into `Outcome` lets `allOf` aggregate.
14. `anyOf`: an exceptional branch finishing first can make `anyOf` exceptional.
15. Executor rejection: async callbacks cannot be assumed to always execute.
16. Timeout/cancel: verify whether side effects and I/O requests actually stop.

### 16.1. Checking Exception Type and Cause

Do not assert solely that `join` throws `CompletionException`. Check that the cause is the expected domain exception and carries necessary context:

```java
try {
    result.join();
    throw new AssertionError("expected failure");
} catch (CompletionException wrapper) {
    Throwable cause = unwrapCompletion(wrapper);
    if (!(cause instanceof OrderEnrichmentException)) {
        throw new AssertionError("unexpected cause", cause);
    }
}
```

### 16.2. Avoid Thread-Timing-Dependent Tests

Use controllable `CompletableFuture` instances, test executors, or latches to govern when stages complete. Do not rely on long `Thread.sleep` calls to guess whether callbacks ran. Tests should await specific stages and inspect dependent futures' outcomes.

## 17. Self-Practice Exercises

**Exercise 1 — Choosing a handler.** A future loads a profile. On error use cache; on success keep the profile. Which method fits and why?

**Exercise 2 — Choosing a handler.** An API must record metrics for both success and failure without altering the result. Which method should be used? State the risk if the callback throws an exception.

**Exercise 3 — Choosing a handler.** A future needs to map both a `User` value and an error into a `UserResult` record. Which method should be used?

**Exercise 4 — Error propagation.** Stage A fails, followed by `thenApply` B and `thenCompose` C. Do the functions in B/C run? What is the final state of C?

**Exercise 5 — Wrappers.** `join()` throws `CompletionException` with cause `SQLException`. Which exception should be logged or classified? Why not log only the wrapper?

**Exercise 6 — whenComplete.** Upstream succeeds, yet the `whenComplete` callback throws `IllegalStateException`. How does the dependent future complete?

**Exercise 7 — allOf.** Two independent futures: profile succeeds while orders fail. How can the dashboard still receive both the profile and the orders error?

**Exercise 8 — anyOf.** Future A fails after 50 ms; future B succeeds after 100 ms. How does `anyOf` complete? How must the design change to pick the first success?

**Exercise 9 — Cancellation.** The caller cancels a future, yet the HTTP request keeps running. Which mechanisms must coordinate to stop side effects and release resources?

### Suggested Answers

- **Exercise 1:** `exceptionally` fits because it replaces errors with cache while preserving successful results. The handler should fall back only for permitted error categories.
- **Exercise 2:** `whenComplete`. The callback must be short and never throw; if upstream succeeds and the observer throws, the dependent stage can become exceptional.
- **Exercise 3:** `handle`, because it receives both `value` and `error` and produces a new `UserResult` type.
- **Exercise 4:** Functions in `thenApply` and `thenCompose` do not run when upstream is exceptional; C remains exceptional with the propagated error.
- **Exercise 5:** Log `SQLException` or the domain cause after unwrapping `CompletionException`. The wrapper only describes asynchronous completion mechanics and obscures the root failure type.
- **Exercise 6:** The dependent future completes exceptionally with the error from the `whenComplete` callback because upstream previously succeeded.
- **Exercise 7:** Call `handle` on each future to produce `Outcome<Profile>` and `Outcome<Orders>`, then run `allOf` over both outcome futures and build the dashboard.
- **Exercise 8:** `anyOf` can complete exceptionally as soon as A fails first. To obtain the first success, prevent errors from winning and count/detect when all branches fail.
- **Exercise 9:** Use the HTTP client's cancellation API, cancellation tokens/deadlines, retain execution `Future`s if worker interruption is needed, and ensure resource cleanup. Calling `cancel` on `CompletableFuture` alone does not guarantee stopping I/O.

## 18. Summary

`CompletableFuture` propagates errors through dependencies via exceptional completion states. Stages that process normal values are skipped when upstream fails; errors continue propagating to dependent stages until a handler transforms or recovers them.

In **DATAFLOW_PROGRAMMING**, use `exceptionally` for conditional fallbacks, `handle` to turn both success and failure into a new outcome, and `whenComplete` to observe while keeping the original outcome. Preserve causes and context, never swallow cancellation, never use fallbacks to hide data corruption, and understand per-branch errors in `allOf`/`anyOf`. Place recovery at boundaries with sufficient context, test success/failure/cancel/timeout paths, and keep observation callbacks short and safe so the graph preserves its semantics.
