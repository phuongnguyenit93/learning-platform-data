# Emitting Data with Reactor Sinks and Handling Emission Failures

In a realtime application, data can arrive from device callbacks, library listeners, message brokers, or a background worker thread. These sources typically emit data imperatively: when an event occurs, they call a method to push a value. Meanwhile, the rest of the application uses Reactor with `Mono` and `Flux`. **Reactor Sinks** act as a bridge that lets the application programmatically emit reactive signals and expose a `Flux` or `Mono` for other components to subscribe to.

Calling `tryEmitNext` does not guarantee that the value has reached every subscriber. A sink returns `Sinks.EmitResult` to describe the status at the moment of emission. The producer must interpret that result and decide whether to keep, retry, drop, log, or terminate the stream. If emission results are ignored, the application can lose events when buffers fill up, emit concurrently in an invalid way, or keep sending into a terminated sink.

This lesson focuses on choosing the right sink type, emitting data, interpreting each failure status, and integrating event streams into Spring RSocket request-stream.

After this lesson, you will be able to:

- Explain the role of `Sinks` in a Reactor pipeline.
- Choose `Sinks.One` or `Sinks.Many` based on element count and subscriber count.
- Distinguish unicast, multicast, direct, and replay sinks.
- Use `tryEmitNext`, `tryEmitComplete`, and `tryEmitError`.
- Handle `OK`, `FAIL_OVERFLOW`, `FAIL_ZERO_SUBSCRIBER`, `FAIL_CANCELLED`, `FAIL_TERMINATED`, and `FAIL_NON_SERIALIZED`.
- Design overflow, retry, and multi-producer serialization policies.
- Connect `Sinks.Many` to `@MessageMapping` and RSocket request-stream.
- Test emission results and cancellation with StepVerifier.

## 1. What Problem Do Sinks Solve?

A `Flux` usually describes how to produce data from a source: reading a database, making an HTTP call, receiving messages, or combining publishers. Sometimes, however, data is pushed in from outside the pipeline. For example:

- A device library invokes a callback when a new reading arrives.
- A broker listener receives an event.
- A background task finishes computing a status.
- An imperative API calls `publish(event)` to notify subscribers.
- An RSocket server needs to push realtime data to subscribed clients.

You can use `Sinks` to create a publisher that can be emitted to manually:

~~~java
Sinks.Many<String> sink =
    Sinks.many().multicast().onBackpressureBuffer();

Flux<String> events = sink.asFlux();

Sinks.EmitResult result = sink.tryEmitNext("connected");
~~~

`asFlux()` provides a view for downstream components to subscribe to. The producer calls `tryEmitNext` to emit an element. The sink validates state and returns an `EmitResult` rather than letting the application call `Subscriber.onNext` directly.

~~~mermaid
flowchart LR
    A[External callback] --> B[Publisher service]
    B --> C[Sinks.Many]
    C --> D[asFlux]
    D --> E[Reactor operators]
    E --> F[RSocket request-stream]
    F --> G[Remote client]
    C --> H[EmitResult]
    H --> I[Success or failure policy]
~~~

`Sinks` are suitable when the application needs an imperative emission point that can be consumed as a Publisher. If the data source is already a `Flux` or `Mono`, compose that publisher directly whenever possible; there is no need to wrap every reactive source in a sink.

## 2. Choosing Sinks.One or Sinks.Many

Reactor provides two main sink groups:

| Type | Element Count | View | Use Case |
|---|---:|---|---|
| `Sinks.One<T>` | At most one value | `Mono<T>` | Result of an asynchronous operation |
| `Sinks.Empty<T>` | Emits no values | `Mono<T>` | Only needs complete or error |
| `Sinks.Many<T>` | Multiple values | `Flux<T>` | Event stream, broadcast, or queue |

### Sinks.One for a Single Result

~~~java
Sinks.One<PaymentReceipt> resultSink = Sinks.one();

