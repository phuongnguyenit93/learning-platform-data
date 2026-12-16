# Splitting Processing into Parallel Branches and Combining with CompletableFuture

## 1. Project Goal

In this project, you build an order-processing pipeline. An incoming request is split into three independent branches:

1. Fetch customer profile and discount tier.
2. Check inventory stock level.
3. Fetch product unit price.

The three branches can run concurrently because they do not depend on each other's results. Once data from all three branches is ready, the pipeline combines them to decide whether to accept the order, reject the customer, or report out of stock.

You will practice:

- Modeling fan-out/fan-in with CompletableFuture.
- Running asynchronous tasks on a dedicated ExecutorService.
- Combining typed results using thenCombine.
- Synchronizing multiple branches using allOf when a completion barrier is needed.
- Handling exceptions, timeouts, and executor lifecycles.
- Verifying that independent branches can actually run in parallel.

## 2. Problem and Business Rules

A checkout system receives a request containing order ID, customer ID, SKU, and quantity. Before confirming the order, the system needs three independent pieces of information.

| Branch | Input | Output | Simulated work |
| --- | --- | --- | --- |
| Customer | customer ID | account status, discount | Call customer service. |
| Inventory | SKU, quantity | available quantity | Call inventory service. |
| Pricing | SKU | unit price | Call pricing service. |

Decision rules:

- Inactive customer: REJECTED.
- Stock less than requested quantity: OUT_OF_STOCK.
- Otherwise: ACCEPTED and compute total price after discount.

Suppose the sample customer gets a 10% discount, unit price is 125,000.00, and quantity is 2. Subtotal before discount is 250,000.00; total after discount is 225,000.00.

## 3. Dataflow Graph

```mermaid
flowchart LR
    R["OrderRequest"] --> F{"Fan-out"}
    F --> C["Customer service"]
    F --> I["Inventory service"]
    F --> P["Pricing service"]
    C --> J["Join results"]
    I --> J
    P --> J
    J --> D["Decision / calculate total"]
    D --> O["OrderDecision"]
```

This is a fan-out/fan-in graph:

- Fan-out creates three branches from the same OrderRequest.
- Each branch performs independent work and returns a distinctly typed CompletableFuture.
- Fan-in waits for required dependencies and combines the results.
- The decision node runs only when all three results succeed.

There is no need to run the three branches sequentially. Calling each service synchronously before starting the next makes total latency roughly the sum of all three branches. When run in parallel, ideal wait time approaches the slowest branch plus scheduling and combining overhead.

## 4. Data Design

The following records represent inputs and outputs of each branch:

```java
record OrderRequest(
        String orderId,
        String customerId,
        String sku,
        int quantity) {}

record CustomerProfile(
        String customerId,
        boolean active,
        int discountPercent) {}

record StockLevel(
        String sku,
        int available) {}

record PriceQuote(
        String sku,
        BigDecimal unitPrice) {}

record CustomerAndStock(
        CustomerProfile customer,
        StockLevel stock) {}

record OrderDecision(
        String orderId,
        String status,
        BigDecimal total,
        String reason) {}
```

CustomerAndStock is intermediate data used to join the first two branches before combining the price quote. Records let the compiler check types along every edge of the graph.

## 5. Environment Setup

Requirements:

- JDK 17 or higher.
- A terminal with javac and java in PATH.
- No database, broker, or external service needed; services are simulated in the program.

Create a file named ParallelOrderPipeline.java and place all code from the next section into it. Records and methods are declared inside the class so it compiles with a single command.

## 6. Complete Pipeline Implementation

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Supplier;

