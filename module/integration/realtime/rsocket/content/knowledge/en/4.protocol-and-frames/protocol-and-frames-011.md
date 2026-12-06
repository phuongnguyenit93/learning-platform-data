# Reading Frame Sequence Diagrams to Understand an RSocket Exchange

When reviewing RSocket logs or communication diagrams, you often see names such as `SETUP`, `REQUEST_RESPONSE`, `REQUEST_STREAM`, `PAYLOAD`, `REQUEST_N`, `CANCEL`, and `ERROR`. These are frame or signal names at the protocol layer. If you only read the names without knowing who sent them, which stream they belong to, and what state they change, it is easy to mistake a single exchange for a long-running streaming session.

This lesson explains how to read frame sequence diagrams from transport opening and RSocket session setup through client requests, server payload delivery, demand throttling, and stream termination. Examples focus on RSocket's four interaction models: request-response, fire-and-forget, request-stream, and request-channel. The goal is to trace an exchange and track down why a stream completed, canceled, or failed.

## 1. What Is a Sequence Diagram Describing?

A sequence diagram lays out participants horizontally and time vertically. Each arrow represents an action or message from sender to receiver. When a diagram describes RSocket at the protocol level, arrow labels should show at least:

- **Frame type:** which frame is sent, such as `REQUEST_STREAM` or `PAYLOAD`.
- **Stream ID:** which interaction the frame belongs to; frames of the same stream share the same ID.
- **Payload/metadata:** accompanying business data or metadata, if any.
- **Flags and demand:** whether a payload is a next item or completes a sending direction; how many items the receiver requested.
- **Outcome:** whether the stream continues, completes, is canceled, or ends in an error.

An application-level diagram might simply write "client calls API" and "server returns data". A frame diagram needs more detail: which frame opened that call, whether the reply is `PAYLOAD` or `ERROR`, and which signal ended the stream. Not every diagram needs every byte or every control frame; pick the level of detail sufficient to answer the question under investigation.

### 1.1. Distinguishing Transport, Session, and Stream

| Layer | Role | Examples |
|---|---|---|
| Transport | Establishes the channel between two endpoints and carries bytes/frames. | TCP/TLS or WebSocket/WSS. |
| RSocket connection/session | Exchanges setup and connection-level control frames. | `SETUP`, `KEEPALIVE`, `METADATA_PUSH`. |
| RSocket stream | Represents an independent interaction on the connection. | Request-response fetching status or request-stream watching prices. |
| Business payload | Content understood and processed by the application. | `StockQuery`, `PriceUpdate`, `DeviceCommand`. |

An RSocket connection can carry many concurrent streams. Therefore, `CANCEL` on one stream does not mean closing the transport; one response completing does not mean the entire session has ended. When reading a diagram, always verify whether an arrow affects the transport, the connection, or a specific stream.

## 2. Connecting and Establishing an RSocket Session

RSocket runs over a supported transport. With TCP, the client opens a TCP connection and may establish TLS before exchanging RSocket frames. With WebSocket, both sides complete an HTTP Upgrade to obtain a WebSocket channel; RSocket frames are then sent over the WebSocket transport. TCP/TLS handshakes or HTTP Upgrades happen at the transport layer and are not `REQUEST_RESPONSE` or business interactions.

Once the transport is ready, the initiator sends a `SETUP` frame to start the RSocket session. `SETUP` uses stream ID `0` and carries initial parameters such as protocol version, keepalive interval, lifetime, data and metadata MIME types, and optional setup payload. If the server rejects setup, it can return a connection-level `ERROR` with stream ID `0`; at that point no business streams have been opened.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant T as Transport
    participant S as RSocket Server
    C->>T: Open TCP/TLS or WebSocket
    T-->>C: Transport ready
    C->>S: SETUP (streamId=0, version, keepalive, MIME types)
    alt Server accepts setup
        Note over C,S: Session ready for interactions
    else Server rejects setup
        S-->>C: ERROR (streamId=0, setup failure)
    end
