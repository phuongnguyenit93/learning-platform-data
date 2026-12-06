# Chaining Dependent Stages with `CompletableFuture`

## 1. Why Chain Dependent Stages?

In a data processing pipeline, many operations can begin only after an earlier stage produces its output. For example, a system receives an order event ID and then:

1. Reads the event by `eventId`.
2. Normalizes the event data.
3. Uses the extracted `customerId` to load customer details.
4. Joins the customer data onto the normalized event.
5. Writes the result to the data store and returns a receipt.

Step 3 **depends on the result of steps 1–2**; step 5 **depends on the result of steps 3–4**. With sequential synchronous calls, a single thread must wait for each I/O operation to finish. `CompletableFuture` expresses these dependencies using *completion stages*: each downstream stage is triggered only when its required inputs are ready, while the calling thread remains free to do other work.

This lesson belongs to the **Java Async** chapter of the **DATA_PROCESSING** module. We focus on coordinating Java Collections, the Stream API, and I/O stages when designing pipelines for normalization, transformation, joining, and aggregation, while identifying failure, load, and state issues that arise in asynchronous processing.

```mermaid
flowchart LR
    A["readEventAsync(eventId)"] --> B["thenApply: normalize"]
    B --> C["thenCompose: load customer by customerId"]
    C --> D["thenApply: join data"]
    D --> E["thenCompose: write result"]
    E --> F["CompletableFuture<SaveResult>"]
```

Key point: **asynchronous does not mean every step runs in parallel**. With data dependencies like the diagram above, logical order is still enforced; the main benefit is avoiding blocking the calling thread while waiting for each step.

## 2. The `CompletableFuture<T>` Model and Composition Operators

`CompletableFuture<T>` represents a computation that may complete in the future with a value of type `T`, or complete exceptionally. A composition method normally **returns a new future**; calling the composition method does not block waiting for the task to complete.

| Method | Function Passed | Resulting Future | When to Use |
| --- | --- | --- | --- |
| `thenApply(fn)` | `T -> U` | `CompletableFuture<U>` | Transform an available value: normalize, filter, compute |
| `thenCompose(fn)` | `T -> CompletionStage<U>` | `CompletableFuture<U>` | Previous result determines the **next asynchronous task** |
| `thenAccept(consumer)` | `T -> void` | `CompletableFuture<Void>` | Perform a side effect once the value is available |
| `thenRun(action)` | `() -> void` | `CompletableFuture<Void>` | Run a follow-up action that does not need the previous value |
| `thenCombine(other, fn)` | `(T, U) -> R` | `CompletableFuture<R>` | Combine two independent branches after both complete |
| `whenComplete(action)` | `(T, Throwable) -> void` | `CompletableFuture<T>` | Observe result/error, log, or record metrics |
| `exceptionally(fn)` | `Throwable -> T` | `CompletableFuture<T>` | Recover from an error using a fallback value |

### Distinguishing `thenApply` and `thenCompose`

Suppose `fetchOrderAsync(orderId)` returns `CompletableFuture<Order>`, and `loadCustomerAsync(customerId)` returns `CompletableFuture<Customer>`.

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(orderId);

// Wrong resulting shape: future nested inside future.
CompletableFuture<CompletableFuture<Customer>> nested =
    orderFuture.thenApply(order ->
        loadCustomerAsync(order.customerId()));

// Correct: chained into a single flat dependency.
CompletableFuture<Customer> customerFuture =
    orderFuture.thenCompose(order ->
        loadCustomerAsync(order.customerId()));
