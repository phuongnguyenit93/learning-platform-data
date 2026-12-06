# Receive demand and per-direction data throttling

Request-channel allows a client to send a stream of commands to a server while simultaneously receiving a stream of events from the server within the same RSocket interaction. These two streams can run at different speeds: the client may emit commands faster than the server processes them, while the server may also generate events faster than the client consumes them. Without bounding the amount of data in flight and queued, queues can grow, memory gets consumed, and latency steadily increases.

RSocket solves this problem through demand-based flow control. The receiver indicates how many more payloads it wants to receive; the sender only transmits within the granted demand. With request-channel, demand is managed independently per direction. The client grants demand for events sent back by the server; the server grants demand for commands sent up by the client. Properly understanding both directions of demand is foundational to designing reactive applications that do not get overloaded.

This lesson explains producers, consumers, `initialRequestN`, the `REQUEST_N` frame, how demand flows through Spring/Reactor, buffer choices when a data source cannot stop, and how to test a channel when both sides operate at different speeds.

## 1. What are demand and backpressure?

In Reactive Streams, a `Publisher` emits elements to a `Subscriber`. The subscriber receives a `Subscription` and calls `request(n)` to request up to `n` next elements. The publisher must not emit more elements than the total demand the subscriber has granted. When the subscriber no longer needs data, it can cancel the subscription.

Demand is the signal from consumer to producer. Backpressure is how pressure from consumption speed propagates backward to the emitting source so the source does not send data beyond what can be received.

For example, a server generates 100 events per second while a client can only process 20 events per second. If the server pushes every event into an unbounded queue, the queue grows by about 80 elements per second. Over time, latency and memory grow continuously. If the client only grants demand according to its processing capacity, the server must wait for the next demand before emitting more payloads on the stream.

```mermaid
flowchart LR
    P[Producer creates payload] -->|Payload per demand| C[Consumer processes]
    C -->|request n / REQUEST_N| P
    C -->|Slow or pauses granting demand| W[Producer waits]
    W -->|New demand arrives| P
```

Backpressure does not mean the producer must stop generating data at every layer. It is only effective end-to-end when components from source to subscriber respect demand. If the source is a callback, sensor, or blocking API that cannot pause, the application must still choose a buffering, dropping, sampling, or rejection policy.

## 2. Two request-channel directions have two separate demands

In request-channel, the same stream carries payloads in both directions. However, the consumer of each direction is a different party, so each direction has its own demand stream.

| Payload direction | Producer | Consumer | Who grants demand? |
|---|---|---|---|
| Client → Server (commands) | Client | Server | Server sends `REQUEST_N` to client. |
| Server → Client (events) | Server | Client | Client declares initial demand in `initialRequestN`, then sends `REQUEST_N` when needing more. |

Here is a common point of confusion: the `REQUEST_N` frame always travels from the consumer to the producer of the specific payload direction it regulates. Therefore, in a request-channel, both client and server can send `REQUEST_N` on the same stream ID, but each frame regulates a different data direction.

For example, in a device control session:

- The client sends `DeviceCommand` items; the server is the consumer for the client → server direction. The server requests more commands using `REQUEST_N`.
- The server emits `DeviceEvent` items; the client is the consumer for the server → client direction. The client requests more events using `REQUEST_N`.

```mermaid
flowchart TB
    subgraph Up[Client sends commands to server]
        CP[Client producer: Command] -->|PAYLOAD| SC[Server consumer]
        SC -->|REQUEST_N: need more commands| CP
    end
    subgraph Down[Server sends events to client]
        SP[Server producer: Event] -->|PAYLOAD| CC[Client consumer]
        CC -->|REQUEST_N: need more events| SP
    end
```

Both directions can progress concurrently. The client can pause requesting events while still sending commands if the server still has demand in the command direction; the server can also request more commands while waiting for the client to consume events. This does not mean the two directions are completely unrelated: they still belong to the same stream and are both affected when the stream is cancelled or the connection is closed.

## 3. `initialRequestN` in the request-channel opening frame

The client opens the interaction with a `REQUEST_CHANNEL` frame. This frame carries the client's initial payload and the `initialRequestN` field. That value represents the number of response payloads the client is initially ready to receive from the server—that is, demand for the server → client direction. The client's first payload is sent immediately inside the channel-opening frame; `initialRequestN` is not demand for the commands the client sends up.

