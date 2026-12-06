# The request-channel model and two independent data streams

RSocket `request-channel` enables two peers to exchange multiple payloads in both directions within the same interaction. The requester sends a stream of data to the responder; at the same time, the responder can send a stream of results back to the requester. The two data directions have their own demand, rate, and completion timing, yet belong to the same RSocket stream and share a single stream ID.

This model fits interactive sessions such as continuously sending control commands and receiving status updates, streaming sensor samples for live processing and receiving results, or sending content in chunks while the server returns progress. To use request-channel properly, you need to understand the opening frame, per-direction flow control, and how one side finishes sending while the other can still continue.

## Learning objectives

After this lesson, learners can:

- Explain request-channel and distinguish the two payload directions within one stream.
- Identify the `REQUEST_CHANNEL` frame, stream ID, flags, and Initial Request N.
- Describe how `PAYLOAD` frames continue the two data sequences.
- Distinguish receive demand and backpressure in each direction.
- Explain how one side completes sending while the other continues emitting data.
- Implement request-channel using RSocket Java and Spring Boot.
- Handle cancellation, errors, ordering, load, and test bidirectional interactions.

## 1. The problem where both sides need to send data

Imagine a client monitoring a robot. The client sends control commands in real time; the server receives the commands, computes, and continuously returns robot status. If you only use request-response, the client must send each command and wait for a single result. If you use request-stream, the client sends only one initial request and the server emits a sequence of results. Neither model fully captures both sides continuously emitting data within one interaction.

`request-channel` solves this scenario with two payload streams:

- **Outbound stream (requester → responder):** the requester sends multiple payloads, such as control commands or sensor samples.
- **Inbound stream (responder → requester):** the responder sends multiple payloads, such as statuses, acknowledgements, or processing results.

The two data streams are independent in emission direction, receive demand, and completion timing. They are not two separate RSocket streams: both are bound to a single request-channel stream ID. An RSocket connection can concurrently carry multiple request-channels and other stream types.

```mermaid
flowchart LR
    C[Client / Requester]
    S[Server / Responder]
    C -->|Payload A1, A2, A3 ...| S
    S -->|Payload B1, B2, B3 ...| C
    C ---|One stream ID| S
```

## 2. The REQUEST_CHANNEL frame opens the interaction

`REQUEST_CHANNEL` is the frame that initiates a request-channel. Its frame type is `0x07`; the requester assigns a positive stream ID to identify the interaction.

The opening frame contains the requester's first payload and an **Initial Request N** field. This field specifies how many payloads the requester initially wants to receive from the responder in the return direction. The requester can continue sending subsequent payloads using `PAYLOAD` frames on the same stream.

| Component | Role |
|---|---|
| Stream ID | Positive number assigned by the requester; shared by both directions of the channel |
| Frame Type | `REQUEST_CHANNEL` (`0x07`) |
| `M` (Metadata) | Indicates whether the opening payload has metadata |
| `F` (Follows) | Indicates whether the opening payload has a following fragment |
| Initial Request N | Initial demand of the requester for payloads sent back by the responder |
| Metadata and Request Data | Opening payload sent by the requester to the responder |

Simplified layout:

```text
+--------------------------------------------------+
| Stream ID > 0                                     |
+--------------------------------------------------+
| Frame Type = REQUEST_CHANNEL | M | F | Flags       |
+--------------------------------------------------+
| Initial Request N                                |
+--------------------------------------------------+
| Metadata Length (if M = 1)                       |
+--------------------------------------------------+
| Metadata bytes (if any)                          |
+--------------------------------------------------+
| Request Data                                     |
+--------------------------------------------------+
```

Initial Request N is the demand for receiving data from the responder, not the number of payloads the requester is allowed to send. The responder's demand for the payload sequence sent by the requester is regulated separately by flow control in the opposite direction.

## 3. Two payload directions sharing a stream ID

After the `REQUEST_CHANNEL` frame, both peers can send `PAYLOAD` frames belonging to the same stream ID:

```mermaid
sequenceDiagram
    participant C as Client / Requester
    participant S as Server / Responder
    C->>S: REQUEST_CHANNEL (ID 1, initial payload, initial N)
    S-->>C: PAYLOAD (ID 1, result 1)
    C->>S: PAYLOAD (ID 1, next input data)
    C->>S: PAYLOAD (ID 1, next input data)
    S-->>C: PAYLOAD (ID 1, result 2)
    S-->>C: PAYLOAD (ID 1, result 3)
    C->>S: PAYLOAD (ID 1, next data)
```

The key observation is that all frames use ID 1 in this example. The stream ID does not change per payload and does not change direction when the responder sends results. The peer receiving a frame determines the sending direction based on the endpoint that sent the frame and identifies the channel based on the stream ID.

One connection can simultaneously carry channel ID 1, request-response ID 3, and request-stream ID 5. Multiplexing allows those interactions to progress logically independently while sharing the transport connection.

## 4. Flow control in each direction

Because both sides can emit multiple payloads, each side needs to control the rate at which its peer sends data to it. RSocket uses demand to regulate the number of payloads emitted.

### Responder → requester direction

The requester receives results from the responder. The Initial Request N field in the `REQUEST_CHANNEL` frame grants initial demand for this direction. When more results are needed, the requester sends a `REQUEST_N` frame on the same stream to grant additional demand.

For example, an initial N of 5 means the responder is initially allowed to emit up to five payloads according to the granted demand. When the requester consumes enough and wants to receive more, it sends `REQUEST_N` with the additional demand amount.

### Requester → responder direction

The responder also needs to regulate the number of payloads the requester sends to it. After receiving the channel, the responder can send `REQUEST_N` on the same stream to grant demand for the input payload sequence. The requester should only emit according to the demand that has been granted.

Therefore, the two directions have two separate regulation flows:

| Data direction | Peer granting demand | Mechanism |
|---|---|---|
| Requester → Responder | Responder | `REQUEST_N` sent from responder to requester |
| Responder → Requester | Requester | Initial Request N in `REQUEST_CHANNEL`, then `REQUEST_N` sent from requester to responder |

```mermaid
flowchart TB
    C[Requester] -->|REQUEST_CHANNEL: Initial N| S[Responder]
    S -->|Result PAYLOAD| C
    C -->|Additional REQUEST_N| S
    S -->|REQUEST_N for input| C
    C -->|Input PAYLOAD| S
```

You should not think of Initial Request N as a shared limit for the entire channel. It only grants initial demand for data the responder sends back to the requester. The responder grants separate demand if it wants to limit the input data sent by the requester.

## 5. Independent completion of the two directions

A request-channel can finish sending in one direction before the other. This is very useful when the requester has finished sending all data but still wants to receive results that are still being processed.

RSocket uses the `COMPLETE` flag on a `PAYLOAD` frame to signal that a side will not send any more payloads. If the final frame still carries data, it can combine the `NEXT` and `COMPLETE` flags; if it only wants to signal completion without a new payload, the frame can carry `COMPLETE` without `NEXT`.

Example:

1. The client sends sensor samples and then marks its sending direction complete.
2. The server has received all input but still needs time to aggregate the results.
3. The server continues emitting result payloads back to the client.
4. When the server sends the final payload or completion signal, the response direction also ends and the channel closes normally.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_CHANNEL (initial payload, initial N)
    C->>S: PAYLOAD (input 2)
    C->>S: PAYLOAD (COMPLETE: client out of data)
    Note over C,S: Client → server direction completed
    S-->>C: PAYLOAD (result 1)
    S-->>C: PAYLOAD (final result + COMPLETE)
    Note over C,S: Server → client direction completed; channel ends