public final class ParallelOrderPipeline {
    record OrderRequest(
            String orderId,
            String customerId,
            String sku,
            int quantity) {
        OrderRequest {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }
        }
    }

    record CustomerProfile(
            String customerId,
            boolean active,
            int discountPercent) {}

    record StockLevel(String sku, int available) {}

    record PriceQuote(String sku, BigDecimal unitPrice) {}

    record CustomerAndStock(
            CustomerProfile customer,
            StockLevel stock) {}

    record OrderDecision(
            String orderId,
            String status,
            BigDecimal total,
            String reason) {}

    public static void main(String[] args) throws Exception {
        OrderRequest request = new OrderRequest(
                "order-42",
                "premium-42",
                "SKU-42",
                2);

        ExecutorService ioExecutor =
                Executors.newFixedThreadPool(3);
        long startedAt = System.nanoTime();

        try {
            // Fan-out: submit all independent branches first.
            CompletableFuture<CustomerProfile> customerFuture =
                    CompletableFuture.supplyAsync(
                            () -> simulateIo(
                                    "customer",
                                    350,
                                    () -> fetchCustomer(request.customerId())),
                            ioExecutor);

            CompletableFuture<StockLevel> stockFuture =
                    CompletableFuture.supplyAsync(
                            () -> simulateIo(
                                    "inventory",
                                    500,
                                    () -> fetchStock(request.sku())),
                            ioExecutor);

            CompletableFuture<PriceQuote> priceFuture =
                    CompletableFuture.supplyAsync(
                            () -> simulateIo(
                                    "pricing",
                                    400,
                                    () -> fetchPrice(request.sku())),
                            ioExecutor);

            // Fan-in: combine typed results without blocking a worker.
            CompletableFuture<OrderDecision> decisionFuture =
                    combine(request,
                            customerFuture,
                            stockFuture,
                            priceFuture);

            try {
                OrderDecision decision =
                        decisionFuture.get(2, TimeUnit.SECONDS);
                long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startedAt);
                System.out.println("Decision: " + decision);
                System.out.println(
                        "Elapsed time: " + elapsedMillis + " ms");
            } catch (TimeoutException timeout) {
                customerFuture.cancel(true);
                stockFuture.cancel(true);
                priceFuture.cancel(true);
                decisionFuture.cancel(true);
                throw new IllegalStateException(
                        "Checkout exceeded its deadline", timeout);
            } catch (ExecutionException failure) {
                throw new IllegalStateException(
                        "One or more checkout branches failed",
                        unwrap(failure.getCause()));
            }
        } finally {
            ioExecutor.shutdown();
            try {
                if (!ioExecutor.awaitTermination(2, TimeUnit.SECONDS)) {
                    ioExecutor.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                ioExecutor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    static CompletableFuture<OrderDecision> combine(
            OrderRequest request,
            CompletableFuture<CustomerProfile> customerFuture,
            CompletableFuture<StockLevel> stockFuture,
            CompletableFuture<PriceQuote> priceFuture) {
        return customerFuture
                .thenCombine(stockFuture, CustomerAndStock::new)
                .thenCombine(
                        priceFuture,
                        (customerAndStock, price) -> decide(
                                request,
                                customerAndStock.customer(),
                                customerAndStock.stock(),
                                price));
    }

    private static CustomerProfile fetchCustomer(String customerId) {
        boolean active = !"inactive".equalsIgnoreCase(customerId);
        int discount = customerId.startsWith("premium") ? 10 : 0;
        return new CustomerProfile(customerId, active, discount);
    }

    private static StockLevel fetchStock(String sku) {
        int available = "LOW".equalsIgnoreCase(sku) ? 1 : 8;
        return new StockLevel(sku, available);
    }

    private static PriceQuote fetchPrice(String sku) {
        if ("FAIL".equalsIgnoreCase(sku)) {
            throw new IllegalStateException(
                    "Pricing service is unavailable");
        }
        return new PriceQuote(sku, new BigDecimal("125000.00"));
    }

    private static OrderDecision decide(
            OrderRequest request,
            CustomerProfile customer,
            StockLevel stock,
            PriceQuote price) {
        if (!customer.active()) {
            return new OrderDecision(
                    request.orderId(),
                    "REJECTED",
                    BigDecimal.ZERO,
                    "Customer account is inactive");
        }

        if (stock.available() < request.quantity()) {
            return new OrderDecision(
                    request.orderId(),
                    "OUT_OF_STOCK",
                    BigDecimal.ZERO,
                    "Insufficient inventory");
        }

        BigDecimal subtotal = price.unitPrice()
                .multiply(BigDecimal.valueOf(request.quantity()));
        BigDecimal discount = subtotal
                .multiply(BigDecimal.valueOf(customer.discountPercent()))
                .divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP);
        BigDecimal total = subtotal.subtract(discount)
                .setScale(2, RoundingMode.HALF_UP);

        return new OrderDecision(
                request.orderId(),
                "ACCEPTED",
                total,
                "Customer eligible and stock available");
    }

    private static <T> T simulateIo(
            String branch,
            long delayMillis,
            Supplier<T> action) {
        System.out.printf(
                "[%s] started on %s%n",
                branch,
                Thread.currentThread().getName());
        try {
            // Simulates remote I/O latency for this exercise only.
            TimeUnit.MILLISECONDS.sleep(delayMillis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new CompletionException(interrupted);
        }

        T result = action.get();
        System.out.printf("[%s] completed%n", branch);
        return result;
    }

    private static Throwable unwrap(Throwable failure) {
        Throwable current = failure;
        while ((current instanceof CompletionException
                || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
```

### 6.1. Running the Program

Open a terminal in the directory containing the file:

```bash
javac ParallelOrderPipeline.java
java ParallelOrderPipeline
```

Expected decision output:

```text
Decision: OrderDecision[orderId=order-42, status=ACCEPTED, total=225000.00, reason=Customer eligible and stock available]
```

The started/completed log lines may appear in different orders across runs. That is normal behavior for independent branches scheduled in parallel.

## 7. Analyzing Fan-Out

Each supplyAsync call creates an asynchronous task:

```java
CompletableFuture<CustomerProfile> customerFuture =
        CompletableFuture.supplyAsync(
                () -> fetchCustomer(request.customerId()),
                ioExecutor);
```

Similarly, inventory and pricing are submitted immediately afterward. Because all three calls use the same fixed thread pool with three workers, they can execute concurrently.

Key points to note:

- supplyAsync returns immediately with a CompletableFuture representing the future result.
- The executor specifies where the supplier runs; it does not rely on the default common pool.
- The three futures have distinct types, reflecting each service's contract.
- Do not call get/join right after each submission, as doing so turns fan-out into a sequential wait chain.

### 7.1. Why Use a Dedicated Executor?

The branches in the example simulate I/O. A dedicated executor controls concurrency and avoids mixing this workload with other tasks using ForkJoinPool.commonPool().

In real applications, choose pool size based on connection limits, downstream concurrency, throughput, and memory. An overly large pool can overload dependent services.

### 7.2. Do Not Block a Worker Waiting for Another Future

Avoid writing:

```java
CompletableFuture.supplyAsync(() -> {
    CustomerProfile customer = customerFuture.join();
    StockLevel stock = stockFuture.join();
    return buildResult(customer, stock);
}, ioExecutor);
```

If tasks wait on each other inside a small pool, workers can all be occupied by blocked tasks, leaving needed tasks with no threads to run on. Use thenCombine to declare dependencies instead of blocking workers.

## 8. Analyzing Fan-In with thenCombine

Combining logic:

```java
customerFuture
        .thenCombine(stockFuture, CustomerAndStock::new)
        .thenCombine(priceFuture, (partial, price) ->
                decide(request,
                        partial.customer(),
                        partial.stock(),
                        price));
```

thenCombine takes two futures and a combining function. The function runs only when both futures complete successfully. The result of the first combination is CustomerAndStock; the next step merges that with PriceQuote.

Advantages:

- No manual nested callback management.
- Does not block threads waiting for dependencies.
- Input/output types are checked by the compiler.
- The dependency graph is explicit in code.

### 8.1. thenCombine and thenCombineAsync

thenCombine may run the combining function on the thread that completed one of the futures. If the combining function is CPU-heavy or needs a separate executor, use thenCombineAsync with an appropriate executor.

Do not place heavy CPU computation onto I/O workers if doing so prevents workers from handling further I/O requests.

### 8.2. Results Have No Fixed Completion Order

Pricing may complete before customer; inventory may finish last. thenCombine does not require a fixed completion order. It only guarantees that the combining function receives all successful results.

## 9. Another Combining Approach: allOf

When there are many futures, CompletableFuture.allOf creates a completion barrier:

```java
CompletableFuture<Void> allBranches =
        CompletableFuture.allOf(
                customerFuture,
                stockFuture,
                priceFuture);

CompletableFuture<OrderDecision> decision =
        allBranches.thenApply(ignored ->
                decide(
                        request,
                        customerFuture.join(),
                        stockFuture.join(),
                        priceFuture.join()));
```

allOf returns CompletableFuture<Void> and does not collect results automatically. Once allBranches completes normally, the input futures are already complete, so join inside the continuation does not wait further.

### 9.1. When to Use allOf?

- There are many independent branches and a barrier is needed before the next step.
- You want to treat a group of futures as one completion unit.
- You can retain the input futures to read each typed result afterward.

### 9.2. When to Use thenCombine?

- You want to clearly express combining two typed results.
- You want to build a step-by-step combining pipeline.
- You want to avoid reading results via join inside a continuation.

### 9.3. allOf Is Not Fail-Fast Cancellation

If one branch fails, allOf completes exceptionally once the component futures have completed. It does not automatically cancel the remaining branches. If early stopping is needed, cancellation and timeouts must be designed at the application level, alongside timeouts configured on each I/O client.

## 10. Handling Errors per Branch

A branch can fail due to timeout, network error, invalid data, or an unavailable dependency service.

In the example, the pricing branch throws IllegalStateException when SKU is FAIL. When an input future completes exceptionally, the combined future also completes exceptionally and decide does not run.

Three common strategies exist:

| Strategy | When appropriate | Example |
| --- | --- | --- |
| Fail fast | Every branch is mandatory. | Cannot calculate order without price. |
| Fallback | A safe substitute value exists. | Use cached config within an age limit. |
| Partial result | Business allows partial data missing. | Display product even if recommendations fail. |

Do not invent artificial fallbacks for mandatory data. For example, do not treat a pricing failure as a unit price of 0 and accept the order.

### 10.1. exceptionally

exceptionally turns an error into a substitute value:

```java
CompletableFuture<PriceQuote> safePrice =
        priceFuture.exceptionally(error -> {
            throw new CompletionException(
                    new IllegalStateException(
                            "Price is required", unwrap(error)));
        });
```

This snippet keeps the future in an exceptional state. If a real fallback exists, the function can return an approved business fallback value.

### 10.2. handle

handle receives both result and exception, useful when converting into a single outcome type:

```java
CompletableFuture<String> status =
        priceFuture.handle((quote, error) -> {
            if (error != null) {
                return "PRICE_UNAVAILABLE";
            }
            return "PRICE_READY";
        });
```

After handle, the future completes normally with status. That means the error has been turned into data; downstream steps must explicitly decide whether to proceed.

### 10.3. whenComplete

whenComplete is suitable for logging/metrics/auditing because it observes the outcome without intentionally turning an error into a fallback. Do not log full payloads or secrets.

## 11. Timeouts and Cancellation

The example calls get with a timeout:

```java
OrderDecision decision =
        decisionFuture.get(2, TimeUnit.SECONDS);
```

This is how long the caller waits for the result. If time expires, get throws TimeoutException. It does not automatically configure connect/read timeouts for HTTP clients or database drivers.

### 11.1. Cancellation Is Best Effort

cancel(true) on a CompletableFuture does not guarantee interrupting running I/O. Real tasks need per-request timeouts on HTTP/database clients, cancellation tokens, or APIs supporting request cancellation.

### 11.2. Choose Timeouts Based on Dependencies

The pipeline's overall timeout should be at least a reasonable budget for the branches plus combining step. Each branch should also have its own deadline so resources are not held too long.

### 11.3. Do Not Retry Infinitely

Retries require a bounded count, backoff with jitter, and classification into retryable vs. non-retryable errors. Retrying the entire graph may re-invoke already-succeeded branches; consider retrying only the failed branch if idempotency and contracts permit.

## 12. Executor Management

An executor is an application resource and needs a clear lifecycle:

- Create at an appropriate scope; do not create a new pool per record.
- Size threads according to downstream limits and workload.
- Use a bounded queue if memory protection is required.
- Monitor active threads, queue depth, and rejected tasks.
- Call shutdown when no more tasks will be submitted.
- Use shutdownNow as a supplementary stop mechanism, not as a guarantee that all I/O has stopped.

In long-running services, executors are usually managed by the application lifecycle or dependency injection container rather than created and closed per request.

## 13. Verifying Results and Scenarios

Vary inputs in main or write tests for these cases:

| Case | Suggested input | Expected result |
| --- | --- | --- |
| Success | premium-42, SKU-42, quantity 2 | ACCEPTED, total 225000.00. |
| No discount | standard customer | ACCEPTED, total 250000.00. |
| Inactive customer | customerId = inactive | REJECTED. |
| Insufficient stock | SKU = LOW, quantity 2 | OUT_OF_STOCK. |
| Pricing branch error | SKU = FAIL | Pipeline completes exceptionally. |
| Timeout | Increase branch delay past 2 seconds | TimeoutException. |
| Invalid quantity | quantity = 0 | IllegalArgumentException on request creation. |

Branches may log in any order. Tests should not assert that one branch always completes before another unless required by the contract.

## 14. Testing Fan-In with Completed Futures

Combining logic can be tested without network calls or wait delays:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class ParallelOrderPipelineTest {
    @Test
    void combinesThreeSuccessfulBranches() {
        var request = new ParallelOrderPipeline.OrderRequest(
                "order-test", "premium-test", "SKU-42", 2);
        var customer = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.CustomerProfile(
                        "premium-test", true, 10));
        var stock = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.StockLevel("SKU-42", 8));
        var price = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.PriceQuote(
                        "SKU-42", new BigDecimal("125000.00")));

        var result = ParallelOrderPipeline.combine(
                request, customer, stock, price).join();

        assertEquals("ACCEPTED", result.status());
        assertEquals(new BigDecimal("225000.00"), result.total());
    }

    @Test
    void propagatesRequiredBranchFailure() {
        var request = new ParallelOrderPipeline.OrderRequest(
                "order-test", "premium-test", "SKU-42", 2);
        var customer = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.CustomerProfile(
                        "premium-test", true, 10));
        var stock = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.StockLevel("SKU-42", 8));
        var price = CompletableFuture
                .<ParallelOrderPipeline.PriceQuote>failedFuture(
                        new IllegalStateException("pricing unavailable"));

        var result = ParallelOrderPipeline.combine(
                request, customer, stock, price);

        assertThrows(CompletionException.class, result::join);
    }
}
```

This tests fan-in logic. To test schedulers, executors, timeouts, and client integration, add separate tests using controllable executors and mock dependencies.

## 15. Extension Exercises

### Exercise 1 — Add a Risk Check Branch

Add RiskAssessmentFuture returning a risk score. Accept orders only when the risk score is below a threshold.

Requirements:

- The risk branch runs in parallel with customer, inventory, and pricing.
- Results are produced only when all four mandatory branches complete.
- Add a test for a risk score exceeding the threshold.

### Exercise 2 — Separate I/O and CPU Executors

Create one executor for I/O and another for CPU-heavy computations. Use thenCombineAsync or thenApplyAsync with the CPU executor for the calculation step.

Measure queue depth and completion time to compare.

### Exercise 3 — Add a Controlled Fallback

Allow using a cached price when the pricing service fails, but only if the cache entry is within its TTL. The result must indicate whether the price source was LIVE or CACHE.

Do not use expired cached prices to automatically accept orders.

### Exercise 4 — Per-Branch Deadlines

Set individual timeouts for customer, inventory, and pricing. When a branch expires, return an error naming the dependency so operators know which branch had issues.

### Exercise 5 — Partial Result

Create an endpoint that only displays product info and stock level. If the customer service fails, results can still be returned in preview mode; do not allow placing a final order.

## 16. Acceptance Criteria

- [ ] A single OrderRequest is fanned out into three independent futures.
- [ ] All three branches are submitted before awaiting results.
- [ ] Branches run on the designated executor.
- [ ] Results are combined with thenCombine or allOf.
- [ ] No blocking get/join calls occur between branches before fan-in.
- [ ] Customer, stock, and price rules yield accurate outcomes.
- [ ] Mandatory branch failures propagate to the combined future.
- [ ] The caller has an overall timeout and handles timeout events.
- [ ] The executor shuts down according to its lifecycle.
- [ ] Tests do not depend on incidental completion ordering.
- [ ] Readers can compile and run the example with JDK 17.

## 17. Common Pitfalls and Fixes

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Calling get immediately after each supplyAsync | Branches run sequentially. | Submit all first, combine afterward. |
| Using common pool for blocking I/O | Can starve shared workers. | Use a dedicated, bounded executor. |
| Calling join inside a worker to wait on another branch | Can cause thread starvation. | Use thenCombine/thenCompose. |
| Confusing thenApply with thenCompose | Creates nested futures. | Use thenCompose when callback returns CompletableFuture. |
| Assuming allOf collects results | No result collection is produced. | Keep individual futures and read after the barrier. |
| Assuming allOf cancels branches on failure | Other branches may keep running. | Design explicit cancellation/timeouts. |
| Swallowing exceptions with arbitrary fallbacks | Produces wrong business decisions. | Only fallback per approved policy. |
| No timeout on real I/O | Tasks can hang and hold workers. | Configure client timeouts. |
| Creating an executor per record | Wastes threads and hard to manage. | Manage pools per application lifecycle. |
| Shutting down the executor too early | Unrun tasks get rejected. | Shut down after pipeline finishes or on service shutdown. |

## 18. Project Wrap-Up

This project modeled a fan-out/fan-in dataflow using CompletableFuture. Three independent branches are submitted concurrently, each returning a typed result, and the decision step runs only once mandatory dependencies complete.

thenCombine is suitable for combining typed results without blocking threads. allOf serves as a completion barrier across multiple futures, though it neither gathers results nor cancels sibling branches. Executors, timeouts, exception propagation, and cancellation must be designed as integral parts of the pipeline.

When applying this to real systems, replace simulated I/O with HTTP/database clients that have their own timeouts, use lifecycle-managed executors, and test error/timeout/fallback paths. Never rely on log ordering to assume a fixed completion order.
