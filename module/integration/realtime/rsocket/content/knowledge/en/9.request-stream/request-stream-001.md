# The Request-Stream Model: One Request and Multiple Response Items

Request-stream is an RSocket interaction model in which the requester sends a single initial payload and the responder emits a stream of zero, one, or more items. This model fits scenarios where the client needs to subscribe to continuous data, such as market prices, device status, processing progress, or events for an order.

Unlike request-response, where one request expects at most one result, request-stream keeps the interaction open to send multiple results over time. The client can still regulate the amount of data it wants to receive using backpressure and cancel the stream when it is no longer needed. RSocket combines this model with Reactive Streams, so Java typically represents the response stream using Reactor <code>Flux&lt;T&gt;</code>.

## 1. What Problem Does Request-Stream Solve?

Suppose an application monitors the temperature of a sensor. The client sends the sensor ID once, and then the server sends new measurements as they occur. With request-response, the client would have to send repeated requests to poll for new values. With request-stream, the client only opens one interaction and receives multiple values on the same stream.

Some typical use cases:

- Tracking stock prices, exchange rates, or product prices over time.
- Receiving the status and progress of a long-running task.
- Monitoring telemetry such as temperature, humidity, CPU, or IoT device status.
- Receiving update events for an order, delivery trip, or work session.
- Streaming paginated data or computation results in multiple chunks.

Request-stream is suitable when the client only needs to send one input request and receive a unidirectional stream of response data. If the client also needs to continuously send multiple input items within the same interaction, consider request-channel.

## 2. Structure of a Request-Stream Interaction

A request-stream starts with a single request from the requester. This request carries the input payload and the initial number of response items the requester is ready to receive. The responder then emits response payloads on the same stream.

~~~text
Requester (client)                         Responder (server)
       |                                           |
       |--- REQUEST_STREAM ----------------------->|
       |    initial request payload                |
       |    initial request N                      |
       |                                           |
       |<---------------- PAYLOAD (NEXT) -----------|
       |<---------------- PAYLOAD (NEXT) -----------|
       |                                           |
       |--- REQUEST_N ---------------------------->|
       |                                           |
       |<---------------- PAYLOAD (NEXT) -----------|
       |<---------------- PAYLOAD (COMPLETE) -------|
       |                                           |
~~~

At the protocol level, the main frames have the following meanings:

| Frame | Typical Direction | Meaning |
| --- | --- | --- |
| REQUEST_STREAM | Requester → Responder | Opens the stream, carrying the initial request payload and initial demand. |
| PAYLOAD with NEXT | Responder → Requester | Carries one response item. |
| REQUEST_N | Requester → Responder | Requests an additional number of response items. |
| PAYLOAD with COMPLETE | Responder → Requester | Signals that the response side has completed; may accompany the final item. |
| CANCEL | Requester → Responder | Cancels the stream because the requester no longer needs data. |
| ERROR (stream-level) | Responder → Requester | Terminates this stream due to an error; connection-level ERROR has a broader scope. |

Each stream has its own stream ID. Multiple request-streams can coexist on a single RSocket connection; completing or canceling one stream does not automatically close other streams.

## 3. Signal Lifecycle of Request-Stream

On the client side, the Subscriber receives Reactive Streams signals in a valid order:

1. <code>onSubscribe</code>: receives the Subscription to control demand or cancel the stream.
2. Zero or more <code>onNext</code> signals: each carrying one response item.
3. One terminal signal: <code>onComplete</code> for normal completion, or <code>onError</code> if an error occurs.

A request-stream can complete without emitting any items. For example, the client requests to monitor a device that no longer exists and the server decides to return an empty stream. This differs from the case where the server emits an error because the device is invalid or the client lacks access permission.

~~~text
onSubscribe
    |
    +---- onNext(item 1)
    |
    +---- onNext(item 2)
    |
    +---- onNext(item 3)
    |
    +---- onComplete
        or
          onError(error)
~~~

After <code>onComplete</code> or <code>onError</code>, no further items follow on the same stream. If the requester calls cancel, it actively ends its demand for data; it should not wait for the server to send <code>onComplete</code> as a cancellation acknowledgment.

## 4. Backpressure and Response Flow Regulation