```

In the normal flow, the server does not need to send a separate "SETUP ACK" frame to confirm setup. The client begins opening streams after the session is established per transport/implementation. If leasing is enabled, the server can send `LEASE` to limit how many requests the client is allowed to initiate over a period; this is optional and not a mandatory step in every session.

### 2.1. Stream ID Connects Frames to Interactions

Every RSocket interaction has a stream ID. Opening frames initiated by the client normally use odd IDs; interactions initiated by the server use even IDs. Stream ID `0` is reserved for connection-level frames such as `SETUP`, `KEEPALIVE`, or `METADATA_PUSH`.

For example, a client can open a request-response with stream ID `1`, a request-stream with ID `3`, and a request-channel with ID `5`. These are illustrative examples; applications do not pick IDs arbitrarily, as the RSocket implementation manages ID allocation. Responses and control frames for an interaction continue carrying that stream's ID.

When reading logs, group frames by stream ID before inferring business order. Two consecutive frames on the wire can belong to two different streams. Ignoring the ID can cause you to mistake one request's payload for another's response, or think a stream completed when only an adjacent stream finished.

## 3. Reading a Request-Response Exchange

Request-response is the simplest example to begin reading frames. The client sends one request and the server returns at most one response. At the protocol level, the client opens the interaction with `REQUEST_RESPONSE`; the server returns one `PAYLOAD` carrying `NEXT` and `COMPLETE` flags, or returns `ERROR` if processing fails.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_RESPONSE (streamId=1, StockQuery)
    Note right of S: Process one request
    S-->>C: PAYLOAD (streamId=1, NEXT | COMPLETE, Stock)
    Note over C,S: Stream 1 ends; connection stays open
```

Reading the diagram step by step:

1. `REQUEST_RESPONSE` opens stream `1` and carries the initial request payload.
2. The server decodes the payload, routes it to a handler, and executes business logic.
3. The server sends `PAYLOAD` with `NEXT` to deliver the response; `COMPLETE` indicates the server finished its sending direction on the stream.
4. The client receives the response; stream `1` ends, while other streams on the same connection can keep running.

If the server cannot process it, instead of a response payload it can send `ERROR` on stream `1`. This is an error for that interaction; it does not necessarily close the connection. Only if the transport closes are all streams using that transport affected.

In Spring Boot, handlers are usually written at the message level rather than building frames manually:

```java
@Controller
class StockController {

    private final StockService stockService;

    StockController(StockService stockService) {
        this.stockService = stockService;
    }

    @MessageMapping("stock.check")
    Mono<Stock> check(StockQuery query) {
        return stockService.find(query.symbol());
    }
}
```

The client uses `RSocketRequester`:

```java
Mono<Stock> stock = requester
    .route("stock.check")
    .data(new StockQuery("ACME"))
    .retrieveMono(Stock.class);
```

`@MessageMapping` and `retrieveMono` are application-layer APIs. The Spring/RSocket runtime translates those calls into `REQUEST_RESPONSE` and `PAYLOAD` frames. When debugging, correlate application logs with frame diagrams to see whether the request was opened, whether the handler replied, and whether the stream ended as expected.

## 4. Reading Fire-and-Forget

Fire-and-forget is used when the sender needs to deliver a payload without expecting a business response. The client opens the interaction with `REQUEST_FNF`; the server receives and processes it per application policy. The protocol does not require the server to send a response payload for that request.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_FNF (streamId=3, TelemetryEvent)
    Note right of S: Receive and process event
    Note over C,S: No response payload for this stream
