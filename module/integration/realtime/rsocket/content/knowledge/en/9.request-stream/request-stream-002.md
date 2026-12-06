# Finite Streams, Continuous Streams, and Completion Conditions

In RSocket, request-stream allows a requester to send one initial request and receive a sequence of responses. This sequence can be finite, such as a list of transactions within a time range, or continuous, such as real-time market prices and device status. The key point when designing a request-stream is clearly defining **when the stream ends**, who has the authority to stop it, and how the system behaves when there is no new data.

In Java, Reactor represents the response sequence using **Flux<T>**. A Flux can emit zero, one, or more items; it can complete normally, terminate with an error, or continue until canceled. Spring RSocket maps this model via @MessageMapping on the responder side and retrieveFlux on the requester side. This lesson places completion conditions in the context of RSocket, stream throttling, and real-time operation.

After this lesson, you will be able to:

- Distinguish finite streams, continuous streams, empty streams, and publishers that emit no signals.
- Explain the onNext, onComplete, and onError signals in the Flux lifecycle.
- Define completion conditions for a request-stream.
- Implement request-stream using Spring Boot and RSocketRequester.
- Understand how demand/backpressure and CANCEL affect a stream.
- Design timeouts, item limits, cleanup, and tests for both finite and continuous streams.

## 1. Request-Stream Returns a Sequence of Responses

The requester sends one request payload to start the interaction. The responder returns zero or more response payloads under the same stream ID. Unlike request-response, the responder does not need to terminate immediately after the first response.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_STREAM (request + initial requestN)
    Note over S: Create response publisher
    loop For each requested item
        S-->>C: PAYLOAD (NEXT)
        C->>S: REQUEST_N (when additional demand is needed)
    end
    alt Source completes naturally
        S-->>C: PAYLOAD (COMPLETE)
    else Source encounters an error
        S-->>C: ERROR
    else Client no longer needs data
        C--xS: CANCEL
    end
~~~

A request-stream has these characteristics:

- One initial request opens the interaction.
- The responder emits multiple response payloads over time.
- Each response is associated with the interaction's stream ID.
- The interaction ends when the responder completes, the responder emits an error, the requester cancels, or the connection becomes unavailable.

In Reactor, the return type is typically Flux<T>. Flux represents 0 to N items without predetermining a fixed maximum item count.

## 2. Four States to Distinguish

Not every Flux terminates the same way. Distinguish finite streams, continuous streams, empty streams, and publishers that emit no signals.

| State | Emitted Values | Ends Normally? | Example |
|---|---:|---|---|
| Finite stream | 0..N items | Yes, when the source finishes emitting data | List of orders |
| Continuous stream | Can emit indefinitely | Does not auto-complete while the source remains active | Real-time prices |
| Empty stream | No items | Yes, completes immediately | No matching events |
| Publisher emitting no signals | No items | Does not auto-complete or signal an error | Waiting for an event that has not arrived |

Example:

~~~java
Flux<Integer> finite = Flux.range(1, 5);

Flux<String> empty = Flux.empty();

Flux<Long> continuous = Flux.interval(Duration.ofSeconds(1));

Flux<String> pending = Flux.never();
~~~

**finite** emits numbers 1 through 5 and then calls onComplete. **empty** emits no onNext signals and calls onComplete immediately. **continuous** emits incrementing numbers periodically and continues until canceled or an error occurs. **pending** emits neither onNext, onComplete, nor onError.

An empty stream and a publisher that emits no signals may look similar because neither has emitted values yet, but their lifecycles are completely different: the empty stream has already completed; the non-emitting publisher is still waiting.

## 3. Flux Lifecycle and Terminal Signals

A Reactive Streams publisher can emit the following signals after a subscriber subscribes:

1. onSubscribe: creates the subscription and grants the ability to request data.
2. onNext: emits one item.
3. onComplete: normal termination.
4. onError: termination due to an error.

onComplete and onError are terminal signals. A publisher may only terminate with one of these two signals; afterwards, no further onNext signals are emitted. A publisher can also complete without emitting any items.

