# Blast radius of errors and cancellation on a bidirectional channel

Request-channel is an RSocket interaction model that allows a requester to send a stream of payloads while simultaneously receiving a stream of payloads from a responder. Both data directions can progress independently within the same interaction. Therefore, when one side completes, raises an error, or is cancelled, you must determine the exact blast radius: whether only one data direction stops, the entire channel terminates, or the entire RSocket connection closes.

In the `INTEGRATION_REALTIME_RSOCKET` module, Java clients and servers typically use Spring Boot and Reactor to build realtime sessions over TCP or WebSocket. Properly understanding the request-channel lifecycle helps applications avoid mistakenly closing streams that are still needed, release subscriptions and resources at the right time, and handle retries without repeating business commands.

## 1. Request-channel has two data directions

A request-channel starts when the requester sends a `REQUEST_CHANNEL` frame. The first payload can contain data and metadata such as a route. Afterward, the requester can continue sending input payloads; the responder can emit output payloads while still receiving input data.

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_CHANNEL (first payload)
    C->>S: PAYLOAD command 2
    S-->>C: PAYLOAD status 1
    C->>S: PAYLOAD command 3
    S-->>C: PAYLOAD status 2
    S-->>C: PAYLOAD status 3
```

You can view a channel as consisting of two data streams:

- **Requester → Responder:** commands, data samples, or events sent by the client.
- **Responder → Requester:** statuses, processing results, or events emitted back by the server.

Both directions have separate flow control. The requester requests the number of response payloads it is ready to receive, and the responder must honor that demand. The responder also requests the number of request payloads it is ready to receive, and the requester must honor this demand when sending commands. Both sides can send and receive concurrently, so there is no single total order between an outbound payload and an inbound payload.

A key aspect of request-channel is that the two directions can complete independently. Completing the command stream does not necessarily force the status stream to end immediately. Similarly, the responder can stop emitting statuses while continuing to receive commands, if the application and interaction still allow it.

## 2. Distinguishing single-direction completion from closing the whole channel

In RSocket, a `PAYLOAD` frame can carry the `COMPLETE` flag to signal that the sender has finished emitting payloads in that direction. This is the normal way to close a single data direction. The other side can continue operating within the channel.

For example, the client finishes sending a list of commands yet still wants to receive processing results being emitted by the server:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Responder
    C->>S: REQUEST_CHANNEL + command 1
    C->>S: PAYLOAD command 2
    C->>S: PAYLOAD COMPLETE (closes sending direction)
    S-->>C: PAYLOAD result 1
    S-->>C: PAYLOAD result 2
    S-->>C: PAYLOAD COMPLETE (closes reply direction)
```

In this example, the requester completes the sending direction first. The responder still emits the remaining results before completing the reply direction. The channel ends normally once both directions have completed according to their respective lifecycles.

Common scenarios:

| Event | Blast radius |
| --- | --- |
| Requester completes input publisher | Stops sending additional request payloads; responder can still emit remaining responses. |
| Responder completes output publisher | Stops emitting response payloads; request direction can still continue being consumed. |
| One side emits a protocol error on the stream | Entire channel interaction ends with an error; no further payloads are exchanged on that stream. |
| Requester cancels response subscription and cancels channel | Channel is cancelled; sending requests and work tied to the interaction should stop per cancellation. |
| RSocket connection closes | All streams on that connection are affected. |

Do not equate `onComplete` of a publisher with closing the socket. `onComplete` only signals that the publisher's data source has ended. Closing the entire connection is a connection-scoped event.

## 3. An error in one direction can terminate the entire channel

Normal completion can close each direction separately, yet an RSocket interaction error is a stream-terminating signal. When one side sends an `ERROR` frame for the channel stream, that interaction ends; neither side continues sending payloads on the errored channel.

For example, the server receives the third command but cannot verify permission to execute it. If the error is raised as a stream error, the client receives an error for the channel and cannot expect to keep receiving statuses on the same channel as if only one command had failed:

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_CHANNEL + command 1
    S-->>C: PAYLOAD status 1
    C->>S: PAYLOAD command 2
    S-->>C: PAYLOAD status 2
    C->>S: PAYLOAD command 3
    S-->>C: ERROR (channel stream)
    Note over C,S: Channel interaction terminates due to error
