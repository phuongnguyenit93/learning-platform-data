# Practicing realtime conversation or device control

RSocket **request-channel** fits when two sides need to exchange multiple messages within the same interaction. The requester can continuously send commands or data; simultaneously, the responder can send back multiple responses, progress updates, and events. Both transmission directions have their own lifecycle and demand, so client and server can send and receive concurrently without opening a new request for every message.

This lesson uses a device control scenario as the primary example: the client sends commands to change mode, set targets, or stop a device; the server returns acknowledgements, execution progress, and device status. A similar pattern applies to realtime conversation, where a client sends multiple messages and the server emits multiple response parts or tokens.

In Java, Spring RSocket maps channel input to Flux<Request> and output to Flux<Response>. After this lesson, you can:

- Explain how request-channel maintains two bidirectional data streams.
- Distinguish channels from request-response and request-stream.
- Implement a handler that accepts a Flux of commands and returns a Flux of events.
- Build a requester that sends multiple commands and receives multiple responses concurrently.
- Manage demand, backpressure, completion, errors, and cancellation in both directions.
- Design correlation IDs, processing order, idempotency, and channel tests.

## 1. When is request-channel needed?

A typical interaction may need only one request and one response, such as querying device info. If the server needs to emit multiple updates after an initial request, request-stream is more suitable. However, there are applications that need to send data continuously in both directions:

- Control panels sending commands to a device and receiving execution status.
- Conversation apps sending messages while receiving streamed replies.
- Clients sending processed sensor data and receiving alerts or adjustment commands.
- Remote control tools sending keyboard/mouse actions and receiving screen state.
- Collaborative sessions sending edit operations and receiving changes from other participants.

Request-channel opens an interaction with a request stream from requester to responder and a response stream from responder back to requester. Both sides can continue sending payloads while the channel remains active.

~~~mermaid
sequenceDiagram
    participant C as Client / Requester
    participant S as Server / Responder
    C->>S: REQUEST_CHANNEL (first command + initial response demand)
    S->>C: REQUEST_N (grant demand for subsequent command stream)
    par Client sends commands
        C-->>S: PAYLOAD command-2
        C-->>S: PAYLOAD command-3
    and Server sends events
        S-->>C: PAYLOAD accepted
        S-->>C: PAYLOAD progress
        S-->>C: PAYLOAD device-status
    end
    C->>S: PAYLOAD COMPLETE (no more commands)
    S-->>C: PAYLOAD COMPLETE (no more events)
~~~

There is no mandatory rule that each request payload must produce exactly one response payload. One command can generate multiple progress events; multiple commands can be aggregated into a single status; the server can also send events independently of commands being processed. If you need to correlate results with a specific command, use commandId or correlationId in the application schema.

## 2. How does request-channel work?

When the requester starts a channel, it sends a REQUEST_CHANNEL frame containing the first payload and initial request N for the response direction. The initial request N value must be greater than 0. Afterward, both sides can send more payloads and request additional demand.

| Component | Direction | Meaning |
|---|---|---|
| REQUEST_CHANNEL | Requester → Responder | Opens the channel, carries the first payload and initial response demand |
| PAYLOAD with NEXT | Both directions | Sends another payload in the sender's stream |
| REQUEST_N | Both directions | Asks the other side to emit the corresponding number of additional payloads |
| PAYLOAD with COMPLETE | Both directions | Closes the sender's payload stream |
| ERROR | Both directions | Terminates the interaction due to error |
| CANCEL | Requester → Responder | Cancels the channel from the requester side |

Key points:

- REQUEST_CHANNEL opens the interaction and carries the first payload from the requester.
- Subsequent payloads from the requester travel in PAYLOAD frames.
- The responder emits response payloads according to the requester's demand.
- The responder must send REQUEST_N to grant initial demand for subsequent request payloads; afterward it can request more using additional REQUEST_N frames.
- The requester does not send subsequent PAYLOADs before receiving corresponding demand from the responder.
- When the requester completes its sending stream, the responder can still emit remaining responses or keep emitting events if the response source remains active.
- When the responder completes its response stream, the requester may already have completed its sending stream or may still have data to send; the two directions end independently.

The requester can mark its sending direction complete immediately on the first REQUEST_CHANNEL or on the final PAYLOAD. After sending the COMPLETE flag, the requester must not send more payloads in that direction.

