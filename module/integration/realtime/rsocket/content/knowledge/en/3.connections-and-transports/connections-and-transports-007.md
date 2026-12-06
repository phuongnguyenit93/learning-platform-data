# Per-Stream Message Ordering and Cross-Stream Boundaries

RSocket allows multiple interactions to run simultaneously on a single TCP or WebSocket connection. Each interaction is associated with a stream ID and has its own lifecycle. Thanks to multiplexing, a single physical connection can concurrently serve request-response, fire-and-forget, request-stream, and request-channel. However, sharing a connection across multiple streams does not mean all messages belong to a single global business order.

When designing realtime applications, distinguish three things: the order of frames transmitted on the transport, the order of payloads within each stream, and the order in which work completes at the application layer. TCP and WebSocket preserve data ordering on a single connection; RSocket preserves the order of frames belonging to the same stream; while independent handlers can process concurrently and finish in a different order. This lesson explains the scope of each guarantee and how to build business ordering when the system requires it.

## 1. Stream ID and Multiplexing in RSocket

RSocket does not open a separate TCP or WebSocket connection for each request. Instead, logical interactions are multiplexed over one connection. Each stream has an ID so the receiver knows which interaction a frame belongs to.

Key points to remember about stream IDs:

- A stream ID identifies an interaction within the scope of one RSocket connection.
- Stream ID `0` is reserved for connection-level frames, such as certain connection control messages.
- Streams initiated by the two ends of a connection use two separate even and odd ID ranges. In the common client/server model, the client initiates odd stream IDs and the server initiates even stream IDs.
- A stream ID is not a business identifier, event sequence number, or system-wide ID. When a new connection is created, the application cannot use old IDs to infer ordering between interactions on the new connection.

For example, a client can open one stream to receive stock prices and another stream to receive alerts. Both interactions travel through the same socket, yet the receiver still distinguishes frames of each stream via IDs.

```mermaid
flowchart LR
    C[Client] -->|One TCP or WebSocket connection| M[RSocket connection]
    M --> S1[Stream 1: market prices]
    M --> S3[Stream 3: alerts]
    M --> S5[Stream 5: device status]
    S1 --> R[Server]
    S3 --> R
    S5 --> R
```

Multiplexing reduces physical connection count and allows multiple interactions to have independent lifecycles. One stream can finish while other streams keep running. Cancelling one stream also does not mean tearing down the entire connection.

## 2. Frame Ordering Within the Same Stream

RSocket preserves the order of frames belonging to the same stream. When one side emits multiple payloads on the same stream, the other side observes them in that exact stream order. This is essential for data streams with sequential dependencies, such as state updates for the same device.

A stream usually starts with a request frame corresponding to the interaction model. With request-stream, the requester sends the initial request, and then the responder emits payload frames. Each payload can carry data and flags indicating whether the stream continues or has completed. Control frames such as requesting additional elements or cancelling are also attached to the corresponding stream.

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_STREAM (stream 1)
    S-->>C: PAYLOAD A (stream 1)
    S-->>C: PAYLOAD B (stream 1)
    S-->>C: PAYLOAD C (stream 1)
    S-->>C: PAYLOAD COMPLETE (stream 1)