```

This has a design consequence: if individual commands can fail independently while the channel must continue, do not turn every business error of a command into a terminal error of the output publisher. Instead, model the error as a business outcome inside a payload—for example, a `CommandResult` with status `REJECTED`, `INVALID`, or `FAILED`—and continue receiving subsequent commands if policy permits.

Conversely, errors that make the entire session unsafe to continue—such as invalid protocol state, inconsistent channel state, or severe infrastructure failures—may need to terminate the stream with an error.

### Business errors and stream errors

| Error type | Example | Appropriate representation |
| --- | --- | --- |
| Single-command error | Command references a non-existent device. | Emit a failed `CommandResult` in the response stream; keep the channel alive if it can continue. |
| Session-wide authn/authz error | Expired credential or revoked principal. | May terminate the channel and require re-authentication or a new session. |
| Protocol error | Malformed payload or stream contract violation. | Terminate the stream with an appropriate error. |
| Connection error | TCP/WebSocket disconnected. | Streams on the connection terminate; client handles reconnect per policy. |

Do not send stack traces, internal details, or secrets in error payloads. Use stable business error codes, messages appropriate for the client, and a correlation ID to look up server logs.

## 4. CANCEL and the cancellation scope of request-channel

`CANCEL` is the signal to cancel an active RSocket interaction. With request-channel, when the requester decides it no longer needs results and cancels the channel, a `CANCEL` frame tells the responder to stop that interaction. Cancelling the response subscription on the client is typically the key signal leading to cancellation of the entire channel, including the request publisher supplying input payloads.

For example, the user navigates away from the device control screen. The client cancels the subscription receiving statuses; the channel no longer serves any purpose, so the command publisher must also be cancelled:

```mermaid
sequenceDiagram
    participant UI as UI
    participant C as RSocket requester
    participant S as RSocket responder
    UI->>C: Cancel response subscription
    C->>S: CANCEL (channel stream)
    Note over C,S: Stop interaction and publishers bound to the channel
    C--xS: Stop sending commands
    S--xC: Stop sending statuses
```

Cancellation is not a business message reporting that a command failed. It expresses that the requesting side no longer wants to continue the interaction. If a write operation has already started on the server, cancelling the channel does not automatically roll back that operation. To guarantee atomicity, the application needs separate transactions or compensation mechanisms.

### Cancelling the entire channel vs. stopping a data source

In Reactor code, distinguish between:

- Input publisher completes normally: closes the request sending direction while still allowing responses to be received.
- Input publisher errors: the error can terminate the channel interaction with an error.
- Response subscriber is cancelled: the client is no longer consuming responses; the adapter can cancel the entire channel interaction and the upstream request publisher.
- Connection is disposed: all interactions bound to the connection are affected.

If you only want to stop generating new commands while still receiving remaining statuses, complete the input publisher normally. Do not cancel the response subscription if you still need to receive pending results.

## 5. Modeling business outcomes so the channel can continue

A device-control channel can receive many commands. One invalid command does not necessarily have to terminate the whole session. A unified result type can be used:

```java
public record DeviceCommand(
    String commandId,
    String deviceId,
    String action
) {}

public record CommandResult(
    String commandId,
    boolean accepted,
    String code,
    String message
) {}
```

The server processes each command and turns business errors into results:

```java
Flux<CommandResult> handleCommands(Flux<DeviceCommand> commands) {
    return commands.concatMap(command ->
        deviceService.apply(command)
            .map(result -> new CommandResult(
                command.commandId(), true, "OK", "Applied"
            ))
            .onErrorResume(error -> Mono.just(new CommandResult(
                command.commandId(), false, "COMMAND_FAILED", "Command was rejected"
            )))
    );
}
```

In this example, `concatMap` processes sequentially in command order. An error from one command is converted into a failed `CommandResult`, so the pipeline can continue with the next command. Limit error details returned to the client; detailed information is logged on the server using `commandId`.

If an error is a system failure making all subsequent commands unsafe to process, let the error propagate and terminate the channel. Turning every error into a fake success result hides system health issues.

## 6. Managing errors on client and server with Reactor

In Reactor, `onError` is a terminal signal of a publisher. When an error occurs in the input or output publisher of a request-channel, the RSocket adapter can terminate the interaction with that error. Use `onErrorResume` in the right place to convert a recoverable error into a fallback result; do not use it to mask connection errors or security failures.

For example, on the client, a transient error from the command source can be turned into an internal status event before ending the sending source:

```java
Flux<DeviceCommand> commands = commandSource
    .onErrorResume(error -> {
        log.warn("Command source stopped", error);
        return Flux.empty();
    });
