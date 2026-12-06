# The `io.rsocket.RSocket` Contract and Four Interaction Methods

In RSocket Java, `io.rsocket.RSocket` is the core API contract for a peer to send and receive reactive interactions. This interface represents an established RSocket endpoint; the same API type is used on both the requester and responder sides. The four primary interaction methods are `fireAndForget`, `requestResponse`, `requestStream`, and `requestChannel`.

These methods return `Mono` or `Flux`, so an API call describes an asynchronous operation. When the publisher is subscribed to, the runtime executes the interaction over the connection. The publisher type indicates whether the caller will receive a single result, a stream of results, or only track the request dispatch.

## 1. Role of the RSocket Interface

`RSocket` is an interaction-layer abstraction. It is neither a regular TCP socket nor a class for manually encoding frames. The transport and protocol runtime handle frame transmission, stream IDs, serialization, and flow control; the application calls methods on the interface to initiate interactions.

A peer can both initiate requests and handle requests from the other peer. Therefore, `RSocket` should not be thought of as a client-only interface. Once a bidirectional connection is established, each side can hold an endpoint to send requests to the other side.

The core interaction methods take the following form:

```java
public interface RSocket {
    Mono<Void> fireAndForget(Payload payload);

    Mono<Payload> requestResponse(Payload payload);

    Flux<Payload> requestStream(Payload payload);

    Flux<Payload> requestChannel(Publisher<Payload> payloads);
}
```

This is a simplified view of the main interaction contract for readability. The interface in the library also includes methods for metadata and connection lifecycle, depending on the RSocket Java version.

## 2. Payload as RSocket's Unit of Data

The four methods accept or return `io.rsocket.Payload`. A Payload has two content regions:

| Region | Role | Examples |
|---|---|---|
| Data | Primary content of the request or response. | JSON of `QuoteRequest`, image bytes, binary data. |
| Metadata | Additional information to route or interpret data. | Route, authentication, trace context, tenant. |

Payload does not inherently carry a Java type like `Quote` or `Order`. At the low-level API, applications work with bytes and need encoders/decoders to convert between objects and payloads. Spring RSocket can handle this via `RSocketStrategies` and message codecs.

Creating simple payloads:

```java
Payload request = DefaultPayload.create("ACME");

Payload requestWithMetadata = DefaultPayload.create(
    "ACME",
    "{\"traceId\":\"trace-123\"}");
```

The second example illustrates data and metadata content as strings. The MIME type describing the metadata must be configured/agreed upon separately between both sides; the JSON string here is the metadata content, not the MIME type name.

`Payload` is often implemented on top of Netty `ByteBuf` and can be a reference-counted object. When using the low-level API, follow the ownership rules of your library version: do not access the buffer after it has been released, do not release it prematurely while the runtime is still using it, and release received payloads after processing if the application owns that reference. Do not pass a `ByteBuf` across asynchronous boundaries without properly calling `retain()`.

## 3. Four Interaction Methods

| Method | Input request | API return | Interaction model |
|---|---|---|---|
| `fireAndForget(Payload)` | Single payload | `Mono<Void>` | One-way, no response payload expected. |
| `requestResponse(Payload)` | Single payload | `Mono<Payload>` | One request, one response. |
| `requestStream(Payload)` | Single payload | `Flux<Payload>` | One request, multiple response payloads. |
| `requestChannel(Publisher<Payload>)` | Payload publisher | `Flux<Payload>` | Two payload streams, each side both sends and receives. |

The main difference lies in data cardinality and transmission direction. Choose the interaction model based on the business contract: sending an event without needing a reply, asking a question and receiving one result, requesting a data stream, or opening a channel for continuous bidirectional exchange.

## 4. `fireAndForget`: Sending Requests Without Waiting for a Response

`fireAndForget(Payload)` sends a request for which the requester does not ask for a response payload. The method returns `Mono<Void>` so the caller can track completion or errors of the send operation.

```java
Mono<Void> sent = socket.fireAndForget(
    DefaultPayload.create("audit: user signed in"));

return sent;
```

Another example is sending telemetry or audit events when the caller needs no response data:

```java
Mono<Void> recordAudit(AuditEvent event) {
    Payload payload = payloadEncoder.encode(event);
    return socket.fireAndForget(payload);
}
```

