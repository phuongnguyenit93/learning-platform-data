# Managing state and resources in a long-lived channel

Request-channel is an RSocket interaction model that allows two sides to exchange data across two concurrent streams within the same interaction: the requester sends a payload stream to the responder and the responder also returns a payload stream. This model suits sessions requiring continuous exchange, such as realtime collaboration rooms, device control sessions, state synchronization, or long-running interactive workflows.

Because a channel can live longer than a typical request, the application must manage state and resources bound to the channel. When a channel is opened, the server may register listeners, allocate buffers, or create a dedicated context. When one data direction completes, or the channel is cancelled, encounters an error, or loses its connection, these resources must be handled according to their lifecycle. Otherwise, the system may retain unused listeners and buffers, causing memory leaks or continuing work after the client has left.

## 1. Request-channel has two data streams

In request-channel, the requester sends an inbound stream and receives an outbound stream. The two streams operate independently in transmission direction:

~~~text
Requester (client)                         Responder (server)
       |                                           |
       |--- REQUEST_CHANNEL (initial payload) ---->|
       |                                           |
       |--- PAYLOAD (client item 2) -------------->|
       |<---------------- PAYLOAD (server item 1) -|
       |--- PAYLOAD (client item 3) -------------->|
       |<---------------- PAYLOAD (server item 2) -|
       |                                           |
       |--- PAYLOAD (COMPLETE) ------------------->|  Client stops sending
       |<---------------- PAYLOAD (server item 3) -|  Server can still return data
       |<---------------- PAYLOAD (COMPLETE) ------|  Server ends response direction
       |                                           |
~~~

Request-channel differs from request-stream in that the client can continue sending multiple elements after the initial request. It also differs from request-response because the response is not limited to a single value.

An important aspect is that the two directions can complete independently. When the client signals completion of its sending direction, the server can continue emitting responses if business design requires it. Likewise, the server can complete the response direction while the client still sends data. Only cancelling the entire channel or a stream-level error terminates the shared interaction.

## 2. Distinguishing channel state from connection state

One RSocket connection can carry many channels at the same time. Therefore, the state of a single channel must not be treated as the state of the entire connection.

| Scope | Example states | Meaning |
| --- | --- | --- |
| Connection/session | CONNECTING, READY, CLOSING, CLOSED | Capability of the RSocket session to open and serve streams. |
| Channel | OPENING, ACTIVE, INPUT_COMPLETED, OUTPUT_COMPLETED, TERMINATED | Lifecycle of a specific request-channel interaction. |
| Channel resources | ALLOCATED, IN_USE, RELEASING, RELEASED | State of the context, listeners, buffers, or resources owned by the channel. |

For example, a client can open three channels: a document collaboration channel, a device control channel, and a data synchronization channel. If the device control channel fails, the remaining two channels can still operate on the same connection.

Each channel should have its own application-layer identifier if tracking, logging, or resource management is needed. The protocol stream ID is useful within the scope of a connection, but it should not be used as a durable business identifier across reconnects.

## 3. State model for a long-lived channel

An application-layer state machine helps clearly define when resources are created, used, and released:

~~~text
          open request-channel
                   |
                   v
                OPENING
                   |
          handler accepted input
                   |
                   v
                 ACTIVE
                /      \
               /        \
     input completes   output completes
             |               |
             v               v
      INPUT_COMPLETED   OUTPUT_COMPLETED
             \               /
              \             /
               \           /
             both directions end
                     |
                     v
                 TERMINATED

ACTIVE / INPUT_COMPLETED / OUTPUT_COMPLETED
                     |
          cancel, stream error,
          connection loss or timeout
                     |
                     v
                 TERMINATED
                     |
                     v
              RELEASE RESOURCES
~~~

This is an application-layer management model, not a mandatory list of states in RSocket Java. Applications can use a simpler enum as long as they distinguish an active channel, one direction completed, and the entire channel terminated.

States to understand:

- **OPENING:** client sends the initial request-channel; server authenticates, checks the route, and initializes the context.
- **ACTIVE:** both directions can send and receive elements.
- **INPUT_COMPLETED:** requester has completed its sending direction; responder can process already received data and continue emitting results.
- **OUTPUT_COMPLETED:** responder has completed its response direction; requester may still be sending if the protocol and application contract permit.
- **TERMINATED:** channel ends due to both directions completing, cancellation, error, or connection closure.
- **RELEASED:** resources bound to the channel have been released.

Do not equate single-direction completion with the channel being TERMINATED. If context is released as soon as inbound completes while the server is still emitting events, response data may access already-closed resources.

## 4. Which resources need to be managed per channel?

A long-lived channel can own many kinds of resources:

| Resource | Example | When the channel ends |
| --- | --- | --- |
| Channel context | User, tenant, collaboration session state | Remove from registry and release references. |
| Source subscriptions | Listeners from event bus, topic broker, or device | Cancel subscription so no more events arrive. |
| Buffers/queues | Queues of pending commands and events to send | Drain or discard per policy, then free memory. |
| Timers/heartbeats | Idle-check tasks or heartbeat schedules | Cancel timers and periodic tasks. |
| I/O resources | Cursors, file handles, auxiliary sockets, or downstream sessions | Close via the corresponding API. |
| Counters and quotas | Active channel count for user or tenant | Decrement counter exactly once. |

Not every resource belongs to a channel. Connection pools, shared schedulers, message broker clients, or application-wide caches typically have longer lifecycles. A channel should only hold its own subscriptions or handles that it created; when the channel ends, shared resources of other channels must not be closed.

Clear ownership rules prevent two opposite bugs: leaks from failing to release dedicated resources, and disrupting other channels by mistakenly closing shared resources.

## 5. Creating and releasing context with the Publisher lifecycle

With Reactor, the safe approach is to create the context when the Publisher is subscribed and attach cleanup to the terminal signal of the returned Publisher. <code>doFinally</code> is invoked when the stream completes, errors, or is cancelled:

~~~java
@MessageMapping("collaboration.open")
public Flux<ChannelOutput> open(Flux<ChannelInput> inbound) {
    return Flux.defer(() -> {
        ChannelContext context = channelRegistry.open();

        Flux<ChannelOutput> commandReplies =
            inbound.concatMap(context::handle);

        Flux<ChannelOutput> serverEvents =
            context.events();

        return Flux.merge(commandReplies, serverEvents)
            .doFinally(signal -> {
                context.close();
                channelRegistry.remove(context.id());
                log.info(
                    "Channel {} terminated: {}",
                    context.id(),
                    signal
                );
            });
    });
}
~~~

This example illustrates a channel receiving commands from the client while emitting events from the server. <code>Flux.defer</code> creates a context for each subscription. <code>concatMap</code> processes commands sequentially to prevent multiple concurrent commands from mutating the same state. <code>Flux.merge</code> combines command replies with server-initiated events.

<code>merge</code> can interleave elements from the two sources; ordering across the two sources is not guaranteed. Ordering within each individual source is still preserved. If business logic requires a total order, attach sequence numbers or feed both commands and events into a sequential coordinator rather than relying on incidental merge ordering.

The <code>context.close()</code> method must be idempotent: calling it multiple times must remain safe. This is important because cleanup can be triggered by competing shutdown paths or concurrent errors. The registry must also check the context identifier before removing so it does not accidentally remove a newer context.

For resources requiring asynchronous closure, <code>usingWhen</code> can attach cleanup to all three branches—completion, error, and cancellation:

~~~java
return Flux.usingWhen(
    channelRegistry.openAsync(),
    context -> buildChannelOutput(inbound, context),
    ChannelContext::closeAsync,
    (context, error) -> context.closeAsync(),
    ChannelContext::closeAsync
);
~~~

This pattern is suitable when closing a resource returns a Publisher, such as closing a downstream session or recording final state via an asynchronous API. Ensure cleanup has a timeout and cleanup errors are logged; never let resource release hang indefinitely.

## 6. Server-side implementation with Spring Boot

Spring RSocket maps a request-channel to a method accepting an input Publisher and returning an output Publisher. In Reactor, the two types are typically <code>Flux&lt;ClientMessage&gt;</code> and <code>Flux&lt;ServerMessage&gt;</code>.

Example of a collaboration channel:

~~~java
@Controller
public class CollaborationController {

    private final CollaborationService collaborationService;

    public CollaborationController(
            CollaborationService collaborationService) {
        this.collaborationService = collaborationService;
    }

    @MessageMapping("room.join")
    public Flux<RoomEvent> join(Flux<RoomCommand> commands) {
        return Flux.defer(() -> {
            RoomChannel channel = collaborationService.openChannel();

            Flux<RoomEvent> commandResults =
                commands.concatMap(channel::handle);

            Flux<RoomEvent> broadcasts =
                channel.broadcasts();

            return Flux.merge(commandResults, broadcasts)
                .doFinally(signal -> channel.close());
        });
    }
}
~~~

The client sends commands such as joining a room, editing a document, or leaving the room. The server can return results for each command while concurrently emitting broadcasts from other participants.

This example only illustrates the processing structure. In a real application, the channel must be bound to the authenticated principal, room ID, tenant, and verified access permissions. Never create contexts or register broadcasts before verifying that the client has permission to join the room.

### Choosing how to handle concurrent commands

<code>concatMap</code> processes each command in order, suitable when commands update the same state machine. If each command is independent and the service is safe to run in parallel, <code>flatMap</code> with bounded concurrency can be used:

~~~java
Flux<RoomEvent> results =
    commands.flatMap(channel::handle, 8);
