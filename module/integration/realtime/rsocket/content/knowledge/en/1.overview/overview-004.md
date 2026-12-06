# Relationship Between Connection, Stream, Message, and Payload

RSocket allows multiple asynchronous interactions to run concurrently over a single TCP or WebSocket connection. To design and debug real-time applications, it is necessary to distinguish four concepts: **connection** is the transport-layer communication channel, **stream** is an independent logical interaction, **frame** is the unit of the RSocket protocol, and **payload** is the application data carried in frames. A single stream can exchange multiple payloads; multiple streams can share a single connection.

This lesson places those concepts into a unified model, explains their lifecycles, and illustrates how Spring Boot represents interactions with `Mono` and `Flux`.

## Learning Objectives

After this lesson, learners can:

- Distinguish connection, stream, frame, message, and payload in RSocket.
- Explain how multiple streams are multiplexed over the same TCP or WebSocket connection.
- Recognize the four interaction types: `request-response`, `fire-and-forget`, `request-stream`, and `request-channel`.
- Describe how payloads carry data and metadata, as well as how backpressure regulates payload transmission.
- Read and build RSocket client/server examples in Java with Spring Boot.
- Analyze what happens to active streams when a connection is closed or lost.

## 1. Concept Map

Imagine a device-monitoring application. The client opens a connection to the server, then simultaneously requests a device's status, subscribes to a stream of temperature readings, and sends a stream of control commands. These are three distinct logical interactions, yet they can all travel over a single connection.

| Concept | Meaning in RSocket | Scope and Lifecycle |
|---|---|---|
| **Connection** | Communication channel between two peers over TCP, WebSocket, or a supported transport | Established before interactions; can be long-lived and carry multiple streams |
| **Stream** | A logical interaction distinguished by a `stream ID` | Starts when a peer initiates a request; ends when completed, errored, or canceled |
| **Frame** | Binary unit of the RSocket protocol, with a frame type and corresponding control information | Transmitted over the connection; can open, carry data for, or control a stream or connection |
| **Payload** | Application content consisting of data and optional metadata | Carried in the initial request frame or subsequent payload frames |
| **Message** | General term for an exchanged unit of application information | In RSocket context, clarify whether it refers to a single payload or a sequence of payloads on a stream |

The relationship can be summarized as follows:

```mermaid
flowchart TB
    APP[Java / Spring Application] --> S1[Stream 1: receive readings]
    APP --> S3[Stream 3: read status]
    APP --> S5[Stream 5: send and receive commands]
    S1 --> FRAMES[RSocket frames]
    S3 --> FRAMES
    S5 --> FRAMES
    FRAMES --> CONN[Single RSocket connection]
    CONN --> TRANS[Transport: TCP or WebSocket]
```

The diagram shows logical relationships—not that each stream has its own socket. Frames belonging to different streams are multiplexed over the same connection. Each frame carries a `stream ID` so peers recognize which interaction the frame belongs to; connection-level control frames may not belong to a specific application stream.

## 2. Connection: The Transport Foundation for Interactions

A connection is a bidirectional channel between two peers. In common Java applications, this channel is usually created over TCP or WebSocket. RSocket defines the frame-exchange protocol running over that transport, enabling the application layer to use the same interaction model regardless of differences in the underlying transport.

When an RSocket connection is established, the two peers exchange initialization details using a `SETUP` frame. This information can include the MIME types used for data and metadata, keepalive parameters, and a setup payload. After the setup phase, the connection can carry multiple concurrent interactions.

Connections also have connection-level operations, such as:

- `KEEPALIVE` helps peers check whether the connection is still active.
- `SETUP` initializes the RSocket session over the transport.
- `RESUME` can participate in session recovery when both sides and the deployment configuration support resume.

Do not equate a connection with a single request. A short `request-response` can finish while the connection continues serving other streams. Similarly, a real-time data stream can outlive many other requests while still sharing the same connection.

### Multiplexing Over a Single Connection

Suppose a client has three needs:

1. Read device status once.
2. Receive temperature readings continuously.
3. Send control commands and receive corresponding confirmations.

RSocket can create three streams with three separate `stream ID`s. Frames from all three streams travel together over one connection. The server relies on the stream ID to reassemble frames into the right interaction, so data from the temperature stream is never mixed up with the status response.

The benefit of multiplexing is reducing the need to create separate connections for each interaction while supporting bidirectional communication and multiple independent flows. However, multiple streams sharing a connection also means a connection failure can simultaneously affect all streams running on that connection.

## 3. Stream: An Independent Logical Interaction

A stream represents the lifecycle of one RSocket interaction. A peer initiates a stream by sending the appropriate request frame. This request frame carries a `stream ID`, interaction type, and an initial payload if required by the interaction type. Thereafter, both peers exchange frames belonging to that stream until the interaction completes, errors, or is canceled.

