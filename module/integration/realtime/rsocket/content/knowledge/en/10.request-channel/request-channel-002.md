# Role of the first payload in channel initialization

In RSocket, `request-channel` opens a bidirectional interaction on the same stream. The initiator sends a `REQUEST_CHANNEL` frame with the **first payload**; this payload both opens the channel and becomes the first element of the data stream going from the requester to the responder. Afterward, the requester can continue sending payloads and the responder can emit response payloads concurrently.

The first payload is often used by applications as a channel-opening message: declaring a chat room, session ID, stream type, filter, or initialization parameters. However, RSocket does not impose a specific business meaning on that payload. Its meaning is defined by the route and the application contract. Therefore, designing the first payload is an important step so the responder knows how to open and handle the channel.

## 1. Where does the first payload sit in request-channel?

A channel is initialized in the following sequence:

1. The requester chooses a route and builds the first payload.
2. The requester sends a `REQUEST_CHANNEL` frame on a new stream ID. The frame contains the opening payload and the initial demand for response payloads from the responder.
3. The responder receives the first payload as the first element of the inbound data stream.
4. The responder processes the channel-opening message, then can receive subsequent payloads and emit response payloads on the same stream.
5. Both sides continue sending data according to demand until one or both directions complete, or the stream is cancelled/errored.

```mermaid
sequenceDiagram
    participant R as Requester
    participant S as Responder
    R->>S: REQUEST_CHANNEL (stream 7)
    Note over R,S: First payload: OPEN_CHANNEL
    Note over R,S: requestN: initial demand for response direction
    S-->>R: PAYLOAD (initialization result)
    R->>S: PAYLOAD (message 1)
    S-->>R: PAYLOAD (ack 1)
    R->>S: PAYLOAD (message 2)
    S-->>R: PAYLOAD (event 2)
    Note over R,S: Both directions can continue concurrently
    R->>S: PAYLOAD + COMPLETE (closes requester's sending direction)
    S-->>R: PAYLOAD + COMPLETE (closes responder's sending direction)
```

`REQUEST_CHANNEL` differs from `REQUEST_RESPONSE`: request-response initiates a single request and receives at most one response, whereas request-channel opens two payload streams bound to the same interaction. The channel's first payload is neither a separate request-response nor the connection's `SETUP` frame.

## 2. The meaning of the first payload is defined by the application

At the protocol layer, a payload is a structure consisting of data and optional metadata. RSocket only defines how payloads are transported on a stream; it does not require the first payload to be `OPEN`, `JOIN`, or any specific message type.

Applications commonly use the first payload to pass one or more of the following pieces of information:

- **Channel type:** chat, telemetry, state synchronization, device control, or event stream.
- **Resource identifier:** room ID, document ID, device ID, or session ID to which the channel is bound.
- **Initialization parameters:** filters, cursor, schema version, locale, or processing options.
- **Business context:** which resource the user is requesting to join, monitor, or update.
- **Client capabilities:** event formats or features supported by the client.

For example, a chat channel might start with the message:

```json
{
  "type": "OPEN",
  "roomId": "room-42",
  "userId": "user-17",
  "lastSeenMessageId": "msg-900"
}
```

Subsequent payloads can carry chat content, application-layer heartbeats, or a room-leave command. The responder uses the first message to identify the resource and prepare the appropriate response stream.

The channel-opening payload should be small, have a clear schema, and be independently validatable. Avoid putting an entire large data history into the first payload; pass a cursor or filter and let the responder emit the necessary data via the response direction.

## 3. The first payload and routing metadata

The first payload can contain business data and metadata. With Spring RSocket, the route is typically sent as routing metadata to select the handler. The route is the interaction's routing information; fields such as `type: OPEN` or `roomId` in the data are the content the handler uses to initialize the channel.

Example:

| Component | Example value | Purpose |
|---|---|---|
| Route metadata | `chat.channel` | Select the handler that processes the channel |
| First payload data | `type=OPEN`, `roomId=room-42` | Open a specific chat room |
| Other optional metadata | trace ID, locale | Tracing or providing context for the interaction |

Do not confuse the route with the content of the first payload. The route answers the question "which handler should this interaction be sent to?", whereas the payload answers "with what data should the handler initialize the channel?". The metadata of the first payload also does not automatically become the metadata of every subsequent payload; if a later message needs its own metadata, the requester must send metadata for that message according to the designed contract.

## 4. The first payload defines the channel's contract

Because the first payload is the first element of the stream sent by the requester, the handler needs to treat it as an event in the stream. A common convention is to distinguish the channel-opening message from subsequent business messages:

| Order | Message type | Example | How the responder handles it |
|---|---|---|---|
| First payload | `OPEN` | Select room, device, or document | Authenticate, check permissions, register channel, and prepare responses |
| Subsequent payload | `MESSAGE` | Chat content or update command | Process business logic and emit results/events |
| Subsequent payload | `ACK` or `PING` | Acknowledgement or application heartbeat | Update state or respond per application protocol |
| Final payload | Final message with sending direction completion | `LEAVE` or publisher completion | Release resources bound to the sending direction if appropriate |

Not every channel needs a `type` field. For a telemetry stream, the first payload might simply be device info and sampling configuration, and subsequent payloads are measurement samples. What matters is that both sides agree on the schema and the rules for handling the first element.

If the first payload is missing required fields or is invalid, the responder should emit an error and terminate the channel early. Do not silently treat the first business payload as a channel-opening message, as doing so can cause data loss or processing against the wrong resource.

## 5. Java example with Spring RSocketRequester

Suppose a client opens a chat channel. The first payload is `OPEN` to join a room; subsequent payloads are messages. Example data model:

```java
public record ChatInput(
    String type,
    String roomId,
    String text
) {}

public record ChatOutput(
    String type,
    String roomId,
    String text
) {}
```

The client needs to ensure the `OPEN` message is sent before subsequent messages. `Flux.concat` preserves this exact order:

```java
Mono<ChatInput> open = Mono.just(
    new ChatInput("OPEN", "room-42", null)
);

Flux<ChatInput> messages = messageSource;

Flux<ChatInput> outbound = Flux.concat(open, messages);

Flux<ChatOutput> inbound = requester
    .route("chat.channel")
    .data(outbound)
    .retrieveFlux(ChatOutput.class);

inbound.subscribe(this::displayChatEvent, this::handleChannelError);
```

In this example, when the channel is subscribed, the first element of `outbound` becomes the opening payload in `REQUEST_CHANNEL`. `messageSource` is only consumed after the `open` publisher emits the first element and completes. The requester continues receiving `ChatOutput` items from the responder on the same channel.

## 6. Handling the first payload on the responder

Spring allows a `@MessageMapping` handler to accept an input `Flux` and return an output `Flux` for request-channel. Because the channel-opening payload is the first element of the `Flux`, the handler can inspect it before processing the remaining events.

```java
@Controller
public class ChatController {

    private final ChatService chatService;

    public ChatController(ChatService chatService) {
        this.chatService = chatService;
    }

    @MessageMapping("chat.channel")
    public Flux<ChatOutput> chat(Flux<ChatInput> incoming) {
        return incoming.index().concatMap(indexed -> {
            long position = indexed.getT1();
            ChatInput input = indexed.getT2();

            if (position == 0 && !"OPEN".equals(input.type())) {
                return Mono.error(new IllegalArgumentException(
                    "First payload must have type OPEN"
                ));
            }

            if (position == 0) {
                return chatService.open(input);
            }

            return chatService.handle(input);
        });
    }
}
```

`index()` numbers the elements so the handler identifies the first payload. `concatMap` preserves processing order and waits for each element to finish processing before moving to the next. This approach is useful when commands depend on order, for example opening a room before writing messages. If events are independent and can be processed concurrently, `flatMap` may be considered, but you must accept the possibility that results complete out of input order.

`ChatService.open` and `ChatService.handle` in the example represent business functions returning `Mono<ChatOutput>`. In a real application, `open` should check that the room exists, authenticate identity, and verify join permissions before creating subscriptions or registering resources for the channel.

## 7. The first payload and backpressure

The `REQUEST_CHANNEL` frame contains an initial `requestN` value. This is the number of response payloads the requester is ready to receive from the responder in the responder → requester direction. It is not a limit on the number of payloads the requester may send in the requester → responder direction.

The two directions can be regulated independently:

- The requester sends `REQUEST_N` to increase demand for response payloads from the responder.
- The responder sends `REQUEST_N` to grant demand for subsequent payloads from the requester.
- Each side should only emit a number of payloads consistent with the demand granted by its peer.
- Reactive Streams and Reactor help propagate demand through publishers/subscribers, but the application must still avoid creating unbounded queues on hot data sources.

The first payload opens the channel and is simultaneously an input data element; it is not a "ticket" allowing the requester to send an unlimited number of payloads. If the responder is not yet ready to receive many events, demand in the requester → responder direction will regulate the amount of data sent next. Similarly, the requester needs to request sufficient demand to receive responses or events from the responder.

