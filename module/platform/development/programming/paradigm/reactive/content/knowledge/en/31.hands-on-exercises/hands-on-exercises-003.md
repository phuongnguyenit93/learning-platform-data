# Hands-on Exercise

## Aggregating Multiple APIs with Concurrency Limits and Timeouts

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This exercise applies those skills to a common scenario: an endpoint must call multiple APIs to build an aggregated response, process multiple identifiers within the same request, and still keep concurrent calls and waiting times within defined bounds.

The running example is an API that builds a list of product information. For each product ID, the system needs basic details from Catalog, price from Pricing, and stock quantity from Inventory. These three independent calls can run concurrently to reduce wait time. However, if a request contains many product IDs and each ID calls three services, outbound call volume can grow very rapidly. We need to limit concurrency, set timeouts at the right boundaries, and decide clearly how to handle a failing source.

The goal is not merely writing `Mono.zip` and `flatMap`. We need to understand which unit of work the concurrency limit applies to, whether a timeout measures a single call or the entire batch, how an error in one item affects the remaining items, and how cancellation propagates to active APIs.

### Learning Objectives

After this lesson, you will be able to:

- Aggregate results from multiple independent APIs using `Mono.zip`.
- Process multiple identifiers with concurrency-bounded `flatMap` or `flatMapSequential`.
- Distinguish per-batch concurrency from application-wide load limits.
- Set timeouts for individual APIs, a single aggregated item, and the entire batch.
- Combine bounded retries, backoff, and conditional fallbacks.
- Choose between an all-or-nothing policy and partial results according to the business contract.
- Understand cancellation when a timeout or error occurs in one branch.
- Test concurrency, timeouts, ordering, and cancellation using `StepVerifier`.
- Measure metrics to tune concurrency against connection pools and dependency capacity.

## 1. Problem to Solve

An endpoint receives a list of product IDs and returns aggregated information:

- The Catalog API returns name, description, and display status.
- The Pricing API returns the current price.
- The Inventory API returns available sellable quantity.
- The service combines the three results into a `ProductView`.

When processing a single product, the three independent APIs can be combined with `Mono.zip`. However, a request can contain many products. Calling each product sequentially yields latency close to the sum of all calls. Calling everything concurrently without limits can send too many requests to dependencies.

~~~mermaid
flowchart TD
    A[List of product IDs] --> B[Limit in-flight products]
    B --> C[Product 1]
    B --> D[Product 2]
    B --> E[Product N]
    C --> F1[Catalog]
    C --> F2[Pricing]
    C --> F3[Inventory]
    D --> G1[Catalog]
    D --> G2[Pricing]
    D --> G3[Inventory]
    E --> H1[Catalog]
    E --> H2[Pricing]
    E --> H3[Inventory]
    F1 --> I[Aggregate ProductView]
    F2 --> I
    F3 --> I
~~~

For each product, the three APIs can be called in parallel. Across products, we bound the number of active workflows. Thus, the wait time for one product stays close to the slowest of the three APIs, while the number of concurrent workflows remains controlled.

### Result Contract

In this lesson, assume:

- Catalog and Pricing are required data.
- Inventory may use the latest cached value if the service is temporarily unavailable.
- If Catalog cannot find the product, that item is a business error.
- If a required item fails, the batch fails as a whole by default.
- Batch requests have a bounded size, for example at most 50 IDs.
- Clients need results in the order of the input IDs.

These assumptions govern how `zip`, fallbacks, and order-preserving operators are used. In another system, the contract might allow partial results or skipping invalid products; in that case, the pipeline must express that policy explicitly.

## 2. Declaring Data Types and API Clients

Use dedicated data types to represent responses from each API:

~~~java
record Product(
    String id,
    String name,
    String description
) {}

record Price(
    BigDecimal amount,
    String currency
) {}

record Stock(
    int available
) {
    static Stock unavailable() {
        return new Stock(0);
    }
}

record ProductView(
    String id,
    String name,
    String description,
    BigDecimal price,
    String currency,
    int available
) {}
~~~

Clients return a `Publisher` rather than subscribing themselves:

~~~java
interface CatalogClient {
    Mono<Product> find(String productId);
}

interface PricingClient {
    Mono<Price> currentPrice(String productId);
}

interface InventoryClient {
    Mono<Stock> availableStock(String productId);
}

interface InventoryCache {
    Mono<Stock> latestKnownStock(String productId);
}
~~~

Each method returns `Mono` because one product ID corresponds to at most one response per API. If an API returns a list of multiple records, you can use `Flux` and aggregate or bound the data per contract.