**Key takeaway:** fire-and-forget has no response payload at the RSocket layer. When `Mono<Void>` completes, it does not by itself prove that business logic on the server was durably persisted or finished processing. It indicates completion of the send operation according to the runtime/transport. If the caller needs business confirmation, use request-response or design an explicit acknowledgement.

If sending fails, the publisher may terminate with `onError`. Handle errors in the caller or let errors propagate through the reactive pipeline; do not swallow errors by subscribing manually without an error handler.

## 5. `requestResponse`: One Request and One Response

`requestResponse(Payload)` sends one payload and returns `Mono<Payload>`. This is the right choice for query-reply operations that yield a single result, such as looking up a record, fetching a current price, or confirming a command.

```java
Mono<Quote> latestQuote(String symbol) {
    Payload request = DefaultPayload.create(symbol);

    return socket.requestResponse(request)
        .map(response -> {
            try {
                return quoteDecoder.decode(response.data());
            } finally {
                response.release();
            }
        });
}
```

`Mono` represents at most one response payload. Callers can use operators like `map`, `flatMap`, `timeout`, `onErrorMap`, or `retryWhen` to process results and errors. Timeouts or retries must account for side effects: a timeout does not prove the server has not processed the request.

Request-response uses the same stream ID for both the request and the response. The runtime handles creating frames, receiving the response, and completing the interaction; the application does not need to manage stream IDs manually.

## 6. `requestStream`: One Request and Multiple Responses

`requestStream(Payload)` opens a request-stream interaction and returns `Flux<Payload>`. The server can emit multiple response payloads over time. The subscriber controls demand via backpressure; the runtime maps that demand to RSocket flow control.

```java
Flux<Quote> watchQuotes(String symbol) {
    Payload request = DefaultPayload.create(symbol);

    return socket.requestStream(request)
        .map(payload -> {
            try {
                return quoteDecoder.decode(payload.data());
            } finally {
                payload.release();
            }
        });
}
```

The example above returns `Flux<Quote>` so the caller decides when to subscribe, how to process each quote, and when to cancel. If the caller only needs the first ten items, it can use:

```java
return watchQuotes("ACME").take(10);
```

`take(10)` cancels upstream after at most ten elements. The runtime can send `CANCEL` so the responder stops associated work. For long-lived streams, clean up resources on completion, error, or cancellation.

## 7. `requestChannel`: Bidirectional Payload Exchange

`requestChannel(Publisher<Payload>)` takes a publisher containing payloads sent by the requester and returns a `Flux<Payload>` containing payloads sent back by the responder. This is a bidirectional model: each side can emit data while simultaneously receiving data from the peer.

```java
Flux<Payload> commands = Flux.just(
    DefaultPayload.create("subscribe:ACME"),
    DefaultPayload.create("set-frequency:1s"),
    DefaultPayload.create("pause:false"));

Flux<Payload> updates = socket.requestChannel(commands);
```

In request-channel, the input publisher describes the stream flowing from requester to responder; the returned `Flux` describes the stream flowing in the opposite direction. A channel starts with an initial payload per protocol rules. Therefore, the application must provide a valid initial element rather than assuming an empty publisher can establish a channel.

Both directions have independent demand and lifecycles:

- Subscriber demand on the response `Flux` regulates how many payloads the responder sends back.
- Demand granted by the responder to the input publisher regulates how many payloads the requester sends up.
- Completion of the input publisher means the requester will send no more payloads; the responder may still have response data to emit.
- Completion of the response `Flux` means the responder has finished its return stream; this does not necessarily happen at the same time as input publisher completion.

This model is useful for realtime control, command-and-event exchange, or a client that simultaneously sends status updates while receiving continuous updates.

## 8. Frame Flows Corresponding to the Four Interaction Models

At the protocol layer, Java methods map to different initiating frames:

| Java API | Initiating frame | Typical response flow |
|---|---|---|
| `fireAndForget` | `REQUEST_FNF` | No response payload. |
| `requestResponse` | `REQUEST_RESPONSE` | One terminal `PAYLOAD` or `ERROR`. |
| `requestStream` | `REQUEST_STREAM` | Multiple `PAYLOAD`s, then `COMPLETE` or `ERROR`. |
| `requestChannel` | `REQUEST_CHANNEL` | Bidirectional `PAYLOAD`s, continuing until both sides complete or cancel. |