**Completing one direction does not mean the channel is completely closed.** For example, the client finishes sending initialization commands yet still wants to receive device status; the server can keep emitting events until the session ends. Conversely, the server can stop emitting responses while the client keeps sending data according to the designed contract.

## 3. Distinguishing request-channel from other interactions

| Model | Data sent by requester | Data sent by responder | When appropriate |
|---|---|---|---|
| Request-response | One request | At most one response | Queries or commands with a single result |
| Request-stream | One request | Zero or more responses | Client subscribes to a feed |
| Fire-and-forget | One request | No response payload | Sending events needing no reply |
| Request-channel | Zero or more request payloads | Zero or more response payloads | Both sides exchange continuously |

Request-channel is not just request-stream plus multiple individual requests. Both transmission directions belong to the same interaction, can operate concurrently, and have separate flow control. This is especially useful when the client needs to send new commands while still receiving replies for earlier ones.

## 4. Designing the contract for a device control session

Before writing the handler, define the message schema. For the device control example, the following types can be used:

~~~java
public record DeviceCommand(
    String commandId,
    String type,
    String value,
    long sequence
) {}

public record DeviceEvent(
    String eventId,
    String commandId,
    String type,
    String status,
    String detail,
    Instant occurredAt
) {}
~~~

Some command types could be:

| Command | Example data | Meaning |
|---|---|---|
| SET_TARGET | temperature = 22 | Set device target |
| SET_MODE | mode = ECO | Switch mode |
| STOP | reason = user-request | Request to stop operation |
| QUERY_STATUS | no value needed | Request current status |

The server can return event types:

| Event | Meaning |
|---|---|
| ACCEPTED | Command received and accepted |
| PROGRESS | Command is being executed |
| COMPLETED | Command has completed |
| REJECTED | Command rejected by business rules |
| DEVICE_STATUS | Device state changed |
| WARNING | Device or process emitted a warning |

commandId lets the client match ACCEPTED, PROGRESS, and COMPLETED to the right command. sequence helps detect duplicate or out-of-order commands if business rules require ordering. eventId helps the client deduplicate events when the application has retry or recovery mechanisms.

Do not use element position in a Flux as an identifier. When two streams process concurrently, events can interleave; explicit IDs help the client accurately understand the relationship between commands and results.

## 5. Implementing the responder with Spring RSocket

Spring maps request-channel to a method with Flux input and Flux output. The following example accepts multiple commands and emits corresponding processing events:

~~~java
@Controller
public class DeviceController {

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.control")
    public Flux<DeviceEvent> control(
            Flux<DeviceCommand> commands,
            @Header("deviceId") String deviceId) {

        return commands.concatMap(command ->
            deviceService.execute(deviceId, command)
                .map(progress -> DeviceEventMapper.progress(
                    command.commandId(),
                    progress
                ))
                .concatWith(Mono.just(
                    DeviceEventMapper.completed(command.commandId())
                ))
                .onErrorResume(
                    CommandRejectedException.class,
                    error -> Flux.just(
                        DeviceEventMapper.rejected(
                            command.commandId(),
                            error.getMessage()
                        )
                    )
                )
        );
    }
}
~~~

In this example:

- commands is the payload stream the client sends up.
- concatMap processes each command sequentially and preserves execution start order.
- deviceService.execute can emit multiple progress updates for one command.
- After progress completes, the server emits a COMPLETED event.
- Business errors can be converted into REJECTED events so the channel continues processing subsequent commands.
- Infrastructure errors or unhandled errors can still terminate the channel via onError.

For this example to work, the application needs a MetadataExtractor extracting the device ID metadata MIME type into the deviceId header. You can use a route containing the session identifier or obtain the device ID from the authenticated principal. Never treat a client-supplied ID as an authorization basis without verifying access permissions.

This is the basic handler, where responses are generated from input commands. The next section extends the same handler to also emit device status independently of commands.

### Emitting status independently of commands

A control panel often needs to receive device status even when the user has not sent a new command. The acknowledgement stream can be combined with the status stream:

~~~java
@MessageMapping("devices.control")
public Flux<DeviceEvent> control(
        Flux<DeviceCommand> commands,
        @Header("deviceId") String deviceId) {

    Flux<DeviceEvent> commandEvents =
        commands.concatMap(command ->
            deviceService.execute(deviceId, command)
                .map(progress -> DeviceEventMapper.progress(
                    command.commandId(),
                    progress
                ))
                .concatWith(Mono.just(
                    DeviceEventMapper.completed(command.commandId())
                ))
                .onErrorResume(
                    CommandRejectedException.class,
                    error -> Flux.just(
                        DeviceEventMapper.rejected(
                            command.commandId(),
                            error.getMessage()
                        )
                    )
                )
        );

    Flux<DeviceEvent> statusEvents =
        deviceService.watchStatus(deviceId);

    return Flux.merge(commandEvents, statusEvents);
}
~~~

This is an extended version replacing the basic method above; do not declare both methods with the same route in one controller.

Flux.merge allows events from the two sources to interleave. Therefore, the client must not assume all acknowledgements always precede every status event. Use commandId, eventId, and timestamp to correlate data. If business ordering is mandatory, serialize the corresponding source or use sequence numbers and explicit sorting rules.

In a control session, statusEvents can be a continuous source. When the client cancels the channel, subscriptions to the response sources must be cancelled and device-watching resources must be released.

## 6. Sending a channel from the client using RSocketRequester

On the requester side, pass a Publisher as input data and use retrieveFlux to receive the response stream.

~~~java
Flux<DeviceCommand> commands = Flux.just(
    new DeviceCommand("cmd-101", "SET_MODE", "ECO", 1),
    new DeviceCommand("cmd-102", "SET_TARGET", "22", 2),
    new DeviceCommand("cmd-103", "QUERY_STATUS", null, 3)
);

Flux<DeviceEvent> events = requester
    .route("devices.control")
    .metadata("device-42", DEVICE_ID_MIME_TYPE)
    .data(commands)
    .retrieveFlux(DeviceEvent.class);
~~~

data(commands) tells Spring that the request data is a publisher. Spring maps it to request-channel; publisher elements are sent in order and responses are decoded into Flux<DeviceEvent>.

The REQUEST_CHANNEL frame needs a first payload to open the interaction. Therefore, the input publisher must emit at least one element. If a session must open before any business command exists, define a session-opening message such as OpenDeviceSession instead of sending an empty Flux.

The example above uses a finite command stream. Once the three commands are sent, the client completes the request direction. The client can still receive remaining responses or status events from the server until the response side completes or the client cancels the subscription.

For a continuous command source, a publisher drawing data from the UI or a command bus can be used:

~~~java
Flux<DeviceCommand> commands = commandBus.commandsFor("device-42");

Flux<DeviceEvent> events = requester
    .route("devices.control")
    .metadata("device-42", DEVICE_ID_MIME_TYPE)
    .data(commands)
    .retrieveFlux(DeviceEvent.class);
~~~

If the command bus is a hot source, define how it handles demand and new subscribers. Do not use an unbounded queue to buffer commands when the device processes slowly.

If the UI needs to receive status even before any business command is sent, emit a session-opening message as the first payload and then concatenate the command bus:

~~~java
Flux<DeviceCommand> commands = Flux.concat(
    Mono.just(new DeviceCommand(
        "session-1", "OPEN_SESSION", "device-42", 0
    )),
    commandBus.commandsFor("device-42")
);
~~~

The server processes OPEN_SESSION to verify permissions and prepare the status source. Afterward, the channel continues accepting new commands while the client receives status events.

### Registering device metadata

This example uses text/plain metadata to pass the device ID; Spring has a string codec for this MIME type. If the application chooses a custom MIME type, both sides must register the corresponding encoder and decoder:

~~~java
private static final MimeType DEVICE_ID_MIME_TYPE =
    MimeTypeUtils.TEXT_PLAIN;

RSocketStrategies strategies = RSocketStrategies.builder()
    .metadataExtractorRegistry(registry ->
        registry.metadataToExtract(
            MimeTypeUtils.TEXT_PLAIN,
            String.class,
            "deviceId"
        )
    )
    .build();
~~~

The requester needs RSocketStrategies with an appropriate encoder for the metadata string; the responder uses the corresponding decoder and MetadataExtractor. If metadata is sent via Composite Metadata, the connection's metadata MIME type configuration must match on both sides.