~~~

Do not use unbounded concurrency for a long-lived channel. A client may send commands faster than processing speed; bounding concurrency and buffers helps protect resources. When business order must be preserved, prefer sequential processing or use sequence numbers to detect out-of-order commands.

## 7. Opening a channel and sending data from the client

With Spring <code>RSocketRequester</code>, the client specifies a route, supplies the input Publisher, and receives the response Publisher via <code>retrieveFlux</code>:

~~~java
Flux<RoomCommand> commands = commandSource();

Flux<RoomEvent> events = requester
    .route("room.join")
    .data(commands)
    .retrieveFlux(RoomEvent.class);

Disposable channel = events.subscribe(
    event -> render(event),
    error -> log.error("Room channel failed", error),
    () -> log.info("Room channel completed")
);
~~~

The input Publisher and output Subscriber operate concurrently. The client can send new commands while receiving broadcasts from the server.

Request-channel needs an initial payload to open the interaction. If the input Publisher completes without emitting any elements, the client has no initial payload to send `REQUEST_CHANNEL`. If the application needs to open the channel before any commands exist, send an explicit initialization message such as <code>JoinRoom</code> or <code>OpenSession</code> before sending subsequent messages.

When the user leaves the room or closes the screen, the client cancels the channel subscription:

~~~java
channel.dispose();
~~~

Cancellation ends the interaction and must propagate to the server so the server stops broadcasts, cancels listeners, and releases the context. The client should keep a handle per channel; do not share one Disposable across multiple rooms or sessions.

## 8. Managing independent bidirectional completion

Within a channel, each side can stop sending its data without necessarily terminating the other side right away. This is often called half-close from a bidirectional streaming perspective.

For example, the client finishes sending a batch of commands yet still waits for the server to return processing results. The client completes the input direction; the server keeps emitting remaining results before completing the output direction. Another example is the server finishing sending an initial snapshot while the client continues sending changes.

When designing the state machine, clearly decide:

- When input completes, does the server continue emitting proactive events?
- When output completes, does the server still accept new commands?
- What conditions cause the entire channel to terminate?
- Who owns the context until the final moment?
- If one direction goes silent for a long time, is that normal or a timeout?

If the server needs to keep the channel active after input completes, the output Publisher must still have an active source and the context must be retained until output ends or is cancelled. If business logic requires both directions to end together, the application must coordinate the closing condition explicitly rather than assuming the framework automatically closes both directions when one Publisher completes.

## 9. Backpressure and resource limits

Both directions of request-channel have separate demand. The client regulates how many response elements it receives from the server; the server likewise consumes the command stream from the client according to the server-side Publisher's demand. Therefore, the application must consider backpressure in both directions.

Backpressure does not automatically limit how many channels a user can open. A client could still open thousands of channels, each holding listeners and buffers. Add application-layer limits:

- Concurrent channels per connection, user, or tenant.
- Maximum payload and metadata sizes.
- Pending commands per channel.
- Buffer size for unsent events.
- Concurrency of asynchronous operations.
- Maximum lifetime and idle duration if business rules impose limits.

If events represent latest state, multiple changes can be coalesced into one snapshot. If events are commands or audit records that must be preserved, use bounded queues and rejection or durable storage policies on overload. Do not silently drop critical data.

Useful metrics include open channel count, channel age, source subscription count, queue size, cancel count, channels ended by error, and cleanup duration.

## 10. Timeouts, heartbeats, and quiet channels

A long-lived channel can have periods with no data emitted. That does not necessarily mean the connection is broken. A collaboration room with no active editors may be quiet for minutes; a device control channel may require more frequent heartbeats.

Distinguish between:

| Mechanism | Scope | Meaning |
| --- | --- | --- |
| RSocket KEEPALIVE | Connection/session | Detects that peer or network path has not exchanged frames within the allowed interval. |
| Channel heartbeat | Single channel | Confirms the channel or application on both ends is still participating in the business session. |
| Idle timeout | Single channel or user | Closes the channel after inactivity per product policy. |
| Operation timeout | Single command | Limits processing duration for a specific operation inside the channel. |

Do not apply a short <code>timeout</code> to the entire channel if the event source can legitimately be silent. You can set per-command timeouts, use dedicated heartbeats, or check idleness based on business activity. When an idle timeout terminates a channel, it must go through the same cleanup path as cancellation and errors.

## 11. Error handling and recovery

Errors in a channel can originate from invalid commands, access denied, broadcast source errors, downstream timeouts, or lost connections. When a stream-level error ends the channel, resources bound to the channel must be released.

If one command fails while the channel can still continue, recover from the error at command scope. Example:

~~~java
Flux<RoomEvent> commandResults =
    commands.concatMap(command ->
        channel.handle(command)
            .onErrorResume(error ->
                Mono.just(RoomEvent.commandRejected(
                    command.id(),
                    safeErrorCode(error)
                ))
            )
    );
