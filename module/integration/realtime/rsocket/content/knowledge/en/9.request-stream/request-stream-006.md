# Handling Slow Consumers, Interruptions, and Mid-Stream Errors

A request-stream can remain active for a long period and emit many items. In practice, a consumer may process slower than the producer's rate, the connection may drop, or a business error may appear after the stream has already emitted several items. Without clear policies, the system can easily accumulate data in memory, lose updates, or terminate the stream unpredictably.

RSocket provides demand-based flow control to regulate how many payloads are sent; Reactive Streams and Reactor propagate demand signals through the pipeline. Still, backpressure alone does not solve every scenario: an emitter may be unstoppable, the application can still create internal buffers, and errors or disconnections still need handling strategies. This lesson explains how to design for slow consumers, handle interruptions, and decide whether to continue, recover, or restart a stream.

## 1. Why Can a Consumer Become Slow?

A consumer is the component receiving and processing stream items. Processing speed can drop because:

- Each item requires a database query or an external service call.
- A computation task consumes heavy CPU or memory.
- Multiple streams share threads, connection pools, or schedulers.
- The consumer processes sequentially while the producer emits data in bursts.
- The network or client device has low throughput.
- A large or complex item takes longer to decode and process.

Suppose a producer emits 1,000 events/second while the consumer can only process 600 events/second. If every event continues to be received and queued, the backlog grows by roughly 400 events per second. After 30 seconds, around 12,000 events may be waiting. Memory grows and data is processed increasingly late.

The goal is not merely keeping the connection open. The system must control pending work, know when to slow down, and clearly define what happens when it cannot keep up.

## 2. Demand and Backpressure Regulate the Stream

In Reactive Streams, a subscriber requests the number of items it is ready to receive via Subscription.request(n). The publisher may only emit within the total unfulfilled demand.

RSocket applies this flow-control mechanism to request-stream. When a requester opens a stream, it sends initial request N; afterwards, it can send REQUEST_N to grant additional demand. The responder may only emit payloads within the granted demand.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant R as RSocket Responder
    C->>R: REQUEST_STREAM (initial N = 2)
    R-->>C: PAYLOAD 1
    R-->>C: PAYLOAD 2
    Note over C: Process two items
    C->>R: REQUEST_N (N = 1)
    R-->>C: PAYLOAD 3
    Note over C: No more requested yet
~~~

When the consumer processes slowly and has not requested more items, the responder must wait for new demand. This lets downstream pressure propagate upstream, reducing data sent before the consumer is ready to receive it.

With request-channel, both peers can send streams simultaneously. Demand is managed per data direction; the consumer on each side throttles how many payloads the other side sends. One direction pausing requests does not necessarily end the other direction.

Backpressure works well when pipeline components honor demand. If the source is a callback, sensor, or library that cannot pause, a policy is needed at the ingestion boundary, such as bounded buffering, sampling, or dropping items.

## 3. Buffering and Policies When Consumers Fall Behind

A buffer temporarily holds items that have been received but not yet processed. It is useful for absorbing brief bursts, but it does not increase the consumer's sustained processing capacity.

If the average input rate persistently exceeds the processing rate, any finite buffer can eventually fill up. Therefore, decide in advance how to behave when full.

| Policy | Behavior | When Suitable |
|---|---|---|
| Backpressure | Slows or pauses emission based on demand | Emitter can honor demand |
| Bounded buffer | Holds items within a limit; on overflow, errors or invokes a handler | Short bursts where data must be kept within a bounded window |
| Drop | Discards some items when consumer cannot keep up | Intermediate data can be lost |
| Latest | Keeps only the latest value while downstream is busy | Current state matters more than history |
| Sample/window | Samples or aggregates data over time | High-frequency telemetry, dashboards |
| Durable queue/log | Writes events to durable storage | Must replay after consumer interruption |

For example, a dashboard displaying the current temperature can usually discard intermediate values and keep only the latest value. Conversely, payment or audit events must not be silently dropped; they require backpressure, durable storage, or an acknowledgment and reprocessing mechanism.

### Bounded Buffers in Reactor

You can set a buffer limit and handle overflow:

~~~java
Flux<Reading> readings = sensorSource
    .onBackpressureBuffer(
        1_000,
        overflowed -> log.warn("Buffer overflow at event: {}", overflowed)
    );