```

Here the command publisher completes normally after the source error is handled. The client can continue receiving responses from the server as long as the response subscription remains active. This handling is only appropriate if stopping command transmission is acceptable behavior; if losing commands is a business error, emit a status signal or use a durable sending mechanism.

Do not place `onErrorComplete()` indiscriminately on a response stream. Turning a stream error into completion can make the UI think the channel ended normally when data was actually interrupted. Convert errors into explicit states or propagate errors to the caller.

## 7. Cancelling and releasing resources at the right scope

A request-channel can own many resources:

- Subscription to the command source on the client.
- Subscription to the status or event source on the server.
- Buffers holding pending payloads.
- Timers, application heartbeats, or timeout tasks.
- Listeners registered with a device or broker.
- Auth, trace, or session context bound to the channel.

When a channel is cancelled or terminates due to an error, resources specific to that channel must be released. Resources shared across a connection or across multiple channels must only be released when there are no remaining users or when the connection terminates.

A simple management pattern is attaching cleanup to the subscription lifecycle:

```java
Flux<DeviceStatus> statuses = statusSource
    .doOnCancel(() -> deviceSubscriptions.remove(channelId))
    .doFinally(signal -> releaseChannelResources(channelId));
```

`doOnCancel` runs only on cancellation. `doFinally` runs when the pipeline ends due to complete, error, or cancel. The `releaseChannelResources` function must be idempotent because multiple termination paths can request cleanup concurrently. In real applications, if cleanup is asynchronous, use an appropriate lifecycle mechanism to wait for resource closure to finish.

Do not release shared connection resources just because one channel is cancelled. For example, if one connection serves three channels, cancelling a telemetry monitoring channel must not close the socket or cancel the subscriptions of the other two channels.

## 8. Stream errors and connection errors have different scopes

RSocket multiplexes multiple streams over one connection. Therefore, distinguish errors bound to a channel stream from connection-level errors:

| Error scope | Signal | Impact |
| --- | --- | --- |
| Business error encoded in payload | `CommandResult` with failed status. | Only that command fails; channel can continue. |
| Stream error | `ERROR` frame with the channel's stream ID. | That channel ends; other streams on the same connection can continue. |
| Connection error | `ERROR` frame with stream ID `0`, transport error, or socket closure. | Connection ends; all streams on the connection are affected. |
| Stream cancel | `CANCEL` for the channel stream. | Channel is cancelled; other streams on the connection are not automatically cancelled. |

If one channel fails due to an invalid payload, do not close the entire connection unless the error indicates that the protocol or security state of the connection has been compromised. Keeping errors in their proper scope allows a client to continue independent interactions.

## 9. Backpressure and cancellation in both directions

Each direction of request-channel has its own demand regulation mechanism. The requester sends receive demand for responses to the responder, and the responder must limit response count to that demand. The responder sends receive demand for requests to the requester, and the requester must limit request payloads to that demand. Slow processing on one side should not be compensated by creating unbounded buffers on the other side.

When the response subscriber is slow, demand from the requester regulates how many statuses the responder is allowed to emit. When the server processes commands slowly, demand from the responder regulates how many commands the requester is allowed to send.

Cancellation stops work that is no longer needed, but it does not replace backpressure. Backpressure controls speed while the channel is active; cancellation ends consumption or the entire interaction according to the cancellation scope. Set buffer limits and timeout policies for both directions.

For example, the client can process commands sequentially with `concatMap` so it does not emit a new command before the current send operation completes in the publisher. The server can limit concurrency when applying commands while bounding buffers on the status source. These two limits address two different load directions.

## 10. Disconnection and retry strategies

When TCP or WebSocket disconnects, a channel cannot continue on the old connection. The client needs to establish a new connection and open a new channel if business logic still needs to proceed. RSocket resume can help recover some sessions when the transport and configuration support it, but you should not assume every request-channel automatically recovers or that every side effect is safe to replay.

If the client sends a command and then loses the connection before receiving status, the command's state may be unknown: the server might not have received it, might have received it without processing it, or might have committed it while the response never reached the client. Blind retries can execute the command twice.

For safe recovery:

1. Give each command a `commandId` that stays stable across retries.
2. Have the server store processing state or results keyed by `commandId` to prevent duplicate execution.
3. If commands are ordered, use a per-device or per-aggregate `sequence` to detect late or missing commands.
4. Have the client persist a checkpoint of commands acknowledged at the business layer.
5. Upon reconnecting, have the client resend commands with unknown status under an idempotent policy and query results if needed.
6. Mark business completion only after appropriate acknowledgement, not based on the sending publisher completing.

If a channel failed due to validation or access permissions, retrying with the same payload will not fix the root cause. The client must classify errors before opening a new channel.

## 11. Request-channel example in Spring Boot

A controller can receive a command stream and return a status stream:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
class DeviceChannelController {
    private final DeviceService deviceService;

    DeviceChannelController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("device.control")
    Flux<CommandResult> control(Flux<DeviceCommand> commands) {
        return commands.concatMap(deviceService::applySafely);
    }
}
```

