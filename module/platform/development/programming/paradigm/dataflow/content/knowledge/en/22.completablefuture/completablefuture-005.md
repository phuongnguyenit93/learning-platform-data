# Combining Two Independent Branches with thenCombine

In a dataflow graph, multiple computations can run independently once their required inputs are ready. A downstream step needs to run only after receiving results from all of those branches. This is the **fan-out and fan-in** pattern: a workflow splits into parallel computations, then merges their results.

In Java, `CompletableFuture` represents a result that will be available in the future. The `thenCombine` method combines two existing `CompletableFuture` instances: when both complete normally, a function taking both values produces a new result. The `thenCombineAsync` method has the same data semantics but submits the combining function to the asynchronous execution facility; the overload taking an `Executor` lets you choose where the combining step runs.

A classic example is generating a quote: the customer service returns the membership tier, and the catalog service returns the product price. Both independent calls can run concurrently. Once both results are ready, the discount and total amount calculation executes.

This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module. The focus is on understanding two-branch dependencies, how `thenCombine` waits for both results, choosing between synchronous and asynchronous variants, error handling, and designing testable examples.

## 1. The Fan-Out and Fan-In Problem

Suppose a service needs to generate a quote for a customer. To compute the final price, it needs two pieces of data:

- Customer details, including customer ID and membership tier.
- Product list price, including SKU and monetary amount.

These two sources are independent. There is no need to wait for the customer result before reading the price, nor to wait for the price before reading the customer. However, the discount calculation requires both.

~~~mermaid
flowchart TD
    R["Quote request"] --> C["Load customer"]
    R --> P["Load product price"]
    C --> J["Calculate quote"]
    P --> J
    J --> O["Quote result"]
~~~

This is a graph with two independent branches and a merge point. Executed sequentially, wait time can approach the sum of both calls. Executed concurrently, completion time is close to the slower branch plus combination overhead, assuming sufficient resources and negligible contention.

`thenCombine` directly expresses the dependency of the Calculate quote step: it takes two futures and produces a new future for the merged result.

## 2. CompletableFuture Represents an Asynchronous Result

A `CompletableFuture<T>` represents a computation that may complete in the future with a value of type `T` or complete exceptionally. It lets you register dependent stages before the result is present.

Example creating a future from a task:

~~~java
CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> customerService.load("C-42"),
                ioExecutor
        );
~~~

`supplyAsync` schedules a `Supplier` to compute the value. The future is returned immediately; the task may still be running. When it completes, registered dependent stages can be triggered.

A future can have multiple dependent stages. Therefore, one upstream result can feed multiple branches in a graph. This represents fan-out at the dependency level. How stages actually execute still depends on which async variants and executors are used.

## 3. Both Independent Branches Must Be Launched Separately

`thenCombine` does not create or start the two branches itself. It only combines two existing `CompletableFuture` instances.

~~~java
CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> customerService.load("C-42"),
                ioExecutor
        );

CompletableFuture<CatalogPrice> priceFuture =
        CompletableFuture.supplyAsync(
                () -> catalogService.loadPrice("SKU-7"),
                ioExecutor
        );

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombine(
                priceFuture,
                (customer, price) -> calculateQuote(customer, price)
        );
~~~

The two `supplyAsync` calls submit two independent tasks to the executor. The `thenCombine` call registers the combining dependency. When both futures complete normally, `calculateQuote` is called with the two values.

If you create the second branch inside `thenApply` of the first branch, you create a sequential dependency instead of two independent branches. Distinguish the two graph shapes clearly:

~~~mermaid
flowchart LR
    subgraph Parallel branches
      A["Start customer lookup"]
      B["Start price lookup"]
      A --> C["thenCombine"]
      B --> C
    end
~~~

When both branches require a shared upstream result, you can fan out from the root future:

~~~java
CompletableFuture<Order> orderFuture = loadOrderAsync();

CompletableFuture<BigDecimal> subtotalFuture =
        orderFuture.thenApplyAsync(Order::subtotal, computeExecutor);

CompletableFuture<BigDecimal> taxFuture =
        orderFuture.thenApplyAsync(this::calculateTax, computeExecutor);

CompletableFuture<Invoice> invoiceFuture =
        subtotalFuture.thenCombine(
                taxFuture,
                Invoice::new
        );
~~~

Here both branches are independent once `Order` is available. They cannot run before `orderFuture` completes, yet neither depends on the other's result.