Do not call `block()` to fetch responses inside the service. API calls should be composed into the pipeline so the caller can control timeouts, errors, demand, and cancellation.

## 3. Aggregating Three APIs with Mono.zip

Catalog, Pricing, and Inventory are independent once the product ID is known. We can subscribe to all three sources and combine their results with `Mono.zip`:

~~~java
Mono<ProductView> loadOne(String productId) {
    return Mono.zip(
        catalogClient.find(productId),
        pricingClient.currentPrice(productId),
        inventoryClient.availableStock(productId)
    )
    .map(tuple -> {
        Product product = tuple.getT1();
        Price price = tuple.getT2();
        Stock stock = tuple.getT3();

        return new ProductView(
            product.id(),
            product.name(),
            product.description(),
            price.amount(),
            price.currency(),
            stock.available()
        );
    });
}
~~~

Upon subscription, the input publishers to `zip` are subscribed to. Each source emits one value; once all three values are available, the mapper builds `ProductView`.

If one source emits an error, `zip` propagates the error downstream and cancels the remaining sources it manages. If a source completes empty before emitting a value, `zip` may complete empty because it cannot construct a complete tuple.

### Handling Empty Sources

You must define what an empty response means:

- An empty Catalog response usually means the product does not exist; it should be converted into a business error.
- An empty Pricing response may be a data error if every product must have a price.
- An empty Inventory response may mean stock information is missing and use a default value if business rules allow it.

For example:

~~~java
Mono<Product> product =
    catalogClient.find(productId)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(productId)
        ));

Mono<Price> price =
    pricingClient.currentPrice(productId)
        .switchIfEmpty(Mono.error(
            new PriceUnavailableException(productId)
        ));

Mono<Stock> stock =
    inventoryClient.availableStock(productId)
        .defaultIfEmpty(Stock.unavailable());
~~~

Then combine the three `Mono` instances:

~~~java
return Mono.zip(product, price, stock)
    .map(tuple -> toView(tuple.getT1(), tuple.getT2(), tuple.getT3()));
~~~

Do not apply `defaultIfEmpty` arbitrarily. A default value is valid only when it has business meaning. Substituting a price of 0 for a Pricing failure could cause the system to display an incorrect price.

## 4. Setting Timeouts for Individual APIs

A slow dependency can hold up the entire workflow. Set a dedicated timeout on each call to cap waiting time and help identify which source caused the slowdown:

~~~java
private static final Duration API_TIMEOUT =
    Duration.ofMillis(250);

Mono<Product> product =
    catalogClient.find(productId)
        .timeout(API_TIMEOUT);

Mono<Price> price =
    pricingClient.currentPrice(productId)
        .timeout(API_TIMEOUT);

Mono<Stock> stock =
    inventoryClient.availableStock(productId)
        .timeout(API_TIMEOUT);
~~~

Because the three calls run concurrently inside `zip`, the aggregation duration is not the sum of the three timeouts. If each API completes in 100 ms, the aggregation step can usually finish around 100 ms plus overhead. If one API takes longer than 250 ms, that branch times out and the aggregated result fails, unless a fallback is present.

The timeout here limits how long each `Publisher` is waited on. It does not guarantee the remote server has stopped processing. A reactive client can cancel the request or stop consuming the response; the target service may already have received the request and continued executing the work.

### Using a Helper for Uniform Policy Application

You can encapsulate the timeout in a helper:

~~~java
private <T> Mono<T> withApiTimeout(
    Supplier<Mono<T>> request
) {
    return Mono.defer(request)
        .timeout(API_TIMEOUT);
}
~~~

`Mono.defer` invokes the supplier on subscription. This ensures each subscription or retry creates the `Publisher` at execution time rather than invoking the client method eagerly during pipeline assembly.

Usage:

~~~java
Mono<Product> product =
    withApiTimeout(() -> catalogClient.find(productId));

Mono<Price> price =
    withApiTimeout(() -> pricingClient.currentPrice(productId));

Mono<Stock> stock =
    withApiTimeout(() -> inventoryClient.availableStock(productId));
~~~

Even if a client already returns a lazy `Publisher`, wrapping with `defer` remains helpful when you want the helper to control when the method is invoked and recreate the `Publisher` on retries.

## 5. Bounded Retries for Transient Failures

Some failures are transient: connection resets, gateways returning 503, or brief timeouts. You can retry with backoff and a maximum attempt limit:

~~~java
private <T> Mono<T> callWithRetry(
    Supplier<Mono<T>> request
) {
    return Mono.defer(request)
        .timeout(API_TIMEOUT)
        .retryWhen(
            Retry.backoff(1, Duration.ofMillis(50))
                .maxBackoff(Duration.ofMillis(100))
                .jitter(0.5)
                .filter(this::isTransientFailure)
        );
}
~~~

In this example, an API has at most one retry after the initial attempt. `timeout` precedes `retryWhen`, so each attempt has its own timeout. Total duration can include the first attempt, backoff delay, and retry attempt.

The error classifier must follow the dependency contract:

~~~java
private boolean isTransientFailure(Throwable error) {
    return error instanceof TimeoutException
        || error instanceof WebClientRequestException
        || error instanceof ServiceUnavailableException;
}
~~~

Do not retry errors that generally cannot be resolved by repeating the same request, such as:

- Product does not exist.
- Malformed request.
- Unauthorized or forbidden access.
- Business rule rejection.
- Input validation failure.

Retrying read operations is generally easier to control than write operations. For write APIs, a timeout can happen after the server has already committed. Before retrying, you need an idempotency key or status lookup mechanism to avoid duplicate side effects.

### Per-Attempt Timeout vs. Total Budget Timeout

The two timeout placements have different meanings:

~~~java
// Timeout per attempt; retries can extend total duration.
Mono<Response> perAttempt =
    Mono.defer(this::callRemote)
        .timeout(API_TIMEOUT)
        .retryWhen(retryPolicy);
~~~

~~~java
// Timeout covering all attempts and backoff intervals.
Mono<Response> totalBudget =
    Mono.defer(this::callRemote)
        .retryWhen(retryPolicy)
        .timeout(Duration.ofMillis(700));
~~~

You can combine both: a short timeout per attempt and an outer timeout for the overall budget. If the total deadline expires before retries finish, the outer timeout cancels the active chain.

## 6. Combining APIs with Retry, Timeout, and Fallback

We can apply policies per dependency. In this example, Catalog and Pricing are mandatory; Inventory has a cache fallback when encountering transient infrastructure failures:

~~~java
private Mono<Product> loadProduct(String id) {
    return callWithRetry(() -> catalogClient.find(id)
        .switchIfEmpty(Mono.error(new ProductNotFoundException(id))));
}

private Mono<Price> loadPrice(String id) {
    return callWithRetry(() -> pricingClient.currentPrice(id)
        .switchIfEmpty(Mono.error(new PriceUnavailableException(id))));
}

private Mono<Stock> loadStock(String id) {
    return callWithRetry(() -> inventoryClient.availableStock(id))
        .onErrorResume(
            this::isInventoryFallbackEligible,
            error -> inventoryCache.latestKnownStock(id)
                .switchIfEmpty(Mono.error(error))
        )
        .defaultIfEmpty(Stock.unavailable());
}
~~~

`isInventoryFallbackEligible` should accept only errors where the cache is a safe substitute, such as timeouts or service unavailability. Do not use a cache to mask data errors or business errors.

Aggregation method:

~~~java
private Mono<ProductView> loadOne(String id) {
    return Mono.zip(
        loadProduct(id),
        loadPrice(id),
        loadStock(id)
    )
    .map(tuple -> toView(
        tuple.getT1(),
        tuple.getT2(),
        tuple.getT3()
    ))
    .timeout(ITEM_TIMEOUT)
    .onErrorMap(error ->
        new ProductAggregationException(id, error)
    );
}
~~~

`ITEM_TIMEOUT` wraps all three branches. It protects a single product's workflow even when individual timeouts and retries add up to too long. When this outer timeout triggers, active branch subscriptions receive cancellation.

Do not use a single blanket fallback around the entire `zip` when each API has different semantics. A fallback for Inventory may be valid, whereas a fallback for Catalog or Pricing might produce incorrect data.

## 7. Processing Multiple Product IDs with Bounded Concurrency

Once `loadOne(id)` is ready, we need to process a list of IDs. `flatMap` allows multiple inner publishers to run concurrently and accepts a concurrency limit parameter:

~~~java
Flux<ProductView> views =
    Flux.fromIterable(productIds)
        .flatMap(this::loadOne, 6);
~~~

The parameter `6` bounds how many inner publishers from `loadOne` can be active concurrently within this subscription. As one product completes, `flatMap` can subscribe to the next product.

