# Filtering Elements by Condition and by Data Type

A reactive stream often contains more elements than a given processing step needs. For example, an order system's event stream may contain many kinds of events; an inventory calculation pipeline only cares about valid order-creation events. Project Reactor provides filtering operators to select matching elements before further transforming them or calling services.

Three commonly used operators are:

- **`filter(predicate)`:** keeps elements when a synchronous condition returns `true`.
- **`filterWhen(asyncPredicate)`:** keeps elements when the Publisher returned by an asynchronous condition emits `true`.
- **`ofType(Class<R>)`:** keeps elements compatible with the specified type and narrows the output element type to `R`.

Choosing the right operator helps the pipeline clearly express business rules, maintain type safety, and control how asynchronous steps interact with backpressure.

Types like `Order`, `OrderCreated`, `PaymentReceived`, and the services in the examples are illustrative domain types defined by the application.

## 1. Filtering Elements with filter

`filter` takes a predicate of type `Predicate<T>`. For each element `T` from upstream, the predicate is evaluated:

- Returns `true`: the element is forwarded downstream.
- Returns `false`: the element is dropped from the output stream.

For example, keeping only orders with a positive total amount:

~~~java
import reactor.core.publisher.Flux;

Flux<Order> orders = orderRepository.findAll();

Flux<Order> payableOrders = orders
    .filter(order -> order.total().signum() > 0);
~~~

If the input has orders worth 120,000, 0, and 85,000 VND respectively, the output contains only the two orders with a positive total. The data type remains `Flux<Order>` because `filter` only decides whether to keep or drop elements, without transforming them.

A pipeline can combine multiple conditions:

~~~java
import java.math.BigDecimal;
import reactor.core.publisher.Flux;

Flux<Order> eligibleOrders = orders
    .filter(order -> order.status() == OrderStatus.PENDING)
    .filter(order -> order.total().compareTo(new BigDecimal("50000")) >= 0)
    .filter(order -> !order.customerId().isBlank());
~~~

The `filter` operators are applied sequentially from top to bottom. An element dropped at one step will not pass through subsequent steps. Therefore, you can place cheap, highly selective conditions at the beginning of the pipeline to reduce downstream work.

A predicate should be a fast, predictable check without side effects. Do not send HTTP requests, write to a database, or mutate shared state inside a synchronous predicate. Such actions can block the signal-emitting thread or produce behavior that is hard to test.

## 2. Asynchronous Filtering with filterWhen

Some filtering conditions require calling a service or accessing data asynchronously. For example, you want to keep an order when a fraud check service confirms the order is valid. You cannot place an asynchronous call inside `filter`'s predicate because `filter` requires a boolean result immediately during evaluation.

`filterWhen` takes a function returning `Publisher<Boolean>`. An element is kept when the condition's Publisher emits `true`:

~~~java
import reactor.core.publisher.Flux;

Flux<Order> approvedOrders = orderRepository.findAll()
    .filterWhen(order ->
        fraudService.isAllowed(order.id())
    );
~~~

Suppose `fraudService.isAllowed(id)` returns `Mono<Boolean>`. Each order is checked via an asynchronous operation; the pipeline keeps the order when the result is `true`. The output values remain `Order`, not `Boolean`, because `filterWhen` uses the boolean to decide whether to keep the original element.

You can combine synchronous and asynchronous conditions:

~~~java
import reactor.core.publisher.Flux;

Flux<Order> readyOrders = orderRepository.findAll()
    .filter(order -> order.total().signum() > 0)
    .filterWhen(order -> inventoryService.hasStock(order.productId()));
~~~

Here, orders with a non-positive total are dropped before calling the inventory service. This ordering avoids performing asynchronous checks for elements that are definitely ineligible.

The testing Publisher in `filterWhen` needs a boolean result to decide. If the testing Publisher completes without emitting a value, the corresponding element is not kept. If the testing Publisher emits an error, the error is propagated into the pipeline and terminates that branch, unless an error-handling operator is placed at an appropriate position.

`filterWhen` does not automatically turn a blocking call into an asynchronous one. The predicate function must return a Publisher backed by a reactive API or a task already offloaded to an appropriate scheduler. If wrapping a blocking API, isolate it on a scheduler meant for blocking work rather than calling it directly on the event loop.

## 3. Filtering by Data Type with ofType

When a Publisher carries multiple element types, you may need to select one specific kind. `ofType(Class<R>)` both checks type compatibility and narrows the output element type to `R`.

~~~java
import java.math.BigDecimal;
import reactor.core.publisher.Flux;

record OrderCreated(String orderId) {}
record PaymentReceived(String orderId, BigDecimal amount) {}

Flux<Object> messages = Flux.<Object>just(
    new OrderCreated("ORD-101"),
    new PaymentReceived("ORD-101", new BigDecimal("120000")),
    "heartbeat",
    new OrderCreated("ORD-102")
);

