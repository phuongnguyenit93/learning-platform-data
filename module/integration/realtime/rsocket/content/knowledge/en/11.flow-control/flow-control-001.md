# Demand-Based Flow Control (Backpressure) and the Slow Consumer Problem

In a realtime system, a sender can produce data faster than a receiver can process it. If it keeps pushing data, items accumulate in queues, latency gradually increases, and memory can be exhausted. **Backpressure** is the mechanism by which a consumer informs a producer how much more data it can receive, thereby throttling the emission rate according to actual demand.

RSocket builds flow control at the stream level and combines it with the Reactive Streams model. In Java, Reactor's `Mono` and `Flux` allow applications to express demand, process items individually, limit prefetch, and cancel streams. Understanding this mechanism helps design realtime services that remain stable when clients are slow, networks have latency, or event sources emit continuously.

## 1. The Slow Consumer Problem

Suppose a server emits 5,000 events per second, while a client can only process 500 events per second. If the server sends continuously without a throttling mechanism, a difference of 4,500 events per second will accumulate in one or more queues.

```text
Producer: 5,000 events/s
       |
       v
  Network / queues  ----->  Consumer: 500 events/s
       |
       +-- backlog grows by ~4,500 events/s
```

Common consequences:

- **Increased memory usage:** unprocessed items sit in buffers, queues, or pending object graphs.
- **Increased latency:** a new event must wait for older events to be processed first.
- **Resource exhaustion:** unbounded buffers can cause `OutOfMemoryError`; many slow streams can exhaust threads, connections, or pools.
- **Cascading effects:** a slow downstream service causes upstream queues to grow, delaying other requests as well.
- **Data loss or errors:** if a buffer is bounded, the system must have a policy when full; otherwise, unexpected overflow or drops can occur.

The issue does not lie solely in network speed. A client can receive bytes quickly yet be slow at parsing JSON, writing to a database, calling downstream APIs, or updating the UI. Backpressure must reflect application-layer consumption capacity, alongside TCP byte-level flow control.

## 2. Backpressure in Reactive Streams

Reactive Streams defines how a subscriber signals data demand to a publisher. The three core components are:

| Component | Responsibility |
|---|---|
| `Publisher<T>` | Emits items, or terminates with completion/error. In Reactor, `Flux<T>` can emit multiple items. |
| `Subscriber<T>` | Receives `onSubscribe`, `onNext`, `onError`, and `onComplete` signals. |
| `Subscription` | Connects a subscriber to a publisher; provides `request(n)` to grant demand and `cancel()` to cancel. |

Basic sequence:

1. The subscriber subscribes to the publisher.
2. The publisher calls `onSubscribe(subscription)`.
3. The subscriber calls `request(n)` to allow emitting up to `n` additional items.
4. The publisher emits items via `onNext` within the demand limit.
5. The subscriber can request more when it finishes processing a portion, or cancel via `cancel()`.
6. The stream terminates with `onComplete()` or `onError(error)`.

```text
Subscriber                         Publisher
    |                                  |
    |---------- subscribe() ---------->|
    |<------ onSubscribe(subscription)-|
    |                                  |
    |---------- request(2) ----------->|
    |<----------- onNext(A) -----------|
    |<----------- onNext(B) -----------|
    |                                  |
    |---------- request(3) ----------->|
    |<----------- onNext(C) -----------|
    |<----------- onNext(D) -----------|
    |<----------- onNext(E) -----------|
```

`request(n)` means granting `n` additional items, not setting total demand to `n`. Each time the publisher emits an item, one unit of demand is consumed. `request(Long.MAX_VALUE)` represents unbounded demand. `request(0)` or negative numbers are invalid according to Reactive Streams.

The key point is that the publisher respects the subscriber's demand. A slow-processing subscriber can temporarily refrain from requesting more; the publisher must wait for new demand before emitting the next item. This is how backpressure propagates backward from consumer to producer.

## 3. RSocket Flow Control: Initial N and REQUEST_N

