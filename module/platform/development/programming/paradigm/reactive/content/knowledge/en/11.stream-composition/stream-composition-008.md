# Combining a Primary Source with Data from a Secondary Source

## Enriching Data While Preserving the Role of the Primary Source

In a reactive application, the primary source typically carries the entity or event the business logic is processing. The secondary source provides supplementary information to complete the result: an order needs customer information, a transaction needs an exchange rate, an event needs current configuration, or an article needs author details.

When combining two sources, the role of each source must be clearly defined:

- **Primary source** determines which entities are being processed, the expected result count, and usually dictates business ordering.
- **Secondary source** supplies data to enrich the primary object, add attributes, or support processing decisions.
- **Combining operator** defines how data is merged, when the secondary source is subscribed, how empty or erroring secondary sources behave, and the level of concurrency.

In Project Reactor, `Mono<T>` represents a result that can be empty or hold at most one element; `Flux<T>` represents a stream that can emit zero, one, or many elements. They can be combined using `zip`, `zipWhen`, `flatMap`, `concatMap`, `flatMapSequential`, or `combineLatest`, depending on the relationship between the two sources.

The code snippets use `record` to keep data models concise; `record` has been available since Java 16. In projects using older Java versions, regular classes with corresponding constructors and accessors can be used instead.

For instance, an order stream is the primary source, while a customer service provides name and membership tier to enrich each order. The goal is to produce `EnrichedOrder` while properly handling cases where the customer does not exist, the secondary service errors, or many orders are processed concurrently.

## Choosing an operator by the relationship between two sources

There is no single combining operator that fits every scenario. Start by asking: does the secondary source depend on a value from the primary source, is there one shared value or one per element, and does order need to be preserved?

| Data relationship | Usually suitable operator | Core behavior |
|---|---|---|
| One independent primary `Mono` and one independent secondary `Mono` | `Mono.zip` | Waits for both to have a value and combines them into one result |
| One primary `Mono` determines secondary query parameters | `zipWhen` or `flatMap` | Receives primary value, then creates a secondary publisher dependent on it |
| Many primary elements, each requiring its own secondary lookup | `flatMap` | Executes multiple secondary lookups concurrently and merges results |
| Many primary elements, needing to preserve input order | `flatMapSequential` or `concatMap` | Combines secondary publishers while preserving emission order |
| Many primary elements sharing one piece of secondary data | `Mono.cache()` combined with `flatMap` | Shares the secondary result across elements within cache scope |
| Secondary source updates continuously and latest value must be combined | `combineLatest` | Produces a new combination when either source emits after all have values |

`merge` serves a different purpose: it interleaves signals from multiple sources into one stream rather than pairing each primary element with secondary data. `zip` pairs by emission position rather than matching records sharing a business key. Choose the right semantics before writing the pipeline.

## Combining two single results with Mono.zip

When two independent sources each return a single result, `Mono.zip` is the direct choice. The Publisher emits the combined result only when both sources have emitted a value:

```java
import reactor.core.publisher.Mono;

record Product(String id, String name) {}
record Inventory(String productId, int available) {}
record ProductView(Product product, int available) {}

Mono<ProductView> loadProductView(String productId) {
    Mono<Product> product = productClient.findById(productId);
    Mono<Inventory> inventory = inventoryClient.findByProductId(productId);

    return Mono.zip(product, inventory,
        (p, stock) -> new ProductView(p, stock.available()));
}
```

Both calls are subscribed when `loadProductView` is subscribed. Once both `Mono`s emit values, the combinator function builds `ProductView`. An error from either source propagates downstream and terminates the combination; Reactor cancels the other source once its result is no longer needed.

One detail to watch is that `Mono.zip` requires each source to emit at least one value. If one source completes empty, the zip may also complete empty without producing `ProductView`. This may be right if both pieces of data are mandatory, yet inappropriate if inventory or secondary info is optional.

For optional secondary data, convert the empty state into a default value or an explicit representation:

```java
import reactor.core.publisher.Mono;

Mono<Inventory> inventory = inventoryClient.findByProductId(productId)
    .defaultIfEmpty(new Inventory(productId, 0));

return Mono.zip(productClient.findById(productId), inventory,
    (product, stock) -> new ProductView(product, stock.available()));
```

The default value must align with business meaning. If "inventory record not found" differs from "stock equals zero," preserve that distinction using `Optional`, a dedicated result type, or a `switchIfEmpty` branch rather than assigning a potentially misleading number.

## Creating a secondary source from the primary result with zipWhen

