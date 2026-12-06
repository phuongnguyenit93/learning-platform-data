# Building a Bidirectional Channel for Device Control and Status Feedback

In this hands-on lab, you build a device control session using RSocket Request-Channel. The client sends multiple control commands over a single interaction; the server processes commands in order and simultaneously emits acknowledgements and device status updates back to the client. The client can continue sending commands while receiving status updates, then cancel the channel when the user closes the control screen.

The project uses Java, Spring Boot, Spring RSocket, and Project Reactor. Initially, device state is simulated in memory to focus on the protocol and reactive flow. Afterward, the state store can be replaced with a hardware adapter, database, or event broker while keeping the RSocket contract intact.

## 1. Lab Objectives

After this lab, you will be able to:

- Design a request-channel contract for commands from client to server and events from server to client.
- Write a Spring handler that takes `Flux<DeviceCommand>` and returns `Flux<ControlEvent>`.
- Create a client session with `RSocketRequester` and send commands continuously.
- Receive acknowledgements and status updates on the same channel.
- Preserve command processing order using `concatMap`.
- Bound the client-side command queue and handle overflow.
- Properly cancel the channel when the client leaves the control session.
- Verify publishers with `StepVerifier` and test over an RSocket transport.
- Recognize production requirements such as authorization, idempotency, reconnects, and checkpoints.

## 2. Scenario and Business Requirements

An operator opens the control screen for device `pump-17`. While the session is active, the user can send the following commands:

| Command | Meaning | Expected State |
|---|---|---|
| `START` | Start the device | `RUNNING` |
| `STOP` | Stop the device | `STOPPED` |
| `SET_TARGET` | Change the target value | Keep current mode, update target |

The server returns two event types on the channel:

- `ACK`: confirms the command was accepted/processed by the service in the simulated example, along with `commandId` and revision.
- `STATUS`: latest status snapshot of the device, accompanied by a monotonically increasing revision.

A channel is a bidirectional interaction session: the client sends `Flux<DeviceCommand>`, and the server emits `Flux<ControlEvent>`. The server can emit status updates even when the client has not sent another command. The client uses `commandId` to correlate acknowledgements with sent commands and `revision` to identify newer statuses.

## 3. Overall Architecture

```mermaid
flowchart LR
    subgraph Client[Control Client]
        UI[Operator UI]
        Q[Bounded command sink]
        R[Receive ACK and STATUS]
        UI --> Q
        R --> UI
    end
    Q -->|Flux<DeviceCommand>| CH[RSocket request-channel]
    CH --> H[Spring @MessageMapping handler]
    H --> S[DeviceControlService]
    S --> DB[(Device state store)]
    DB --> F[Status event feed]
    S -->|ACK| OUT[Outbound Flux<ControlEvent>]
    F -->|STATUS| OUT
    OUT -->|Flux<ControlEvent>| CH
    CH --> R
```

The handler merges two output sources: acknowledgements from the command pipeline and the device's status feed. `Flux.merge` allows both sources to emit interleaved events. Because ordering between the two sources is not guaranteed, the client must not assume `ACK` always arrives before `STATUS`; use `commandId` and `revision` to correlate data.

## 4. Request-Channel Contract

The project route is `devices.control-session`. The first payload must contain `deviceId`; subsequent command payloads on the same channel must continue targeting the same device. This rule allows the server to open the right status feed for the session.

**Command from client to server:**

```java
public enum CommandAction {
    START,
    STOP,
    SET_TARGET
}
```

```java
public record DeviceCommand(
    String commandId,
    String deviceId,
    CommandAction action,
    Double target
) {}
```

**Device status snapshot:**

```java
import java.time.Instant;

public record DeviceStatus(
    String deviceId,
    String mode,
    double target,
    long revision,
    Instant updatedAt
) {}
```

**Event from server to client:**