~~~mermaid
stateDiagram-v2
    [*] --> Active: subscribe
    Active --> Active: onNext
    Active --> Completed: onComplete
    Active --> Failed: onError
    Active --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

**Cancel is not onComplete.** Cancel is an action by the subscriber requesting to stop emitting data. The publisher is notified of cancellation and should release resources, but it does not emit an onComplete signal back to the canceled subscriber.

For request-stream, distinguish:

- Server completes naturally: the responder sends the completion signal to the requester.
- Server encounters an error: the responder ends the interaction with ERROR.
- Client cancels: the requester sends CANCEL; the server receives the cancellation signal to stop work.
- Connection closes: the interaction may end due to a connection error; this is not normal business completion.

## 4. Designing Finite Streams

A finite stream is suitable when the data source has a well-defined endpoint. For example:

- Fetching transactions within a time interval.
- Returning changes that occurred from a given timestamp up to the present.
- Sending a list of pending alerts.
- Returning computation results in chunks and then completing.

Finite sources are typically created from collections, database queries, or transformations that end when the input source finishes:

~~~java
Flux<OrderEvent> recentEvents(String customerId) {
    return orderEventRepository
        .findByCustomerIdOrderByCreatedAt(customerId);
}
~~~

Once the repository emits all matching records and completes, the request-stream also ends. There is no need to manually send a "done" message when the protocol and client already receive the stream completion signal.

You can bound a large source into a finite stream:

~~~java
Flux<OrderEvent> latestEvents(String customerId) {
    return orderEventRepository
        .findByCustomerIdOrderByCreatedAt(customerId)
        .take(100);
}
~~~

take(100) allows at most 100 items downstream. When the limit is reached, the requester-side Flux completes and cancellation propagates upstream to stop reading further if the source supports cancellation.

### Combining Multiple Finite Sources

If a request needs to combine data sources, choose an operator that matches the termination condition:

~~~java
Flux<AuditEvent> auditTrail(String aggregateId) {
    return Flux.concat(
        auditRepository.findCreatedEvents(aggregateId),
        auditRepository.findUpdatedEvents(aggregateId)
    );
}
~~~

concat subscribes to the next source after the previous source completes. The entire Flux completes when all concatenated sources have completed. If one source emits an error, the sequence terminates with that error unless the application handles it.

With merge, sources can emit interleaved items; the resulting Flux completes when all sources have completed. Choose concat or merge based on ordering and concurrency requirements, not merely shorter syntax.

## 5. Designing Continuous Streams

Continuous streams fit data generated over time that has no natural endpoint when the request starts:

- Real-time stock prices or exchange rates.
- Sensor or device status.
- Vehicle locations.
- Status notifications of a running process.
- Change events of a monitored entity.

A source can emit periodically:

~~~java
Flux<Heartbeat> heartbeatStream() {
    return Flux.interval(Duration.ofSeconds(1))
        .map(sequence -> new Heartbeat(
            sequence,
            Instant.now()
        ));
}
~~~

Flux.interval continues emitting until the subscription is canceled or the scheduler/source encounters an error. Therefore, a request-stream backed by this source will not auto-complete after a fixed number of items.

In real systems, a continuous stream usually requires a subscription key or filter:

~~~java
Flux<PriceUpdate> watchPrice(String symbol) {
    return priceFeed.events(symbol)
        .map(event -> new PriceUpdate(
            symbol,
            event.price(),
            event.timestamp()
        ));
}
~~~

The priceFeed source may be a hot publisher connected to an external event stream. When there are no updates, it may temporarily emit no onNext signals while keeping the stream open. This does not mean the stream has completed.

### Hot Sources and Cold Sources

A cold source typically starts work when a subscriber subscribes, and each subscriber may create its own execution flow. A hot source can emit events independently of when a subscriber subscribes; a new subscriber may only receive events from the moment it subscribes, depending on the source's replay policy.

| Source Type | Typical Behavior | Example |
|---|---|---|
| Cold | Each subscription starts a new execution | Flux.fromIterable, reactive queries |
| Hot | Events emit independently of subscribers | Price feed, event bus, Sinks.Many |
| Replayable | Can replay part of history to new subscribers | Replay sink or event log |