The client opens the channel with a command publisher and receives a `Flux` of statuses:

```java
Flux<CommandResult> results = requester
    .route("device.control")
    .data(commandPublisher)
    .retrieveFlux(CommandResult.class);
```

When the client subscribes to `results`, the request-channel begins operating. To stop sending commands while still receiving pending results, complete `commandPublisher` normally. If the user closes the screen and no longer needs results, cancel the `results` subscription to stop the channel interaction.

To terminate cleanly when the user leaves the screen, the application can retain the subscription's `Disposable`:

```java
Disposable channelSubscription = results.subscribe(
    this::showResult,
    this::showChannelError,
    this::showChannelComplete
);

// When the screen no longer uses the channel:
channelSubscription.dispose();
```

`dispose()` requests cancellation of the response subscription and can lead to channel cancellation at the RSocket layer. The command publisher must react to cancellation to stop emitting new data and release local resources.

## 12. Testing errors, completion, and cancellation

Testing request-channel requires verifying both directions and the blast radius. Do not check only the final list of results; verify termination signals, errors, cancellation, and released resources.

Key scenarios:

- Requester completes the command stream; responder still sends all remaining statuses.
- Responder completes the status stream; remaining behavior of the command direction matches the application contract.
- A command encounters a business error and is converted into a failed `CommandResult`; subsequent commands are still processed.
- A terminal error on one side ends the entire channel and propagates to the remaining subscriber.
- Client cancels the response subscription; command publisher stops and channel-specific resources are released.
- Cancelling one channel does not close other channels on the same connection.
- Connection closure ends all channels and invokes cleanup.
- Backpressure in both directions creates no unbounded buffers.
- Reconnect and retry do not re-execute commands with the same `commandId`.
- Timeouts and authentication errors are properly classified without infinite retries.

Example testing status order with `StepVerifier`:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class RequestChannelResultTest {
    @Test
    void returnsOneResultForEachCommandInOrder() {
        Flux<CommandResult> results = handleCommands(
            Flux.just(command("c-1"), command("c-2"))
        );

        StepVerifier.create(results)
            .expectNextMatches(result -> result.commandId().equals("c-1"))
            .expectNextMatches(result -> result.commandId().equals("c-2"))
            .verifyComplete();
    }
}
```

For cancellation, you can use `StepVerifier.thenCancel()` and a counter in a fake resource registry to verify cleanup. For integration testing, run a real requester and responder to verify that `CANCEL`, `ERROR`, and `PAYLOAD` frames with the `COMPLETE` flag are handled properly.

## 13. Common mistakes

**Assuming completing the request direction closes the whole channel.** A command publisher completing normally only closes the sending direction; the server can keep emitting statuses.

**Assuming the server completing responses means the client cannot send more commands.** Both directions have separate lifecycles; the application must define whether commands continue to be accepted after stopping response emission.

**Assuming a single command error must always end the channel.** Independent business errors can be represented inside `CommandResult`; only errors requiring interaction termination should end the stream.

**Assuming cancel only stops responses while still sending commands.** Cancelling the response subscription of a request-channel can cancel the entire interaction. If you only want to stop the sending direction, complete the command publisher normally.

**Assuming cancel rolls back side effects.** Cancellation stops work that is still cancellable; it does not automatically undo committed transactions or side effects that have already occurred.

**Closing the entire connection when one channel errors.** A stream error should only affect that channel. Closing the connection disrupts other independent streams.

**Retrying the whole channel without deduplication.** A connection can drop after the server has already processed a command. Use `commandId`, sequence numbers, and idempotency to avoid duplicate execution.

## 14. Takeaways

- Request-channel has two concurrent payload directions and each direction can complete normally on its own.
- `PAYLOAD` carries the `COMPLETE` flag to close the corresponding sending direction; completing one direction does not automatically close the other.
- A terminal stream error ends the entire channel interaction; a connection error can affect all streams on the connection.
- `CANCEL` cancels the channel interaction; cancelling the client-side response subscription typically stops the request publisher bound to the channel as well.
- Business errors of individual commands should be represented as business outcomes if the channel needs to continue.
- Cleanup must distinguish per-command, per-channel, and shared connection-level resources.
- Backpressure regulates both directions; cancellation stops unnecessary work and does not automatically roll back side effects.
- Reconnect/retry needs command IDs, sequences, idempotency, and acknowledgements to avoid lost or duplicated commands.
- Testing must cover per-direction completion, stream errors, cancellation, connection errors, backpressure, and resource cleanup.