When the secondary source needs a value from the primary source to perform its lookup, `zipWhen` expresses the dependency clearly. It receives a value from the primary `Mono`, uses that value to construct a secondary `Mono`, and then pairs the two results:

```java
import reactor.core.publisher.Mono;

record Order(String id, String customerId, long total) {}
record Customer(String id, String displayName) {}
record OrderSummary(Order order, Customer customer) {}

Mono<OrderSummary> loadSummary(String orderId) {
    return orderClient.findById(orderId)
        .zipWhen(order -> customerClient.findById(order.customerId()),
            (order, customer) -> new OrderSummary(order, customer));
}
```

The sequence here is: load the order first, extract `customerId` from the order, and then call the customer service. The two sources do not need to be started independently up front because the secondary source depends on data from the primary source.

`zipWhen` fits when each source produces at most one value and both the original value and the secondary result need to be kept. If the secondary publisher completes empty, the `zipWhen` result can also be empty. You can place `defaultIfEmpty` or `switchIfEmpty` inside the secondary source factory function if business rules allow missing customer data.

A conceptually equivalent alternative is `flatMap` followed by mapping the secondary result together with the primary object:

```java
Mono<OrderSummary> summary = orderClient.findById(orderId)
    .flatMap(order -> customerClient.findById(order.customerId())
        .map(customer -> new OrderSummary(order, customer)));
```

`flatMap` is more flexible when multiple branches must be handled, while `zipWhen` directly expresses the intent "take the primary result and combine it with a secondary source built from that result."

## Enriching each element of a Flux with flatMap

With a stream of multiple primary elements, each element may need its own secondary lookup. `flatMap` is a common choice because it subscribes to a secondary publisher per element and allows multiple secondary publishers to run concurrently:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record OrderLine(String orderId, String customerId, long amount) {}
record CustomerInfo(String customerId, String name, String tier) {}
record EnrichedOrder(OrderLine order, CustomerInfo customer) {}

Flux<EnrichedOrder> enrichOrders(Flux<OrderLine> orders) {
    return orders.flatMap(order ->
        customerClient.findById(order.customerId())
            .map(customer -> new EnrichedOrder(order, customer))
    );
}
```

Each `OrderLine` triggers a secondary call to `customerClient`. If order A is emitted before order B, yet B's customer lookup completes earlier, B's result may be emitted before A's. `flatMap` prioritizes concurrency and throughput; it does not guarantee output order matches source order.

This is usually acceptable when orders are independent and the consumer does not require ordering. If order preservation is required, `flatMapSequential` or `concatMap` can be used.

### Preserving order with flatMapSequential

`flatMapSequential` allows subscribing to multiple secondary publishers concurrently while emitting results in source element order. If a later element's secondary publisher completes first, its result can be held temporarily in a buffer until preceding secondary publishers finish emitting:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<EnrichedOrder> ordered = orders.flatMapSequential(
    order -> customerClient.findById(order.customerId())
        .map(customer -> new EnrichedOrder(order, customer)),
    8,
    1
);
```

The second parameter limits how many secondary publishers are subscribed concurrently; the third parameter is prefetch per secondary publisher. Note that preserving order can increase buffer memory and latency: a slow secondary publisher at the front of the stream can hold back already-completed results for later elements.

### Processing sequentially with concatMap

If business rules require each secondary lookup to finish before starting the next lookup, use `concatMap`:

```java
import reactor.core.publisher.Flux;

Flux<EnrichedOrder> orderedSequentially = orders.concatMap(
    order -> customerClient.findById(order.customerId())
        .map(customer -> new EnrichedOrder(order, customer))
);
```

`concatMap` preserves order and subscribes to the next secondary publisher only after the current secondary publisher ends. This approach is simple and predictable, though it reduces concurrency. Choose it when secondary operations depend on ordering or the target system has strict limits on concurrent requests.

| Operator | Secondary publisher subscription | Output order | Main trade-off |
|---|---|---|---|
| `flatMap` | Can be concurrent | By completion time | High throughput, order not guaranteed |
| `flatMapSequential` | Can be concurrent | By source order | May have to buffer results from later elements |
| `concatMap` | Sequential | By source order | Easy to control but lower concurrency |

## Sharing one secondary source across multiple primary elements

A common situation is when every primary element needs the same secondary data, such as configuration, exchange rate, or policy applicable to the whole batch. Creating a subscription to a cold publisher for every element can cause the secondary service to be called repeatedly.

