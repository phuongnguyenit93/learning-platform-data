# Turning Reactive Data Sources into a Request-Stream

## Context: One Request Can Open a Continuous Data Stream

In RSocket, request-stream is an interaction in which the client sends an initial request and the server returns zero, one, or more payloads over time. With Spring, a route handler method can return a Flux; Spring connects that publisher to the RSocket responder and streams the elements as the response stream.

This approach fits when data already comes from a reactive source, such as:

- A repository using R2DBC returning a Flux of records.
- WebClient reading a response body as a Flux from another service.
- A reactive Kafka consumer emitting new records.
- A telemetry source or event bus emitting events over time.
- A legacy callback API that needs to be wrapped as a Publisher.

The core idea is keeping data in a reactive pipeline from reading the source to sending the response. When the client reduces demand or cancels the subscription, the signal should propagate back to the source publisher to throttle or stop reading data.

This lesson explains how to turn such data sources into a request-stream, choose between cold and hot sources, manage backpressure, errors, cancellation, and test the data flow end-to-end.

## 1. Request-Stream Takes One Request and Returns Many Responses

Request-stream has one initial request payload. This payload typically carries query criteria such as a sensor ID, time range, filter, or cursor. The server uses the request to create a Publisher and emit multiple responses.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant H as Spring Message Handler
    participant S as Reactive Data Source
    C->>H: REQUEST_STREAM sensor.readings
    H->>S: Create Flux by sensorId
    S-->>H: onNext(event 1)
    H-->>C: PAYLOAD event 1
    C-->>H: REQUEST_N
    S-->>H: onNext(event 2..N)
    H-->>C: PAYLOAD event 2..N
    S-->>H: onComplete
    H-->>C: COMPLETE
~~~

For example, a route can be declared as follows:

~~~java
public record SensorQuery(
    String sensorId,
    Instant from,
    Instant to
) {}

public record ReadingEvent(
    String sensorId,
    long sequence,
    Instant observedAt,
    double temperature
) {}

@Controller
class SensorStreamController {

    private final ReadingService readingService;

    SensorStreamController(ReadingService readingService) {
        this.readingService = readingService;
    }

    @MessageMapping("sensor.readings")
    Flux<ReadingEvent> readings(@Payload SensorQuery query) {
        return readingService.streamReadings(query);
    }
}
~~~

The client sends one SensorQuery and receives multiple ReadingEvents:

~~~java
Flux<ReadingEvent> readings = requester
    .route("sensor.readings")
    .data(new SensorQuery(
        "sensor-01",
        Instant.now().minus(Duration.ofMinutes(10)),
        Instant.now()
    ))
    .retrieveFlux(ReadingEvent.class);
~~~

Spring uses the Flux return type to determine that the response is a stream. Each element is encoded as a separate payload. When the publisher completes, the interaction ends normally; when the publisher emits an error, the interaction terminates with an error; when the client cancels the subscription, cancellation propagates to the server.

### Distinguishing Request-Stream and Request-Channel

Request-stream has only one initial request payload and multiple response payloads. Request-channel allows the client to send a Publisher of multiple payloads while the server can also return multiple payloads.

| Need | Suitable interaction |
|---|---|
| Send one query, receive many records | Request-stream |
| Send one command, receive one result | Request-response |
| Send many commands and receive many acknowledgements | Request-channel |
| Send a notification requiring no business response | Fire-and-forget |

If the input is a Flux of queries or commands, it is no longer pure request-stream; consider request-channel. Choosing the right interaction gives the route a clear data contract.

## 2. Turning a Reactive Repository into a Response Stream

The easiest source to integrate is a repository that already returns a Publisher. With Spring Data R2DBC, a repository method can return a Flux of entities matching query criteria.

Example:

~~~java
public interface ReadingRepository
        extends ReactiveCrudRepository<ReadingEntity, Long> {

    Flux<ReadingEntity> findBySensorIdAndObservedAtBetweenOrderBySequenceAsc(
        String sensorId,
        Instant from,
        Instant to
    );
}
~~~

The service maps entities to wire DTOs:

~~~java
@Service
class ReadingService {

    private final ReadingRepository repository;

    ReadingService(ReadingRepository repository) {
        this.repository = repository;
    }

