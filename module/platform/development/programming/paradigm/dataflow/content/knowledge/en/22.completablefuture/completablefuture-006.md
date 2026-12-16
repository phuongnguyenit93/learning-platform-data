# Branching Processing and Synchronizing Multiple Results with allOf

## Lesson Objectives

In **Dataflow Programming**, a processing step often requires multiple independent tasks before producing a final outcome. For example, upon receiving an order, a system can concurrently check inventory, retrieve current prices, and load the customer profile. This is the **fan-out** pattern: a single input spawns multiple processing branches. Once the branches finish, the system combines their results into a single decision or shared output; that is **fan-in**.

Java's `CompletableFuture` provides `allOf` to create a completion barrier over multiple futures. This barrier completes when all input futures have completed. It is useful for synchronizing independent branches, though it neither collects each branch's value automatically nor cancels remaining branches when one fails.

After this lesson, learners will be able to:

- Design fan-out/fan-in from a single input into multiple independent branches.
- Create asynchronous branches using `thenApplyAsync` and `thenComposeAsync`.
- Use `allOf` to wait for multiple `CompletableFuture` instances to complete.
- Retrieve each branch's result after the completion barrier without blocking threads prematurely.
- Distinguish `allOf` from `anyOf` and understand each method's limitations.
- Choose fail-fast, wait-all, or collect-all-outcomes according to business requirements.
- Handle partial failures, exception propagation, and cancellation.
- Bound active branches to avoid creating too many futures simultaneously.
- Preserve input order when branches finish out of order.
- Protect side effects with idempotency, transactions, or outbox patterns.
- Test fan-out/fan-in across success, failure, timeout, and cancellation scenarios.

## 1. Fan-Out and Fan-In in Dataflow

A graph can split work into multiple branches upon receiving a record:

~~~mermaid
flowchart TD
    I["Order request"] --> F["Fan-out"]
    F --> S["Check stock"]
    F --> P["Load price"]
    F --> C["Load customer"]
    S --> A["allOf barrier"]
    P --> A
    C --> A
    A --> M["Combine results"]
    M --> O["Order decision"]
~~~

The stock, price, and customer branches can run independently because they all read the order request without waiting on one another's results. Once all complete, the combine step has sufficient data to accept or reject the order.

### When Should You Branch?

Fan-out fits when:

- Operations do not depend on one another's results.
- They can run concurrently across different executors or services.
- Every branch's result is needed by a downstream step.
- Each branch has its own timeouts, error policies, and resources.

Do not branch solely to increase the number of futures. If branch B requires branch A's result, chain the dependency using `thenCompose` rather than launching concurrently and waiting.

### Fan-Out Does Not Mean Parallel Execution

`CompletableFuture` describes dependencies and completion. Whether true parallel execution occurs depends on how tasks are created, executors, and available resources. If branches share a single thread or invoke synchronous functions sequentially, the graph may still execute sequentially.

Methods with the `Async` suffix allow callbacks to execute via an executor; without an explicit executor, many `Async` methods default to `ForkJoinPool.commonPool()`. For blocking I/O, consider a dedicated executor so common pool workers are not tied up.

## 2. CompletableFuture and the Completion Barrier

`allOf` accepts multiple `CompletableFuture` instances and returns a `CompletableFuture<Void>`:

~~~java
CompletableFuture<Void> all =
    CompletableFuture.allOf(first, second, third);
~~~

The barrier completes when all supplied futures have completed. If at least one future completes exceptionally, the `allOf` future also completes exceptionally after the input futures settle.

Key points:

- `allOf` does not return a `List` or array of results.
- `allOf` does not convert futures into a future containing a value collection.
- `allOf` does not automatically cancel other input futures when one fails.
- `allOf` does not bound the number of tasks or futures created.
- `allOf` given an empty array returns a normally completed future.

### Retrieving Results After allOf

Keep references to each future. Once the barrier completes normally, read the value from each future:

~~~java
CompletableFuture<String> name = ...;
CompletableFuture<Integer> age = ...;