## 4. Signature and Types of thenCombine

General signature:

~~~java
<U, V> CompletableFuture<V> thenCombine(
        CompletionStage<? extends U> other,
        BiFunction<? super T, ? super U, ? extends V> fn
)
~~~

Where:
- The current future supplies a value of type `T`.
- The `other` future supplies a value of type `U`.
- `BiFunction` receives the two values in order: the current future's value first, `other`'s value second.
- The function returns type `V`.
- The result is a new `CompletableFuture<V>`.

Example:

~~~java
CompletableFuture<Integer> quantity = ...;
CompletableFuture<BigDecimal> unitPrice = ...;

CompletableFuture<BigDecimal> amount =
        quantity.thenCombine(
                unitPrice,
                (count, price) ->
                        price.multiply(BigDecimal.valueOf(count))
        );
~~~

The two input types can differ. The result does not have to share a type with either input. This is why `thenCombine` fits combining independent data such as `Customer` and `CatalogPrice` into a `Quote`.

## 5. thenCombine Waits for Both Branches to Complete Normally

The combining function is invoked only after both input stages complete normally. One branch completing is not sufficient to produce the result.

Example:
- `customerFuture` completes first: `quoteFuture` still waits for `priceFuture`.
- `priceFuture` completes first: `quoteFuture` still waits for `customerFuture`.
- Both complete: the `BiFunction` is called and its result completes `quoteFuture`.

~~~mermaid
sequenceDiagram
    participant C as Customer future
    participant P as Price future
    participant J as thenCombine
    C->>J: complete(Customer)
    Note over J: Still waiting for Price
    P->>J: complete(CatalogPrice)
    J->>J: invoke BiFunction
    J-->>J: complete(Quote)
~~~

Completion order does not swap the argument order of the `BiFunction`. The first argument always comes from the current future, and the second comes from the future passed to `thenCombine`.

If one branch never completes and no timeout or cancellation ends it, the combined future cannot produce a normal result either.

## 6. thenCombine Does Not Imply Parallel Execution

`thenCombine` describes a join point and dependency between two results. By itself, it does not guarantee that the two upstream computations ran in parallel.

If both futures are created via asynchronous tasks on an executor with enough workers, they can run concurrently. If both futures are completed manually in sequence, or branches are registered as synchronous stages on the same thread, computation may happen sequentially.

Example:

~~~java
CompletableFuture<Integer> first =
        CompletableFuture.completedFuture(10);

CompletableFuture<Integer> second =
        CompletableFuture.completedFuture(20);

CompletableFuture<Integer> sum =
        first.thenCombine(second, Integer::sum);
~~~

Both inputs are already complete prior to registration. `thenCombine` may execute the combining function immediately while registering the dependent stage. No background task is spawned simply by calling `thenCombine`.

Separate two questions:
1. **Dependency:** when is the combining step allowed to run?
2. **Scheduling:** which thread or executor runs the combining step?

`thenCombine` answers the dependency question. Async variants and executors answer the scheduling part.

## 7. thenCombine and thenCombineAsync

`CompletableFuture` offers three main variants for combining:

| Method | How the combining function runs |
|---|---|
| `thenCombine` | Non-async variant; the dependent action may run on the thread completing one input or on the calling thread when stages are already complete |
| `thenCombineAsync(other, fn)` | Submits the combining function to `CompletableFuture`'s default async facility |
| `thenCombineAsync(other, fn, executor)` | Submits the combining function to the specified `Executor` |

With the non-async variant, do not assume the callback always runs on the main thread or on a specific worker. If one input is still incomplete, the thread completing the remaining input may run the dependent action. If both inputs are already complete before registration, the thread calling `thenCombine` may execute the action immediately.

If the combining function is CPU-heavy, isolate it from upstream completion threads so it does not lengthen that branch's processing path. If the combining function performs blocking I/O, use an appropriately bounded I/O executor rather than accidentally blocking shared threads.

~~~java
CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );
~~~

Using the `Executor` overload makes scheduling intent explicit and controllable. It still does not spawn a new thread per stage; the executor governs task acceptance and execution.

## 8. When to Use the Non-Async Variant?

`thenCombine` is suitable when the combining function is very short, non-blocking, and safe to run on whichever thread completes an input. For example, constructing a small record from two ready values:

~~~java
CompletableFuture<String> display =
        firstNameFuture.thenCombine(
                lastNameFuture,
                (first, last) -> first + " " + last
        );
~~~

Do not place database queries, HTTP calls, file I/O, or long computations inside a non-async callback if the upstream completion thread must return to other work.

If a callback stalls a branch's completion thread, other dependent stages on that same completion path can also be delayed. For systems with strict latency budgets, actively select executors and separate workloads by resource type.

## 9. Choosing an Executor for thenCombineAsync

You can share a single `Executor` across many stages, but distinct workloads usually benefit from isolation:

- I/O executor for database or HTTP requests.
- Compute executor for CPU-bound calculations.
- Dedicated executor for tasks with different quotas or SLAs.
- Bounded executor to limit tasks and prevent unbounded queue growth.

Example:

~~~java
ExecutorService ioExecutor =
        Executors.newFixedThreadPool(12);

ExecutorService computeExecutor =
        Executors.newFixedThreadPool(
                Runtime.getRuntime().availableProcessors()
        );

CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> customerService.load(customerId),
                ioExecutor
        );

CompletableFuture<CatalogPrice> priceFuture =
        CompletableFuture.supplyAsync(
                () -> catalogService.loadPrice(sku),
                ioExecutor
        );

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );
~~~

