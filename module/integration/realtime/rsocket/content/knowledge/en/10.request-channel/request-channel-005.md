# Completing one direction while the other continues

## Lesson objectives

RSocket request-channel enables two peers to exchange two payload streams simultaneously within the same interaction. These two streams have independent lifecycles: one side can stop sending and signal completion while the other side continues sending data.

After this lesson, you can:

- Distinguish the request stream from requester to responder from the response stream in the opposite direction.
- Explain the meaning of completing each direction separately in request-channel.
- Design a client that sends a finite set of commands while continuing to receive emitted events or progress.
- Recognize the differences between complete, cancel, and error.
- Avoid accidentally terminating the entire channel when only wanting to stop emitting data in one direction.
- Test the bidirectional lifecycle and handle backpressure in Spring Boot/Reactor applications.

## Two independent streams in a request-channel

In request-channel, the requester opens a bidirectional interaction:

- **Request direction:** the requester sends payloads to the responder.
- **Response direction:** the responder sends payloads back to the requester.

You can think of the two streams as two separate data paths:

```mermaid
flowchart LR
    C[Requester / Client]
    S[Responder / Server]
    C -->|Request stream| S
    S -->|Response stream| C
```

The two streams belong to the same channel, yet completing one stream does not automatically complete the other. Once the requester has sent all its data, it can signal completion of the request direction. The responder can still emit additional results, statuses, or events on the response direction.

Similarly, the responder can finish emitting its responses and signal completion of the response direction while the requester continues sending payloads. This is useful when the server only needs to send an initialization notice or a finite set of results while the client continues sending control or telemetry data.

| Data direction | Sender | Receiver | When that direction completes |
|---|---|---|---|
| Request | Requester | Responder | Requester sends no more payloads; responder can still send responses |
| Response | Responder | Requester | Responder sends no more payloads; requester can still send requests |

The channel ends normally when both directions have completed. If the channel is cancelled, raises a terminal error, or the connection is closed, the lifecycle can end before both sides complete in the normal way.

## Example: client finishes sending commands yet keeps receiving progress

A report-processing task is a clear example. The client sends a list of commands to run. After sending the list, the client has no more input payloads, yet the server still needs time to process and emit events such as `QUEUED`, `PROCESSING`, `SUCCEEDED`, or `FAILED`.

Timeline:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: Command 1
    S-->>C: Accepted 1
    C->>S: Command 2
    S-->>C: Accepted 2
    C->>S: Request direction COMPLETE
    Note over C,S: Client has finished sending commands
    S-->>C: PROCESSING
    S-->>C: Progress 60%
    S-->>C: SUCCEEDED
    S-->>C: Response direction COMPLETE
```

The important point is that the client completed its command-emitting publisher, yet kept the subscription receiving events. The input publisher emitting `onComplete` does not mean the response Flux must end immediately.

### Data model

The example uses simple records:

```java
record JobCommand(
    String jobId,
    String operation
) {}

record JobEvent(
    String jobId,
    String state,
    int progress
) {}
```

A command describes the operation the client wants the server to perform. An event describes the status or progress the server sends back.

### Server side with Spring Boot

The handler can process all commands first, then continue emitting status events until the job reaches a terminal state:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
class JobChannelController {

    private final JobService jobService;

    JobChannelController(JobService jobService) {
        this.jobService = jobService;
    }

    @MessageMapping("jobs.execute")
    Flux<JobEvent> execute(Flux<JobCommand> commands) {
        Flux<JobEvent> acknowledgements = commands
            .concatMap(jobService::acceptAndAcknowledge);

        return acknowledgements.concatWith(
            jobService.watchUntilTerminal()
        );
    }
}
```

In this example:

1. Spring supplies the request payloads as `Flux<JobCommand>`.
2. `concatMap` processes the commands one by one and emits corresponding acknowledgements.
3. When the `commands` publisher completes, the `acknowledgements` portion also completes.
4. `concatWith` switches to the status-watching publisher.
5. `watchUntilTerminal()` continues emitting events until the job finishes.

