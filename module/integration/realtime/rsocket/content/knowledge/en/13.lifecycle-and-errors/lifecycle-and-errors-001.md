# Lifecycle of a Stream from Creation to Termination

## Lesson Objectives

An RSocket interaction begins with a request frame, may exchange multiple payloads, and ends with a complete, error, or cancel signal. Understanding this lifecycle helps you know when to release resources, why a stream stops early, and why the termination of a single stream does not mean the RSocket connection has closed.

After this lesson, you will be able to:

- Distinguish the lifecycles of the transport, the RSocket session, and individual streams.
- Describe the steps from connection establishment to interaction initialization.
- Identify the roles of stream ID, PAYLOAD, REQUEST_N, COMPLETE, ERROR, and CANCEL.
- Distinguish normal completion, requester cancellation, and error termination.
- Observe stream lifecycles in Java, Reactor, and Spring Boot.
- Write tests for complete, error, cancel, and connection loss scenarios.

## Three Lifecycle Layers to Distinguish

When working with RSocket, it is necessary to distinguish three scopes:

1. **Transport connection:** the underlying physical or logical connection, such as TCP or WebSocket. A single connection can carry multiple RSocket streams.
2. **RSocket session:** the protocol state established over the transport after the SETUP process. The session manages frame exchange and streams on the connection.
3. **Interaction/stream:** a specific interaction such as request-response, fire-and-forget, request-stream, or request-channel.

```mermaid
flowchart TB
    T[Transport connection: TCP / WebSocket]
    S[RSocket session]
    T --> S
    S --> A[Stream 1: request-response]
    S --> B[Stream 3: request-stream]
    S --> C[Stream 5: request-channel]
    S --> D[Stream 7: fire-and-forget]
```

Streams can finish at different times. When one request-response ends, another request-stream on the same session can still continue. Only when the transport/session is closed or encounters a connection-level error are multiple active streams affected simultaneously.

The **Stream ID** identifies an interaction within a session. It is used to correlate frames belonging to the same stream. A Stream ID is not a business route, user ID, or command ID; the application still needs its own correlation ID if it wants to link logs and business data across multiple interactions.

## Step 1: Establishing the Transport and RSocket Session

Before sending requests, the two peers must have an active transport. For example, a client opens a TCP connection to the server or establishes a WebSocket handshake to an RSocket endpoint.

Then, the initiating peer sends a **SETUP** frame to start the session. SETUP contains the information needed for protocol establishment, including the MIME types for metadata and data, an optional setup payload, and relevant parameters according to the protocol version.

At this stage, both sides also need compatible configurations for transport, serialization, security, and the protocol capabilities used. If setup fails, no business interactions are opened.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as TCP / WebSocket
    participant S as RSocket Server
    C->>T: Open transport
    T-->>C: Connection ready
    C->>S: SETUP
    Note over C,S: SETUP accepted; session ready to open streams
```

SETUP is a session-level operation. It is not a business request-response and does not consume a stream ID like regular interactions. If the transport is closed, the session on that transport is no longer available. Resume mechanisms, if configured and supported by the implementation, are a separate topic; you should not assume a session always recovers automatically after every disconnect.

## Step 2: Requester Opens an Interaction

Once the session is ready, the requester chooses the interaction model and sends the corresponding opening frame:

| Request frame | Purpose | Response behavior |
|---|---|---|
| `REQUEST_RESPONSE` | Send one request | Receive at most one response payload |
| `REQUEST_FNF` | Send a one-way message | No business response |
| `REQUEST_STREAM` | Send an initial request | Receive a stream of payloads |
| `REQUEST_CHANNEL` | Open a bidirectional exchange | Both sides can send streams of payloads |

The requester assigns a stream ID to the new interaction. Subsequent frames of the interaction use that stream ID so the peer can correlate the data, demand, and termination signals correctly.

For request-stream and request-channel, initial demand information can be sent with the opening frame. Demand indicates the number of items the receiver is ready to receive in the corresponding direction. When more data is needed, the peer sends a **REQUEST_N** frame to request additional items.

For example, a client opens a request-stream to watch quotes:

```java
Flux<Quote> quotes = requester
    .route("quotes.watch")
    .data(new WatchRequest("ACME"))
    .retrieveFlux(Quote.class);