```

`COMPLETE` closes the sending direction of the peer that emits that frame. It does not automatically cancel the other sending direction. Conversely, `CANCEL` cancels the stream/channel and stops the entire interaction. A stream error also terminates the channel according to protocol semantics.

## 6. Distinguishing request-channel from request-stream

Both interaction models can return multiple payloads, but the shape of the input data differs:

| Criterion | `request-stream` | `request-channel` |
|---|---|---|
| Initialization data | A single payload | The first payload opens the channel |
| Further data sent by requester | No sequence of input payloads in the interaction | Can send multiple subsequent payloads |
| Data sent back by responder | A sequence of payloads | A sequence of payloads independent of the input direction |
| Data direction | One request, one result stream | Two bidirectional payload streams |
| Example | Send device ID, receive stream of measurements | Continuously send control commands and continuously receive status |

If the client only needs to send one query and receive multiple results, `request-stream` is simpler and expresses the intent better. If the client needs to keep sending data while the server is emitting results, `request-channel` is the right choice.

## 7. Implementing request-channel with RSocket Java

The core RSocket Java API provides `requestChannel(Publisher<Payload>)`, returning `Flux<Payload>`. The input Publisher emits payloads from requester to responder; the resulting Flux receives payloads sent back by the responder to the requester.

```java
import io.rsocket.RSocket;
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;
import org.reactivestreams.Publisher;
import reactor.core.publisher.Flux;

public Flux<Payload> controlRobot(
        RSocket requester,
        Flux<RobotCommand> commands) {

    Flux<Payload> outbound = commands.map(command ->
            DefaultPayload.create(command.toJson()));

    return requester.requestChannel(outbound);
}
```

The example illustrates the data flow at the API layer. A real application needs to configure codecs/MIME types, manage `Payload` lifecycle, and decode response payloads. The input Publisher must comply with Reactive Streams; you should not arbitrarily convert an unbounded source into an in-memory list holding everything.

### Responder receives a Flux and returns a Flux

On the server side, the responder receives a stream of commands from the requester and returns a stream of statuses:

```java
public Flux<Payload> handleControlChannel(Publisher<Payload> inbound) {
    return Flux.from(inbound)
            .map(this::decodeCommand)
            .concatMap(command -> robotService.execute(command))
            .map(status -> DefaultPayload.create(status.toJson()));
}
```

`concatMap` processes sequentially in input order. If the commands are independent and business logic allows parallel processing, you can use `flatMap` with bounded concurrency. Choose the operator based on ordering and resource requirements; do not assume by default that all control commands can run concurrently.

## 8. Implementing with Spring Boot

Spring RSocket maps routes to handlers using `@MessageMapping`. For request-channel, the handler receives an input `Flux` and returns an output `Flux`.

### Server

```java
@Controller
public class RobotChannelController {

    private final RobotService robotService;

    public RobotChannelController(RobotService robotService) {
        this.robotService = robotService;
    }