    Flux<ReadingEvent> streamReadings(SensorQuery query) {
        return Flux.defer(() ->
            repository
                .findBySensorIdAndObservedAtBetweenOrderBySequenceAsc(
                    query.sensorId(),
                    query.from(),
                    query.to()
                )
                .map(entity -> new ReadingEvent(
                    entity.getSensorId(),
                    entity.getSequence(),
                    entity.getObservedAt(),
                    entity.getTemperature()
                ))
        );
    }
}
~~~

**Flux.defer** delays invoking the repository until a subscriber arrives. This is useful when each request-stream needs its own query execution. Two clients subscribing to the same route create two subscriptions and can execute two independent queries.

Do not return persistence entities directly if they contain internal fields, lazy relationships, or structures that do not belong in the API contract. Map them to a DTO with a stable schema, versioning it if the payload is consumed by multiple applications.

### Finite Database Sources vs. Live Sources

A typical R2DBC query usually returns a finite result set and then completes. It can still be streamed as a request-stream, but the stream will end once all rows are read.

If you want to push new data continuously, you need a live source such as a change feed, CDC, reactive message broker, or event bus. Do not assume a Flux from a database query automatically watches rows inserted after the query completes.

You can combine an initial snapshot with a live update source, but you must define a consistency boundary between the two. Without a shared cursor or high-watermark, events arriving during the handoff from snapshot to live may be missed or duplicated.

## 3. Turning a WebClient Response Body into a Request-Stream

WebClient can read a response body as a Flux. When an upstream service returns a JSON array or a stream of elements, the RSocket server can transform and forward them to its own client.

~~~java
@Service
class RemoteReadingService {

    private final WebClient webClient;

    RemoteReadingService(WebClient webClient) {
        this.webClient = webClient;
    }

    Flux<ReadingEvent> streamRemoteReadings(String sensorId) {
        return webClient.get()
            .uri(uriBuilder -> uriBuilder
                .path("/sensors/{sensorId}/readings")
                .build(sensorId))
            .retrieve()
            .bodyToFlux(ReadingEvent.class)
            .onErrorMap(error ->
                new UpstreamReadException(
                    "Cannot read sensor stream",
                    error
                )
            );
    }
}
~~~

The handler simply returns the publisher:

~~~java
@MessageMapping("sensor.remote-readings")
Flux<ReadingEvent> remoteReadings(@Payload SensorQuery query) {
    return remoteReadingService.streamRemoteReadings(query.sensorId());
}
~~~

WebClient and RSocket both use reactive pipelines, so responses from upstream can be forwarded according to downstream demand. There is no need to create extra threads or manually subscribe to WebClient.

Configure appropriate timeouts, upstream authentication, and response size limits. If upstream is an infinite stream, define a termination policy such as maximum duration, cursor, or client cancellation.

## 4. Turning a Reactive Message Consumer into a Stream

A reactive message broker can provide a Publisher for new records. For example, with Reactor Kafka, a receiver emits records from a topic:

~~~java
Flux<ReadingEvent> streamKafkaReadings(String sensorId) {
    return kafkaReceiver.receive()
        .filter(record ->
            sensorId.equals(record.key()))
        .map(record -> record.value());
}
~~~

This illustrates a reactive source; receiver configuration, consumer groups, partition assignment, and offset commits must be managed according to the application lifecycle.

Do not automatically commit Kafka offsets immediately upon mapping a record to a DTO or right when RSocket sends the payload. Emitting a record to the client does not prove the client committed the business work. If business guarantees are needed, use a dedicated application ACK/checkpoint and explicitly design the relationship between Kafka offsets and consumer state.

A receiver shared across multiple clients needs an appropriate distribution policy. If each client must receive every event, choose the right consumer group or fan-out architecture; do not assume multiple subscribers on a single Kafka receiver all receive a copy of every record.

## 5. Wrapping a Callback API into a Flux

Not every source supports Reactive Streams. A legacy telemetry library may register a listener and invoke callbacks whenever data arrives. You can wrap that API using **Flux.create**.

Suppose the callback API looks like this:

~~~java
interface EventRegistration {
    void cancel();
}

interface LegacyEventSource {
    EventRegistration subscribe(
        Consumer<Reading> onNext,
        Consumer<Throwable> onError,
        Runnable onComplete
    );
}
~~~