Thus, the request direction can complete first while the response direction keeps emitting subsequent events. The `watchUntilTerminal()` method here represents an independent state source; in real implementations, this source must be able to read the current state or stored history so it does not miss events emitted before watching starts.

### Client side

The client sends a finite publisher:

```java
Flux<JobCommand> commands = Flux.just(
    new JobCommand("report-42", "LOAD_DATA"),
    new JobCommand("report-42", "BUILD_FILE"),
    new JobCommand("report-42", "PUBLISH")
);

Flux<JobEvent> events = requester
    .route("jobs.execute")
    .data(commands)
    .retrieveFlux(JobEvent.class);

events.subscribe(
    event -> System.out.println(
        event.state() + " - " + event.progress() + "%"
    ),
    error -> System.err.println("Channel failed: " + error),
    () -> System.out.println("Response direction completed")
);
```

When the subscription starts, the RSocket requester sends the commands. `Flux.just(...)` emits all three elements and completes. The client continues receiving events emitted by the server through `events`. The completion callback of `events` only runs when the response direction ends.

In a real application, use a subscription management mechanism aligned with the application lifecycle instead of creating ad-hoc subscriptions inside every business method.

## The reverse case: server finishes sending while client continues sending

A channel can also finish the response direction first. For example, a client opens a device session and keeps sending telemetry for several minutes. The server only needs to send a single `SESSION_READY` message or an initial configuration set; afterward, the server has no more response data to send on that channel.

Conceptual diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Open channel
    S-->>C: SESSION_READY
    S-->>C: Response direction COMPLETE
    Note over C,S: Server has finished sending responses
    loop While session remains active
        C->>S: Telemetry
        C->>S: Control command
    end
    C->>S: Request direction COMPLETE