Flux<OrderCreated> createdOrders =
    messages.ofType(OrderCreated.class);
~~~

The output contains only `OrderCreated` objects. The type of the output stream is `Flux<OrderCreated>`, so subsequent operators can access `orderId()` directly without manual casting.

`ofType` checks type compatibility, similar to `Class.isInstance`. Consequently, objects belonging to a subclass or implementing the specified interface also match. If you only want to filter by a business condition, use `filter`; if you want to filter and narrow the type, use `ofType`.

You can write equivalent logic using `filter` and `cast`:

~~~java
Flux<OrderCreated> createdOrders = messages
    .filter(OrderCreated.class::isInstance)
    .cast(OrderCreated.class);
~~~

`ofType(OrderCreated.class)` is more concise and directly expresses the intent. Do not use `map(value -> (OrderCreated) value)` on a mixed stream without first filtering by type, because an incompatible element will cause a `ClassCastException` and terminate the stream with an error.

## 4. Combining filter, filterWhen, and ofType

In an event-driven system, the three operators can be combined to filter by type, discard invalid data, and verify remote conditions:

~~~java
Flux<OrderCreated> acceptedOrders = messageBus.events()
    .ofType(OrderCreated.class)
    .filter(event -> !event.orderId().isBlank())
    .filterWhen(event ->
        fraudService.isAllowed(event.orderId())
    );
~~~

The pipeline has three stages:

1. `ofType` keeps only order-creation events and narrows the output type to `OrderCreated`.
2. `filter` drops events with a blank order ID.
3. `filterWhen` checks the fraud policy asynchronously and keeps only approved events.

The order of steps matters for performance. If you invoke a remote check before filtering by type or checking basic data, the system may make many unnecessary requests. Put cheap, highly selective conditions first, provided reordering does not alter the business rules.

Filtering does not transform elements. If you need to modify data after selecting it, chain `map`:

~~~java
import java.util.Locale;
import reactor.core.publisher.Flux;

Flux<EnrichedOrder> enriched = acceptedOrders
    .map(event -> new EnrichedOrder(
        event.orderId(),
        event.orderId().toUpperCase(Locale.ROOT)
    ));
~~~

If you need to call an asynchronous service to produce new data, use `flatMap` after the filtering step:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderSummary> summaries = acceptedOrders
    .flatMap(orderService::loadSummary);
~~~

You can keep the differences in mind:

| Operator | Purpose | Output element type |
|---|---|---|
| `filter` | Selects elements by a synchronous condition | Keeps `T` |
| `filterWhen` | Selects elements by an asynchronous condition | Keeps `T` |
| `ofType` | Selects elements by type and narrows the type | Changes from `T` to `R` |
| `map` | Transforms each element | Changes `T` to `R` |
| `flatMap` | Transforms each element into a Publisher and merges results | Element type emitted by inner Publishers |

## 5. What Happens When an Element Is Dropped?

An element that does not satisfy the condition will not be emitted downstream. However, it has already been read from upstream in order to evaluate the predicate.

This has implications for backpressure. Downstream demand counts the elements emitted across the subscription boundary. If downstream requests one element but `filter` drops the first element, the operator may need to request more data from upstream to find a matching element. The source may have to emit more elements than the number ultimately received downstream.

Example:

~~~java
import reactor.core.publisher.Flux;

Flux<Integer> evenNumbers = Flux.range(1, 100)
    .filter(number -> number % 2 == 0);
~~~

If downstream requests one element, `filter` may need to read `1` and drop it, then read `2` and emit it. One downstream request therefore does not necessarily correspond to a single emission from the source.

Practical consequences:

- The stricter the filter condition, the more elements the source may have to emit to satisfy the same downstream demand.
- If most elements are dropped, the cost of reading and evaluating the predicate still exists.
- Filtering after a very expensive source does not reduce the cost the source already paid to produce the elements.
- Backpressure is still preserved across the operator; `filter` does not allow downstream to receive more than its demand.

With `filterWhen`, asynchronous checks also consume resources and can introduce latency. You should monitor service call counts, response times, and the number of elements awaiting evaluation. Do not assume that increasing concurrent checks always speeds up the pipeline; it can overload the called service.

## 6. Handling Cases with No Matching Elements

After one or more filtering operators, the stream may have no elements left. This is not an error. A Publisher can complete normally without emitting `onNext`.

Example:

~~~java
import reactor.core.publisher.Mono;

Mono<Order> selectedOrder = orderRepository.findById(orderId)
    .filter(order -> order.status() == OrderStatus.PENDING);
~~~

If the order does not exist or its status is not `PENDING`, `Mono<Order>` completes empty. You can use `switchIfEmpty` to provide fallback behavior:

~~~java
import reactor.core.publisher.Mono;

