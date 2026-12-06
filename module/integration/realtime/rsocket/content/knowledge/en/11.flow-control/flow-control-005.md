# Bidirectional Flow Control in Request-Channel

## Context: Both Sides Can Emit Data

RSocket supports request-channel so a client and server can exchange multiple payloads in both directions within a single interaction. For example, a robot control application sends continuous movement commands while the server returns position state; a client sends device monitoring requests while the server emits alerts; or a realtime collaboration session exchanges actions from both sides.

When both sides emit data, each side acts as both producer and consumer. The client may send commands faster than the server can process them; at the same time, the server may emit events faster than the client can render or store them. If only one direction is throttled, the other direction can still accumulate data and increase latency or memory usage.

RSocket handles this by managing receiving demand independently for each direction:

- **The client grants demand for payloads sent back by the server** via initialN in the opening REQUEST_CHANNEL frame and subsequent REQUEST_N frames.
- **The server grants demand for subsequent payloads sent by the client** by sending REQUEST_N in the opposite direction.
- Each payload sent in a given direction consumes one unit of credit granted for that direction.
- When one side has no more data to send, it can complete its sending direction with the COMPLETE flag; the requester can cancel the entire interaction with CANCEL.

Bidirectional throttling coordinates emission and consumption rates across both client and server. To use it properly, be clear on who is requesting data from whom, which direction a credit belongs to, and when a single direction or the entire channel terminates.

## 1. Request-Channel Has Two Independent Data Streams

In request-channel, the client opens the interaction with a REQUEST_CHANNEL frame. This frame carries the client's first request payload and initialN, the number of response payloads the client is initially ready to receive from the server.

Once the channel is open:

- The client sends subsequent payloads according to the demand granted by the server.
- The server sends response payloads according to the demand granted by the client.
- Each direction has its own credit counter.
- Both directions can operate concurrently, or one direction can pause while the other continues.

A channel can be modeled as two parallel unidirectional streams:

~~~mermaid
flowchart TB
    subgraph Up["Client → Server"]
        C1["Client producer<br/>Command / Input"] -->|PAYLOAD| S1["Server consumer<br/>REQUEST_N granted by Server"]
    end
    subgraph Down["Server → Client"]
        S2["Server producer<br/>Event / Result"] -->|PAYLOAD| C2["Client consumer<br/>initialN / REQUEST_N granted by Client"]
    end
~~~

Remember that REQUEST_N is always sent from the side wanting to receive more payloads to the side emitting payloads. There is no shared credit pool for the whole channel.

### Role of initialN

initialN resides in the client-initiated REQUEST_CHANNEL frame. It grants initial demand for the server → client direction. For instance, if the client sets initialN = 5, the server can emit up to five response payloads before needing additional demand from the client.

The client's opening payload is carried directly in REQUEST_CHANNEL. After that opening payload, subsequent payloads sent by the client must obey demand granted by the server via REQUEST_N.

### Role of REQUEST_N in a Channel

Once the channel is open, a receiver can send REQUEST_N(N) to grant N more payloads for the peer to send back. In request-channel, either side can send REQUEST_N, and each frame regulates the direction opposite to the frame's sender:

| Frame sent by | Direction granted credit | Meaning |
|---|---|---|
| Client sends REQUEST_N(N) | Server → Client | Client wants to receive N more responses/events |
| Server sends REQUEST_N(N) | Client → Server | Server wants to receive N more commands/inputs |

REQUEST_N adds demand; it does not reset total credit. If the client granted 4 credits, the server sent 3 payloads, and then the client sends REQUEST_N(2), the server can send up to 3 more payloads before needing further demand.

## 2. Bidirectional Throttling Flow

Suppose a client controls a device. The client sends commands MOVE, SET_SPEED, and STOP; the server returns events POSITION_CHANGED, SPEED_UPDATED, and COMMAND_REJECTED.

The client opens the channel with initialN = 2, meaning the client is initially ready to receive two events. The first payload is the MOVE command. The server receives this command and then grants three credits to receive subsequent commands. When the client finishes processing the first two events, it grants two more credits to the server.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: REQUEST_CHANNEL(initialN=2, MOVE)
    S->>C: REQUEST_N(N=3)
    S-->>C: PAYLOAD POSITION_CHANGED
    S-->>C: PAYLOAD COMMAND_ACCEPTED
    C->>S: PAYLOAD SET_SPEED
    C->>S: PAYLOAD STOP
    C->>S: REQUEST_N(N=2)
    S-->>C: PAYLOAD SPEED_UPDATED
    S-->>C: PAYLOAD STOPPED