After opening the channel:

1. The client sends `REQUEST_CHANNEL` with the first command and `initialRequestN` for returned events.
2. The server can send up to the number of response payloads requested by the client.
3. When needing more events, the client sends `REQUEST_N` on that stream.
4. To receive more commands from the client, the server sends `REQUEST_N` in the opposite direction.

`initialRequestN` is not the number of commands the client intends to send. It is the client's initial demand for response payloads emitted by the server. Demand for commands sent by the client will be granted afterward by the server via `REQUEST_N`.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_CHANNEL (command-1, initialRequestN=2)
    Note over C,S: Client grants demand for 2 events from server
    S-->>C: PAYLOAD (event-1)
    S-->>C: PAYLOAD (event-2)
    Note over S: Server needs new demand for next event
    C->>S: REQUEST_N (n=3)
    S-->>C: PAYLOAD (event-3)
    S-->>C: PAYLOAD (event-4)
    S-->>C: PAYLOAD (event-5)
    S->>C: REQUEST_N (n=2)
    Note over C: Server grants demand for next 2 commands
    C->>S: PAYLOAD (command-2)
    C->>S: PAYLOAD (command-3)
```

The diagram illustrates two independent demand counters. `initialRequestN=2` allows the server to emit the first two events. `REQUEST_N(n=3)` from the client grants three more events. `REQUEST_N(n=2)` from the server grants permission to receive the next two commands from the client.

## 4. How does `REQUEST_N` regulate payloads?

`REQUEST_N` carries the additional number of payloads the consumer wants to receive from the producer on a stream. The value `n` must be positive. Once the producer has emitted all currently available demand, it must wait for the consumer to request more before emitting the next payload in that direction.

A few points to remember:

- Demand is counted in payloads, not bytes.
- Each `REQUEST_N` applies to a specific stream ID and its corresponding producer → consumer direction.
- New demand is added to the remaining demand; it does not mean replacing all previous demand.
- A producer may emit fewer payloads than demand if the source does not have data yet.
- `REQUEST_N` does not require the producer to emit immediately; it only permits emitting more within the granted limit.
- `COMPLETE` or `ERROR` are stream lifecycle signals, not regular payloads constrained like `NEXT`.

For example, the client granted demand for 5 events. The server only has 2 events so far, so it emits 2 events. The remaining 3 demand units can still be used when the source produces more events. When the client requests 4 more, total remaining demand increases according to protocol rules.

In request-channel, the server can also grant demand for 5 commands to the client. If the client only has 3 commands so far, it can emit 3 and keep the remaining demand for later commands. The client must not emit payloads exceeding the demand granted by the server.

## 5. Demand at the protocol layer and Reactive Streams

In reactive Java, `Subscription.request(n)` is the Reactive Streams demand signal. RSocket maps that demand to protocol-layer flow control. When the client-side subscriber requests more responses, the runtime can send `REQUEST_N` to the server. When the server subscriber requests more commands, the runtime sends `REQUEST_N` to the client.

With Spring Messaging, developers typically work with `Flux<T>` rather than creating frames manually:

- `Flux<Command>` is the payload stream the client sends to the server.
- `Flux<Event>` is the payload stream the server returns to the client.
- Subscription and demand on each side are managed by the runtime, as long as the reactive pipeline preserves proper semantics.

```java
@Controller
class DeviceChannelController {

    private final DeviceService deviceService;

    DeviceChannelController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("device.control")
    Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
        // Process sequentially, prefetching only one command into the pipeline.
        return commands.concatMap(deviceService::handle, 1);
    }
}
```

`concatMap(..., 1)` enables sequential processing and limits prefetch to one element in this illustrative pipeline. If the handler calls a slow downstream system, it only continues consuming commands as processing progresses. If `flatMap` with high concurrency is used, the server can process many commands concurrently; in that case, concurrency must be bounded and result ordering clearly defined.

The client opens the request-channel using `RSocketRequester`:

```java
Flux<DeviceCommand> commands = Flux.fromIterable(List.of(
    new DeviceCommand("cmd-1", "SET_LEVEL", 30),
    new DeviceCommand("cmd-2", "SET_LEVEL", 50),
    new DeviceCommand("cmd-3", "STOP", 0)
));