Because each `loadOne` calls three APIs simultaneously, a concurrency of 6 can produce up to roughly 18 active API calls for one batch, assuming all branches are running. This is an often-overlooked point: `flatMap`'s concurrency limits per-product workflows, not the total number of HTTP requests across all dependencies.

### Choosing Concurrency Based on Fan-Out

If each item calls three APIs in parallel:

| Concurrent product workflows | Fan-out per product | Estimated max concurrent API calls |
|---:|---:|---:|
| 2 | 3 | 6 |
| 4 | 3 | 12 |
| 6 | 3 | 18 |
| 10 | 3 | 30 |

This is an approximate bound for a single batch subscription. Multiple concurrent HTTP requests reaching the application multiply this number further. If 20 clients send batches at once and each batch has concurrency 6, potential load can reach around 360 concurrent API calls.

Therefore, limiting inside `flatMap` is necessary but insufficient to protect the whole system. You must coordinate with connection pools, bulkheads, rate limiters, or concurrency limits at the client/dependency boundary.

## 8. Preserving Input Order with flatMapSequential

`flatMap` emits results in the order the inner publishers complete. If the third product finishes before the first, the third result can appear first.

If the API must preserve the input list order while still processing concurrently, use `flatMapSequential`:

~~~java
Flux<ProductView> views =
    Flux.fromIterable(productIds)
        .flatMapSequential(this::loadOne, 6);
~~~

Inner publishers are still subscribed concurrently up to the limit of 6, but results are emitted in source order. If the first element is slow, completed results of later elements may have to wait in a buffer.

If ordering does not matter, `flatMap` usually lets early-completing results be emitted immediately. If sequential processing is required and multiple inner publishers should not run concurrently, use `concatMap`:

~~~java
Flux<ProductView> views =
    Flux.fromIterable(productIds)
        .concatMap(this::loadOne);
~~~

Choose the operator according to the output contract:

| Operator | Active inner publishers | Result order |
|---|---|---|
| `flatMap(mapper, concurrency)` | Concurrent, bounded by concurrency | Order in which inner publishers emit |
| `flatMapSequential(mapper, concurrency)` | Concurrent, bounded by concurrency | Source order |
| `concatMap(mapper)` | Sequential | Source order |

Do not use `parallel()` merely because you need to call multiple APIs. Non-blocking I/O in `WebClient` does not require a dedicated CPU thread per request. Bounding concurrency at the operator and client pool is usually the right approach.

## 9. Setting a Deadline for the Entire Batch

Per-API and per-product timeouts still do not bound the total duration of a batch. If a request contains many products, groups may be processed sequentially across concurrency waves. We can set an overall deadline for a finite batch:

~~~java
Mono<List<ProductView>> loadBatch(List<String> productIds) {
    if (productIds.size() > MAX_BATCH_SIZE) {
        return Mono.error(
            new BatchTooLargeException(MAX_BATCH_SIZE)
        );
    }

    return Flux.fromIterable(productIds)
        .flatMapSequential(this::loadOne, MAX_IN_FLIGHT)
        .collectList()
        .timeout(BATCH_TIMEOUT);
}
~~~

`collectList()` produces a `Mono<List<ProductView>>` that completes only after all products have been processed. The timeout placed after `collectList` limits the total duration from subscription until the whole batch completes. If the deadline expires, the upstream subscription is cancelled and active workflows receive cancellation.

`MAX_BATCH_SIZE` is important because `collectList` keeps all results in memory. Do not use this pattern for unbounded sources or unlimited batches.

### Flux Timeout Differs from Whole-Batch Timeout

One thing to remember: `Flux.timeout(Duration)` typically applies a wait timeout for the first signal and the gap between subsequent signals. Whenever an element is emitted, the timer waiting for the next signal resets. This suits idle timeouts or limiting silence gaps between elements.

It does not automatically mean "the entire Flux must complete within this duration." For a finite batch needing an overall deadline, convert to `Mono` via `collectList()` or wrap the entire workflow in a `Publisher` and apply the timeout at the outermost boundary.

For long-lived streams such as SSE, do not call `collectList()`. Choose an idle timeout, per-operation timeout, or session deadline depending on the stream's contract.

## 10. All-or-Nothing or Partial Results?

When one product fails, you must decide whether the entire batch fails or the remaining products are still returned.

### All-or-Nothing

Simple pipeline:

~~~java
Mono<List<ProductView>> result =
    Flux.fromIterable(productIds)
        .flatMapSequential(this::loadOne, 6)
        .collectList()
        .timeout(BATCH_TIMEOUT);
~~~

