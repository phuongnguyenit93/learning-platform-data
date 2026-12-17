# Combining CompletableFuture and Handling Errors Across Multiple Calls

Suppose a product details screen must fetch three pieces of data from three APIs: product info, price, and stock. Calling three synchronous HTTP clients sequentially results in total latency close to the sum of all three calls. Dispatching them in parallel can reduce latency substantially, but raises harder questions: **if one branch returns HTTP 503 while the other two succeed, what should be returned to the user?** Should everything abort, return partial data, retry the failed branch, or wait longer? If the user closes the screen, are the in-flight tasks truly aborted or is only the `CompletableFuture` marked cancelled?

Java's `CompletableFuture` lets you represent an asynchronous result, compose independent or dependent tasks, and propagate errors through a processing chain. However, **parallelism does not automatically mean faster**, and combining futures does not manage connection pools, timeouts, retries, cancellation, or the business semantics of a POST already processed by the server.

This lesson belongs to the **Concurrency and Load** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The focus is integrating multiple HTTP services reliably—from URIs, headers, status codes, bodies, and authentication to timeouts, retries, connection management, observability, and abnormal network testing. Examples use **Java 17**, JDK `HttpClient.sendAsync`, selected Spring `RestClient`/`WebClient` snippets, and JUnit 5. Application DTO and exception names are defined in the examples or noted as project abstractions; time values are illustrative only and not default production settings.

## 1. From sequential chains to concurrent fan-out

Three independent calls to Catalog, Pricing, and Inventory have response times of 120 ms, 180 ms, and 300 ms respectively. Without extra overhead or dependencies:

\[
T_{\text{sequential}}\approx120+180+300=600\ \mathrm{ms}
\]

\[
T_{\text{parallel}}\approx\max(120,180,300)=300\ \mathrm{ms}.
\]

In practice there are also queueing, pool wait, TLS, JSON parsing, CPU scheduling, and downstream load; **parallelism only reduces the overlapping portion**, and cannot guarantee exact 300 ms latency for every request.

```mermaid
flowchart LR
    A["Product view request"] --> F["Fan-out coordinator"]
    F --> C["GET Catalog"]
    F --> P["GET Pricing"]
    F --> I["GET Inventory"]
    C --> J["Aggregate results"]
    P --> J
    I --> J
    J --> R["ProductView or error/partial result"]
```

Before coding, identify **the relationship between calls**:

| Relationship type | Example | Suitable composition |
| --- | --- | --- |
| **Independent, all mandatory** | Price, stock, and product are all required to order | `thenCombine` or `allOf`, one failure fails the aggregate |
| **Independent, some optional** | Product info mandatory; star ratings and recommendations only for display | Wrap optional branches in an explicit success/failure outcome type |
| **Data-dependent** | Fetch order, then use `customerId` to call Customer API | `thenCompose`; do not issue Customer request before ID is known |
| **Race two equivalent replicas** | Two replicas serving the same read data | Conditional `applyToEither`, controlling loser cancellation and duplicate cost |
| **Wait for first signal regardless of outcome** | Specialized coordination mechanisms | `anyOf`; do not misuse as "first successful" |

For POSTs creating orders, payments, or stock updates with side effects, design **idempotency and commit ordering** before running them concurrently. Never fan out three write commands without knowing what to do if one succeeds and two fail.

## 2. CompletableFuture is a result state, not a thread

`CompletableFuture<T>` can complete in three ways: normally with a value `T` (including `null`), exceptionally with an exception, or cancelled. It also implements `CompletionStage<T>` for chaining transformations.

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> ready =
    CompletableFuture.completedFuture("READY");

CompletableFuture<String> failed =
    CompletableFuture.failedFuture(
        new IllegalStateException("Partner unavailable"));

CompletableFuture<String> pending = new CompletableFuture<>();
pending.complete("DONE");
```

**A `CompletableFuture` does not own a thread or HTTP socket by itself.** It simply represents the state of a computation. `CompletableFuture.supplyAsync(...)` is a way to **schedule a supplier**, whereas `HttpClient.sendAsync(...)` is an HTTP API that returns a future backed by transport-managed asynchronous I/O.

### 2.1. Core methods

| API | When to use | Notes |
| --- | --- | --- |
| `thenApply(fn)` | Transform a result `T -> U` | Does not start a new HTTP request unless `fn` does so |
| `thenApplyAsync(fn, executor)` | Offload heavy CPU work to an executor | Needs a bounded executor and rejection handling |
| `thenCompose(fn)` | Step two returns `CompletionStage<U>` depending on step one | Avoids nested `CompletableFuture<CompletableFuture<U>>` |
| `thenCombine(other, fn)` | Two independent results, both required | If either fails, combined stage fails; does not cancel the other |
| `allOf(futures...)` | Wait for all futures to complete | Returns `CompletableFuture<Void>`; extract values from each future |
| `anyOf(futures...)` | Completes with the **first future regardless of outcome** | Does not guarantee choosing a successful result |
| `applyToEither(other, fn)` | Consume whichever of two stages completes **normally** per API contract | Does not cancel the losing request; watch the both-fail case |
| `handle((value,error) -> ...)` | Map both success and failure outcomes | Can accidentally convert errors into success |
| `exceptionally(fn)` | Provide fallback when stage fails | Do not use by default to hide `503` or TLS errors |
| `whenComplete((value,error) -> ...)` | Observe/log/clean up on completion | Preserves prior outcome unless the observer throws |
| `orTimeout(timeout,unit)` | Fail **this future** on timeout | Does not guarantee stopping underlying I/O |
| `completeOnTimeout(value,timeout,unit)` | Complete future with fallback value on timeout | Can mask unknown downstream state |

There is no "one API fits all": pick combinators based on the result contract and error semantics, not merely concise syntax.

### 2.2. Synchronous or asynchronous stage?

```java
CompletableFuture<String> decoded = rawHttpResponse
    .thenApply(response -> parseSmallBody(response));

CompletableFuture<String> decodedElsewhere = rawHttpResponse
    .thenApplyAsync(
        response -> parseLargeBody(response), cpuExecutor);
```

`rawHttpResponse`, `parseSmallBody`, `parseLargeBody`, and `cpuExecutor` are illustrative application components. `thenApply` may run on the thread completing the previous stage, or immediately on the registering thread if already complete; **never assume it is always the main thread**. Avoid running long CPU work or blocking I/O inside callbacks without controlling the executor.

`thenApplyAsync` without an explicit executor uses `CompletableFuture`'s default async execution facility (commonly the ForkJoin common pool, with runtime-specific exceptions). For production HTTP clients, **never** treat the common pool as a safe dumping ground for thousands of blocking tasks; use a managed executor or genuine async HTTP transport.

## 3. `thenCombine` for two independent results

Two read calls can be initiated before combining:

```java
record Product(String sku, String title) {}
record Price(java.math.BigDecimal amount, String currency) {}
record ProductWithPrice(Product product, Price price) {}

CompletableFuture<Product> product =
    catalogApi.getProductAsync("sku-42");
CompletableFuture<Price> price =
    pricingApi.getPriceAsync("sku-42");

CompletableFuture<ProductWithPrice> combined =
    product.thenCombine(
        price, ProductWithPrice::new);
```

`catalogApi`/`pricingApi` are application adapters exposing async methods. They should return futures for requests already dispatched by the transport without waiting on each other in service code. `thenCombine`:

1. Invokes the `ProductWithPrice` constructor only when **both** futures succeed.
2. If one or both fail, the combined stage completes exceptionally and never creates a valid `ProductWithPrice`.
3. **Does not automatically cancel** the remaining call, even though the combined stage can no longer succeed.
4. Does not decide whether partial results are kept or discarded; that belongs to business policy.

### 3.1. Do the two futures actually run in parallel?

```java
// Not a parallel fan-out:
Product p = catalogApi.getProductBlocking("sku-42");
Price q = pricingApi.getPriceBlocking("sku-42");
return new ProductWithPrice(p, q);
```

By contrast, initiating `CompletableFuture`s from two async HTTP calls **before** `thenCombine` usually lets I/O overlap. However, if an adapter constructs a future with a supplier that only runs synchronously inside a callback, or uses a single-threaded executor for blocking HTTP calls, real parallelism may still be 1. Measure concurrency and connection pool activity rather than inferring from return types.

## 4. `thenCompose` for data-dependent chains

One call may require data returned by a previous call:

```java
CompletableFuture<CustomerDto> customer =
    orderApi.findOrderAsync("order-42")
        .thenCompose(order ->
            customerApi.findCustomerAsync(order.customerId()));