RSocket brings demand into the wire protocol so two peers can regulate data over TCP or WebSocket. With request-stream, the requester sends a `REQUEST_STREAM` frame containing **initial request N**, which is the initial number of payloads it is ready to receive. When it needs more, the requester sends a `REQUEST_N` frame to grant additional demand.

```text
Requester (Client)                         Responder (Server)
       |                                           |
       | REQUEST_STREAM, streamId=1, initialN=2   |
       |------------------------------------------>|
       |                                           |
       | PAYLOAD, streamId=1                       |
       |<------------------------------------------|
       | PAYLOAD, streamId=1                       |
       |<------------------------------------------|
       |                                           |
       | REQUEST_N, streamId=1, n=3                |
       |------------------------------------------>|
       |                                           |
       | PAYLOAD, streamId=1                       |
       |<------------------------------------------|
```

Key rules:

- Initial N in `REQUEST_STREAM` must be a positive number and counts response payloads, not bytes.
- `REQUEST_N(n)` grants `n` additional payloads for the current stream; `n` must be positive.
- Each `PAYLOAD` frame carrying the `NEXT` flag consumes one unit of demand.
- Demand is managed independently per stream ID. One stream cannot use another stream's demand.
- `REQUEST_N` and related `PAYLOAD` frames retain the stream ID of the original request-stream.
- When the requester no longer needs data, it can cancel the stream; the runtime propagates cancellation with a `CANCEL` frame while the interaction is still active.

RSocket request-response has at most one response, so it does not need repeated demand grants like request-stream. Request-channel has bidirectional data; each sending direction must respect the demand granted by the corresponding peer. Regardless of interaction type, the principle remains never emitting payloads beyond the granted receiving allowance.

## 4. Item-Based Backpressure vs. Byte-Based Flow Control

Reactive Streams/RSocket backpressure should not be confused with TCP flow control:

| Mechanism | Regulated by | Scope |
|---|---|---|
| Reactive Streams `request(n)` | Number of items | Publisher and subscriber in an application pipeline. |
| RSocket initial N / `REQUEST_N` | Number of payloads | A specific RSocket stream. |
| TCP receive window | Number of receivable bytes | TCP connection between two endpoints. |
| Congestion control | Network congestion and byte transmission rate | Network path. |

For example, a payload containing a 5 MB image and a payload containing a short string both consume one unit of RSocket demand. Therefore, item-based demand does not directly limit byte size. Applications still need to limit payload size, limit in-flight items, and observe buffers across layers.

TCP can slow down sending when the receive window shrinks, but that does not replace application-layer backpressure. A client can read bytes from a socket very quickly, put them into a queue, and process them slowly on worker threads. From TCP's perspective, the bytes have been received; from the application's perspective, the backlog continues to grow.

## 5. Identifying Where Bottlenecks Occur

When a client is slow, you must identify where the bottleneck lies before choosing a policy:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Demand does not increase or stream pauses | Subscriber is processing slowly or downstream has not requested more. | Monitor `doOnRequest`, per-item processing time, and subscriber state. |
| Queue grows continuously | Producer is not backpressure-aware or buffer is configured too large. | Monitor queue depth, pending item count, and overflow. |
| High CPU on client | Heavy mapping, decoding, computation, or synchronous callbacks. | Profile CPU, measure `onNext` duration, inspect CPU-intensive operators. |
| Event loop blocked | Blocking operation in a pipeline running on the event loop. | Inspect thread dumps, blocking warning logs, and calls to `block()` / synchronous JDBC. |
| Latency increases despite small queue | Slow downstream service calls, lock contention, or slow database. | Measure per-step latency and trace across services. |
| Only one stream is slow | That specific stream's consumer or source has an isolated issue. | Analyze demand and metrics per stream, not only per connection. |

Useful signals include: requested item count, emitted item count, queue depth, dropped item count, overflow count, per-item processing time, end-to-end latency, active stream count, and cancellation count. There is no need to log full payloads; metadata may contain tokens or sensitive information.

## 6. Strategies for Handling Slow Consumers

There is no single policy suitable for every data type. Choose according to requirements for completeness, freshness, and latency.