```

Having no response does not mean the server persisted data durably or succeeded in business processing. The client receives no processing confirmation from the server through a fire-and-forget interaction. If you need to know the outcome, use request-response, request-channel, or a separate acknowledgment mechanism. If events can be retried, design event IDs/idempotency to prevent duplicate processing.

Fire-and-forget is also not a way to "bypass backpressure and send infinitely". Applications still need rate limits, buffer bounds, and in-flight request limits matched to system capacity. Lacking a response describes the interaction style, not the removal of resource constraints on the client, server, or transport.

## 5. Reading Request-Stream and Demand

Request-stream is used when the client sends one initial request and wants to receive multiple payloads from the server. The opening frame is `REQUEST_STREAM`; it carries the request payload and an `initialRequestN` value—the initial number of payloads the client is ready to receive. When more data is needed, the client sends `REQUEST_N` on the same stream.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_STREAM (streamId=5, initialRequestN=2, QuoteQuery)
    S-->>C: PAYLOAD (streamId=5, NEXT, Quote 1)
    S-->>C: PAYLOAD (streamId=5, NEXT, Quote 2)
    Note over C: Initial demand satisfied
    C->>S: REQUEST_N (streamId=5, n=2)
    S-->>C: PAYLOAD (streamId=5, NEXT, Quote 3)
    S-->>C: PAYLOAD (streamId=5, NEXT | COMPLETE, Quote 4)
```

In this example, the client opens stream `5` and initially requests two elements. The server sends two payloads. When the client asks for two more elements via `REQUEST_N`, the server can continue emitting data. Finally, the server sends the last payload with both `NEXT` and `COMPLETE`, meaning that payload is a data item and also ends the server's sending direction.

`REQUEST_N` expresses demand from receiver to sender. It is not a command saying "server, send N frames immediately"; it is the additional number of elements the sender is permitted to emit under flow control. The server may emit fewer if the source does not have new items yet. If the client does not request more, the server must respect demand and refrain from arbitrarily emitting payloads on that stream.

The client can cancel the stream with `CANCEL` if the user no longer needs data. The server must then cancel the underlying subscription or work to release resources. If the server terminates with an error, it sends `ERROR` on the corresponding stream ID.

In Spring, a handler returning `Flux<T>` typically represents a response stream:

```java
@MessageMapping("quotes.{symbol}")
Flux<Quote> watch(@DestinationVariable String symbol) {
    return quoteService.watch(symbol);
}
```

Client receiving the stream:

```java
Flux<Quote> quotes = requester
    .route("quotes.{symbol}", "ACME")
    .retrieveFlux(Quote.class);
```

When downstream consumes `Flux`, Reactive Streams demand is mapped by the runtime onto RSocket flow control. Therefore, handler authors usually do not send `REQUEST_N` directly; understanding the frame helps observe behavior and design data sources that respect demand.

## 6. Reading Request-Channel: Two Data Directions on One Stream

Request-channel is used when the client both sends a stream of payloads to the server and receives a stream of payloads from the server within the same interaction. The opening frame is `REQUEST_CHANNEL`; besides the initial payload, it carries `initialRequestN` to tell the server the initial demand for the response stream.

Afterward, the client can send additional `PAYLOAD`s for subsequent commands. The server can send `REQUEST_N` to request more items from the client's command stream. In the opposite direction, the client can send `REQUEST_N` to request more events from the server. Both directions have separate demand because each side is simultaneously producer for one flow and consumer for the other.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_CHANNEL (streamId=7, initialRequestN=2, Command 1)
    Note over C,S: One stream with two payload directions
    S-->>C: PAYLOAD (streamId=7, NEXT, Event 1)
    S-->>C: PAYLOAD (streamId=7, NEXT, Event 2)
    C->>S: REQUEST_N (streamId=7, n=2) - need more events
    S->>C: REQUEST_N (streamId=7, n=2) - need more commands
    C->>S: PAYLOAD (streamId=7, NEXT, Command 2)
    C->>S: PAYLOAD (streamId=7, NEXT, Command 3)
    C->>S: PAYLOAD (streamId=7, COMPLETE) - client out of commands
    S-->>C: PAYLOAD (streamId=7, NEXT | COMPLETE, Final Event)
