# Filtering, Transforming, and Limiting Data Before Transmission

An RSocket request-stream can emit data continuously over a long period. If the server sends every raw event, the client has to receive and process unnecessary items while the network and memory carry extra traffic. A well-designed Reactor pipeline can filter data on demand, transform it into an appropriate structure, limit the count or emission duration, and throttle source demand before payloads are sent over RSocket.

Operator placement matters greatly. Filtering and transforming on the server side before returning a Flux reduces the data serialized and transmitted over the network. If filtering happens only after the client receives the data, the application may reduce UI work, but bandwidth has already been consumed. This lesson uses Java, Project Reactor, and Spring RSocket to build controlled request-stream pipelines.

## Learning Objectives

After this lesson, you will be able to:

- Choose where to place filtering and transformation on the server or client according to processing goals.
- Use operators such as filter, map, filterWhen, flatMap, and concatMap to build pipelines.
- Limit item count or lifetime of a stream using take, takeWhile, and takeUntil.
- Reduce emission frequency using sample or debounce when business logic allows skipping intermediate values.
- Distinguish limitRate from item limits, rate limits, and RSocket flow control.
- Choose appropriate backpressure policies for fast data sources or sources that do not honor demand.

## 1. Data Pipeline Before Transmission

In the request-stream model, the client sends one request and the server returns a stream of multiple items. With Spring RSocket, a handler can return a Flux:

~~~java
@MessageMapping("sensors.readings")
public Flux<SensorReading> readings(
        @Payload SensorQuery query) {
    return sensorService.streamReadings(query.deviceId());
}
~~~

Spring turns items emitted by the publisher into stream payloads. Each item passes through operators before reaching encoding and transmission over RSocket. Therefore, the server-side pipeline is the right place to select data, remove sensitive fields, or map to public DTOs.

A typical pipeline looks like:

~~~text
Data source
    -> filter by condition
    -> transform to DTO
    -> limit count/duration
    -> regulate demand and backpressure
    -> encode payload
    -> RSocket request-stream
~~~

Operators are lazy processing steps. They are assembled when building the pipeline and executed when subscribed. In RSocket, each request-stream creates a subscription to the request's publisher; canceling the stream must propagate back to the source to release resources.

## 2. Filtering Items with filter

The filter operator only passes forward items that satisfy a predicate. Non-matching items are excluded from the stream:

~~~java
Flux<SensorReading> highTemperatureReadings =
        sensorService.streamReadings("sensor-17")
                .filter(reading -> reading.temperatureCelsius() >= 30.0);
~~~

This example emits only measurements with a temperature of 30 degrees Celsius or higher. If the source emits 100 measurements and only 8 meet the condition, the subscriber receives only 8 items.

### 2.1. Combining Multiple Conditions

Conditions can be combined with logical operators:

~~~java
Flux<SensorReading> selected = source
        .filter(reading ->
                reading.temperatureCelsius() >= 30.0
                && reading.batteryPercent() > 10
                && reading.quality() == ReadingQuality.VALID);
~~~

Evaluate cheap conditions that eliminate many items before expensive processing steps. For instance, filter valid devices or statuses before calling an enrichment service.

### 2.2. filter vs. takeWhile

These two operators have different semantics:

~~~java
Flux<Integer> values = Flux.just(2, 4, 7, 8, 10);

Flux<Integer> filtered = values.filter(value -> value % 2 == 0);
// Result: 2, 4, 8, 10

Flux<Integer> prefix = values.takeWhile(value -> value < 7);
// Result: 2, 4
~~~

filter checks every item and continues finding matching items later in the stream. takeWhile ends the stream as soon as it encounters the first item that fails the condition; the item that fails the condition is not emitted either. Therefore, use takeWhile when data is ordered and the condition defines a prefix of the stream.

If you also want to emit the first item that satisfies a stopping condition, use takeUntil:

~~~java
Flux<Integer> throughThreshold =
        Flux.just(2, 4, 7, 8, 10)
                .takeUntil(value -> value >= 7);
// Result: 2, 4, 7
~~~

takeUntil emits the matching item and then completes.

### 2.3. Asynchronous Filtering with filterWhen