| Strategy | When Appropriate | Trade-off |
|---|---|---|
| Propagate demand | Source can pause/slow emission according to demand. | Increases producer latency but preserves data and bounds backlog. |
| Bounded buffer | Need to absorb short load spikes. | When buffer is full, must drop, reject, or error; large buffers increase latency. |
| Drop | Old data or some events can be skipped. | Events may be lost; requires drop metrics or notifications. |
| Keep latest | Only latest state is needed, such as display price or current position. | Intermediate states are skipped. |
| Sample/throttle | Only periodic observation is needed. | Not every sample is received. |
| Batch/window | Multiple items can be processed together. | Waiting for a full batch or window end increases latency. |
| Reject/load shed | System must protect resources under overload. | Callers need to handle rejections and optionally retry with control. |
| Persist and replay | Events must not be lost and need to be re-read after interruption. | Requires durable storage, offsets, retention, and acknowledgment mechanisms. |

For example, a realtime price ticker typically prioritizes the latest price; skipping intermediate ticks may be acceptable. For transactions or audit events, dropping may be unacceptable; events should be persisted durably and read back by consumers via offsets.

## 7. Backpressure Operators in Reactor

Reactor provides operators to regulate demand or handle situations where downstream cannot keep up.

### Limiting Upstream Demand with limitRate

```java
Flux<Quote> quotes = quoteService.stream("ACME")
    .limitRate(64)
    .map(this::enrichQuote);
```

`limitRate(64)` splits demand into smaller batches when propagating upstream. This helps avoid requesting a huge number of items at once. The value `64` is a throttling parameter inside the pipeline; do not assume every wire frame will necessarily be `REQUEST_N(n=64)`, as the runtime and operators may coalesce or split demand.

### Bounded Buffer

```java
Flux<Event> buffered = hotEvents.onBackpressureBuffer(
    256,
    dropped -> metrics.incrementOverflow(),
    BufferOverflowStrategy.DROP_OLDEST
);
```

This example keeps up to 256 pending items and drops the oldest item when the buffer is full. Use this policy only when older data can be replaced by newer data. If every event must be preserved, choose durable storage or signal an overflow error for the caller to handle.

`onBackpressureBuffer` operators typically request unbounded demand from upstream to absorb data into the buffer, so they can weaken backpressure propagation back to the source. A bounded buffer and an overflow strategy are mandatory when used with fast-emitting sources.

### Drop or Keep Latest Value

```java
Flux<Event> dropping = hotEvents
    .onBackpressureDrop(event -> metrics.incrementDropped());

Flux<PriceSnapshot> latest = priceSnapshots
    .onBackpressureLatest();
```

`onBackpressureDrop` drops incoming items while downstream has no demand; the callback can record the drop count. `onBackpressureLatest` retains the latest value while downstream is not yet ready. Both operators suit state data, telemetry, or UI updates where newer values can replace older ones.

### Error When Unable to Keep Up

```java
Flux<Event> guarded = hotEvents.onBackpressureError();
```

This policy turns a lack-of-demand situation into an error instead of accumulating indefinitely. It is appropriate when the system wants to detect overload early and require the caller to reinitialize, reduce load, or switch to a stored source.

## 8. Limiting Concurrency and Prefetch

A pipeline can still build up a backlog even when both source and subscriber are reactive, if operators allow too many concurrent tasks or too large a prefetch.

```java
Flux<EnrichedQuote> enriched = quoteService.stream("ACME")
    .flatMap(
        quote -> enrichmentService.enrich(quote),
        8,   // concurrency: at most 8 active tasks
        16   // prefetch: number of items prefetched per inner publisher
    );
```

`flatMap` enables concurrent asynchronous processing. Limiting `concurrency` controls the number of running tasks; `prefetch` limits the number of items pre-requested from each inner publisher. If output order must match input order, consider `concatMap`, at the cost of sequential processing and potentially higher latency.

`publishOn` also has its own prefetch queue:

```java
Flux<QuoteView> views = quoteService.stream("ACME")
    .publishOn(Schedulers.parallel(), 32)
    .map(this::calculateView);
```