```

How to read the diagram:

1. The client opens stream `7` with `REQUEST_CHANNEL`, sends the first command, and announces initial demand for the response stream.
2. The server sends events according to initial demand.
3. The client sends `REQUEST_N` to ask for more events from the server.
4. The server sends `REQUEST_N` in the reverse direction to ask for more commands from the client.
5. The client continues sending commands via `PAYLOAD`.
6. The client sends `PAYLOAD` with the `COMPLETE` flag to indicate it finished its command-sending direction. The server can still emit remaining events.
7. The server sends the final event with `NEXT | COMPLETE` to end the response direction.

This diagram shows why `REQUEST_CHANNEL` is not just a prolonged request-response. Both sides can emit multiple payloads and throttle demand in the direction they receive. One side finishing its sending direction does not automatically close the other direction; `CANCEL` is the stream-cancellation signal when the initiator no longer wants to continue the interaction.

In Spring Messaging, a method accepting `Flux<Command>` and returning `Flux<Event>` is typically mapped to request-channel:

```java
@MessageMapping("device.control")
Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
    return commands.concatMap(deviceService::execute);
}
```

The client sends a publisher and receives a response stream on the same route:

```java
Flux<DeviceEvent> events = requester
    .route("device.control")
    .data(commandPublisher)
    .retrieveFlux(DeviceEvent.class);
```

This is an application-level API. The runtime handles creating `REQUEST_CHANNEL`, `PAYLOAD`s, `REQUEST_N`, and corresponding termination signals. When reading logs, inspect the same stream ID across both directions rather than looking at only one message direction.

## 7. Reading Common Frames and Flags

Frame names indicate the type of protocol action. Certain indicators like `NEXT` and `COMPLETE` are flags on the `PAYLOAD` frame rather than standalone frame types.

| Frame or flag | Meaning when reading a diagram | Scope |
|---|---|---|
| `SETUP` | Starts an RSocket session, exchanges initial parameters. | Connection, stream ID `0`. |
| `REQUEST_RESPONSE` | Opens an interaction with one request and at most one response. | One stream. |
| `REQUEST_FNF` | Sends one payload without awaiting a business response. | One stream. |
| `REQUEST_STREAM` | Opens a response stream from the server and sends initial demand. | One stream. |
| `REQUEST_CHANNEL` | Opens an interaction with payload streams in both directions and initial demand for responses. | One stream. |
| `PAYLOAD` | Carries data, metadata, or both; may carry flags. | One stream. |
| `REQUEST_N` | Consumer asks producer to emit an additional number of payloads. | One stream. |
| `CANCEL` | Cancels an active interaction/stream. | One stream. |
| `ERROR` | Reports an error; stream ID `0` is for connection/setup errors, non-zero IDs are for the corresponding stream. | Connection or stream. |
| `KEEPALIVE` | Keeps connection alive and helps detect an unresponsive peer. | Connection, stream ID `0`. |
| `METADATA_PUSH` | Pushes metadata at connection level without opening a business stream. | Connection, stream ID `0`. |
| `LEASE` | Grants permission to initiate a number of requests within a time limit if leasing is enabled. | Connection, stream ID `0`. |

### 7.1. PAYLOAD Flags

`PAYLOAD` is the content-carrying frame. Important flags include:

- **`NEXT`:** frame carries a next payload in the stream. Payload can hold data, metadata, or both.
- **`COMPLETE`:** sender has finished its sending direction on the stream.
- **`FOLLOWS`:** current payload is part of a fragmented payload; subsequent fragments must still be reassembled before processing as one complete payload.

`NEXT` and `COMPLETE` can appear together. For instance, `PAYLOAD(NEXT | COMPLETE)` both carries the final element and signals completion of the sending direction. `PAYLOAD(COMPLETE)` without `NEXT` can signal completion with no new data element. Thus, never read `COMPLETE` as a separate frame or assume it always means "close the entire connection".

### 7.2. Data and Metadata in Payloads

RSocket payloads can contain data and metadata. Data is usually serialized business content, such as JSON or a binary format. Metadata can carry route, MIME type, or auxiliary info like tracing and authentication per application convention. The metadata flag indicates the frame has a metadata section; its content and interpretation depend on MIME type and agreement between both sides.

When reading logs, a `PAYLOAD` frame might not show legible data if the payload is binary or the logger redacts data. In such cases, use stream ID, route, frame type, flags, timestamps, and payload sizes to deduce control flow. Never log tokens or sensitive data merely to make diagrams easier to read.

## 8. Keepalive and Connection-Level Frames

Not every frame belongs to a business stream. `KEEPALIVE` and `METADATA_PUSH` use stream ID `0` because they act at the connection level.

With keepalive, one side sends `KEEPALIVE` on a configured cadence. The frame can request the peer to respond; the peer returns a keepalive when the respond flag is set. If expected activity is not received within the allowed window, the implementation can consider the connection dead and close it. Keepalive helps detect broken connections or unresponsive peers; it does not confirm that a business command has been processed.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: KEEPALIVE (streamId=0, request response)
    S-->>C: KEEPALIVE (streamId=0)
    Note over C,S: Connection still responsive
```

