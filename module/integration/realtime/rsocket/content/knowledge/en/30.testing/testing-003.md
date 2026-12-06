# Controlling Request Demand and Cancellation in Backpressure Tests

Backpressure lets a subscriber control the rate at which a publisher emits data. In RSocket, this mechanism is especially important for Request-Stream and Request-Channel, where a single interaction may emit many payloads over a long period. Tests that merely assert "data was received" are insufficient: you must verify that the publisher emits only according to demand, cancellation propagates upstream to the source, and buffering or prefetching operators do not cause unexpected behavior.

In the `INTEGRATION_REALTIME_RSOCKET` module, Spring handlers typically return `Flux<T>` and clients consume via `RSocketRequester.retrieveFlux(...)`. Reactor Test provides `StepVerifier` to control the number of requested elements, along with `TestPublisher` to emit data on command and verify whether the source received requests or cancellation. This article covers testing both at the publisher level and across the RSocket transport, while pointing out limitations to keep in mind so tests do not depend on internal implementation details.

## 1. Demand in Reactive Streams

Reactive Streams uses `Subscription.request(n)` so a subscriber can ask a publisher to emit at most `n` additional elements. Demand is a cumulative unfulfilled count; a publisher must not emit `onNext` beyond the current demand.

```text
Subscriber                         Publisher
    |                                  |
    |------ subscribe ---------------->|
    |<----- onSubscribe(subscription) -|
    |                                  |
    |------ request(2) --------------->|
    |<----- onNext(item-1) ------------|
    |<----- onNext(item-2) ------------|
    |                                  |
    |------ request(1) --------------->|
    |<----- onNext(item-3) ------------|
    |                                  |
    |------ cancel() ---------------->|
    |                                  |
```

Key rules:

- `request(n)` asks for `n` more elements; `n` must be greater than 0.
- Unfulfilled demand accumulates across multiple `request` calls.
- A publisher may emit fewer items than demanded if data is not yet available or it has already terminated.
- A publisher must never emit more items than demanded.
- `cancel()` asks the publisher to stop emitting data for that subscription.
- Cancellation is neither `onComplete` nor `onError`; a subscriber does not receive a terminal signal solely because it cancelled.

For example, a subscriber calls `request(2)` and receives two items. If it then calls `request(3)`, the publisher can emit up to three more items. Do not interpret `request(3)` as meaning the subscription's remaining total demand is only three.

## 2. Why Control Demand in Tests?

If a test uses a default subscriber that requests unbounded demand, the publisher may emit all data immediately. Such a test fails to catch bugs such as:

- The publisher emits faster than demand.
- An operator accidentally requests unbounded upstream and buffers items in memory.
- The subscriber cancels, yet the database source or listener keeps running.
- A stream accumulates too many elements when the consumer is slow.
- Request-Channel fails to respect independent demand in both directions.
- `publishOn`, `flatMap`, or `onBackpressureBuffer` introduces prefetching beyond what the test expects.

A meaningful backpressure test typically controls initial demand, requests a small batch, verifies received items, cancels the subscription, and asserts that the source cleaned up.

## 3. StepVerifier: Test-Controlled Subscriber

`StepVerifier` lets you write expectations aligned with the Reactive Streams signal sequence. With `StepVerifier.create(publisher)`, initial demand defaults to unbounded. To test backpressure, use the overload accepting `initialRequest`, usually set to `0` so the test supplies demand explicitly via `thenRequest(n)`.

```java
Flux<Integer> numbers = Flux.range(1, 10);

StepVerifier.create(numbers, 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

The test starts with zero demand, requests two items, then requests one more item. Finally, the subscriber cancels the stream. `verify(Duration)` sets a time limit so the test does not hang indefinitely if the publisher fails to emit expected signals.

### 3.1. Checking That the Publisher Does Not Emit Before Demand

`expectNoEvent(Duration)` asserts that no signals occur during the specified duration. After `expectSubscription()`, you can use it to verify the publisher emits no `onNext` while demand is still 0:

```java
StepVerifier.create(Flux.range(1, 5), 0)
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(100))
    .thenRequest(1)
    .expectNext(1)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

`expectNoEvent` also treats signals like `onComplete` as events. Choose a wait duration just long enough for test stability; do not use long sleeps as a substitute for synchronization. With asynchronous publishers, prefer readiness signals or controllable test fixtures over arbitrary timing.

### 3.2. Checking Cumulative Requests