Sometimes a filter condition requires calling an asynchronous service, such as checking permission to view a device. Reactor provides filterWhen to accept a boolean publisher:

~~~java
Flux<SensorReading> visibleReadings =
        source.filterWhen(reading ->
                accessService.canRead(
                        authenticatedUserId,
                        reading.deviceId()));
~~~

filterWhen emits an item only when the predicate publisher returns true. Because the check may access a cache or remote service, bound its latency and handle errors. For permission checks, verification errors should deny access; do not convert errors to true and allow the stream to keep emitting data.

## 3. Transforming Data with map

map transforms each item into another value. This is a common way to convert internal entities into client-facing DTOs:

~~~java
public record SensorReading(
        String deviceId,
        double temperatureCelsius,
        double humidityPercent,
        double batteryPercent,
        Instant recordedAt,
        String internalDiagnostic) {
}

public record SensorReadingView(
        String deviceId,
        double temperatureCelsius,
        Instant recordedAt) {
}

Flux<SensorReadingView> publicReadings = source
        .map(reading -> new SensorReadingView(
                reading.deviceId(),
                reading.temperatureCelsius(),
                reading.recordedAt()));
~~~

The DTO contains only the fields the client needs. This transformation also prevents accidentally sending internal fields such as diagnostics, system keys, or data that must not be exposed.

### 3.1. Order of filter and map

Operator order affects cost and processing semantics:

~~~java
Flux<SensorReadingView> result = source
        .filter(reading -> reading.temperatureCelsius() >= 30.0)
        .map(this::toPublicView);
~~~

If the condition can be evaluated on the raw data, filter first and then transform. Excluded items then avoid DTO creation or extra processing.

However, if the condition can only be evaluated on the transformed type, map first. Choose the order based on required data and actual cost.

### 3.2. map, flatMap, and concatMap

map is used when each item produces a single synchronous value. If the transformation returns a publisher, choose the right combination operator:

~~~java
// Multiple enrichment operations can run concurrently.
Flux<EnrichedReading> concurrent = source
        .flatMap(reading -> enrichmentService.enrich(reading), 8);

// Runs sequentially, preserving input item order.
Flux<EnrichedReading> ordered = source
        .concatMap(enrichmentService::enrich);

// Runs concurrently while emitting results in input order.
Flux<EnrichedReading> concurrentOrdered = source
        .flatMapSequential(reading -> enrichmentService.enrich(reading), 8);
~~~

flatMap allows multiple asynchronous tasks to run concurrently, so results may arrive out of the original order. The concurrency parameter limits the number of active inner publishers; prefetch also affects how many items are requested ahead. concatMap processes the next inner publisher only after the current one completes, fitting when ordering is mandatory. flatMapSequential allows concurrent processing while preserving result emission order.

Do not set concurrency too high when each item calls a remote service. Too many concurrent tasks can increase connection counts, queue lengths, and pressure on dependent services.

## 4. Limiting the Number of Emitted Items

A request-stream can run indefinitely. When business logic only needs a fixed number of items, use take:

~~~java
Flux<SensorReading> firstHundred = source.take(100);
~~~

take(100) emits at most 100 items, then completes and cancels the upstream subscription. If the pipeline is on the server, this cancellation lets the source stop work for that request. With shared sources, understand how the sharing operator handles cancellation so you do not inadvertently stop data for other subscribers.

### 4.1. Limiting After Filtering vs. Before Filtering

These two forms are not equivalent:

~~~java
// Emits at most 10 matching items.
Flux<SensorReading> tenMatches = source
        .filter(this::isImportant)
        .take(10);

// Inspects only the first 10 items, so fewer than 10 matches may be emitted.
Flux<SensorReading> matchesInFirstTen = source
        .take(10)
        .filter(this::isImportant);
~~~

If the requirement is "send 10 important events", filter first and then limit. If the requirement is "inspect only the first/latest 10 events of the session", limit first and then filter.

### 4.2. Limiting by Duration

take(Duration) completes the stream after a given duration:

~~~java
Flux<SensorReading> readingsForThirtySeconds =
        source.take(Duration.ofSeconds(30));
~~~

