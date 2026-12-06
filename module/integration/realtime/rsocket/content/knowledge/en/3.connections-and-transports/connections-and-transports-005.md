# Bidirectional Communication Over a Single Connection

In a realtime application, a client often needs to send commands to a server while simultaneously receiving updates from the server. For instance, a device monitoring application sends commands to change operating modes while continuously receiving temperature, battery status, and alerts. If every message had to open a new connection or wait for the opposite direction to finish, the application would incur higher latency and resource overhead.

RSocket supports asynchronous bidirectional communication over a single connection. A request-channel interaction allows the client to send a stream of messages and the server to return a stream of messages within the same interaction. At the same time, RSocket can multiplex multiple independent interactions onto a single physical connection. These two capabilities are often used together, yet they solve different problems: request-channel creates a bidirectional exchange stream; multiplexing lets multiple streams share one connection.

This lesson explains how bidirectionality is formed at the transport and RSocket layers, how request-channel works, how multiple streams coexist, and how to implement a command/status flow using Java, Spring Boot, and Reactor.

## 1. What Does Bidirectional Mean at the Connection Layer?

A bidirectional connection allows both ends to send data without waiting for the other end to finish sending. In networking terms, TCP is a full-duplex transport protocol: once a connection is established, both sides can read and write concurrently over the same connection. One side does not need to close its sending direction for the other side to start transmitting data.

However, TCP's full-duplex capability only means the transport can carry data in both directions. It does not define the business meaning of the bytes. The application still needs a protocol to know which message is a command, which is a result, which ends a stream, and which error belongs to an operation.

WebSocket also provides a bidirectional message channel after the handshake completes. The client can send frames to the server and the server can send frames back to the client on the same connection. Yet WebSocket does not inherently define request-response, request-stream, or request-channel models. An application would have to invent conventions for correlating requests with responses, managing subscriptions, handling errors, and regulating message rates.

RSocket adds an interaction protocol on top of the transport. It defines frames, stream IDs, interaction types, completion/cancellation signals, and stream demand mechanisms. Consequently, client and server libraries can coordinate the lifecycle of each interaction rather than having the application design an entire convention over a raw byte or message channel.

### 1.1. Distinguishing Three Concepts

| Concept | Meaning | Example |
|---|---|---|
| Full-duplex connection | Both ends can send and receive concurrently on the same transport connection. | Client writes TCP bytes while server also writes TCP bytes. |
| Bidirectional interaction | An application-layer operation with data flowing from client to server and server to client. | Client sends control commands and receives result events. |
| Multiplexing | Multiple independent logical interactions/streams sharing a single physical connection. | One RSocket connection carries a temperature stream, an alert stream, and other request-response calls. |

A full-duplex connection does not automatically create a structured bidirectional interaction API. Conversely, an application could simulate two-way communication using two separate requests, though that approach does not necessarily share a single interaction or a single connection. When designing with RSocket, clarify whether you need two directions within the same stream or multiple independent streams sharing a connection.

## 2. Request-Channel: Two Streams in One Interaction

RSocket defines four primary interaction models: request-response, fire-and-forget, request-stream, and request-channel. Request-channel is intended for cases where the initiator sends a stream of payloads and the receiver returns a stream of payloads within the same interaction.

For example, a client controlling a device can continuously send speed-adjustment commands. Meanwhile, the server sends back measured status, command acknowledgments, or alerts. The client does not need to wait for the server to return a response before sending the next command; both data directions can operate concurrently.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: Open request-channel and send first command
    S-->>C: Start status stream
    loop During interaction
        C->>S: Next control command
        S-->>C: New status or event
    end
    C->>S: Complete or cancel command stream
    S-->>C: Complete or terminate response stream