~~~

With this overload, the callback runs when the buffer overflows and the stream terminates with an overflow error. It does not silently drop items and continue. If business rules allow dropping and continuing, choose an operator or overload with an explicit drop policy and track the dropped item count. The callback also does not replace persisting events in durable storage when zero data loss is required.

For emitters that cannot be throttled, `onBackpressureBuffer` can absorb discrepancies within the configured limit. If the source continues emitting faster than processing speed, the buffer will fill and the application must execute its chosen policy.

### Keeping the Latest State

For data where only the most recent value matters:

~~~java
Flux<Temperature> latestTemperature = sensorSource
    .onBackpressureLatest();
~~~

This operator retains the latest value while downstream is not ready to receive. Intermediate values may be discarded. Do not use this for events where every item carries business significance.

### Batch Throttling and Limiting Concurrent Work

limitRate splits demand into smaller batches when propagating upstream:

~~~java
Flux<Event> events = eventSource
    .limitRate(128);
~~~

limitRate regulates the number of items requested in batches, not a per-second rate limit. If you need a limit of 100 events/second, use a rate limiter or time-based throttling mechanism.

If each event requires a database write and order must be preserved, process sequentially:

~~~java
Flux<WriteResult> results = events
    .concatMap(event -> repository.save(event), 32);
~~~

concatMap waits for the current task to complete before processing the next one. Prefetch bounds how many items are fetched ahead to wait for processing. If parallel processing is allowed, use flatMap with bounded concurrency and consider result ordering.

## 4. Avoiding Backlogs at Asynchronous Boundaries

Even when RSocket flow control works properly, an application can still accumulate queues inside its pipeline. Common locations:

- publishOn switches execution to another scheduler and maintains a queue with prefetch.
- flatMap holds multiple inner publishers and pending results.
- buffer and window accumulate items by count or time.
- Database clients, HTTP clients, or executors have their own queues.
- Decoders, transport, and the application may retain copies of payloads.

For example, publishOn decouples reading speed from processing speed:

~~~java
Flux<EnrichedEvent> enriched = incoming
    .publishOn(Schedulers.parallel(), 64)
    .map(this::enrich);
~~~

Prefetch 64 bounds how many items are prefetched at this boundary according to the operator's mechanics. If work in map is too heavy or the scheduler is saturated, monitor queue depth and latency. Increasing prefetch does not increase actual processing capacity.

Measure both the total number of queued items and their byte size. Bounding by item count alone is insufficient if payload sizes vary widely.

## 5. Distinguishing Single-Item Errors from Stream-Terminating Errors

In Reactive Streams, onError is a terminal signal: once a publisher emits an error, that stream does not emit any further items. RSocket represents interaction errors with an ERROR frame per Stream ID.

This differs from when a single item has invalid data while the stream can still continue. The application must decide whether an error belongs to the entire stream or is simply a failure result for one event.

| Situation | Appropriate Representation |
|---|---|
| Database connection failed; stream cannot continue | Terminate stream with error |
| One record is malformed; subsequent records can still be processed | Return a per-item error result or skip with logging |
| Caller lacks permission to access the stream | Reject the interaction |
| Data source is exhausted | Complete normally |
| Client no longer needs data | Cancel the stream |

To continue after a single-item error, represent results per event:

~~~java
public record EventResult(
    String eventId,
    boolean successful,
    String errorCode
) {}
~~~

Then handle errors inside each subtask instead of letting errors escape the entire Flux:

~~~java
Flux<EventResult> results = incomingEvents
    .flatMap(event ->
        process(event)
            .map(result -> new EventResult(
                event.id(), true, null))
            .onErrorResume(ex -> Mono.just(
                new EventResult(
                    event.id(), false, classify(ex))))
    , 8);
~~~

In this example, a failure in one `process` call turns into a failed `EventResult`; the outer stream continues with subsequent items. Bound concurrency and clearly decide processing order if event ordering matters.

## 6. Handling Mid-Stream Errors with Reactor

When an error genuinely terminates a publisher, Reactor provides operators to choose how to react. No single handling pattern fits all errors.

### Switching to a Fallback Source

~~~java
Flux<Quote> quotes = primaryQuoteFeed()
    .onErrorResume(error -> {
        log.warn("Primary quote feed failed", error);
        return backupQuoteFeed();
    });