```

The requester receives A before B and B before C on this stream. When the responder marks completion, the stream terminates normally. If the stream terminates with an error, the receiver observes the protocol error signal instead of a continuing sequence of payloads.

Ordering within a single stream has practical implications:

- The subscriber can interpret the next element based on state updated from the previous element.
- Payloads are not reordered simply because other streams are active on the same connection.
- Completion or cancellation signals apply to that stream; they do not automatically terminate other independent streams.
- With request-channel, each emission direction has its own ordering. The requester preserves the order of payloads sent by the requester; the responder preserves the order of payloads sent by the responder. Both directions can progress concurrently, so there is no single total order between an upstream payload and a downstream payload.

Protocol-level frame ordering is an important foundation, but it is not enough to guarantee the order of all business tasks. An application pipeline can still process asynchronously in a way that alters output order or completion order. The next sections separate these two layers.

## 3. Ordering on TCP and WebSocket

The transport determines how RSocket frames are transferred across the network. With TCP, the application receives an ordered byte stream. TCP can split sent data into multiple segments or coalesce multiple writes into a single read; the boundary of one `write` does not reliably correspond to the boundary of one `read`. Therefore, the RSocket transport must read framing metadata and reconstruct complete frames before processing.

With WebSocket, RSocket transmits frames inside binary messages of the WebSocket connection. Messages on the same WebSocket connection are also delivered in order. When WebSocket runs over TCP, data still inherits TCP's ordered byte delivery characteristics.

Over the same TCP or WebSocket connection, the receiver can observe a sequence of frames transmitted in order on the wire. For instance, the sender might send a stream 1 frame, then a stream 3 frame, then another stream 1 frame. The receiver observes that same frame sequence and uses stream IDs to dispatch them to the right interactions.

This does not establish work completion order across streams. Once frames are dispatched, the server may hand stream 1 and stream 3 to different handlers or schedulers. Stream 3's handler can finish before stream 1's handler even though stream 1's frame arrived first. Therefore, byte order on the transport must not be relied upon as a guarantee that business state changes across streams will complete in the same order.

| Scope | What You Can Rely On | What You Should Not Infer |
| --- | --- | --- |
| Bytes on a TCP connection | Receiver gets bytes in the order provided by TCP. | One read corresponds to exactly one frame or one write. |
| Messages on a WebSocket connection | Messages are delivered in order on that connection. | Business handlers complete in message delivery order. |
| Frames within the same RSocket stream | Frame ordering of that stream is preserved. | All async tasks spawned from frames finish sequentially if the app runs them in parallel. |
| Multiple RSocket streams | Each stream has an independent ID and lifecycle; frames can interleave. | There is a global business order across streams. |
| Multiple connections or sessions | Each connection has its own transport and stream IDs. | There is a shared order across events traveling over different connections. |

## 4. Frames Can Interleave Across Streams

Suppose a client monitors two data sources. Stream 1 carries price updates `P1`, `P2`; stream 3 carries alerts `A1`, `A2`. On the connection, frames can interleave as follows:

```text
Frame order on the connection:
  1. stream 1: P1
  2. stream 3: A1
  3. stream 1: P2
  4. stream 3: A2

Order within stream 1: P1 -> P2
Order within stream 3: A1 -> A2
```

This is normal multiplexing behavior. Stream 1 does not need to wait for stream 3 to finish before continuing to emit, and vice versa. Each stream is governed by its own demand and lifecycle.

A server-side processing example shows the difference between frame order and completion order:

```mermaid
sequenceDiagram
    participant T as RSocket transport
    participant H1 as Handler stream 1
    participant H3 as Handler stream 3
    participant DB as Data Store
    T->>H1: P1
    T->>H3: A1
    H1->>DB: Save price update P1
    H3->>DB: Save alert A1
    DB-->>H3: Saving A1 completed
    DB-->>H1: Saving P1 completed
```

In this example, frame P1 arrives before A1, yet saving A1 finishes first. If the two operations are independent, this can be a completely valid result. If A1 is only meaningful after P1 has been applied, the application must model that dependency explicitly using business mechanisms.

## 5. Reactor Pipelines Can Change Output Order

RSocket commonly uses `Flux` to represent a multi-element stream. `onNext` signals from a publisher follow the order emitted by that publisher. However, an asynchronous processing operator can execute multiple elements concurrently. When tasks finish in varying times, output results can appear in completion order rather than input order.

### `flatMap`: Prioritizing Concurrent Processing

`flatMap` allows inner publishers to be subscribed to and processed concurrently. Whichever inner publisher completes first can emit its result first. This is appropriate when elements are independent and throughput matters more than original order.

```java
Flux<Integer> results = Flux.just(1, 2, 3)
    .flatMap(number -> asyncService.process(number));
```

If processing 2 finishes before 1, result 2 may be emitted before result 1. Do not use `flatMap` when input order must be preserved without an additional ordering mechanism.

### `concatMap`: Sequential Processing

`concatMap` waits for the current element's inner publisher to complete before moving to the next element. Thus, output order matches input order, at the cost of not running tasks in the same pipeline concurrently the way `flatMap` does.

```java
Flux<Result> orderedResults = Flux.just(1, 2, 3)
    .concatMap(number -> asyncService.process(number));