In a client-calling-server example, the client is usually the stream initiator. RSocket also allows the other peer to initiate interactions on the same connection; therefore, a stream should not be viewed as fixed in one direction from client to server.

### Four Interaction Models That Form Streams

| Interaction Model | Initial Data | Result from Receiving Peer | Usage Example |
|---|---|---|---|
| `request-response` | One payload | At most one response payload | Status lookup, fetching a device profile |
| `fire-and-forget` | One payload | No response payload in that interaction | Sending an event or command needing no direct confirmation |
| `request-stream` | One payload | A sequence of zero or more payloads | Monitoring temperatures, market prices, or progress status |
| `request-channel` | A sequence of payloads; first payload opens the interaction | A sequence of response payloads | Continuously sending sensor data and receiving continuous processing results |

These models determine the shape of data exchange, not how long the connection must live. One connection can hold multiple streams of different types.

### `request-response`

The client sends one payload and waits for at most one response payload. This is suitable when the application needs one result for one request, such as querying device status. In Spring, the client side typically receives the result as `Mono<T>`.

### `fire-and-forget`

The client sends a payload and does not wait for a response payload on that stream. This model fits events or commands where the business flow needs no direct confirmation. Because there is no application response, sending a `fire-and-forget` should not be treated as proof that the server-side business logic succeeded. If confirmation is needed, design a separate response interaction or choose a more suitable request type.

### `request-stream`

The client sends a payload describing the request, and the server emits a sequence of payloads. For example, the client sends a device ID and monitoring interval; the server returns new readings as they appear. In Spring, the result is typically represented by `Flux<T>`.

### `request-channel`

Both sides can send sequences of payloads within the same interaction. The client opens the channel with an initial payload and continues sending subsequent payloads; the server can also emit a sequence of results back to the client. For example, the client continuously sends commands or sensor samples while the server returns corresponding acknowledgments or analysis results.

`request-channel` is useful when both sides need to exchange data in streams. If only one side emits a sequence of data and the other does not need to send an input stream, `request-stream` usually expresses the intent more clearly.

## 4. Frame: The Protocol Unit Carrying Data and Control

RSocket transmits data as binary frames. Each frame has its own type and structure. For stream-scoped frames, the `stream ID` helps peers identify the associated interaction. Some common frame types:

| Frame | Role |
|---|---|
| `REQUEST_RESPONSE` | Opens a request-response interaction and carries the request payload |
| `REQUEST_FNF` | Opens a fire-and-forget interaction |
| `REQUEST_STREAM` | Opens a request-stream interaction and carries the stream receiver's initial demand |
| `REQUEST_CHANNEL` | Opens a request-channel interaction |
| `PAYLOAD` | Carries a subsequent payload on a stream; may include flags indicating next element or completion |
| `REQUEST_N` | Signals demand to receive a specified number of additional payloads on a stream |
| `CANCEL` | Requests stopping the interaction on a stream |
| `ERROR` | Signals an error related to a stream or connection depending on the error type |
| `COMPLETE` | Signals completion of the sending direction on a stream |

The first request frame can simultaneously contain the initial payload. For stream or channel interactions, subsequent payloads are typically transported in `PAYLOAD` frames. Not every frame carries business data: `REQUEST_N`, `CANCEL`, and keepalive frames carry protocol control information.

Therefore, **frame is not synonymous with payload**. A frame is the protocol envelope; payload is the application content carried by certain frame types. When reading logs or traces, inspect the frame type, stream ID, and decoded payload content (if any) to understand the interaction accurately.

## 5. Payload: Application Content of an Exchange

A payload in RSocket has two parts:

- **Data**: the primary application data, such as JSON, Protobuf, or binary data.
- **Metadata**: accompanying descriptive or routing information, if the interaction uses it.

Metadata can contain route info, content format, or context agreed between two peers. For example, a Spring application can route a request to destination `devices.sensor.readings`; this route is routing information, while data can be a `ReadingQuery` object containing the query time range.

Distinguish connection-setup metadata from payload-attached metadata:

- Setup metadata is exchanged during session initialization and typically describes context applicable to the connection.
- Metadata in a payload is attached to a specific data exchange, allowing individual requests or payloads to carry their own information.

In practice, routing metadata is commonly used to select a handler on the server. Metadata can also serve content negotiation or authentication mechanisms depending on system design. Both peers must agree on MIME types and metadata interpretation; one side sending a metadata string does not mean the other side automatically understands it.

One stream can carry many payloads. For example, a temperature stream might emit hundreds of payloads, each containing one reading. Each payload is a unit of application data; the entire sequence of payloads belongs to the same logical interaction.