Adapter converting the callback into a Flux:

~~~java
Flux<Reading> adapt(LegacyEventSource source) {
    return Flux.create(sink -> {
        EventRegistration registration = source.subscribe(
            sink::next,
            sink::error,
            sink::complete
        );

        sink.onDispose(registration::cancel);
    }, FluxSink.OverflowStrategy.ERROR);
}
~~~

When downstream cancels or the stream terminates, the onDispose callback cancels the listener registration. This prevents the listener from continuing to hold references to the handler after the client disconnects.

**Flux.create** fits callbacks that may emit from multiple threads. If the source guarantees single-threaded emissions, Flux.push may be more suitable. Choose the adapter according to the source's concurrency contract.

### An Adapter Does Not Create Backpressure for a Callback API

Flux.create brings callbacks into the reactive pipeline, yet the callback source may still emit faster than demand. The overflow strategy in the example is ERROR: if downstream cannot keep up, the stream terminates with an error instead of silently accumulating unbounded data.

If the callback API supports pause/resume or requesting more items on demand, the adapter should connect sink demand to that API. If the source cannot be paused, pick an explicit policy:

- Bound the buffer and handle overflow.
- Drop events on overload if data loss is acceptable.
- Keep only the latest value if only current state is needed.
- Emit an error and require the client to resubscribe.
- Persist events to a durable log before streaming them.

Never use an unbounded buffer for a source with an uncontrolled rate. Memory can grow continuously when clients are slow or disconnect.

## 6. Distinguishing Cold and Hot Sources

A Cold Publisher generates or reads data separately for each subscription. A Hot Publisher emits data independently of any specific subscriber and can be observed by multiple subscribers at once.

| Characteristic | Cold source | Hot source |
|---|---|---|
| When it starts | Typically upon subscription | May emit before any subscriber exists |
| Per subscriber | May create its own query or stream | May share an already-running stream |
| Examples | R2DBC query, WebClient request | Telemetry bus, event sink, shared feed |
| Cancelling one subscriber | Cancels that subscription's own work | Typically only detaches that subscriber; shared source keeps running |
| Main risk | Many clients trigger many queries | Fan-out, buffering, and slow subscribers |

### Cold Source with Flux.defer

~~~java
Flux<ReadingEvent> streamForClient(SensorQuery query) {
    return Flux.defer(() ->
        readingService.streamReadings(query)
    );
}
~~~

Each subscription to the route creates a fresh source. This is usually the right behavior when each client has its own filter, access permissions, or cursor.

### Hot Source with Reactor Sinks

You can use Sinks.Many to feed callbacks or internal events into a shared Flux:

~~~java
class TelemetryEventBus {

    private final Sinks.Many<ReadingEvent> sink =
        Sinks.many().multicast().onBackpressureBuffer(256, false);

    void publish(ReadingEvent event) {
        Sinks.EmitResult result = sink.tryEmitNext(event);

        if (result.isFailure()) {
            // Record metrics and apply overflow/retry policy.
            log.warn("Cannot publish telemetry event: {}", result);
        }
    }

    Flux<ReadingEvent> events() {
        return sink.asFlux();
    }
}
~~~

This is a hot source. Routes can filter data per sensor:

~~~java
@MessageMapping("sensor.live")
Flux<ReadingEvent> live(@Payload SensorQuery query) {
    return telemetryEventBus.events()
        .filter(event ->
            query.sensorId().equals(event.sensorId()));
}
~~~

The example uses a bounded buffer of 256 items and disables auto-cancel so the shared sink stays alive when the last subscriber leaves. When the buffer fills up, tryEmitNext may return FAIL_OVERFLOW; the application must record metrics and apply an appropriate policy. If you want the sink to terminate automatically when the last subscriber cancels, choose auto-cancel according to the desired lifecycle. A slow subscriber can also increase buffer pressure on a multicast sink, so consider per-client queues or drop strategies if business rules allow. If every event must be durably stored, an in-memory sink cannot replace an event log or message broker.

Do not call subscribe inside the publish method or handler to spawn a hidden background flow. Let Spring/RSocket manage each request-stream's subscription and let a separate component manage the hot source's lifecycle.