```java
public record ControlEvent(
    EventType type,
    String commandId,
    long revision,
    DeviceStatus status,
    String message
) {
    public enum EventType {
        ACK,
        STATUS,
        REJECTED
    }

    public static ControlEvent ack(String commandId, long revision) {
        return new ControlEvent(EventType.ACK, commandId,
            revision, null, "accepted");
    }

    public static ControlEvent status(DeviceStatus status) {
        return new ControlEvent(EventType.STATUS, null,
            status.revision(), status, null);
    }

    public static ControlEvent rejected(String commandId, String reason) {
        return new ControlEvent(EventType.REJECTED, commandId,
            0, null, reason);
    }
}
```

`commandId` is a stable identifier generated by the client for each command. `revision` increments whenever state changes. In a real system, do not use `message` to return stack traces or internal details; send only error codes and safe messages for the caller.

## 5. Project Structure

```text
device-control-rsocket/
├── build.gradle
└── src/
    ├── main/
    │   ├── java/com/example/devicecontrol/
    │   │   ├── DeviceControlApplication.java
    │   │   ├── model/
    │   │   │   ├── CommandAction.java
    │   │   │   ├── DeviceCommand.java
    │   │   │   ├── DeviceStatus.java
    │   │   │   └── ControlEvent.java
    │   │   ├── service/
    │   │   │   ├── DeviceStateStore.java
    │   │   │   └── DeviceControlService.java
    │   │   └── rsocket/
    │   │       └── DeviceControlHandler.java
    │   └── resources/application.yml
    └── test/java/com/example/devicecontrol/
        ├── DeviceControlServiceTest.java
        └── DeviceControlChannelIntegrationTest.java
```

## 6. Initializing the Spring Boot Project

Use Spring Boot with Java 21 or the Java version supported by your project's Spring Boot line. Minimal dependencies:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.4.0'
    id 'io.spring.dependency-management' version '1.1.6'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Plugin versions are illustrative. If your project already uses a Spring Boot plugin or version catalog, use the project-managed versions and keep Spring Framework, Reactor, and `reactor-test` compatible.

Application entry point:

```java
@SpringBootApplication
public class DeviceControlApplication {
    public static void main(String[] args) {
        SpringApplication.run(DeviceControlApplication.class, args);
    }
}
```

## 7. Configuring the RSocket Server

To focus on request-channel, the project runs TCP on port `7000`:

```yaml
spring:
  application:
    name: device-control-service
  rsocket:
    server:
      transport: tcp
      address: 0.0.0.0
      port: 7000

logging:
  level:
    org.springframework.messaging.rsocket: INFO
```

Client and server must agree on the data MIME type. This example uses JSON DTOs; Spring Boot configures the JSON codec by default when Jackson is on the classpath. When changing codecs or MIME types, configure both sides consistently.

## 8. Creating the State Store and Status Feed

The state store holds the latest state and broadcasts updates to channels watching the device. Use `Sinks.many().replay().latest()` because this is a status snapshot: new subscribers need the latest status, while intermediate states can be coalesced.