```

`OrderDto.customerId()` and `CustomerDto` belong to the application contract. If GET Order fails, the Customer lambda **does not run**. If Order succeeds and Customer fails, the final future receives Customer's failure. Using `thenApply` here would produce `CompletableFuture<CompletableFuture<CustomerDto>>`, forcing callers to unwrap two future layers and making it easy to miss inner failures.

### 4.1. A mixed sequential-and-parallel graph

A realistic workflow:

1. Fetch Order to obtain customer ID and item IDs.
2. Once Order arrives, call **Customer** and **Shipping** in parallel.
3. Combine all three results.

```java
CompletableFuture<OrderSummary> operation =
    orderApi.findOrderAsync("order-42")
        .thenCompose(order -> {
            CompletableFuture<CustomerDto> customer =
                customerApi.findCustomerAsync(order.customerId());
            CompletableFuture<ShippingDto> shipping =
                shippingApi.findShippingAsync(order.id());

            return customer.thenCombine(
                shipping,
                (c, s) -> new OrderSummary(order, c, s));
        });
```

`OrderSummary` is an application-defined DTO. This graph calls the two secondary APIs **only after Order succeeds**, while calling Customer and Shipping **independently of each other**. If you want to load both branches even when one fails, explicitly collect outcomes per branch.

```mermaid
flowchart TD
    A["GET Order"] --> B{"Order succeeded?"}
    B -->|No| E["Return Order error; skip remaining calls"]
    B -->|Yes| C["GET Customer"]
    B -->|Yes| D["GET Shipping"]
    C --> F["thenCombine: OrderSummary"]
    D --> F
```

## 5. `allOf` for three or more mandatory calls

`CompletableFuture.allOf(a,b,c)` returns a future that completes once **all** input futures complete. If at least one input fails, the combined future completes exceptionally (with the cause wrapped per `CompletableFuture` semantics).

```java
CompletableFuture<Product> product =
    catalogApi.getProductAsync("sku-42");
CompletableFuture<Price> price =
    pricingApi.getPriceAsync("sku-42");
CompletableFuture<Stock> stock =
    inventoryApi.getStockAsync("sku-42");

CompletableFuture<ProductView> view =
    CompletableFuture.allOf(product, price, stock)
        .thenApply(ignored -> new ProductView(
            product.join(), price.join(), stock.join()));
```

`Stock` and `ProductView` are application DTOs. Because `thenApply` **only runs if `allOf` succeeded**, calling `join()` on the three completed futures returns their values immediately without waiting. However, **do not** think of `allOf` as collecting all values; its own result type is `Void`.

### 5.1. Does one failure make `allOf` fail-fast?

**Do not treat `allOf` as a fail-fast/cancel-all mechanism.** Under the JDK `allOf` contract, the combined future completes when all component futures have completed; if one fails while others are still running, you must not assume `allOf` immediately cancels everything. Started branches can keep consuming connections, threads, quotas, and even perform writes.

When one API hangs indefinitely, another branch failing fast still won't finish the fan-out without proper timeouts/deadlines. Therefore:

- Configure **transport timeouts** and an **overall deadline**.
- Implement real request cancellation handles if unneeded branches must be aborted.
- Bound fan-out/concurrency instead of creating 1,000 futures at once simply because `allOf` accepts varargs.
- Do not rely solely on `allOf` to capture all failure causes: if per-branch reporting is needed, capture outcomes individually.

### 5.2. Dynamic array of futures

```java
List<CompletableFuture<Stock>> futures = itemIds.stream()
    .map(inventoryApi::getStockAsync)
    .toList();

CompletableFuture<Void> all =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new));

CompletableFuture<List<Stock>> stocks =
    all.thenApply(ignored ->
        futures.stream().map(CompletableFuture::join).toList());
```

This snippet illustrates `allOf` syntax—**not a recommendation** to call an API immediately for 10,000 item IDs. For arbitrary-sized lists, add bulkhead/admission control, bounded batching, or a downstream batch endpoint.

## 6. `anyOf`, `applyToEither`, and racing results

`anyOf` completes with the **first future** to complete, even if it completes with an **exception**:

```java
CompletableFuture<String> primary = fetchReplicaA();
CompletableFuture<String> secondary = fetchReplicaB();

CompletableFuture<Object> first =
    CompletableFuture.anyOf(primary, secondary);
```

If replica A fails to connect in 2 ms while replica B would return valid data in 15 ms, `anyOf` can **fail immediately with A's error**. It does not implement a "wait for first successful response" contract.

`applyToEither` applies a function when either stage completes **normally**:

```java
CompletableFuture<String> winner =
    primary.applyToEither(secondary, value -> value);
```

Still, handling the case where both branches fail, completion ordering, and cancellation must be tested against your target JDK version and contract. **Never use `applyToEither` by default to hedge payment POSTs**, since two requests can trigger two server-side effects. Hedging only makes sense for safe/repeatable operations with quotas/duplicate suppression and proven tail-latency benefit.

**Important:** the winning future **does not cancel** the losing request. To cancel the loser, retain handles to the HTTP calls/subscriptions and understand that cancellation is best effort; the server may already have processed it. Firing duplicate requests also consumes extra quota and retry budget.

## 7. When do `join()` and `get()` throw exceptions?

| Wait method | Normal completion | When stage fails | When caller is interrupted |
| --- | --- | --- | --- |
| `future.join()` | Returns `T` | Throws `CompletionException` (or `CancellationException`) | Does not declare `InterruptedException`; avoid using where interruptible waits are needed |
| `future.get()` | Returns `T` | Throws `ExecutionException`; cancelled → `CancellationException` | Can throw `InterruptedException` |
| `future.get(timeout,unit)` | Returns `T` if timely | Same as `get()`, plus `TimeoutException` if **caller waits too long** | Can throw `InterruptedException` |

**`TimeoutException` from `get(timeout)` does not cancel the running HTTP request.** It merely tells the caller that the result did not arrive within the wait window. Likewise, `CompletableFuture.cancel(true)` on a blocking `supplyAsync` supplier does not guarantee interrupting the supplier thread (the `mayInterruptIfRunning` flag does not interrupt running tasks the way `FutureTask` does).

### 7.1. Do not swallow the interrupt flag when waiting on a future

```java
try {
    ProductView result = view.get(3, TimeUnit.SECONDS);
    deliver(result);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationCancelledException(
        "Caller interrupted while waiting for product view", ex);
} catch (TimeoutException ex) {
    throw new RemoteAggregationTimeoutException(
        "Product view deadline exceeded", ex);
} catch (ExecutionException ex) {
    throw new RemoteAggregationException(
        "Product view failed", ex.getCause());
}
```

`OperationCancelledException`, `RemoteAggregationTimeoutException`, and `RemoteAggregationException` are application-defined exceptions. Do not collapse all three into a fake HTTP `503`; `InterruptedException` signals thread cancellation, `TimeoutException` means wait timeout, and `ExecutionException` means computation failure.

In reactive applications, **avoid blocking event-loop threads** with `get`/`join`. In imperative applications, wait at a deadline-aware boundary on a properly bounded worker pool.

### 7.2. Unwrapping future wrappers to preserve root cause

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable rootStageCause(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException ||
            current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

This helper only strips **the two `CompletableFuture` wrappers**; do not unconditionally unwrap every `getCause()`, as that can discard useful adapter context (such as partner/status/path classification). For user-facing errors, return normalized domain exceptions rather than raw downstream messages or causes.

## 8. Differences among `handle`, `exceptionally`, and `whenComplete`

### 8.1. `handle` observes both success and failure

```java
CompletableFuture<String> safeResult = httpCall
    .handle((value, error) -> {
        if (error != null) {
            return "FALLBACK";
        }
        return value;
    });