~~~

Reading the flow in both directions:

1. The client grants two initial credits to the server via initialN.
2. The server sends REQUEST_N(3) so the client can send up to three more commands after the opening payload.
3. The server emits up to two events under the client's initial demand.
4. When ready to receive more events, the client sends REQUEST_N(2).
5. The server can send two more events; meanwhile, both sides still manage credit independently in the other direction.

One side running out of credit does not automatically stop the channel. It simply must wait for the receiver to grant more demand in that direction. The opposite direction can still proceed if credit remains.

### Tracking Credit Separately for Each Direction

A state table can trace the example above:

| Point in time | Client → Server credit | Server → Client credit |
|---|---:|---:|
| Open channel | Opening payload sent in REQUEST_CHANNEL | 2 from initialN |
| Server grants more demand | 3 for subsequent commands | 2 |
| Client sends SET_SPEED | 2 remaining | 2 |
| Client sends STOP | 1 remaining | 2 |
| Server sends two events | 1 | 0 remaining |
| Client sends REQUEST_N(2) | 1 | Increases to 2 |

The numbers in the table illustrate one snapshot in the flow. In actual implementations, the runtime manages demand and frames; applications typically work with Flux, Subscription, and Reactor operators rather than maintaining counters by hand.

## 3. Why Must Both Directions Be Throttled Independently?

Client/server production rates and consumption capacities can differ by direction. For example, an application sends commands at 200 commands/second, while the server can only safely process 50 commands/second. The server must control how many commands are sent to it.

In the opposite direction, the server might emit 1,000 events/second while the client can only persist 300 events/second. The client must throttle how many events the server emits back.

If only client → server is throttled, the server can still overwhelm the client with responses. If only server → client is throttled, the client can still send too many commands and overload the server.

| Direction | Producer | Consumer | Risk if unthrottled | Demand grantor |
|---|---|---|---|---|
| Client → Server | Client | Server | Server overload, growing command queue | Server |
| Server → Client | Server | Client | Slow client, growing response buffer | Client |

Flow control does not mean both sides must emit at the same speed. It lets each consumer communicate its capacity to receive, so the producer adjusts to the corresponding demand.

### Backpressure Is Not a Rate Limit

REQUEST_N grants the number of payloads a peer is allowed to send on demand. It does not directly limit payloads per second or bytes per second.

For example, a client grants 100 credits. The server can send 100 payloads very rapidly if the data source is ready. To enforce a limit of 100 commands/second, the application needs an additional rate limiter or time-based throttling mechanism.

Similarly, a single payload can be very large. Payload-count flow control does not replace payload size limits, buffer capacities, or bandwidth limits.

## 4. What Happens When One Direction Runs Out of Credit?

Suppose the server has sent all the responses requested by the client. The server must stop emitting payloads in the server → client direction until it receives a new REQUEST_N from the client.

Meanwhile, the client can still send commands if the server has granted sufficient credit in the client → server direction. Because the two directions are independent, the channel is not wholly deadlocked simply because one side is waiting for demand.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_CHANNEL(initialN=1, START)
    S->>C: REQUEST_N(N=2)
    S-->>C: PAYLOAD STATUS_1
    Note over S,C: Server exhausted response credit
    C->>S: PAYLOAD COMMAND_1
    C->>S: PAYLOAD COMMAND_2
    Note over C,S: Client still sends under server-granted credit
    S-->>C: PAYLOAD STATUS_2
    Note over S,C: This payload requires fresh credit from client
    C->>S: REQUEST_N(N=1)
    S-->>C: PAYLOAD STATUS_3
~~~

When credit is zero, the producer must not send additional payloads in that direction. If the producer keeps generating data from a hot source, the application must ensure data does not accumulate in an unbounded queue before being allowed to send.

### Withholding Demand Can Be Intentional

A consumer can temporarily refrain from granting additional demand while busy processing. That creates a natural pause in the corresponding direction.

However, withholding demand differs from canceling the channel:

- Withholding demand: the channel remains active; the producer waits.
- Sending REQUEST_N: permits the producer to send more payloads.
- Completing the sending direction: the sender signals no further payloads will follow.
- Canceling the interaction: the requester terminates the entire channel.

If the client is no longer interested in the control session, it should cancel the interaction or close per contract; keeping a channel open while never granting demand can hold connection state and resources longer than necessary.

## 5. Half-Close: Closing One Direction While Keeping the Other