```

A request-channel has a single stream ID for the interaction. Both data directions belong to that same stream and have related lifecycles. One side can signal completion of its emitting direction while the other side continues sending data. `CANCEL` cancels the interaction/stream; errors in the interaction are represented by protocol error frames.

### 2.1. Difference from Request-Response

Request-response is appropriate when one request produces at most one response. The client sends a request to fetch device status, the server returns a snapshot, and the operation finishes. If continuous updates are required, the client must call repeatedly or switch to a streaming model.

Request-channel fits when the client has an input stream and the server has an output stream bound to the same operation. For instance, the client sends a sequence of control commands and receives a sequence of status updates within the same session. This is a more natural model for long-lived interactive sessions.

### 2.2. Difference from Two Separate Request-Streams

It is possible to create one request-stream from client to server to send data and another request-stream from server to client. While this can satisfy two-way transmission at the application level, the two streams have separate stream IDs, lifecycles, errors, and cancellation actions. When both streams must be tightly bound to the same business session, request-channel usually expresses the intent more clearly.

Request-channel is also not the only way to achieve two-way communication on a connection. RSocket allows multiple streams to coexist, so a client can run request-response and request-stream in parallel. Choose based on the business relationship between flows, not merely the number of data directions.

## 3. Multiplexing: Multiple Streams Sharing One Connection

RSocket assigns a stream ID to each interaction. Frames belonging to the same interaction carry that stream ID so both ends know which stream a payload or control signal belongs to. Over one RSocket connection, multiple streams can be opened and progress independently.

For example, a device application can use a single connection to:

- Call request-response to fetch initial configuration.
- Open a request-stream to monitor temperature.
- Open another request-stream to receive alerts.
- Use a request-channel to send commands and receive control statuses.

```mermaid
flowchart TB
    C[Java Client]
    T[(Single RSocket Connection)]
    S[RSocket Server]
    C <--> T
    T <--> S
    subgraph Streams[Logical streams on the same connection]
        A[Stream 1: request-response]
        B[Stream 3: temperature monitoring]
        D[Stream 5: alert subscription]
        E[Stream 7: request-channel commands and status]
    end
    T --- A
    T --- B
    T --- D
    T --- E