This operator is useful for a time-bounded observation session. When time expires, the upstream subscription is canceled. Distinguish this from timeout:

- take(Duration) terminates normally when the duration elapses.
- timeout(Duration) emits an error if no next item arrives within the specified duration.

~~~java
Flux<SensorReading> monitored = source
        .timeout(Duration.ofSeconds(5));
~~~

Timeout is typically used to detect unexpectedly silent sources. Decide whether to retry, fall back, or report an error to the client. Retrying a request-stream can create a new subscription and replay some data, so consider checkpoints or sequence numbers to avoid duplicates or lost data.

### 4.3. Limiting Quantity Based on Client Request

The server should validate limit parameters sent by the client. Do not allow clients to request arbitrary counts:

~~~java
private static final int MAX_SAMPLES = 1_000;

private int normalizeMaxSamples(int requested) {
    return Math.max(1, Math.min(requested, MAX_SAMPLES));
}
~~~

When the handler receives a query, use the normalized value:

~~~java
int maxSamples = normalizeMaxSamples(query.maxSamples());

return sensorService.streamReadings(query.deviceId())
        .filter(this::isValid)
        .take(maxSamples);
~~~

Server-side limits enforce resource and business policies. The client can still cancel earlier, but cannot force the server to emit more than the server permits.

## 5. Reducing Data Frequency

Some streams emit new state continuously, while the client only needs the latest update periodically. When business rules allow dropping intermediate values, emission frequency can be reduced.

### 5.1. sample

sample(Duration) emits the most recent value in each time interval:

~~~java
Flux<SensorReading> sampled = source
        .sample(Duration.ofMillis(250));
~~~

For example, a chart screen may only need updates roughly four times per second. Measurements occurring between sampling points may not be emitted.

### 5.2. debounce

debounce emits an item only after no new items arrive for a quiet period:

~~~java
Flux<String> searchTerms = inputEvents
        .debounce(Duration.ofMillis(300));
~~~

This operator fits search-input streams where the application only wants to call the backend after the user pauses typing. For telemetry or audit events, debounce can drop important events; do not use it if every event must be stored or processed.

### 5.3. Sampling Is Not a Guaranteed Rate Limit

sample and debounce alter the emitted dataset. They do not guarantee an exact bytes-per-second limit, nor do they replace RSocket flow control. If you need quota-based rate limiting, apply a business-appropriate rate limiter and monitor actual traffic.

## 6. Batching Data Before Sending

If individual items are very small and emission frequency is very high, multiple items can be grouped into batches:

~~~java
Flux<List<SensorReadingView>> batches = source
        .map(this::toPublicView)
        .buffer(50);
~~~

Each batch holds up to 50 items. Spring RSocket can serialize each list as a payload in the request-stream if the application's codec supports that data type.

Batching reduces message count and framing overhead, but increases latency because it waits until enough items arrive or the source ends. For unbounded streams, size-based buffering only emits when the count is reached; if the rate is low, time-bounded buffering may be needed:

~~~java
Flux<List<SensorReadingView>> timedBatches = source
        .map(this::toPublicView)
        .bufferTimeout(50, Duration.ofMillis(200));
~~~

bufferTimeout emits a batch when either the item count or the timeout is reached. Batch size should be bounded to avoid overly large payloads and memory pressure.

## 7. Backpressure and limitRate

RSocket request-stream has flow control. The client sends data demand by item count, and the server should not emit beyond granted demand. Reactive Streams expresses that demand via request(n). When the client consumes slowly, demand decreases; the upstream publisher must respect that signal.

### 7.1. limitRate Regulates Upstream Demand

limitRate splits downstream requests into smaller batches before forwarding them upstream:

~~~java
Flux<SensorReading> controlled = source
        .limitRate(64);
~~~

This helps prevent an upstream source from receiving a very large request all at once and controls prefetch volume. However:

- limitRate does not bound the total number of items in the stream.
- limitRate is not a per-second rate limiter.
- limitRate does not equate to RSocket frame size or maximum byte count.
- It adjusts demand between pipeline operators; RSocket flow control still operates at the protocol layer.

To bound total items, use take. To bound duration, use take(Duration). To reduce frequency, consider sample or debounce. To limit concurrent requests during enrichment, configure concurrency on flatMap.

