# The Four Interaction Models and How to Choose Based on Data Exchange Needs

In the `INTEGRATION_REALTIME_RSOCKET` module, we explore RSocket as an asynchronous, bidirectional, and reactive communication protocol that can run over TCP or WebSocket. An RSocket connection can serve multiple independent interaction streams. Each stream starts with a request; depending on the model, the stream can return data, complete, or emit an error. For streams with responses, the requester can also cancel the subscription when data is no longer needed.

A crucial part of designing an RSocket application is choosing the right interaction model. RSocket provides four models: **Request-Response**, **Fire-and-Forget**, **Request-Stream**, and **Request-Channel**. They differ in the number of messages exchanged and the direction data moves. Choosing the right model makes the API clearly express intent, leverages backpressure, and avoids creating unnecessary confirmation mechanisms.

## 1. Two Roles in an Interaction

In an RSocket interaction, the two sides hold these roles:

- **Requester** is the side that initiates the interaction by sending a request.
- **Responder** is the side that receives the request and processes it; depending on the model, the responder may send back one or more payloads.

Requester and responder are role names for a specific interaction. Over the same connection, an application can initiate one interaction while simultaneously handling another. Therefore, RSocket should not be understood as a fixed one-way setup where one side only sends and the other only receives.

Each payload can carry application data and metadata. In Spring Boot, routing metadata is usually declared via `route(...)`, while server-side methods are mapped with `@MessageMapping`. The four models below describe how payloads are exchanged; they do not depend on whether the connection uses TCP or WebSocket.

## 2. The Four Interaction Models

### 2.1. Request-Response: One Request, at Most One Response

The requester sends one payload and waits for at most one response payload from the responder. The interaction can complete with a result or complete without a payload. In reactive Java, the caller typically receives a `Mono<T>`.

This model fits when the caller needs the result of a specific operation, such as looking up order status, fetching profile details, or asking the server to compute a value.

```java
Mono<OrderStatus> status = requester
    .route("orders.status")
    .data(new OrderStatusQuery(orderId))
    .retrieveMono(OrderStatus.class);
```

The server side can handle the request with a method returning `Mono`:

```java
@MessageMapping("orders.status")
public Mono<OrderStatus> status(OrderStatusQuery query) {
    return orderService.findStatus(query.orderId());
}
```

Do not use Request-Response to simulate a continuous data stream by calling it repeatedly in rapid succession. If the goal is to subscribe to multiple updates, Request-Stream usually expresses the intent better.

### 2.2. Fire-and-Forget: One-Way Send, No Application Response Expected

The requester sends a payload and does not ask the responder to return a result payload. This model fits notifications or events where the sender does not need to know the processing outcome immediately within the same interaction—for example, sending telemetry signals, recording a secondary event, or emitting a notification that requires no confirmation.

With Spring's `RSocketRequester`, the client side can call `send()`:

```java
Mono<Void> sendCompletion = requester
    .route("notifications.publish")
    .data(notification)
    .send();
```

The server side can receive and process the payload as follows:

```java
@MessageMapping("notifications.publish")
public Mono<Void> publish(Notification notification) {
    return notificationService.publish(notification);
}
```

The `Mono<Void>` from `send()` indicates that the client-side send operation has completed per the API. It is not a business response from the server and does not prove that the server processed or durably stored the event. If the user needs to know whether a command was accepted, needs a result code, or needs confirmation that a transaction committed, use Request-Response or an appropriate confirmation mechanism.

Fire-and-Forget also does not automatically create a durable queue. If the application needs guaranteed event delivery across disconnects, it must add storage, retries, deduplication IDs, or use a messaging system capable of message persistence. Do not use Fire-and-Forget for payments or critical data updates when the caller needs to know the outcome.

### 2.3. Request-Stream: One Request, Multiple Responses

The requester sends a payload describing the data it wants to receive. The responder then emits a stream of zero, one, or many payloads. The client side typically receives a `Flux<T>`.

For example, a client subscribes to price updates for a stock ticker. The client only needs to send the subscription condition once; the server sends subsequent updates when data is available:

```java
Flux<PriceTick> ticks = requester
    .route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(PriceTick.class);
```

The server side returns a `Flux`:

```java
@MessageMapping("prices.watch")
public Flux<PriceTick> watch(PriceSubscription subscription) {
    return priceService.watch(subscription.symbol());
}
```

Request-Stream is well suited for live price boards, sensor statuses, processing progress, log tailing, or event lists that the server emits to a client after a single subscription request. The client can cancel the subscription when data is no longer needed; cancellation propagates back up the stream so server-side resources can be released if the publisher handles cancellation properly.

Request-Stream is a one-way stream after the initial request: the requester describes what it wants to receive, and data flows continuously from responder to requester. If the client also needs to send multiple messages throughout the interaction session, consider Request-Channel.

### 2.4. Request-Channel: Multiple Messages in Both Directions

The requester initiates an input stream while simultaneously receiving an output stream. After the opening payload, the requester can continue sending multiple payloads; the responder can also emit multiple payloads back to the requester. Both directions can occur concurrently, and the number of responses does not have to match the number of requests one-to-one.

For example, a client controlling a real-time session continuously sends user actions and receives updated state from the server:

```java
Flux<ClientSignal> clientSignals = signalSource.asFlux();

Flux<ServerUpdate> updates = requester
    .route("session.interact")
    .data(clientSignals)
    .retrieveFlux(ServerUpdate.class);
```

The server side receives a stream of signals and returns a stream of updates:

```java
@MessageMapping("session.interact")
public Flux<ServerUpdate> interact(Flux<ClientSignal> signals) {
    return signals.concatMap(sessionService::handle);
}
```