Request-channel supports two data directions with separate lifecycles. One side can finish sending its payloads while continuing to receive data from the peer. This is commonly called **half-close**.

In RSocket, the sending side uses the COMPLETE flag on PAYLOAD to signal it will send no more payloads in that direction. If the final frame still carries data, it can carry both NEXT and COMPLETE. COMPLETE is a flag on PAYLOAD, not a standalone frame.

Example where the client finishes sending commands yet still wants to receive remaining processing events:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: REQUEST_CHANNEL(initialN=3, START)
    S->>C: REQUEST_N(N=2)
    C->>S: PAYLOAD SET_SPEED
    C->>S: PAYLOAD STOP
    C->>S: PAYLOAD COMPLETE
    S-->>C: PAYLOAD COMMAND_ACCEPTED
    S-->>C: PAYLOAD DEVICE_STOPPED
    S-->>C: PAYLOAD COMPLETE
    Note over C,S: Both directions completed
~~~

In this example:

- The client sends COMPLETE to close the command direction.
- The server can still send remaining events under client-granted demand.
- When the server sends COMPLETE in the response direction, both directions are closed and the channel terminates normally.

### Half-Close vs. CANCEL

| Signal | Scope | Outcome |
|---|---|---|
| COMPLETE on PAYLOAD | Sending direction of the frame's peer | That peer sends no more payloads; the receiving direction can remain active |
| CANCEL | Entire interaction | Requester cancels the channel; no further exchange on the stream |
| ERROR | Entire interaction | Interaction terminates with an error |

If the client has only finished sending commands but still needs to receive results, complete the client's input publisher. Do not cancel the response-receiving subscription, as that can cancel the entire channel.

## 6. Mapping Flow Control to Reactor and Spring RSocket

In Spring applications, developers typically do not construct REQUEST_N frames directly. The RSocket runtime maps Reactive Streams demand into protocol-level initialN or REQUEST_N.

On the client side:

- The commands Publisher supplies payloads going from client to server.
- The events Subscriber expresses how many responses the client is ready to receive.
- When the subscriber needs more items, demand is propagated through the runtime to the server.
- When the commands Publisher completes, the client closes the command-sending direction while still able to receive events.

On the server side:

- The Flux<DeviceCommand> parameter receives the command stream from the client.
- Downstream operators express demand on the command stream.
- The returned Flux<DeviceEvent> Publisher produces responses/events for the client.
- Client demand throttles how many events the server can emit.

### Server Processing Commands Sequentially

~~~java
@Controller
class DeviceChannelController {

    private final DeviceService deviceService;

    DeviceChannelController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("device.control")
    Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
        return commands
            .filter(DeviceCommand::isValid)
            .concatMap(deviceService::handle, 1);
    }
}
~~~

concatMap processes inner publishers sequentially in the order commands arrive. A prefetch parameter of 1 restricts how many items are pre-requested from upstream, keeping demand closely aligned with sequential processing capacity. If business logic permits processing multiple commands concurrently, flatMap with a concurrency limit can be used:

~~~java
@MessageMapping("device.telemetry-control")
Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
    return commands
        .filter(DeviceCommand::isValid)
        .flatMap(deviceService::handle, 8);
}
~~~

The parameter 8 caps how many inner publishers are processed concurrently inside the operator. This is a concurrency limit in the application pipeline, not a fixed RSocket protocol credit value. Choose concurrency according to database, device, downstream limits, and ordering requirements.

### Client Sending Commands and Receiving Events

~~~java
Flux<DeviceCommand> commands = commandSource();

Flux<DeviceEvent> events = requester
    .route("device.control")
    .data(commands)
    .retrieveFlux(DeviceEvent.class);

Disposable subscription = events.subscribe(
    event -> updateDeviceView(event),
    error -> showControlError(error),
    () -> showChannelCompleted()
);
~~~

When events is subscribed to, the client opens the request-channel. commands is the outbound payload source; events is the inbound response stream. Subscriber demand regulates responses from the server; demand granted by the server for inbound commands regulates subsequent payloads sent by the client.

If the command source completes naturally, the client stops sending commands and can still receive events emitted by the server. If the user wants to stop the entire session, dispose the response subscription:

~~~java
subscription.dispose();
~~~

Disposing this subscription propagates a cancellation signal upstream and the runtime can send CANCEL to end the interaction. This differs from merely completing commands.

## 7. Hot Sources and Buffer Policies

Flow control works best when the producer can respond to demand. A Flux backed by a reactive database or Reactor pipeline can propagate backpressure back to the source.