A scheduler decouples downstream work from the upstream signaling thread, but does not by itself make the work faster. Each scheduler switch can add a queue and latency; prefetch must be bounded and actual load measured.

Do not run synchronous JDBC, blocking HTTP calls, or `Thread.sleep()` on the RSocket event loop. If blocking libraries must be integrated, isolate that work on an appropriate scheduler such as `Schedulers.boundedElastic()` or switch to reactive drivers.

## 9. Integrating Backpressure in Spring RSocket

On the server side, a request-stream handler should return `Flux<T>` so the framework binds peer demand to the publisher:

```java
@Controller
public class EventController {

    private final EventService eventService;

    public EventController(EventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("events.stream")
    public Flux<Event> stream(EventRequest request) {
        return eventService.stream(request.topic())
            .limitRate(64);
    }
}
```

Do not call `subscribe()` inside the handler. Self-subscribing causes the framework to lose full control over demand, errors, and cancellation tied to the client stream lifecycle.

On the client side, the requester returns a `Flux`:

```java
Flux<Event> events = requester
    .route("events.stream")
    .data(new EventRequest("prices"))
    .retrieveFlux(Event.class)
    .limitRate(32);
```

When the subscriber requests data, Reactor propagates demand through the pipeline and the RSocket runtime manages initial request N / `REQUEST_N`. If downstream is slow, new demand may be granted more slowly; the responder must wait for demand before emitting additional payloads. Buffer/drop operators on the client can alter the amount of demand the requester sends to the remote peer, so choose policies deliberately.

With request-channel, both client and server can emit data. Control demand for each direction and bound buffers separately for each source. Do not assume backpressure in the server-to-client direction automatically protects queues in the client-to-server direction.

## 10. Examples of Choosing Policies by Data Type

### Market Prices: Prioritizing the Latest State

A price board in a UI usually does not need to render every tick. If the client is busy, a newer price can replace an older price:

```java
Flux<PriceSnapshot> uiPrices = marketFeed
    .onBackpressureLatest()
    .publishOn(Schedulers.parallel(), 1)
    .map(this::toDisplayModel);
```

A small prefetch limits the number of items waiting at the scheduler boundary; `onBackpressureLatest` retains the latest state when downstream cannot keep up. Re-evaluate if every individual tick has distinct business significance.

### Audit Events: Preserving and Replaying

For audit events, dropping is unsuitable. The source should write events to a durable log or message store, after which consumers read by offset and acknowledge only after processing:

```text
Event producer -> durable log -> RSocket stream -> consumer
                                     |
                                     +-> slow demand: read slowly by offset
                                     +-> reconnect: resume from acknowledged offset
```

RSocket backpressure throttles the number of payloads in flight, but does not by itself provide durability, replay, or business-level exactly-once guarantees. Those properties must be built at the storage and application-protocol layers.

## 11. Cancellation and Resource Release

When a client closes a screen or is no longer interested in a stream, it should cancel its subscription. With `Flux`, you can bound the item count using `take` or retain a `Disposable` when subscribing manually:

```java
Flux<Event> firstHundred = requester
    .route("events.stream")
    .data(new EventRequest("prices"))
    .retrieveFlux(Event.class)
    .take(100);
```

`take(100)` completes downstream after at most 100 items and cancels upstream. The RSocket runtime can send `CANCEL` so the responder stops emitting data. The server side should use publishers and APIs that support cancellation, and release resources in `doFinally` or an appropriate resource-management operator.

Cancellation is not a rollback. If the server has already written data or called a downstream service with side effects, canceling the stream does not automatically undo that action. For operations requiring consistency, use transactions, idempotency keys, or appropriate compensating workflows.

## 12. Testing and Observing Backpressure

`StepVerifier` allows controlling demand and verifying that a publisher does not emit more items than requested:

```java
Flux<Integer> source = Flux.range(1, 5);

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .verifyComplete();
```

This tests at the Reactive Streams layer. To verify wire flow control, you need requester-responder integration tests or frame observation: initial N in `REQUEST_STREAM`, `REQUEST_N` frames, `PAYLOAD` frames with `NEXT`, and terminal frames.