## 6. Backpressure: Regulating the Number of Payloads on a Stream

With `request-stream` and `request-channel`, emission speed may differ from consumption speed. If the server emits faster than the client can process, buffers can grow, latency can increase, and memory can be exhausted. RSocket supports flow control so the receiver can indicate how many payloads it wants to receive.

The `REQUEST_N` frame expresses demand to receive an additional number of payloads. When opening `request-stream` or `request-channel`, the initial request also carries initial demand. The data sender must respect the demand granted by the receiver; as the receiver processes more data, it can request more.

In Spring WebFlux, `Flux` and Reactive Streams represent data sequences with backpressure support. When a client requests only one element at a time, the RSocket layer can translate that demand into the protocol's flow control mechanism. Therefore, do not arbitrarily convert an infinite data source into an in-memory list before returning it.

Example of a data source that can emit on demand:

```java
@MessageMapping("devices.{deviceId}.readings")
public Flux<Reading> readings(
        @DestinationVariable String deviceId,
        @Payload ReadingQuery query) {
    return telemetryService.readings(deviceId, query);
}
```

Here, `Flux<Reading>` represents the result sequence. When the client cancels the subscription, cancellation can propagate down the stream to stop unneeded work. Backpressure helps regulate the amount of data sent; it does not replace designing resource limits, timeouts, and error handling for the data source.

## 7. Lifecycle: From Connection to Final Payload

A typical `request-stream` flow can proceed as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C,S: TCP or WebSocket connection is already open
    C->>S: SETUP (initialize RSocket session)
    C->>S: REQUEST_STREAM (stream ID 1, request payload)
    Note over C,S: Initial request carries demand to receive data
    S-->>C: PAYLOAD (stream ID 1, first reading)
    S-->>C: PAYLOAD (stream ID 1, next reading)
    C->>S: REQUEST_N (grant additional demand)
    S-->>C: PAYLOAD (stream ID 1, next reading)
    S-->>C: COMPLETE (stream ID 1, finished)
    Note over C,S: Connection can still serve other streams
```

The lifecycle can be broken into steps:

1. **Open transport and establish session**: TCP or WebSocket is opened, then both peers exchange `SETUP` to begin the RSocket session.
2. **Initiate interaction**: one peer sends the appropriate request frame and assigns a stream ID to the interaction. The request frame may carry the first payload.
3. **Exchange payloads**: subsequent payloads are sent in frames belonging to the same stream. For long streams, receive demand is regulated by flow control.
4. **End stream**: the interaction finishes normally, produces an error, or is canceled. Ending one stream does not force the connection to close.
5. **Close connection**: when the connection closes, active streams depending on that connection are affected. The connection may be closed when the application no longer needs it or due to a transport error.

### What Happens to Streams When the Connection Is Lost?

A stream is an interaction running on a specific connection. If the connection is lost, active streams on that connection can no longer continue exchanging frames over the old channel. The application must handle errors, decide whether to reconnect, and determine which interactions can be safely re-initiated.

RSocket has a resume mechanism in implementations that support it and are configured accordingly. Resume does not mean every application automatically recovers every request. Simply opening a new connection does not move old streams onto the new connection. For operations that may be resent, applications should consider idempotency, request identifiers, and retry policies to avoid executing business logic twice.

## 8. Illustration in Java with Spring Boot

Spring supports mapping RSocket routes to handlers using `@MessageMapping`. On the client side, `RSocketRequester` provides an API to create interaction types and convert results into `Mono` or `Flux`.

### Server: Declaring Handlers

```java
@Controller
public class DeviceRSocketController {

    private final TelemetryService telemetryService;
    private final DeviceService deviceService;

    public DeviceRSocketController(
            TelemetryService telemetryService,
            DeviceService deviceService) {
        this.telemetryService = telemetryService;
        this.deviceService = deviceService;
    }

    // request-stream: one query, many Readings
    @MessageMapping("devices.{deviceId}.readings")
    public Flux<Reading> readings(
            @DestinationVariable String deviceId,
            @Payload ReadingQuery query) {
        return telemetryService.readings(deviceId, query);
    }

    // request-response: one command, one confirmation result
    @MessageMapping("devices.command")
    public Mono<CommandAck> command(@Payload DeviceCommand command) {
        return deviceService.execute(command);
    }