Request-stream is designed so that the requester controls the number of items it is ready to receive. This mechanism is called backpressure. When opening the stream, the requester sends an initial request N in the REQUEST_STREAM frame. Once it has consumed part of that demand, the requester can send REQUEST_N to request additional items.

For example, the client initially requests 5 items. The server may emit up to 5 items under that demand. After the client finishes processing some items, it requests 3 more items. The server may only continue emitting according to the remaining demand.

Backpressure helps prevent the server from pushing too much data into the client's queues or memory. However, backpressure is not a per-second rate limit, not a user quota, and does not automatically solve every issue with hot data sources. The application still needs to choose a buffering strategy, bound the stream, and handle sources that emit faster than the consumption rate.

With Reactor, intermediate operators and the Subscriber determine the demand propagated upstream. If the client only needs to process one item at a time and then request the next item, it can use <code>BaseSubscriber</code>:

~~~java
prices.subscribe(new BaseSubscriber<PriceUpdate>() {

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(5);
    }

    @Override
    protected void hookOnNext(PriceUpdate update) {
        process(update);
        request(1);
    }

    @Override
    protected void hookOnError(Throwable error) {
        log.error("Price stream failed", error);
    }

    @Override
    protected void hookOnComplete() {
        log.info("Price stream completed");
    }
});
~~~

This Subscriber initially requests 5 items. After processing each item, it requests one more item. In a real application, ensure <code>process</code> does not block for too long; if processing is heavy, organize execution and limit concurrency appropriately.

### Hot Data Sources and Buffering Policies

A source such as <code>Flux.interval</code>, a device callback, or a message broker may emit data on its own clock. If the source emits faster than the consumption rate, the application must decide how to handle it:

| Strategy | Behavior | When Suitable |
| --- | --- | --- |
| Bounded buffer | Retains up to a configured number of items; must decide what happens when full. | Events that must preserve order and can tolerate brief latency. |
| Drop | Discards new or old items according to policy. | Sampled data where retaining every emission is unnecessary. |
| Latest | Keeps only the latest value, discarding intermediate values. | Dashboards that only need the current state. |
| Slow down the source | Requests the source to emit based on demand if the source supports it. | Sources that can throttle according to Reactive Streams. |

For example, a dashboard that only needs the latest price can use the latest policy:

~~~java
Flux<PriceUpdate> latestPrices =
    priceFeed(symbol)
        .onBackpressureLatest();
~~~

This policy can lose intermediate values. For audit logs, transactions, or events that must be fully preserved, you must not arbitrarily drop or keep only the latest; use bounded buffering, durable storage, or design a processing flow with acknowledgments.

## 5. Implementing Request-Stream on the Server with Spring Boot

In Spring Boot, a method annotated with <code>@MessageMapping</code> can return <code>Flux&lt;T&gt;</code>. When a client calls the route via request-stream, Spring converts the input payload into the method parameter and turns the items of the Flux into responses on the stream.

Example of a server providing price data:

~~~java
@Controller
public class PriceStreamController {

    private final PriceService priceService;

    public PriceStreamController(PriceService priceService) {
        this.priceService = priceService;
    }

    @MessageMapping("prices.watch")
    public Flux<PriceUpdate> watch(PriceWatchRequest request) {
        return priceService.watch(request.symbol())
            .doOnSubscribe(subscription ->
                log.info("Start watching {}", request.symbol()))
            .doOnNext(update ->
                log.debug("New price for {}: {}", request.symbol(), update.price()))
            .doOnCancel(() ->
                log.info("Client stopped watching {}", request.symbol()))
            .doOnError(error ->
                log.warn("Price stream failed for {}", request.symbol(), error));
    }
}
~~~

The input request can be:

~~~java
public record PriceWatchRequest(String symbol) {}

public record PriceUpdate(
    String symbol,
    BigDecimal price,
    Instant observedAt
) {}
~~~

The <code>watch</code> method receives a single <code>PriceWatchRequest</code> and returns <code>Flux&lt;PriceUpdate&gt;</code>. Each item in the Flux becomes a response item. When the source completes, the client receives a completion signal; when the source errors and the error is not recovered, the client receives a stream error.

Do not call <code>subscribe()</code> inside the handler and return another unrelated Publisher. Spring needs to manage the returned Publisher to propagate demand, cancellation, and errors over RSocket. If you subscribe manually and detach the flow, cancellation from the client may fail to stop the server-side work.