CompletableFuture<Void> barrier =
    CompletableFuture.allOf(name, age);

CompletableFuture<String> summary = barrier.thenApply(ignored ->
    name.join() + " is " + age.join()
);
~~~

Here `join` is called inside a continuation only after the barrier completes normally, so the input futures already hold results. Avoid calling `join` immediately after creating futures without a barrier or dependency guaranteeing completion; doing so blocks threads.

### allOf and anyOf

| Method | When does it complete? | Result |
|---|---|---|
| `allOf` | All input futures have completed | `CompletableFuture<Void>` |
| `anyOf` | The first input future completes | `CompletableFuture<Object>` |

`allOf` fits when all results are required. `anyOf` fits racing between multiple sources or replicas when only the first result is needed. `anyOf` does not automatically cancel losing futures; if they are no longer needed, the application must supply its own cancellation policy.

## 3. Creating Asynchronous Branches

A branch typically starts from a shared input and executes an independent operation.

~~~java
CompletableFuture<Inventory> inventoryFuture =
    CompletableFuture.completedFuture(order)
        .thenComposeAsync(
            value -> inventoryClient.check(value.sku()),
            ioExecutor
        );
~~~

`thenComposeAsync` fits when the callback returns another `CompletionStage` and nested dependencies must be flattened. If the callback only transforms a value synchronously, use `thenApply` or `thenApplyAsync`.

### thenApply and thenCompose

~~~java
CompletableFuture<String> a =
    CompletableFuture.completedFuture("order-1");

CompletableFuture<Integer> length =
    a.thenApply(String::length);
~~~

`thenApply` maps `T` to `U`. If the callback returns `CompletableFuture<U>`, the result is `CompletableFuture<CompletableFuture<U>>`.

~~~java
CompletableFuture<Customer> customer =
    a.thenCompose(id -> customerClient.find(id));
~~~

`thenCompose` flattens the inner `CompletionStage` into a single dependent stage.

### Launching Branches from the Same Input

~~~mermaid
flowchart TD
    I["Order"] --> S["stockFuture"]
    I --> P["priceFuture"]
    I --> C["customerFuture"]
    S --> A["allOf"]
    P --> A
    C --> A
~~~

Futures can be created independently from the same input. Once all are created, use `allOf` to form a barrier.

### Choosing an Executor

| Workload | Typical suitable executor |
|---|---|
| CPU-bound computation | Pool with worker count near CPU capacity |
| Blocking I/O | Dedicated executor with thread/concurrency limits |
| Non-blocking I/O | Event loop or client/runtime-managed executor |
| Lightweight callback | Non-`Async` continuation may suffice if execution thread fits |

Do not treat `ForkJoinPool.commonPool()` as an unlimited thread pool. Blocking callbacks can occupy workers shared with unrelated tasks.

## 4. Combining Results After allOf

`allOf` only signals that the branches have finished. The application must retain individual futures and decide how to extract values.

~~~java
CompletableFuture<Quote> quote =
    CompletableFuture.allOf(stockFuture, priceFuture, customerFuture)
        .thenApply(ignored -> new Quote(
            stockFuture.join(),
            priceFuture.join(),
            customerFuture.join()
        ));
~~~

When the barrier completes normally, joining each branch reads ready results. If the barrier completes exceptionally, the trailing `thenApply` does not execute; the error propagates to `quote`.

### Preserving Input Order

When dealing with a list of many futures, retain the list in input order:

~~~java
List<CompletableFuture<Result>> futures = requests.stream()
    .map(this::startAsync)
    .toList();

CompletableFuture<Void> barrier =
    CompletableFuture.allOf(futures.toArray(CompletableFuture[]::new));

CompletableFuture<List<Result>> results = barrier.thenApply(ignored ->
    futures.stream().map(CompletableFuture::join).toList()
);
~~~

The resulting list preserves the order of the initial future list, independent of completion order. Note that this snippet is suitable only when the number of requests is small and bounded; creating millions of futures simultaneously still places heavy pressure on memory and downstream systems.