If one `loadOne` emits an error, the error propagates outward; remaining inner publishers managed by `flatMapSequential` can be cancelled. This contract fits when the client requires a consistent list and cannot accept missing items.

### Partial Results

If each product is independent and the client accepts knowing which products failed, you can convert per-item errors into a result type:

~~~java
sealed interface BatchItem {
    record Success(ProductView value) implements BatchItem {}
    record Failure(String productId, String code) implements BatchItem {}
}
~~~

~~~java
Flux<BatchItem> result =
    Flux.fromIterable(productIds)
        .flatMapSequential(id ->
            loadOne(id)
                .map(view -> (BatchItem) new BatchItem.Success(view))
                .onErrorResume(error ->
                    Mono.just(new BatchItem.Failure(
                        id,
                        classify(error)
                    ))
                ),
            6
        );
~~~

An individual product error becomes a `Failure`; other products can still complete. However, you should not convert every error into a partial result. Whole-batch deadline errors, request validation/authentication errors, or unrecoverable system errors may still need to fail the entire request.

If you need to enforce an overall batch deadline under the partial-result model, place the timeout outermost after collection or per the stream contract. Do not catch the overall `TimeoutException` and turn it into an item-level failure if doing so misleads the client into thinking the batch completed fully.

## 11. Cancellation on Timeout or Branch Error

An advantage of composition is that cancellation propagates across composed publishers.

In a single-product workflow:

- If Catalog times out, `zip` emits an error.
- Still-active Pricing and Inventory branches receive cancellation.
- If the overall `loadOne` timeout triggers, all three branches receive cancellation.
- If the batch times out, active `loadOne` workflows receive cancellation from `flatMapSequential`.
- If the client cancels the HTTP request, WebFlux cancels the response subscription and cancellation propagates upstream through the batch.

Cancellation is a stop request, not a rollback. A remote service may have already received the request and continued processing. For reads, stopping consumption carries little risk; for writes, idempotency and reconciliation are required.

You can observe cancellation at a dependency boundary:

~~~java
Mono<Stock> stock =
    inventoryClient.availableStock(productId)
        .doOnCancel(() ->
            log.debug("Inventory lookup cancelled for {}", productId)
        );
~~~

Do not log every cancellation as an error. It can occur normally when another branch fails or the caller no longer needs the result.

## 12. Avoiding Unintended Concurrency Multiplication

Suppose a request processes 50 products with concurrency 6 and each product calls three APIs. One request can generate up to around 18 active API calls. Under multiple concurrent requests, total load can exceed dependency capacity even though each batch has bounded concurrency.

Layers of control should work together:

1. **Batch size limit:** reject requests containing too many IDs.
2. **Per-batch concurrency:** bound the number of active product workflows.
3. **Per-dependency bulkhead:** bound total calls to Catalog, Pricing, and Inventory.
4. **Connection pool:** limit the number of actual open connections.
5. **Rate limit:** bound call rate according to service quotas.
6. **Timeout and cancellation:** release work that is no longer useful.
7. **Bounded queue:** avoid holding an unbounded number of waiting requests.

A concurrency limit in `flatMap` applies only to that subscription. It is not an application-wide semaphore. To protect a dependency shared across multiple endpoints, enforce limits at the client layer or via a shared bulkhead.

Do not create a new scheduler per request to "limit threads." A scheduler manages execution threads, whereas connection pools, concurrency limits, and quotas manage dependency call capacity. These two kinds of limits solve different problems.

## 13. A Complete Service

The following example combines the main pieces. Constants are illustrative; calibrate them with load tests and real service limits:

~~~java
@Service
class ProductAggregationService {
    private static final Duration API_TIMEOUT =
        Duration.ofMillis(250);

    private static final Duration ITEM_TIMEOUT =
        Duration.ofMillis(650);

    private static final Duration BATCH_TIMEOUT =
        Duration.ofSeconds(3);

    private static final int MAX_IN_FLIGHT = 6;
    private static final int MAX_BATCH_SIZE = 50;

    private final CatalogClient catalogClient;
    private final PricingClient pricingClient;
    private final InventoryClient inventoryClient;
    private final InventoryCache inventoryCache;

    ProductAggregationService(
        CatalogClient catalogClient,
        PricingClient pricingClient,
        InventoryClient inventoryClient,
        InventoryCache inventoryCache
    ) {
        this.catalogClient = catalogClient;
        this.pricingClient = pricingClient;
        this.inventoryClient = inventoryClient;
        this.inventoryCache = inventoryCache;
    }