```java
@Component
public class DeviceStateStore {
    private final Map<String, DeviceStatus> states =
        new ConcurrentHashMap<>();
    private final Map<String, Sinks.Many<DeviceStatus>> feeds =
        new ConcurrentHashMap<>();

    public DeviceStatus current(String deviceId) {
        return states.computeIfAbsent(deviceId, this::initialStatus);
    }

    public Flux<DeviceStatus> watch(String deviceId) {
        return feedFor(deviceId).asFlux();
    }

    public synchronized DeviceStatus apply(DeviceCommand command) {
        DeviceStatus current = current(command.deviceId());
        Sinks.Many<DeviceStatus> feed = feedFor(command.deviceId());

        String nextMode = current.mode();
        double nextTarget = current.target();

        switch (command.action()) {
            case START -> nextMode = "RUNNING";
            case STOP -> nextMode = "STOPPED";
            case SET_TARGET -> {
                if (command.target() == null
                        || !Double.isFinite(command.target())
                        || command.target() < 0) {
                    throw new IllegalArgumentException(
                        "target must be a non-negative number");
                }
                nextTarget = command.target();
            }
        }

        DeviceStatus next = new DeviceStatus(
            command.deviceId(), nextMode, nextTarget,
            current.revision() + 1, Instant.now());
        states.put(command.deviceId(), next);

        Sinks.EmitResult result = feed.tryEmitNext(next);
        if (result.isFailure()) {
            throw new IllegalStateException(
                "Cannot publish device status: " + result);
        }
        return next;
    }

    private Sinks.Many<DeviceStatus> feedFor(String deviceId) {
        return feeds.computeIfAbsent(deviceId, id -> {
            Sinks.Many<DeviceStatus> sink = Sinks.many().replay().latest();
            sink.tryEmitNext(current(id));
            return sink;
        });
    }

    private DeviceStatus initialStatus(String deviceId) {
        return new DeviceStatus(
            deviceId, "STOPPED", 0.0, 0, Instant.now());
    }
}
```

`apply` is synchronized so the simple example keeps revisions monotonically increasing. Do not use a global `synchronized` block like this under high load: serialize per device or use database transactions/optimistic locking instead. The maps and sinks here also lack eviction; a real application must manage device lifecycles and release feeds when devices are no longer watched.

`replay().latest()` suits status snapshots where the latest value matters more than every intermediate transition. If every transition is an audit event or safety command that must be delivered reliably, use a durable event log/broker and checkpoints; do not rely on a sink that retains only the latest value.

## 9. Processing Commands and Generating Acknowledgements

The service validates commands, applies state changes, and returns an `ACK` with the updated revision:

```java
@Service
public class DeviceControlService {
    private final DeviceStateStore stateStore;

    public DeviceControlService(DeviceStateStore stateStore) {
        this.stateStore = stateStore;
    }

    public Mono<ControlEvent> execute(DeviceCommand command) {
        return Mono.fromSupplier(() -> {
            if (command.commandId() == null
                    || command.commandId().isBlank()) {
                throw new IllegalArgumentException("commandId is required");
            }
            if (command.deviceId() == null
                    || command.deviceId().isBlank()) {
                throw new IllegalArgumentException("deviceId is required");
            }
            if (command.action() == null) {
                throw new IllegalArgumentException("action is required");
            }

            DeviceStatus status = stateStore.apply(command);
            return ControlEvent.ack(
                command.commandId(), status.revision());
        }).onErrorResume(IllegalArgumentException.class, error ->
            Mono.just(ControlEvent.rejected(
                command.commandId(), error.getMessage())));
    }
}
```

In the lab, state updates run quickly in memory, so `fromSupplier` suffices to demonstrate lazy execution. If real operations call JDBC, file I/O, or a blocking device SDK, offload them to an appropriate scheduler or use a reactive driver; never block the Netty event loop. For unexpected errors, let the publisher emit an error signal and log/trace at the appropriate boundary rather than turning every failure into `REJECTED`.

## 10. Writing the Request-Channel Handler

The key part of the handler is extracting `deviceId` from the first command, then combining:

- `acknowledgements`: processing commands sequentially with `concatMap`.
- `statusEvents`: emitting the current status and new updates for that same device.

