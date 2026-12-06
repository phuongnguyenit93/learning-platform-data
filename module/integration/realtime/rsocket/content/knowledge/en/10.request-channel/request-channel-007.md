# Coordinating an inbound command stream with an outbound result stream

In a realtime application, a client can continuously send commands to a server while needing to receive results, statuses, or processing progress. For example, a dashboard sends device control commands and simultaneously receives feedback for each command. If split into multiple request-response calls, the client has to manage many separate streams and correlate results itself. RSocket Request-Channel provides a bidirectional stream so both sides can send and receive data within the same interaction.

This lesson builds a coordination model between an inbound command stream and an outbound result stream. The focus is on how both sides independently regulate demand, correlate results back to original commands, handle ordering and errors, and manage the lifecycle of both stream halves.

## 1. What is Request-Channel?

Request-Channel is one of RSocket's four interaction models. The initiator opens a channel with a `REQUEST_CHANNEL` frame, sends the first payload, and declares initial demand for response data. Afterward, both requester and responder can continue emitting multiple payloads on the same stream.

The two data streams run in opposite directions:

- **Inbound stream:** the requester sends commands or data to the responder.
- **Outbound stream:** the responder sends results, statuses, or related events back to the requester.

```text
Requester / Client                         Responder / Server
       |                                          |
       |--- REQUEST_CHANNEL (first command) ----->|
       |                                          |
       |--- PAYLOAD (next command) -------------->|
       |<-- PAYLOAD (result / progress) ----------|
       |--- PAYLOAD (next command) -------------->|
       |<-- PAYLOAD (result / progress) ----------|
       |<-- PAYLOAD (final result) ---------------|
       |                                          |
       |--- COMPLETE (no more commands) --------->|
       |<-- COMPLETE (no more results) -----------|
```

A channel can fit scenarios such as:

- A client sends multiple control commands and receives corresponding execution statuses.
- An application streams continuous input data while the server returns realtime analysis results.
- A client submits questions or tasks into a session and receives progress events, warnings, and final results.
- Two services exchange continuous messages within the same interaction instead of creating an independent request per message.

Request-Channel differs from request-response in that each side can emit multiple payloads. It also differs from request-stream: request-stream has only one side emitting a response sequence, whereas request-channel lets both sides emit sequences of data.

## 2. Both demand directions are regulated independently

Request-Channel is not a shared queue that both sides read from. Each side has its own publisher and must adhere to the demand sent back by its peer.

- When the client wants more results from the server, it sends `REQUEST_N` to the server.
- When the server wants more commands from the client, it sends `REQUEST_N` to the client.
- Each side emits only up to the demand limit granted by its peer.

The first `REQUEST_CHANNEL` frame contains the channel-opening payload and the `initial request N` value. This value represents the initial number of outbound payloads the requester is ready to receive from the responder. Afterward, the requester can request more results with subsequent `REQUEST_N` frames. In the reverse direction, the responder requests more commands from the requester's publisher through demand in that direction.

Bidirectional demand diagram:

```mermaid
sequenceDiagram
    participant C as Client requester
    participant S as Server responder
    C->>S: REQUEST_CHANNEL (first payload, initial N)
    Note over C: N is demand for receiving results from server
    C->>S: REQUEST_N (more results needed)
    S->>C: REQUEST_N (request more inbound commands)
    C->>S: PAYLOAD (next command)
    S->>C: PAYLOAD (result)
    C->>S: PAYLOAD (next command)
    S->>C: PAYLOAD (result)
```

Remember that `REQUEST_N` is always sent from the side wanting more data to the side emitting data. Therefore, the two directions can operate at different paces: the client may send commands fast while the server processes results slowly, or the server may emit many result events while the client processes slowly.

Backpressure bounds the number of payloads requested. It does not automatically decide the business policy when one side is overloaded. The application still needs buffer, concurrency, and processing-time limits.

## 3. Designing messages to correlate commands with results