```mermaid
flowchart TB
    A[Requester] -->|REQUEST_CHANNEL + first payload| B[Responder]
    A -->|Subsequent PAYLOADs per demand| B
    B -->|REQUEST_N: inbound demand| A
    B -->|Response PAYLOADs per demand| A
    A -->|REQUEST_N: response demand| B
```

When designing a channel, clearly decide which payloads need responses, batch sizes, buffer limits, and how to handle situations where the producer emits faster than the consumer. Do not convert an unbounded event source into a `Flux` and gather everything with `collectList()` just to build the first payload or wait for the channel to complete.

## 8. One-way completion, channel cancellation, and error handling

The two directions of request-channel can finish independently. For example, the requester can stop sending messages while continuing to receive events from the responder. Likewise, the responder can complete the response stream while the sending direction from the requester remains active, depending on the interaction contract and stream state.

- **Sending direction completion:** one side's publisher completes; that side sends no more payloads in its direction. In the protocol, the completed state is represented by the `COMPLETE` flag on the appropriate payload frame.
- **Interaction cancellation:** the requester cancels the subscription or stream; cancellation is propagated to stop the response stream and release related work.
- **Error:** an error on one side can terminate the interaction; the responder should release resources such as subscriptions, listeners, or chat room registrations.

Do not use `COMPLETE` as if it were synonymous with `CANCEL`. Completing one direction lets the other direction continue if the protocol and application still keep the channel alive; cancelling the stream stops the interaction being consumed.

For long-lived channels, you need timeout policies, peer-disconnect detection, cleanup, and state recovery capabilities. When a connection closes abruptly, do not assume the responder received every payload the requester generated or that every response was processed by the application.

## 9. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Not defining the structure of the first payload | Responder does not know which resource or interaction type the channel represents | Define the channel-opening schema, required fields, and schema version |
| Sending business events before the channel-opening message | Handler may process data before room/device/document is identified | Use `Flux.concat` to send the opening payload first |
| Confusing the first payload with `SETUP` | Binds channel information to the entire connection and uses the wrong data lifecycle | Put channel information in `REQUEST_CHANNEL`; use `SETUP` only for connection context |
| Treating `requestN` in the opening frame as the number of payloads the requester can send | Backpressure designed for the wrong direction | Remember that initial requestN grants demand for the responder → requester response direction |
| Not checking permissions on the resource in the opening payload | Users can open channels to unauthorized resources | Authenticate and authorize before registering the stream |
| Using concurrent processing without controlling order | Messages arrive before the OPEN operation finishes | Use `concatMap` or synchronize per channel |
| Leaving buffers unbounded | Memory growth when producer is faster than consumer | Apply demand, bound queues, and define overflow strategies |
| Creating non-idempotent side effects on reconnect | Duplicate sessions or duplicate listener registrations | Use channel ID/idempotency key and explicit cleanup |

## 10. Testing the channel-opening payload

A request-channel test should verify both directions and the contract of the first payload:

1. Send a valid first payload, verify the responder opens the right resource and emits the initialization response.
2. Send a first payload with the wrong type or missing required fields, verify the channel is rejected with an appropriate error.
3. Send multiple subsequent payloads, verify they are processed in the right order when the contract requires ordering.
4. Verify the responder can emit events while the requester is still sending data.
5. Test demand/backpressure with a slow consumer and a fast producer.
6. Complete the requester or responder direction separately, verify the remaining direction behaves according to the contract.
7. Cancel the channel or close the connection, verify listeners, subscriptions, and resources are released.
8. Reopen the channel after reconnect, verify the idempotency key prevents duplicate side effects.

## 11. Design checklist

- [ ] The first payload has a clearly defined schema and business meaning.
- [ ] The responder validates the first payload before processing subsequent elements.
- [ ] Route metadata selects the right handler; payload data contains channel-opening information.
- [ ] The client ensures the opening payload is emitted before subsequent payloads.
- [ ] Both directions have demand/backpressure policies and bounded buffers.
- [ ] Rules for one-way completion, channel cancellation, and error handling are defined.
- [ ] The opening payload is authenticated and authorized against the resource.
- [ ] Reconnects do not create duplicate registrations or side effects.

The first payload is the bridge between the requester's intent and how the responder initializes the channel. It opens the stream while simultaneously serving as the first element of the requester's outbound stream. When the opening payload contract is clear, routing is accurate, access permissions are verified, and demand is managed in both directions, request-channel can support bidirectional realtime streams while keeping ordering, resources, and errors under control.

## References

- [RSocket Protocol — Request Channel](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket Request-Channel](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Reactive Streams — Specification](https://www.reactive-streams.org/)