Mono<PaymentReceipt> result = resultSink.asMono();

resultSink.tryEmitValue(
    new PaymentReceipt("payment-42", "APPROVED")
);
~~~

`Sinks.One` can emit one value, complete empty, or emit an error. Once it receives a terminal signal, the sink cannot be used to emit a second result.

### Sinks.Empty for Complete or Error

~~~java
Sinks.Empty<Void> completionSink = Sinks.empty();

Mono<Void> completion = completionSink.asMono();

completionSink.tryEmitEmpty();
~~~

Use `Sinks.Empty` when you need to represent an operation completing with no response value.

### Sinks.Many for Event Streams

~~~java
Sinks.Many<PriceTick> priceSink =
    Sinks.many().multicast().onBackpressureBuffer(128);

Flux<PriceTick> prices = priceSink.asFlux();
~~~

`Sinks.Many` is suitable when multiple events are emitted over time and one or more subscribers need to receive them. You must choose the right subscriber, replay, and backpressure policies before putting a sink into production.

## 3. Types of Sinks.Many

No single sink fits every scenario. The differences lie in subscriber count, behavior with late subscribers, and how demand is handled.

| Factory | Subscribers | Data Arriving Before Subscriber | Backpressure and Replay |
|---|---|---|---|
| `many().unicast().onBackpressureBuffer()` | One | Buffered | Honors the single subscriber's demand |
| `many().multicast().onBackpressureBuffer()` | Many | Bounded warm-up buffer | Honors slowest demand, with buffer |
| `many().multicast().directBestEffort()` | Many | Not buffered | Slow subscribers can miss items |
| `many().multicast().directAllOrNothing()` | Many | Not buffered | If one subscriber lacks demand, emission is rejected for all |
| `many().replay().limit(n)` | Many | Stores history | New subscribers receive up to the last n items |
| `many().replay().all()` | Many | Stores entire history | Unbounded history replay |

### Unicast: Single Consumer

~~~java
Sinks.Many<WorkItem> workQueue =
    Sinks.many().unicast().onBackpressureBuffer();
~~~

Unicast allows only one subscriber to subscribe to `asFlux()`. Elements emitted before the subscriber subscribes are retained in a queue and emitted once the subscriber begins requesting data.

The default queue can be unbounded. If the producer is faster than the consumer for an extended period, memory can grow continuously. Under heavy load, provide a bounded queue and support single-producer/single-consumer semantics per the API contract. When the queue is full, the producer must handle being unable to accept more elements.

### Buffered Multicast: Multiple Consumers

~~~java
Sinks.Many<PriceTick> broadcast =
    Sinks.many().multicast().onBackpressureBuffer(128);
~~~

Multicast sends new elements to current subscribers. It is not a replay sink: new subscribers do not automatically receive the full history emitted prior to subscribing. When multiple subscribers have different speeds, the sink must honor the slowest demand and buffer the difference.

`bufferSize` limits the buffering capacity. If a subscriber is overly slow and the buffer runs out of space, `tryEmitNext` can return `FAIL_OVERFLOW`. The producer needs a clear policy for that situation.

Multicast automatically cancels by default when all subscribers unsubscribe. If the sink needs to remain alive so new clients can subscribe later, configure `autoCancel`:

~~~java
Sinks.Many<PriceTick> broadcast =
    Sinks.many().multicast().onBackpressureBuffer(128, false);
~~~

When `autoCancel` is set to false, the sink does not close just because the last subscriber cancelled. The application must still call complete/error when the event source's lifecycle ends.

### DirectBestEffort: Prioritizing Fast Subscribers

~~~java
Sinks.Many<PriceTick> liveTicks =
    Sinks.many().multicast().directBestEffort();
~~~

If a subscriber has no demand, that subscriber may miss the new element; subscribers with demand still receive it. If no subscriber has demand to receive, the emission returns `FAIL_OVERFLOW`.