```java
import reactor.core.publisher.Mono;

Mono<PricingPolicy> policy = policyClient.loadCurrentPolicy()
    .cache();

Flux<PriceView> prices = products.flatMap(product ->
    policy.map(currentPolicy ->
        new PriceView(product, calculatePrice(product, currentPolicy)))
);
```

`cache()` shares the `Mono`'s signal across subscribers of that publisher. When multiple product elements subscribe to `policy`, the secondary source is triggered once within the cache's lifetime and the result is shared. This avoids calling the policy service for every product.

Caching should not be placed arbitrarily on a publisher that outlives the data it represents. `Mono.cache()` without a TTL retains terminal signals, including errors or empty results. If the policy changes over time, set an appropriate TTL or create the cached publisher scoped to a single request/batch:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<PricingPolicy> policy = policyClient.loadCurrentPolicy()
    .cache(Duration.ofSeconds(30));
```

If secondary data depends on tenant, user, or permissions, the cache must be partitioned by an appropriate key. Do not share a global cached publisher if subscribers may need different secondary data.

Another option is loading the secondary data once and combining the entire batch in `Mono.zip`:

```java
import java.util.List;
import reactor.core.publisher.Mono;

Mono<List<PriceView>> loadPriceViews() {
    Mono<List<Product>> productList = productClient.findAll().collectList();
    Mono<PricingPolicy> policy = policyClient.loadCurrentPolicy();

    return Mono.zip(productList, policy,
        (items, currentPolicy) -> items.stream()
            .map(product -> new PriceView(
                product,
                calculatePrice(product, currentPolicy)))
            .toList());
}
```

This approach is easy to follow when the product batch is finite and moderately sized. It collects all products into memory before creating results; for large or unbounded streams, process elements individually using `flatMap` combined with a cached secondary publisher.

## Empty secondary source: keep or drop the primary element?

A secondary `Mono` may complete without emitting a value. When using `flatMap`, if the secondary publisher is empty, the corresponding primary element typically produces no downstream result. This may be right if secondary data is mandatory, yet it can silently drop primary records if secondary data is merely optional.

For example, if customer info is not found, you still want to return the order with a default customer name:

```java
Flux<EnrichedOrder> enriched = orders.flatMap(order ->
    customerClient.findById(order.customerId())
        .map(customer -> new EnrichedOrder(order, customer))
        .switchIfEmpty(Mono.just(
            new EnrichedOrder(order, CustomerInfo.unknown(order.customerId()))))
);
```

`switchIfEmpty` inside each order's processing branch ensures every order still produces a result. Placing `switchIfEmpty` outside the entire `Flux` has a different meaning: it only substitutes when the outer publisher emits no elements at all, not for individual empty customer lookups.

If missing secondary data is a business error, you can turn the empty state into an explicit error:

```java
import reactor.core.publisher.Mono;

Mono<CustomerInfo> requiredCustomer(String customerId) {
    return customerClient.findById(customerId)
        .switchIfEmpty(Mono.error(
            new IllegalStateException("Customer not found: " + customerId)));
}
```

Choosing between a default value, dropping the element, or emitting an error should come from business rules, not merely operator convenience.

## Erroring secondary source: isolating errors per element

If a secondary lookup errors inside `flatMap`, that error normally terminates the entire pipeline and cancels remaining branches. When you want to continue processing other primary elements, place error handling inside each element's branch:

```java
Flux<EnrichedOrder> resilient = orders.flatMap(order ->
    customerClient.findById(order.customerId())
        .map(customer -> new EnrichedOrder(order, customer))
        .onErrorResume(CustomerServiceException.class, error -> {
            logCustomerLookupFailure(order.customerId(), error);
            return Mono.just(EnrichedOrder.withUnknownCustomer(order));
        })
);
```

Here, errors of type `CustomerServiceException` are converted into a fallback result for the current order. Other orders continue. Errors outside the handled type propagate outward and can terminate the whole pipeline.

Where `onErrorResume` is placed matters greatly. Placed after `flatMap`, a secondary error can replace the entire order stream with a fallback publisher. Placed inside the `flatMap` branch, only that element's branch recovers. Do not convert every error into default data if that error may indicate a contract violation, authentication failure, or system state requiring higher-level handling.

## Combining with time-varying secondary data

Sometimes the secondary source is not a fixed result, but a stream of continuous updates, such as exchange rates, inventory status, or changing configuration. `combineLatest` creates combinations from the latest values of the sources once each source has emitted at least one value:

```java
import reactor.core.publisher.Flux;

