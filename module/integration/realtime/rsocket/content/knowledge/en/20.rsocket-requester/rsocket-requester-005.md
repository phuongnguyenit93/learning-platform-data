# Receiving a Single Result with retrieveMono and Multiple Results with retrieveFlux

`RSocketRequester` is Spring's client-side API for sending requests to an RSocket route and converting response payloads into Java types. The two methods commonly used to read results are `retrieveMono(...)` and `retrieveFlux(...)`:

- `retrieveMono(...)` receives a single asynchronous result, represented by Reactor's `Mono<T>`.
- `retrieveFlux(...)` receives a stream of zero, one, or many results, represented by `Flux<T>`.

Choosing between them depends on the interaction model exposed by the server. `request-response` typically pairs with `retrieveMono`; `request-stream` and `request-channel` typically pair with `retrieveFlux`. The two methods differ not only in return type: they express how the client consumes data, throttles demand, and cancels an active interaction.

## 1. RSocketRequester Sends Requests by Route

A request via `RSocketRequester` typically consists of three steps:

1. Choose a route with `route(...)` so Spring places routing metadata in the request.
2. Send data with `data(...)`, which can be a DTO or a publisher depending on the interaction model.
3. Choose how to receive results with `retrieveMono(...)`, `retrieveFlux(...)`, or `send()` if no response is needed.

Example of an order lookup request:

```java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
```

`route("orders.find")` identifies the server-side handler. `data(...)` supplies the data portion of the payload. `retrieveMono(OrderView.class)` tells Spring to decode the response into `OrderView` and return the result as `Mono<OrderView>`.

`RSocketRequester` is usually created after a TCP or WebSocket connection has been configured. You can share one requester across many requests and let RSocket multiplex multiple streams over a single connection.

## 2. retrieveMono: Receiving at Most One Result

`retrieveMono(Class<T>)` is appropriate when a request needs a single result, such as reading a record, creating an order, or confirming an operation. The return type is `Mono<T>`:

```java
Mono<OrderView> findOrder(String orderId) {
    return requester
        .route("orders.find")
        .data(new FindOrderRequest(orderId))
        .retrieveMono(OrderView.class);
}
```

`Mono` is a reactive type representing at most one value. However, a `request-response` interaction expects a response payload or an error signal. Therefore, if data is not found, the handler should map that case to a structured status DTO or an error per the RSocket contract; do not rely on `Mono.empty()` as a normal business response.

Example of using the result in another service:

```java
Mono<OrderSummary> summary(String orderId) {
    return findOrder(orderId)
        .map(order -> new OrderSummary(
            order.orderId(),
            order.status()
        ));
}
```

Do not call `subscribe()` inside every service method. Return the `Mono` to the caller so the entire reactive chain preserves errors, cancellation, and context. Subscribe only at an appropriate execution boundary, such as an application entry point or a managed consumer.

## 3. retrieveFlux: Receiving Multiple Results

`retrieveFlux(Class<T>)` is suitable when the responder can emit multiple payloads over time. Example of finding all orders for a customer:

```java
Flux<OrderView> findOrders(String customerId) {
    return requester
        .route("orders.by-customer")
        .data(new FindOrdersRequest(customerId))
        .retrieveFlux(OrderView.class);
}
```

Each response payload is decoded into an `OrderView` and emitted as an element of `Flux<OrderView>`. The stream may complete after several elements, complete without emitting any elements, or terminate with an error.

`Flux` fits large lists, realtime data, or incrementally emitted results. The caller can process each element as it arrives rather than waiting for all results to be collected into a single collection.

Example of processing each order:

```java
findOrders("customer-01")
    .map(this::toOrderSummary)
    .doOnNext(this::publishSummary)
    .then();
```

In a real application, return the `Flux` to the caller if the caller needs to control subscription timing and cancellation. Using `.collectList()` holds all elements in memory until the stream completes; only do so when result size is reasonably bounded.

## 4. Choosing Mono or Flux by Interaction Model

The two return types correspond to different interaction patterns:

| Interaction Model | Client Input Data | Server Response | Common Requester API |
|---|---|---|---|
| `request-response` | One payload | At most one payload | `retrieveMono(...)` |
| `request-stream` | One initial payload | Multiple payloads over time | `retrieveFlux(...)` |
| `request-channel` | A stream of payloads | A stream of response payloads | `data(Publisher, Class).retrieveFlux(...)` |
| `fire-and-forget` | One payload | No business response | `send()` |

Do not choose `retrieveFlux` just to "use reactive". If the server returns only one result, `retrieveMono` expresses the contract more clearly. Conversely, do not use `retrieveMono` to read a multi-element stream because the API must preserve all items and the stream lifecycle.

Spring determines `request-stream` vs `request-channel` from how input data is supplied: single data creates request-stream when using `retrieveFlux`, whereas a multi-value publisher creates request-channel. If you pass a multi-value publisher and call `retrieveMono`, Spring reports an error because RSocket has no corresponding many-to-one interaction model.

## 5. Server Examples for request-response and request-stream

DTOs shared between client and server:

```java
public record FindOrderRequest(String orderId) {}

public record FindOrdersRequest(String customerId) {}

public record OrderView(
    String orderId,
    String customerId,
    String status
) {}
```

Server handling request-response and request-stream:

```java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(@Payload FindOrderRequest request) {
        return orderService.findById(request.orderId());
    }

    @MessageMapping("orders.by-customer")
    public Flux<OrderView> byCustomer(
            @Payload FindOrdersRequest request) {
        return orderService.findByCustomer(request.customerId());
    }
}
```

Both methods use `@MessageMapping`, but their return types express different cardinalities. `Mono<OrderView>` returns a single result; `Flux<OrderView>` emits orders according to subscriber demand. The client uses the matching route and chooses `retrieveMono` or `retrieveFlux` according to that contract.

## 6. Receiving Generic Data with ParameterizedTypeReference

When a response is a generic type such as `ApiResponse<OrderView>` or `PageResult<OrderView>`, passing only `Class<T>` may not preserve sufficient generic information due to Java type erasure. Spring provides overloads taking `ParameterizedTypeReference<T>`:

```java
ParameterizedTypeReference<ApiResponse<OrderView>> responseType =
    new ParameterizedTypeReference<>() {};

Mono<ApiResponse<OrderView>> response = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(responseType);
```

For a generic stream, use the corresponding `retrieveFlux(...)` overload:

```java
ParameterizedTypeReference<EventEnvelope<OrderView>> eventType =
    new ParameterizedTypeReference<>() {};

Flux<EventEnvelope<OrderView>> events = requester
    .route("orders.events")
    .data(new OrderEventRequest("customer-01"))
    .retrieveFlux(eventType);
```

Codecs must still support the inner type and the MIME type must be compatible. `ParameterizedTypeReference` preserves generic type information for the conversion step; it does not add a codec for a data type the application does not already support.

## 7. request-stream: One Request, Many Responses

With `request-stream`, the client sends one payload describing the initial request. The server can emit multiple items, such as a sequence of events or processing states:

```java
@MessageMapping("orders.events")
public Flux<OrderEvent> events(@Payload OrderEventRequest request) {
    return orderService.watchEvents(request.customerId());
}
```

The client receives each event:

```java
Flux<OrderEvent> events = requester
    .route("orders.events")
    .data(new OrderEventRequest("customer-01"))
    .retrieveFlux(OrderEvent.class);
```

The stream may stay open for a long time. The caller must define stopping conditions, such as the user leaving the screen, the subscription expiring, or enough data having been received. A `Flux` does not complete on its own just because the client has received a few elements.

## 8. request-channel: Sending and Receiving Streams Concurrently

`request-channel` is used when the client needs to send a stream of payloads and simultaneously receive a stream of responses within the same interaction. With `RSocketRequester`, pass a publisher into `data(...)` and specify the element type:

```java
Flux<PriceUpdate> updates = requester
    .route("prices.watch")
    .data(priceCommands, PriceCommand.class)
    .retrieveFlux(PriceUpdate.class);
```

The server receives the input publisher and returns a response publisher:

```java
@MessageMapping("prices.watch")
public Flux<PriceUpdate> watch(@Payload Flux<PriceCommand> commands) {
    return commands.concatMap(command ->
        priceService.apply(command)
            .map(result -> new PriceUpdate(
                command.symbol(),
                result.currentPrice()
            ))
    );
}
```

In a channel, the client both emits `PriceCommand` and consumes `PriceUpdate`. `retrieveFlux` represents the response stream; the publisher passed into `data(...)` represents the request stream. The two streams have linked lifecycles: cancellation or a terminal error can end the entire channel.

If concurrent processing is needed, use `flatMap` with bounded concurrency. If command order matters, `concatMap` is usually more predictable. Do not allow an unbounded input publisher to keep emitting after the response side has been cancelled without an explicit management policy.

## 9. Backpressure: Consuming on Demand

`Flux` follows Reactive Streams. The subscriber requests the number of elements it can process; upstream emits data according to that demand. In RSocket streaming interactions, this demand maps to protocol-level flow control, preventing the responder from sending unlimited data beyond what the requester can consume.

Example of processing only the first few elements:

```java
Flux<OrderView> firstTen = requester
    .route("orders.by-customer")
    .data(new FindOrdersRequest("customer-01"))
    .retrieveFlux(OrderView.class)
    .take(10);
```

`take(10)` completes the stream after ten elements and cancels the upstream subscription. This is one way to bound the work the caller receives. For high-rate data, operators like `limitRate`, `buffer`, or `onBackpressureBuffer` can be used under explicit capacity policies. Avoid unbounded buffers because they can turn backpressure into uncontrolled memory growth.

Backpressure does not replace service-level resource limits. Handlers still need limits on concurrent queries, batch sizes, queues, and emission rates from non-RSocket sources.

## 10. Cancellation and Flux Lifecycle

When the caller cancels a subscription—such as via `take(n)`, timeout, or dispose—cancellation propagates backward through the reactive pipeline. For streaming interactions, RSocket can send a `CANCEL` signal so the responder stops work on that stream.

Example of limiting wait time for data:

```java
Flux<OrderEvent> recentEvents = requester
    .route("orders.events")
    .data(new OrderEventRequest("customer-01"))
    .retrieveFlux(OrderEvent.class)
    .timeout(Duration.ofSeconds(30));
```

Timeout emits an error on the client side and cancels the upstream subscription. The server should release resources bound to the stream upon receiving cancellation, such as stopping listeners, cancelling reactive queries, or halting polling. If the data source does not support cancellation, the handler needs an appropriate mechanism to stop work.

For long-lived streams, clearly define who owns the subscription and when it closes. Avoid creating background subscriptions with no termination path or creating duplicate subscriptions for the same view.

## 11. Handling Errors from retrieveMono and retrieveFlux

Request errors are emitted as `onError` signals in `Mono` or `Flux`. Errors can be handled at the caller using Reactor:

```java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class)
    .doOnError(error -> log.warn("Cannot load order", error))
    .onErrorResume(error -> isNotFoundSignal(error)
        ? loadFallbackOrder("ORD-1001")
        : Mono.error(error));
```

`doOnError` only observes the error. `onErrorResume` replaces the errored stream with another publisher. In the example, `isNotFoundSignal` must recognize the application error code per the error contract agreed between the two peers; do not assume a custom server Java exception will be transferred as its exact class to the client. `loadFallbackOrder` is only appropriate if the application has valid fallback data. Propagate system errors, authentication errors, and unknown errors rather than masking them.

With `Flux`, a terminal error terminates the entire stream. If one element fails while the stream must continue, represent the error state as a data element or handle errors inside an inner publisher before returning to the outer stream. A `Flux` cannot keep emitting elements after signaling `onError`.

Retries are only appropriate for transient errors and safely repeatable operations. For write operations, use an idempotency key or reconciliation mechanism before retrying because the client may lose the response after the server has already executed the side effect.

## 12. Do Not Confuse retrieveMono/retrieveFlux with send

`RSocketRequester` also has `send()` for fire-and-forget. This method returns `Mono<Void>` indicating whether the payload send operation succeeded; it does not confirm the event was processed on the receiving side and returns no business payload:

```java
Mono<Void> publishMetric = requester
    .route("metrics.publish")
    .data(new MetricEvent("cpu", 0.72))
    .send();
```