```

In this example, `thenApply` simply maps the `Order` value to **a future object**; it does not unwrap the inner future. `thenCompose` accepts the new asynchronous stage and **flattens** `CompletionStage<CompletionStage<T>>` into a single future representing the final result. This works analogously to `flatMap` on value containers.

Quick rules of thumb:

- If the lambda returns a **plain value** `U`, use `thenApply`.
- If the lambda returns a **`CompletionStage<U>`** because it invokes another async API, use `thenCompose`.
- If two results **do not depend on each other**, consider `thenCombine` rather than chaining them sequentially.

## 3. Complete Example: Read → Normalize → Join → Write

The following snippet runs standalone on **Java 17+**. The methods `readEventAsync`, `loadCustomerAsync`, and `saveAsync` simulate I/O with `sleep` to make the execution flow clear; in a real application, they would call a database, HTTP service, or message broker.

```java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DependentPipeline {
    record RawEvent(String eventId, String customerId, String value) {}
    record NormalizedEvent(String eventId, String customerId, String value) {}
    record Customer(String id, String group) {}
    record EnrichedEvent(String eventId, String value, String customerGroup) {}
    record SaveResult(String eventId, boolean saved) {}

    static CompletableFuture<RawEvent> readEventAsync(
            String eventId, Executor ioExecutor) {
        return CompletableFuture.supplyAsync(() -> {
            simulateIo();
            return new RawEvent(eventId, "CUS-07", "  shipped  ");
        }, ioExecutor);
    }

    static CompletableFuture<Customer> loadCustomerAsync(
            String customerId, Executor ioExecutor) {
        return CompletableFuture.supplyAsync(() -> {
            simulateIo();
            return new Customer(customerId, "VIP");
        }, ioExecutor);
    }

    static CompletableFuture<SaveResult> saveAsync(
            EnrichedEvent event, Executor ioExecutor) {
        return CompletableFuture.supplyAsync(() -> {
            simulateIo();
            System.out.println("Saved: " + event);
            return new SaveResult(event.eventId(), true);
        }, ioExecutor);
    }

    static CompletableFuture<SaveResult> process(
            String eventId, Executor ioExecutor) {
        return readEventAsync(eventId, ioExecutor)

            // T -> U: directly normalize the read result.
            .thenApply(raw -> new NormalizedEvent(
                raw.eventId(),
                raw.customerId(),
                raw.value().trim().toUpperCase(Locale.ROOT)))

            // T -> CompletionStage<U>: customerId is known only
            // after reading and normalizing the event.
            .thenCompose(event ->
                loadCustomerAsync(event.customerId(), ioExecutor)
                    .thenApply(customer -> new EnrichedEvent(
                        event.eventId(),
                        event.value(),
                        customer.group())))

            // Writing the result is the next asynchronous I/O task.
            .thenCompose(event -> saveAsync(event, ioExecutor));
    }

    static void simulateIo() {
        try {
            Thread.sleep(80);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("I/O interrupted", error);
        }
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        try {
            CompletableFuture<SaveResult> pipeline =
                process("EV-101", ioExecutor);

            // Block only at the program boundary needing the final result.
            SaveResult result = pipeline
                .orTimeout(3, TimeUnit.SECONDS)
                .join();

            System.out.println("Result: " + result);
        } finally {
            ioExecutor.shutdown();
        }
    }
}
```

With the error-free stubs, the output will look like:

```text
Saved: EnrichedEvent[eventId=EV-101, value=SHIPPED, customerGroup=VIP]
Result: SaveResult[eventId=EV-101, saved=true]
```

Step-by-step explanation:

1. `supplyAsync(..., ioExecutor)` schedules the event read on the executor; `process` returns a future almost immediately.
2. `thenApply` constructs `NormalizedEvent` from the read data. This is a synchronous, lightweight transformation over the previous result.
3. `thenCompose` waits for the normalized event and then **starts** loading the customer using that event's `customerId`.
4. `thenApply` inside the customer-loading branch joins customer info onto the event; the result of `thenCompose` is `CompletableFuture<EnrichedEvent>`.
5. The final `thenCompose` passes the joined data to the write step and returns `CompletableFuture<SaveResult>`.
6. `join()` appears only in `main`, where the sample program actually needs the final receipt. In a web handler or async consumer, it is usually better to return the future to the caller instead of calling `join`.

If `readEventAsync` completes exceptionally, the subsequent `thenApply` and `thenCompose` lambdas will not execute along the success path; the final future will complete exceptionally unless an appropriate recovery stage is attached.

## 4. Choosing the Execution Thread: `thenCompose` vs. `thenComposeAsync`

Variants without the `Async` suffix, such as `thenApply` and `thenCompose`, may execute their lambda on the thread that completed the previous stage, or on the thread registering the stage if the result is already ready. Therefore, **never assume a specific thread** when writing callbacks.

The `Async` variants dispatch callback execution via an executor:

```java
CompletableFuture<EnrichedEvent> enriched =
    readEventAsync("EV-101", ioExecutor)
        .thenApplyAsync(raw -> normalizeEvent(raw), cpuExecutor)
        .thenComposeAsync(
            event -> loadCustomerAsync(event.customerId(), ioExecutor)
                .thenApply(customer -> enrich(event, customer)),
            ioExecutor);