### allOf Is Not a Collector

You cannot write:

~~~java
CompletableFuture<List<Result>> results =
    CompletableFuture.allOf(futures);
~~~

because `allOf` returns `CompletableFuture<Void>`. You must map each future manually after the barrier or convert each future into one holding an outcome and collect them.

## 5. Error Propagation and Fail-Fast Behavior

If an input future completes exceptionally, `allOf` completes exceptionally. Other branches may still keep running; `allOf` does not cancel them automatically.

~~~mermaid
flowchart TD
    I["Input"] --> A["Branch A: success"]
    I --> B["Branch B: failure"]
    I --> C["Branch C: still running"]
    A --> W["allOf"]
    B --> W
    C --> W
    W --> E["Exceptional completion after inputs settle"]
~~~

### What Happens After Failure?

- The aggregate result does not complete normally.
- The `thenApply` continuation attached after `allOf` does not run.
- Remaining branch futures are not automatically cancelled.
- Side effects already committed in successful branches do not roll back automatically.
- Callers must classify the error and decide whether to retry, cancel siblings, write to a DLQ, or compensate.

### allOf Is Wait-All, Not Fail-Fast Cancellation

`allOf` completes once every input future completes. If one branch fails early while another takes a long time, the barrier still waits for the remaining branch to settle. If fail-fast behavior is needed, a supervisor must observe each branch, emit cancellation signals to siblings, and require operations to support cancellation.

Even when a supervisor requests cancellation, `CompletableFuture.cancel(true)` does not guarantee stopping underlying computation or I/O. Tokens, timeouts, or client cancellation APIs are required.

### Handling Errors After the Barrier

~~~java
CompletableFuture<Quote> quote =
    CompletableFuture.allOf(stockFuture, priceFuture, customerFuture)
        .thenApply(ignored -> combine(
            stockFuture.join(),
            priceFuture.join(),
            customerFuture.join()
        ))
        .whenComplete((value, error) -> {
            if (error != null) {
                logFailure(unwrap(error));
            }
        });
~~~

`whenComplete` suits observing outcomes or logging. It is not a recovery operator; if upstream fails, the downstream future retains the failure when the observation callback finishes normally. If the callback itself throws an error, that error can also affect the downstream stage.

### Unwrapping CompletionException

`join` and many continuations wrap underlying errors in `CompletionException`. When classifying errors, walk the cause chain:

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

Do not classify solely on `CompletionException`; inspect the root cause and dependency error codes.

## 6. Collecting All Outcomes on Partial Failure

Some graphs do not want to abort immediately when one branch fails. For instance, a report might need results from healthy services while explicitly recording which services failed. In that case, transform each future into a future that always completes normally with an `Outcome`.

~~~java
sealed interface Outcome<T> permits Success, Failure {}

record Success<T>(T value) implements Outcome<T> {}

record Failure<T>(Throwable error) implements Outcome<T> {}

static <T> CompletableFuture<Outcome<T>> capture(
        CompletableFuture<T> future) {
    return future.handle((value, error) ->
        error == null
            ? new Success<T>(value)
            : new Failure<T>(unwrap(error))
    );
}
~~~

Then:

~~~java
CompletableFuture<Outcome<Inventory>> inventoryOutcome =
    capture(inventoryFuture);
CompletableFuture<Outcome<Price>> priceOutcome =
    capture(priceFuture);
CompletableFuture<Outcome<Customer>> customerOutcome =
    capture(customerFuture);

CompletableFuture<Void> barrier = CompletableFuture.allOf(
    inventoryOutcome, priceOutcome, customerOutcome
);

CompletableFuture<Report> report = barrier.thenApply(ignored ->
    new Report(
        inventoryOutcome.join(),
        priceOutcome.join(),
        customerOutcome.join()
    )
);
~~~

Because `capture` maps success/failure into an `Outcome` value, outcome futures complete normally even if the original branch fails. `allOf` then acts as a barrier waiting for all outcomes; `Report` can represent partial success.

### When Is Collect-All Appropriate?