```java
StepVerifier.create(Flux.range(1, 8), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

After two requests, the subscriber has permitted a total of five items. The test verifies the publisher does not emit the sixth item or beyond before new demand arrives.

## 4. Measuring Demand Propagated Upstream

Beyond observing what the subscriber receives, you can attach `doOnRequest` to the source to record the demand seen by the source.

```java
AtomicLong upstreamDemand = new AtomicLong();
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Integer> source = Flux.range(1, 100)
    .doOnRequest(upstreamDemand::addAndGet)
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .then(() -> assertThat(upstreamDemand.get()).isEqualTo(2))
    .thenCancel()
    .verify(Duration.ofSeconds(3));

assertThat(cancelled).isTrue();
```

In this example there are no intermediate operators modifying demand, so the source sees an exact request of 2. `doOnRequest` observes requests passing through the exact point where the operator is placed; placing it elsewhere in the pipeline may produce different counts.

This is how you verify demand at a publisher boundary. When `publishOn`, `flatMap`, `limitRate`, or other backpressure operators are present, never assume upstream demand equals the exact number requested by the final subscriber.

## 5. TestPublisher: A Test-Controlled Data Source

`TestPublisher` from `reactor-test` lets a test emit items, complete, error, and inspect subscriptions. It is useful when the real source is a database, message broker, sensor callback, or asynchronous listener.

Example testing demand and cancellation:

```java
TestPublisher<Integer> source = TestPublisher.create();
AtomicLong requested = new AtomicLong();

Flux<Integer> result = source.flux()
    .doOnRequest(requested::addAndGet);

StepVerifier.create(result, 0)
    .expectSubscription()
    .thenRequest(1)
    .then(() -> source.next(42))
    .expectNext(42)
    .thenCancel()
    .verify(Duration.ofSeconds(3));

assertThat(requested.get()).isEqualTo(1);
source.assertCancelled();
```

Test sequence:

1. Create a `TestPublisher` and obtain its `Flux`.
2. Subscribe with initial demand 0.
3. Request one item.
4. Emit `42` from the test fixture.
5. Verify the subscriber receives the right value.
6. Cancel the subscription.
7. Verify the source was cancelled.

`TestPublisher.create()` is suited for testing demand-compliant publishers. Use `TestPublisher`'s non-compliant mode only when intentionally testing how a pipeline handles a source violating Reactive Streams; do not use it as the default source for ordinary backpressure tests.

### 5.1. Distinguishing Request Count from Emitted Item Count

`requested` records total demand passing through `doOnRequest`; it is not the number of items emitted by the source. A publisher may receive a request for 10 items yet emit only 3 while waiting for data. Conversely, an operator may request unbounded upstream and buffer items to emit gradually according to downstream demand.

In tests, be explicit about what you are verifying:

- How many elements did the final subscriber receive?
- How much demand was requested from the upstream source?
- How many elements did the source emit?
- Did the source receive cancellation?
- Does the pipeline buffer or drop items according to policy?

Never use a single number to stand in for all of these distinct concepts.

## 6. Verifying Cancellation and Cleanup

When a subscriber cancels a stream, cancellation should propagate back through the pipeline to cancellable sources. This is critical when the source holds a database cursor, broker consumer, file handle, or listener.

```java
TestPublisher<Event> source = TestPublisher.create();
AtomicBoolean cleanupCalled = new AtomicBoolean();

Flux<Event> stream = source.flux()
    .doOnCancel(() -> cleanupCalled.set(true));

StepVerifier.create(stream, 1)
    .expectSubscription()
    .then(() -> source.next(new Event("event-1")))
    .expectNextMatches(event -> event.id().equals("event-1"))
    .thenCancel()
    .verify(Duration.ofSeconds(3));

