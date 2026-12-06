# Sequence of REQUEST_CHANNEL and subsequent PAYLOAD frames

RSocket supports Request-Channel for communication sessions where both sides need to send multiple messages within the same interaction. For example, a collaborative UI sends continuous edit operations to the server while the server simultaneously pushes new state back to the client. To understand this model, you need to trace how a stream is opened with `REQUEST_CHANNEL`, how subsequent `PAYLOAD` frames travel in both directions, and how both sides regulate data volume using demand.

In the `INTEGRATION_REALTIME_RSOCKET` module, Request-Channel is the suitable model for bidirectional realtime communication over TCP or WebSocket. It combines a data stream from requester to responder with a reverse data stream, while both directions still belong to the same RSocket stream.

## 1. REQUEST_CHANNEL opens a bidirectional stream

The requester initiates the interaction with a `REQUEST_CHANNEL` frame (Frame Type `0x07`). This frame carries:

- A new Stream ID to identify the interaction.
- An **Initial Request N** value: the initial number of payloads the requester wants to receive from the responder.
- The requester's opening payload, which may include metadata and data.

Initial Request N is the demand in the direction where the responder sends data back to the requester. This value must be greater than `0`. It is not the number of payloads the requester is allowed to send up to the server.

The payload inside `REQUEST_CHANNEL` is the requester's first message. After opening the stream, the requester can send more `PAYLOAD` frames in the client → server direction; the responder can also send `PAYLOAD` frames in the server → client direction. Frames from both directions can be interleaved.

```text
Requester (Client)                         Responder (Server)
       |                                           |
       |-- REQUEST_CHANNEL                         |
       |   initialRequestN=8, payload=C1 ---------->|
       |                                           |
       |<---------------- PAYLOAD (S1) ------------|
       |                                           |
       |-- PAYLOAD (C2) -------------------------->|
       |<---------------- PAYLOAD (S2) ------------|
       |                                           |
       |<---------------- REQUEST_N (4) ------------|
       |                                           |
       |-- PAYLOAD (C3) -------------------------->|
       |-- PAYLOAD (C4) -------------------------->|
       |                                           |
       |-- PAYLOAD (C5, COMPLETE) ---------------->|
       |                                           |
       |<---------------- PAYLOAD (S3) ------------|
       |<---------------- PAYLOAD (S4, COMPLETE) --|
       |                                           |
```

The diagram illustrates two payload streams coexisting. The client starts with C1 and requests up to 8 payloads from the server. The server sends an additional `REQUEST_N(4)` to ask the client to supply up to four more payloads. Finally, each side can complete its own sending stream; one side completing does not automatically close the other sending stream.

## 2. Frame sequence in a Request-Channel

### 2.1. Step 1 — requester opens the channel

The requester allocates a new Stream ID and sends `REQUEST_CHANNEL`. The frame contains the opening payload along with Initial Request N to inform the responder how many payloads the requester is currently ready to receive.

Example of logical content:

```text
REQUEST_CHANNEL
  Stream ID       = 5
  Initial Request N = 8
  Metadata        = route: "session.interact"
  Data            = ClientCommand(type="JOIN", sessionId="room-42")
```

Routing metadata helps Spring locate the right handler. Data carries the application content. Initial Request N controls the initial amount of data the server can send back to the client.

### 2.2. Step 2 — both sides exchange PAYLOAD frames

After the stream is opened, each side can send `PAYLOAD` (Frame Type `0x0A`) in its own data direction. Each PAYLOAD carries an application message, which may have metadata, data, or both.

For example, the client sends drag-and-drop operations or cursor positions; the server sends session state, processing results, or synchronization info. The two streams do not need to send equal numbers of payloads and do not need strict alternation.

A PAYLOAD can carry the `N` (Next) flag to indicate this frame carries a new payload, the `C` (Complete) flag to signal the sender has finished its payload stream, and the `M` flag if metadata is present. The final frame can both carry a payload and mark completion. When a payload is fragmented, the `F` (Follows) flag is used according to the protocol's fragmentation rules. The `C` flag is often important in Request-Channel because it allows one side to close its sending direction without ending the opposite direction.

### 2.3. Step 3 — both sides regulate demand with REQUEST_N

Within a channel, each direction has its own demand:

- The client sends `REQUEST_N(n)` to request the server to send up to `n` more payloads back to the client.
- The server sends `REQUEST_N(n)` to request the client to send up to `n` more payloads up to the server.