```java
@Controller
public class DeviceControlHandler {
    private final DeviceControlService controlService;
    private final DeviceStateStore stateStore;

    public DeviceControlHandler(
            DeviceControlService controlService,
            DeviceStateStore stateStore) {
        this.controlService = controlService;
        this.stateStore = stateStore;
    }

    @MessageMapping("devices.control-session")
    public Flux<ControlEvent> controlSession(
            @Payload Flux<DeviceCommand> commands) {

        return commands.switchOnFirst((first, allCommands) -> {
            if (first.isOnError()) {
                return Flux.error(first.getThrowable());
            }
            if (!first.hasValue()) {
                return Flux.empty();
            }

            String deviceId = first.get().deviceId();
            if (deviceId == null || deviceId.isBlank()) {
                return Flux.error(new IllegalArgumentException(
                    "First command must contain deviceId"));
            }

            Flux<ControlEvent> acknowledgements = allCommands
                .concatMap(command -> {
                    if (!deviceId.equals(command.deviceId())) {
                        return Mono.<ControlEvent>error(new IllegalArgumentException(
                            "A control channel can target only one device"));
                    }
                    return controlService.execute(command);
                });

            Flux<ControlEvent> statusEvents = stateStore.watch(deviceId)
                .map(ControlEvent::status);

            return Flux.merge(acknowledgements, statusEvents);
        });
    }
}
```

`switchOnFirst` lets you inspect the device from the first payload while still forwarding the full command stream to the processing pipeline. If the channel receives no initial payload, the handler completes empty because there is no device to watch. If the client sends a command for a different device on the same channel, the handler terminates with a contract error.

`concatMap` preserves command order and prevents two updates to the same device from running concurrently in the example. `Flux.merge` allows `ACK` and `STATUS` events to interleave; clients must process them by `type`, `commandId`, and `revision`, without depending on strict ordering between the two sources.

The status feed does not automatically complete when the command input completes. This is intentional: the channel stays alive to deliver new status updates. The client must cancel the subscription when ending the session; if the server should auto-close after an idle period, add an explicit timeout/session policy.

## 11. Opening the Channel from the Client

The client needs a publisher that can accept commands from the UI while simultaneously receiving events from the server. `Sinks.Many` bridges imperative event sources and reactive pipelines cleanly. Use a unicast sink with a bounded queue to prevent unbounded command accumulation.

```java
Sinks.Many<DeviceCommand> commands = Sinks.many()
    .unicast()
    .onBackpressureBuffer(new ArrayBlockingQueue<>(128));

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .connectTcp("localhost", 7000);

Flux<ControlEvent> events = requesterMono.flatMapMany(requester ->
    requester.route("devices.control-session")
        .data(commands.asFlux())
        .retrieveFlux(ControlEvent.class));

Disposable session = events.subscribe(
    this::handleControlEvent,
    this::handleSessionError,
    this::handleSessionComplete);
```

`requesterMono` opens the connection; when the publisher is subscribed to, the client opens a request-channel with `commands.asFlux()` as the input stream and receives `ControlEvent` items on the output. Subscribe once per control session; a unicast sink supports only a single subscriber.

Sending a command:

```java
Sinks.EmitResult result = commands.tryEmitNext(
    new DeviceCommand(
        UUID.randomUUID().toString(),
        "pump-17",
        CommandAction.START,
        null));

if (result.isFailure()) {
    // Queue is full, sink is closed, or invalid concurrent emission.
    handleCommandNotAccepted(result);
}
```

`FAIL_OVERFLOW` means the queue is full; the UI should signal busy or apply a bounded retry policy. Never silently drop control commands. `FAIL_NON_SERIALIZED` can occur if multiple threads emit to the sink concurrently; serialize producers or use an emission API with an appropriate retry strategy. Do not spin with `emitNext` in an infinite busy-loop on the event loop.

## 12. Handling Events on the Client

The client branches on the event type:

```java
void handleControlEvent(ControlEvent event) {
    switch (event.type()) {
        case ACK -> showCommandAccepted(
            event.commandId(), event.revision());
        case STATUS -> updateDeviceView(event.status());
        case REJECTED -> showCommandRejected(
            event.commandId(), event.message());
    }
}
```

In the UI, maintain a `commandId -> pending command` map to update each button/command state accurately when `ACK` or `REJECTED` arrives. Apply status updates only if the revision is newer than the current revision; stale or duplicate events can arrive during replays or reconnects.