### Periodic Emission Sources

If data is generated periodically, you can create a Flux from a time-based source:

~~~java
public Flux<PriceUpdate> watch(String symbol) {
    return Flux.interval(Duration.ofSeconds(1))
        .map(tick -> priceRepository.currentPrice(symbol))
        .map(price -> new PriceUpdate(symbol, price, Instant.now()));
}
~~~

This example illustrates a periodic update source. In a real implementation, do not call a synchronous repository that blocks the event loop; use a non-blocking API or offload blocking operations to an appropriate scheduler. You also need to configure a buffer/drop/latest policy if the source cannot slow down according to demand.

## 6. Calling Request-Stream from the Client with RSocketRequester

The client uses <code>RSocketRequester</code> to select a route, send the initial payload, and receive multiple items via <code>retrieveFlux</code>.

~~~java
Flux<PriceUpdate> prices = requester
    .route("prices.watch")
    .data(new PriceWatchRequest("ACME"))
    .retrieveFlux(PriceUpdate.class);

Disposable subscription = prices.subscribe(
    update -> log.info(
        "{} price={}",
        update.symbol(),
        update.price()
    ),
    error -> log.error("Unable to receive prices", error),
    () -> log.info("Price stream completed")
);
~~~

The call above creates a request-stream. The client sends one <code>PriceWatchRequest</code> payload, then receives <code>PriceUpdate</code> items in a Flux. The three callbacks handle data, errors, and completion respectively.

If the user leaves the screen or stops watching that symbol, the client can cancel the subscription:

~~~java
subscription.dispose();
~~~

With Reactor, disposing the subscription propagates cancellation upstream. RSocket translates the cancellation into a CANCEL signal for the corresponding stream. The server should use the cancellation signal to stop the subscription to the data source, release listeners, or cancel running tasks when possible.

A single connection can serve multiple concurrent request-streams. Therefore, the application should hold a Disposable per task or per user; do not share one subscription variable across multiple independent streams.

## 7. Stream Error Handling and Timeouts

Errors in a request-stream can occur before the first item or after the client has already received several items. When an error occurs, the stream terminates with <code>onError</code>; items received earlier have already been processed and are not automatically rolled back.

Some common error sources:

- The route does not exist or the client does not have access permission.
- The server-side data source fails.
- The transport connection is lost or the session closes.
- The serializer cannot decode the payload.
- A downstream operation in the pipeline throws an exception.

Errors can be handled using Reactor operators:

~~~java
Flux<PriceUpdate> safePrices = requester
    .route("prices.watch")
    .data(new PriceWatchRequest("ACME"))
    .retrieveFlux(PriceUpdate.class)
    .doOnError(error -> log.warn("Price stream error", error))
    .onErrorResume(error -> fallbackPriceFeed("ACME"));
~~~

<code>doOnError</code> only observes the error, whereas <code>onErrorResume</code> replaces the error branch with another Publisher. If the fallback is an empty stream, the client receives normal completion after recovery. Ensure the fallback has the same business semantics and does not mask errors that should be surfaced to the user.

Timeouts should also be chosen according to the stream type. A continuously updating stream may need a timeout for intervals with no items received; an event-driven stream that only emits when events happen can legitimately stay silent for long periods. For example:

~~~java
Flux<PriceUpdate> prices = requester
    .route("prices.watch")
    .data(new PriceWatchRequest("ACME"))
    .retrieveFlux(PriceUpdate.class)
    .timeout(Duration.ofSeconds(30));
~~~

Here, timeout applies to the wait time for the next signal according to Reactor semantics. For sparse event sources, use a heartbeat or an SLA-appropriate timeout to avoid terminating the stream merely because no business change occurred.

## 8. Reconnect and Stream Recovery

When an RSocket connection is lost, active request-streams on that connection may terminate with an error. Creating a new connection does not automatically restore old streams. The application needs to decide which streams should be re-subscribed and from which position data should resume.

A typical recovery workflow includes:

1. Detecting that the connection or stream has failed.
2. Reconnecting and waiting for the new RSocket session to become ready.
3. Re-subscribing to the streams that are still needed.
4. If supported by the source, sending a cursor, sequence number, or timestamp in the payload to resume from the last received position.
5. Deduplicating records if the server may replay a range of data.