Flux<DeviceEvent> events = requester
    .route("device.control")
    .data(commands)
    .retrieveFlux(DeviceEvent.class)
    .limitRate(8);

events.subscribe(this::handleEvent, this::handleError);
```

`Flux.fromIterable` is a source capable of emitting according to demand. In the response direction, `limitRate(8)` regulates how the subscriber requests data from upstream in batches. The RSocket runtime translates that demand into channel flow control. When a subscriber requests unbounded demand, the benefits of bounding demand downstream can be lost; therefore, how you subscribe and the operators in the pipeline must be reviewed.

The code snippet illustrates application-level APIs. A real application needs definitions for `DeviceCommand`, `DeviceEvent`, `DeviceService`, `handleEvent`, and `handleError`, along with an appropriate `RSocketRequester` configuration.

## 6. Bidirectional regulation in a concrete session

Suppose a client controls a device. The client can emit commands fast, but the server can only process one command at a time. At the same time, the server emits status events, while the client UI can only update at most 10 events per second.

We can design:

- The server requests commands from the client one at a time or in small batches, such as `REQUEST_N(n=1)` when it only wants sequential processing.
- The client initially grants a sufficient amount of response demand, such as 10 events.
- After the UI processes events and still has capacity to receive, the client sends additional `REQUEST_N`.
- If the server takes a long time to process a command, it delays granting demand for the next command.
- If the client UI slows down, it temporarily stops granting more response demand.

```mermaid
sequenceDiagram
    participant C as Client UI
    participant S as Device Server
    C->>S: REQUEST_CHANNEL (command-1, initialRequestN=2)
    S-->>C: PAYLOAD (state-1)
    S-->>C: PAYLOAD (state-2)
    S->>C: REQUEST_N (n=1) - server wants another command
    C->>S: PAYLOAD (command-2)
    Note over S: Processing command-2; not granting new command demand yet
    C->>S: REQUEST_N (n=2) - client wants more state
    S-->>C: PAYLOAD (state-3)
    S-->>C: PAYLOAD (state-4)
    S->>C: REQUEST_N (n=1) - server ready for next command
    C->>S: PAYLOAD (command-3)