    // request-channel: receive a sequence of commands, emit a sequence of acknowledgements
    @MessageMapping("devices.commands")
    public Flux<CommandAck> commands(Flux<DeviceCommand> commands) {
        return commands.concatMap(deviceService::execute);
    }
}
```

The types `Reading`, `ReadingQuery`, `DeviceCommand`, `CommandAck`, and the services are illustrative business types of the application. Codec and server connection configurations are omitted to focus on the relationship between streams and payloads.

### Client: Choosing the API Based on Interaction Shape

Assume the application already has an `RSocketRequester` configured to connect to the server:

```java
// request-response: receive at most one DeviceStatus
Mono<DeviceStatus> status = requester
        .route("devices.status")
        .data(new StatusQuery("sensor-17"))
        .retrieveMono(DeviceStatus.class);

// fire-and-forget: send an event, receive no response payload on this stream
Mono<Void> sent = requester
        .route("devices.event")
        .data(new DeviceEvent("sensor-17", "BATTERY_LOW"))
        .send();

// request-stream: one query, receive many Readings
Flux<Reading> readings = requester
        .route("devices.{deviceId}.readings", "sensor-17")
        .data(new ReadingQuery(/* time range */))
        .retrieveFlux(Reading.class);

// request-channel: send many commands and receive many acknowledgements
Flux<CommandAck> acknowledgements = requester
        .route("devices.commands")
        .data(commandFlux, DeviceCommand.class)
        .retrieveFlux(CommandAck.class);
```

`Mono<T>` fits single or empty results; `Flux<T>` fits payload sequences. The return type at the Spring layer expresses the interaction shape, while RSocket handles packing requests, managing stream IDs, transmitting frames, and regulating data.

### Reading the Example by Layer

- `requester.route(...)` selects the route for the interaction; the route is typically transferred via metadata.
- `.data(...)` provides the data of the initial payload. For channels, the argument is a publisher so the client can send multiple items.
- `.retrieveMono(...)` or `.retrieveFlux(...)` declares how the client consumes results from the stream.
- `@MessageMapping(...)` selects the server-side handler by route.
- The `Mono` or `Flux` returned by the handler determines whether the server emits a single result or a sequence of results.

A Java object is serialized into the data of a payload according to the configured codec. It is neither a connection nor a stream. Multiple objects emitted through a single `Flux` still belong to the same stream if they are the result of the same `request-stream`.

## 9. How to Reason When Designing and Debugging

When analyzing an RSocket flow, ask the following questions in order:

1. **Which connection is carrying the interaction?** Check transport, connection state, setup, and keepalive.
2. **Which stream are we talking about?** Use the stream ID to distinguish concurrently running interactions.
3. **What request type is this?** Identify `request-response`, `fire-and-forget`, `request-stream`, or `request-channel` to know the expected payload count and direction.
4. **Which frames are being exchanged?** Distinguish the request-initiating frame, subsequent payloads, and control frames like `REQUEST_N`, `CANCEL`, `ERROR`.
5. **What does the payload contain?** Check data, metadata, MIME types, and decoding on both sides.
6. **How is receive demand behaving?** For long streams, check backpressure, consumption rate, and subscription cancellation.

Several common symptoms can be explained using this model:

| Symptom | Layer to Check First |
|---|---|
| Unable to establish an RSocket session | Transport, address/port, TLS if enabled, `SETUP`, and MIME types |
| Connection works but requests do not hit the right handler | Route in metadata, `@MessageMapping`, and routing configuration |
| Receiving one result when expecting continuous data | Interaction type and `Mono`/`Flux` return type |
| Stream stops before enough data arrives | `COMPLETE`, `ERROR`, `CANCEL`, `REQUEST_N` demand, and data-source errors |
| Multiple requests affected at the same time | Shared connection, transport error, or session lifecycle |
| Server consumes excessive memory while emitting data | Backpressure, buffers, and how the `Flux` source is constructed |

## 10. Design Principles to Remember

- Use one stable connection to serve multiple streams when the deployment model permits; avoid creating a new connection for every short request without a specific operational reason.
- Choose the interaction model based on data count and direction. Use `request-response` for a single result, `request-stream` for a sequence of results, and `request-channel` when both sides need to emit data sequences.
- Use `fire-and-forget` only when business logic accepts having no direct response on that stream.
- Keep payloads structured and align codecs, MIME types, routes, and metadata conventions between client and server.
- Design `Flux` sources with backpressure, resource limits, and cancellation support when no subscribers remain.
- Handle errors at both scopes: single-stream errors and connection-breaking errors. Set timeouts and retry policies according to business characteristics.
- When recovering from disconnects, distinguish reconnect from resume; clearly identify which requests can be safely re-sent.

## Conclusion

The connection provides the transport channel for the RSocket session. Over that connection, peers open multiple independent streams; each stream is identified by a stream ID and follows an interaction model. Frames represent the protocol and control stream lifecycles, while payloads carry the application's data and metadata. Understanding the exact sequence connection → stream → frame → payload makes choosing Java APIs, regulating data flow, and analyzing real-time issues much clearer.