If the caller needs to know whether the server accepted or processed the event, design an acknowledgement using `retrieveMono(Ack.class)` or an interaction model with a response. `send()` is not equivalent to `retrieveMono(Void.class)`; they represent different protocol contracts.

## 13. Testing Mono and Flux with StepVerifier

`StepVerifier` lets you verify element counts, content, errors, and completion timing without calling `block()` in reactive tests.

Testing a single result:

```java
StepVerifier.create(
        requester.route("orders.find")
            .data(new FindOrderRequest("ORD-1001"))
            .retrieveMono(OrderView.class)
    )
    .assertNext(order -> {
        assertThat(order.orderId()).isEqualTo("ORD-1001");
        assertThat(order.status()).isEqualTo("CREATED");
    })
    .verifyComplete();
```

Testing multiple results:

```java
StepVerifier.create(
        requester.route("orders.by-customer")
            .data(new FindOrdersRequest("customer-01"))
            .retrieveFlux(OrderView.class)
    )
    .expectNextMatches(order -> order.customerId().equals("customer-01"))
    .expectNextCount(1)
    .verifyComplete();
```

For long-lived streams, use `thenCancel()` after asserting expected elements to verify cancellation. For request-channel, test both the number of commands sent, acknowledgements received, ordering, and behavior when the input publisher is cancelled or emits an error.

## 14. Common Mistakes

| Symptom | Common Cause | How to Handle |
|---|---|---|
| `retrieveMono` does not receive expected type | Incompatible response MIME type or codec | Align data MIME type and encoder/decoder |
| `retrieveFlux` emits only one element | Server handler emits only one value or completes early | Check return type and server-side publisher lifecycle |
| `retrieveMono` unsuitable for multiple results | Calling a request-stream with a single-result API | Use `retrieveFlux` |
| `retrieveFlux` emits no elements | Server completes empty stream or filter drops everything | Check contract and filter conditions |
| Request-channel fails to send data | Publisher not passed or element type missing | Use `.data(publisher, ElementType.class)` |
| Stream stops with error | Responder emits terminal error or connection closed | Check `onError`, server logs, and connection lifecycle |
| Memory grows over time | Collecting the entire Flux or unbounded buffering | Process element-by-element, bound batches/buffers |
| Server keeps working after client leaves | Handler or data source ignores cancellation | Propagate cancellation and close resources properly |
| Duplicate writes on retry | Missing idempotency or reconciliation state | Use idempotency keys and classified retries |

## 15. API Selection Checklist

- [ ] Use `retrieveMono` when the server returns a single result for request-response.
- [ ] Use `retrieveFlux` when the server emits multiple results for request-stream.
- [ ] Use `.data(publisher, ElementType.class).retrieveFlux(...)` for request-channel.
- [ ] Use `send()` for fire-and-forget when no response payload is needed.
- [ ] Choose the right response DTO and MIME type/codec.
- [ ] Use `ParameterizedTypeReference` when generic type information must be preserved.
- [ ] Do not nest `subscribe()` inside services when you can compose and return the publisher.
- [ ] Set consumption, buffer, and concurrency limits for large or long-lived streams.
- [ ] Handle cancellation and terminal errors explicitly.
- [ ] Only retry transient errors and protect write operations with idempotency.
- [ ] Test item counts, order, errors, and cancellation with `StepVerifier`.

`retrieveMono` and `retrieveFlux` allow the client to accurately express the cardinality of results provided by an RSocket interaction. Use `Mono` for a single response, `Flux` for a multi-element stream, and combine an input publisher with `retrieveFlux` when a request-channel is needed. When contracts, codecs, backpressure, cancellation, and error handling are well defined, the client can consume realtime data while maintaining control over resources and the lifecycle of every stream.

## References

- [Spring Framework 6.1 — RSocketRequester.RetrieveSpec](https://docs.spring.io/spring-framework/docs/6.1.21/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RetrieveSpec.html)
- [Spring Framework 6.1 — RSocketRequester.RequestSpec](https://docs.spring.io/spring-framework/docs/6.1.21/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RequestSpec.html)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)