```

This snippet illustrates executor selection; `normalizeEvent` and `enrich` are application-defined business methods. `thenComposeAsync` schedules the **lambda that creates the dependent stage** on the chosen executor; it does not force all inner work inside the returned future to run on that same executor.

Three practical guidelines:

- Small, non-blocking transformations (such as `trim` or tagging) typically use `thenApply`; no extra thread handoff is needed.
- Heavy CPU tasks can use `thenApplyAsync(..., cpuExecutor)` with an appropriate executor to avoid tying up I/O threads.
- Blocking I/O tasks can be placed into `supplyAsync(..., ioExecutor)` with a **resource-bounded pool**. Using an `Async` variant does not turn JDBC calls or `Thread.sleep` into non-blocking I/O; it merely offloads the wait to another thread. Omitting the executor parameter defaults async methods to `ForkJoinPool.commonPool()`, which is usually a poor default for long-running blocking I/O.

`CompletableFuture` models asynchronous coordination; true non-blocking behavior depends on the underlying APIs.

## 5. Dependent Stages and Independent Branches

A single pipeline can contain both forms of relationships:

- **Sequential due to data dependency:** must load the event before knowing `customerId` to load the customer; use `thenCompose`.
- **Parallel after common data is available:** once the event is ready, loading customer details and checking inventory do not depend on each other; launch both and combine with `thenCombine`.

```java
CompletableFuture<EnrichedEvent> enriched =
    readEventAsync(eventId, ioExecutor)
        .thenCompose(event -> {
            CompletableFuture<Customer> customerFuture =
                loadCustomerAsync(event.customerId(), ioExecutor);

            CompletableFuture<Inventory> inventoryFuture =
                loadInventoryAsync(event.eventId(), ioExecutor);

            return customerFuture.thenCombine(
                inventoryFuture,
                (customer, inventory) ->
                    enrich(event, customer, inventory));
        });
```

`Inventory`, `loadInventoryAsync`, and `enrich` in this example represent application-specific types and business functions. Note that both futures are created **before** calling `thenCombine`, allowing the two branches to proceed concurrently if the executor and backing services have capacity.

When you have many futures of the same type, `CompletableFuture.allOf(f1, f2, ...)` creates a completion barrier returning `CompletableFuture<Void>`. After the barrier completes normally, each future's value can be read via `join()`. `allOf` does **not** automatically gather values into a `List<T>`; a separate collection step is required. If any branch completes exceptionally, the `allOf` future also completes exceptionally.

At high volume, do not launch hundreds of thousands of I/O futures simultaneously just because `allOf` exists. Pipelines must bound in-flight tasks—for instance via fixed-size batches or a semaphore—to avoid exhausting pools, connections, and memory.

## 6. Error Handling in Dependent Chains

Errors can occur during reading, transformation, customer lookup, or writing. The final future can complete normally or exceptionally.

### Observing Errors Without Altering Outcome Semantics

```java
CompletableFuture<SaveResult> observed =
    process("EV-101", ioExecutor)
        .whenComplete((result, error) -> {
            if (error != null) {
                System.err.println("Pipeline failed: " + error);
            } else {
                System.out.println("Saved " + result.eventId());
            }
        });
```

`whenComplete` is suited for logging, metrics, and releasing tracking state. It is **not** a recovery mechanism: if an earlier step failed, the returned future generally still fails. If the `whenComplete` callback itself throws an exception, how the failure surfaces depends on the prior state; keep observation callbacks simple and safe.

### Intentional Recovery

```java
CompletableFuture<Customer> customer =
    loadCustomerAsync(customerId, ioExecutor)
        .exceptionally(error ->
            new Customer(customerId, "UNKNOWN"));