```

Only when a subscription is created does the requester actually begin exchanging data. Simply creating a Reactor publisher without subscribing to it or connecting it to a subscribed pipeline does not start the interaction.

## Step 3: Payload Exchange and Flow Control

After a stream is opened, payloads are exchanged according to the chosen interaction model. For interactions with multiple items, the sender must respect demand from the receiver.

Common frames in this phase:

- **PAYLOAD with NEXT:** carries a subsequent payload.
- **PAYLOAD with COMPLETE:** indicates that the sender has finished emitting data in that direction; the frame can carry only COMPLETE or combine NEXT and COMPLETE to mark the final payload.
- **REQUEST_N:** requests the peer to emit a specified number of additional items.
- **ERROR:** reports an error that terminates the interaction or the scope indicated by the stream ID.

With request-stream, the responder emits PAYLOAD frames to the requester according to demand. The requester can request additional items while consuming.

With request-channel, both sides can emit payloads. Each direction has its own lifecycle: the requester can complete sending requests while still receiving responses; the responder can also complete the response direction while the requester continues sending data. This is not the same as cancelling the entire channel.

Backpressure helps the receiver regulate the number of items it wants to receive. It does not automatically limit stream lifetime, the number of concurrent streams, or payload size. Those limits require separate policies.

## Step 4: How Does a Stream End?

An interaction can end in several ways. You must distinguish a one-way completion signal from a signal that terminates the entire interaction.

### Complete: Normal Termination

Complete means the sender has no more payloads to send in that direction.

- In request-response, the responder usually sends the single result payload with NEXT and COMPLETE together.
- In request-stream, the responder sends COMPLETE after the final item or when no more data remains.
- In request-channel, the requester can complete the request direction while the responder continues sending responses. The responder can also complete the response direction while the requester continues sending requests.
- Fire-and-forget has no response stream for the requester to wait on for complete. The completion of sending FNF on the requester side does not confirm that business processing succeeded on the server.

Complete does not mean the transport connection has closed. Other streams on the same session can still continue.

### Cancel: Requester Does Not Want to Continue

The requester can send **CANCEL** when it no longer wants to receive or maintain the interaction, for example when a user leaves a monitoring screen or a task no longer needs results.

Cancel is an interaction cancellation signal, different from normally completing one direction of a request-channel. The responder should stop related work, cancel internal subscriptions, and release resources as soon as possible.

In Reactor, disposing a subscription on the client side usually leads to cancelling the publisher and can trigger CANCEL for the active stream. Do not use dispose if the goal is only to stop emitting requests while continuing to receive responses; in that case, complete the request publisher according to the request-channel model.

### Error: Termination Due to Failure

An **ERROR** frame terminates a stream due to an error. Errors can come from validation, business logic, serialization, or internal processing. The application needs to classify errors to decide what to report to the client, what to log, and whether to retry.

Distinguish stream-level ERROR from connection-level errors. An ERROR associated with a stream affects only that interaction. A connection-level error (stream ID equal to 0 according to the protocol) can affect the entire session and all streams on the connection.

### Transport Close or Connection Loss

If TCP/WebSocket closes unexpectedly, all streams depending on that session can be interrupted. The client needs to handle the connection error and the indeterminate outcome state. For example, the server may have executed the business operation, but the response never reached the client.

Do not assume that every connection error means the business operation did not run. For operations with side effects, use a command ID, idempotency key, status query, and appropriate retry policy.

## Lifecycle Signal Summary Table

| Signal | Who typically sends it? | Scope | Meaning |
|---|---|---|---|
| SETUP | Session-initiating peer | Session | Start the RSocket session |
| REQUEST_* | Requester | New stream | Open an interaction of a specific type |
| PAYLOAD NEXT | Data-emitting side | One direction of the stream | Send the next item |
| PAYLOAD COMPLETE | Data-emitting side | One direction of the stream | Finish emitting in that direction |
| REQUEST_N | Data-receiving side | One direction of the stream | Request additional items |
| CANCEL | Requester | Stream | Cancel an active interaction |
| ERROR | Peer detecting the error | Stream or connection | Terminate due to error |
| KEEPALIVE | Peer sending keepalive; other peer responds when requested | Connection/session | Maintain and check connection liveness |
| Transport close | Transport or network layer | Session/connection | Connection closes and affects associated streams |

KEEPALIVE is a connection-level mechanism, not a per-stream heartbeat. A stream can remain silent while the session is still active. Conversely, losing the connection can disrupt even streams that are actively exchanging data.

## Lifecycle in Spring Boot and Reactor

Spring Messaging maps RSocket routes to handlers. Reactor return types represent data cardinality and asynchronous lifecycles:

- `Mono<T>`: zero or at most one result.
- `Flux<T>`: may emit zero items, emit multiple items, complete, or error.
- A `Flux` can be cancelled when the consumer is no longer subscribed.

Example request-stream handler:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
class QuoteController {

    private final QuoteService quoteService;

    QuoteController(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @MessageMapping("quotes.watch")
    Flux<Quote> watch(WatchRequest request) {
        return quoteService.watch(request.symbol())
            .doFinally(signal ->
                quoteService.recordStreamTermination(
                    request.symbol(), signal.name()
                )
            );
    }
}
```

`doFinally` is invoked when the publisher completes, errors, or is cancelled. This is a useful place to record stream termination and clean up resources tied to the subscription. The cleanup logic must be safe when called under any termination type.