```

This turns **every error** into a normal completion returning `"FALLBACK"`. That is acceptable only when the downstream is genuinely optional and the caller knows the value is not authoritative. For payment, mandatory inventory, authentication, or quota enforcement, **this is a dangerous anti-pattern**.

### 8.2. `exceptionally` for conditional recovery

```java
CompletableFuture<Recommendations> recommendations =
    recommendationApi.findForCustomerAsync(customerId)
        .exceptionally(error -> {
            Throwable cause = rootStageCause(error);
            recordOptionalPartnerFailure(cause);
            return Recommendations.empty();
        });
```

`Recommendations.empty()` is an acceptable fallback only if the contract states **the page may render without recommendations**. Never use this fallback to mask `401` (bad token), sensitive data failures, or auditable incidents; certain errors may need to propagate instead of recovering silently.

### 8.3. `whenComplete` is suited for observation

```java
CompletableFuture<OrderDto> observed = orderFuture
    .whenComplete((order, error) -> {
        if (error == null) {
            recordPartnerSuccess("order-api");
        } else {
            recordPartnerFailure("order-api", rootStageCause(error));
        }
    });
```

`whenComplete` is primarily for metrics, tracing, and cleanup—**not for producing fallbacks**. Observers should be simple, non-blocking, and non-throwing. If an observer throws during a successful path, the resulting stage can fail because of the observer itself. Logging/metric failures should not discard business results unless required by policy.

### 8.4. A fallback is also a new HTTP call

`exceptionallyCompose(...)` can trigger a new stage on failure:

```java
CompletableFuture<PriceDto> price =
    primaryPricing.getPriceAsync(sku)
        .exceptionallyCompose(error ->
            secondaryPricing.getPriceAsync(sku));
```

This is valid only when the secondary endpoint has **identical semantics**, matching currency/published data source, and its own deadline and budget; even for equivalent replicas, avoid unbounded repeat calls. Falling back to another HTTP endpoint still increases traffic. **Never treat a fallback as free or exempt from retry/fan-out budgets.**

## 9. Explicit outcome types per branch: never turn 503 into null

When rendering **partial** results, instead of writing `exceptionally(error -> null)` and guessing whether `null` means "no data", normalize per-call success/failure status.

A simple Java 17 model:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

public record CallOutcome<T>(T value, Throwable failure) {
    public boolean successful() {
        return failure == null;
    }

    public static <T> CompletableFuture<CallOutcome<T>> capture(
            CompletableFuture<T> source) {
        return source.handle((value, error) ->
            new CallOutcome<>(
                value, error == null ? null : unwrap(error)));
    }

    private static Throwable unwrap(Throwable error) {
        Throwable cause = error;
        while ((cause instanceof CompletionException ||
                cause instanceof ExecutionException)
                && cause.getCause() != null) {
            cause = cause.getCause();
        }
        return cause;
    }
}
```

`capture(...)` turns **a branch future** into **a future that completes normally with the outcome**, even when the original call failed. Once outcomes are collected, the coordinator explicitly decides:

| Branch | Contract | On failure |
| --- | --- | --- |
| Catalog | Mandatory for title/sku | Return aggregate or not-found error per semantics |
| Pricing | Mandatory for ordering | Never return default price `0`; disallow ordering |
| Inventory | Mandatory when deciding purchasability | Never infer "in stock" from HTTP `503` |
| Recommendations | Optional for display | Render page without recommendations, attach degradation metadata |
| Reviews | Optional display block | Hide reviews section and record metric |

**Key point:** `CallOutcome(value=null, failure=null)` simply represents a *future that completed normally with null*. If the API contract guarantees a JSON object on HTTP `200`, validate **inside the adapter** and map empty bodies to `InvalidRemoteResponseException` rather than letting the coordinator misinterpret it as valid absence.

### 9.1. Combining one mandatory branch and two optional branches

```java
record ProductPage(
    ProductDto product,
    CallOutcome<ReviewsDto> reviews,
    CallOutcome<RecommendationsDto> recommendations) {}

CompletableFuture<ProductDto> product =
    catalogApi.getProductAsync("sku-42");
CompletableFuture<CallOutcome<ReviewsDto>> reviews =
    CallOutcome.capture(reviewApi.findAsync("sku-42"));
CompletableFuture<CallOutcome<RecommendationsDto>> suggested =
    CallOutcome.capture(recommendationApi.findAsync("sku-42"));

CompletableFuture<ProductPage> page =
    CompletableFuture.allOf(product, reviews, suggested)
        .thenApply(ignored ->
            new ProductPage(product.join(), reviews.join(), suggested.join()));
```

`ProductDto`, `ReviewsDto`, `RecommendationsDto`, and the API adapters follow the application contract. If `product` fails, the aggregate fails; if `reviews` fails while `product` succeeds, `ProductPage` can still be constructed carrying the reviews failure outcome.

Note that `allOf` still waits for all supplied branches to finish; for very slow optional branches, enforce **per-branch timeouts/deadlines** so the main page never waits indefinitely. Define clearly which failures may degrade and which must surface to users or operational alerts.

## 10. When all three branches fail: which error is preserved?

If `allOf(a,b,c)` fails, calling `join()` on the aggregate throws only **one exception** (possibly wrapped); it **does not automatically return a complete list of errors per service**. To investigate Catalog/Pricing/Inventory failures simultaneously:

1. Attach metrics/tracing to every HTTP attempt.
2. Use `CallOutcome.capture` on branches when **per-branch error reporting** is required.
3. Wait for all outcomes (within the deadline) and assemble a thread-safe `Map<String, PartnerFailure>` or named-branch report.
4. Select the primary error deterministically (e.g., mandatory Catalog > Pricing > Inventory, or by severity/contract) rather than relying on random timing races.
5. Never expose raw error bodies, Bearer tokens, or sensitive URI queries to end users.

```java
record FailureSummary(String partner, String category, int status) {}

// Coordination pseudocode, not a library DTO:
// capture(product), capture(price), capture(stock)
// allOf(captured...).thenApply(...)
//   -> inspect each outcome
//   -> normalize error by partner/method/actual status
//   -> apply mandatory/optional policy
//   -> return domain result or structured aggregate failure
```

**Do not call `getNow(null)` across all futures immediately after one error** and treat unfinished branches as failures. Unfinished calls must be distinguished from real failures, and waiting for all branches must still respect a deadline.

## 11. JDK HttpClient.sendAsync: fan-out without wrapping in supplyAsync

JDK `java.net.http.HttpClient` provides `sendAsync(HttpRequest, BodyHandler)`, returning `CompletableFuture<HttpResponse<T>>`. This is the natural starting point for asynchronous HTTP requests.

Do not do this:

```java
// Anti-pattern: sendAsync already returns a Future; do not dedicate
// a worker thread just to create and block on it.
CompletableFuture<HttpResponse<String>> response =
    CompletableFuture.supplyAsync(
        () -> http.sendAsync(request,
            HttpResponse.BodyHandlers.ofString()).join(),
        blockingExecutor);
```

This wastes a worker thread blocking on a future, negates async benefits, and risks thread starvation at high request volumes. **Return and compose the original future directly**, offloading only genuinely CPU-bound or blocking work.

### 11.1. Async adapter with HTTP status and JSON classification