When creating the requester, attach strategies and declare Composite Metadata for the connection, for example:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .metadataMimeType(MimeTypeUtils.parseMimeType(
        "message/x.rsocket.composite-metadata.v0"
    ))
    .tcp("localhost", 7000);
~~~

## 7. Practicing realtime conversation

The same channel model can be used for conversation. The client sends multiple messages within a session; the server can emit multiple tokens, statuses, or events for each message.

~~~java
public record ChatMessage(
    String conversationId,
    String messageId,
    String text
) {}

public record ChatEvent(
    String conversationId,
    String messageId,
    String type,
    String content
) {}
~~~

Handler:

~~~java
@MessageMapping("chat.conversation")
public Flux<ChatEvent> converse(Flux<ChatMessage> messages) {
    return messages.concatMap(message ->
        chatService.respond(message)
            .map(token -> new ChatEvent(
                message.conversationId(),
                message.messageId(),
                "TOKEN",
                token
            ))
            .concatWith(Mono.just(new ChatEvent(
                message.conversationId(),
                message.messageId(),
                "MESSAGE_COMPLETED",
                ""
            )))
    );
}
~~~

One message can produce multiple TOKEN events followed by a MESSAGE_COMPLETED event. The client can send the next message on the same channel per application policy. concatMap ensures the server processes sequentially; if you want to process multiple replies concurrently, you can use flatMap with bounded concurrency, but events may interleave. In that case, messageId is mandatory to match tokens to the right question.

If the client needs to receive events from the server even when there are no new messages, combine the message-processing stream with the conversation's notification stream. As in the device example, clearly define who owns the session and the termination condition of the notification stream.

## 8. Backpressure in both directions

Request-channel has two data streams, so demand is regulated independently in each direction:

- The requester asks the responder to send more responses via initial request N in REQUEST_CHANNEL and subsequent REQUEST_N frames.
- The responder must send REQUEST_N to grant initial demand for the request stream from the requester; subsequent REQUEST_N frames adjust demand in the opposite direction.
- Each side should only emit a number of payloads corresponding to the demand granted by the receiver.
- Spring and RSocket Java translate Reactive Streams demand into protocol flow control.

The requester can only send subsequent PAYLOADs after the responder grants demand. Initial request N in REQUEST_CHANNEL controls the number of responses the requester wants to receive; the first REQUEST_N sent by the responder controls the number of request payloads the responder is ready to receive. These are two independent demand counters.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_CHANNEL (response demand = 4)
    S->>C: REQUEST_N (request demand = 2)
    C-->>S: command-1
    C-->>S: command-2
    S-->>C: accepted-1
    S-->>C: progress-1
    S-->>C: accepted-2
    S-->>C: status-update
    C->>S: REQUEST_N (request demand = 3)
    S->>C: REQUEST_N (response demand = 2)
~~~

This does not mean both sides must send the same number of elements. The client can send ten commands while the server emits hundreds of status events. Each direction has its own demand.

### When a source does not support backpressure

A device or broker may push events independently of consumer speed. In that case, strategies are needed to protect memory and correctness:

| Strategy | Handling | Suitable scenario |
|---|---|---|
| Bounded buffer | Buffer up to N elements then apply full-buffer policy | Events that can wait briefly |
| Drop | Discard elements by rule | Telemetry that can tolerate sample loss |
| Latest | Retain the newest state | UI only needs the current value |
| Throttle/sample | Reduce event frequency | Sensor updates that are too dense |
| Persist | Store durably and read by offset | Commands or events that must not be lost |
| Reject/close | Refuse new load or close channel | Overload beyond safe capacity |

For control commands, do not arbitrarily drop commands. If the client sends too fast, you can limit pending commands, return a REJECTED/OVERLOADED event, or pause the command-emitting source. For status telemetry, latest or sample can be used if business logic only needs the most recent state.

## 9. Channel completion and cancellation

The two directions of a channel can complete independently.

**Client completes command stream:** The Publisher passed to data(commands) emits all elements and calls onComplete. The framework signals completion for the request sending direction. The server receives no more new commands from this direction, yet the response stream can still emit final progress or status events.

**Server completes response stream:** The Flux returned from the handler calls onComplete. The client receives no more response events, yet this does not imply all commands were processed successfully unless explicitly defined by the application contract.