~~~

In this example, a single command error is turned into a rejection event so subsequent commands can still be processed. Do this only for errors that can be isolated to a single command. State corruption, loss of access rights, security violations, or shared source failures may require terminating the entire channel.

When a connection is lost, channels on that connection can terminate. Reconnect creates a new session and does not automatically restore old state or subscriptions. If a business session needs to continue, the client should send an application-level channel ID or resume token along with the last confirmed sequence number. The server must verify ownership and session expiration before restoring.

RSocket Resume is a protocol-level extension that helps continue frame transmission when both sides support it and still retain the required state. It does not replace business checkpoints, idempotency, or deduplication. A command already processed whose response did not reach the client may be resent after reconnect; use a command ID or idempotency key if the operation has side effects.

## 12. Security and channel ownership

A long-lived channel retains context longer than a single request. Therefore, verify identity and permissions as soon as the channel opens, then enforce policies on every command and event.

- Bind the channel to the authenticated principal, tenant, and verified resource.
- Check permissions for each command type, not just initial channel join permissions if permissions can change.
- Never trust a client-declared channel ID or tenant ID without verification.
- Limit channel counts and resources per user/tenant to prevent mass channel opening.
- Do not write tokens or sensitive payloads into logs.
- When a principal has permissions revoked or a login session expires, close the channel and release associated listeners.

If a channel broadcasts to multiple users, each user should only receive events they are authorized to view. Permission filtering must happen at the event distribution layer or inside a tenant-aware service, never relying on the client to filter data after receiving it.

## 13. Testing lifecycle and cleanup

Channel tests must verify both bidirectional data and timely resource release. A test that only checks response elements can miss listeners still running after cancellation.

Publisher cleanup can be tested with <code>StepVerifier</code>:

~~~java
AtomicBoolean cleaned = new AtomicBoolean();

Flux<Integer> channelOutput = Flux.<Integer>never()
    .doFinally(signal -> cleaned.set(true));

StepVerifier.create(channelOutput)
    .thenCancel()
    .verify();

assertTrue(cleaned.get());
~~~

In RSocket integration tests, verify:

1. Client sends multiple commands and receives multiple events on the same channel.
2. Client completes sending direction yet server still emits remaining responses if the contract allows.
3. Server completes response direction according to defined policy.
4. Client cancels and server stops listeners, timers, buffers, and subscriptions.
5. A single command error is isolated or terminates the channel per policy.
6. Connection loss ends the channel and invokes cleanup.
7. Multiple concurrent channels do not mistakenly share contexts or Disposables.
8. Cleanup takes effect exactly once even when multiple termination paths race.
9. Channel, queue, and payload limits are enforced under increasing load.
10. Reconnect restores the channel from a checkpoint without replaying unintended side effects.

Test completion, error, and cancellation alike. In Reactor, <code>doFinally</code> is useful for observing all three branches; <code>doOnCancel</code> runs only when the subscription is cancelled.

## 14. Common mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Listener keeps running after client leaves channel | Cleanup not tied to cancellation or manually subscribed inside service. | Return Publisher to framework and cancel source subscription when channel ends. |
| Channel closes as soon as input completes | Application mistakes single-direction completion for full channel termination. | Model bidirectional state and clean up only when the entire channel ends. |
| Events arrive out of order | Used parallel processing or merged multiple sources without sequences. | Use concatMap, sequence numbers, or a sequential coordinator. |
| Memory grows with channel count | Unbounded buffers or channels without quotas. | Limit queues, channel counts, channel lifetime, and overload policies. |
| Closing one channel breaks other channels | Closed shared resources instead of dedicated resources. | Define ownership and release only handles owned by the channel. |
| Channel times out with no events | Timeout applied to entire stream even though silence is valid. | Use heartbeats or business-driven idle policies. |
| Commands processed twice after reconnect | Missing command ID or business checkpoint. | Use idempotency keys, sequence numbers, and deduplication. |

## 15. Takeaways

- Request-channel exchanges two streams: requester sends multiple elements and responder also returns multiple elements.
- Both directions can complete independently; completing input does not necessarily end output.
- Channel state must be separated from connection state and other channels on the same connection.
- Dedicated resources such as listeners, timers, buffers, and context must be tied to the Publisher lifecycle and released on complete, error, or cancel.
- Use <code>Flux.defer</code>, <code>doFinally</code>, or <code>usingWhen</code> to manage resource creation and cleanup.
- Backpressure exists in both directions, yet applications still need quotas, bounded buffers, timeouts, and concurrency limits.
- Reconnect does not automatically restore business state; use channel IDs, checkpoints, sequence numbers, and idempotency when safe continuation is needed.
- Test bidirectional data, half-close, cancellation, errors, connection loss, and resource cleanup.