```

The frames in the example belong to the same stream. The `REQUEST_N` arrow from server to client regulates commands; the `REQUEST_N` arrow from client to server regulates state. Same frame name, yet directional meaning depends on who the consumer is.

## 7. Backpressure is neither rate limiting nor TCP flow control

Throttling mechanisms are related but not identical:

| Mechanism | Unit/Target | Purpose |
|---|---|---|
| RSocket demand (`REQUEST_N`) | Payloads on one stream and one direction | Consumer asks producer to emit a specific number of additional elements. |
| Reactive Streams backpressure | Elements in a publisher/subscriber pipeline | Propagates consumption demand backward through operators. |
| Rate limiting | Requests, events, or bytes per unit of time | Limits rate according to product/system policy. |
| TCP flow control | Bytes in the receive window | Prevents TCP sender from overflowing peer's receive buffer. |
| Congestion control | Traffic on the network path | Adjusts transmission rate based on network congestion state. |

TCP can throttle bytes, yet does not know whether a command is more important than a telemetry event. RSocket demand throttles payload counts, yet does not automatically enforce byte limits if payload sizes vary widely. Rate limiting may be needed to protect a database or downstream API even when a subscriber keeps granting demand quickly.

For example, a demand of 10 payloads might correspond to 10 small messages or 10 messages of several megabytes each. Therefore, in addition to demand, you need to limit payload size, frame size, total buffers, and processing resources.

## 8. When the source cannot stop: buffer, drop, and sampling

Backpressure works best when the emitting source can pause or only generate items on demand. Some sources lack that capability: device callbacks, event listeners, third-party SDKs, or sensor data streams. In those cases, the application must choose how to handle data arriving faster than the consumer.

| Policy | Behavior | Suitable for |
|---|---|---|
| Bounded buffer | Stores up to a maximum number of elements; when full, signals error or applies overflow policy | Commands that need order preserved, provided rejection on overload is acceptable |
| Drop latest | Discards new elements when consumer is not ready | Update data that can be lost where queued items are more valuable |
| Drop oldest | Discards old elements to keep the newest data | Continuous snapshots/state where newer data supersedes older data |
| Latest | Retains only the most recent value | Position, temperature, or UI state not needing every intermediate sample |
| Sampling/throttling | Forwards only a subset of data periodically | High-frequency telemetry, charts, or monitoring |
| Reject/load shed | Refuses new items when limit exceeded | Commands or tasks that cannot be buffered safely |

There is no single overflow policy suitable for every payload type. For fund-transfer or configuration-update commands, dropping can cause business errors. For temperature displayed on a dashboard, keeping the latest value is usually more useful than storing every old sample.

If using a buffer, set limits and metrics for pending item count, overflow count, dropped item count, and wait time. An unbounded buffer merely turns overload into an out-of-memory error occurring later.

## 9. Choosing demand and prefetch sizes

Demand that is too small increases the number of `REQUEST_N` exchanges and can reduce throughput when network latency is high. Demand that is too large lets many payloads enter the system at once, increasing memory usage and wait times if the consumer is slow.

When choosing demand batch sizes, consider:

- Average and p95/p99 processing time of a payload.
- Network latency between both endpoints.
- Payload size and number of concurrent streams.
- Parallel processing capability of the handler.
- Memory allocated for buffers and queues.
- Tolerance for stale data, data loss, or command rejection.

`limitRate` and prefetch in Reactor can help tune how a subscriber requests data in batches. For example, `limitRate(32)` might suit a consumer processing in small batches; `concatMap(..., 1)` fits when sequential processing is desired. These are not universal optimal numbers: benchmark with realistic workloads and observe latency, throughput, queue depth, and memory.

Do not increase demand just to make average throughput look higher if p99 latency and queue depth spike sharply. The goal is to keep producer and consumer balanced under both normal load and traffic spikes.

## 10. Cancellation, completion, and errors with demand

Demand determines how many `NEXT` payloads a producer is allowed to emit. It does not replace stream lifecycle signals:

- `PAYLOAD` with the `COMPLETE` flag signals one side has finished its sending direction. The remaining side can continue sending payloads.
- `CANCEL` cancels the interaction when the initiator no longer wants to continue receiving data.
- `ERROR` terminates the stream due to an error.
- When a stream is cancelled or errors, subscriptions and resources bound to both directions must be released.

For example, the client has sent all commands yet is still waiting for the server to emit final results. The client completes the command sending direction; the server can continue emitting responses until completion. If the client leaves the screen and no longer needs responses, it cancels the channel; the server needs to stop subscriptions or work that is no longer needed.

Do not use zero demand as a substitute for cancellation or session timeout. If data is no longer needed, explicitly cancel the stream. If processing is only temporarily slow, stop granting additional demand and resume when the consumer is ready.

## 11. Observing demand and backpressure

To know which direction of a channel is bottlenecked, separate metrics across the two payload streams:

| Suggested metric | Meaning |
|---|---|
| `channel_commands_received_total` | Number of commands the server received from the client. |
| `channel_commands_processed_total` | Number of commands the server finished processing. |
| `channel_events_emitted_total` | Number of events the server emitted back to the client. |
| `channel_events_consumed_total` | Number of events the client finished processing at the application layer. |
| `channel_command_queue_depth` | Number of commands waiting for the server to process. |
| `channel_event_buffer_depth` | Number of events waiting for the client to consume. |
| `channel_overflow_total` | Number of times buffers filled or sources were rejected. |
| `channel_cancelled_total` | Number of cancelled channels. |
| `channel_processing_latency` | Processing duration of commands/events per direction. |

If the command queue grows while the event buffer remains stable, the server may be processing commands slowly or the client is emitting commands too fast. If the event buffer grows, the client is consuming responses slowly or the server is emitting events under a policy that does not respect demand. If both grow, examine overall load, concurrency, event loop, and downstream dependencies.

RSocket `REQUEST_N` is a protocol-level control frame; applications typically observe demand via Reactor metrics, hooks, or runtime logs depending on the implementation. There is no need to log every frame in production under high traffic; tracing/packet-level logging should be enabled selectively for investigation.

## 12. Testing per-direction throttling

A request-channel test must verify both demand directions independently. Cases to include:

1. Client grants an initial response demand of only 2; server does not emit a third event before receiving an additional `REQUEST_N`.
2. Server grants a command demand of only 1; client does not emit a second command before new demand arrives.
3. Client consumes events slowly yet can still send commands if the server has demand in the reverse direction.
4. Server processes commands slowly; server-side queue does not grow without bound.
5. Callback source emits faster than demand; overflow policy is enforced properly.
6. Client cancels channel; server stops work and releases subscriptions.
7. One direction completes naturally; the remaining direction is allowed to complete per contract.
8. An error in one handler is propagated and recorded properly without mixing metrics between the two directions.

### 12.1. Testing demand with StepVerifier

`StepVerifier` lets you start with zero demand, then request specific numbers of elements. Example testing a response publisher:

```java
StepVerifier.create(eventFlux, 0)
    .thenRequest(2)
    .expectNext(event1, event2)
    .thenRequest(1)
    .expectNext(event3)
    .thenCancel()
    .verify();