`ACK` in this lab means the simulated state store has applied the command. In real hardware systems, distinguish between `ACCEPTED` (server received command), `DISPATCHED` (sent to adapter), `APPLIED` (device confirmed execution), and `FAILED`. Never label `ACK` as "executed" if the service has only enqueued the command.

## 13. Closing the Session and Cancellation

When the user leaves the screen, the client must cancel the event subscription and complete the command publisher:

```java
void closeControlSession(
        Disposable session,
        Sinks.Many<DeviceCommand> commands) {

    session.dispose();
    commands.tryEmitComplete();
}
```

`session.dispose()` cancels the request-channel from the client side; cancellation propagates to the responder so the server pipeline can stop and release the status feed subscription. `tryEmitComplete()` closes the input sink if it is still open. Ensure cleanup runs once when the UI closes, the user logs out, or the connection drops.

Do not wait for `statusEvents` to complete naturally if it is an infinite real-time feed. If the client only completes the command sink without canceling the response subscription, the status stream can keep the channel open.

## 14. Flow Control and Resource Limits

Request-channel comprises two demand-driven streams: the client sends commands to the server and the server emits events to the client. Both sides must be bounded.

| Location | Mechanism in Project | Purpose |
|---|---|---|
| Client command producer | Unicast sink with 128-item queue | Caps queued outgoing commands |
| Server command handler | `concatMap` | Processes sequentially, preserves command order |
| Server status feed | Replay latest | Retains only the latest snapshot, avoiding stale status backlog |
| RSocket channel | Reactive Streams demand | Throttles payloads according to subscriber demand |
| UI consumer | Processes events fast and updates state by revision | Prevents blocking event loop/UI thread |

Never use an unbounded `onBackpressureBuffer()` for a command stream in production. When a queue fills, apply an admission policy: reject new commands, slow down the UI, or write commands to a durable outbox. Coalescing to the latest value can make sense for status snapshots; never drop audit events or control commands silently.

Backpressure does not replace business quotas. Enforce limits on channels per user/device, commands per second, payload sizes, and session durations. A legitimate caller can still exhaust server resources by opening many valid channels if quotas are absent.

## 15. Securing the Control Session

Controlling a device has physical side effects, so authorization must be enforced on the server. Do not trust `deviceId`, `tenantId`, or `operatorId` simply because the client included them in the payload.

Required controls:

- Authenticate the caller when establishing the RSocket connection or per request policy.
- Verify the current principal has permission to control the specific device/tenant.
- Enforce action-level authorization for `START`, `STOP`, and `SET_TARGET`.
- Validate target bounds, device state, and safety interlocks before applying changes.
- Limit concurrent sessions per device/operator.
- Protect the transport with TLS and manage credentials outside source code.
- Never log tokens or payloads containing sensitive data.

In a simple project, authorization checks can be placed in `DeviceControlService` before calling the state store. When integrating Spring Security RSocket, configure route authorization at the messaging security layer while keeping domain ownership checks in the service that owns the device. Route authorization does not replace checking whether a principal is authorized for a specific `deviceId`.

## 16. Idempotency and Duplicate Commands

A client may not know whether a command was processed if the connection drops after the server commits but before the `ACK` arrives. Upon reconnecting, resend the command with the same `commandId` so the server detects the retry.

A production design should:

1. Generate a unique `commandId` per business intent.
2. Store the command ID, device ID, result, and processing state in an inbox/dedup store.
3. Define an appropriate unique constraint, such as `(tenant_id, device_id, command_id)`.
4. If the command was already processed, return the stored result instead of executing it again.
5. Persist command state and revision within the same transaction where possible.
6. For external hardware beyond the database, use an adapter-level idempotency key and reconciliation for indeterminate outcomes.

The lab's state store is in-memory and does not provide durable deduplication. On process restart, maps lose state; do not use this pattern for real device control without adding persistence, authorization, and safety interlocks.

## 17. Reconnect and Session Recovery

When a connection closes, the old request-channel cannot be assumed to resume automatically if the protocol session is no longer resumable. The client must:

- Mark the current session disconnected and stop accepting new commands or buffer them in a bounded outbox.
- Reconnect using backoff and jitter.
- Open a new channel and resend unacknowledged commands with the same `commandId`.
- Fetch the latest status snapshot before allowing further actions.
- Use `revision` to discard stale status updates and detect gaps if the source provides sequences.
- Query command status when the prior outcome is unknown.

If status is a coalesced snapshot, the client can continue from the latest state. If every event must be replayed, the server must provide a durable event log and business cursor/checkpoint; an in-memory `Sinks.Many` is insufficient.

## 18. Testing the Service with StepVerifier

Verify that a command updates state and returns an ACK:

```java
@Test
void startCommandUpdatesDeviceAndReturnsAck() {
    DeviceStateStore store = new DeviceStateStore();
    DeviceControlService service = new DeviceControlService(store);

    DeviceCommand command = new DeviceCommand(
        "cmd-100", "pump-17", CommandAction.START, null);

    StepVerifier.create(service.execute(command))
        .expectNextMatches(event ->
            event.type() == ControlEvent.EventType.ACK
                && event.commandId().equals("cmd-100")
                && event.revision() == 1)
        .verifyComplete();

    assertThat(store.current("pump-17").mode()).isEqualTo("RUNNING");
}
```

Verify that an invalid target is rejected:

```java
@Test
void rejectsNegativeTarget() {
    DeviceStateStore store = new DeviceStateStore();
    DeviceControlService service = new DeviceControlService(store);

    StepVerifier.create(service.execute(new DeviceCommand(
            "cmd-101", "pump-17", CommandAction.SET_TARGET, -5.0)))
        .expectNextMatches(event ->
            event.type() == ControlEvent.EventType.REJECTED
                && event.commandId().equals("cmd-101"))
        .verifyComplete();
}
```

## 19. Testing Handler Ordering and Status Emission

You can test the handler directly before running transport integration tests:

```java
@Test
void channelReturnsAckForCommand() {
    DeviceStateStore store = new DeviceStateStore();
    DeviceControlService service = new DeviceControlService(store);
    DeviceControlHandler handler = new DeviceControlHandler(service, store);

    Flux<ControlEvent> acknowledgements = handler.controlSession(
        Flux.just(new DeviceCommand(
            "cmd-200", "pump-17", CommandAction.START, null)))
        .filter(event -> event.type() == ControlEvent.EventType.ACK)
        .take(1);

    StepVerifier.create(acknowledgements)
        .expectNextMatches(event ->
            event.commandId().equals("cmd-200")
                && event.revision() == 1)
        .verifyComplete();
}
```

Filter for `ACK` before `take(1)` so the test does not depend on whether the status snapshot or `ACK` arrives first. When the client cancels after receiving the expected event, both merged sources are canceled.

## 20. Integration Testing with RSocketRequester

Unit tests calling the handler directly do not verify routing, serialization, or transport. Integration tests should launch the server on a random port according to project configuration, connect a real requester, and run the channel.

Example client test portion once a requester is connected:

```java
Sinks.Many<DeviceCommand> commands = Sinks.many()
    .unicast()
    .onBackpressureBuffer(new ArrayBlockingQueue<>(8));

Flux<ControlEvent> acknowledgements = requester
    .route("devices.control-session")
    .data(commands.asFlux())
    .retrieveFlux(ControlEvent.class)
    .filter(event -> event.type() == ControlEvent.EventType.ACK)
    .take(2);

StepVerifier.create(acknowledgements)
    .then(() -> {
        commands.tryEmitNext(new DeviceCommand(
            "cmd-300", "pump-17", CommandAction.START, null));
        commands.tryEmitNext(new DeviceCommand(
            "cmd-301", "pump-17", CommandAction.STOP, null));
    })
    .expectNextMatches(event ->
        event.commandId().equals("cmd-300") && event.revision() == 1)
    .expectNextMatches(event ->
        event.commandId().equals("cmd-301") && event.revision() == 2)
    .verifyComplete();
```