```

When building this case, the handler must continue consuming and processing the request publisher after the response publisher completes. The response publisher completing is not a signal to unsubscribe from or cancel the request stream. Check how the adapter/framework manages the inbound publisher subscription and ensure the request-processing work has a clear lifecycle.

Do not use a response subscription cancellation operation to simulate the server completing only the response direction. Cancelling the subscription on the requester side can send a CANCEL signal for the entire interaction and cause both directions to stop.

## How do complete, cancel, and error differ?

This is a common pitfall when writing reactive applications.

| Signal | Meaning | Impact on the channel |
|---|---|---|
| One-way complete | Sender confirms there are no more payloads in that direction | Opposite direction can still continue |
| Cancel | Requester no longer wants to continue the interaction | Channel is cancelled; peer must stop related work and release resources |
| Error | Interaction encounters a terminal error | Channel ends due to error; other side receives error signal per protocol |
| Connection close | Transport is no longer active | Channels using the connection are affected |

In Reactor, completing the input publisher is typically expressed via `onComplete`. For request-channel, that is the signal ending the request-sending direction. It differs from downstream calling `cancel()`.

Examples:

- `Flux.just(a, b, c)` emits three commands and completes: the requester has finished sending the request direction.
- The user closes the screen and the application disposes the response-receiving subscription: this may cancel the entire channel.
- The server encounters an unrecoverable error while processing the channel: emits an error and ends the interaction.

If you need to stop sending commands while still wanting to receive results, let the request publisher complete normally. Do not cancel the response publisher subscription to achieve that goal.

## Backpressure still operates per direction

Both sides can emit data at different speeds. The requester may send commands quickly while the responder processes slowly. In the reverse direction, the responder may emit events faster than the requester can consume them.

RSocket uses a demand mechanism to regulate flow. With request-channel, both directions need observation:

- The requester must respect command emission rate and responder processing capacity.
- The responder must respect event emission rate and requester consumption capacity.
- Once one direction has completed, there are no new payloads in that direction; demand and activity in the remaining direction still must be managed until the channel ends.

In Reactor, operators such as `limitRate`, `onBackpressureBuffer`, or `onBackpressureDrop` can participate in stream design, yet each operator has its own semantics and cost. In particular, unbounded buffers can increase memory consumption if a producer is continuously faster than a consumer.

Set clear queue limits, define overload behavior, and choose policies appropriate for the data. Business commands may require rejection or durable persistence; telemetry may allow coalescing or dropping some samples depending on requirements.

## Common design mistakes

### Assuming one direction completing means the channel is closed

This is the core misunderstanding. The request direction and response direction can end at different times. Relying solely on the input publisher's complete callback to conclude there are no more response events is wrong.

### Using cancel to stop one direction

Cancel expresses that the requester wants to terminate the interaction. If you only want to stop sending request payloads, complete the request publisher. Keep the response subscription to continue receiving data.

### Using a response publisher that depends entirely on the request publisher

For example, `commands.map(...)` produces responses whose element count and lifecycle are tied directly to the request. This works when each command produces exactly one response, but it cannot independently emit progress after the request finishes.

When you need to emit events after receiving all commands, append an independent state source, as in the `concatWith(jobService.watchUntilTerminal())` example.

### Missing events when starting to watch late

If `watchUntilTerminal()` only emits realtime events without storing state, events may be emitted before the publisher is subscribed. Store current state, use bounded replay, or provide event history with sequence numbers/cursors.

### Failing to release resources when the channel is cancelled

When the requester cancels or the connection closes, timers, internal subscriptions, queues, and related resources must be cleaned up. Use appropriate lifecycle hooks such as `doFinally` on the right publisher and ensure cleanup is idempotent.

## Testing the bidirectional lifecycle

A good test must independently verify the completion timing of each direction. Do not check only event contents.

Scenarios to include:

1. Request publisher emits several commands and completes; response publisher keeps emitting more events.
2. Response publisher emits finitely and completes; request publisher continues sending data as designed.
3. Both directions complete normally and the channel releases resources.
4. Requester cancels before response completes; server stops related work.
5. One side emits an error; the remaining side receives the error outcome and stops emitting data.
6. Slow consumer; backpressure or buffer policies operate within limits.

`StepVerifier` can be used to verify the response Flux:

```java
StepVerifier.create(events)
    .expectNextMatches(event ->
        event.state().equals("ACCEPTED")
    )
    .expectNextMatches(event ->
        event.state().equals("PROCESSING")
    )
    .expectNextMatches(event ->
        event.state().equals("SUCCEEDED")
    )
    .verifyComplete();
```

This test verifies the response sequence and that the response direction completes. To verify that the request direction completed earlier, add a separate observation signal to the command publisher, such as `doOnComplete`, and synchronize assertions in the test. Do not infer the request completion timing solely from the response Flux ending.

## Runtime observability

When investigating a prematurely closed channel, record separate milestones:

- When the request publisher is subscribed, emits its last element, and completes.
- When the response publisher emits its last event and completes.
- When a cancel, error, or connection close occurs.
- Payload counts per direction, processing latency, and queued items.
- Channel/trace ID or correlation ID to correlate logs on both sides.

Log names should clearly indicate direction, such as `request-direction-complete` and `response-direction-complete`. A generic log line like `channel-complete` can be misleading when in fact only one direction has ended.

## Design checklist

Before implementing a request-channel with different bidirectional lifecycles, determine:

1. Which party emits data in each direction?
2. What condition causes the request direction to complete?
3. What condition causes the response direction to complete?
4. After one direction completes, how long does the remaining direction need to continue?
5. Who is responsible for cancelling the channel when a user leaves a session or a job is aborted?
6. Are events stored or replayed if the consumer reconnects?
7. How are backpressure, queue limits, and cleanup handled?

Use request-channel when both sides genuinely need to exchange streaming data. Independent completion per direction naturally models sessions where one side finishes sending first while the other side still has data to transmit.