assertThat(cleanupCalled).isTrue();
source.assertCancelled();
```

`doOnCancel` is suitable for observing cancellation or triggering short cleanup actions. If releasing resources is asynchronous, use an appropriate resource operator such as `usingWhen` to tie cleanup to the lifecycle and handle complete, error, and cancel alike.

Do not rely on `doOnComplete` as the sole cleanup hook: cancellation does not emit `onComplete`. `doFinally` can observe `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`, though the callback should still be short and non-blocking.

### 6.1. Cancellation Is Not Business Rollback

Cancelling stops receiving further signals on the subscription and asks the source to halt work where possible. It does not automatically undo committed side effects. If a handler has already persisted data or sent a device command before receiving cancel, the application needs idempotency, transactions, or explicit compensation workflows.

Cancellation tests should check:

- The subscriber receives no further `onNext` signals after cancelling.
- The upstream source receives cancellation.
- Database cursors/listeners/broker subscriptions are closed.
- In-flight tasks stop or finish per policy.
- Committed side effects are not assumed to roll back.

## 7. Operators That Alter Demand

The demand observed by the source can differ from the final subscriber's demand because of intermediate operators. This is a common reason backpressure tests are written incorrectly.

| Operator | Impact to Verify |
|---|---|
| `publishOn(scheduler, prefetch)` | Prefetches a batch of elements into the scheduler's queue. |
| `flatMap(mapper, concurrency, prefetch)` | May subscribe to multiple inner publishers and prefetch from each branch. |
| `concatMap(mapper, prefetch)` | Processes sequentially yet may still prefetch input elements. |
| `limitRate(highTide, lowTide)` | Splits demand into bounded request batches upstream. |
| `onBackpressureBuffer(...)` | Typically requests unbounded upstream and buffers when downstream lacks demand. |
| `onBackpressureDrop()` | May request unbounded upstream and drop items when downstream falls behind. |
| `onBackpressureLatest()` | Keeps only the latest value rather than retaining all pending items. |

Example of `publishOn` with prefetch:

```java
Flux<Integer> pipeline = Flux.range(1, 100)
    .doOnRequest(n -> log.debug("source requested={}", n))
    .publishOn(Schedulers.parallel(), 8);

StepVerifier.create(pipeline, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

The final subscriber requests only one element, yet `publishOn` may prefetch a batch from the source to fill its queue. Tests must not assert the source receives only `request(1)` when prefetching operators are in the pipeline.

### 7.1. Testing limitRate

`limitRate` splits upstream demand into bounded batches. It is useful when capping prefetching on a fast source:

```java
Flux<Integer> limited = Flux.range(1, 100)
    .doOnRequest(n -> metrics.recordUpstreamRequest(n))
    .limitRate(16);

StepVerifier.create(limited, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

Verify the limiting behavior against the Reactor version and high-tide/low-tide settings in use. `limitRate` does not mean the source receives exactly one request per downstream element; it manages demand in batches.

### 7.2. Testing Bounded Buffers and Overflow Policies

When using `onBackpressureBuffer(maxSize, ...)`, tests must verify both the buffer limit and behavior when full. For example, retaining at most 16 items and counting dropped elements under the overflow strategy:

```java
AtomicInteger dropped = new AtomicInteger();

Flux<Event> buffered = source.flux()
    .onBackpressureBuffer(
        16,
        event -> dropped.incrementAndGet(),
        BufferOverflowStrategy.DROP_OLDEST
    );
```

`onBackpressureBuffer` may request unbounded upstream and store items in its buffer. Therefore, testing demand at the final subscriber does not prove upstream is bounded. Test buffer capacity, overflow callbacks, dropped elements, and cleanup on subscriber cancellation separately.

## 8. Testing Request-Stream Over RSocket

Publisher-level tests verify Reactor semantics, but do not check routing, serialization, RSocket frames, or cancellation across the transport. Add integration tests with a real server in the test context and an `RSocketRequester` client.

Example handler:

```java
@Controller
public class EventController {
    private final EventService eventService;

    public EventController(EventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("events.watch")
    public Flux<Event> watch(@Payload WatchRequest request) {
        return eventService.watch(request)
            .doOnRequest(n -> metrics.recordDemand(n))
            .doOnCancel(() -> metrics.recordCancellation());
    }
}
```

Test client:

```java
Flux<Event> remote = requester
    .route("events.watch")
    .data(new WatchRequest())
    .retrieveFlux(Event.class);

StepVerifier.create(remote, 0)
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(100))
    .thenRequest(2)
    .expectNextCount(2)
    .thenCancel()
    .verify(Duration.ofSeconds(5));
```

This test checks that the client subscriber receives no payload before granting demand, then receives two elements and cancels the interaction. It does not prove the server produced only two events or that the transport did not prefetch: RSocket client/server and handler operators may maintain their own buffers or prefetching.

### 8.1. Verifying Server-Side Cancellation

To verify cancellation traverses the RSocket transport, attach a test signal to the server-side source:

```java
Sinks.One<Void> serverCancelled = Sinks.one();

Flux<Event> source = eventPublisher.flux()
    .doOnCancel(() -> serverCancelled.tryEmitEmpty());
```

After the client subscribes and receives an element, the client calls `cancel()`. The test waits for `serverCancelled.asMono()` to complete to confirm the server received cancellation:

```java
StepVerifier.create(remote, 1)
    .expectNextMatches(event -> event.id().equals("event-1"))
    .thenCancel()
    .verify(Duration.ofSeconds(5));

StepVerifier.create(serverCancelled.asMono())
    .verifyComplete();
```

This is an illustrative outline; the test fixture must ensure `eventPublisher` already has a subscriber before emitting `event-1`, and the server route uses that exact source. You can add a `serverSubscribed` signal to synchronize before emitting data, avoiding races between handshake and test producer.

## 9. Request-Channel Has Two Independent Demand Directions

Request-Channel both receives a command stream from the client and emits an update stream back to the client. Test demand separately in both directions:

```text
Client command publisher  ----->  Server handler
          demand A                    |
                                      |
Client update subscriber  <-----  Server response publisher
          demand B
```

Example handler:

```java
@MessageMapping("device.control")
public Flux<DeviceUpdate> control(
        @Payload Flux<DeviceCommand> commands) {
    return commands.concatMap(deviceService::apply);
}
```

Example client:

```java
Flux<DeviceUpdate> updates = requester
    .route("device.control")
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceUpdate.class);