On the client, similar hooks can be attached:

```java
Flux<Quote> quotes = requester
    .route("quotes.watch")
    .data(new WatchRequest("ACME"))
    .retrieveFlux(Quote.class)
    .doOnSubscribe(s -> log.info("Quote stream subscribed"))
    .doOnNext(q -> log.debug("Quote received: {}", q))
    .doOnComplete(() -> log.info("Quote stream completed"))
    .doOnError(e -> log.warn("Quote stream failed", e))
    .doFinally(signal ->
        log.info("Quote stream terminated: {}", signal)
    );
```

If the user stops watching, the application can dispose the held subscription. Store the subscription in a component with clear lifecycle management to avoid leaking streams after the screen or session has ended.

## Timeouts, Retries, and Indeterminate Outcomes

A timeout is an application or client policy to bound waiting time. It is not the same concept as COMPLETE, CANCEL, or a lease TTL.

For example, a client waits 3 seconds for a request-response. If time expires, the pipeline may emit a timeout error and cancel the subscription. However, the server may have already committed the change before the client timed out. Therefore:

- Only retry automatically when the operation is safe to repeat or has an idempotency key.
- For long-running operations, consider returning a job ID and providing a status query route.
- When a connection drops, distinguish transient errors from non-recoverable business errors.
- Set timeouts appropriate for each interaction type; long-lived streams may need an idle timeout or a separate heartbeat policy rather than a short timeout for the entire stream.

A request-stream can be silent for a period of time and still be valid. If you need to detect streams that are no longer useful, design an application-level idle timeout or an appropriate monitoring policy.

## Cleaning Up Resources When a Stream Ends

Each stream can hold its own resources such as a database subscription, timer, queue, buffer, or listener. When the stream ends, these resources must be released.

A cleanup routine should:

1. Cancel internal subscriptions or listeners when receiving cancel.
2. Close temporary resources on complete or error.
3. Release buffers and references that are no longer needed.
4. Record the termination reason to assist investigation.
5. Ensure cleanup can run safely even when multiple stop signals occur close together.

Do not use a single global state variable to represent the lifecycle of every stream on a connection. Each stream needs its own state and resources; the connection/session manages connection-level resources.

## Testing Stream Lifecycles

A good test should verify both the data and the termination signal. With Reactor, `StepVerifier` helps test complete and error cases:

```java
StepVerifier.create(quoteService.watch("ACME"))
    .expectNextMatches(q -> q.symbol().equals("ACME"))
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

The example above tests the client cancelling the subscription before the publisher finishes on its own. To verify cleanup, use a spy or counter and assert that the cleanup hook is invoked with the CANCEL signal.

Key scenarios:

- Request-response returns one payload and completes.
- Request-stream emits multiple payloads and completes normally.
- Handler emits an error and the client receives the corresponding error.
- Client cancels the stream; server stops the source and releases resources.
- Request-channel completes one direction while the other direction continues.
- Transport closes while multiple streams are active.
- Timeout occurs after the server may have processed the business logic.
- A slow stream does not cause unbounded buffer growth or unexpected impact on other streams.

You should have both unit tests for publishers and integration tests over a real transport. Unit tests verify Reactor logic; integration tests verify frames, serialization, setup, and the behavior of the RSocket implementation in use.

## Observability in Production

To find why a stream ended abnormally, record:

- Connection/session ID and stream ID.
- Business route and correlation ID.
- Interaction model opened.
- Subscribe timestamp, first/last payload timestamps, and terminal signal timestamp.
- Number of payloads emitted/received and relevant demand.
- Termination cause: complete, cancel, stream error, connection error, or transport close.
- Stream lifetime and resources released.

Useful metrics include active stream count, newly opened stream count, average lifetime, complete/error/cancel ratios, closed connection count, and timeout count. Avoid putting sensitive payloads in logs.

When a stream stops, check the error scope first: only that stream or the entire connection/session. This helps determine whether to investigate the handler, publisher, serialization, or transport.

## Design Checklist

Before implementing an RSocket interaction, answer:

1. Does the interaction need request-response, fire-and-forget, request-stream, or request-channel?
2. What condition causes each direction to complete?
3. Who is allowed to cancel, and when should the publisher stop?
4. Which errors terminate only the stream, and which errors drop the connection?
5. Are timeouts and retries safe with business side effects?
6. What resources are created per stream, and on which signal are they cleaned up?
7. Is a correlation ID needed to trace the stream across services?
8. How will you test complete, error, cancel, and connection loss?

Understanding the lifecycle from SETUP, opening a stream, and exchanging payloads to complete/error/cancel helps you design more predictable RSocket applications. Manage each stream's lifecycle separately from the session and transport, and attach cleanup, timeouts, observability, and retries to the right scope.