The following snippet illustrates a reusable adapter across compositions. Remember that JDK HTTP client **does not automatically throw on HTTP 404/503**; responses must be classified by status inside the adapter.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class JsonHttpGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public JsonHttpGateway(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public <T> CompletableFuture<T> getJson(
            URI approvedUri, Class<T> bodyType) {
        HttpRequest request = HttpRequest.newBuilder(approvedUri)
            .timeout(Duration.ofSeconds(2))
            .header("Accept", "application/json")
            .GET()
            .build();

        return http.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8))
            .thenApply(response -> {
                int status = response.statusCode();
                if (status != 200) {
                    throw new CompletionException(
                        new RemoteHttpException(status));
                }
                String json = response.body();
                if (json == null || json.isBlank()) {
                    throw new CompletionException(
                        new InvalidRemoteResponseException(
                            "HTTP 200 without required JSON"));
                }
                try {
                    return mapper.readValue(json, bodyType);
                } catch (JsonProcessingException ex) {
                    throw new CompletionException(
                        new InvalidRemoteResponseException(
                            "Invalid JSON from partner", ex));
                }
            });
    }

    public static final class RemoteHttpException
            extends RuntimeException {
        private final int httpStatus;

        public RemoteHttpException(int httpStatus) {
            super("Remote HTTP status " + httpStatus);
            this.httpStatus = httpStatus;
        }
        public int httpStatus() { return httpStatus; }
    }

    public static final class InvalidRemoteResponseException
            extends RuntimeException {
        public InvalidRemoteResponseException(String message) {
            super(message);
        }
        public InvalidRemoteResponseException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

**What this example does not handle by itself:** URIs must be validated for scheme/host before calling to prevent SSRF; `ofString()` holds the full response body in memory, requiring size limits for large payloads; connection pooling, TLS, proxies, per-partner quotas, observability, auth headers, and overall deadlines must be configured at the proper layers.

### 11.2. Creating a fan-out from three real HTTP calls

```java
import java.math.BigDecimal;
import java.net.URI;
import java.util.concurrent.CompletableFuture;

record CatalogDto(String sku, String title) {}
record PriceDto(String sku, BigDecimal amount, String currency) {}
record InventoryDto(String sku, int available) {}
record ProductView(
    CatalogDto catalog, PriceDto price, InventoryDto inventory) {}

JsonHttpGateway gateway =
    new JsonHttpGateway(sharedHttpClient, jacksonObjectMapper);

CompletableFuture<CatalogDto> catalog = gateway.getJson(
    URI.create("https://catalog.partner.example/v1/products/sku-42"),
    CatalogDto.class);
CompletableFuture<PriceDto> price = gateway.getJson(
    URI.create("https://prices.partner.example/v1/prices/sku-42"),
    PriceDto.class);
CompletableFuture<InventoryDto> inventory = gateway.getJson(
    URI.create("https://stock.partner.example/v1/stock/sku-42"),
    InventoryDto.class);

CompletableFuture<ProductView> result =
    CompletableFuture.allOf(catalog, price, inventory)
        .thenApply(ignored ->
            new ProductView(
                catalog.join(), price.join(), inventory.join()));
```

`sharedHttpClient` and `jacksonObjectMapper` are configured and reused by the application. Literal URIs are used here to focus on fan-out; when SKUs come from users, validate and encode them as path variables per contract—**never concatenate untrusted input into raw URIs or switch origins arbitrarily**.

If an HTTP request returns `503`, `JsonHttpGateway` maps it to `RemoteHttpException`; if `200` has malformed JSON, it maps to `InvalidRemoteResponseException`. Both can fail the aggregate, but **must not receive the same classification** in retry policies and metrics.

## 12. Blocking RestClient + supplyAsync: use with strict bounds

Spring's `RestClient` is a **synchronous** HTTP client. If a business API in an imperative system must fan out concurrently, calls can be placed on a bounded executor:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

CompletableFuture<OrderDto> order = CompletableFuture.supplyAsync(
    () -> orderRestClient.get()
        .uri("/v1/orders/{id}", "order-42")
        .retrieve()
        .body(OrderDto.class),
    partnerBlockingExecutor);

CompletableFuture<CustomerDto> customer = CompletableFuture.supplyAsync(
    () -> customerRestClient.get()
        .uri("/v1/customers/{id}", "c-7")
        .retrieve()
        .body(CustomerDto.class),
    partnerBlockingExecutor);

CompletableFuture<AggregateDto> combined =
    order.thenCombine(customer, AggregateDto::new);
```

`orderRestClient`/`customerRestClient` are configured `RestClient` beans; `partnerBlockingExecutor` is an application-managed bounded executor. `OrderDto`, `CustomerDto`, and `AggregateDto` are application DTOs.

### 12.1. Why is a bounded executor necessary?

Each `RestClient.retrieve().body(...)` waiting on the network holds a worker thread. With 2,000 3-branch fan-out operations, blocking task demand surges; **never** create a new thread/executor per request.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor partnerBlockingExecutor =
    new ThreadPoolExecutor(
        16, 16, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
```

The 16-worker / 64-queued limit is illustrative only. Callers must handle `RejectedExecutionException` when the queue fills instead of spilling into another unbounded queue. Pool sizing must align with HTTP connection pools, per-route limits, downstream instance counts, SLAs, and quotas.

**Note:** `CompletableFuture.supplyAsync` does not make `RestClient` non-blocking. It merely moves blocking work onto another thread. If your system needs thousands of concurrent connections with few workers, consider `HttpClient.sendAsync` or `WebClient` instead of scaling executors indefinitely.

### 12.2. How are supplier failures propagated?

`HttpStatusCodeException` or `ResourceAccessException` thrown by `RestClient` causes the future to complete exceptionally. `join` usually wraps it in `CompletionException`. Never swallow errors with `.exceptionally(error -> null)` and turn `503` into "not found".

If one branch fails, the other running branch can keep executing in the executor. `combined.cancel(true)` **does not guarantee interrupting** blocking suppliers scheduled via `supplyAsync`. To abort or bound I/O, configure transport timeouts and client-provided abort/cancel handles.

## 13. Reactive WebClient: when to keep Mono instead of converting to CompletableFuture

`WebClient` uses Reactor `Mono`/`Flux`. When the entire call chain is reactive, `Mono.zip(...)` is usually more natural than converting back and forth with `CompletableFuture`:

```java
Mono<ProductView> product = Mono.zip(
    catalogWebClient.get()
        .uri("/v1/products/{sku}", "sku-42")
        .retrieve()
        .bodyToMono(CatalogDto.class),
    priceWebClient.get()
        .uri("/v1/prices/{sku}", "sku-42")
        .retrieve()
        .bodyToMono(PriceDto.class),
    stockWebClient.get()
        .uri("/v1/stock/{sku}", "sku-42")
        .retrieve()
        .bodyToMono(InventoryDto.class),
    ProductView::new);
```

`catalogWebClient`, `priceWebClient`, and `stockWebClient` are distinct `WebClient`s with their own origins and credentials. When `Mono.zip` receives an error, the combinator propagates the error and cancels sibling subscriptions per Reactor semantics; **cancelling a subscription still does not prove the server did not process the HTTP request**. If a branch completes empty (e.g., HTTP `204`), `zip` cannot emit a combined value; distinguish valid empty responses from invalid responses inside the adapter.

If you must integrate with an API accepting `CompletableFuture`, `Mono.toFuture()` bridges the two:

```java
CompletableFuture<OrderDto> future = orderWebClient.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(OrderDto.class)
    .toFuture();
```

Bridges have their own subscription/cancellation semantics and must be tested for your Reactor version. **Never treat a cancelled future as proof that a TCP socket closed or the server rolled back.** Never call `block()` on an event-loop thread to extract results early.

## 14. Timeouts and cancellation across multiple futures

When fanning out three branches, beyond per-HTTP-request timeouts, enforce a **shared overall deadline** for the logical operation. For example:

- The caller allows at most 2 seconds.
- Catalog typically takes 150 ms, Pricing 200 ms, Inventory 600 ms.
- No branch may hold a response/body indefinitely.
- Once the deadline expires, the request is no longer useful; stop triggering retries and attempt to cancel still-running I/O.

```mermaid
sequenceDiagram
    participant U as Caller
    participant F as Fan-out coordinator
    participant C as Catalog
    participant P as Pricing
    participant I as Inventory
    U->>F: load product (2s deadline)
    par Independent GETs
        F->>C: GET Catalog
        C-->>F: HTTP 200
    and
        F->>P: GET Pricing
        P-->>F: HTTP 200
    and
        F->>I: GET Inventory
        Note over I: Slow / network anomaly
    end
    Note over F: Deadline reached: mark outcome<br/>as timeout, request cancel for remaining
    F-->>U: Timed out / degraded per contract
    Note over I: Client cancel does not prove<br/>server stopped processing
```

### 14.1. `orTimeout` does not stop underlying I/O by default

```java
CompletableFuture<ProductView> viewWithDeadline =
    result.orTimeout(2, TimeUnit.SECONDS);
```

This is a **CompletableFuture state deadline**: upon expiration, the future completes exceptionally with `TimeoutException` if still incomplete. However:

- `orTimeout` mutates **the target future instance directly** (it does not return an independent wrapper copy), so all shared consumers of that future observe the timeout.
- It **does not guarantee** underlying HTTP calls are cancelled or sockets are closed.
- `thenApply`/`thenCombine` callbacks already running CPU work are not "killed" by the timeout.
- To abort network I/O, hold handles to the underlying requests or invoke appropriate cancellation APIs, accounting for races and cleanup.

`completeOnTimeout(fallback, ...)` also does not stop I/O; it can also mask `503`/latency failures behind fallback values if misused. Never substitute `Inventory(available=999)` just so an aggregate meets its deadline.

### 14.2. Do not mistake per-attempt deadlines for total deadlines

If each branch has a 1-second timeout and retries 3 attempts, a single logical call can span several seconds plus backoff. Across an entire fan-out, compute **the deadline across retries**, rather than granting the full budget at every layer.

With JDK HTTP client's `HttpRequest.Builder.timeout(...)`, set a bounded request timeout per attempt; when wrapped in retries, the **remaining time of the operation** must determine the next attempt's timeout. An HTTP `429` with a `Retry-After` exceeding the remaining deadline must stop retrying rather than sending early before the server's requested wait.

### 14.3. `cancel(true)` and side effects

`CompletableFuture.cancel(true)` on a `supplyAsync` computation usually only transitions the future state; passing `true` **does not guarantee interrupting the supplier** as `FutureTask` does. For JDK `HttpClient.sendAsync`, cancelling the future may request aborting the exchange depending on JDK/transport behavior, which must be verified per version and never implies the server never saw the request.

If you need explicit per-call cancellation handles, OkHttp exposes `Call.cancel()`. With WebClient, cancelling the subscription signals the connector to stop I/O. With blocking `RestClient`, abort capability depends on the underlying request factory; always configure connect/read timeouts.

**Practical conclusion:** result timeout, computation cancellation, and transport cancellation are **three distinct mechanisms**. Robust designs need all three when SLAs and resource limits demand it.

## 15. Limiting concurrent calls: fan-out does not mean unbounded requests

Fan-out cuts latency for **one** logical request while multiplying active HTTP calls. If an API receives 200 logical requests/second, each calling 4 downstream endpoints averaging 0.5 seconds, initial traffic can be around **800 HTTP calls/second** distributed across partners; average in-flight calls under Little's Law can approach **400** in steady state. If latency rises to 2 seconds, in-flight calls can climb to roughly 1,600 if uncapped.

This is only a capacity mental model, **not** a library benchmark. With queues, retries, multiple routes, and connection pooling, always measure real behavior.

### 15.1. Enforce limits at the right layer

| Limit | What does it protect? | Does not guarantee on its own |
| --- | --- | --- |
| **Per-partner in-flight permit** | Prevents sending too many logical calls to one partner | Does not replace max pool connections or rate limits |
| **HTTP connection pool** | Limits sockets/streams/connection acquisition | Does not necessarily limit total HTTP/2 streams or RPS |
| **Thread pool / executor queue** | Prevents worker exhaustion and unbounded blocking queues | Does not replace HTTP timeouts |
| **Rate limiter** | Attempts/requests per second | Does not cap in-flight count when latency rises |
| **Bulkhead** | Isolates a failing downstream from other partners | Does not solve idempotency |
| **Retry budget** | Extra traffic generated beyond original attempts | Does not replace concurrency/connection limits |
| **Circuit breaker** | Reduces calls to heavily failing downstreams | Does not prove the endpoint is healthy again |

With **HTTP/2 multiplexing**, active streams can exceed TCP connection counts. Never configure `maxConnections = 20` and assume the system has at most 20 concurrent HTTP requests. Behavior depends on transport, HTTP version, and stream limits.

### 15.2. An admission limiter for JDK async HTTP

Example using a shared `Semaphore` per partner. Once `24` calls are in flight, the adapter **rejects immediately** instead of piling work into an unbounded queue:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class LimitedHttpGateway {
    private final HttpClient http;
    private final Semaphore inFlight = new Semaphore(24);

    public LimitedHttpGateway(HttpClient http) {
        this.http = http;
    }

    public CompletableFuture<String> get(URI approvedUri) {
        HttpRequest request = HttpRequest.newBuilder(approvedUri)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        if (!inFlight.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException(
                    "Partner concurrency limit reached"));
        }

        CompletableFuture<HttpResponse<String>> network;
        try {
            network = http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
        } catch (RuntimeException error) {
            inFlight.release();
            return CompletableFuture.failedFuture(error);
        }

        // Attach release to the actual network future, not a dependent
        // future that the caller might cancel early.
        network.whenComplete((response, error) ->
            inFlight.release());

        return network.thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new JsonHttpGateway.RemoteHttpException(
                    response.statusCode());
            }
            return response.body();
        });
    }
}
```

**Points to note in this example:**

- `Semaphore` lives with the **adapter instance**, not recreated per request.
- `tryAcquire()` avoids blocking the caller/event loop when no slots remain. The API layer decides whether to return an overload error, apply backpressure, or use a bounded queue per architecture.
- The permit is released when the **underlying network future** completes, without waiting for parsing/aggregation; this works well to limit tracked network calls, though it **is not** an exact measurement of when the physical socket closes after cancellation.
- HTTP `503` comes from the server; `RejectedExecutionException` is a **local admission rejection** and must never be mislabeled as "partner returned 503" in metrics.
- If `sendAsync` performs internal retries or connection recovery, one permit covers multiple network exchanges. Inspect transport behavior and bound attempts.
- This snippet **does not** prevent callers from opening futures against the same partner via other adapters; true limits require sharing the same limiter.
- Keep `whenComplete` cleanup callbacks simple and free of throwing or blocking code.

For cluster-wide limits across multiple instances, 24 permits per instance do not guarantee 24 requests across the cluster. Divide quota across instances or use distributed admission/rate limiting, with clear fallback behavior if the limiter itself fails.

### 15.3. Why workers should not block waiting on semaphores en masse

```java
// Anti-pattern when running on an event loop or small common pool:
CompletableFuture.supplyAsync(() -> {
    permits.acquireUninterruptibly();
    try {
        return blockingHttpCall();
    } finally {
        permits.release();
    }
});
```

Here workers block **before even starting the HTTP call**, risking thread exhaustion that starves critical tasks such as completions or cancellations. `acquireUninterruptibly()` also ignores cancellation while waiting for a permit. If queueing is needed, use a bounded executor/async semaphore or managed bounded scheduler with deadlines and cancellation support.

## 16. Fan-out error policies: fail all, degrade, or reconcile?

Only by distinguishing **each branch's semantics** can the coordinator react properly to asynchronous outcomes.

### 16.1. Decision model

```mermaid
flowchart TD
    A["HTTP branch finishes"] --> B{"Succeeded with valid data?"}
    B -->|Yes| C["Keep branch result"]
    B -->|No| D{"Mandatory branch?"}
    D -->|No| E{"Degradable for this error?"}
    E -->|Yes| F["Record partial outcome + metric,<br/>return remaining data"]
    E -->|No| G["Escalate to aggregate failure"]
    D -->|Yes| H{"Safe to retry within<br/>budget/deadline?"}
    H -->|Yes| I["Retry at the single retry-owning layer"]
    H -->|No| G
    I --> B
    C --> J["Combine results when criteria met"]
    F --> J