    Mono<List<ProductView>> loadBatch(List<String> ids) {
        return Mono.defer(() -> {
            if (ids.size() > MAX_BATCH_SIZE) {
                return Mono.error(
                    new BatchTooLargeException(MAX_BATCH_SIZE)
                );
            }

            return Flux.fromIterable(ids)
                .flatMapSequential(this::loadOne, MAX_IN_FLIGHT)
                .collectList()
                .timeout(BATCH_TIMEOUT);
        });
    }

    private Mono<ProductView> loadOne(String id) {
        Mono<Product> product =
            callWithPolicy(() -> catalogClient.find(id)
                .switchIfEmpty(Mono.error(
                    new ProductNotFoundException(id)
                )));

        Mono<Price> price =
            callWithPolicy(() -> pricingClient.currentPrice(id)
                .switchIfEmpty(Mono.error(
                    new PriceUnavailableException(id)
                )));

        Mono<Stock> stock =
            callWithPolicy(() -> inventoryClient.availableStock(id))
                .onErrorResume(
                    this::isInventoryFallbackEligible,
                    error -> inventoryCache.latestKnownStock(id)
                        .switchIfEmpty(Mono.error(error))
                )
                .defaultIfEmpty(Stock.unavailable());

        return Mono.zip(product, price, stock)
            .map(tuple -> toView(
                tuple.getT1(),
                tuple.getT2(),
                tuple.getT3()
            ))
            .timeout(ITEM_TIMEOUT)
            .onErrorMap(error ->
                new ProductAggregationException(id, error)
            );
    }

    private <T> Mono<T> callWithPolicy(
        Supplier<Mono<T>> request
    ) {
        return Mono.defer(request)
            .timeout(API_TIMEOUT)
            .retryWhen(
                Retry.backoff(1, Duration.ofMillis(50))
                    .maxBackoff(Duration.ofMillis(100))
                    .jitter(0.5)
                    .filter(this::isTransientFailure)
            );
    }

    private boolean isTransientFailure(Throwable error) {
        return error instanceof TimeoutException
            || error instanceof WebClientRequestException
            || error instanceof ServiceUnavailableException;
    }

    private boolean isInventoryFallbackEligible(Throwable error) {
        return error instanceof TimeoutException
            || error instanceof WebClientRequestException
            || error instanceof ServiceUnavailableException;
    }

    private ProductView toView(
        Product product,
        Price price,
        Stock stock
    ) {
        return new ProductView(
            product.id(),
            product.name(),
            product.description(),
            price.amount(),
            price.currency(),
            stock.available()
        );
    }
}
~~~

Key design points:

- Each API call has its own timeout and retry policy.
- Inventory has a conditional fallback because business rules allow cached data.
- `Mono.zip` aggregates the three independent sources of one product.
- `ITEM_TIMEOUT` caps the time spent on a single product.
- `flatMapSequential` limits concurrent products to six and preserves input order.
- `collectList().timeout(BATCH_TIMEOUT)` enforces an overall deadline for the finite batch.
- `Mono.defer` defers validation and workflow assembly until subscription.

In production code, add cache error handling, null/duplicate ID validation, per-dependency metrics, trace context propagation, and request size checks before invoking the service.

## 14. Testing Timeouts with Virtual Time

There is no need to wait in real time in timeout tests. `StepVerifier.withVirtualTime` lets you advance a virtual clock:

~~~java
@Test
void timesOutSlowDependency() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofMillis(200))
        )
        .expectSubscription()
        .thenAwait(Duration.ofMillis(200))
        .expectError(TimeoutException.class)
        .verify();
}
~~~

The `Publisher` is created inside the supplier so Reactor Test installs the virtual scheduler before the pipeline is assembled. The test verifies that the timeout emits an error after 200 ms of virtual time.

Testing fallback:

~~~java
@Test
void usesFallbackWhenPrimaryTimesOut() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofSeconds(1))
                .onErrorResume(
                    TimeoutException.class,
                    error -> Mono.just("cached")
                )
        )
        .thenAwait(Duration.ofSeconds(1))
        .expectNext("cached")
        .verifyComplete();
}
~~~

Only fall back for allowed error types. Another test should verify that validation or business errors do not trigger the fallback.

## 15. Testing Concurrency Limits

Use counters to observe the number of active inner publishers:

~~~java
@Test
void doesNotExceedConfiguredConcurrency() {
    AtomicInteger active = new AtomicInteger();
    AtomicInteger maximum = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Flux.range(1, 10)
                .flatMap(id ->
                    Mono.delay(Duration.ofSeconds(1))
                        .map(ignored -> id)
                        .doOnSubscribe(subscription -> {
                            int current = active.incrementAndGet();
                            maximum.accumulateAndGet(current, Math::max);
                        })
                        .doFinally(signal -> active.decrementAndGet()),
                    3
                )
        )
        .thenAwait(Duration.ofSeconds(4))
        .expectNextCount(10)
        .verifyComplete();

    assertThat(maximum.get()).isEqualTo(3);
    assertThat(active.get()).isZero();
}
~~~

The test creates 10 inner publishers, each waiting one second. Concurrency is set to 3. Only when an inner publisher finishes does `flatMap` subscribe to the next element. After four virtual seconds, all 10 elements complete; the peak active count does not exceed 3 and the counter returns to 0.

This tests inner publisher concurrency within a single subscription. It does not prove total HTTP calls across the whole application are capped at 3, nor does it account for multi-API fan-out inside each inner publisher.

## 16. Testing Order Preservation

With `flatMapSequential`, inner publishers may complete out of order, yet results are emitted in source order:

~~~java
@Test
void flatMapSequentialPreservesInputOrder() {
    StepVerifier.withVirtualTime(() ->
            Flux.range(1, 3)
                .flatMapSequential(
                    id -> Mono.delay(
                            Duration.ofMillis((4 - id) * 100L)
                        )
                        .thenReturn(id),
                    3
                )
        )
        .thenAwait(Duration.ofMillis(300))
        .expectNext(1, 2, 3)
        .verifyComplete();
}
~~~

The third inner publisher is designed to finish earlier than the first, yet the verifier still receives 1, 2, 3. If switched to `flatMap`, the order can follow completion times and tests should not assume 1, 2, 3.

## 17. Testing Cancellation on Batch Timeout

When the overall deadline expires, active inner publishers must receive cancellation:

~~~java
@Test
void batchTimeoutCancelsActiveCalls() {
    AtomicInteger cancelled = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Flux.range(1, 5)
                .flatMap(id ->
                    Mono.<Integer>never()
                        .doOnCancel(cancelled::incrementAndGet),
                    2
                )
                .collectList()
                .timeout(Duration.ofSeconds(1))
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(1))
        .expectError(TimeoutException.class)
        .verify();

    assertThat(cancelled.get()).isEqualTo(2);
}
~~~

Two inner publishers are active due to concurrency 2. When the overall timeout triggers, they receive cancellation. Remaining unprocessed elements do not spawn new inner publishers after upstream cancellation.

In a real application, HTTP or database adapters may not stop remote work immediately. Unit tests verify the cancellation signal at the `Publisher` level; integration tests must verify that the client connector and dependencies react appropriately to cancellation.

## 18. Testing All-or-Nothing and Partial-Result Policies

Under all-or-nothing, a single inner error fails the batch:

~~~java
Flux<Integer> allOrNothing =
    Flux.just(1, 2, 3)
        .flatMap(id ->
            id == 2
                ? Mono.error(new IllegalStateException("failed"))
                : Mono.just(id),
            3
        );

StepVerifier.create(allOrNothing)
    .expectError(IllegalStateException.class)
    .verify();
~~~

Under partial results, per-item errors are mapped into a failure value:

~~~java
Flux<BatchItem> partial =
    Flux.just("p-1", "p-2", "p-3")
        .flatMap(id ->
            loadOne(id)
                .map(view -> (BatchItem) new BatchItem.Success(view))
                .onErrorResume(error ->
                    Mono.just(new BatchItem.Failure(
                        id,
                        classify(error)
                    ))
                ),
            3
        );
~~~

Tests should verify both success and failure records while ensuring overall timeouts or caller cancellations can still terminate the batch per contract.

## 19. Measuring and Tuning Concurrency

Do not choose concurrency solely from an example or CPU core count. Non-blocking APIs are still constrained by connection pools, service quotas, response times, and database capacity.

Monitor:

| Metric | Signal to watch |
|---|---|
| p50/p95/p99 per dependency | Which API is slow and how tail latency shifts |
| In-flight requests | Actual concurrency sent to each service |
| Connection pool usage | Whether pools saturate or acquire wait times rise |
| Timeout/retry rate | Whether a dependency is overloaded or unstable |
| Batch latency | Total duration from request to final result |
| Batch size | Whether large requests inflate memory and processing time |
| Cancellation count | Work cancelled due to timeouts or client disconnects |
| Queue/prefetch | Whether queued items grow unexpectedly |