`REQUEST_N` has Frame Type `0x08` and carries the additional number of payloads requested. The value `n` must be greater than `0`. Demand is the number of payloads the sender can accept, not a byte count and not a guarantee that the other side will have that exact number of payloads.

Example: the client opens a channel with Initial Request N equal to 8. After receiving all eight payloads sent by the server, the client needs to send `REQUEST_N(8)` to request more. Independently of that, if the server wants to receive more commands from the client, the server sends `REQUEST_N(20)`. The two demand values do not depend on each other.

### 2.4. Step 4 — one side completes or the requester cancels the stream

When one side has no more data to send, it can send `PAYLOAD` with the `C` (Complete) flag. This is a **half-close** operation: closing that side's sending direction. The remaining direction can continue emitting payloads until it also completes or the entire interaction is cancelled/terminated.

The requester can send a `CANCEL` frame (Frame Type `0x09`) to cancel the entire open interaction, for example when a user leaves a collaboration room. Upon receiving CANCEL, the responder should stop work associated with the stream and release related resources. Cancelling the client subscription in reactive APIs is usually the way to request interaction cancellation; specific behavior depends on the implementation.

Stream errors are transmitted via `ERROR` (Frame Type `0x0B`). An error terminates the interaction; the application needs to decide whether to display the error, retry, or establish a new channel. Do not treat half-close of one direction as an error or as terminating the entire channel.

## 3. Two data directions have independent demand

The most important point of Request-Channel is that there is no shared demand counter for both directions. Each receiver controls the number of payloads it is ready to receive from the peer.

| Frame | Sender | Meaning |
|---|---|---|
| `REQUEST_CHANNEL(initial N, payload)` | Requester | Opens the stream, sends the first payload, and announces initial demand for data sent back by the responder. |
| `PAYLOAD` | Both sides | Sends another payload on the opened stream. |
| `REQUEST_N(n)` | Both sides | Requests the peer to send up to `n` more payloads toward itself. |
| `PAYLOAD` with `C=1` | Both sides | Completes the sending direction of the frame emitter. |
| `CANCEL` | Requester | Cancels the entire channel stream. |
| `ERROR` | Side detecting error | Terminates the stream with an error. |

For example, in a device control application, the client may send movement commands while the server emits position status. If the client processes status slowly, the client reduces or pauses demand for the server → client direction. If the server processes commands slowly, the server reduces demand for the client → server direction. Throttling one direction does not necessarily stop the other.

## 4. Backpressure and publisher handling

RSocket uses Reactive Streams to propagate demand via `REQUEST_N`. A publisher should only emit the number of elements the subscriber has requested. This helps control data flow in each direction of the channel.

In Java, Reactor operators affect how the application processes payloads:

- `concatMap` processes sequentially and preserves result order matching input order.
- `flatMap` allows multiple tasks to run concurrently; results may arrive out of input order.
- `onBackpressureBuffer` can store pending elements, but you need to bound capacity and define behavior when full.
- `limitRate` can adjust how upstream is requested for elements; it does not replace designing demand and buffer limits across the entire pipeline.

Do not use unbounded queues to hide the fact that a consumer cannot keep up with a producer. For realtime data, clearly determine whether old events can be dropped, updates coalesced, frequency reduced, or data durably persisted.

## 5. Request-Channel example with Spring Boot

### 5.1. Client sends a command stream and receives an update stream

The client creates a `Flux<ClientCommand>` containing commands generated during the session. `data(commands)` passes the publisher into the request; `retrieveFlux(ServerUpdate.class)` receives updates from the server:

```java
public record ClientCommand(
    String sessionId,
    String type,
    long sequence
) {}

public record ServerUpdate(
    String sessionId,
    String state,
    long version
) {}

Flux<ClientCommand> commands = commandSource.commands();

Flux<ServerUpdate> updates = requester
    .route("session.interact")
    .data(commands, ClientCommand.class)
    .retrieveFlux(ServerUpdate.class);
```

Because the client passes a multi-element publisher and simultaneously receives a result Flux, the interaction maps to Request-Channel. The client should keep the subscription and cancel it when the session ends or the user leaves the screen.

### 5.2. Server receives a command stream and returns an update stream

The server-side handler can receive `Flux<ClientCommand>` and return `Flux<ServerUpdate>`:

```java
@MessageMapping("session.interact")
public Flux<ServerUpdate> interact(Flux<ClientCommand> commands) {
    return commands.concatMap(command ->
        sessionService.apply(command)
            .map(state -> new ServerUpdate(
                command.sessionId(),
                state.name(),
                state.version()
            ))
    );
}
```

This example emits one update per command and processes commands sequentially to preserve order. A real channel might emit additional independent events from the server, such as another member joining or room state changing. When multiple sources need to be combined, `merge` or `mergeWith` can be used, but you must clearly define ordering, duplicate handling, and how sources are cancelled when the channel ends.

### 5.3. Ending the session

When the client has no more commands to send, the input publisher completes. The framework propagates the corresponding completion state so the server knows the requester has half-closed its sending direction. The server can still send final updates and then complete the output publisher. If the user leaves the session abruptly, the client cancels the subscription to request channel cancellation.

Do not call `.subscribe()` ad hoc for individual commands inside a service. Keep publishers inside the session's reactive chain so cancellation, demand, and errors propagate end-to-end.

## 6. When should you use Request-Channel?

Request-Channel is appropriate when both sides need to exchange multiple payloads within the same session and emission times from both sides can interleave:

- Collaborative sessions: client sends edit operations, server sends changes from other members.
- Device control: client sends continuous commands, server emits sensor state and execution results.
- Realtime games: client sends input, server emits world state.
- Live interactive sessions: client sends answers or actions, server sends progress and new information.

| Need | More suitable model | Why |
|---|---|---|
| Send one command and receive one result | Request-Response | No need to keep two streams open. |
| Send an event without needing a response | Fire-and-Forget | No reverse data stream needed. |
| Send one subscription request, then only receive updates | Request-Stream | Only the responder → requester stream is needed. |
| Continuously send and continuously receive in the same session | Request-Channel | Both directions have multiple payloads. |

## 7. Errors and scenarios to handle

When designing a channel, predefine behavior for these cases:

- **Client sends faster than server processes:** server reduces demand with REQUEST_N; client must honor demand and bound buffers.
- **Server sends faster than client processes:** client reduces demand for the server → client direction and may coalesce or drop old updates if business rules allow.
- **One direction finishes first:** the remaining direction continues until it completes itself, is cancelled, or encounters an error.
- **Client cancels channel:** stop the client-side publisher and release related work on the server.
- **Connection lost:** the channel may error or be recovered if Resume is configured and recovery conditions are met; do not assume reconnect automatically resumes every publisher.
- **Resent messages:** use sequence numbers or event IDs and idempotent handling if applying a command multiple times causes corrupt state.

Request-Channel does not automatically guarantee exactly-once delivery. If the stream disconnects after the server has processed a command but before the client receives the update, the client may not know whether the command was applied. For state-mutating operations, you need command identifiers, sequence numbers, or a state query API for safe recovery.

## 8. Testing the channel sequence

Test cases should verify both frame ordering and reactive behavior:

1. Client opens `REQUEST_CHANNEL` with the first payload and a valid Initial Request N.
2. Server receives the opening payload on the right route and emits PAYLOAD frames back to the client.
3. Client sends subsequent PAYLOAD frames; server only emits more input data according to granted demand.
4. Client and server send `REQUEST_N` independently; verify each direction emits only within demand limits.
5. Client sends PAYLOAD with `C=1`; verify server does not wait for more payloads from client while still able to send responses.
6. Server sends PAYLOAD with `C=1`; verify client receives completion of the server → client direction.
7. Client cancels subscription; verify CANCEL is handled and server resources are released.
8. One side raises an error; verify the stream ends with an error and related publishers are cancelled.
9. Producer faster than consumer; verify no unbounded buffer exists and the backpressure policy works.
10. Connection drops mid-session; verify reconnect/Resume behavior and command idempotency.

Integration tests should run on both TCP and WebSocket if the application supports both. Beyond checking final results, record payload counts per direction, granted demand, cancellation counts, buffer depth, and processing times to detect bottlenecks.

## 9. Conclusion

`REQUEST_CHANNEL` opens a bidirectional stream with the first payload and Initial Request N. Afterward, both sides send subsequent `PAYLOAD` frames in both directions; `REQUEST_N` independently controls demand for each direction. `PAYLOAD` with the `C` flag half-closes the emitter's sending direction, while `CANCEL` from the requester cancels the entire interaction. Understanding this sequence helps you design realtime sessions with proper backpressure, lifecycle management, and connection recovery.