```

**Choose not to degrade** when missing data makes business decisions unsafe. Price is mandatory for checkout; inventory is mandatory to promise fulfillment; "Similar products" can safely be omitted.

### 16.2. Per-branch error classification table

| Observed outcome | Meaning | Recommended handling |
| --- | --- | --- |
| HTTP `200` + valid JSON | Protocol success | Validate DTO/fields per contract |
| HTTP `204` | Success without body | Accept only for endpoints contracted as bodyless |
| HTTP `404` on mandatory lookup | Resource may not exist | Map per contract; never blindly treat all 404s as "empty" |
| HTTP `401`/`403` | Authentication/authorization | Do not mask with normal fallbacks; alert on credential issues |
| HTTP `409`/`412` | Conflict or precondition failure | Do not strip ETag and retry blindly |
| HTTP `429`/`503` | Quota/transient unavailability | Bounded retry if method allows and deadline remains |
| HTTP `502`/`504` | Gateway/upstream error | Consider budgeted retry per policy |
| DNS/TLS/connect/read timeout | Transport failure | Do not invent an HTTP status; classify separately |
| HTTP `200` with malformed JSON | Response contract violation | Do not return a fake default DTO |
| Future cancelled | Caller/coordinator no longer needs result | Stop retrying; clean up I/O |
| Local bulkhead rejection | Client-side load exceeded threshold | Shed/throttle load; do not record as partner HTTP 503 |

### 16.3. Should you wait for all results when a mandatory branch fails?

Two distinct policies exist, both valid depending on use case:

- **Wait-all:** wait for branches (within the deadline) to collect full statuses and errors; suited for batch reporting, consistency checks, and multi-source dashboards.
- **Fail-fast with cancel:** end the logical operation early when a mandatory branch fails and request cancellation of unneeded HTTP calls; suited for latency-sensitive reads, though more complex.

`CompletableFuture.allOf` provides **wait-all completion** and does not implement "fail-fast with cancel". To fail fast, write a coordinator managing single-shot completion state and holding request handles for cancellation. Cancellation still does not guarantee server rollback; **in particular, never cancel a batch of side-effecting POSTs and assume the workflow never happened**.

### 16.4. Multi-side-effect workflows need sagas or compensation

Suppose an order workflow concurrently calls:

1. Reserve inventory.
2. Deduct customer credit limit.
3. Schedule shipment.

If inventory reservation succeeds while the other two fail, `allOf` failing **does not undo** the inventory reservation. You need transactions, outboxes, sagas, compensation, or idempotency per each service's contract. HTTP futures only solve **result coordination and concurrency**—they do not replace distributed transactions.

## 17. Retries across multiple branches amplify load

A logical request fans out to 4 APIs. Each API allows up to 3 attempts; the outer controller also retries the entire aggregate 3 times. When downstreams fail under retryable conditions, **each downstream can receive up to 9 attempts**, totaling **36 network attempts** across the four destinations for a single user intent (ignoring hidden transport recovery). If the caller retries on timeout, that number grows further.

```mermaid
flowchart LR
    C["Logical request"] --> O["Outer retry<br/>max 3"]
    O --> F["Fan-out 4 APIs"]
    F --> A["API A<br/>inner max 3"]
    F --> B["API B<br/>inner max 3"]
    F --> D["API C<br/>inner max 3"]
    F --> E["API D<br/>inner max 3"]