Within a channel, the ordering of the two streams does not necessarily form one-to-one pairs. A command may generate multiple progress events, a result may arrive after other commands, or the server may emit general events not tied to a single command. Therefore, messages should carry correlation identifiers.

Java model example:

```java
public record DeviceCommand(
        String commandId,
        String deviceId,
        String action,
        String argument,
        long issuedAtEpochMs
) {}

public record CommandEvent(
        String commandId,
        String deviceId,
        String eventType,
        String detail,
        long sequence,
        long occurredAtEpochMs
) {}
```

Meaning of key fields:

| Field | Role |
| --- | --- |
| `commandId` | Correlates an event with the command that produced it |
| `deviceId` | Identifies the target device and verifies access permissions |
| `action` | Operation type, such as `SET_TEMPERATURE` or `RESTART` |
| `eventType` | Distinguishes `ACCEPTED`, `PROGRESS`, `COMPLETED`, or `FAILED` |
| `sequence` | Orders events within a command or device scope by convention |
| `occurredAtEpochMs` | Timestamp when the server created the event |

One command can produce multiple events:

```text
commandId = cmd-1001
    ACCEPTED   sequence=1
    PROGRESS   sequence=2
    PROGRESS   sequence=3
    COMPLETED  sequence=4
```

Do not match results by assuming the first payload on the outbound stream corresponds to the first payload on the inbound stream. Use `commandId` and sequence rules. If the server can process concurrently, events from multiple commands can interleave.

## 4. Building a Request-Channel handler in Spring RSocket

In Spring, a request-channel handler typically accepts `Flux<T>` as its input parameter and returns `Flux<R>` as the response stream. The following example receives device control commands and returns corresponding events:

```java
@Controller
public class DeviceChannelController {

    private final DeviceCommandService commandService;

    public DeviceChannelController(DeviceCommandService commandService) {
        this.commandService = commandService;
    }

    @MessageMapping("devices.control")
    public Flux<CommandEvent> control(Flux<DeviceCommand> commands) {
        return commands.concatMap(command ->
                commandService.execute(command)
        );
    }
}
```

`commands` is the publisher receiving payloads emitted by the client. The return value is the publisher emitting `CommandEvent` items to the client. When the client completes the command stream, the server can still emit remaining results for commands already received and in flight before completing the output stream.

Example service returning a single final event:

```java
public Mono<CommandEvent> execute(DeviceCommand command) {
    return deviceClient.apply(command)
            .thenReturn(new CommandEvent(
                    command.commandId(),
                    command.deviceId(),
                    "COMPLETED",
                    "Command applied",
                    1,
                    System.currentTimeMillis()
            ));
}
```

In a real system, the service might emit multiple events per command, such as `ACCEPTED`, multiple `PROGRESS` events, and `COMPLETED`. In that case, it can return `Flux<CommandEvent>` per command and chain them using `concatMap` or an appropriate operator.

Do not collect all `commands` with `collectList()` if the goal is realtime processing. That forces the server to wait for input completion before processing the list, increasing latency and potentially consuming large amounts of memory. Process element-by-element and keep the pipeline reactive end-to-end.

## 5. Opening a Request-Channel from the client

The client supplies the command publisher to `.data(...)` and receives the event publisher via `.retrieveFlux(...)`:

```java
Flux<DeviceCommand> commands = commandSource;

Flux<CommandEvent> events = requester
        .route("devices.control")
        .data(commands)
        .retrieveFlux(CommandEvent.class);
```

`commandSource` can be a `Flux` from a UI queue, sensor data, or another event source. The client needs to subscribe to `events` or chain it into a consuming pipeline so the channel actually executes:

```java
events.subscribe(
        event -> eventHandler.handle(event),
        error -> log.error("Device channel failed", error),
        () -> log.info("Device channel completed")
);
```

In real applications, return the publisher to the caller or manage the subscription through component lifecycle rather than creating ad-hoc subscriptions arbitrarily. Each subscription to a publisher creates a new channel and may re-subscribe to the `commands` source; if the source is a hot publisher, events emitted before the subscription is established may be missed.