```

The diagram illustrates logical streams only. Actual stream IDs are managed by the protocol; odd numbers in the figure are not values the application should assign manually. Multiplexing avoids having to establish a separate transport connection per operation while allowing interactions with different lifecycles to run concurrently.

### 3.1. Multiplexing Does Not Mean Merging All Data Into One Stream

Each stream still retains its own semantics and lifecycle. The client can cancel the temperature monitoring stream while keeping the alert stream and control request-channel active. One response completing does not mean all streams on the connection are complete.

This also means errors should be categorized by scope. An error on one stream can terminate only that interaction; a transport or connection error can affect every stream using that connection. The application must decide which streams can be reopened, which data must be resynchronized, and which operations are safe to retry.

### 3.2. Benefits and Limitations

Multiplexing reduces the number of connections needed and can lower handshake, socket, TLS, and connection-pool management overhead. It is particularly useful when a client needs multiple small data streams and short requests concurrently.

However, sharing one connection across multiple streams creates a shared failure domain at the transport layer. If the connection closes, every stream on it loses its path. With RSocket-over-TCP, bytes are delivered in TCP order; packet loss can delay delivery of subsequent data on the same connection while TCP recovers. Application-layer multiplexing does not eliminate TCP head-of-line blocking.

Therefore, choose a connection count appropriate to the workload and failure domain. A client can use a connection pool or multiple connections when needing to isolate load, increase parallelism, or limit blast radius when a connection fails. Never assume a single connection is always optimal.

## 4. How RSocket Maintains Bidirectionality Over One Connection

Once the transport is established, both sides initialize the RSocket session with a setup frame. Setup carries initial parameters such as data and metadata MIME types, setup payload, and keepalive parameters. Once the session is ready, client and server can open streams according to supported interaction models.

RSocket frames have a header containing the stream ID and frame type. Key frames in the exchange include:

| Frame/Signal | Role |
|---|---|
| `SETUP` | Initializes the RSocket session on the connection. |
| `REQUEST_CHANNEL` | Opens a request-channel interaction and sends the initial payload. |
| `PAYLOAD` | Carries data and/or metadata of a message on a stream. |
| `REQUEST_N` | Signals demand to receive an additional number of payloads on a stream. |
| `CANCEL` | Cancels an active stream. |
| `COMPLETE` flag on `PAYLOAD` | Indicates one side has finished emitting data on the stream; the other side may continue emitting responses. |
| `ERROR` | Signals an error and terminates the stream per protocol rules. |
| `KEEPALIVE` | Maintains connection liveness and helps detect dead connections. |

In request-channel, both sides can emit payloads in both directions. Each side can finish emitting its own portion of data; one side completing does not imply the entire interaction or connection is closed, as the other side can continue sending data. When the initiator no longer needs results, it can send `CANCEL` to cancel the stream. Other streams can continue if the connection remains active.

Metadata push is a connection-level message type used to push metadata without being tied to a regular business stream. It does not replace request-channel and is not a response payload within a stream.

## 5. Flow Regulation in Both Directions

Bidirectional communication can produce two data streams moving at different speeds. A client may emit commands faster than the server can process them; the server may emit statuses faster than the client can display or store them. If a producer emits without bounds, queues and memory can grow continuously.

RSocket supports demand-based flow control for stream-based interactions. The receiver indicates how many payloads it is ready to accept; `REQUEST_N` represents a request for an additional number of elements. Once the requested count has been emitted, the sender must wait for further demand before sending more payloads on that stream. With request-channel, the two directions can have independent demand paces regulated by their respective receivers.

In Spring and Reactor, `Flux` represents an asynchronous sequence capable of emitting multiple elements. When downstream components request data per Reactive Streams, demand signals propagate through the pipeline; the RSocket adapter maps that mechanism to protocol flow control. This regulates data between both ends, though it does not automatically solve every form of overload.

For example, if the client consumes statuses slowly, the server must respect demand instead of pushing an unbounded number of payloads. If the server receives commands slowly, the client must also limit command emission rate. At the business layer, bounded buffers, limits on pending commands, sampling, batching, or rejecting commands when a device is overloaded may still be necessary.

Do not use `onBackpressureBuffer()` with an unbounded queue for a long-running realtime stream. If buffering is needed, set a bound and define an overflow policy: drop oldest, drop newest, conflate updates, or signal an error. Choose the policy according to data semantics; for instance, the latest temperature reading can replace an older one, whereas money-transfer commands cannot be arbitrarily dropped.

## 6. Implementing Request-Channel with Spring Boot

Spring Boot supports RSocket through Spring Messaging. A `@MessageMapping` method taking `Flux<T>` and returning `Flux<R>` can map a request-channel interaction. The example below simulates a client sending device control commands while the server emits status events.

### 6.1. Declaring Payloads

```java
public record DeviceCommand(
    String commandId,
    String action,
    Integer targetLevel
) {}

public record DeviceEvent(
    String commandId,
    String state,
    Integer actualLevel,
    String message
) {}
```

`commandId` helps correlate events with sent commands at the business layer. RSocket manages stream IDs to route frames, but stream IDs do not replace business correlation IDs when auditing or reconciling after a reconnect.

### 6.2. Server Receiving a Command Stream and Returning an Event Stream

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
public class DeviceController {

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("device.control")
    public Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
        return commands.concatMap(deviceService::execute);
    }
}
```

The method receives a `Flux<DeviceCommand>` from the client and returns a `Flux<DeviceEvent>` to the client. `concatMap` processes commands sequentially and preserves result emission order matching command arrival order. If business rules allow parallel processing, `flatMap` with a concurrency limit can be considered; in that case, returned event order may differ from input command order.

This is a minimal example of mapping request-channel. In a real application, `DeviceService` must authorize device control permissions, validate value ranges, rate-limit, record outcomes, and handle errors per command. An exception from a single command should not tear down the whole session if business logic expects subsequent commands to continue; in that case, convert business errors into a `DeviceEvent` with a failure status or use an appropriate error-handling strategy.

### 6.3. Client Sending Commands and Receiving Events in the Same Interaction

With `RSocketRequester`, a client can send a `Publisher` and receive multiple responses using `retrieveFlux`:

```java
Flux<DeviceCommand> commands = Flux.just(
    new DeviceCommand("cmd-100", "SET_LEVEL", 40),
    new DeviceCommand("cmd-101", "SET_LEVEL", 60),
    new DeviceCommand("cmd-102", "STOP", 0)
);

Flux<DeviceEvent> events = requester
    .route("device.control")
    .data(commands)
    .retrieveFlux(DeviceEvent.class);

events.subscribe(
    event -> System.out.println("Device event: " + event),
    error -> System.err.println("Channel failed: " + error.getMessage()),
    () -> System.out.println("Channel completed")
);
```

In this example, the client sends multiple commands and receives returned events over the same request-channel. `Flux.just` completes after three commands, making this a finite session. A continuous control UI can use a `Flux` that emits commands over time, such as from a user event source or a carefully managed `Sinks.Many`.

### 6.4. Example of a Command Source Emitting Over Time

```java
Sinks.Many<DeviceCommand> commandSink = Sinks.many()
    .multicast()
    .onBackpressureBuffer(256);

Flux<DeviceEvent> events = requester
    .route("device.control")
    .data(commandSink.asFlux())
    .retrieveFlux(DeviceEvent.class);

Disposable channel = events.subscribe(
    this::handleDeviceEvent,
    this::handleChannelError
);

// When the user interacts:
commandSink.tryEmitNext(
    new DeviceCommand("cmd-103", "SET_LEVEL", 75)
);

// When ending the control session:
commandSink.tryEmitComplete();
```

This code illustrates a dynamic command source. In a real application, handle the `tryEmitNext` result, buffer bounds, ownership, and the lifecycle of the sink. When the user leaves the screen or the control session expires, complete/cancel the emitter and dispose of the subscription according to the lifecycle. If the client cancels the subscription, the server must release resources attached to the stream.

## 7. Bidirectional Communication Over TCP and WebSocket

RSocket defines the protocol layer, while the transport handles moving frames between the two sides. Two common transports are TCP and WebSocket.

### 7.1. RSocket over TCP

With RSocket over TCP, the client opens a TCP connection to the server. After RSocket setup completes, RSocket frames are transmitted over that connection. TCP provides a full-duplex byte stream, while RSocket segments bytes into frames and logical streams.

TCP is typically well-suited for service-to-service communication or environments where network and ports are controlled. Configure TLS if data travels over untrusted networks, and manage connection lifecycle, timeouts, keepalive, and resource limits.

### 7.2. RSocket over WebSocket

With RSocket over WebSocket, the application establishes a WebSocket connection first, then exchanges RSocket frames over WebSocket messages. WebSocket enables browsers to use RSocket without needing a direct TCP socket API. URLs typically use `ws://` in development or `wss://` with TLS.

The WebSocket transport lets RSocket traverse existing web infrastructure, but reverse proxies, load balancers, and gateways must allow WebSocket upgrades and keep connections open long enough. Browser clients still require a WebSocket-compatible RSocket library; the native WebSocket API does not interpret RSocket frames on its own.

### 7.3. Both Transports Require Lifecycle Management

Do not confuse RSocket's keepalive with a custom business-layer heartbeat. Keepalive helps detect dead connections; WebSocket ping/pong and TCP keepalive mechanisms belong to different layers. A system may need to coordinate timeouts across the client, RSocket, proxies, and load balancers to avoid differing views on connection state.

When a connection drops, every stream multiplexed on that connection loses its transport path. The client must establish a new connection and decide which streams to re-initiate. Resume is an optional RSocket capability when supported by the implementation and configuration; it does not replace state persistence, replay, idempotency, and business reconciliation design.

## 8. Error Handling and Stream Termination

Long-lived bidirectional communication requires defining clearly when one direction ends and what happens to the other direction. Common scenarios include:

| Scenario | Behavior to Design |
|---|---|
| Client finishes sending commands | Server may continue emitting remaining events and then complete the response stream. |
| Client is no longer interested in results | Client cancels the interaction; server releases subscriptions, tasks, and associated resources. |
| One command is invalid | Return a business error tied to the command or terminate the stream according to the chosen contract. |
| Server cannot continue processing | Emit an error for the stream and record state so the client can decide recovery. |
| Transport disconnects | Client marks affected streams, reconnects, and resynchronizes per policy. |
| User leaves the session | Complete or cancel the emitter, dispose of subscriptions, and release resources. |