- Reports needing to display both results and errors per dependency.
- Best-effort branches that do not determine overall output validity.
- Waiting for all branches to settle for cleanup or complete audit logging.
- When clear policies exist for missing or stale data.

Do not use collect-all to mask mandatory failures. If the stock check fails, an order cannot be deemed eligible solely because pricing and customer lookups succeeded.

### Wait-All Can Increase Latency

Barrier completion time is typically governed by the slowest branch:

\[
T_{fan\text{-}in} \approx \max(T_1, T_2, \ldots, T_n)
\]

If one branch exhibits high tail latency, the entire fan-in step slows down. Set per-branch timeouts/deadlines and an overall deadline, while defining whether a timeout counts as failure, fallback, or partial result.

## 7. Java 17 Example: Evaluating an Order Across Three Branches

The example spawns three independent branches: checking inventory, retrieving pricing, and loading the customer profile. `allOf` waits for all three branches before creating `OrderDecision`.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

record OrderRequest(
    String orderId,
    String sku,
    int quantity,
    String customerId
) {}

record Inventory(boolean available, int availableQuantity) {}

record Price(long unitPriceCents, String currency) {}

record Customer(String id, String tier) {}

record OrderDecision(
    String orderId,
    boolean accepted,
    String customerTier,
    long totalCents,
    String reason
) {}

interface InventoryClient {
    CompletableFuture<Inventory> check(String sku, int quantity);
}

interface PricingClient {
    CompletableFuture<Price> currentPrice(String sku);
}

interface CustomerClient {
    CompletableFuture<Customer> find(String customerId);
}