When using a hot source for request-stream, determine from what point in time a new subscriber receives data. If the client must not miss events, design a cursor/offset, replay window, or snapshot mechanism combined with the event stream.

## 6. Stream Completion Conditions

Completion conditions must come from business requirements. Some common patterns:

| Condition | Representation | When Suitable |
|---|---|---|
| Source runs out of data | Source emits onComplete | Finite query or batch |
| Item count reached | take(n) | Only the first N events are needed |
| Monitoring duration elapsed | take(Duration) | Monitoring within a time window |
| Business condition met | takeUntil(predicate) | Stop when a process reaches a target state |
| Server proactively closes | Return a completed publisher | Monitoring session ends per server policy |
| Client no longer needs data | Cancel subscription, propagate CANCEL | User leaves the screen or aborts the action |

### Completion by Count

~~~java
Flux<PriceUpdate> firstTenUpdates(String symbol) {
    return priceFeed.events(symbol)
        .take(10);
}
~~~

The client receives at most ten updates. Upon receiving ten items, the client-side Flux completes. If the server-side source is still active, cancellation propagates upstream to stop the corresponding subscription.

### Completion by Duration

~~~java
Flux<PriceUpdate> watchForThirtySeconds(String symbol) {
    return priceFeed.events(symbol)
        .take(Duration.ofSeconds(30));
}
~~~

take(Duration) ends the stream after the specified duration and cancels upstream. This is a total monitoring duration limit. It differs from timeout(Duration), which typically sets a wait-time limit for the next signal.

### Completion by Business Condition

~~~java
Flux<JobStatus> watchUntilFinished(String jobId) {
    return jobStatusFeed.watch(jobId)
        .takeUntil(status ->
            status.state() == JobState.COMPLETED
                || status.state() == JobState.FAILED
        );
}
~~~

When an item matching the condition is emitted, takeUntil still emits that item, then completes downstream and cancels upstream. If you want to stop without emitting the terminating item, choose another operator and make the contract explicit.

### Streams with No New Data

A real-time stream can go without emitting data for a period of time while still remaining active. Do not automatically treat silence as completion. Distinguish:

- No new events: the stream remains open.
- Source has exhausted data: onComplete.
- Source cannot continue: onError.
- Client proactively stops: CANCEL.

If business logic needs a "no updates" notification, you can emit an application-level heartbeat or keep-alive status. The RSocket KEEPALIVE frame serves connection management and does not replace a business response event in a request-stream.

## 7. Implementing Request-Stream on the Responder Side

Spring maps routes to `@MessageMapping` methods. A method returns Flux<T> when the server needs to emit multiple responses:

~~~java
@Controller
public class PriceController {

    private final PriceFeed priceFeed;

    public PriceController(PriceFeed priceFeed) {
        this.priceFeed = priceFeed;
    }

    @MessageMapping("prices.watch")
    public Flux<PriceUpdate> watch(WatchPriceRequest request) {
        return priceFeed.events(request.symbol())
            .map(event -> new PriceUpdate(
                request.symbol(),
                event.price(),
                event.timestamp()
            ));
    }
}
~~~

The requester sends a WatchPriceRequest. The responder returns Flux<PriceUpdate>. If priceFeed is a continuous source, the handler keeps the stream open while the source stays active.

For a finite source, the handler can return the Flux directly from a repository:

~~~java
@MessageMapping("orders.events")
public Flux<OrderEvent> orderEvents(OrderEventsRequest request) {
    return orderEventRepository
        .findByOrderIdOrderByCreatedAt(request.orderId());
}
~~~

The repository source completes after emitting the matching events. RSocket ends the interaction when the publisher completes.

### Cleanup When the Client Cancels

A real-time source may hold subscriptions to a broker, event bus, or external resource. Release them when the stream completes, errors, or is canceled:

~~~java
@MessageMapping("prices.watch")
public Flux<PriceUpdate> watch(WatchPriceRequest request) {
    return priceFeed.events(request.symbol())
        .map(this::toPriceUpdate)
        .doFinally(signalType -> {
            if (signalType == SignalType.CANCEL) {
                log.debug(
                    "Price stream cancelled: {}",
                    request.symbol()
                );
            }
        });
}
~~~