## 7. Applying Filter, Map, Window, and Buffer Before Sending

Reactive operators turn a general source into a response matching the route contract.

Example threshold filtering:

~~~java
Flux<ReadingEvent> stream = source
    .filter(event -> event.temperature() >= 30.0)
    .map(this::toPublicEvent);
~~~

Example batching:

~~~java
Flux<ReadingBatch> batches = source
    .bufferTimeout(100, Duration.ofSeconds(1))
    .filter(batch -> !batch.isEmpty())
    .map(ReadingBatch::new);
~~~

Batching reduces payload count and protocol overhead, but increases latency because the server may wait until the batch count or timeout is reached. Choose batch sizes according to SLAs and maximum payload limits.

You can cap the number of elements:

~~~java
Flux<ReadingEvent> latestWindow = source.take(500);
~~~

take(500) emits at most 500 events and completes. This creates a finite stream; if the client wants to continue, it can open a new request-stream with the next cursor.

Avoid operators that alter data semantics without documenting them in the contract. For example, distinct removes duplicate events by equality, yet it does not replace idempotency or durable deduplication.

## 8. Backpressure: Connecting Client Demand to the Data Source

RSocket has flow control based on REQUEST_N. The client signals how many payloads it is ready to receive; the server emits data according to credits and demand. In Spring, the reactive publisher is wired to the interaction so demand can propagate back through the pipeline.

~~~mermaid
flowchart LR
    A["Slow client"] --> B["Reduces demand / REQUEST_N"]
    B --> C["RSocket response stream"]
    C --> D["Upstream Flux receives demand"]
    D --> E["Reactive source reads on demand"]
~~~

If the source is R2DBC, WebClient, or a Reactive Streams-compliant Publisher, demand can propagate upstream. This helps limit reading data beyond consumption capacity.

Useful operators:

| Operator | Effect | Notes |
|---|---|---|
| limitRate(n) | Splits upstream demand requests into smaller chunks | Does not replace source resource limits |
| onBackpressureBuffer(n) | Buffers up to n elements | Must handle overflow |
| onBackpressureDrop() | Drops items when downstream cannot keep up | Only suitable when data loss is acceptable |
| onBackpressureLatest() | Retains only the latest value | Fits state updates, not complete event streams |
| publishOn(scheduler, prefetch) | Switches scheduler and creates a prefetch queue | Adds a queue and memory to manage |

Bounded buffer example:

~~~java
Flux<ReadingEvent> bounded = source
    .onBackpressureBuffer(
        256,
        dropped -> metrics.bufferOverflow(dropped)
    );
~~~

If the buffer fills up, the overflow callback fires. The application must decide whether to emit an error, write to a dead-letter store, drop, or stop the source. For business data that cannot be lost, do not pick DROP or LATEST merely to avoid overload errors.

### Backpressure Cannot Fix an Unthrottlable Source

A callback API may push data regardless of subscriber demand. In that case, Reactor must buffer or apply an overflow policy. To truly throttle the source, the adapter needs to invoke pause/resume or request(n) on the source API if supported.

Avoid adding publishOn with large prefetch values at every layer. Each queue increases the total number of items that can sit in memory. Account for the combined buffers across source, operators, transport, and consumer.

## 9. Cancellation and Source Lifecycle

When the client cancels a request-stream, the server-side subscription is cancelled. Cancellation must propagate to the source to stop queries, remove listeners, or stop reading from a broker if the subscription serves only that interaction.

Lifecycle observation example:

~~~java
@MessageMapping("sensor.live")
Flux<ReadingEvent> live(@Payload SensorQuery query) {
    return Flux.defer(() -> telemetrySource.open(query.sensorId()))
        .doOnSubscribe(subscription ->
            metrics.streamOpened(query.sensorId()))
        .doOnCancel(() ->
            metrics.streamCancelled(query.sensorId()))
        .doFinally(signal ->
            metrics.streamTerminated(query.sensorId(), signal));
}
~~~

doOnCancel and doFinally fit metrics and logging. If the source owns resources such as files, cursors, or listeners that must be closed, bind the resource to the publisher using using/usingWhen or ensure the adapter registers cleanup via onDispose.

For synchronous resources:

~~~java
Flux<Reading> readings = Flux.using(
    () -> legacySource.openCursor(sensorId),
    cursor -> cursor.readAll(),
    ReadingCursor::close
);
~~~

For asynchronous cleanup, use usingWhen and supply cleanup publishers for complete, error, and cancel. Do not use doFinally to fire an asynchronous cleanup call and assume Reactor will wait for it to finish.

Do not call subscribe manually inside `@MessageMapping`. If a handler subscribes manually, that pipeline has an independent lifecycle and may keep running after the client cancels the stream. Return the Flux directly so the framework owns the subscription.

## 10. Handling Data Source Errors

Errors in an upstream source terminate the request-stream with an error unless handled. Failure sources can include database timeouts, HTTP 5xx responses, broker disconnects, decoding errors, or errors emitted by a callback adapter.

Technical errors can be mapped to domain errors:

~~~java
Flux<ReadingEvent> stream = source
    .map(this::toEvent)
    .onErrorMap(error ->
        new ReadingStreamException(
            "Reading source failed",
            error
        )
    );
~~~

When an appropriate fallback exists, use onErrorResume intentionally:

~~~java
Flux<ReadingEvent> stream = primarySource()
    .onErrorResume(error -> {
        if (isTemporary(error)) {
            return fallbackSource();
        }
        return Flux.error(error);
    });
~~~

Do not use onErrorComplete to hide errors if the client needs to know the stream stopped abnormally. When retrying, consider whether resubscribing re-runs the query from the beginning or replays previously sent events. The source needs a cursor or offset to avoid duplicating data on retry.

For long-lived streams, define client-side timeouts, keepalives, and reconnect policies. Reconnecting may create a new interaction; resuming accurately requires an application-contract cursor/checkpoint. Do not assume a failed Flux automatically reconnects simply because the transport supports Resume.

## 11. Controlling Subscriptions and Sharing Data Safely

Each request-stream is a subscription with its own lifecycle. If a route is invoked concurrently by multiple clients, decide whether data is produced per client or shared.

- With cold sources, each request may run its own query. Bound subscription counts and database load.
- With hot sources, multiple requests may receive from one source. Filter by principal and query before sending data.
- With global sources, do not let one client cancelling its subscription dispose the entire event bus.
- With session-scoped sources, close resources when the connection or interaction ends.
- With expensive sources, you may share upstream while still enforcing per-subscriber filters, authorization, and backpressure.

Do not use cache or share carelessly. cache can retain stale data and replay it to new subscribers; share/refCount can dispose upstream when the last subscriber leaves. Choose operators according to desired semantics and test behavior when the first and last subscribers connect.

All tenant, sensor, or user filters must be enforced server-side. Never trust a sensorId in the request if the caller lacks permission to view that sensor.

## 12. Client Consumption of Request-Stream

Clients receive multiple responses using retrieveFlux:

~~~java
Flux<ReadingEvent> stream = requester
    .route("sensor.readings")
    .data(new SensorQuery(
        "sensor-01",
        Instant.now().minus(Duration.ofMinutes(5)),
        Instant.now()
    ))
    .retrieveFlux(ReadingEvent.class);
~~~

You can subscribe to display or process data:

~~~java
Disposable subscription = stream.subscribe(
    event -> dashboard.update(event),
    error -> dashboard.showError(error),
    () -> dashboard.showCompleted()
);
~~~

When the user leaves the screen or the component closes, dispose the subscription:

~~~java
subscription.dispose();
~~~

In end-to-end reactive applications, prefer composing the Flux rather than subscribing early. For instance, a service can return the stream to a higher layer; only the component owning the UI or worker lifecycle subscribes and holds the Disposable for cancellation.

If the consumer processes slowly, demand drops and backpressure can propagate back to the server. If the consumer performs asynchronous side effects, chain them into the pipeline with concatMap or flatMap with bounded concurrency; do not launch fire-and-forget async tasks inside onNext and treat them as completed.

## 13. Testing Source-to-Request-Stream Conversion

Test the source pipeline first, then test the RSocket route over a test transport.

### Unit Testing with TestPublisher and StepVerifier