In production, worker counts must be tuned based on load characteristics, connection limits, and benchmarks. Fixed thread pools use an unbounded queue in the standard `Executors` implementation; to protect the system against traffic spikes, construct a `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy.

Do not use a small pool and block every worker with `join`/`get` waiting on tasks that need that exact same pool. Thread starvation can prevent dependencies from ever getting a worker to run.

## 10. Combining Two Branches Sharing an Upstream

A graph often loads root data once and then splits into independent computations. For example, from `Order`, the system calculates subtotal and tax:

~~~mermaid
flowchart TD
    O["Order future"] --> S["Subtotal future"]
    O --> T["Tax future"]
    S --> C["thenCombine"]
    T --> C
    C --> I["Invoice future"]
~~~

Code:

~~~java
CompletableFuture<Order> orderFuture =
        CompletableFuture.supplyAsync(
                () -> orderRepository.load(orderId),
                ioExecutor
        );

CompletableFuture<BigDecimal> subtotalFuture =
        orderFuture.thenApplyAsync(
                Order::subtotal,
                computeExecutor
        );

CompletableFuture<BigDecimal> taxFuture =
        orderFuture.thenApplyAsync(
                this::calculateTax,
                computeExecutor
        );

CompletableFuture<Invoice> invoiceFuture =
        subtotalFuture.thenCombineAsync(
                taxFuture,
                Invoice::new,
                computeExecutor
        );
~~~

Both branches depend on `orderFuture`. They cannot start before the order is loaded, but afterward the scheduler can execute them independently. If branches must access shared data, ensure they read only immutable state or use proper synchronization.

## 11. Combined Results Should Be Immutable

`BiFunction` receives two input values. If the two branches return mutable objects and continue mutating them after completion, the combining function may observe inconsistent state.

Prefer:
- Records or immutable value objects for each branch's result.
- Not sharing mutable accumulators across the two branches.
- Creating a new result object inside the combining function.
- Not holding references to collections being mutated elsewhere.
- Including a version/snapshot token if both branches must represent the same point in time.

Example:

~~~java
record CustomerSnapshot(String id, MembershipTier tier) {}
record PriceSnapshot(String sku, BigDecimal amount, String catalogVersion) {}
record Quote(String customerId, String sku, BigDecimal total) {}
~~~

If the two snapshots are incompatible, the combining function should detect the mismatch and refuse to produce a result. Never silently combine data from different versions if the business domain requires consistency.

## 12. Argument Order and Meaning of the Combining Function

Given:

~~~java
customerFuture.thenCombine(
        priceFuture,
        (customer, price) -> calculate(customer, price)
);
~~~

the first parameter is the result of `customerFuture`, and the second is the result of `priceFuture`. They are not ordered by completion time.

This matters when using functions with explicit parameter order, such as:

~~~java
BigDecimal calculateDiscount(
        Customer customer,
        CatalogPrice price
) {
    // discount depends on membership and listed price
}
~~~

Avoid ambiguous lambda parameter names like `(a, b)` in graphs with similar types. Parameter names reflecting the dependency source improve code reviews and prevent swapping inputs.

## 13. How Is thenCombine Different from thenCompose?

Both methods create a dependent stage, but they serve different structures.

- `thenCombine` takes two independent stages and combines their two values.
- `thenCompose` takes one value and calls a function returning another `CompletionStage`; it flattens nested stages.

`thenCombine` example:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenCombine(
                priceFuture,
                this::calculateQuote
        );
~~~

`thenCompose` example:

~~~java
CompletableFuture<Invoice> invoice =
        quoteFuture.thenCompose(
                quote -> invoiceService.createAsync(quote)
        );
~~~

If you use `thenApply` with a function returning `CompletableFuture`, the result type becomes nested:

~~~java
CompletableFuture<CompletableFuture<Invoice>> nested =
        quoteFuture.thenApply(
                quote -> invoiceService.createAsync(quote)
        );
~~~

`thenCompose` avoids this nesting and chains sequential async dependencies. It is not a merge of two branches.

## 14. How Is thenCombine Different from allOf?

`CompletableFuture.allOf(f1, f2, ...)` creates a `CompletableFuture<Void>` that completes when all input futures complete. It is useful when you need a barrier across multiple tasks, though it does not return a typed list of values by itself.

~~~java
CompletableFuture<Void> all =
        CompletableFuture.allOf(customerFuture, priceFuture);

CompletableFuture<Quote> quote =
        all.thenApply(ignored ->
                calculateQuote(
                        customerFuture.join(),
                        priceFuture.join()
                )
        );
~~~

This snippet uses `allOf` to wait for both and then reads each future's result. Because `all` has completed normally, those `join` calls do not block further. However, this style is more verbose and forces you to keep references manually to extract values.

`thenCombine` expresses the intent more directly when you have two results to merge into one value:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenCombine(
                priceFuture,
                this::calculateQuote
        );
~~~

Use `allOf` for a dynamic number of futures or when multiple stages only need a barrier. For multiple results of the same type, build an explicit typed collection step after the barrier; do not mistake `allOf` for a typed tuple.

## 15. What Happens When One Branch Fails?

If either input stage completes exceptionally, the combined future also completes exceptionally and the `BiFunction` is not called to produce a normal result.

Failure sources can include:
- A supplier throwing an exception.
- An HTTP/database call completing with an error.
- An upstream stage throwing an exception.
- A future being cancelled.
- A timeout completing a future exceptionally.

~~~mermaid
flowchart TD
    A["Customer future"] --> J["thenCombine"]
    B["Price future"] --> J
    J --> Q{"Both completed normally?"}
    Q -->|Yes| OK["Run BiFunction"]
    Q -->|No| ERR["Combined future exceptional"]
~~~

Do not assume `thenCombine` automatically retries a failed branch. `CompletableFuture` only propagates completion state along dependencies. Retries, fallbacks, and logging are application policies that must be designed explicitly.

## 16. Handle Errors per Branch or After Combining?

There are two common places to handle errors.

**Per branch before combining:** use when a valid fallback exists for a single dependency. For instance, falling back to a default loyalty tier if reward info fails, only when business rules allow it.

~~~java
CompletableFuture<Customer> customerWithFallback =
        customerFuture.exceptionally(error -> defaultCustomer(customerId));

CompletableFuture<Quote> quoteFuture =
        customerWithFallback.thenCombine(
                priceFuture,
                this::calculateQuote
        );
~~~

**After combining:** use when converting the whole workflow's outcome into a fallback or common business error.

~~~java
CompletableFuture<Quote> safeQuote =
        customerFuture.thenCombine(
                priceFuture,
                this::calculateQuote
        ).exceptionally(error -> unavailableQuote(sku));
~~~

These two approaches are not equivalent. Falling back before combining lets the other branch proceed and runs the combining function with the replacement value. Falling back after combining handles errors across the whole workflow and can hide specific causes if not recorded properly.

Never assign arbitrary defaults to mandatory data. Failing to load a product price does not mean the price is 0; failing to load a customer does not mean the customer belongs to the lowest tier. Fallbacks must be business-approved and observable in the result.

## 17. handle and whenComplete in the Workflow

**handle** receives both the result and the exception, then produces a new result. It fits converting into a unified result type, such as `QuoteResult` representing success or failure.

~~~java
CompletableFuture<QuoteResult> resultFuture =
        quoteFuture.handle((quote, error) -> {
            if (error != null) {
                return QuoteResult.failed(unwrap(error));
            }
            return QuoteResult.success(quote);
        });
~~~

**whenComplete** fits observing or recording completion status without intentionally altering the value:

~~~java
CompletableFuture<Quote> observed =
        quoteFuture.whenComplete((quote, error) -> {
            if (error != null) {
                metrics.incrementQuoteFailure();
            } else {
                metrics.incrementQuoteSuccess();
            }
        });
~~~

If the `whenComplete` callback itself throws an exception, the dependent stage can complete exceptionally. Logging/metrics callbacks must therefore be written safely so they do not alter the workflow unintentionally.

When handling errors, distinguish the root exception, `CompletionException` wrappers, and `CancellationException`. Use an unwrap helper aligned with application policy rather than logging `"CompletionException"` and losing the underlying cause.

## 18. Timeouts for Slow Branches

If one dependency never completes, `thenCombine` must keep waiting. A workflow with an SLA needs appropriate timeouts per branch or for the overall operation.

Since Java 9, `CompletableFuture` provides:
- **orTimeout(timeout, unit):** completes the future exceptionally if time expires.
- **completeOnTimeout(value, timeout, unit):** completes the future with a fallback value if time expires.

~~~java
CompletableFuture<CatalogPrice> boundedPriceFuture =
        priceFuture.orTimeout(800, TimeUnit.MILLISECONDS);

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombine(
                boundedPriceFuture,
                this::calculateQuote
        );
~~~

Note that both timeout methods mutate the `CompletableFuture` on which they are called. If the same future is shared across multiple workflows, applying a timeout directly can affect all of its dependent stages. When a consumer needs its own timeout, create a separate stage/copy and clarify timeout semantics.

A timeout does not guarantee stopping an in-flight HTTP request or database query. Configure timeouts at the I/O client and in the underlying resource's cancellation protocol.

## 19. Cancellation Does Not Automatically Cancel Both Branches

The combined future depends on two inputs, yet cancelling the combined future is not a graph-wide cancellation transaction. Calling `cancel` on the combined future does not guarantee both upstream futures and their corresponding I/O tasks are cancelled.

Likewise, cancelling one input can complete the combined future exceptionally, while the remaining branch may continue running until it completes or cancels via its own logic.

If you want cancellation propagation, the application must retain references to upstream futures and implement a policy:
- When a request is cancelled, should both branches be cancelled?
- If one branch already completed, must its result be preserved for another consumer?
- If a branch is shared across workflows, who owns cancellation rights?
- Can the actual task be cancelled, or is the `CompletableFuture` merely marked cancelled?
- Do external resources like HTTP requests, sockets, or database statements support cancellation?

Do not automatically cancel a shared future when one consumer no longer needs it if other consumers still depend on its result.

## 20. Consistency Between the Two Branches

Successfully combining two futures technically does not guarantee business-consistent data. For instance, `customerFuture` might read the profile at time T1 while `priceFuture` reads a price list updated at T2. The result could merge two snapshots disallowed by business rules.

Ways to handle this:
- Include a version/snapshot token in requests to both branches.
- When possible, read from the same transaction or snapshot.
- Validate versions before computing the result.
- Reject combining when data is incompatible.
- Attach read timestamps and source versions to the result for auditing.

Example:

~~~java
record CustomerSnapshot(
        String customerId,
        String tier,
        String snapshotId
) {}

record PriceSnapshot(
        String sku,
        BigDecimal amount,
        String snapshotId
) {}

Quote combine(CustomerSnapshot customer, PriceSnapshot price) {
    if (!customer.snapshotId().equals(price.snapshotId())) {
        throw new IllegalStateException("Snapshot mismatch");
    }
    return calculateQuote(customer, price);
}
~~~

If the two systems do not support a shared snapshot ID, use domain versions, effective timestamps, or a well-defined consistency policy. `thenCombine` guarantees receiving two values; it does not guarantee they belong to the same transaction snapshot.

## 21. Thread Safety and the BiFunction

`BiFunction` is called once for the normal combined result of that pair of inputs. However, upstream branches may execute concurrently. Any objects they share must still obey thread-safety rules.

Recommendations:
- Use immutable input snapshots.
- Do not let both branches write to a shared unsynchronized `HashMap` or `ArrayList`.
- Do not mutate the same `Order` object from both branches.
- Avoid blocking APIs inside the combine function.
- Keep the combine function as pure as possible for easy testing and retrying.

If combining needs a side effect like saving an invoice, extract that step into a subsequent stage:

~~~java
CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );

CompletableFuture<Void> saveFuture =
        quoteFuture.thenAcceptAsync(
                invoiceRepository::save,
                ioExecutor
        );
~~~

This separation distinguishes value-producing computation from data-saving side effects. If saving can be retried, use an idempotency key or transaction to avoid duplicate writes.

## 22. Do Not Block Inside Branches

Avoid calling `get()` or `join()` inside an async stage merely to wait for another future. Blocking workers can exhaust the executor, especially when awaited futures need workers from the same pool.

Avoid writing:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenApplyAsync(customer -> {
            CatalogPrice price = priceFuture.join();
            return calculateQuote(customer, price);
        }, smallExecutor);
~~~

This style hides dependencies inside the callback and occupies a thread while waiting. Express it directly with `thenCombine` so the runtime sees both dependencies:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );
~~~

Use `join`/`get` at boundaries requiring a synchronous result, such as `main` methods or tests. Inside the graph, prefer composition to connect stages.

## 23. Testing thenCombine Across Completion Orders

A good test does not depend on real network speeds or thread scheduler timing. You can create two incomplete `CompletableFuture` instances, register `thenCombine`, and complete them explicitly in chosen orders.

~~~java
CompletableFuture<String> customer = new CompletableFuture<>();
CompletableFuture<Integer> points = new CompletableFuture<>();

CompletableFuture<String> label =
        customer.thenCombine(
                points,
                (name, score) -> name + ":" + score
        );

customer.complete("C-42");
// label is still incomplete because points is not done yet.

points.complete(85);

assert label.join().equals("C-42:85");
~~~

Cases to test:
1. Branch A completes before branch B.
2. Branch B completes before branch A.
3. Both are already complete before registering `thenCombine`.
4. One branch completes exceptionally.
5. Both branches complete exceptionally.
6. One branch is cancelled.
7. One branch fails to complete before timeout.
8. `BiFunction` throws an exception.
9. The combine function runs only when both branches succeed.
10. Parameter order remains accurate even when completion order flips.

Use latches or manually controlled futures in tests to govern ordering. Avoid `Thread.sleep` to guess where the scheduler has reached.

## 24. Metrics and Observing Fan-In

A graph with fan-in is generally as slow as its slowest branch plus combination time. Tracking each branch helps distinguish dependency latency from wait time at the merge point.

Useful metrics:
- Completion time of each branch.
- Time between the first branch completing and the remaining branch completing.
- Execution duration of `BiFunction`.
- Failed workflows by dependency.
- Timeouts/cancellations per branch.
- Executor queue wait and active thread counts.
- Workflows currently awaiting dependencies.
- Fallback and version-mismatch rates.

Do not measure only total request duration. If customer lookup is fast while price lookup is slow, optimizing `BiFunction` will not improve overall latency. Focus on the critical path and resource limits of the slow branch.

## 25. Complete Java 17 Example: Creating a Quote from Two Branches

This example simulates two independent calls. One branch loads the customer profile and membership tier; the other loads the SKU and listed price. Both tasks are dispatched to an I/O executor. When both complete, `thenCombineAsync` runs the pricing calculation on a compute executor. A subsequent stage persists the result.

~~~mermaid
flowchart TD
    R["Request C-42 / SKU-7"] --> C["Load customer on I/O pool"]
    R --> P["Load price on I/O pool"]
    C --> J["thenCombineAsync on compute pool"]
    P --> J
    J --> S["Save quote on I/O pool"]
~~~

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ThenCombineQuoteDemo {
    record Customer(String id, String tier) {}
    record CatalogPrice(String sku, BigDecimal amount) {}
    record Quote(
            String customerId,
            String sku,
            BigDecimal listedPrice,
            BigDecimal discount,
            BigDecimal payable
    ) {}

    static Customer loadCustomer(String customerId) {
        return new Customer(customerId, "GOLD");
    }

    static CatalogPrice loadPrice(String sku) {
        return new CatalogPrice(sku, new BigDecimal("120.00"));
    }

    static Quote calculateQuote(Customer customer, CatalogPrice price) {
        BigDecimal discountRate =
                "GOLD".equals(customer.tier())
                        ? new BigDecimal("0.10")
                        : BigDecimal.ZERO;

        BigDecimal discount = price.amount()
                .multiply(discountRate)
                .setScale(2, RoundingMode.HALF_UP);

        BigDecimal payable = price.amount()
                .subtract(discount)
                .setScale(2, RoundingMode.HALF_UP);

        return new Quote(
                customer.id(),
                price.sku(),
                price.amount(),
                discount,
                payable
        );
    }

    static void saveQuote(Quote quote) {
        System.out.printf(
                "quote customer=%s sku=%s listed=%s discount=%s payable=%s%n",
                quote.customerId(),
                quote.sku(),
                quote.listedPrice(),
                quote.discount(),
                quote.payable()
        );
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        ExecutorService computeExecutor = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Customer> customerFuture =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("C-42"),
                            ioExecutor
                    );

            CompletableFuture<CatalogPrice> priceFuture =
                    CompletableFuture.supplyAsync(
                            () -> loadPrice("SKU-7"),
                            ioExecutor
                    );

            CompletableFuture<Quote> quoteFuture =
                    customerFuture.thenCombineAsync(
                            priceFuture,
                            ThenCombineQuoteDemo::calculateQuote,
                            computeExecutor
                    );

            CompletableFuture<Void> saveFuture =
                    quoteFuture.thenAcceptAsync(
                            ThenCombineQuoteDemo::saveQuote,
                            ioExecutor
                    );

            saveFuture.join();
        } catch (CompletionException error) {
            Throwable cause = error.getCause();
            System.err.println("Quote workflow failed: " + cause);
        } finally {
            ioExecutor.shutdown();
            computeExecutor.shutdown();
        }
    }
}
~~~

Save as **ThenCombineQuoteDemo.java**, compile with **javac ThenCombineQuoteDemo.java**, and run with **java ThenCombineQuoteDemo** on Java 17 or later.

With the sample data, output:

~~~text
quote customer=C-42 sku=SKU-7 listed=120.00 discount=12.00 payable=108.00
~~~

How to read it:
1. Both `supplyAsync` calls are dispatched independently to `ioExecutor`.
2. `customerFuture` and `priceFuture` are the two dependencies of `quoteFuture`.
3. `thenCombineAsync` waits for both to complete normally and then calls `calculateQuote` on `computeExecutor`.
4. `saveFuture` runs only after `Quote` is produced.
5. `join` in `main` waits for completion so the demo program does not exit early.

In real systems, `loadCustomer` and `loadPrice` typically invoke HTTP/database clients. Configure timeouts and connection pools on the clients, bound concurrency, record per-branch latency, and use an idempotency key for the save step if retried. Executors must be managed according to service lifecycles; shutting down in `main` suits only one-off demonstration programs.

## 26. Non-Async thenCombine Variant

If the combining function merely creates a small value object and does not block, you can omit the executor in the combine step:

~~~java
CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombine(
                priceFuture,
                ThenCombineQuoteDemo::calculateQuote
        );
~~~

This is concise. However, the thread executing `calculateQuote` depends on how and when the two futures complete. If the calculation grows more expensive or could block, switch to `thenCombineAsync` with an appropriate executor.

Do not pick async simply assuming async is always faster. Very tiny tasks can incur extra scheduling overhead. Choose based on latency, workload, isolation, and benchmarks.

## 27. Process for Designing a Fan-In with thenCombine

When building a workflow, follow this sequence:

1. **Identify the output:** what final value must be produced?
2. **List dependencies:** what data does the output require?
3. **Verify independence:** can sources be called concurrently, or is there a sequential dependency?
4. **Launch branches:** create a separate `CompletableFuture` for each independent computation.
5. **Choose executors:** distinguish I/O-bound and CPU-bound work.
6. **Define combine semantics:** what types does the combining function accept and return, and what errors can it throw?
7. **Check consistency:** do both results share a version/snapshot or satisfy business compatibility?
8. **Design error handling:** which branches are mandatory and which have valid fallbacks?
9. **Set timeouts:** what time limits apply per dependency and across the whole workflow?
10. **Design cancellation:** who owns the branches and when can they be cancelled?
11. **Separate side effects:** persist/publish after producing the result; define idempotency.
12. **Test completion orders:** complete A before B and B before A, and test failures.
13. **Observe critical path:** measure slow branches, fan-in wait time, and combine duration.

The key is expressing dependencies through stages rather than blocking a thread to await each result manually.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `thenCombine` launches both branches | Futures may just be untriggered stages | Create/start each future upfront |
| Creating the second branch inside `thenApply` of the first | Turns two tasks into a sequential dependency | Launch both independent branches and then combine |
| Calling `join` inside a callback to wait for the other branch | Blocks workers, hides dependencies, risks starvation | Use `thenCombine` |
| Assuming `thenCombine` guarantees parallel execution | Only dependency is guaranteed; scheduling depends on upstream/executors | Use explicit async stages and executors |
| Using default `thenCombineAsync` for all workloads | Callbacks may enter common pool without isolation | Pass an appropriate `Executor` |
| Putting blocking I/O inside the combine function | Occupies the thread completing a branch | Extract I/O into a separate stage |
| Swapping parameter order | Combines mismatched data | Name lambda parameters after their types and sources |
| Sharing mutable objects between branches | Race conditions or inconsistent snapshots | Use immutable value objects |
| Assuming a failed branch retries automatically | Workflow completes exceptionally | Design explicit retry/fallback |
| Treating cancelling combined future as cancelling the graph | Upstream requests may keep running | Implement cancellation propagation and resource protocols |
| Ignoring snapshots/versions | Combines data from different points in time | Include versions in requests and validate |
| Waiting indefinitely on a branch | Fan-in never produces output | Timeouts, deadlines, and valid fallbacks |
| Executing side effects inside `BiFunction` | Retries/exceptions conflate computation with persistence | Separate persistence after combine |

## 29. Practice Exercise

A checkout page needs to generate an order confirmation result. Two independent services provide:
- `CustomerProfileFuture`: customer details and membership tier.
- `ShippingOptionFuture`: shipping method and delivery fee.

Once both results are available, the system calculates discount, shipping fee, and grand total. The system then saves the order.

Additional requirements:
- Customer and shipping lookups can run concurrently.
- The total calculation function is CPU-bound yet lightweight.
- If the shipping service fails, checkout must fail; do not default shipping fee to 0.
- If the customer service fails, allow only a valid cached entry of the same version.
- If the user cancels checkout, I/O requests should be cancelled if supported by the client.
- Saving the order can be retried after a timeout.

**Questions:**

1. Which two futures are direct dependencies of the checkout calculation step?
2. Should `thenCombine` or `thenCompose` be used to build `CheckoutSummary`?
3. Should `thenCombine` or `thenCombineAsync` be used if you want to specify `computeExecutor`?
4. If `shippingFuture` completes before `customerFuture`, does the parameter order in `BiFunction` change?
5. If `shippingFuture` completes exceptionally, does `BiFunction` execute?
6. Should the cache fallback for customer be placed before or after the combine step? Why?
7. Does cancelling the combined future guarantee cancelling both requests?
8. How do you prevent saving an order twice when saving times out and is retried?
9. If both branches require the same pricing/configuration version, what metadata should be passed and checked?
10. Which metrics help detect that the shipping branch is extending the critical path?

**Suggested Answers:**

1. `CustomerProfileFuture` and `ShippingOptionFuture`.
2. `thenCombine`, because two values from two independent stages must be combined.
3. `thenCombineAsync` with `computeExecutor`.
4. No. The first parameter still comes from the current future, and the second from the future passed to `thenCombine`.
5. No. The combined future completes exceptionally; `BiFunction` does not produce a normal `CheckoutSummary`.
6. Before combine, provided the cache is verified as a valid fallback specifically for the customer dependency.
7. No. Cancellation propagation to both futures and HTTP clients/resources must be designed explicitly.
8. Use a stable idempotency key per checkout/order and a sink with deduplication/upsert or suitable transactions.
9. Pass the version in each branch's request/result and validate compatibility before computing the total.
10. Measure customer lookup latency, shipping lookup latency, wait gap from first branch to last branch, timeout rates, and executor queue waits.

### Key Takeaways

**`thenCombine` combines two independent `CompletionStage` instances into a new result once both complete normally.** It represents a fan-in point in the graph; branch launching, executor choice, error handling, timeouts, cancellation, consistency, and side effects still require explicit design. Use `thenCombine` for tiny callbacks, and `thenCombineAsync` with an `Executor` when controlling where the combining function runs. Use `thenCompose` for chained asynchronous dependencies and `allOf` when a barrier over many futures is needed. Always test both completion orders and per-branch failures.