To manage a channel as a session, keep the subscription scoped to the proper lifecycle: open when the device or user starts the session, cancel on leave, and handle reconnects with a clear policy.

## 6. Coordinating sequential and parallel processing

Operator choice on the server affects event ordering, throughput, and resources.

### 6.1. concatMap: sequential processing

```java
@MessageMapping("devices.control")
public Flux<CommandEvent> control(Flux<DeviceCommand> commands) {
    return commands.concatMap(commandService::execute);
}
```

`concatMap` waits for the current command's processing publisher to complete before moving to the next command. This preserves processing order easily and is suitable when commands mutate the same device or have state dependencies.

### 6.2. flatMap: parallel processing

```java
@MessageMapping("devices.control")
public Flux<CommandEvent> control(Flux<DeviceCommand> commands) {
    return commands.flatMap(commandService::execute, 8);
}
```

`flatMap` allows processing multiple commands concurrently with a concurrency limit. Results may interleave and finish out of input order. This is appropriate when commands are independent and higher throughput is needed.

If you need parallel execution while emitting results in source order, consider `flatMapSequential`. That operator may still need to buffer results of tasks that finish early while waiting for earlier tasks; choose bounded concurrency and prefetch.

Do not use parallel execution for state-dependent commands without synchronization by `deviceId` or partition. For instance, two commands `SET_MODE` and `RESTART` on the same device may need sequential processing, whereas commands on two different devices can run in parallel.

## 7. Business errors and channel-level errors

Distinguish between an error in a single command and an error making the entire channel unable to continue.

**Business error of a single command:** device offline, parameter out of range, or command forbidden. If the client still needs to receive results for other commands, convert that error into a `CommandEvent` with status `FAILED`:

```java
public Flux<CommandEvent> control(Flux<DeviceCommand> commands) {
    return commands.concatMap(command ->
            commandService.execute(command)
                    .onErrorResume(error -> Mono.just(
                            new CommandEvent(
                                    command.commandId(),
                                    command.deviceId(),
                                    "FAILED",
                                    safeMessage(error),
                                    1,
                                    System.currentTimeMillis()
                            )
                    ))
    );
}
```

This is an example for a service emitting one final event per command. If the service emits multiple events, `onErrorResume` can be placed on each inner `Flux` to emit an error event and then continue with the next command.

**Channel-level error:** connection closed, protocol error, codec failure, or unrecoverable pipeline failure. When the publisher returns a terminal error, the stream ends and the client must handle the error at the channel level. Do not convert every error into a `FAILED` event if the error means the channel is no longer safe to continue.

Do not include stack traces, tokens, credentials, or sensitive internal data in `detail` returned to the client. Log technical details in server logs with a correlation ID, while emitting only safe error codes and messages in the event.

## 8. Independent completion of the two stream halves

Request-Channel has two payload directions and each direction can end independently:

- The client completes the command stream by finishing the input publisher. The server receives no more new commands, yet can continue emitting events for commands already received.
- The server completes the result publisher when there are no more events to send. That does not necessarily mean the client's command publisher has completed.
- Once both directions have completed, the channel ends normally.
- Cancelling the stream or a terminal error can terminate the entire interaction; the application must clean up resources on both sides.

Example where the client sends a finite batch of commands and then waits for final results:

```java
Flux<DeviceCommand> batch = Flux.just(
        command1,
        command2,
        command3
);

Flux<CommandEvent> events = requester
        .route("devices.control")
        .data(batch)
        .retrieveFlux(CommandEvent.class);
```

When `batch` completes, the server knows there are no more commands. If the third command is still processing asynchronously, the server can still send `PROGRESS` or `COMPLETED` before closing the result direction.

With unbounded sources like a realtime control UI, a channel can stay open for a long time. Termination conditions, timeouts, keepalive monitoring, and cancellation handling are needed to avoid holding sessions, buffers, or device resources after the user has left.