~~~java
@Test
void mapsReactiveSourceIntoReadingEventsAndPropagatesCancel() {
    TestPublisher<Reading> source = TestPublisher.create();

    Flux<ReadingEvent> result = source.flux()
        .map(reading -> new ReadingEvent(
            reading.sensorId(),
            reading.sequence(),
            reading.observedAt(),
            reading.temperature()
        ));

    StepVerifier.create(result)
        .then(() -> source.next(sampleReading(1)))
        .expectNextMatches(event -> event.sequence() == 1)
        .thenCancel()
        .verify();

    source.assertCancelled();
}
~~~

This test verifies mapping and that cancellation propagates back to the publisher. You can add error tests with TestPublisher.error(...) and demand tests with StepVerifier using a bounded initial request.

### Testing the RSocket Route

An integration test should start the responder and requester over a test transport, then invoke the route:

~~~java
StepVerifier.create(
    requester.route("sensor.readings")
        .data(new SensorQuery("sensor-01", from, to))
        .retrieveFlux(ReadingEvent.class)
)
.expectNextMatches(event ->
    event.sensorId().equals("sensor-01"))
.expectNextCount(2)
.verifyComplete();
~~~

Cases to cover:

| Case | What to verify |
|---|---|
| Source emits 3 items | Client receives all 3 payloads and completes |
| Empty source | Stream completes without emitting payloads |
| Source errors | Client receives the corresponding error |
| Client cancels after a few payloads | Upstream source receives cancellation |
| Low client demand | Source is not read beyond policy |
| Multiple concurrent clients | Cold/hot semantics match design |
| Unauthorized client | Server rejects before opening the source |
| Callback source too fast | Overflow policy is enforced and metrics are recorded |

For hot sources, test late subscribers, slow subscribers, and zero subscribers. For callback adapters, verify the listener is removed on cancel as well as on source complete/error.

## 14. Common Mistakes

| Practice | Consequence | Remedy |
|---|---|---|
| Calling subscribe inside `@MessageMapping` | Source runs detached from request lifecycle | Return Flux directly |
| Using request-stream for multiple input requests | Wrong interaction model | Use request-channel |
| Assuming a database query emits live updates automatically | Stream ends after the existing result set | Use a change feed, broker, or event source |
| Using a hot source without defining fan-out | Clients may not receive the expected set of events | Explicitly choose multicast/broadcast and consumer groups |
| Using unbounded buffers | Memory grows when clients are slow | Bounded buffers and overflow policies |
| Treating REQUEST_N as an application ACK | Confuses demand with business processing | Use a separate ACK/checkpoint if needed |
| Committing Kafka immediately on emitting payload | Events may be lost before client commits | Manage offsets per processing contract |
| Not cleaning up listeners on cancel | Listener leaks and keeps receiving events | Use onDispose/using |
| Retrying a stream from the beginning | Re-emits already-sent data | Resume from a confirmed cursor/offset |
| Using onErrorComplete to hide errors | Client thinks stream completed normally | Return error or a contracted fallback |
| Sharing a Flux across tenants with improper filtering | Cross-client data leak | Authenticate and filter by principal on the server |
| Unbounded concurrency when processing events | Increases load and scrambles checkpoint order | Bound concurrency, preserve ordering per partition |

## Conclusion

Turning a reactive data source into a request-stream is primarily about preserving the Publisher throughout the pipeline and letting RSocket manage response emission according to demand. A Spring route can take a query, call a repository, WebClient, Kafka, or a callback adapter, and return a Flux of DTOs. Clients use retrieveFlux to consume the payloads.

Distinguish cold sources from hot sources before sharing streams; map entities to DTOs; define backpressure policies for unthrottlable sources; propagate cancellation to databases, brokers, or listeners; and handle errors under an explicit contract. Never call subscribe or block inside handlers. Test data emission, demand, errors, multiple subscribers, and cancellation to ensure the request-stream accurately reflects the data source lifecycle.

## References

- [Spring Framework — RSocket Messaging](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocket Protocol — Request Stream and Flow Control](https://rsocket.io/about/protocol/)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Spring Data R2DBC — Reactive Repositories](https://docs.spring.io/spring-data/relational/reference/r2dbc.html)
- [Spring WebClient — Reactive HTTP Client](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html)
- [Reactor Kafka](https://projectreactor.io/docs/kafka/release/reference/)