```

`exceptionally` converts an error into a fallback value of the same type. Use it only when business rules permit, such as accepting an unknown customer label. **Do not** attach a `saved=true` fallback on a write error, as that misleads downstream into thinking data was persisted.

To handle both success and error outcomes and return a new type/value, use `handle((value, error) -> ...)`. If recovery must call another asynchronous service, use `exceptionallyCompose` (Java 12+).

At a synchronous boundary, `join()` throws `CompletionException` when a future fails (or `CancellationException` if cancelled); `get()` declares checked `ExecutionException` and `InterruptedException`. When logging and classifying failures, inspect the underlying cause rather than relying solely on the wrapper class.

### Timeouts and Retries

```java
CompletableFuture<SaveResult> bounded =
    process("EV-101", ioExecutor)
        .orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` (Java 9+) completes **the target future itself** exceptionally with `TimeoutException` if it does not finish before the deadline. It does not guarantee that running I/O work will stop automatically. `completeOnTimeout(fallback, timeout, unit)` likewise completes that future, but with a fallback value; use it only when the fallback carries valid business semantics.

When retrying, classify transient errors (connection drops, rate limits), bound retry attempts, apply backoff, and track attempt counts. If the write stage has side effects, use an **idempotency key** (such as `eventId`) so retries do not create duplicate records. Future timeouts do not replace timeouts on JDBC/HTTP clients.

## 7. Common Design Mistakes

| Error-Prone Practice | Consequence | Resolution |
| --- | --- | --- |
| `thenApply(x -> callAsync(x))` when expecting the result of `callAsync` | Produces `CompletableFuture<CompletableFuture<T>>` | Use `thenCompose` to flatten |
| Calling `join()`/`get()` inside a stage lambda | Blocks executor thread, risking stalls or deadlock on small pools | Return the future from the lambda and chain with `thenCompose` |
| Chaining `thenCompose` sequentially for two actually independent tasks | Loses concurrency | Launch both futures first, then `thenCombine`/`allOf` |
| Using `thenApplyAsync` for every tiny transformation | Adds task-switching overhead, lowers throughput | Switch executors only when CPU/resource isolation warrants it |
| Swallowing write errors with `exceptionally(x -> success)` | False success reporting, hard reconciliation | Recover only per business contract; propagate failures when needed |
| Omitting concurrency bounds or I/O timeouts | Connection exhaustion, growing queues, cascading failures | Bounded pools, backpressure, I/O-layer timeouts |
| Assuming `cancel(true)` always interrupts underlying I/O | Work may continue after future cancellation | Configure cancel/timeout in underlying APIs, keep operations idempotent |

For data shared across callbacks, prefer records or immutable objects. Avoid concurrent writes to a shared `ArrayList` or `HashMap` without proper synchronization; `CompletableFuture` does not automatically make those collections thread-safe.

## 8. Verifying the Pipeline in Critical Scenarios

When testing a pipeline, verify more than just the happy path:

1. **Correct dependency order:** `loadCustomerAsync` is invoked only after `customerId` is read; `saveAsync` runs only after data is joined.
2. **Correct transformation:** input `"  shipped  "` produces `"SHIPPED"`, and the joined result preserves `eventId`.
3. **Read failure:** if the reader completes exceptionally, no write occurs.
4. **Customer lookup failure:** the result future must fail or use an explicit intentional fallback; never silently drop the event.
5. **Write error/timeout:** never emit a false success receipt; verify retry behavior and idempotency keys.
6. **High load:** bound in-flight futures, connection counts, and queue depths; observe latency, throughput, and timeout rates.

For practice, extend `process` with two independent branches: loading customer details and loading the product list after reading the order. Use `thenCombine` to build the joined record, followed by `thenCompose` to save it; add a scenario where one branch fails and prove the write step does not run. For batch processing, apply concurrency limits before calling `allOf`.

**Conclusion:** `thenApply` transforms an already available value; `thenCompose` chains a new asynchronous computation whose input depends on the previous stage; `thenCombine` merges two branches that can execute independently. Combining these operators with proper executor control, error handling, timeouts, and load limits yields readable, scalable, and verifiable data pipelines.