```

When fanning out across branches:

1. Designate a **single retry owner** per downstream operation and remove overlapping application-level retries.
2. Cap **total attempts**, distinguishing max attempts (including the first) from max retries (additional attempts only).
3. Use a **retry budget** per downstream or destination group rather than creating a fresh token bucket per future.
4. Apply jitter/backoff and honor `Retry-After`; if remaining deadline is insufficient for the server-requested wait, **do not retry early**.
5. Never retry side-effecting POST/PATCH without an idempotency key/reconciliation, even on future timeout.
6. Count actual network exchanges at the HTTP stub/gateway, not merely created futures.

### 17.1. Fallbacks can also be disguised retries

```java
CompletableFuture<PriceDto> price = primaryPrice()
    .exceptionallyCompose(error -> secondaryPrice());
```

If `secondaryPrice()` calls the exact same endpoint via a different SDK, this is **an extra network attempt**, even though the method name doesn't say "retry". If the fallback calls two price endpoints with **inconsistent data**, it can also yield conflicting results. Ensure equivalent contracts, currencies/timestamps, and budgets when fallbacks are permitted.

## 18. Observability when aggregating multiple HTTP calls

A fan-out must preserve **correlation between the logical request and every HTTP attempt**. To diagnose high p99, you need to see which branch was slow, which timed out, which connection pool had pending waits, and whether hidden retries occurred.

| Metric / attribute | Focus |
| --- | --- |
| `aggregate_requests_total` | Count of logical fan-out operations |
| `aggregate_duration_seconds` | Total latency returning combined/partial/error result |
| `branch_requests_total{partner,operation,outcome}` | Frequency per branch and outcome type |
| `branch_duration_seconds{partner,operation}` | Latency per downstream call |
| `http_attempts_total{partner,method}` | Network attempts, when transport is instrumented |
| `retry_attempts_total` | Additional attempts; do not count initial fan-out calls as retries |
| `partial_results_total` | Aggregates returning partial data |
| `branch_timeout_total` / `cancel_requested_total` | Timeouts and cancellation requests (not proof socket closed) |
| `pool_leased`, `pool_pending`, `executor_queue_depth` | Resource contention levels |
| `admission_rejected_total` | Calls rejected by bulkhead/queue |

### 18.1. One trace can span multiple parallel branches

```text
trace_id=trace-abc
logical_operation=product-view
aggregate_status=degraded
aggregate_duration_ms=640

branch=catalog  method=GET route=/v1/products/{sku}
  outcome=success http_status=200 duration_ms=125 attempt=1

branch=pricing  method=GET route=/v1/prices/{sku}
  outcome=success http_status=200 duration_ms=205 attempt=1

branch=reviews  method=GET route=/v1/reviews/{sku}
  outcome=timeout http_status=absent duration_ms=600
```

This is an **illustrative log format**, not fixed Micrometer/Spring metric names. Never put raw SKUs, customer IDs, Bearer tokens, cookies, sensitive URI queries, or JSON responses into metric labels.

### 18.2. ThreadLocal/MDC does not automatically follow CompletableFuture

`thenApply`/`whenComplete` callbacks can execute on different threads. With SLF4J MDC/`ThreadLocal`, context from the caller thread **does not automatically** appear inside every callback. Use your framework's context propagation/instrumentation or pass immutable context explicitly.

Never store "current user/token/trace" in a static mutable field for callbacks to read; concurrent logical requests will overwrite each other and can **leak credentials across tenants**. With Spring Security, configure security context propagation to match the real execution model rather than assuming `CompletableFuture` handles it.

### 18.3. Distinguish retries from fan-out

Three initial HTTP requests to three distinct partners in a product view are **normal fan-out**, not an amplification ratio of 3. Retries occur only when a branch makes additional attempts to succeed. Use low-cardinality operation keys and partner labels to distinguish them.

## 19. Testing CompletableFuture without relying on scheduling luck

Split tests into two layers:

- **Deterministic unit tests** using `new CompletableFuture<>()`, `complete`, `completeExceptionally`, and latches: verify combinators, error policies, and cancellation semantics without network dependencies.
- **Integration tests with a real HTTP stub**: verify `sendAsync`, HTTP status codes, request counts, timeouts/bodies, and adapter error preservation. For TLS/proxies/resets, add an HTTPS stub or transport-level fault injection.

### 19.1. JUnit 5: `thenCombine` completes only after both results arrive

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class CompletableFutureCombineTest {
    @Test
    void combinesOnlyAfterBothFuturesSucceed() {
        CompletableFuture<String> product = new CompletableFuture<>();
        CompletableFuture<Integer> quantity = new CompletableFuture<>();

        CompletableFuture<String> view = product.thenCombine(
            quantity, (name, count) -> name + ":" + count);

        quantity.complete(7);
        assertFalse(view.isDone());

        product.complete("sku-42");
        assertEquals("sku-42:7", view.join());
    }
}
```

No `Thread.sleep` is needed to hope one future finishes first. The test controls completion order explicitly via `complete(...)`.

### 19.2. JUnit 5: `allOf` does not cancel siblings when one branch fails

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class CompletableFutureAllOfTest {
    @Test
    void waitsForOtherBranchAfterOneFails() {
        CompletableFuture<String> failed = new CompletableFuture<>();
        CompletableFuture<String> stillPending = new CompletableFuture<>();

        CompletableFuture<Void> all =
            CompletableFuture.allOf(failed, stillPending);

        failed.completeExceptionally(
            new IllegalStateException("pricing HTTP 503"));

        assertFalse(all.isDone());
        assertFalse(stillPending.isCancelled());

        stillPending.complete("catalog OK");

        assertThrows(CompletionException.class, all::join);
        assertFalse(stillPending.isCancelled());
    }
}
```

This test proves what **does not** happen: `allOf` does not cancel the remaining branch. If your design requires fail-fast cancellation, the coordinator must implement it explicitly and verify network cancellation in tests.

### 19.3. JUnit 5: capturing an optional branch's failure

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class CallOutcomeTest {
    @Test
    void capturesOptionalBranchFailureWithoutLosingItsCause() {
        CompletableFuture<String> reviews =
            CompletableFuture.failedFuture(
                new IllegalArgumentException("unexpected payload"));

        CallOutcome<String> outcome =
            CallOutcome.capture(reviews).join();

        assertFalse(outcome.successful());
        assertNull(outcome.value());
        assertInstanceOf(
            IllegalArgumentException.class, outcome.failure());
    }
}
```