## 9. Metadata and security for the channel

The channel route is typically passed via routing metadata. Beyond the route, the connection or individual payloads can carry metadata for authentication, tracing, and tenant context depending on application design.

Some principles:

- Authenticate the peer before allowing a channel to open or commands to execute.
- Check permissions per `deviceId` and per `action` type; do not trust a `deviceId` self-reported by the client.
- Limit concurrent channels per user, tenant, or device.
- Set size limits on commands and events, and validate data before forwarding to devices.
- Use TLS when protecting data in transit is required.
- Propagate correlation IDs across logs and tracing; avoid logging sensitive payloads.
- For long-lived channels, refresh or revoke permissions when sessions expire, accounts are locked, or devices lose access.

## 10. Testing coordination of inbound and outbound streams

Do not only test whether one command produces one event. Test backpressure, ordering, completion, and errors in both directions.

| Scenario | What to verify |
| --- | --- |
| One command, one result | Event has the right `commandId` and expected content |
| One command, multiple events | `ACCEPTED`, `PROGRESS`, `COMPLETED` events are emitted per contract |
| Multiple commands | Results are correlated by ID even when events interleave |
| `concatMap` | Commands are processed sequentially in input order |
| `flatMap` | Concurrency is bounded; results can complete out of order |
| Slow client sending | Server does not read beyond inbound demand |
| Slow client receiving | Server does not emit beyond outbound demand |
| Client completes input | Server still emits remaining results for received commands |
| Single command business error | `FAILED` event is emitted and other commands continue if policy permits |
| Channel-level error or cancel | Both sides stop and release resources properly |

Simple test example for a service with one result per command:

```java
StepVerifier.create(
        commandService.execute(new DeviceCommand(
                "cmd-1001", "device-01", "RESTART", "", 1_795_348_800_000L
        ))
)
.assertNext(event -> {
    assertThat(event.commandId()).isEqualTo("cmd-1001");
    assertThat(event.eventType()).isEqualTo("COMPLETED");
})
.verifyComplete();
```

For end-to-end channel tests, start an RSocket server, open a channel with a client publisher, send multiple commands, and assert outbound events. Use `StepVerifier` to control demand and verify signals; use finite deadlines for asynchronous tests. Avoid fixed `Thread.sleep` calls because they do not prove the relationship between demand and signals.

## 11. When to use Request-Channel?

Request-Channel fits when a single interaction session requires both sides to continuously emit data and each side needs to regulate its own speed. For example, the client sends commands while the server emits progress, results, or alerts.

Consider another interaction model when:

- One request needs only one result: use request-response.
- The client sends one event and needs no data back: use fire-and-forget.
- The client sends a single request and only receives a server-initiated response stream: request-stream may be simpler.
- Data must survive disconnections durably: combine the channel with a durable queue/outbox or broker; the channel itself is not a storage layer.

## 12. Implementation checklist

- [ ] Client sends command publisher via `.data(commands)` and receives event publisher via `.retrieveFlux(...)`.
- [ ] Server receives `Flux<Command>` and returns `Flux<Event>` on the corresponding route.
- [ ] Both sides agree on codecs, data MIME type, and required metadata.
- [ ] Each command has a `commandId`; events carry the ID back for correlation.
- [ ] Choose `concatMap`, `flatMap`, or `flatMapSequential` based on ordering and concurrency requirements.
- [ ] Demand is bounded independently in both command and result directions.
- [ ] Business errors are represented as events if the channel should continue.
- [ ] Terminal errors, cancellation, and half-stream completion are handled properly.
- [ ] Timeouts, buffer limits, channel limits, and resource cleanup mechanisms are in place.
- [ ] Test ordering, backpressure, correlation, half-close, and errors.

When coordinating a command stream with a result stream, design the two publishers as two independent streams sharing a correlation context. Request-Channel provides bidirectional transport and backpressure in both directions; the application must still define IDs, ordering, error policies, and termination conditions so the exchange can operate reliably.