Mono<Order> selectedOrder = orderRepository.findById(orderId)
    .filter(order -> order.status() == OrderStatus.PENDING)
    .switchIfEmpty(Mono.error(
        new OrderNotEligibleException(orderId)
    ));
~~~

Distinguish between three cases:

- No record from the source.
- A record exists but was dropped by the filter condition.
- An error occurred while reading or evaluating the condition.

If the business logic needs to distinguish "not found" from "not eligible", represent the two cases with separate states or errors before collapsing them into a single empty result.

## 7. Errors in Predicates and Asynchronous Conditions

If `filter`'s predicate throws an exception, the pipeline terminates with `onError`. Similarly, if the Publisher returned by `filterWhen` emits an error, the error is propagated downstream.

~~~java
import reactor.core.publisher.Flux;

Flux<Order> safeOrders = orderRepository.findAll()
    .filter(order -> {
        if (order.total() == null) {
            throw new IllegalStateException("Order is missing total amount");
        }
        return order.total().signum() > 0;
    })
    .onErrorResume(error -> {
        log.error("Unable to filter order stream", error);
        return Flux.empty();
    });
~~~

This is only an example illustrating where error handling can be placed. In a real system, decide whether a data error on one element should fail the entire stream or be converted into a per-element error result. Using `onErrorResume` at the end of the pipeline to replace the entire stream with empty can hide important data errors.

With asynchronous checks, you can handle errors right on the checking Publisher if the business logic has a clear fallback policy:

~~~java
import reactor.core.publisher.Flux;

Flux<Order> allowedOrders = orders
    .filterWhen(order ->
        fraudService.isAllowed(order.id())
            .onErrorReturn(false)
    );
~~~

This example treats a check failure as not approved. That is a fail-closed business decision; use it only when policy requires it. If service errors should be reported externally or retried, handle them according to the corresponding policy instead of automatically converting errors into `false`.

## 8. Testing Filtering Operators with StepVerifier

`StepVerifier` helps verify exactly which elements are emitted and how the stream terminates.

Testing `filter`:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void filterKeepsOnlyEvenNumbers() {
    StepVerifier.create(
            Flux.range(1, 6).filter(number -> number % 2 == 0)
        )
        .expectNext(2, 4, 6)
        .verifyComplete();
}
~~~

Testing `ofType`:

~~~java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void ofTypeKeepsOnlyOrderCreatedEvents() {
    Flux<Object> messages = Flux.<Object>just(
        new OrderCreated("ORD-101"),
        "heartbeat",
        new PaymentReceived("ORD-101", new BigDecimal("120000"))
    );

    StepVerifier.create(messages.ofType(OrderCreated.class))
        .expectNext(new OrderCreated("ORD-101"))
        .verifyComplete();
}
~~~

Testing `filterWhen` with virtual time:

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void filterWhenWaitsForAsyncCheckResult() {
    StepVerifier.withVirtualTime(() ->
            Flux.range(1, 5)
                .filterWhen(number ->
                    Mono.delay(Duration.ofMillis(100))
                        .map(ignored -> number % 2 == 0)
                )
        )
        .thenAwait(Duration.ofSeconds(1))
        .expectNext(2, 4)
        .verifyComplete();
}
~~~

The `Supplier` passed to `withVirtualTime` builds the pipeline after the virtual scheduler is installed. That way, the test does not need to wait in real wall-clock time for time-based Publishers.

Additional cases worth testing:

- A predicate that always returns `false`, causing the stream to complete empty.
- A predicate that throws an exception, causing the stream to emit `onError`.
- A checking Publisher in `filterWhen` that completes empty or emits an error.
- `ofType` receiving objects of a subclass or implementing an interface.
- `filter` and `filterWhen` combined while still preserving input element order.
- Downstream requesting fewer elements; the filter must not emit beyond demand.

## 9. Choosing Operators When Designing a Pipeline

Identify the type of condition before choosing an operator:

| Scenario | Appropriate operator |
|---|---|
| Checking a field already available in the object | `filter` |
| Checking permissions, inventory, or status via a reactive API | `filterWhen` |
| Stream contains multiple event classes and only one kind is needed | `ofType` |
| Need to modify the object after filtering | `map` |
| Need to call an asynchronous Publisher to create a new result | `flatMap` |
| No matching elements remain and fallback behavior is needed | `switchIfEmpty` |

When building a pipeline, prefer synchronous, cheap conditions that can drop elements early. Call asynchronous conditions only when necessary, and control load on the called service. Use `ofType` to narrow types explicitly and avoid manual casting on mixed streams.

Filtering operators are the data-selection step in a reactive pipeline. `filter` and `filterWhen` decide which elements continue; `ofType` selects elements by type and provides a concrete output type. When properly combined with `map`, `flatMap`, error handling, and backpressure, they help `Mono` and `Flux` pipelines maintain a clear, type-safe data flow aligned with business requirements.