Control frames such as `REQUEST_N`, `CANCEL`, `ERROR`, and the `COMPLETE` flag are handled by the runtime. Applications should operate through `Mono`, `Flux`, and `Publisher` rather than constructing frames manually unless writing a protocol implementation.

## 9. Reactive Streams Contract: Subscribe, Demand, and Cancel

Interaction methods return publishers. Therefore, it is necessary to understand the three signals in Reactive Streams:

1. **Subscribe:** a subscriber registers to receive results. The runtime starts or triggers the interaction when the publisher is subscribed to.
2. **Request:** the subscriber requests the number of elements it can consume. For streams and channels, demand regulates the volume of emitted payloads.
3. **Cancel:** the subscriber no longer needs data. Cancellation propagates upstream and can terminate the RSocket stream.

Do not call `subscribe()` inside a service just to "make the request run" and return another publisher. That creates a detached subscription, making it hard for the caller to control errors, cancellation, and completion timing. Compose publishers using operators and return the publisher to the framework or caller that owns the lifecycle.

Example of composing request-response:

```java
Mono<QuoteView> loadQuote(String symbol) {
    return socket.requestResponse(DefaultPayload.create(symbol))
        .map(this::decodeAndRelease)
        .timeout(Duration.ofSeconds(2))
        .map(this::toView);
}
```

With `requestStream` and `requestChannel`, do not request unbounded data if the consumer processes slowly or data can grow continuously. You can control demand with `BaseSubscriber`, `limitRate`, or appropriate operators.

## 10. Errors and Cancellation

Errors in an interaction propagate through the publisher via `onError`. At the protocol layer, an error on a stream is represented by an `ERROR` frame on the corresponding stream ID. Not every stream error means the connection is broken; other independent streams can continue.

Cancellation occurs when a subscriber cancels the subscription, for example when a user leaves a screen or a `take` operator has received enough elements. The runtime can send `CANCEL` to the peer. The responder should observe cancellation to stop queries, close resources, or halt background tasks whenever possible.

```java
Flux<Quote> quotes = socket.requestStream(
        DefaultPayload.create("ACME"))
    .doOnCancel(() -> log.debug("Quote stream cancelled"))
    .doFinally(signal -> log.debug("Quote stream ended: {}", signal));
```

Do not assume cancellation undoes side effects already performed. If an order creation request was already processed before cancel or timeout arrived, cancelling the stream does not automatically roll back the business transaction.

## 11. Lifecycle of an RSocket Endpoint

Beyond the four interaction methods, `RSocket` also provides APIs related to endpoint state and connection lifecycle. Depending on the version, common APIs include:

| API | Meaning |
|---|---|
| `availability()` | Returns endpoint availability as a value from `0.0` to `1.0`; applications can use this as a health/readiness signal for accepting requests. |
| `onClose()` | Publisher that completes when the endpoint closes or the connection terminates. |
| `dispose()` | Initiates closing the endpoint and releasing associated resources. |
| `metadataPush(Payload)` | Sends one-way connection-level metadata; this is a separate API, not one of the four primary interaction models. |

Example of observing lifecycle:

```java
socket.onClose()
    .doFinally(signal -> log.info("RSocket closed: {}", signal))
    .subscribe();
```

In Spring applications, the framework typically manages requester and connection lifecycles. If you use `RSocketConnector` or `RSocketServer` directly, close endpoints properly and handle `onClose()` to prevent resource leaks.

## 12. Using RSocket via Spring Boot

Spring provides higher-level abstractions over `RSocket` so applications can work with Java objects and routes. `RSocketRequester` constructs the corresponding interactions:

```java
Mono<Quote> quote = requester
    .route("quotes.latest")
    .data(new QuoteRequest("ACME"))
    .retrieveMono(Quote.class);

Flux<Quote> stream = requester
    .route("quotes.stream")
    .data(new QuoteRequest("ACME"))
    .retrieveFlux(Quote.class);
```

On the server side, you can use `@MessageMapping` and return types to express interactions:

```java
@Controller
class QuoteController {

    @MessageMapping("quotes.latest")
    Mono<Quote> latest(QuoteRequest request) {
        return quoteService.latest(request.symbol());
    }

    @MessageMapping("quotes.stream")
    Flux<Quote> stream(QuoteRequest request) {
        return quoteService.stream(request.symbol());
    }

    @MessageMapping("audit.record")
    Mono<Void> record(AuditEvent event) {
        return auditService.record(event);
    }

    @MessageMapping("quotes.channel")
    Flux<Quote> channel(Flux<QuoteCommand> commands) {
        return quoteService.handle(commands);
    }
}
```