    @MessageMapping("robots.{robotId}.control")
    public Flux<RobotStatus> control(
            @DestinationVariable String robotId,
            @Payload Flux<RobotCommand> commands) {

        return commands
                .concatMap(command -> robotService.execute(robotId, command));
    }
}
```

In this example, `commands` is the stream the requester sends to the server. Each `RobotStatus` emitted from the returned Flux travels in the server-to-client direction. Both directions belong to the same request-channel.

### Client

```java
public Flux<RobotStatus> control(
        String robotId,
        Flux<RobotCommand> commands) {

    return requester
            .route("robots.{robotId}.control", robotId)
            .data(commands, RobotCommand.class)
            .retrieveFlux(RobotStatus.class);
}
```

`.data(commands, RobotCommand.class)` provides the input publisher for the channel; `.retrieveFlux(RobotStatus.class)` consumes the result sequence. Subscribing to the result Flux triggers the interaction in the reactive model. When the `commands` publisher completes, the client closes its sending direction; the result Flux can continue emitting until the server completes its response direction.

## 9. Ordering, concurrency, and backpressure in the application

Two independent data streams do not mean the application is allowed to ignore business ordering. For example, a `START` command must be processed before `MOVE`; if the client emits commands concurrently and the server uses `flatMap`, results may complete out of input order.

Some design principles:

- Use `concatMap` when each payload must be processed in the order received.
- Use `flatMap` with bounded concurrency when operations are independent and can run in parallel.
- Partition by robot/device ID if you want parallel processing across devices but sequential processing within the same device.
- Do not share a single mutable context across multiple channels if state belongs exclusively to one channel.
- Keep publishers backpressure-aware and bound buffers when connecting producers to fast data sources.
- Clearly define behavior when a consumer is slow: slow down, use a bounded buffer, drop non-critical data, or terminate the channel.

RSocket flow control regulates payloads according to demand in each direction. TCP flow control still regulates bytes on the transport. The two layers complement each other; TCP does not replace publisher backpressure or application-level resource limits.

## 10. Errors, cancellation, and channel lifecycle

A channel can terminate in several ways:

- **Normal completion:** both sides mark their sending direction complete with the `COMPLETE` flag on `PAYLOAD`.
- **Requester cancels:** the requester sends `CANCEL`, requesting the channel to stop.
- **Stream error:** one side sends `ERROR`; the channel terminates with an error.
- **Connection lost:** the transport/session is no longer available; running channels are affected and the application needs to handle the error or reconnect.

When the client cancels the result Flux subscription, cancellation can propagate down to the RSocket stream and stop unnecessary processing on the server. The server should ensure resource cleanup, cancel ongoing work, and release buffers.

Do not treat reconnect as automatically resuming an old request-channel. When a connection drops, the old channel does not automatically move to the new connection. If business logic requires continuing a control session, design an appropriate session ID, sequence number, checkpoint, and resume/restart mechanism at the application layer.

## 11. Security and resource control

Request-channel maintains two data directions over a long-lived interaction, so both incoming and outgoing data must be protected:

- Authenticate the peer and authorize the route before opening the channel.
- Check permissions on each command or input payload; do not rely solely on initial channel-open permissions if permissions can change.
- Limit payload size, emission rate, number of concurrent channels, and buffers.
- Attach a correlation ID or channel/session ID to trace both directions in logs and traces.
- Do not log tokens or sensitive data in plaintext.
- Cancel the channel and release resources when the client disconnects or no longer has demand.
- If payloads have side effects, use a sequence number or command ID to detect duplicate commands when the application retries.

Because both directions can run concurrently, avoid letting the result stream be blocked by a long synchronous operation during input processing. Use schedulers and a concurrency model appropriate for the reactive runtime, and bound queues so data does not accumulate indefinitely.

## 12. Testing request-channel

A test suite should verify both directions, flow control, and lifecycle:

1. **Channel open test:** the first frame is `REQUEST_CHANNEL` (`0x07`), with a positive stream ID and valid input payload.
2. **Bidirectional test:** the requester sends multiple payloads and the responder emits multiple payloads on the same stream ID.
3. **Initial demand test:** the responder does not emit beyond the initial demand granted by the requester.
4. **Inbound demand test:** the responder grants `REQUEST_N` and the requester adheres to the requested payload count.
5. **Half-close test:** the requester completes its sending direction while still receiving final results from the server.
6. **Cancellation test:** cancel the result Flux and verify the server stops processing and releases resources.
7. **Error test:** command errors, server processing errors, schema-invalid payloads, and connection closure.
8. **Ordering/load test:** emit data bursts and verify concurrency, buffers, and ordering per business requirements.

| Symptom | Cause to check |
|---|---|
| Client can send but receives no results | Server handler does not emit Flux, route error, or requester has not granted/has exhausted receive demand |
| Server does not receive subsequent payloads | Input publisher already completed, responder has not granted `REQUEST_N`, or client is under backpressure |
| Channel ends too early | One side sent `COMPLETE`, `CANCEL`, `ERROR`, or publisher completed unexpectedly |
| Results arrive out of order | Used `flatMap` for operations that require sequential execution |
| Buffer grows continuously | Producer emits faster than consumer, missing buffer/concurrency limits |
| Control session lost after reconnect | Old channel is not automatically transferred to new connection; requires session/recovery logic |

## Conclusion

`request-channel` opens with `REQUEST_CHANNEL` (`0x07`) and allows the requester to send a stream of payloads while the responder simultaneously returns a stream of payloads. The two directions share one stream ID but have separate receive demand, rates, and completion timing. Initial Request N grants initial demand for data the responder sends back; `REQUEST_N` regulates additional demand in each direction. Use `PAYLOAD` with the `COMPLETE` flag to finish a single direction, and use `CANCEL` when the entire channel needs to be cancelled. In Java/Spring Boot, this model is naturally expressed with an input publisher and a result `Flux`.

## References

- [RSocket Protocol – Request Channel, PAYLOAD, and Flow Control](https://rsocket.io/about/protocol/)
- [Spring Framework – RSocket Messaging](https://docs.spring.io/spring-framework/reference/rsocket.html)