~~~

onErrorResume subscribes to a backup publisher after the primary source emits an error. The backup source can keep emitting data to the subscriber, but that does not mean the original stream was spliced seamlessly from the exact point of failure. To avoid losing data, you need a cursor, sequence, or replayable storage.

### Converting Errors to Values

~~~java
Mono<Quote> quote = loadQuote(symbol)
    .onErrorReturn(Quote.unavailable(symbol));
~~~

This approach fits when a clear replacement value exists. Do not turn every error into default data if doing so hides system failures or misleads clients into treating fallback data as accurate.

### Bounded Retries

~~~java
Flux<Quote> quotes = quoteFeed()
    .retryWhen(
        Retry.backoff(3, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .filter(this::isTransientFailure)
    );
~~~

Retry should apply only to recoverable transient errors. With request-stream, retry can create a new subscription and start a new stream. Without a resume token, sequence, or cursor, data received prior to the error may be replayed or skipped depending on the source.

Never retry indefinitely. Bound attempts, backoff, jitter, and total deadline to avoid overload loops.

## 7. Handling Disconnections and Session Interruptions

Transport connection loss can cause active interactions to fail. Applications need to distinguish two cases:

- **Session does not support resume or resume fails:** the client must handle the error and decide whether to open a new stream.
- **Session supports RSocket Resumption and still holds enough state to recover:** both peers can continue the interrupted session per the protocol's resume mechanism.

Resumption is optional. Both sides must support and configure it appropriately; the responder must retain session state and sent frame data for the required window. When the connection is re-established, peers use a resume token and frame position to negotiate continuing the session.

Resumption restores frame transmission within the limits of retained state. It is not a durable event log, does not guarantee business data survives complete server process loss, and does not automatically provide exactly-once processing for application side effects.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_STREAM
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    Note over C,S: Transport interrupted
    C->>S: RESUME (if session supports it)
    S-->>C: RESUME_OK
    S-->>C: Replay unacknowledged frames
    S-->>C: Next PAYLOAD
~~~

If resume is unavailable, the client can create a new stream. To avoid missing data, the API should support a cursor or sequence number:

- Each event has a monotonically increasing ID or sequence within an appropriate scope.
- The client persists the last successfully processed position.
- On reconnect, the client requests data after that position.
- The server checks the available data range and responds if the cursor is too old.
- The client handles duplicates using idempotency or deduplication.

Cursor mechanisms depend on the application and data source; RSocket does not automatically build event history for a stream.

## 8. KEEPALIVE, Timeouts, and Recovery

RSocket has KEEPALIVE frames so peers can check session health and detect unresponsive connections. Keepalive configuration consists of a send interval and the maximum time without receiving a valid keepalive before treating the connection as lost.

Keepalive helps detect dead connections, but it does not indicate whether a business query is making progress. A peer may respond to keepalive while a route is stalled or a downstream database is slow.

Therefore, combine:

- Keepalive for transport session health.
- Timeouts or deadlines for each request and stream.
- Metrics for processing time and inter-item latency.
- Reconnect or resume policies.
- Cursors and sequences when the application must continue from a processed position.

Do not set keepalive too short, which causes healthy connections to be treated as lost during network jitter. Also do not use keepalive as a substitute for business timeouts.

## 9. Cancellation When Consumers Stop Watching

When a client closes a screen, changes filters, or no longer needs the stream, it should cancel the subscription. For an active RSocket interaction, cancellation propagates via a CANCEL frame on the Stream ID.

~~~java
Disposable subscription = requester
    .route("events.stream")
    .data(filter)
    .retrieveFlux(Event.class)
    .subscribe(this::renderEvent, this::showError);

// When the user leaves the screen or stops watching:
subscription.dispose();
~~~

The server must ensure the publisher reacts to cancellation and releases cursors, source subscriptions, buffers, or other resources. Cancellation does not roll back a committed transaction, nor does it guarantee an immediate stop of a blocking operation.

If a source cannot be canceled, limit generated work and stop at safe checkpoints. Do not let a stream abandoned by a client keep spawning unbounded background tasks.

## 10. Designing Recovery Strategies by Data Type

Do not apply the same policy to every stream. Base your choice on data semantics and replayability.

| Stream Type | When Consumer Is Slow | When Connection Drops |
|---|---|---|
| Current price or device status | Latest or sample | Re-subscribe and fetch a fresh snapshot |
| Aggregatable telemetry | Batch/window, controlled drop | Re-read from cursor if stored |
| Audit or financial events | Backpressure and durable storage | Resume or replay from acknowledged sequence |
| Ephemeral notifications | Bounded buffer, age limit | Old notifications may be skipped per business rules |
| Control commands | Rate limiting, acknowledgments, idempotency | Query command status before resending |

For loss-tolerant data, latest or drop policies keep latency low. For zero-loss data, durable storage and processing-progress acknowledgments are necessary. An open RSocket stream does not replace a message broker or event store.

## 11. Observing and Testing Slow Consumers

Track metrics to detect when consumers fall behind:

- Items emitted and items processed per second.
- Current demand or how often the requester grants REQUEST_N.
- Buffer depth and overflow counts.
- Items dropped or replaced by latest.
- Latency from emission to processing.
- Active stream count, cancellations, and error counts.
- Disconnects, reconnects, successful resumes, and failed resumes.
- Replayed events and deduplicated duplicate events.

### Testing Controlled Demand

StepVerifier can assert that a publisher emits items only when the test grants demand:

~~~java
StepVerifier.create(eventSource, 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(firstEvent, secondEvent)
    .thenRequest(1)
    .expectNext(thirdEvent)
    .thenCancel()
    .verify();
~~~

The test starts with zero demand, requests two items, and then requests one more item. Afterwards, the subscriber cancels the stream. This tests the publisher at the Reactive Streams layer; add RSocket integration tests to verify that flow control and cancellation map properly across the transport.

### Testing Mid-Stream Errors

~~~java
StepVerifier.create(
        Flux.just(1, 2)
            .concatWith(Mono.error(
                new IllegalStateException("source failed"))))
    .expectNext(1, 2)
    .expectError(IllegalStateException.class)
    .verify();
~~~

This test verifies two items are emitted before the stream terminates with an error. Add tests for onErrorResume, bounded retries, and per-item error result policies.

### Testing Interruptions and Recovery

At the client/server integration level, simulate:

1. Consumer processing slower than producer, verifying demand drops or buffer grows within bounds.
2. Buffer filling up and verifying the correct overflow policy.
3. One item failing while the stream continues via per-item results.
4. Source error terminating the stream and retries occurring only within configured limits.
5. Transport disconnect while a stream is active.
6. Resume when both peers still retain required state.
7. Failed resume followed by re-subscribing from a cursor.
8. Replayed events causing no duplicate side effects.
9. Client canceling the stream and server releasing resources.

## 12. Mid-Stream Troubleshooting Workflow

When a real-time stream slows down, errors, or drops, inspect in order:

1. **Determine scope:** is only one stream, one route, or the entire connection affected?
2. **Check rates:** is the producer emitting faster than the consumer, or has the source stopped emitting?
3. **Check demand and queues:** is the consumer granting more demand, and which buffer is growing?
4. **Classify termination:** did the stream complete, get canceled, emit ERROR, or suffer a transport disconnect?
5. **Choose recovery:** continue the session via resume, retry the source, or open a new stream from a cursor?
6. **Protect data:** use sequences, idempotency, and deduplication if replay occurs.
7. **Verify resources:** ensure old subscriptions, queues, cursors, and background tasks were cleaned up.

Do not immediately retry every error. Validation or authorization errors usually do not resolve on retry. Transient network or downstream service errors can be retried, but must include backoff, attempt limits, and a time budget.

## 13. Conclusion

When a consumer is slow, demand and backpressure regulate payload delivery; bounded buffers absorb brief bursts and require clear policies when full. When an item fails, decide whether the failure affects only that item or must terminate the entire stream. When transport drops, use RSocket Resumption if the session is configured and still holds state, or open a new stream from an application-managed cursor/sequence.

A reliable real-time RSocket system coordinates flow control, queue bounds, error handling, cancellation, timeouts, keepalive, and data recovery. Choose policies based on whether data may be lost or must be durably stored; measure backlogs and latency; and test slow consumers, mid-stream errors, and reconnects to avoid lost data or duplicate processing.