This is the choice for continuously updating data where new values can replace old ones, such as current location or spot market prices. Do not use it for payment commands, transactions, or events that every consumer must receive in full.

### DirectAllOrNothing: All Receive or None Receive

~~~java
Sinks.Many<DomainEvent> coordinated =
    Sinks.many().multicast().directAllOrNothing();
~~~

If any subscriber lacks demand, the emission is rejected for all subscribers. Subscribers are not terminated just because that emission failed; the producer receives the result and decides the next policy.

Use this when subscribers must observe the same set of events or when the producer needs to know if any subscriber is falling behind. Keep in mind that `FAIL_OVERFLOW` here can occur even without a full queue; the cause is lack of demand.

### Replay: Bounded History Replay

~~~java
Sinks.Many<AuditEvent> recentEvents =
    Sinks.many().replay().limit(100);
~~~

A replay sink retains history and replays those elements to late subscribers before continuing with new data. You can bound it by element count or time duration:

~~~java
Sinks.Many<AuditEvent> recentEvents =
    Sinks.many().replay().limit(100);

Sinks.Many<AuditEvent> recentByTime =
    Sinks.many().replay().limit(Duration.ofMinutes(5));
~~~

`replay().all()` stores the entire history and can cause unbounded memory growth. Use it only when the number of elements is finite and controlled. For long-lived event logs, use a broker or storage with retention instead of keeping everything in a single process's heap.

## 4. Emitting Data with tryEmitNext

`tryEmitNext(value)` is the API for emitting an element and immediately returning `Sinks.EmitResult`. This is usually the right choice when the application wants to decide how to handle failures itself.

~~~java
Sinks.Many<String> sink =
    Sinks.many().multicast().onBackpressureBuffer(64);

Sinks.EmitResult result = sink.tryEmitNext("price-updated");

if (result.isSuccess()) {
    log.debug("Sink accepted the event");
} else {
    log.warn("Cannot emit event: {}", result);
}
~~~

Common `EmitResult` statuses:

| Result | Meaning | Handling Approach |
|---|---|---|
| `OK` | Sink accepted the signal | Record as accepted; does not mean every client has processed it |
| `FAIL_OVERFLOW` | Buffer/demand can no longer accept | Intentional drop, bounded retry, persist, or slow down producer |
| `FAIL_ZERO_SUBSCRIBER` | No subscribers and the sink cannot buffer the signal | Retain, drop per policy, or wait for subscribers |
| `FAIL_CANCELLED` | Sink was cancelled/disconnected by consumer | Stop emitting or create a new sink per lifecycle |
| `FAIL_TERMINATED` | Sink already completed or errored | Do not retry on a terminated sink |
| `FAIL_NON_SERIALIZED` | Multiple producers called concurrently without serialization | Serialize or retry contention within bounds |

Statuses can vary depending on the sink type. For example, unicast can buffer before a subscriber joins; direct multicast does not buffer before a subscriber joins. Do not infer one factory's behavior from another's.

### OK Does Not Mean Clients Have Received It

`OK` only indicates that the sink accepted the signal given its state at the moment of the call. Subscribers may process the element asynchronously afterward; a subscriber may also cancel immediately after the producer emits. Therefore, do not use an `OK` result as business transaction confirmation or confirmation that all RSocket clients received the data.

If the business requires processing confirmation, design a separate acknowledgement: for example, the client sends an ACK with the event ID, or the server records delivered/processed state in a store.

## 5. Emitting Terminal Signals

`Sinks.Many` can terminate with complete or error:

~~~java
Sinks.EmitResult completed = sink.tryEmitComplete();

Sinks.EmitResult failed =
    sink.tryEmitError(new IllegalStateException("Source unavailable"));
~~~

A terminal signal ends the publisher. Once a sink has completed or errored, it cannot be reused to emit new elements. Subsequent calls typically receive `FAIL_TERMINATED`.

Tie terminal signals to the data source's lifecycle:

- Call `tryEmitComplete()` when the source finishes normally.
- Call `tryEmitError(error)` when you want to terminate the entire stream with an error.
- Do not send `onError` for a single failed event if the stream can continue. In that case, represent the failure as event data, such as `PriceFeedStatus.UNAVAILABLE`.
- If the source needs to be restarted after a terminal signal, create a new sink and replace it in the connection/event manager with a clear lifecycle.

`FAIL_TERMINATED` indicates the producer is emitting into a publisher that has already ended. Retrying the same operation on the same sink cannot recover the stream.

## 6. Handling FAIL_OVERFLOW

`FAIL_OVERFLOW` means the sink cannot accept more elements under the current backpressure policy. The cause can be a full queue or a subscriber lacking demand, depending on the sink type.

You should not handle every overflow by calling `tryEmitNext` repeatedly in a loop. If the consumer remains slow, immediate retries will only repeat the failure and cause the producer to burn CPU.

Choose one of the policies suited to the data's semantics:

| Policy | When Appropriate | Trade-off |
|---|---|---|
| Drop latest | New events are less important than pending data | Loses newer updates |
| Drop oldest | Only the latest state is needed | Loses older history |
| Coalesce | Multiple events can be merged into one state | Requires a correct merge rule |
| Retry with backoff | Overflow is transient | Increases latency and requires bounds |
| Persist to broker/database | Events must not be lost | Adds I/O and replay mechanism |
| Reject producer | Caller can slow down or retry | Must propagate error back to caller |

Example returning an explicit result to the caller:

~~~java
public enum PublishStatus {
    ACCEPTED,
    BACKPRESSURED,
    NO_SUBSCRIBER,
    CLOSED,
    CANCELLED,
    CONCURRENT_EMISSION
}

public PublishStatus publish(PriceTick tick) {
    return switch (sink.tryEmitNext(tick)) {
        case OK -> PublishStatus.ACCEPTED;
        case FAIL_OVERFLOW -> PublishStatus.BACKPRESSURED;
        case FAIL_ZERO_SUBSCRIBER -> PublishStatus.NO_SUBSCRIBER;
        case FAIL_TERMINATED -> PublishStatus.CLOSED;
        case FAIL_CANCELLED -> PublishStatus.CANCELLED;
        case FAIL_NON_SERIALIZED -> PublishStatus.CONCURRENT_EMISSION;
    };
}
~~~

The caller can decide to proceed, write the event to a durable queue, or return an overload status. Do not turn `BACKPRESSURED` into `ACCEPTED` if the event was not actually accepted by the sink.

## 7. Handling FAIL_ZERO_SUBSCRIBER

`FAIL_ZERO_SUBSCRIBER` occurs when the sink has no subscribers and that sink type cannot store the element at the moment of emission. This is not necessarily a system error; there may simply be no clients watching yet.

The policy depends on business requirements:

- For transient telemetry, events can be dropped when there are no listeners.
- For latest state, store the most recent snapshot so clients can fetch it when connecting.
- For guaranteed-delivery events, write them to a broker/database and replay when subscribers arrive.
- For a stream only created after a client subscribes, defer starting the source until subscription time.

Distinguishing pre-subscriber behavior:

| Sink | When There Are No Subscribers Yet |
|---|---|
| Buffered unicast | Holds elements for the single subscriber to receive later |
| Buffered multicast | Has a bounded warm-up buffer |
| Direct multicast | Usually rejects emission immediately |
| Replay | Stores history for late subscribers to receive |

Do not rely on `currentSubscriberCount()` to guarantee the next emission will succeed. It is only a point-in-time snapshot; a subscriber may cancel or subscribe immediately after the check. Always handle the result of `tryEmitNext`.

## 8. Handling FAIL_TERMINATED and FAIL_CANCELLED

`FAIL_TERMINATED` means the sink previously received complete or error. Find the cause of the terminal signal and terminate the producer accordingly. Do not retry on the same sink.