`METADATA_PUSH` lets you send metadata at the connection level without creating a request-response stream. It can carry session info or metadata agreed by the application, but should not substitute for business payloads requiring acknowledgment or an independent stream lifecycle.

If leasing is enabled, the server can send `LEASE` to announce how many requests the client may initiate and the lease duration. When reading a diagram with `LEASE`, interpret it as a connection-level limit on opening new requests—not `REQUEST_N` demand for an active response stream.

## 9. Reading Errors and Termination of an Interaction

When a stream fails to reach its expected outcome, look for the final frame of that exact stream. Three common cases are:

| Clue in diagram/log | Interpretation | Investigation direction |
|---|---|---|
| `PAYLOAD` with `COMPLETE` | One side finished its sending direction. | Check whether the opposite direction is still active. |
| `CANCEL` | Stream was canceled by the initiating side. | Check for user leaving screen, timeout, or disposed subscription. |
| `ERROR` | Stream or connection ended due to protocol/application error. | Read error code/message, stream ID, and corresponding handler logs. |

In request-channel, one side can end its sending direction with `PAYLOAD(COMPLETE)` while the other side still sends responses. If the client no longer wants data, it cancels the stream with `CANCEL`. In request-stream, the client usually cancels when no longer needing more items; the server can finish naturally with `PAYLOAD(COMPLETE)` or signal an error with `ERROR`.

Distinguishing stream errors from connection errors is essential. `ERROR` on a non-zero stream ID applies to one specific interaction. `ERROR` on stream ID `0` is a connection-level error, such as setup failure. Transport closure can render all streams on the connection unable to communicate, even without seeing individual `ERROR` frames for every stream.

Retrying also requires inspecting business semantics. Read requests are generally easier to retry than commands that create transactions or mutate device state. For side-effecting operations, use command IDs/idempotency keys and persist processing state; a dropped stream does not prove the server never executed the command.

## 10. From Frame Diagrams to Spring Boot Code

Spring Messaging lets you write handlers using data types and Reactor without building frames manually. Return types and input parameters hint at the interaction type the runtime maps to:

| Handler | Typical mapped interaction |
|---|---|
| `Mono<Response> method(Request request)` | Request-response. |
| `Mono<Void> method(Request request)` | Fire-and-forget. |
| `Flux<Response> method(Request request)` | Request-stream. |
| `Flux<Response> method(Flux<Request> requests)` | Request-channel. |

For example, a controller can provide both request-response and request-stream:

```java
@Controller
class MarketController {

    private final MarketService marketService;

    MarketController(MarketService marketService) {
        this.marketService = marketService;
    }

    @MessageMapping("market.snapshot")
    Mono<Quote> snapshot(QuoteQuery query) {
        return marketService.snapshot(query.symbol());
    }

    @MessageMapping("market.watch.{symbol}")
    Flux<Quote> watch(@DestinationVariable String symbol) {
        return marketService.watch(symbol);
    }
}
```

Client calling both routes:

```java
Mono<Quote> snapshot = requester
    .route("market.snapshot")
    .data(new QuoteQuery("ACME"))
    .retrieveMono(Quote.class);

Flux<Quote> updates = requester
    .route("market.watch.{symbol}", "ACME")
    .retrieveFlux(Quote.class);
```