In a complete test, ensure the command sink is completed/disposed and the requester/server are closed in teardown. Add tests for invalid routes, mismatched payload MIME types, commands for a different device on the same channel, client cancellation, and connection closure.

## 21. Running the Project and Exercising the Control Flow

Build and run the server:

```bash
./gradlew test
./gradlew bootRun
```

Once the server is listening on TCP `7000`, run the demo client or integration test. Exercise flow:

1. The client opens route `devices.control-session` and sends the first command for `pump-17`.
2. The server emits the current status snapshot.
3. The client sends `START` with a new command ID.
4. The server updates state, emitting `ACK` and a new status revision.
5. The client sends `SET_TARGET` on the same channel.
6. The client receives the new `ACK`/status without opening a separate request.
7. The client closes the screen and disposes the subscription.
8. The server receives cancellation and releases the status subscription.

## 22. Completion Criteria

- [ ] The server starts and opens an RSocket TCP listener.
- [ ] The client connects to route `devices.control-session`.
- [ ] A single channel handles multiple consecutive commands.
- [ ] The server processes commands in order and revisions increase monotonically.
- [ ] The client receives `ACK` with the matching `commandId`.
- [ ] The client receives the status snapshot and subsequent updates.
- [ ] Invalid commands return `REJECTED` per the contract.
- [ ] The client-side queue is bounded with explicit overflow handling.
- [ ] The client cancels the channel when ending the session.
- [ ] Unit and integration tests verify both business logic and route/transport behavior.

## 23. Extending to a Production System

After completing the lab, you can extend it in the following directions:

- **Real hardware:** replace `DeviceStateStore` with an adapter speaking MQTT, serial, Modbus, or a device SDK; never block the event loop.
- **Persistence:** store device state, command inbox, and revisions in a database.
- **Event broker:** publish durable device events for multiple services to consume.
- **Authorization:** check principal, tenant, device ownership, and per-action permissions.
- **Idempotency:** deduplicate commands by ID and return stored results on retry.
- **Business resume:** store checkpoints/status revisions to reconnect when protocol resumption is unavailable.
- **Observability:** measure active channels, command rate, ACK latency, status lag, rejected commands, and disconnect reasons.
- **Capacity:** limit sessions/device, queues, payloads, streams, and commands per second.
- **Safety:** add interlocks, range checks, command expiry, and firmware execution confirmations.

## 24. Design Rules

1. Use request-channel when both client and server need to exchange multiple payloads within one session.
2. Use the first command to establish device/session scope and verify all subsequent commands belong to that scope.
3. Use `Flux<Command>` as input and `Flux<Event>` as output; declare DTOs and generics explicitly.
4. Use `concatMap` when commands must be processed sequentially.
5. Use `merge` for ACK and status feeds when the client tolerates interleaved emissions from both sources.
6. Correlate commands by `commandId` and discard stale statuses by `revision`, rather than relying on absolute ordering.
7. Bound the client-side queue and enforce admission control on sessions/commands.
8. Coalesce status snapshots only when business rules allow; never drop commands or audit events.
9. Cancel subscriptions when closing a session to release server resources.
10. Authenticate and authorize device/action access on the server; do not trust identity fields in payloads.
11. Use idempotency keys, durable inbox/outbox tables, and checkpoints for retries/reconnects.
12. Test with both `StepVerifier` at the publisher level and integration tests over RSocket transport.

A bidirectional channel consolidates commands and status feedback into one interaction, allowing clients to maintain a real-time control session without opening separate requests for every update. A safe design requires a clear contract, uniquely identified commands, sequential processing, status revisions, backpressure, and cancellation. When moving from simulation to real hardware, add authorization, durable idempotency, safety interlocks, and business recovery before using the channel to control physical equipment.