Spring converts payloads and metadata through message codecs, routes by route metadata, and manages subscriptions for the publishers returned by handlers. At the application level, keep `Mono`/`Flux` throughout services so errors and cancellations propagate correctly across the request lifecycle.

## 13. Choosing a Method Based on Business Requirements

| Need | Suitable method | Notes |
|---|---|---|
| Send logs/events where caller needs no response | `fireAndForget` | Do not use when caller needs confirmation of business processing. |
| Look up an object or request a single result | `requestResponse` | Handle timeouts and errors explicitly. |
| Receive continuous prices, status, or events from one request | `requestStream` | Pay attention to demand, cancellation, and cleanup. |
| Simultaneously send commands and receive continuous data | `requestChannel` | Manage demand and completion in both directions. |

A common design mistake is using `requestStream` for scenarios requiring bidirectional data exchange. If the client also needs to send payloads continuously while receiving responses, `requestChannel` expresses the contract more accurately. Conversely, if only a single request needs to be sent to receive a response stream, `requestStream` is simpler.

## 14. Testing the Four Interaction Models

Test both publisher semantics and protocol behavior over a real connection or an appropriate test transport.

**Fire-and-forget:** verify the server receives the request and the client-side publisher completes/errors matching the send status. If side effects need verification, verify via separate business state because fire-and-forget returns no response payload.

**Request-response:** verify exactly one response is decoded, errors propagate back to the client, and timeouts are handled.

**Request-stream:** verify payload ordering, batched demand, completion, errors, and cancellation after `take(n)`.

**Request-channel:** verify multiple inbound and outbound payloads, independent completion of both directions, backpressure, and channel cancellation.

At the Reactor layer, `StepVerifier` can verify publishers:

```java
StepVerifier.create(socket.requestStream(
        DefaultPayload.create("ACME")))
    .expectNextCount(3)
    .thenCancel()
    .verify();
```

This is an illustrative test for a stream producing at least three elements before cancellation. In real tests, configure the test server to emit deterministic data and release every received `Payload`.

## 15. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Thinking `fireAndForget` confirms server completion. | Caller may report success even though server-side logic has not finished. | Use request-response or a separate acknowledgement if confirmation is required. |
| Using `requestResponse` for continuously emitted data. | Forces multiple separate requests and poorly expresses streams. | Use `requestStream` or `requestChannel` depending on data flow direction. |
| Using `requestStream` when the client also needs to stream data. | Cannot express a streaming request direction. | Use `requestChannel`. |
| Calling `subscribe()` manually inside a service. | Loses propagation of errors and cancellation to the caller. | Return `Mono`/`Flux` and compose with operators. |
| Ignoring demand in streams/channels. | Buffers grow or consumers become overwhelmed. | Control backpressure and bound buffers. |
| Forgetting to release Payload/ByteBuf. | Native memory leaks or accessing buffers after release. | Follow ownership rules; retain/release according to lifecycle. |
| Not handling errors and cancellation. | Streams continue holding resources or errors get lost. | Handle `onError`, `doFinally`, `doOnCancel`, and cleanup. |
| Retrying operations with side effects without idempotency. | Business actions may execute multiple times after timeouts or reconnects. | Use idempotency keys and reconcile results. |

## References

- [RSocket Java — API](https://github.com/rsocket/rsocket-java) — `io.rsocket.RSocket` interface, `Payload`, connector, and server.
- [RSocket Protocol](https://rsocket.io/about/protocol/) — the four interaction models and corresponding frames.
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html) — `RSocketRequester`, `@MessageMapping`, and reactive integration.
- [RSocket Java 1.1.5 — RSocket Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/RSocket.html) — Java-layer API contract.

## Conclusion

`io.rsocket.RSocket` defines how a peer initiates reactive interactions. `fireAndForget` sends one-way without expecting a response payload; `requestResponse` receives a single response; `requestStream` receives multiple responses; `requestChannel` exchanges payload publishers bidirectionally. These methods combine with `Mono`, `Flux`, demand, and cancellation to describe the interaction lifecycle. When implementing, choose the interaction model according to the business flow, compose publishers end-to-end, manage Payload/ByteBuf ownership properly, and handle errors, backpressure, and cancellation on both sides.