In frame logs, the `snapshot` call corresponds to one `REQUEST_RESPONSE` and one `PAYLOAD(NEXT | COMPLETE)` reply. The `watch` call corresponds to `REQUEST_STREAM`, response `PAYLOAD(NEXT)` frames, and a completion signal when the source finishes or is canceled. Route names are application-level routing information; they normally live in metadata rather than stream ID.

For debugging, cross-reference three views: application logs show routes and payload types; Reactor logs show subscriptions, demand, and cancellation; protocol logs show frame types, stream IDs, flags, and timestamps. Together, these three views pinpoint whether an issue lies in the handler, backpressure, or transport.

## 11. Procedure for Reading an Unfamiliar Diagram

When presented with an unfamiliar RSocket sequence diagram or trace, read it in this order:

1. **Identify the transport:** TCP/TLS or WebSocket/WSS? Has the handshake completed?
2. **Locate `SETUP`:** Was the RSocket session established? Is there an `ERROR` with stream ID `0`?
3. **Group by stream ID:** Separate independent interactions before reading payloads.
4. **Find the opening frame:** `REQUEST_RESPONSE`, `REQUEST_FNF`, `REQUEST_STREAM`, or `REQUEST_CHANNEL`?
5. **Read arrow directions:** Who is producer and who is consumer in each direction? `REQUEST_N` always flows from consumer to producer.
6. **Read payload flags:** `NEXT` signals an element; `COMPLETE` signals sending direction done; `FOLLOWS` signals more fragments.
7. **Find the endpoint:** Did the stream complete naturally, get `CANCEL`ed, or terminate with `ERROR`?
8. **Check the connection:** Are there `KEEPALIVE`, `METADATA_PUSH`, `LEASE`, or transport closes affecting multiple streams?
9. **Correlate with business logic:** Which route was called, what payload was sent, and which handler produced the response?

A short checklist when a trace behaves unexpectedly:

- Was there a successful `SETUP` before requests?
- Did the client open the right interaction type?
- Does the response share the same stream ID as the opening request?
- For streaming, is initial request N greater than 0 and are subsequent `REQUEST_N` frames sent when needed?
- Is the producer emitting beyond demand or stalled for lack of demand?
- Which direction is `COMPLETE` ending? Is the other direction still active?
- Was there a `CANCEL`, `ERROR`, or transport close before the expected payload?
- Did logs redact binary payloads or metadata, hiding route decoding?

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `SETUP` is the first business request. | `SETUP` establishes the RSocket session at connection scope; business requests open separate streams. |
| Every frame is a new request. | Multiple frames can share the same stream ID and belong to one interaction. |
| `PAYLOAD` always means a server response. | Both client and server can send `PAYLOAD` in request-channel. |
| `REQUEST_N` is sent by the producer to announce upcoming items. | The consumer sends `REQUEST_N` to ask the producer to emit more items. |
| `COMPLETE` is a separate frame that closes the connection. | `COMPLETE` is a flag on `PAYLOAD` marking a sending direction as finished. |
| `CANCEL` and `COMPLETE` are the same. | `COMPLETE` reports the producer naturally finished emitting; `CANCEL` aborts the stream at the initiator's request. |
| Fire-and-forget guarantees the server processed it successfully. | The client receives no business response; add a separate acknowledgment if confirmation is needed. |
| When one stream ends, the connection closes too. | Only that stream ends; the connection can continue carrying other streams. |
| Keepalive confirms business processing succeeded. | Keepalive checks connection liveness, not business payload processing. |

## 13. Summary of How to Interpret

Read RSocket along two axes: **stream ID tells you which interaction a frame belongs to**, while **frame type and flags tell you what the interaction is doing**. `SETUP` opens the session at connection scope; one of the four request frames opens a business stream; `PAYLOAD` carries data; `REQUEST_N` throttles demand; `COMPLETE`, `CANCEL`, and `ERROR` show how the stream ends. Frames like `KEEPALIVE`, `METADATA_PUSH`, and `LEASE` operate at the connection level.

Once connection and stream are properly separated, sequence diagrams become a practical tool for understanding request-response, fire-and-forget, streaming, and channels. You can apply the same reading method to align design diagrams, RSocket logs, and actual Java client/server behavior in a realtime system.