The channel ends normally after both requester and responder have completed their sending directions. If either side emits ERROR or the requester sends CANCEL, the interaction ends according to that terminal signal.

**Client cancels channel:** When the client no longer needs results, cancel the retrieveFlux subscription. Cancellation is propagated via CANCEL while the interaction is active. The server must cancel active watched sources, stop stoppable work, and release resources.

~~~java
Flux<DeviceEvent> events = requester
    .route("devices.control")
    .metadata("device-42", DEVICE_ID_MIME_TYPE)
    .data(commandBus.commandsFor("device-42"))
    .retrieveFlux(DeviceEvent.class);

Disposable session = events.subscribe(this::handleDeviceEvent);

// When the user closes the control screen:
session.dispose();
~~~

In reactive applications, subscriptions can be managed via UI or service lifecycle. Avoid creating unmanaged subscriptions because a continuous channel can hold sockets, buffers, and listeners longer than expected.

On the server side, use doFinally to observe COMPLETE, ERROR, and CANCEL. If asynchronous resource closing is needed, use usingWhen or the data source's cleanup mechanism to ensure cleanup also runs on cancellation.

## 10. Errors in one direction affecting the channel

A terminal error in the request or response stream can terminate the interaction. Distinguish a single-command error from an error making the entire session unable to continue.

For example, an invalid command can be represented as a REJECTED event so the channel keeps operating:

~~~java
commands.concatMap(command ->
    deviceService.execute(deviceId, command)
        .map(progress -> DeviceEventMapper.progress(
            command.commandId(),
            progress
        ))
        .onErrorResume(
            CommandRejectedException.class,
            error -> Flux.just(
                DeviceEventMapper.rejected(
                    command.commandId(),
                    error.getMessage()
                )
            )
        )
);
~~~

If the device disconnects or the session is no longer valid, keeping the channel open may make no sense. The server should emit an appropriate error to terminate the interaction. The client can create a new channel after determining device state and recovery policy.

Do not convert every error into REJECTED. A validation error on one command may not affect other commands; an infrastructure or protocol error may render the entire channel unreliable.

## 11. Ordering, correlation, and idempotency

In a channel, many commands and events can interleave. Schema design should support pairing and duplicate detection:

- commandId: unique identifier of the command.
- correlationId: identifier of the session or related operation chain.
- sequence: client-assigned sequence number within a session if detecting out-of-order commands is needed.
- eventId: event identifier for deduplication.
- occurredAt: timestamp when the event was created, used for display or analysis.

Use concatMap when commands must execute sequentially, such as moving a device step by step. Use bounded flatMap when independent commands can run in parallel. If using flatMap, do not assume responses arrive in the order commands were sent.

For commands with side effects, support idempotency. If the client loses connection after sending a command yet before receiving an acknowledgement, the client may not know whether the command was executed. When resending the same commandId, the server should look up the stored result and avoid repeating side effects.

For physical devices, verify permissions per command and restrict dangerous operations based on device state. Never treat being able to open a channel as proof that the client has permission to control every device.

## 12. Securing control sessions

A channel can be long-lived and carry many commands, so security must be enforced throughout the session:

1. Authenticate the requester at connection setup or per configured security mechanism.
2. Bind deviceId to the authenticated principal/tenant.
3. Check permissions for each command type.
4. Validate value ranges, rates, and current device state.
5. Limit concurrent channels and pending commands per principal.
6. Do not log credentials or sensitive data.
7. Use TLS for TCP or WSS when data crosses untrusted networks.

If a user's permissions are revoked while a channel remains open, the application needs a policy to terminate the session or re-check permissions per command. Do not assume permissions at channel open remain valid for the entire long lifetime of the channel.

## 13. Testing request-channel

Handler tests can use a finite input Flux and verify multiple output events:

~~~java
@Test
void processesCommandsAndEmitsEvents() {
    Flux<DeviceCommand> commands = Flux.just(
        new DeviceCommand("cmd-1", "SET_MODE", "ECO", 1),
        new DeviceCommand("cmd-2", "QUERY_STATUS", null, 2)
    );

    Flux<DeviceEvent> events =
        deviceController.control(commands, "device-42");

    StepVerifier.create(events)
        .expectNextMatches(event ->
            event.commandId().equals("cmd-1")
                && event.type().equals("PROGRESS")
        )
        .expectNextMatches(event ->
            event.commandId().equals("cmd-1")
                && event.type().equals("COMPLETED")
        )
        .expectNextMatches(event ->
            event.commandId().equals("cmd-2")
                && event.type().equals("PROGRESS")
        )
        .expectNextMatches(event ->
            event.commandId().equals("cmd-2")
                && event.type().equals("COMPLETED")
        )
        .verifyComplete();
}
~~~

This example assumes deviceService.execute emits exactly one progress update per command and the mappers create the corresponding events. In real tests, configure the mock service for the number of progress updates you want to verify; if the service emits multiple progress updates, add corresponding expectations before the COMPLETED event.

Testing backpressure on the output publisher:

~~~java
@Test
void respectsSubscriberDemand() {
    Flux<Integer> events = Flux.range(1, 3);

    StepVerifier.create(events, 0)
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(2)
        .expectNext(2, 3)
        .verifyComplete();
}
~~~

Testing subscription cancellation:

~~~java
@Test
void cancellationReachesChannelSource() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<DeviceEvent> events = Flux.<DeviceEvent>never()
        .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(events)
        .thenCancel()
        .verify();

    assertThat(cancelled).isTrue();
}
~~~

Integration tests should run requester and responder over a real transport, then verify:

- Client sends multiple commands in one channel.
- Server emits multiple events for one command.
- Server emits independent status events when client sends no new commands.
- Both directions can finish at different times.
- Backpressure is preserved in both directions.
- Client cancel causes server to clean up watched sources.
- Individual command errors are converted into events if the contract permits.
- Session errors end the channel and client recovers by cursor/commandId.
- Interleaved events are still correlated accurately by ID.

## 14. Common design mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Client receives only one response | Server returns Mono instead of Flux or source completes early | Return Flux and check publisher lifecycle |
| Server receives only one command | Client passes a single object instead of a Publisher into data | Use data(commands) with Flux |
| No status received when client stops sending | Response is generated only from input commands | Merge an independent status stream if business logic requires |
| Events arrive out of order | Used flatMap or merge while assuming order | Use concatMap or sequence/correlation |
| Channel never closes | One of the two publishers does not complete | Define completion or cancellation conditions |
| Resources remain held after client leaves | Source does not clean up on cancel | Use doFinally/usingWhen and test |
| Commands lost under overload | Buffering/dropping inappropriate for commands | Limit demand, persist, or reject explicitly |
| Command executed twice after reconnect | Missing idempotency key | Use commandId and store processing results |
| Client mis-correlates responses | Assumed one command has only one response | Use commandId and eventId |

## 15. Workflow for designing a practical channel

When implementing device control or realtime conversation, determine:

1. Which fields belong in the request and response schemas?
2. Can one request produce multiple responses?
3. Are there server-initiated events independent of requests?
4. Under what conditions do both directions complete?
5. Who is permitted to cancel the channel and which resources need cleanup?
6. How does each direction handle demand and sources that do not support backpressure?
7. Do commands need serialization, sequence numbers, or idempotency keys?
8. Which errors affect only one command, and which terminate the whole session?
9. From where does the client recover after losing the connection?
10. At which points in the channel lifecycle are control permissions verified?

Request-channel helps two sides maintain a multi-message exchange session in both directions. When the contract clearly defines schemas, ordering, demand, completion, cancellation, and access control, this model fits realtime conversation, device control, and continuously interactive collaborative applications.

## Takeaways

- Request-channel opens an interaction with bidirectional request and response streams.
- Both directions have separate demand and completion conditions.
- Spring represents input as Flux<Request> and output as Flux<Response>.
- There is no rule that one command must correspond to exactly one event.
- Use concatMap to preserve order; use bounded flatMap for parallel processing and always carry correlation IDs.
- Completion of one direction does not necessarily close the remaining direction.
- CANCEL must lead to cleanup of sources and resources.
- Backpressure, idempotency, security, and recovery must be designed for the entire channel lifecycle.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Protocol: Request-Channel](https://github.com/rsocket/rsocket/blob/master/Protocol.md)
- [Spring Framework: RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Reactive Streams Specification](https://github.com/reactive-streams/reactive-streams-jvm)