```

This snippet tests that the publisher obeys demand at the Reactor layer. To test the RSocket protocol, run real client/server integration tests and verify the server does not emit beyond the demand granted across the channel. You can instrument publishers on both sides or enable frame logging in the test environment.

### 12.2. Testing a source faster than the consumer

Create a fast producer and a slow consumer to verify the buffer policy. For commands, verify the queue is bounded and that when full the system rejects or reports an error per contract. For droppable telemetry, check the dropped item count and verify the latest value is still delivered if the latest policy is chosen.

Do not merely assert that the test finishes successfully. Verify requested counts, emitted counts, processed counts, dropped counts, and pending counts.

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `initialRequestN` is the number of commands the client will send. | It is the client's initial demand for server → client response payloads. |
| Only the client sends `REQUEST_N`. | The server also sends `REQUEST_N` to request more commands from the client. |
| One `REQUEST_N` regulates both directions. | Each frame applies to a specific stream and a specific producer → consumer direction. |
| Demand is a byte count. | Demand counts payloads; payload sizes must be bounded separately. |
| Backpressure automatically slows down every data source. | Sources that cannot pause require bounded buffers, dropping, sampling, or rejection. |
| Increasing demand always improves performance. | Large demand can increase buffering, memory usage, and tail latency. |
| `limitRate` is a per-second rate limit. | `limitRate` adjusts batched requesting; time-based rate limiting is a different policy. |
| `COMPLETE` means the entire channel is closed. | It completes the sender's emission direction; the other direction can continue. |
| Not granting more demand equals cancelling the stream. | Pausing demand keeps the stream alive; `CANCEL` cancels the interaction. |

## 14. Workflow for designing demand in a channel

When designing a request-channel, follow this sequence:

1. Identify payloads in each direction: what does the client send, what does the server return?
2. Identify the producer and consumer in each direction.
3. Choose initial demand for the response stream via `initialRequestN` based on client consumption capacity.
4. Decide when the server grants `REQUEST_N` for the command stream.
5. Ensure source publishers respect demand; otherwise, choose bounded buffering/dropping/rejection.
6. Choose concurrency and prefetch based on business order, latency, and resources.
7. Define behavior when one direction completes, errors, or is cancelled.
8. Measure queue depth, overflow, latency, and throughput separately for each direction.
9. Test with fast producers, slow consumers, and network latency.

## 15. Conclusion

Request-channel is a bidirectional interaction yet has two independent demand flows. The client is the producer of commands and consumer of events; the server is the consumer of commands and producer of events. The server sends `REQUEST_N` to request more commands from the client. The client declares `initialRequestN` when opening the channel and sends subsequent `REQUEST_N` frames to request more events from the server.

In Java/Spring, Reactive Streams and Reactor propagate demand across publishers/subscribers, while the RSocket runtime maps that demand to protocol flow control. Backpressure only protects the system when data sources respect demand; sources that cannot stop still require bounded buffers, dropping, sampling, or rejection. Tune demand to actual processing capacity and measure each direction separately so the channel maintains steady throughput without creating unbounded queues.