Never use `CallOutcome` from an optional branch to treat a **mandatory** branch failure as "success". The coordinator decides based on policy, not merely because `capture(...)` causes the outer future to complete normally.

### 19.4. HTTP stub: testing fan-out and a real HTTP 503

Example using **JUnit 5 + OkHttp MockWebServer** and JDK `HttpClient.sendAsync`. Routing via `Dispatcher` keeps the test **independent of request arrival order**. This test avoids Jackson and focuses on transport/status/aggregation:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class AsyncHttpFanoutTest {
    static CompletableFuture<String> getBody(
            HttpClient http, URI uri) {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(2))
            .GET()
            .build();
        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
            .thenApply(response -> {
                if (response.statusCode() != 200) {
                    throw new CompletionException(
                        new JsonHttpGateway.RemoteHttpException(
                            response.statusCode()));
                }
                return response.body();
            });
    }

    @Test
    void allThreeIndependentGetRequestsReachHttpServer()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return switch (request.getPath()) {
                    case "/catalog" -> new MockResponse()
                        .setResponseCode(200).setBody("CAT");
                    case "/pricing" -> new MockResponse()
                        .setResponseCode(200).setBody("PRICE");
                    case "/stock" -> new MockResponse()
                        .setResponseCode(200).setBody("STOCK");
                    default -> new MockResponse().setResponseCode(404);
                };
            }
        });
        server.start();

        try {
            HttpClient http = HttpClient.newHttpClient();
            CompletableFuture<String> catalog =
                getBody(http, server.url("/catalog").uri());
            CompletableFuture<String> pricing =
                getBody(http, server.url("/pricing").uri());
            CompletableFuture<String> stock =
                getBody(http, server.url("/stock").uri());

            CompletableFuture<String> combined =
                CompletableFuture.allOf(catalog, pricing, stock)
                    .thenApply(ignored -> String.join(
                        "+", catalog.join(), pricing.join(), stock.join()));

            assertEquals(
                "CAT+PRICE+STOCK",
                combined.get(5, java.util.concurrent.TimeUnit.SECONDS));
            assertEquals(3, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void a503FromOneBranchDoesNotBecomeSuccessfulData()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                if ("/pricing".equals(request.getPath())) {
                    return new MockResponse().setResponseCode(503)
                        .setBody("Service Unavailable");
                }
                return new MockResponse()
                    .setResponseCode(200).setBody("OK");
            }
        });
        server.start();

        try {
            HttpClient http = HttpClient.newHttpClient();
            CompletableFuture<String> catalog =
                getBody(http, server.url("/catalog").uri());
            CompletableFuture<String> pricing =
                getBody(http, server.url("/pricing").uri());
            CompletableFuture<String> stock =
                getBody(http, server.url("/stock").uri());

            CompletableFuture<Void> all =
                CompletableFuture.allOf(catalog, pricing, stock);

            assertThrows(
                java.util.concurrent.ExecutionException.class,
                () -> all.get(
                    5, java.util.concurrent.TimeUnit.SECONDS));
            assertEquals(3, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

With the HTTP stub, the three requests can hit the server in **any order**; `Dispatcher` responds by path while `allOf` synchronizes the results. The second test proves an HTTP `503` is not silently parsed as a valid body, while all three original requests were dispatched. Do not add retries to this test unless specifically testing a retry policy.

**Test note:** This assumes a MockWebServer version exposing `okhttp3.mockwebserver` and `Dispatcher`. Adjust packages/APIs if your dependency differs. Tight timeouts can flake on slow CI hosts; inject controllable clocks/schedulers for deterministic timing tests.

### 19.5. Mandatory timeout and cancellation test cases

| Scenario | What to verify |
| --- | --- |
| One future completes immediately, two are slow | `thenCombine`/`allOf` never reads incomplete values |
| One branch completes exceptionally | Mandatory aggregate fails; optional branch preserves `CallOutcome.failure` |
| One branch never completes | Overall deadline terminates logical operation without hanging caller |
| `allOf` with one branch failing | Does not cancel siblings; `allOf` is not mistaken for fail-fast |
| `anyOf` with one branch failing early | Does not confuse early failure with "first success" |
| `get(timeout)` expires | Caller stop waiting; HTTP I/O may still run |
| `CompletableFuture.cancel(true)` on blocking supplier | Do not assume supplier thread is necessarily interrupted |
| Cancellation races with response completion | Terminal state decided once; response/stream cleaned up |
| Branch returns HTTP `503` | Real HTTP status preserved, not misclassified as TLS/timeout |
| TLS handshake, connect timeout, or reset | Never invent an HTTP status when no response arrived |
| `200` empty body or malformed JSON | Adapter reports invalid response when contract requires DTO |
| 100 concurrent logical requests | Bulkhead/queue bounded; unbounded requests prevented |
| Connection pool exhausted | Pending acquire measured; failure classified as local resource pressure |
| POST succeeds on server then response drops | Side effect not blindly retried on future timeout |
| Fallback calls a secondary endpoint | Real requests counted; retry/fallback budget honored |
| Trace crosses multiple callbacks | No request context or credential leakage across futures |

Mocking Java stages tests combinator logic; HTTP stubs test real requests; fault-injection/proxy/HTTPS stubs verify TLS, stale connections, socket resets, mTLS, streaming cancellation, and production transport behavior. Never run fault injection against unauthorized production partner APIs.

## 20. Case study: a high-load product screen

### 20.1. Requirements

A BFF API serves 400 requests/s for a product screen. Each screen needs:

| Downstream | Mandatory? | Typical latency (assumed) | SLA / reliability |
| --- | --- | --- | --- |
| Catalog | Yes | 100 ms | Missing product yields error / not-found |
| Pricing | Yes | 170 ms | Never substitute a fake price |
| Inventory | Yes if purchasing enabled | 240 ms | On stock failure, disable purchase button or mark unconfirmed |
| Reviews | No | 350 ms | May hide reviews block |

Sequentially, typical latency totals around `860ms` before overhead. Parallel fan-out cuts latency when branches are independent, yet pre-retry load equals **4 × 400 = 1,600 downstream calls/s** across the four APIs.

### 20.2. Recommended design

1. Create reusable HTTP clients and connection pools **per partner**, keeping credentials isolated.
2. Start Catalog/Pricing/Inventory/Reviews independently, each with contract-compliant URI, headers, and timeouts.
3. Catalog/Pricing are mandatory; Inventory follows an explicit policy: either fail the page or degrade to **UNKNOWN/UNAVAILABLE**, **never** assuming in-stock.
4. Wrap Reviews in `CallOutcome` with a timeout shorter than the page deadline; record metrics on failure without exposing raw messages.
5. Enforce an overall deadline for the logical operation so retries cannot exceed the SLA.
6. Bound in-flight calls per partner, shedding/throttling when the bulkhead fills.
7. Retry GETs only on truly transient errors within a retry budget and deadline; never stack retries at both gateway and adapter.
8. Propagate trace IDs and branch spans; monitor p95/p99 per downstream.

### 20.3. Business outcomes on failure

| Scenario | Required outcome |
| --- | --- |
| All four APIs return valid `200` | Full product view |
| Reviews `503`, three mandatory branches succeed | Product view without reviews, carrying degraded metadata |
| Pricing `503` | Never return price 0; aggregate fails or shows price unavailable per contract |
| Inventory timeout | Stock status unconfirmed; never mark `available=true` |
| Catalog `404` per contract | Not-found; skip secondary branches if workflow sequencing allows |
| Everything slows as pools exhaust | Admission control / load shedding; do not spike attempts unboundedly |
| Caller cancels before page returns | Attempt to abort running I/O; do not schedule new retries |

### 20.4. Adjusting the architecture when Catalog drives the path

If Pricing/Inventory/Reviews are useless when Catalog does not exist, you can call Catalog **first** and fan out the remaining three branches afterward. This cuts downstream calls when Catalog frequently returns `404`, at the expense of one sequential hop adding to happy-path latency.

This is a trade-off:

- **Immediate parallel:** faster on the happy path, extra calls when products do not exist.
- **Catalog then fan-out:** saves resources on high not-found rates, adds Catalog's latency to successful requests.

Base the decision on real not-found rates, latencies, downstream quotas/load, and costs; there is no universal answer.

## 21. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `Future.get()` between future creations | HTTP calls become sequential | Start independent futures first, then combine |
| Wrapping `HttpClient.sendAsync(...).join()` in `supplyAsync` | Wastes a worker waiting on I/O | Return the stage from `sendAsync` directly |
| Assuming failed `allOf` cancels every branch | Siblings keep consuming network/threads | Explicit cancellation policy + retain request handles |
| Assuming `allOf` returns `List<T>` | Wrong type, values lost | Read original futures after `allOf` succeeds |
| Using `anyOf` expecting "first success" | Fast error beats slow valid result | Choose proper combinator/hedging policy |
| `exceptionally(error -> null)` on every HTTP call | Masks `503`/auth/schema errors as empty data | Typed `CallOutcome`, explicit mandatory/optional policy |
| Calling `join()` on an event loop | Blocks execution path, risks starvation | Mono composition or async stages |
| Blocking `supplyAsync` on unbounded common pool | Starvation / unmanageable queueing | Managed bounded executor |
| Spawning 10,000 futures at once | HTTP storm, pool pending queue, OOM | Bulkhead/admission, controlled batching |
| Treating `get(timeout)` as closing the socket | Late HTTP call continues running | Transport timeouts + cancel handles |
| Assuming `CompletableFuture.cancel(true)` interrupts supplier | Blocking worker may keep running | Actual cancellation handle / transport timeout |
| Setting per-attempt timeouts without an overall deadline | Fan-out + retries breach SLO | Overall deadline wrapping all branches and retries |
| Storing MDC/tokens in static fields | Cross-request context mix-ups, credential leaks | Proper context propagation, per-call state |
| Fanning out multiple write POSTs without compensation | Partial commits / duplicate side effects | Sagas/outbox/idempotency, reconciliation |
| Not counting fallback calls as network traffic | Load increases unseen by metrics | Count attempts/fallbacks/hedging |
| Building default DTO when `200` JSON misses fields | Hides partner contract violations | Validate responses in adapters |
| Catching `CompletionException` and logging raw cause/message | Can leak URLs/queries/tokens | Normalize category/status/trace, redact |
| Mocking futures only without HTTP stub tests | Misses request headers, status, transport bugs | Combine unit, integration, and fault-injection tests |

## 22. Self-check exercises

**Q1.** Three GET calls take 100 ms, 200 ms, and 400 ms and are independent. Compare sequential vs. parallel execution.

**Hint:** Sequential is around 700 ms; ideal parallel is around 400 ms before queues, pools, connection setup, parsing, and scheduling. Concurrent load increases and must be bounded.

**Q2.** `CompletableFuture.allOf(a,b,c)` is waiting; `a` throws while `b` and `c` are still pending. Does `allOf` cancel the other two branches?

**Answer:** No. Never rely on `allOf` for fail-fast or cancel-all behavior. Cancellation requires retaining I/O handles, deadlines, and an explicit policy.

**Q3.** An Order method returns `CompletableFuture<OrderDto>`, and Customer must then be called with Order's `customerId`. Choose `thenApply` or `thenCompose`?

**Answer:** `thenCompose`, because the Customer call returns another future depending on Order. `thenApply` would produce a nested future if returning a `CompletableFuture` directly.

**Q4.** Recommendations returns `503` while Catalog/Pricing succeed. Should the product page still be returned?

**Answer:** Possibly, if Recommendations is declared **optional**, degraded cleanly, and metered. Never apply that rule to checkout pricing or mandatory stock checks.

**Q5.** Given `anyOf(primary, backup)`, `primary` fails immediately while `backup` would succeed in 20 ms. Will `anyOf` reliably return `backup`'s result?

**Answer:** No. `anyOf` completes on whichever future finishes first, including exceptional completion. A "first success" policy requires a dedicated, tested combinator and loser control.

**Q6.** `future.orTimeout(1, SECONDS)` throws a timeout after one second. Does that guarantee the JDK HTTP socket or `supplyAsync` supplier has stopped?

**Answer:** No. The future timeout may only update the future's result state; dedicated HTTP request timeouts, cancellation handles, and cleanup are still required.

**Q7.** A user request calls four partners; each partner adapter retries up to three attempts, and the gateway retries the entire aggregate three times. How many times can each partner be called?

**Answer:** Up to `3 × 3 = 9` attempts **per partner**, potentially `36` calls across four destinations assuming every failure triggers full retries. Never omit idempotency, budgets, or deadlines.

**Q8.** A `CompletableFuture<OrderDto>` branch completes normally with `null`. Can you infer the order does not exist?

**Answer:** No. `null` is merely a stage value. Inspect the HTTP status and contract: `204` may be valid for bodyless APIs, whereas an empty body on a `200` GET requiring a JSON object is an invalid remote response.

**Q9.** Spring `RestClient` is blocking. Does wrapping every request in `CompletableFuture.supplyAsync(...)` make network I/O non-blocking?

**Answer:** No. Worker threads still block on I/O. It only offloads blocking work, requiring bounded executors and timeouts/pools; use genuine async HTTP transport when high concurrency is needed.

## 23. Pre-production checklist

### CompletableFuture orchestration

- [ ] Distinguished **independent**, **dependent**, **mandatory**, and **optional** calls.
- [ ] Used `thenCompose` for dependent stages and `thenCombine`/`allOf` for independent results.
- [ ] Did not substitute `anyOf` for "first successful result".
- [ ] Did not assume `allOf` fails fast, cancels siblings, or returns combined values directly.
- [ ] Used typed outcomes for partial results instead of masking HTTP/transport errors as `null`.
- [ ] Validated bodies/DTOs per contract, distinguishing invalid `200`, valid `204`, and endpoint-specific `404`.
- [ ] Used `get()/join()` only at appropriate imperative boundaries; never blocked event loops.

### Load, timeouts, and safety

- [ ] HTTP clients reused; origins/credentials/SSL trust isolated per partner.
- [ ] Bounded in-flight requests, pool/acquisition waits, executors/queues, and quotas.
- [ ] Overall deadline covers all branches, retries, backoff, and queue waits.
- [ ] `orTimeout`/`cancel` not mistaken for guaranteed I/O closure or business rollback.
- [ ] On caller cancel/interrupt, no new retries launched; late responses cleaned up.
- [ ] No side-effecting POST/PATCH fan-out without idempotency/sagas/reconciliation.
- [ ] Single retry owner, max attempts, and budget aligned across gateway/SDK/transport.
- [ ] Verified jittered backoff and that `Retry-After` never violates deadlines.

### Observability and testing

- [ ] Metrics cover logical operations, branch outcomes, timeouts, partial results, pool pressure, and retry attempts.
- [ ] Traces/correlation flow across async callbacks via proper propagation without naive `ThreadLocal` assumptions.
- [ ] Logs/metrics exclude tokens, cookies, raw URL queries, user IDs, and sensitive transaction JSON.
- [ ] Unit tests drive futures deterministically via `complete`/`completeExceptionally`/latches, minimizing sleep-based races.
- [ ] HTTP stub tests verify request counts, HTTP statuses, headers, JSON/bodies, `503` errors, and timeouts.
- [ ] Fault-injection/HTTPS tests cover TLS, resets, stale connections, slow bodies, and cancellation.
- [ ] Load tests exercise concurrent fan-out and retries, measuring p95/p99, queues, in-flight counts, and memory.

**Takeaway:** `CompletableFuture` helps **overlap independent HTTP requests**, **chain dependent work**, and **aggregate outcomes from multiple sources**. Yet reliability never comes from `allOf` alone: you must define **mandatory vs. optional** semantics, preserve **per-branch HTTP statuses and errors**, enforce **layered deadlines and cancellation**, **bound concurrency and pools**, **retry safely**, and **verify real network call counts**. Design the aggregated result around the business contract first, then choose the right combinators.