Tuning procedure:

1. Start with low concurrency and bounded batch size.
2. Measure latency, throughput, connection pools, and error rates under representative load.
3. Increase concurrency incrementally.
4. Stop increasing when throughput stops improving or p95/p99, timeouts, and queues climb sharply.
5. Check aggregate load with multiple concurrent requests, not just a single batch.
6. Enforce ceilings at the client/bulkhead so one endpoint cannot exhaust dependency capacity.
7. Re-run tests after each configuration change.

If CPU is low while latency is high, inspect I/O pools and dependencies. If connection pools are full, increasing concurrency can make matters worse. If CPU is saturated, inspect synchronous computations and avoid running them on the event loop.

## 20. Common Misconceptions

- **`Mono.zip` makes three APIs run in parallel in all cases:** publishers are subscribed within the same `zip` operation; blocking sources or assembly-time side effects can still block threads. Use non-blocking clients and lazy sources.
- **`flatMap` concurrency 6 means only six HTTP requests:** if each inner workflow calls three APIs, up to around 18 calls can be active simultaneously.
- **Per-batch concurrency is an application-wide limit:** each subscription has its own limit; concurrent requests multiply total load.
- **A per-API timeout bounds the entire batch:** separate timeouts are needed for APIs, items, and the overall deadline at the right boundaries.
- **`Flux.timeout` is always an overall deadline:** it typically bounds time to the first signal or the interval between signals; finite batches can use `collectList().timeout`.
- **Retrying any error is safe:** retry only transient errors; write operations need idempotency or reconciliation.
- **An empty fallback always makes a system resilient:** fallbacks can hide corrupt data; use them only when substitute values have business meaning.
- **`flatMap` preserves input order:** results may follow inner completion order; use `flatMapSequential` when order must be preserved.
- **`flatMapSequential` has no buffer:** results from inner publishers that finish early may wait for earlier inner publishers to preserve order.
- **Timeouts cancel all remote work:** cancellation is a stop signal; the external server may already have executed the work.
- **`collectList` fits every `Flux`:** it holds all results in memory; use it only for size-bounded finite batches.
- **Using a parallel scheduler increases API call capacity:** non-blocking I/O does not need one CPU worker per request; control concurrency and connection pools at the proper layer.

## 21. Applied Exercise

An endpoint receives at most 40 order IDs. For each order, the service must call an Order API, Payment API, and Delivery API to build an `OrderSummary`. Order is mandatory; Payment may fall back to cached data when the API is temporarily unavailable; Delivery is optional and displays a `"no information yet"` status if no data exists.

Design the pipeline:

1. Which `Publisher` type should be used for a single order and for the whole batch?
2. Which APIs can be combined with `Mono.zip`?
3. How do you represent an empty Delivery without causing `zip` to complete empty?
4. How should per-API timeouts compare to a single order's deadline?
5. If an API requires retries, should `timeout` be placed before or after `retryWhen` to bound each attempt?
6. If per-order concurrency is 5 and each order calls three APIs concurrently, what is the estimated maximum active API calls for one batch?
7. If input order must be preserved, choose `flatMap`, `flatMapSequential`, or `concatMap`?
8. How do you bound total load when multiple batch requests arrive simultaneously?
9. If one order fails, should the API fail the whole batch or return partial results? Justify according to the contract.
10. Write tests for dependency timeout, batch deadline, concurrency, ordering, and cancellation.

**Hint:** use `Mono<OrderSummary>` for a single order and `Mono<List<OrderSummary>>` for a finite batch. Use `defaultIfEmpty` for Delivery if the missing-data state is clearly defined. Use `Mono.zip` for independent sources; `flatMapSequential` with concurrency 5 to run concurrently while preserving order. Give each API its own timeout, each order a deadline, and the whole batch an overall deadline. Combine batch size limits, connection pools, and bulkheads to protect dependencies.

## Conclusion

Effective multi-API aggregation coordinates three decisions: combining independent sources with `Mono.zip`, bounding active workflows with `flatMap` or `flatMapSequential`, and placing timeouts at per-API, per-item, and whole-batch boundaries. Concurrency must be calculated considering fan-out and concurrent requests across the entire application; a single `flatMap` limit does not replace a bulkhead or connection pool. Retries apply only to transient failures, fallbacks must match business semantics, and timeouts and cancellation must be tested at the proper boundaries. With metrics on latency, connections, retries, and queues, limits can be tuned to real system capacity rather than guesswork.