However, some hot sources cannot slow down—such as device SDK callbacks, OS listeners, or a message source that does not support demand. When such a source emits faster than the channel can send, the application must decide how to handle excess data.

Common policies:

| Policy | Behavior | When Appropriate |
|---|---|---|
| Bounded buffer | Hold at most N payloads; beyond limit handle overflow | Need to preserve order and can tolerate small bursts |
| Drop | Discard payloads that cannot be processed immediately | Intermediate telemetry data that can be lost |
| Latest | Retain only the latest value | Dashboards needing current state |
| Sample/window | Aggregate or sample over a time interval | High-rate data for display or analytics |
| Persist | Write data to log/store for later processing | Events requiring durability that must not be dropped |

For example, a temperature dashboard may only need the latest value. However, payment instructions or one-shot control commands should not be arbitrarily dropped.

If using a buffer, set a limit and define behavior when full. An unbounded buffer can cause memory to grow continuously despite RSocket flow control on the wire.

### Flow Control and Rate Limiting Must Be Combined

A channel may hold large credit and a producer may emit rapidly in short bursts. If downstream needs protection by requests per second, add an application-layer rate limiter.

Keep three limits distinct:

- **Demand/credit:** how many payloads a consumer is ready to receive.
- **Concurrency:** how many operations are processing concurrently.
- **Rate limit:** how many operations occur within a time window.

These three mechanisms complement each other. Setting only concurrency does not cap requests over time; setting only a rate limit does not control buffer size; using only credit does not limit bytes or processing cost per payload.

## 8. Errors, Timeouts, and Cancellation in a Channel

A channel can stay open for a long time and carry bidirectional data, so define clear behavior when errors occur on either side.

### Command Processing Errors

If the server fails to process a command, it can choose to:

- Emit a business DeviceEvent such as COMMAND_REJECTED and continue the channel.
- Terminate the entire interaction with an error if the channel cannot safely continue.
- Record an error per individual command, if the contract allows independent per-command handling.

Do not turn every command error into a channel-wide error if subsequent commands can still be handled safely. Conversely, do not swallow critical errors and leave the client thinking the command succeeded.

### Timeouts

Timeouts can be applied per command or to the entire session. A single command timeout does not necessarily have to terminate the channel if the service can return an error event for that command and continue accepting subsequent commands.

Long-lived control sessions need an idle timeout or session deadline to release resources when a client disappears without properly closing the channel.

### Cancellation

When the requester cancels a channel, the server must propagate cancellation to the command publisher and related upstream work. In-progress tasks should be designed to stop safely or use idempotency mechanisms if they cannot stop immediately.

~~~java
@MessageMapping("device.control")
Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
    return commands
        .concatMap(deviceService::handle, 1)
        .doOnCancel(() -> logger.info("Device channel cancelled"))
        .doFinally(signal -> metrics.channelEnded(signal));
}
~~~

doOnCancel helps observe cancellation; doFinally observes complete, error, or cancel. If the source holds resources such as device sockets, cursors, or broker subscriptions, release them when the publisher terminates.

## 9. Protecting the Channel When One Side Sends Too Fast

Flow control is one part of resource protection. For a high-command channel, the server should combine demand with business limits:

- Authenticate and authorize each channel per device or tenant.
- Limit concurrent channels per client.
- Restrict payload sizes and allowed command types.
- Cap handler concurrency.
- Set buffer limits and overflow policies.
- Set per-command timeouts and channel idle timeouts.
- Monitor payloads received/sent, demand, processing latency, and cancellations.
- Prevent clients from amplifying load by opening unlimited new channels.

The client side must also protect its UI and memory. If the server emits events faster than rendering capacity, the client can coalesce updates or display only the latest state if business logic permits.

### Observing Demand and Latency

Useful metrics include:

| Metric | What to detect |
|---|---|
| Active channels | Current count of bidirectional sessions |
| Command payloads received | Client sending rate |
| Event payloads emitted | Server sending rate |
| Command processing time | Slow handler or dependency |
| Running inner publishers | Actual concurrency level |
| Buffer depth/overflow | Source emitting faster than consumer |
| Cancel/timeout counts | Clients leaving sessions or unstable connections |
| Dropped payloads | Data loss level under policy |

Do not monitor only total frame counts. Separate direction and route to identify which side is slow.

## 10. Testing Bidirectional Flow Control

Request-channel tests must verify that both directions can progress independently and do not send beyond granted demand.