Do not blindly retry a request-stream. Re-subscribing may create a new stream and receive data from the beginning, from the current point in time, or from a client-provided cursor, depending on the server design. If events can be replayed, the client must handle duplicates using sequence numbers or event IDs.

RSocket Resume is a session-level extension that helps continue frame transmission under suitable configuration and state-retention conditions. It does not replace business cursors or deduplication mechanisms when the application needs to recover a subscription according to domain logic.

## 9. Comparing Request-Stream with Other Interaction Models

Interaction models can share the same payload and route mechanisms, but they differ in data cardinality and transmission direction:

| Interaction Model | Input Data | Output Data | Suitable Use Case |
| --- | --- | --- | --- |
| Request-response | One request | At most one response | Looking up an order or fetching a profile. |
| Fire-and-forget | One request | No business response | Sending an event or command that needs no immediate result confirmation. |
| Request-stream | One request | Multiple responses | Tracking prices, telemetry, or progress. |
| Request-channel | A stream of requests | A stream of responses | Bidirectional data synchronization or continuous interactive processing. |

If the client only needs to send a device ID and receive measurements, request-stream is the natural choice. If the client also continuously sends control commands or sensor data to the server within the same interaction, request-channel may be more appropriate.

## 10. Testing Request-Stream with StepVerifier

You can test the response Publisher using <code>StepVerifier</code> without inspecting logs. For example, with a finite stream:

~~~java
Flux<Integer> response = Flux.just(10, 20, 30);

StepVerifier.create(response)
    .expectNext(10, 20, 30)
    .verifyComplete();
~~~

To verify backpressure, start with zero demand and request items incrementally:

~~~java
StepVerifier.create(Flux.range(1, 3), 0)
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .verifyComplete();
~~~

Cancellation can be tested using a Publisher that observes the cancel signal:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> source = Flux.interval(Duration.ofMillis(100))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source)
    .expectNext(0L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
~~~

In addition to testing an isolated Publisher, integration tests should start a real RSocket server and client over a test transport, call the request-stream route, and verify that data, errors, completion, and cancellation flow properly across both sides.

Scenarios to verify:

- The server emits multiple items in the correct order.
- The server returns an empty stream and completes normally.
- The server emits an error before the first item.
- The server emits several items and then errors.
- The client requests in batches and the server honors demand.
- The client cancels and the server releases the data source.
- Multiple clients open concurrent streams without sharing subscription state.
- Reconnecting and re-subscribing to a stream does not produce duplicate data outside the published policy.

## 11. Common Implementation Mistakes

| Symptom | Possible Cause | How to Check or Fix |
| --- | --- | --- |
| Only one item is received | Client used request-response or server only returned a single value. | Use request-stream and return a Flux on the server. |
| No items are received | Source has not emitted yet, filter removed all data, or stream is empty. | Check the source, filters, and subscription conditions. |
| Client receives errors under increasing load | Hot source emits faster than demand or buffer exceeds its limit. | Choose a buffer/drop/latest policy and measure consumption rate. |
| Server keeps working after client leaves | Source does not react to cancellation or handler called subscribe manually. | Propagate cancellation to the source and let the framework manage the returned Publisher. |
| Duplicate data after reconnect | Client re-subscribes from the beginning or server replays events. | Use a cursor, sequence number, or event ID to deduplicate. |
| Stream times out despite no error | Timeout is shorter than the source's valid silent interval. | Choose an SLA-appropriate timeout or add heartbeats. |

## 12. Key Takeaways

- Request-stream sends one initial request payload and receives zero or more response payloads on the same stream.
- In Java, the client typically receives a <code>Flux&lt;T&gt;</code>; a Spring handler typically returns a <code>Flux&lt;T&gt;</code>.
- REQUEST_STREAM opens the stream and carries initial demand; REQUEST_N requests more data; CANCEL cancels the stream.
- Backpressure regulates the number of emitted items according to demand, but does not replace quotas, rate limits, or buffering policies for hot sources.
- Cancellation must be propagated to the source to release listeners and work that is no longer needed.
- Reconnecting creates a new interaction; resuming from the exact position requires a business cursor or sequence, and may require deduplication.
- Always test data, completion, errors, backpressure, and cancellation with StepVerifier and RSocket integration tests.