The handler above illustrates a two-stream signature: the server receives many `ClientSignal` items and emits many `ServerUpdate` items. In a real application, the output stream can also combine the result of handling each signal with real-time events generated independently by the server. `concatMap` is used when signals must be processed sequentially while preserving result order; if business logic permits parallel processing, another operator may be considered, but ordering requirements must be clearly defined.

Request-Channel fits collaborative sessions, device control, real-time games, live interactive sessions, or interfaces where the client continuously sends actions while the server continuously pushes updates. If you only need to send a single one-way event, Request-Channel is usually more complex than necessary.

## 3. Quick Comparison for Choosing a Model

| Model | Data Sent by Requester | Data Sent by Responder | Common Reactive Shape | Suitable Example |
|---|---:|---:|---|---|
| Request-Response | One request | At most one response | Request → `Mono<Response>` | Looking up order status |
| Fire-and-Forget | One payload | No response payload | `send()` → `Mono<Void>` | Sending telemetry needing no confirmation |
| Request-Stream | One initial request | A response stream | Request → `Flux<Response>` | Watching prices or sensors |
| Request-Channel | A stream of payloads | A stream of payloads | `Flux<Request>` → `Flux<Response>` | Bidirectional control session |

You can choose using the following three questions:

1. **Does the sender need a business result?** If no response is needed, Fire-and-Forget may fit. If a response is needed, determine the number of results next.
2. **Does the responder return one result or emit many results over time?** One result fits Request-Response; many results fit Request-Stream.
3. **Does the requester need to keep sending data while receiving the response stream?** If yes, choose Request-Channel. If the requester only sends an initial subscription request, Request-Stream is simpler.

| Practical Need | Model to Consider | Reason |
|---|---|---|
| Send a command and know whether it succeeded or failed | Request-Response | Provides a business result for the client to handle |
| Emit an event needing no immediate confirmation | Fire-and-Forget | No need to open a response stream |
| Subscribe to receive changes from the server | Request-Stream | One opening request, multiple returned items |
| Continuously send actions while continuously receiving updates | Request-Channel | Both sides have data streams |

## 4. Backpressure and Stream Lifecycle

RSocket is designed to work with Reactive Streams. With Request-Stream and Request-Channel, the data receiver can express demand by specifying the number of elements it wants to receive. In the protocol, this mechanism is expressed via `REQUEST_N` messages; the sending publisher should only emit data up to the granted demand. As a result, a slow-processing client can regulate incoming data rates instead of forcing the server to push unboundedly.

In Request-Channel, both directions have independent demand. The client can request the number of updates the server sends back, while the server also observes demand for the signals sent up by the client. When implementing, pay attention to the following points:

- Do not turn a high-rate stream into an unbounded buffer. If buffering is needed, bound its size and define what happens when the buffer is full.
- Choose reactive operators according to ordering and concurrency requirements. `concatMap` preserves processing order; `flatMap` allows tasks to run concurrently and results may arrive out of input order.
- Cancel the subscription when the user leaves the screen or the session ends to stop unnecessary work.
- Fire-and-Forget has no response stream to regulate business workload. If the producer can send faster than the server can handle, apply rate limiting, batching, bounded queues, or choose a model with confirmation.

Backpressure only takes effect when publishers and subscribers in the processing chain honor Reactive Streams. A component that creates an unbounded buffer or ignores demand can still cause the application to consume excessive memory.

## 5. Errors, Retries, and Connection Recovery

With Request-Response, processing errors are typically translated into a `Mono` error signal. With Request-Stream and Request-Channel, errors terminate the respective stream; the client must decide whether to display an error, end the session, or retry. When the client cancels a stream, the responder should stop related work if possible.

Fire-and-Forget provides no response payload for the client to receive business errors from the handler. Therefore, operations whose results must be checked require another observability path, such as logs with a correlation ID, status queryable via Request-Response, or a separate confirmation message.

Retries must be designed alongside idempotency. If a client resends a request after losing a connection, the server may have already processed the earlier request before the response reached the client. For state-mutating commands, use an idempotency key or event ID to avoid applying the same side effect multiple times.

Reconnecting and resuming a running stream are two different problems. RSocket has a Resume mechanism, but the application must configure and maintain the necessary state; do not assume that merely reopening TCP or WebSocket automatically resumes all previous streams. Clearly define behavior upon disconnect: create a new subscription, re-query status, replay from a sequence number, or use a configured resume mechanism.

## 6. Common Misconceptions

- **Using Fire-and-Forget for commands needing confirmation:** the client receives no business result in that interaction. Use Request-Response if you need to know whether the command was accepted or completed.
- **Using Request-Response for continuous polling:** each poll creates a new interaction. If the server can emit changes over time, Request-Stream is usually a better fit.
- **Using Request-Stream when both sides need to send data continuously:** Request-Stream has only one response stream after the initial request. Consider Request-Channel.
- **Using Request-Channel for a simple request:** a bidirectional stream increases lifecycle management complexity. Request-Response is usually easier to understand if only one result is needed.
- **Assuming `send()` means data has been persisted:** completing the send operation is not a server commit confirmation. If business guarantees are needed, design a dedicated response or confirmation mechanism.

## 7. Conclusion

Choose a model based on payload count and data exchange direction: Request-Response for one request needing one result; Fire-and-Forget for one payload needing no application response; Request-Stream for one initial request and multiple responses; Request-Channel for two coexisting data streams in both directions. After choosing the model, design backpressure, error handling, stream cancellation, retries, and connection recovery according to your real-time business requirements.