| Scenario | Expected Result |
|---|---|
| Client opens channel with initialN = 2 | Server emits at most two response payloads before additional demand |
| Server has not yet granted demand for next command | Client does not send payloads beyond demand |
| Client sends REQUEST_N(3) | Server is allowed to send up to three more response payloads |
| Server sends REQUEST_N(4) | Client is allowed to send up to four more commands after the opening payload |
| Credit exhausted in server → client direction | Server waits; client → server direction can still proceed if credit remains |
| Credit exhausted in client → server direction | Client waits; server can still send responses if credit remains |
| Client half-closes command input | Server can still send remaining responses |
| Client cancels channel | Entire interaction ends and related work receives cancellation |
| Hot source emits beyond sending capacity | Buffer/drop/latest policy enforces bounds properly |
| Handler processes sequentially | Command ordering is preserved |
| Handler processes concurrently | Concurrency stays within limit and ordering matches contract |

### Testing Handlers with StepVerifier

Command processing order can be tested at the service/controller layer:

~~~java
@Test
void processesCommandsInOrder() {
    Flux<DeviceCommand> commands = Flux.just(
        new DeviceCommand("START"),
        new DeviceCommand("SET_SPEED"),
        new DeviceCommand("STOP")
    );

    Flux<DeviceEvent> events = commands.concatMap(deviceService::handle);

    StepVerifier.create(events)
        .expectNextMatches(event -> event.commandName().equals("START"))
        .expectNextMatches(event -> event.commandName().equals("SET_SPEED"))
        .expectNextMatches(event -> event.commandName().equals("STOP"))
        .verifyComplete();
}
~~~

This test verifies the pipeline emits events in order when the service returns one publisher per command. It does not yet test actual wire flow-control frames.

### Integration Testing with RSocket

For RSocket integration tests, use a real client/server in tests to verify:

1. Client opens request-channel and sends the first payload.
2. Server receives subsequent payloads only after appropriate demand is granted.
3. Client regulates server response count via initialN and REQUEST_N.
4. Server regulates client command count via REQUEST_N.
5. One direction running out of credit does not stall the other direction.
6. Half-closing one direction still allows receiving payloads in the remaining direction.
7. CANCEL terminates the entire channel and disposes publishers.
8. Buffers and concurrency limits enforce policies under rising load.

Protocol-level tests may need a subscriber controlling demand manually to observe incremental request(n) grants. In standard Spring applications, the runtime manages frames; test behavior via subscriptions, received payload counts, and cancellation rather than manually crafting frames in controllers.

## 11. Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Thinking initialN regulates both directions | One direction is improperly controlled | Remember initialN in REQUEST_CHANNEL grants server-to-client response demand |
| Only the client sends REQUEST_N | Server may receive commands beyond processing capacity | Server must also grant demand to client |
| Sharing a single credit counter | Both directions interfere with each other | Track demand independently per direction |
| Sending payloads with zero credit | Violates flow control | Wait for REQUEST_N from consumer |
| Treating REQUEST_N as a byte payload limit | Large payloads still cause memory pressure | Bound payload size separately |
| Using unbounded flatMap for commands | Too many concurrent operations, hard to preserve order | concatMap or bounded-concurrency flatMap |
| Using unbounded buffer for hot sources | Memory grows continuously when consumer is slow | Bounded buffer and overflow policy |
| Using CANCEL when only wanting to stop sending commands | Loses responses still needed | Complete the command publisher to half-close |
| Treating COMPLETE as canceling the entire channel | Loses ability to receive data in the other direction | COMPLETE closes only that side's sending direction |
| Not releasing resources on cancel | Handlers or subscriptions keep running | Propagate cancellation and close resources |
| Treating backpressure as a rate limit | Burst traffic can still cause heavy load | Combine credit, concurrency, and rate limits |

## Conclusion

Request-channel is a bidirectional interaction, so flow control must be understood as two independent demand mechanisms. The client uses initialN and REQUEST_N to regulate payloads sent back by the server; the server uses REQUEST_N to regulate subsequent payloads sent by the client. Each direction consumes its own credit and can pause without forcing the other direction to stop.

When implementing with Spring and Reactor, Subscription demand is mapped by the RSocket runtime into protocol-level flow control. Choose concatMap when order must be preserved, bound concurrency when processing in parallel, place bounded buffers on hot sources, and distinguish half-closing via COMPLETE from canceling the whole interaction via CANCEL.

A resilient realtime channel requires managing both directions: reception demand, emission rate, payload size, concurrency, timeouts, cancellation, and access control.