doFinally is invoked when the sequence ends with complete, error, or cancel. Use it to log lifecycle events or invoke appropriate cleanup. If subscribing to an external source requires closing resources, use a publisher-creation API that supports cleanup on cancel, such as Flux.using or Flux.usingWhen for asynchronous resources.

Do not use doOnComplete as the sole place for cleanup on a continuous stream: when the client cancels, onComplete is not emitted back to the canceled subscriber. Cancellation must be handled as well.

## 8. Receiving Request-Stream with RSocketRequester

On the client side, retrieveFlux requests responses as a Flux:

~~~java
Flux<PriceUpdate> updates = requester
    .route("prices.watch")
    .data(new WatchPriceRequest("ACME"))
    .retrieveFlux(PriceUpdate.class);
~~~

Each item can be processed as it arrives:

~~~java
updates
    .doOnNext(update -> priceCache.put(
        update.symbol(),
        update.price()
    ))
    .doOnError(error ->
        log.warn("Price stream failed", error)
    )
    .doOnComplete(() ->
        log.info("Price stream completed")
    )
    .subscribe();
~~~

In reactive applications, it is best to return Flux from the service so the caller controls the subscription and lifecycle. For example:

~~~java
@Service
public class PriceClient {

    private final RSocketRequester requester;

    public PriceClient(RSocketRequester requester) {
        this.requester = requester;
    }

    public Flux<PriceUpdate> watch(String symbol) {
        return requester
            .route("prices.watch")
            .data(new WatchPriceRequest(symbol))
            .retrieveFlux(PriceUpdate.class);
    }
}
~~~

The UI or calling layer can cancel the subscription when the user leaves the screen. Cancellation then propagates back to the request-stream and the server can stop emitting data for that subscriber.

## 9. Backpressure and Demand in Request-Stream

A stream may emit faster than the client can process. Reactive Streams uses demand so a subscriber signals in advance how many items it is ready to receive. RSocket supports this mechanism at the protocol layer:

- REQUEST_STREAM carries the initial number of responses the requester wants to receive, called initial request N.
- When the requester needs more items, it sends REQUEST_N with an additional demand count.
- The responder may only emit up to the number of items granted by received demand.
- Demand is cumulative; the requested count must be positive.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_STREAM (requestN = 5)
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    S-->>C: PAYLOAD 3
    Note over C: Client processes data
    C->>S: REQUEST_N (requestN = 3)
    S-->>C: PAYLOAD 4
    S-->>C: PAYLOAD 5
    S-->>C: PAYLOAD 6
    S-->>C: PAYLOAD 7
~~~

At the application layer, Spring and RSocket Java manage translating Reactive Streams demand into protocol request N. Normally, you work with Flux and subscribers/operators rather than sending REQUEST_N frames directly.

Backpressure does not mean the data source can always slow down. Some external sources do not support demand, such as a device emitting data continuously or a broker pushing events to a consumer. In such cases, the application must decide how to buffer, bound, drop, or coalesce data.

### Choosing a Strategy for Slow Consumers

| Strategy | Handling | Suitable When |
|---|---|---|
| Bounded buffer | Temporarily stores up to N items; handles full policy | Every event matters within load limits |
| Drop | Discards new or old items according to policy | Data can be lost without breaking business logic |
| Latest | Keeps only the newest value | UI only needs the current state |
| Sample/throttle | Reduces emission frequency | Telemetry or overly frequent updates |
| Reject/close stream | Terminates when threshold is exceeded | Cannot safely continue under overload |

Example of bounding a buffer:

~~~java
Flux<PriceUpdate> updates =
    externalPriceFeed.events()
        .onBackpressureBuffer(
            500,
            dropped -> log.warn(
                "Price buffer is full; event dropped: {}",
                dropped.symbol()
            ),
            BufferOverflowStrategy.DROP_OLDEST
        );
~~~