public class AllOfOrderExample {
    static CompletableFuture<OrderDecision> evaluate(
            OrderRequest request,
            InventoryClient inventory,
            PricingClient pricing,
            CustomerClient customers,
            Executor ioExecutor) {

        CompletableFuture<Inventory> inventoryFuture =
            CompletableFuture.completedFuture(request)
                .thenComposeAsync(
                    value -> inventory.check(value.sku(), value.quantity()),
                    ioExecutor
                );

        CompletableFuture<Price> priceFuture =
            CompletableFuture.completedFuture(request)
                .thenComposeAsync(
                    value -> pricing.currentPrice(value.sku()),
                    ioExecutor
                );

        CompletableFuture<Customer> customerFuture =
            CompletableFuture.completedFuture(request)
                .thenComposeAsync(
                    value -> customers.find(value.customerId()),
                    ioExecutor
                );

        return CompletableFuture.allOf(
                inventoryFuture,
                priceFuture,
                customerFuture
            )
            .thenApply(ignored -> {
                // allOf completed normally: all branches hold results.
                Inventory stock = inventoryFuture.join();
                Price price = priceFuture.join();
                Customer customer = customerFuture.join();

                boolean accepted =
                    stock.available()
                    && stock.availableQuantity() >= request.quantity();

                long total = Math.multiplyExact(
                    price.unitPriceCents(), request.quantity()
                );

                String reason = accepted
                    ? "Stock available"
                    : "Insufficient stock";

                return new OrderDecision(
                    request.orderId(),
                    accepted,
                    customer.tier(),
                    total,
                    reason
                );
            });
    }

    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while (current instanceof CompletionException
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
~~~

### Reading the Graph

~~~mermaid
flowchart TD
    R["OrderRequest"] --> I["inventory.check"]
    R --> P["pricing.currentPrice"]
    R --> C["customers.find"]
    I --> A["CompletableFuture.allOf"]
    P --> A
    C --> A
    A --> J["join completed values"]
    J --> D["OrderDecision"]
~~~

All three branches consume `request` without depending on one another's results. `thenComposeAsync` connects each client call into the graph; `allOf` acts as the barrier; `thenApply` combines the results.

### Assumptions and Limits

- Clients return `CompletableFuture` and must have appropriate timeouts.
- The executor is injected so callers manage its lifecycle and capacity.
- `allOf` does not limit concurrency if requests are created for millions of orders simultaneously.
- If any client future fails, the decision future fails; remaining branches are not cancelled automatically.
- The example does not reserve stock or commit the order; it only illustrates reading data to make a decision.
- Price currency must be checked for compatibility with order currency in a real system.
- Order-writing sinks need idempotency and transactions/outbox if multiple side effects occur.

## 8. Bounding the Number of Active Branches

`allOf` is not a concurrency limiter. Creating one future per record from an unbounded stream and passing them to `allOf` can spawn millions of futures and keep millions of requests pending.

### Why Is Unbounded Fan-Out Dangerous?

- Downstream request queues grow continuously.
- Connection pools are exhausted.
- Heap retains requests, futures, and callbacks.
- Tail latency spikes.
- Retries amplify load when dependencies slow down.
- `allOf` completes only after the slowest branch; huge future lists keep completion barriers alive for a long time.

### Bounding via Batches

For large finite sets, split into batches:

~~~text
for each batch of at most N requests:
  start futures for this batch
  await allOf(batch)
  collect results
  release references
  continue with next batch
~~~

Batching limits simultaneous futures and concurrent requests. It can introduce pauses between batches; if continuous throughput is needed, use a bounded work queue and worker pool.

### Bounding via Semaphore

A `Semaphore` can cap concurrent operations:

~~~java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(50);
~~~

Tasks acquire a permit before calling a dependency and release it in `finally`. Blocking acquire calls on an event loop or tiny thread pool can cause starvation; pick an appropriate executor or use an async limiter.

### Bounded Executor

A `ThreadPoolExecutor` with a bounded work queue limits queued tasks. Define a `RejectedExecutionHandler`; never let rejections go ignored or silently drop records.

### Choosing Limits from Dependency Capacity

If an API permits only 100 concurrent requests, fan-out should not spawn 10,000 in-flight requests. Limits must align with connection pools, rate limits, deadlines, and retry budgets.

## 9. Timeouts, Cancellation, and Partial Completion

### Timeout on the Aggregate Future

~~~java
import java.util.concurrent.TimeUnit;

CompletableFuture<Void> barrier =
    CompletableFuture.allOf(a, b, c)
        .orTimeout(2, TimeUnit.SECONDS);
~~~

`orTimeout` completes the target future exceptionally if a timeout occurs prior to completion. It does not guarantee cancelling `a`, `b`, `c`, or underlying I/O.

Set per-dependency deadlines as well as an overall deadline. When the overall deadline expires, a supervisor can propagate cancellation tokens to branches; each client must support timeouts/cancellation to actually stop I/O.

### Cancellation Does Not Propagate as Expected

`CompletableFuture.cancel(true)` completes the future with `CancellationException`. Passing `true` does not guarantee interrupting the running thread. Dependent futures may complete exceptionally, yet underlying operations require their own cancellation mechanisms.

A branch that already committed a side effect cannot be rolled back merely by cancelling. Use idempotency, transactions, or compensating actions.

### One Branch Fails, Others Keep Running

Pick a clear policy:

| Policy | Behavior | Suitable when |
|---|---|---|
| Wait-all | Wait for all branches to settle before reporting failure | Full cleanup and diagnostics are required |
| Cancel-siblings | On terminal failure, signal other branches to stop | Results are useless if any branch is missing |
| Collect outcomes | Map each branch into `Success`/`Failure` | Partial results are acceptable |
| Best-effort | Certain branch failures still permit output | Auxiliary notifications/analytics |
| Durable handoff | Write to outbox so each branch retries independently | Independent sinks needing separate recovery |

### Avoiding Uncontrolled Partial Commits

Suppose inventory reservation succeeds yet payment authorization fails. Retrying the whole graph could reserve stock again. Use per-operation idempotency keys, transactions if shared resources support them, or sagas with compensating actions to release the reservation when payment fails.

## 10. Exception Handling in Multi-Branch Graphs

| Method | Role | Notes |
|---|---|---|
| `exceptionally` | Convert error into fallback value | After recovery, downstream stages see success |
| `handle` | Process both success and failure, return new result | Ideal for producing `Outcome` |
| `whenComplete` | Observe success/failure | Usually for logging/metrics, not recovery |
| `exceptionallyCompose` | Recover with another `CompletionStage` | Available since Java 12 |
| `allOf` | Barrier waiting on multiple futures | Does not collect results |

### Fallbacks Can Mask Errors

~~~java
CompletableFuture<Price> price =
    pricing.currentPrice(sku)
        .exceptionally(error -> cachedPrice(sku));
~~~

If the fallback is a cached price, the graph can proceed. However, attach metadata indicating the price is stale/fallback and enforce cache age limits. Avoid returning arbitrary default prices just to force normal future completion.

### handle to Produce Outcomes

~~~java
CompletableFuture<Outcome<Price>> outcome =
    pricing.currentPrice(sku)
        .handle((value, error) ->
            error == null
                ? new Success<Price>(value)
                : new Failure<Price>(unwrap(error))
        );
~~~

`Outcome` preserves the distinction between success and failure so the fan-in step can decide what to do. Avoid using `null` to represent errors, as `null` can be mistaken for valid data or cause downstream `NullPointerException`.

## 11. Ordering and Result Consistency

Branches do not finish in launch order. `allOf` only waits for all of them; it imposes no ordering on side effects or results.

### Result Order

If futures are stored in a list in request order, collecting by iterating that list after the barrier preserves input order. Do not append results to a shared mutable list in callback completion order if input order matters.

### Side-Effect Order

If two branches write to databases or publish messages, commit order depends on timing and transactions. `allOf` does not guarantee branch A commits before branch B.

If a business ordering requirement exists, chain dependencies using `thenCompose` or an explicit transaction/coordinator.

### Snapshot Consistency

Three branches read stock, price, and customer at three different moments. `allOf` does not create a unified transactional snapshot. If business rules require data from the same version or point in time, use version tokens, snapshot reads, transactions, or freshness checks before combining.

### Duplicates and Idempotency

A branch may succeed while its response gets lost and is retried. Each side effect needs a stable idempotency key. Do not reuse one shared idempotency key across distinct side-effect types; derive keys from event ID plus operation name.

## 12. Java 17: Collecting All Outcomes Instead of Failing the Whole Group

The example below models three independent lookups. Each future is mapped into an `Outcome` so `allOf` can wait for all of them without one failure hiding information from the remaining branches.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

sealed interface Outcome<T> permits Success, Failure {}

record Success<T>(T value) implements Outcome<T> {}

record Failure<T>(Throwable error) implements Outcome<T> {}

record BranchReport(
    Outcome<String> inventory,
    Outcome<String> pricing,
    Outcome<String> customer
) {}

public class CollectAllOutcomesExample {
    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while (current instanceof CompletionException
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    static <T> CompletableFuture<Outcome<T>> capture(
            CompletableFuture<T> source) {
        return source.handle((value, error) ->
            error == null
                ? new Success<T>(value)
                : new Failure<T>(unwrap(error))
        );
    }

    static CompletableFuture<BranchReport> collect(
            CompletableFuture<String> inventory,
            CompletableFuture<String> pricing,
            CompletableFuture<String> customer) {

        CompletableFuture<Outcome<String>> inventoryResult = capture(inventory);
        CompletableFuture<Outcome<String>> pricingResult = capture(pricing);
        CompletableFuture<Outcome<String>> customerResult = capture(customer);

        return CompletableFuture.allOf(
                inventoryResult,
                pricingResult,
                customerResult
            )
            .thenApply(ignored -> new BranchReport(
                inventoryResult.join(),
                pricingResult.join(),
                customerResult.join()
            ));
    }
}
~~~

### Explanation

- `capture` maps exceptional completions into `Failure`.
- Each outcome future therefore completes normally with `Success` or `Failure`.
- `allOf` waits for all outcomes.
- `join` after the barrier reads already-completed outcomes.
- `BranchReport` preserves per-branch success/failure details for business policy decisions.

This is collect-all, not fail-fast. If one branch hangs forever, the report will also wait forever without timeouts/deadlines.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Expecting `allOf` to return a list of results | Cannot retrieve branch values | Keep individual futures and collect after barrier |
| Calling `join` right after creating futures | Unintentional thread blocking | Use continuations and barriers |
| Using `allOf` for sequential dependencies | Complex graph and potential ordering bugs | Use `thenCompose` |
| Assuming one failing branch cancels siblings | Other branches keep running/committing | Explicit cancellation policies and tokens |
| Assuming `allOf` is fail-fast | Barrier waits for every input to settle | Use a supervisor if fail-fast is needed |
| Using `exceptionally` fallbacks indiscriminately | Masks errors and fabricates data | Track freshness/provenance in fallbacks |
| Spawning millions of futures at once | Exhausts heap, connections, and downstream | Bounded executors, batching, or semaphores |
| Using common pool for blocking I/O | Starves unrelated tasks | Dedicated bounded executor |
| Collecting results in completion order | Scrambled output order | Keep input list and collect by list order |
| Retrying all branches after partial commit | Duplicate side effects | Idempotency, transactions, or sagas |
| Assuming `allOf` yields a consistent snapshot | Branches read different versions | Snapshot/version contracts |
| Omitting timeouts | One hung branch stalls the barrier forever | Per-branch and graph-wide deadlines |

## 14. Practice Exercises

### Exercise 1 — Designing Fan-Out

A payment request must check fraud, fetch exchange rates, and load the merchant profile. Draw the fan-out/fan-in graph, identify independent branches, and list data needed to combine.

### Exercise 2 — allOf Does Not Collect Results

You have three futures returning `String`, `Integer`, and `Customer`. Write an `allOf` barrier and construct a `Summary` containing all three results. Explain why you must retain references to each future.

### Exercise 3 — allOf and anyOf

A service has three replicas and only needs the first successful result. Is `anyOf` sufficient? Analyze the case where the first future completes exceptionally and how to keep waiting for another replica.

### Exercise 4 — Partial Failure

Stock check succeeds, pricing fails, and customer lookup is still running. Design a collect-all outcome to write a complete report; specify when partial results must not be accepted.

### Exercise 5 — Bounding Fan-Out

A batch has 100,000 records, and each record spawns three API futures. Propose a batch size or concurrency limit, and explain how to react when the executor rejects tasks.

### Exercise 6 — Cancellation

One branch fails terminally after another branch has already committed a reservation. Design cancellation and compensating actions to avoid holding unnecessary reservations.

### Exercise 7 — Timeouts

Three branches have timeouts of 200 ms, 500 ms, and 2 seconds; the overall deadline is 1 second. Determine when the fan-in result can complete and the policy for the third branch.

### Exercise 8 — Testing

Write tests for: all branches succeed, one branch fails, multiple branches fail, one branch times out, cancelling the aggregate, partial commits, and preserving input order in results.

### Checklist Before Using allOf

- Are the branches genuinely independent?
- Are futures executed on executors appropriate for CPU/I/O?
- Is `allOf` used strictly as a completion barrier rather than mistaken for a result collector?
- Are references to each future retained to read results after the barrier?
- Is the policy wait-all, fail-fast, or collect-all outcomes?
- If one branch fails, should siblings be cancelled and do operations support cancellation?
- Do both branches and the whole graph have deadlines/timeouts?
- Are in-flight futures/requests bounded?
- Must results preserve input order or snapshot versions?
- Do side effects have idempotency or transactions/outbox?
- Are partial successes represented explicitly rather than with arbitrary `null`/fallbacks?
- Do metrics track branch latency, failures, timeouts, and fan-in wait time?

`allOf` expresses fan-in in a `CompletableFuture` graph via a completion barrier waiting for all launched branches to finish. Applications still must retain individual futures to collect results, decide how errors are handled, and manage cancellation. With bounded fan-out, clear deadlines, idempotent side effects, and explicit partial-failure policies, this model combines multiple asynchronous tasks while preserving dataflow contracts.