`FAIL_CANCELLED` indicates the sink was cancelled/disconnected by consumers per the sink's semantics. This is usually a lifecycle signal: the subscriber or associated source is no longer active.

Lifecycle management example:

~~~java
public void stop() {
    Sinks.EmitResult result = sink.tryEmitComplete();

    if (result == Sinks.EmitResult.OK) {
        log.info("Event stream completed");
    } else if (result == Sinks.EmitResult.FAIL_TERMINATED) {
        log.debug("Event stream was already terminated");
    } else {
        log.warn("Cannot complete event stream: {}", result);
    }
}
~~~

Do not call complete when only a single RSocket subscriber cancels a request-stream if the sink still serves other subscribers. A single client's subscription and the shared sink's lifecycle have two different scopes.

## 9. Handling FAIL_NON_SERIALIZED with Multiple Producers

Default safe sinks detect concurrent calls from multiple threads. If two producers race to emit a signal at the same time, one emission may receive `FAIL_NON_SERIALIZED`. This prevents Reactive Streams violations and unpredictable downstream bugs.

There are three common ways to handle this:

1. Serialize emissions through a single executor or scheduler.
2. Synchronize the emission block if producers are few and the critical section is short.
3. Use `emitNext` with a failure handler that retries contention for a bounded duration.

Example synchronizing emission:

~~~java
public final class SerializedEventPublisher {

    private final Object emitLock = new Object();

    private final Sinks.Many<DomainEvent> sink =
        Sinks.many().multicast().onBackpressureBuffer(128);

    public Sinks.EmitResult publish(DomainEvent event) {
        synchronized (emitLock) {
            return sink.tryEmitNext(event);
        }
    }

    public Flux<DomainEvent> events() {
        return sink.asFlux();
    }
}
~~~

This approach serializes producers sharing `emitLock`. Keep the synchronized block short; do not perform I/O, call services, or wait on subscribers inside the lock.

If producers come from callbacks that may run on an event loop, avoid blocking operations in the critical section. Under high load, it is often better to push events into a bounded single-consumer producer queue and let a single producer call the sink.

Do not pick `Sinks.unsafe().many()` just to save a little overhead. Unsafe sinks disable concurrent producer detection and require the application to guarantee serialization of all signals itself. Only consider them inside internal components where call sources are tightly controlled; shared application APIs should keep the default safe sinks.

### Bounded Contention Retry

`emitNext(value, failureHandler)` can retry when requested by the failure handler. Reactor provides `Sinks.EmitFailureHandler.busyLooping(Duration)` to wait out contention for a bounded time:

~~~java
sink.emitNext(
    event,
    Sinks.EmitFailureHandler.busyLooping(Duration.ofMillis(500))
);
~~~

This is an example for brief, rare contention. Create a new handler per call; do not cache and reuse a `busyLooping` handler. Reactor recommends a practical timeout greater than 100 ms. Busy-looping consumes CPU while waiting, so it is unsuitable for masking prolonged contention or overflow caused by slow consumers.

`busyLooping` only helps resolve transient contention. It does not add buffer space on `FAIL_OVERFLOW`, reopen a terminated sink, or create new subscribers.

## 10. How tryEmitNext Differs from emitNext

| API | Result | When to Use |
|---|---|---|
| `tryEmitNext(value)` | Returns `EmitResult` immediately | When the application needs to decide every failure case itself |
| `emitNext(value, handler)` | Does not return `EmitResult`; handled by failure handler | When you want to use a built-in retry/failure policy |

`tryEmitNext` is usually easier to observe and control. `emitNext` is more convenient, but if the failure handler does not retry, Reactor applies default behavior for each error kind. For instance, overflow can terminate the sink with an error; `FAIL_NON_SERIALIZED` can throw `Sinks.EmissionException`.

Therefore, when you need business policies like persisting events, dropping latest, or returning a backpressure status to callers, prefer `tryEmitNext` and handle the result explicitly.