```

### `flatMapSequential`: Run Concurrently, Emit in Input Order

`flatMapSequential` can subscribe to and run inner publishers concurrently while emitting results in the input elements' order. If a later inner publisher completes early, its result may have to wait for an earlier inner publisher. This preserves output order but can create buffering when an earlier input takes unusually long to process.

| Operator | Processing Behavior | Output Order |
| --- | --- | --- |
| `flatMap` | Multiple inner publishers can run concurrently. | In the order results become ready; may differ from input order. |
| `concatMap` | Waits for current inner publisher to complete before processing next element. | Preserves input order. |
| `flatMapSequential` | Allows concurrent execution but queues results in input order. | Preserves input order; later results may have to wait. |

When processing an RSocket stream, inspect the entire pipeline after receiving payloads. The transport can preserve ordering perfectly within a stream, yet `flatMap`, custom queues, or multiple workers can still change business order.

## 6. Request-Channel and Bidirectional Ordering

Request-channel allows the requester to send a stream of payloads while concurrently receiving a stream of payloads from the responder. Each direction is an independent emission stream within the same interaction.

For example, a client sends device control operations while the server sends device statuses:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Command 1
    S-->>C: Initial status
    C->>S: Command 2
    S-->>C: Status after command 1
    C->>S: Command 3
    S-->>C: Status after command 2
```

Each side can preserve the order of payloads it sends itself. However, do not read this diagram as a guarantee that the second response is always produced after the second command has finished processing, unless the application protocol designs responses with that relationship. Both directions can progress concurrently; the moment a payload is sent in one direction does not automatically create a causal relationship with a payload in the other direction.

If responses must be matched to specific commands, include a correlation identifier in the payload, such as `commandId` or `correlationId`. The server returns the corresponding identifier in the status or result message. If a command depends on confirmed state from a prior command, the client must wait for the appropriate acknowledgment before sending the next step, or the server must serialize command application.

## 7. Backpressure Is Per-Stream; Transport Is Still Shared

In Reactive Streams, `Subscription.request(n)` expresses a subscriber's demand to a specific publisher. In RSocket, stream flow control lets the receiver signal how many payloads it is ready to accept. One stream's demand is not a shared business counter across all other streams.

For example, a client can request many elements from a market price stream while requesting only a few elements from an alert stream. The two streams have different consumption paces and can continue independently.

However, streams still share physical connection resources: bandwidth, socket buffers, memory, event loops, and server processing capacity. With TCP, losing a segment of data can force subsequent bytes on the same connection to wait for retransmission; RSocket-layer multiplexing does not eliminate TCP head-of-line blocking. WebSocket running over TCP is also subject to this effect.

Therefore, separate two regulation layers:

- **Stream flow control:** regulates how many payloads a subscriber is ready to receive in one interaction.
- **Transport and system regulation:** manages socket buffers, bandwidth, connection limits, processing queues, shared CPU, and memory.

A slow stream does not necessarily stop other streams logically, yet if it builds up large queues or consumes excessive resources, it can still impact streams on the same connection. Set buffer limits, monitor latency, and avoid placing blocking work on the event loop.

## 8. When Is Business Ordering Needed Across Multiple Streams?

Multiple independent streams are a good way to separate unrelated data types or interactions. If events have a before-after relationship, the application must express that relationship explicitly.

### Use One Stream for Events Requiring Order

If events belong to the same session or the same entity and must be observed sequentially, consider sending them over the same stream. For instance, state updates for a single device can be emitted in a single request-stream. This leverages per-stream payload ordering and simplifies receiver-side processing.

### Attach a Version Number or Sequence to Events

When multiple streams or multiple connections are needed, each event should carry business-level ordering metadata. For example:

```java
public record DeviceEvent(
    String deviceId,
    long sequence,
    String eventId,
    String eventType,
    String value
) {}
```

`sequence` increases per device or per aggregate. The consumer can compare the received sequence against the applied version to detect late, duplicate, or missing events. `eventId` helps identify duplicate events on retransmission. Do not use timestamps from different machines as absolute ordering because clocks can drift or lack sufficient resolution.

### Serialize by Key

If multiple devices or customers can be processed independently, work can be partitioned by a key such as `deviceId` or `accountId`. Events with the same key are routed through a sequential queue or actor; different keys can still be processed in parallel. This preserves ordering within the required scope without forcing the entire system into a single global queue.

### Acknowledgment and Idempotent Processing

When ordering or reliability matters, define when an event is considered processed. A successful send at the transport layer does not necessarily mean the business operation committed. Use application-layer responses or acknowledgments when the sender needs confirmation of the result; design idempotent operations and deduplication mechanisms for retries.

Fire-and-forget is appropriate when the requester needs no business response. Because there is no per-message response, do not use the mere completion of sending fire-and-forget as proof that the receiver applied the change. If confirmation is needed, choose an interaction model or application protocol with acknowledgments.

## 9. Example: Two Independent Streams in Spring Boot

Suppose a client needs to monitor prices and alerts. Two routes can return two separate `Flux` instances:

```java
Flux<PriceUpdate> prices = requester
    .route("market.prices")
    .data(marketQuery)
    .retrieveFlux(PriceUpdate.class);

Flux<Alert> alerts = requester
    .route("market.alerts")
    .data(marketQuery)
    .retrieveFlux(Alert.class);
```

Each stream can be processed sequentially internally:

```java
Disposable priceSubscription = prices
    .concatMap(update -> priceService.persist(update).thenReturn(update))
    .subscribe(this::publishPrice);

Disposable alertSubscription = alerts
    .concatMap(alert -> alertService.persist(alert).thenReturn(alert))
    .subscribe(this::publishAlert);
```

`concatMap` preserves processing order for price items within the price pipeline and alert items within the alert pipeline. The two subscriptions remain independent: an alert may be saved before an earlier-arriving price update. If an alert depends on a specific price update, include a key or sequence in the data and validate that relationship at the business layer.

When the UI closes, cancel the subscriptions to stop receiving data and free resources:

```java
priceSubscription.dispose();
alertSubscription.dispose();
```

In a real application, subscription lifecycles should be tied to the user session or the component displaying the data. Upon cancellation, tasks already dispatched to a scheduler or storage system may have already begun; cancellation does not automatically roll back executed side effects. Operations requiring consistency must still have transactions, version checks, or appropriate compensation mechanisms.

## 10. Testing Ordering and Independence

Stream tests should verify payload order within each interaction and check that the application behaves properly when multiple streams run concurrently. With Reactor, `StepVerifier` can verify the emission order of a `Flux`:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamOrderingTest {
    @Test
    void preservesOrderWhenProcessingSequentially() {
        Flux<Integer> values = Flux.just(1, 2, 3)
            .concatMap(value -> Flux.just(value * 10));

        StepVerifier.create(values)
            .expectNext(10, 20, 30)
            .verifyComplete();
    }
}
```

Beyond single-stream tests, add integration tests for the following scenarios:

- Two or more streams share a connection and frames are routed accurately by stream ID.
- Payloads within each stream are processed in order even when frames from different streams interleave.
- One handler finishes slower than another; the application does not mistakenly depend on cross-stream completion order.
- `flatMap` may emit results out of input order; `concatMap` or `flatMapSequential` is used where input order must be preserved.
- Request-channel sends and receives concurrently; correlation IDs match responses to commands accurately.
- Cancelling one stream does not accidentally close independent streams; closing the connection releases all associated interactions.
- High load does not cause unbounded buffer growth or block the event loop.
- Retries or reconnects do not apply duplicate events; sequence and event IDs are validated properly.

When testing concurrency, do not assert ordering between two streams by relying on test machine timing. Check the required invariants, such as increasing sequence per aggregate, each event ID being applied only once, or responses carrying the right correlation ID.

## 11. Common Misconceptions

**Assuming one connection carries only a single message stream.** A connection has a single sequence of frames at the transport layer, but frames carry different stream IDs and are dispatched to independent interactions.

**Assuming a frame arriving first means its business logic finishes first.** Frames may arrive in order on the transport while handlers execute concurrently. Processing time, I/O, and schedulers can change completion order.

**Assuming a `Flux` always keeps its order regardless of operators.** `flatMap` permits concurrent processing and can emit results in completion order. Choose `concatMap` or `flatMapSequential` when input order must be preserved.

**Assuming request-channel has a single total order across both directions.** Each direction has its own emission order; matching commands to responses requires correlation IDs or business sequence numbers.

**Assuming backpressure on one stream protects the entire connection.** Demand is managed per stream, while socket buffers, bandwidth, event loops, and memory can be shared.

**Assuming stream ID is a business sequence.** Stream ID only identifies an interaction within one connection. Use separate event IDs, aggregate IDs, and sequences for business data.

## 12. Key Takeaways

- RSocket multiplexes multiple logical streams over a single TCP or WebSocket connection; stream IDs distinguish interactions.
- Frames belonging to the same stream preserve their order. Different streams can interleave frames and have independent lifecycles.
- TCP and WebSocket preserve data order on the same connection, but that does not guarantee completion order of business handlers.
- Request-channel has two concurrent emission directions; each direction has its own order and needs correlation IDs if messages must be paired.
- Reactor pipelines can alter output order: `flatMap` prioritizes concurrency, `concatMap` processes sequentially, and `flatMapSequential` executes concurrently while emitting in source order.
- Backpressure regulates demand per stream, while transport and server resources remain shared across streams.
- When ordering across multiple streams or connections is required, use business sequences, per-key serialization, acknowledgments, idempotency, and test the invariants that must be upheld.