StepVerifier.create(updates, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNextMatches(update -> update.sequence() == 1)
    .thenCancel()
    .verify(Duration.ofSeconds(5));
```

`thenRequest(1)` here controls demand on the outbound updates stream. The input `commands` publisher has separate demand from the server side. If you need to verify inbound demand, use `TestPublisher<DeviceCommand>` and record `doOnRequest`/cancellation on the command source. Never infer input demand solely from the number of updates requested by the client.

Completing the input command publisher is a half-close under the channel contract: the client stops sending more commands yet can continue receiving updates. Cancelling the updates subscription cancels the entire interaction from the client side. Tests must distinguish between these two actions.

## 10. Avoid Asserting Exact REQUEST_N Frame Counts in Every Test

RSocket flow control uses request-N to regulate how many payloads a peer may send. For Request-Stream, the initial request amount is carried in the opening frame; additional demand is transmitted via `REQUEST_N` frames. Request-Channel maintains separate demand for server-to-client and client-to-server directions.

However, the numbers observed at a source's `doOnRequest` do not necessarily correspond one-to-one with specific `REQUEST_N` frames:

- Operators may prefetch or split demand into batches.
- The RSocket implementation may manage initial demand and internal buffers.
- Serialization, scheduling, and transport can introduce distinct subscription boundaries.
- `limitRate`, `publishOn`, `flatMap`, and buffer operators alter upstream request counts.

Therefore:

- Unit tests should verify demand at the publisher boundary owned by the test.
- Integration tests should verify no emission exceeds subscriber-observed demand, cancellation reaches the server, and buffers are bounded.
- Assert exact `REQUEST_N` frames only when writing protocol-level tests for a specific implementation/version where every intermediate operator is controlled.
- Never hardcode internal prefetch counts into business tests; upgrading Reactor or RSocket versions can alter batching without breaking the Reactive Streams contract.

## 11. Using Virtual Time for Time-Dependent Sources

For publishers using timers, `StepVerifier.withVirtualTime(...)` avoids waiting in real time:

```java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)),
        0
    )
    .expectSubscription()
    .thenRequest(2)
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L, 1L)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

Virtual time works only with schedulers replaced or controlled by Reactor Test. Do not use virtual time to simulate network sockets, RSocket transports, or real proxies. For integration tests over TCP/WebSocket, use bounded real time and synchronize with test signals.

`Flux.interval` can emit an error if a tick fires when there is no demand, because it cannot buffer unlimited ticks on its own. In backpressure tests this can be useful to verify overflow, but it is not a good default source for illustrating every kind of publisher. Use `TestPublisher` or a demand-driven source when you want explicit control over emission rate.

## 12. Testing Overflow and Slow Subscribers

Backpressure can be propagated end to end or replaced by a buffering/dropping policy. Test the exact policy your application selects.

| Policy | What to Verify |
|---|---|
| Propagate demand | Upstream receives only pipeline-driven demand; cancellation propagates upstream. |
| Bounded buffer | Buffer stays within limit; overflow emits an error or invokes callback as configured. |
| Drop | Dropped elements are counted; subscriber receives items according to the chosen rule. |
| Latest | When slow, subscriber receives the latest value per operator semantics. |
| Sampling/throttling | Output rate matches bounds; no unnecessary backlog accumulates. |

Buffer overflow tests should use a controllable source rather than `Flux.interval` with arbitrary timing. Emit more elements than capacity while downstream has not requested, then assert the overflow callback or error matches policy. When testing `DROP_OLDEST`, verify the subscriber receives newer elements in order and the dropped count matches expectations.