## 11. Integrating Reactor Sinks with RSocket request-stream

A Spring application can expose `Sinks.Many` as a request-stream. Each client calls the route to subscribe to events.

Event hub:

~~~java
@Component
public class PriceEventHub {

    private final Sinks.Many<PriceTick> sink =
        Sinks.many().multicast().onBackpressureBuffer(128, false);

    public Flux<PriceTick> watch() {
        return sink.asFlux();
    }

    public Sinks.EmitResult publish(PriceTick tick) {
        return sink.tryEmitNext(tick);
    }

    public void close() {
        sink.tryEmitComplete();
    }
}
~~~

RSocket controller:

~~~java
@Controller
public class PriceStreamController {

    private final PriceEventHub eventHub;

    public PriceStreamController(PriceEventHub eventHub) {
        this.eventHub = eventHub;
    }

    @MessageMapping("prices.watch")
    public Flux<PriceTick> watch() {
        return eventHub.watch();
    }
}
~~~

Client:

~~~java
Flux<PriceTick> ticks = requester
    .route("prices.watch")
    .retrieveFlux(PriceTick.class);
~~~

When a client subscribes, Spring binds the request-stream to the `Flux` provided by the sink. When the event hub calls `publish`, subscribed clients can receive data according to RSocket/Reactive Streams demand.

A client cancelling the stream cancels only its own subscription. Because the sink is shared and `autoCancel` is disabled, other clients can continue receiving events. The application must close the sink when the event source or application context terminates.

### Routing Emission Failures Back to the Producer

Do not ignore `EmitResult` when publishing:

~~~java
public void onExternalPrice(PriceTick tick) {
    Sinks.EmitResult result = eventHub.publish(tick);

    switch (result) {
        case OK ->
            metrics.increment("price.emit.accepted");
        case FAIL_OVERFLOW ->
            metrics.increment("price.emit.overflow");
        case FAIL_ZERO_SUBSCRIBER ->
            metrics.increment("price.emit.no-subscriber");
        case FAIL_NON_SERIALIZED ->
            log.warn("Concurrent price emission");
        case FAIL_CANCELLED, FAIL_TERMINATED ->
            log.debug("Price stream is no longer active: {}", result);
    }
}
~~~

This is the right place to decide whether to persist, drop, or report overload. Do not turn an internal sink emission failure directly into an RSocket response for an arbitrary client; that error belongs to the producer/event hub unless the application protocol explicitly specifies otherwise.

## 12. Backpressure in Sinks and RSocket

RSocket request-stream supports backpressure. The client sends demand via REQUEST_N; the server only emits response items up to the requested demand. When the response stream is built from `sink.asFlux()`, that demand propagates back into the Reactor pipeline.

However, an imperative source calling `tryEmitNext` does not automatically wait for demand. The sink must apply its own policy:

- Buffer a number of elements.
- Reject when the buffer is full.
- Drop elements according to direct sink semantics.
- Emit to fast subscribers and drop for slow subscribers.
- Use replay to retain a bounded history.

~~~mermaid
sequenceDiagram
    participant P as Event producer
    participant S as Reactor Sink
    participant R as RSocket responder
    participant C as RSocket client
    C->>R: REQUEST_STREAM
    R->>S: Subscribe to asFlux()
    C->>R: REQUEST_N demand
    P->>S: tryEmitNext(event)
    S->>R: onNext(event)
    R-->>C: PAYLOAD
    Note over S,P: If demand/buffer is insufficient,<br/>tryEmitNext can fail
    S-->>P: EmitResult
~~~

Do not assume `onBackpressureBuffer` after `asFlux()` can make an imperative producer wait indefinitely. If the producer cannot be slowed down, place a bounded buffer at the right boundary and handle overflow.

## 13. Choosing a Policy per Data Type

Not every event shares the same delivery requirements.