Hooks can be attached to observe the pipeline:

```java
Flux<Event> observed = eventService.stream()
    .doOnRequest(n -> metrics.recordRequested(n))
    .doOnNext(event -> metrics.recordReceived())
    .doOnError(error -> metrics.recordStreamError())
    .doFinally(signal -> metrics.recordTermination(signal));
```

Track at least the following metrics:

- Requested demand and emitted/received payloads.
- Queue depth, buffer occupancy, and overflow count.
- Items dropped or replaced by the latest value.
- Per-item processing time and end-to-end latency.
- Active stream count, cancellation count, and errors per stream.
- CPU, heap, GC, event-loop utilization, and connection pool health.

When investigating incidents, break down by stream ID to identify which stream is slow. A single connection can multiplex multiple streams with different consumption rates; connection-wide aggregates can hide a bottlenecked consumer.

## 13. Common Mistakes

| Mistake or False Assumption | Consequence | Fix |
|---|---|---|
| Using an unbounded buffer to avoid losing data. | Backlog grows until heap is exhausted. | Use a bounded buffer with an explicit overflow policy; if data must be preserved, persist durably. |
| Thinking `REQUEST_N(n)` is a byte count. | Incorrect data throttling. | RSocket demand counts payloads; additionally limit payload size at the application layer. |
| Thinking TCP flow control replaces backpressure. | Bytes may already be queued in the application even when TCP receives them successfully. | Throttle by demand at the Reactive Streams/RSocket layer and monitor application queues. |
| Using drop for transactions or audit events. | Business data loss. | Use durable logs, offsets, replay, and post-processing acknowledgment. |
| Using `onBackpressureLatest` for events needing full history. | Only the latest state remains; intermediate transitions are lost. | Choose a policy matching data semantics. |
| Setting prefetch/concurrency too high. | Queues and concurrent tasks grow, pressuring heap or downstream services. | Limit `flatMap` concurrency, prefetch, and scheduler queues. |
| Blocking the event loop. | Multiple streams on the same event loop slow down. | Keep pipelines non-blocking or isolate blocking APIs on an appropriate scheduler. |
| Self-subscribing inside a handler. | Framework loses control over demand, errors, and cancellation. | Return `Flux`/`Mono` for Spring to manage. |
| Not measuring overflow and dropped counts. | Data loss issues are detected late. | Export metrics, alert, and log overflow causes. |

## 14. Slow Consumer Diagnostic Procedure

When an RSocket stream shows rising latency or abnormal memory consumption, check in order:

1. Identify the stream ID and interaction type (`REQUEST_STREAM` or `REQUEST_CHANNEL`).
2. Inspect initial N and `REQUEST_N` frames; determine whether the requester is granting demand.
3. Count `PAYLOAD` frames with `NEXT` to see how demand is being consumed.
4. Measure per-item processing time at the subscriber and downstream steps.
5. Check queues created by `publishOn`, `flatMap`, buffers, and hot sources; identify bounds and overflow strategies.
6. Inspect thread dumps to find blocking on the event loop or shared schedulers.
7. Review the data policy: can items be dropped, kept as latest, batched, rejected, or must they be persisted/replayed?
8. Verify cancellation propagates to the server-side publisher and resources are released.

A stream that stops emitting payloads is not necessarily a transport error. If demand has reached `0`, the responder must wait for a new `REQUEST_N`. Conversely, if demand remains available yet no payloads arrive, check the data source, business processing, queues, and connection.

## Conclusion

Backpressure helps producers adjust data volume to the receiver's consumption capacity. Reactive Streams expresses demand with `Subscription.request(n)`; RSocket propagates stream demand via initial N and `REQUEST_N`, while TCP regulates bytes at the transport layer. When a receiver is slow, locate where the backlog forms and choose an appropriate policy: propagate demand backward, use bounded buffers, drop/keep latest, batch, reject, or persist/replay. With Spring RSocket, return `Flux` from handlers, control concurrency/prefetch, avoid blocking the event loop, and handle cancellation. This design keeps realtime systems within resource bounds and maintains predictable latency under changing load.