Flux<DashboardView> dashboard = Flux.combineLatest(
    orderEvents,
    inventoryUpdates,
    (order, inventory) -> new DashboardView(order, inventory)
);
```

Once both sources have their first value, every time `orderEvents` or `inventoryUpdates` emits a new element, `combineLatest` can create a `DashboardView` from the new value and the latest value of the other source. Thus, an inventory update can produce a new dashboard result combined with the most recent emitted order.

This fits aggregated state or UI views that must reflect the latest values across multiple streams. It differs from enriching each primary event with a secondary lookup: `combineLatest` can emit additional results when the secondary source changes, even when the primary source emits no new event.

If one source has not emitted its first value, no combination can be formed yet. If one source completes after having emitted a value, its last value can continue being used with updates from the remaining source; if a source ends without ever emitting a value, no combination can be formed. Consider the lifecycle and completion policy of each source.

## Distinguishing zip, combineLatest, and merge

These three operators are often confused because all take multiple sources, yet their semantics differ:

| Operator | How it combines | When it emits | Use case |
|---|---|---|---|
| `zip` | Pairs elements by position: first with first, second with second | When every source has a corresponding element | Two streams with a clear positional or index relationship |
| `combineLatest` | Combines latest values of each source | After all sources have an initial value, then whenever any source updates | Aggregating latest state across multiple streams |
| `merge` | Interleaves signals from sources | Whenever any source emits an element | Merging multiple streams of the same data type, no pairing needed |

For example, `zip` over two `Flux` streams pairs by emission order and usually finishes when one source has no more elements to form pairs. It does not match `productId` or `customerId` automatically. If joining by key is needed, build proper lookup or join logic rather than using `zip` as if it were a database join.

`merge` is not a data-enrichment mechanism either. If `Flux<Order>` and `Flux<Customer>` are merged, the result is a single stream of interleaved signals from the two sources (usually requiring the same element type or mapping to a common type), not an `Order` paired with its corresponding `Customer`.

## Demand, concurrency, and cancellation when combining

When the final subscriber requests data, combining operators coordinate demand with each source. `zip` needs data from all sources to form a pair; `combineLatest` needs to retain the latest values; `flatMap` must manage the primary publisher along with multiple secondary publishers. Therefore, the amount of data requested upstream may differ from the number of results the final subscriber is awaiting.

With `flatMap`, the `concurrency` parameter bounds how many secondary publishers are subscribed concurrently; `prefetch` affects how many elements are requested in advance from each secondary publisher. Increasing concurrency can boost throughput when the secondary source is asynchronous I/O, yet also increases active requests, load on the secondary service, and buffered data. Start with a moderate limit, measure latency and load, and tune based on actual secondary service capacity.

Cancellation from the final subscriber propagates back through the graph. When a pipeline completes or is cancelled, combining operators can cancel active secondary source subscriptions. This helps stop unneeded requests, though the ultimate effect depends on whether clients and adapters link cancellation to actual I/O operations.

Do not call `subscribe()` inside `flatMap` to start a secondary source. Return the secondary publisher directly from the mapper function so Reactor manages demand, errors, and cancellation:

```java
// Prefer: the secondary publisher is part of the same pipeline.
Flux<Result> results = requests.flatMap(request -> client.fetch(request));

// Avoid: subscription detached from the outer pipeline.
// requests.doOnNext(request -> client.fetch(request).subscribe());
```

Keeping sources within a single graph lets callers observe a unified result, handle errors in the right branch, and cancel all work when no longer needed.

## Workflow for designing data enrichment

When combining a primary source with secondary data, determine in sequence:

1. Whether the primary source is `Mono` or `Flux`, and how much secondary data each primary element needs.
2. Whether the secondary source is independent or derived from the primary source's value; if independent, consider `zip`, whereas if dependent, consider `zipWhen` or `flatMap`.
3. Whether secondary data is used once for the entire stream or queried per element; if shared, define cache scope and TTL.
4. Whether the secondary source can be empty or error; decide whether to keep the primary element, use a fallback value, or terminate with an error.
5. Whether order preservation is required; pick `flatMap`, `flatMapSequential`, or `concatMap` based on concurrency and ordering requirements.
6. Whether the secondary source updates continuously; use `combineLatest` when latest state is needed and new results on any source change are desired.
7. Set appropriate concurrency, prefetch, and timeout limits; verify cancellation propagates to secondary requests.

In reactive Java applications, combining a primary source with secondary data is an intentional composition across cardinality, timing, and lifecycle. Choosing operators according to the data relationship preserves each element's meaning, avoids redundant secondary service calls, handles missing or failing data properly, and controls load when many elements are enriched concurrently.