| Data | Sink Suggestion | Policy on Emission Failure |
|---|---|---|
| Latest market price | `directBestEffort()` or replay latest | Drop older updates, keep latest snapshot |
| High-frequency telemetry | Bounded-buffer multicast | Drop/sample under overload if business allows |
| Audit events | Bounded replay for short-lived subscribers, durable broker for storage | Persist before confirming |
| Business commands | Do not use a broadcast sink as the sole queue | Reject or persist, confirm per transaction |
| Single async result | `Sinks.One` | Emit once only, explicit terminal signal |
| Job queue for one consumer | Unicast with bounded queue | Reject or backpressure producer |

Sinks are in-memory structures within a single process. They do not guarantee data durability across restarts, do not generate client acknowledgements on their own, and do not replace a message broker when reliable delivery is needed.

## 14. Observability and Operations

Record emission and failure metrics by sink type and event stream:

- Total successful emissions (`OK`).
- Overflow count.
- Zero-subscriber count.
- `FAIL_NON_SERIALIZED` count.
- Emissions into a terminated/cancelled sink.
- Current subscriber count.
- Latency from producer event creation to client receipt.
- Count of events dropped or persisted for replay.

`currentSubscriberCount()` can be used for observability, but it is only a best-effort snapshot. Do not use it as the sole condition to skip checking `EmitResult`.

When logging, record the event ID, stream name, and emission status. Avoid logging entire payloads if the data contains sensitive information.

## 15. Testing Emission Success and Failure

### Testing Multicast Emission

~~~java
@Test
void emitsEventToSubscriber() {
    Sinks.Many<String> sink =
        Sinks.many().multicast().onBackpressureBuffer();

    StepVerifier.create(sink.asFlux())
        .then(() ->
            assertThat(sink.tryEmitNext("event-1"))
                .isEqualTo(Sinks.EmitResult.OK)
        )
        .expectNext("event-1")
        .then(() ->
            assertThat(sink.tryEmitComplete())
                .isEqualTo(Sinks.EmitResult.OK)
        )
        .verifyComplete();
}
~~~

The test confirms the subscriber receives the event and the stream completes normally.

### Testing Overflow with directAllOrNothing

~~~java
@Test
void reportsOverflowWhenSubscriberHasNoDemand() {
    Sinks.Many<Integer> sink =
        Sinks.many().multicast().directAllOrNothing();

    StepVerifier.create(sink.asFlux(), 0)
        .then(() ->
            assertThat(sink.tryEmitNext(1))
                .isEqualTo(Sinks.EmitResult.FAIL_OVERFLOW)
        )
        .thenRequest(1)
        .then(() -> sink.tryEmitComplete())
        .verifyComplete();
}
~~~

The subscriber subscribes without requesting elements yet. `directAllOrNothing` rejects the emission due to lack of demand and returns `FAIL_OVERFLOW`. The test then completes the sink and verifies the subscriber receives the terminal signal.

### Testing a Terminated Sink

~~~java
@Test
void rejectsEmissionAfterCompletion() {
    Sinks.Many<String> sink =
        Sinks.many().multicast().onBackpressureBuffer();

    assertThat(sink.tryEmitComplete())
        .isEqualTo(Sinks.EmitResult.OK);

    assertThat(sink.tryEmitNext("late-event"))
        .isEqualTo(Sinks.EmitResult.FAIL_TERMINATED);
}
~~~

This test confirms the producer cannot reuse the sink after completion.

### Testing Cancellation

~~~java
@Test
void cancellingFluxRemovesSubscriber() {
    Sinks.Many<String> sink =
        Sinks.many().multicast().onBackpressureBuffer(16, false);

    StepVerifier.create(sink.asFlux())
        .thenCancel()
        .verify();

    assertThat(sink.currentSubscriberCount()).isZero();
}
~~~

Subscriber cancellation does not necessarily terminate the sink. With multicast and `autoCancel=false`, a new subscriber can still subscribe and continue receiving events.

### RSocket Integration Testing