Distinguish business errors from protocol/transport errors. A command with invalid parameters might only need to return a rejection event, whereas an authentication error or connection error may require terminating the entire interaction. Error mapping must be consistent between client and server to prevent infinite retries or re-executing an already processed command.

For operations whose effects cannot be safely repeated arbitrarily, use a command ID or idempotency key and persist processing state. After reconnecting, the client can query the status of the old command before re-sending. The fact that a stream is reopened does not prove whether the last command before disconnection was processed or not.

## 9. Security and Operations for Bidirectional Connections

Long-lived connections change how resources and access control are managed. Several principles should be applied:

1. **Protect the transport:** Use TLS for TCP or WSS for WebSocket when transmitting over untrusted networks.
2. **Authenticate on session setup:** Verify client identity and validate credentials in setup/metadata using the mechanism the application supports.
3. **Authorize per operation:** Enforce permissions on each route and each device. A client allowed to connect is not automatically allowed to control every device.
4. **Limit resources:** Set limits on connection count, streams per connection, payload size, pending commands, emission rate, and idle time.
5. **Observe per stream:** Record routes, stream lifecycles, processing durations, payload counts, errors, and reconnect counts. Avoid logging tokens or sensitive data.
6. **Manage backpressure:** Choose bounded buffers and overflow policies suited to each data type.

In multi-instance server environments, decide which instance connections route to and where session state is managed. Long-lived connections can reduce load-balancing flexibility once established. If state sharing or event forwarding across instances is needed, use an appropriate messaging/broker mechanism rather than assuming every instance sees the same in-memory stream.

## 10. Testing Bidirectional Communication

A good test suite must verify both data directions and stream lifecycles. For request-channel, at a minimum test:

- Client sends multiple commands and server receives them in order per the contract.
- Server emits multiple events and client receives them while the stream is active.
- Client can continue sending commands while receiving events.
- Demand is respected when the receiver consumes slowly.
- Cancelling a stream releases resources and stops associated work.
- Single-command errors are handled per contract; connection errors are distinguished from business errors.
- Reconnecting does not cause side-effecting commands to execute twice unintentionally.
- Multiple independent streams on the same connection do not mix up payloads or termination signals.

A unit test example for the controller can use Reactor Test to verify the output stream:

```java
StepVerifier.create(
        controller.control(Flux.just(
            new DeviceCommand("cmd-1", "SET_LEVEL", 30),
            new DeviceCommand("cmd-2", "STOP", 0)
        ))
    )
    .expectNextMatches(event -> event.commandId().equals("cmd-1"))
    .expectNextMatches(event -> event.commandId().equals("cmd-2"))
    .verifyComplete();
```

This tests stream-handling logic in the controller. To verify the protocol and transport, add integration tests with a real RSocket server/client, then test both TCP and WebSocket if the application deploys both. When benchmarking performance, use representative bidirectional load: command rate, event rate, payload size, concurrent stream count, network latency, and slow-consumer behavior.

## 11. When to Use Request-Channel?

Request-channel is suitable when a business session needs both client → server and server → client data streams, the two streams are related, and they should share a lifecycle. Examples include device control, collaborative sessions, task execution with progress updates, or exchanging sensor data alongside feedback commands.

If the client only sends one command and receives one result, request-response is simpler. If the server only emits data to the client, request-stream is usually sufficient. If the client only sends a message and needs no business response, fire-and-forget may fit. If multiple independent interactions are needed simultaneously, use multiple streams multiplexed over the connection and only combine them into a request-channel when both directions truly belong to the same session.

When designing, start from the business lifecycle: who opens the session, who can end it, what data flows in each direction, how a slow side is handled, and what happens when the connection drops. Only then map those needs to request-channel, request-stream, or separate interactions. This approach keeps the protocol aligned with business semantics and makes testing, recovery, and operations clearer.