### 7.2. Fast Push Sources and Backpressure Policies

Some hot sources or external callbacks emit data without waiting for demand. In that case, define an explicit policy:

~~~java
// Retain data in a bounded buffer; overflow causes the stream to error.
Flux<SensorReading> buffered = hotSource
        .onBackpressureBuffer(256);

// Drop arriving items while downstream has no demand.
Flux<SensorReading> dropping = hotSource
        .onBackpressureDrop();

// Keep only the latest value for slow consumers.
Flux<SensorReading> latest = hotSource
        .onBackpressureLatest();
~~~

Choose according to data semantics:

| Policy | When Consumer Is Slow | Suitable For |
|---|---|---|
| Bounded buffer | Holds items in a queue; overflow can emit an error | Events that must all be processed within load limits |
| Drop | Discards newly arriving items when there is no demand | Telemetry samples that can be lost |
| Latest | Replaces pending value with the newest value | Current state, instantaneous readings |
| Error on overload | Terminates the stream when no more items can be accepted | Systems needing explicit overload signaling |

Do not use unbounded buffers for long-running streams. If the source rate persistently exceeds the consumption rate, the queue will grow continuously and eventually cause memory pressure. For bounded buffers, define how overflows are logged, errored, or recovered.

### 7.3. End-to-End Backpressure

When the server returns a Flux from a handler, the RSocket peer's demand is translated into publisher demand along the operator chain. A filter may have to request extra upstream items to find enough matching items; thus, the number of source items read can exceed the number of payloads sent.

If the pipeline includes flatMap, buffer, sample, or a hot source, these operators can change how demand propagates or hold items in memory. Monitor the number of items read, filtered, and emitted, as well as latency and buffer size. Protocol flow control alone does not eliminate every queue inside the application.

## 8. Integrating a Pipeline with Spring RSocket

The following example illustrates a request-stream handler. The server authenticates the user via Principal, validates parameters, filters data, maps to DTOs, and limits item count before transmission:

~~~java
public record SensorQuery(
        String deviceId,
        double minimumTemperature,
        int maxSamples) {
}

public record SensorReadingView(
        String deviceId,
        double temperatureCelsius,
        Instant recordedAt) {
}

@Controller
public class SensorController {

    private static final int MAX_SAMPLES = 1_000;

    private final SensorService sensorService;

    public SensorController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @MessageMapping("sensors.readings")
    public Flux<SensorReadingView> readings(
            @Payload SensorQuery query,
            Principal principal) {

        int maxSamples = Math.max(
                1, Math.min(query.maxSamples(), MAX_SAMPLES));

        return sensorService.streamForUser(
                        principal.getName(),
                        query.deviceId())
                .filter(reading ->
                        reading.temperatureCelsius()
                                >= query.minimumTemperature())
                .map(reading -> new SensorReadingView(
                        reading.deviceId(),
                        reading.temperatureCelsius(),
                        reading.recordedAt()))
                .take(maxSamples)
                .limitRate(64);
    }
}
~~~

In this example:

1. The service scopes data to the authenticated user and permitted device.
2. filter removes measurements below the temperature threshold.
3. map retains only the fields permitted for the client.
4. take limits the number of emitted items.
5. limitRate regulates demand passed to the upstream publisher.

These steps execute before the framework encodes each item into an RSocket payload. Consequently, irrelevant data does not need to be serialized or sent over the network.

### 8.1. Client Receiving and Canceling the Stream

The client can send the query and receive the Flux:

~~~java
Flux<SensorReadingView> readings = requester
        .route("sensors.readings")
        .data(new SensorQuery("sensor-17", 30.0, 500))
        .retrieveFlux(SensorReadingView.class);
~~~

The client can also apply a local limit:

~~~java
Disposable subscription = readings
        .take(100)
        .subscribe(this::updateDashboard);
~~~

When the client receives 100 items, take cancels the subscription. Cancellation propagates over RSocket so the server stops the corresponding stream if the publisher and data source support cancellation. Client-side limits protect the consumer, while server-side limits remain necessary to enforce resource policies.

When a component or screen ends before the stream completes, dispose the Disposable:

~~~java
subscription.dispose();
~~~

For sources shared across multiple subscribers, ensure canceling one client only stops that client's subscription. The upstream source should only be canceled when the sharing policy determines no subscribers still need data.

## 9. Common Mistakes

### Filtering on the Client While Expecting Bandwidth Savings

If the server already sends every item and the client calls filter afterwards, the data still travels over the network. Move safe filter criteria into the request and apply them on the server before serialization.

### Using take Before filter Contrary to Requirements

take(10).filter(...) inspects only the first 10 items and may return fewer than 10 matches. If you need 10 matching results, filter before take.

### Using takeWhile for Non-Contiguous Conditions

takeWhile terminates when it encounters the first non-matching item. If subsequent items could still be valid, use filter.

### Asynchronous Transformation with Unbounded flatMap

flatMap can run many inner publishers concurrently. Set appropriate concurrency and prefetch, or use concatMap if sequential processing and order are required.

### Treating limitRate as a Total Item Limit

limitRate regulates upstream demand. It does not replace take, timeout, or a time-based rate limiter.

### Collecting an Entire Unbounded Stream into Memory

collectList or unbounded buffer can retain data until the source completes. For long-lived streams, use size- or time-bounded batches.

### Using drop or latest for Data That Must Be Persisted

These policies intentionally discard items. Use them only when business rules tolerate losing intermediate values; for transactions or audit events, durable storage and processing acknowledgments are required.

## 10. Testing Pipelines with StepVerifier

You can test filter, map, and take without opening an RSocket connection:

~~~java
Flux<String> pipeline = Flux.just(18, 31, 27, 35, 22)
        .filter(value -> value >= 30)
        .map(value -> "temperature=" + value)
        .take(2);

StepVerifier.create(pipeline)
        .expectNext("temperature=31")
        .expectNext("temperature=35")
        .verifyComplete();
~~~

In addition to results, test cancellation behavior when take reaches its limit:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> source = Flux.interval(Duration.ofMillis(10))
        .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source.take(2))
        .expectNext(0L, 1L)
        .verifyComplete();

assertThat(cancelled).isTrue();
~~~

With RSocket integration tests, additionally test early client cancellation, mid-stream server errors, silent sources, slow consumers, and buffer overflows. Inspect the actual number of items read and sent by the server to verify filtering occurs before the transport boundary.

## 11. Operator Selection Guide

| Requirement | Operator or Mechanism | Notes |
|---|---|---|
| Send only items matching a condition | filter | Predicate checked per item |
| Condition requires an async publisher | filterWhen | Handle predicate errors and latency |
| Map entity to DTO | map | Keep transformation synchronous, one-to-one |
| Call async enrichment service | flatMap, concatMap, flatMapSequential | Choose concurrency and ordering |
| Emit at most N items | take(N) | Completes and cancels upstream |
| Emit for at most a duration | take(Duration) | Completes normally when time expires |
| Terminate if stream is silent too long | timeout(Duration) | Emits timeout error |
| Terminate at first item crossing threshold | takeUntil | Includes the matching item |
| Emit only leading prefix matching condition | takeWhile | Excludes the first non-matching item |
| Sample state periodically | sample(Duration) | May discard intermediate values |
| Wait for quiet period before emitting | debounce(Duration) | Suitable for search or user input |
| Group items into batches | buffer(N), bufferTimeout | Bound batch size and latency |
| Regulate upstream demand | limitRate(N) | Does not limit total item count |
| Push source faster than consumer | onBackpressureBuffer/Drop/Latest | Choose based on data-loss tolerance |

## 12. Summary

Filtering, transforming, and limiting data on the server ensures RSocket only serializes and transmits the payloads the client actually needs. filter selects items, map builds the appropriate representation, flatMap and concatMap handle async steps, and take bounds stream count or duration. sample, debounce, and buffer alter emission frequency or packaging when business logic allows.

limitRate regulates upstream demand, while RSocket flow control manages transmission demand at the protocol layer. For hot or push sources, choose bounded buffering, drop, or latest and monitor overflows. A solid pipeline balances data correctness, ordering, latency, bandwidth, memory, and subscription cancellation.