Beyond sink unit tests, run RSocket server/client tests to confirm:

- A client subscribes to the `prices.watch` route and receives events from the sink.
- When a client cancels the stream, that client's subscription is released.
- One slow client does not drop data for other clients if the sink policy requires all to receive.
- Overflow is recorded and handled properly.
- When the event source ends, the server sends a terminal signal to clients.
- Multiple producers do not produce unexpected `FAIL_NON_SERIALIZED` errors.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `OK` means every client has processed the event | `OK` only means the sink accepted the signal at emission time |
| All sinks buffer when there are no subscribers | Unicast/replay/multicast warm-up differ from direct sinks |
| Replay is always safe for long-running streams | Unbounded replay can hold the entire history in memory |
| `FAIL_OVERFLOW` always means a full queue | With direct sinks, it can be due to a subscriber lacking demand |
| Immediately retry every failure result | Overflow, terminal, and contention require different policies |
| `FAIL_NON_SERIALIZED` is a data error | It indicates competing emissions were not serialized |
| `emitNext` is always safer than `tryEmitNext` | `emitNext` applies a failure handler and default behavior; `tryEmitNext` lets you decide yourself |
| If a subscriber cancels, the shared sink must close | One subscriber's cancellation does not necessarily terminate the sink |
| Sinks guarantee durable delivery | Sinks are in-memory structures and do not replace a broker or persistent log |

## 17. Reactor Sinks Implementation Workflow

When introducing a sink into a realtime data flow, follow this order:

1. Identify which imperative source needs to emit data into Reactor.
2. Choose One or Many based on element count.
3. Choose unicast, multicast, direct, or replay based on subscriber count and data requirements.
4. Set buffer/replay bounds appropriate for event size and consumer speed.
5. Expose `asMono()` or `asFlux()` to downstream; do not share the sink object with every component.
6. Use `tryEmitNext` when you need control over every emission result.
7. Distinguish overflow, zero subscribers, cancellation, terminal state, and concurrent emission.
8. Serialize multiple producers or use bounded contention retry.
9. Define explicit drop, retry, reject, or persist policies for each event type.
10. Tie terminal signals to the event source's lifecycle.
11. Integrate the Flux view into `@MessageMapping` when serving request-stream to RSocket clients.
12. Measure emit results, subscriber counts, queue pressure, and latency; test cancellation and overflow.

Reactor Sinks bridge imperative data producers with reactive pipelines. To keep the flow stable, the producer must select the sink based on subscriber semantics and treat `EmitResult` as part of the data-emission contract. When each failure kind has its own policy, the application can control data loss, overload, and stream lifecycles more cleanly.

## Key Takeaways

- `Sinks.One` represents a single result; `Sinks.Many` represents multiple elements.
- Unicast allows only one subscriber; multicast emits to multiple subscribers; replay retains history for late subscribers.
- Direct sinks do not buffer and may drop elements when subscribers lack demand.
- `tryEmitNext` returns `Sinks.EmitResult`; you must inspect the result.
- `OK` does not prove clients have received or processed the event.
- `FAIL_OVERFLOW` requires a drop, backoff, persist, or reject policy.
- `FAIL_NON_SERIALIZED` requires serialization or bounded contention retry.
- `FAIL_TERMINATED` and `FAIL_CANCELLED` are lifecycle issues; do not retry on the same sink.
- Buffers and replays must be bounded if streams are long-lived.
- Sinks do not replace durable brokers or business acknowledgements.

## References

- [Project Reactor — Sinks Reference Guide](https://projectreactor.io/docs/core/release/reference/coreFeatures/sinks.html)
- [Project Reactor — Sinks API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Sinks.html)
- [Project Reactor — Sinks.Many API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Sinks.Many.html)
- [Project Reactor — Sinks.EmitResult API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Sinks.EmitResult.html)
- [Project Reactor — Sinks.MulticastSpec API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Sinks.MulticastSpec.html)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