For commands, transactions, and audit events, do not choose drop/latest just to make tests pass easily. Policy must match business requirements; if events cannot be lost, use a durable queue or dedicated consumer instead of an in-memory buffer.

## 13. Common Mistakes in Backpressure Tests

- **Using default `StepVerifier.create(publisher)`:** the subscriber requests unbounded demand, so the test never controls demand.
- **Calling `thenCancel()` without checking the source:** the test finishes without proving upstream cleaned up.
- **Checking only the count of received items:** fails to detect oversized buffers or prefetching.
- **Requiring upstream requests to equal downstream requests:** intermediate operators can alter demand.
- **Using sleep to wait for source subscription:** introduces races and slows tests; use a readiness signal or test publisher.
- **Using an uncontrolled fast-emitting source:** makes tests depend on schedulers and machine timing.
- **Using `doOnComplete` to confirm cancel:** cancellation does not emit `onComplete`.
- **Assuming RSocket CANCEL rolls back business work:** cancellation only asks to stop the stream and cancellable work.
- **Asserting frame counts in business tests:** couples tests to internal implementation details instead of observable contracts.
- **Ignoring the two directions of Request-Channel:** input and output demand are independent.

## 14. Recommended Test Matrix

| Test Level | Tools | What Is Verified |
|---|---|---|
| Publisher/unit | `StepVerifier` | Initial demand, `thenRequest`, item ordering, no-signal windows, cancel. |
| Upstream source | `TestPublisher` | Request counts, controlled emission, cancellation, and overflow. |
| Operator pipeline | `StepVerifier` + metrics/AtomicLong | Prefetch, `limitRate`, buffer/drop/latest, and bounded queues. |
| RSocket integration | Test server + `RSocketRequester` | Routing, codecs, observable demand, response streams, and transport cancellation. |
| Request-Channel | `TestPublisher` on input + `StepVerifier` on output | Independent bidirectional demand, half-close, and full cancel. |
| Load/stress | Multiple concurrent clients/streams | Slow subscribers, buffer occupancy, drops, memory, and cleanup. |

A minimal suite for a real-time route should cover: no emission before demand at the publisher boundary, incremental demand grants, exact item counts, cancellation after a few items, upstream cleanup verification, and overflow policy checks if the pipeline buffers.

## 15. Observability in Testing and Production

Collect metrics that help detect slow subscribers and uncancelled sources:

- Active subscriptions by route.
- Demand/request counts at key boundaries.
- Emitted, received, buffered, and dropped element counts.
- Buffer occupancy and overflow counts.
- Cancellation counts and time from client cancel to source cleanup.
- Publishers still active after client disconnect.
- Per-element processing latency and stream lifetime.
- Streams/channels failing because consumers could not keep up.

Do not log every payload or request at high volume in production just to measure backpressure. Use counters, histograms, and sampling; keep metric labels low-cardinality such as route template, interaction model, and service.

## 16. Backpressure Test Completion Checklist

- Test uses `StepVerifier` with bounded or zero initial demand.
- `thenRequest(n)` supplies demand incrementally.
- Publisher is verified not to emit `onNext` beyond demand.
- Demand is verified at the right upstream boundary via `doOnRequest` or `TestPublisher`.
- Cancellation propagation to the source is verified via `assertCancelled` or a cleanup signal.
- Cancel is distinguished from complete/error.
- Prefetch behavior of `publishOn`, `flatMap`, `concatMap`, and `limitRate` is accounted for.
- If buffering/dropping/latest is used, capacity and overflow policy are tested.
- Request-Channel is tested separately for both demand directions and half-close.
- Integration tests verify cancellation across the RSocket transport.
- Internal prefetch/REQUEST_N counts are not hardcoded into business tests.
- All asynchronous tests have timeouts and clear synchronization.

## 17. Conclusion

To test backpressure properly, control demand from the subscriber with `StepVerifier.create(publisher, 0)` and `thenRequest(n)`, drive the source with `TestPublisher`, and verify both request counts and cancellation upstream. Test operator behavior separately because prefetching, buffering, and dropping alter the demand seen by the source. For RSocket, add integration tests through `RSocketRequester` to confirm streaming and cancellation across the transport while avoiding dependence on internal `REQUEST_N` frame counts or prefetch sizes. Request-Channel requires testing independent demand in both directions. Finally, verify that cleanup actually occurs; `cancel()` is neither `onComplete` nor a business side-effect rollback.