Choose a bounded buffer so memory does not grow unboundedly. If data is dropped, determine whether the application can recover via a snapshot or re-query. For financial transactions or control commands, dropping events may be unacceptable; in those cases, durable storage or controlled consumer shutdown is required.

The operators onBackpressureBuffer, onBackpressureDrop, and onBackpressureLatest change how the application behaves when a source does not honor demand. They do not replace RSocket backpressure and cannot create throttling capability for an external source that cannot pause.

## 10. Timeouts, Silence, and Heartbeats

For continuous streams, timeouts must be understood accurately. Reactor timeout(Duration) typically limits the wait time for the next signal. If the stream emits steadily, the timer resets on each signal; if no data arrives within the specified interval, the sequence terminates with TimeoutException.

~~~java
Flux<PriceUpdate> watch(String symbol) {
    return requester
        .route("prices.watch")
        .data(new WatchPriceRequest(symbol))
        .retrieveFlux(PriceUpdate.class)
        .timeout(Duration.ofSeconds(15));
}
~~~

This example fits when business logic expects at least one update every 15 seconds. If the market can remain unchanged for longer, such a timeout can disconnect the stream even when the connection is healthy. In that case, use an application heartbeat or a timeout policy tailored to event frequency.

Timeout on signal wait intervals differs from limiting total monitoring time:

~~~java
Flux<PriceUpdate> watchForOneMinute(String symbol) {
    return requester
        .route("prices.watch")
        .data(new WatchPriceRequest(symbol))
        .retrieveFlux(PriceUpdate.class)
        .take(Duration.ofMinutes(1));
}
~~~

take(Duration) terminates downstream after one minute even if events continue arriving. timeout(Duration) terminates when the next signal does not arrive for too long.

RSocket KEEPALIVE is used to detect connection status at the protocol layer. It does not necessarily produce an onNext in a business Flux. Therefore, a stream with no events does not mean the connection is dead; distinguish event timeouts from keepalive/connection liveness.

## 11. Stream Errors and Recovery

If the publisher emits onError, the stream ends. No further response events occur on the same interaction after that terminal error. The client can handle the error, switch to a fallback source, or create a new subscription depending on the contract:

~~~java
Flux<PriceUpdate> watch(String symbol) {
    return primaryPriceFeed.watch(symbol)
        .onErrorResume(
            PriceFeedUnavailableException.class,
            error -> backupPriceFeed.watch(symbol)
        );
}
~~~

If an error occurs on a continuous source, verify whether falling back preserves ordering, freshness, and completeness of the data. Two feeds may have different offsets or update times.

You can retry a stream when an error is identified as transient:

~~~java
Flux<PriceUpdate> watch(String symbol) {
    return requester
        .route("prices.watch")
        .data(new WatchPriceRequest(symbol))
        .retrieveFlux(PriceUpdate.class)
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(500))
                .filter(this::isTransientFailure)
        );
}
~~~

Retry creates a new subscription. It does not automatically restore the exact position in the previous stream. If the stream contains replayable events, the client may receive duplicates or miss events during the outage. For critical events, pass a cursor/offset, sequence number, or timestamp with clear rules; the server must support resuming from that position and the client must handle duplicates.

For real-time streams, connection-level recovery in RSocket and business-position recovery are two separate concerns. Resumption can help continue a session depending on implementation capabilities, but it does not replace replay/cursor design in the application's data source.

## 12. Testing Finite and Continuous Streams

StepVerifier helps verify emitted signals and termination conditions.

### Finite Stream Completes

~~~java
@Test
void finiteStreamEmitsValuesAndCompletes() {
    Flux<Integer> source = Flux.range(1, 3);

    StepVerifier.create(source)
        .expectNext(1, 2, 3)
        .verifyComplete();
}
~~~

### Empty Stream Completes Immediately

~~~java
@Test
void emptyStreamCompletesWithoutValues() {
    StepVerifier.create(Flux.<String>empty())
        .verifyComplete();
}
~~~

### Testing Continuous Streams with Limits

Do not wait for an infinite Flux.interval to complete naturally in a test. Use take to create a finite testable portion:

~~~java
@Test
void continuousSourceCanBeCancelledAfterThreeValues() {
    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofMillis(10)).take(3)
        )
        .thenAwait(Duration.ofMillis(30))
        .expectNext(0L, 1L, 2L)
        .verifyComplete();
}
~~~

With a virtual scheduler, create the publisher inside the Supplier passed to withVirtualTime so timers use the virtual scheduler installed by StepVerifier.

### Testing Cancellation

~~~java
@Test
void cancellationReachesSource() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<Long> source = Flux.interval(Duration.ofMillis(10))
        .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source)
        .thenAwait(Duration.ofMillis(30))
        .thenCancel()
        .verify();

    assertThat(cancelled).isTrue();
}
~~~

Testing cancellation is especially important for continuous streams because it confirms the server or publisher has an opportunity to stop the source and release resources when the client leaves.

### Testing Errors

~~~java
@Test
void streamTerminatesOnError() {
    Flux<String> source = Flux.concat(
        Flux.just("event-1", "event-2"),
        Flux.error(new IllegalStateException("feed failed"))
    );

    StepVerifier.create(source)
        .expectNext("event-1", "event-2")
        .expectErrorMessage("feed failed")
        .verify();
}
~~~

Requester/responder integration tests should also cover the actual transport, route metadata, serialization, multiple subscribers, client-initiated cancellation, source errors, and slow-consumer behavior.

## 13. Common Design Mistakes

| Symptom | Cause | Solution |
|---|---|---|
| Stream holds connection forever even after data ends | Source never emits onComplete | Choose a finite source or add a termination condition |
| Stream ends too early | Incorrect use of take, timeout, or filter | Check bounding conditions and event frequency |
| No events, yet client treats it as an error | Confusing silence with completion or connection failure | Clearly define idle and heartbeat policies |
| Server keeps working after client leaves the screen | Source does not react to cancel or cleanup is missing | Use doFinally/using and test CANCEL |
| Memory grows when client is slow | Unbounded buffer or source ignores demand | Bound buffers and choose drop/latest/persist |
| Duplicate events after retry | New subscription replays old data | Use sequence numbers, cursors, and deduplication |
| Client misses events | Buffer overflow, drop, or reconnect without replay | Choose clear data policies and recovery mechanisms |
| Frequent timeouts on low-activity feeds | Timeout is shorter than valid silent intervals | Adjust timeout or emit application heartbeats |

## 14. Process for Choosing Completion Conditions

When designing a request-stream, answer the following questions:

1. Does the source have a natural endpoint? If so, use a finite publisher and let onComplete end the stream.
2. If it is a continuous feed, who decides when to stop: the server, the client, or a business condition?
3. When the client no longer needs data, does cancellation stop the subscription and release resources?
4. If no events arrive for a period of time, is that normal or an error requiring a timeout?
5. If a consumer is slow, should data be buffered, dropped, coalesced, or should the stream be closed?
6. On error or connection loss, where does the client resume? Is there a cursor, sequence, or replay?
7. Do tests verify completion, error, cancellation, and backpressure?

Finite streams should end when the source completes or reaches a defined limit. Continuous streams need a clear lifecycle policy, typically ending via client cancellation, server-side closure on a business condition, or an error. Distinguishing these signals keeps RSocket streams stable and prevents holding resources indefinitely.

## Key Takeaways

- Request-stream sends one request and receives zero or more response payloads.
- A Flux can be finite or continuous; the Flux type itself does not indicate in advance when a stream ends.
- onComplete is normal completion; onError is error termination; cancel is a stop request from the subscriber.
- Continuous sources need explicit termination conditions or cancellation handling.
- RSocket uses demand/request N to regulate the number of emitted responses.
- Timeout limits the wait between signals; take(Duration) limits total monitoring duration.
- Retry creates a new subscription; resuming from the exact position requires a cursor/offset and duplicate handling.
- Always test completion, errors, cancellation, and slow-consumer behavior.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Protocol: Request-Stream](https://github.com/rsocket/rsocket/blob/master/Protocol.md)
- [Spring Framework: RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Reactive Streams Specification](https://github.com/reactive-streams/reactive-streams-jvm)
