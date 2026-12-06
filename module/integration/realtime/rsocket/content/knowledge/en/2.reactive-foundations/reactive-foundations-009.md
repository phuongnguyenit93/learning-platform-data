# Essential Reactor Operators When Building RSocket Applications

## Context: Reactor as the Foundation for Asynchronous Data Processing

RSocket enables clients and servers to exchange request-response, fire-and-forget, request-stream, and request-channel interactions. In Java applications using Spring, the data for these interactions is typically represented with Reactor: **Mono** represents a result that may arrive asynchronously (0 or 1 element), while **Flux** represents a sequence that may emit 0 to many elements over time.

Reactor is an implementation of Reactive Streams. A Reactor pipeline describes how data is created, transformed, combined, error-handled, and consumed. A pipeline normally begins emitting data only when there is a subscriber. Therefore, when building RSocket applications, you need to understand both operator selection and when subscriptions, cancellations, and data requests occur.

This lesson focuses on the operators commonly encountered when implementing RSocket clients/servers with Spring WebFlux and Spring Messaging. The goal is to choose the right operator for each data stream, preserve order when needed, control load, and handle errors within the proper lifecycle.

## 1. Mono, Flux, and the Lifecycle of a Pipeline

### Mono and Flux

| Type | Maximum Elements | Example |
|---|---:|---|
| Mono<T> | 1 | Look up device status, fetch configuration, send one command |
| Flux<T> | No fixed limit | Telemetry stream, event list, continuous command stream |

A Mono can complete without emitting any element, such as when data is not found and the service returns Mono.empty(). A Flux can also be empty. Both can terminate normally or terminate with an error.

~~~java
Mono<DeviceStatus> status =
    statusRepository.findById("sensor-01");

Flux<Reading> readings =
    readingRepository.findRecentBySensorId("sensor-01");
~~~

The return type indicates the shape of data the caller may receive, but does not by itself guarantee the underlying operation is non-blocking. If a repository uses blocking JDBC, wrapping that call in a Mono does not make JDBC non-blocking.

### A Pipeline Runs Only Upon Subscription

Operators typically form a declarative pipeline. When a subscriber subscribes, the subscription signal travels upstream; elements are then emitted downstream.

~~~mermaid
flowchart LR
    A["Data source"] --> B["map / filter"]
    B --> C["flatMap / concatMap"]
    C --> D["onErrorResume"]
    D --> E["subscribe or RSocket runtime"]
~~~

Example:

~~~java
Flux<String> names = Flux.just("an", "binh", "chi")
    .map(String::toUpperCase)
    .filter(name -> name.startsWith("A"));
~~~

The snippet above only defines the pipeline. Declaring the `names` variable does not cause data to be consumed yet. When a Spring RSocket runtime component receives a Mono or Flux as the result of a route, the framework manages the subscription according to the interaction. In regular application code, subscribe only at the boundary that truly owns the consumption lifecycle, such as the UI layer or an explicitly designed standalone task.

### Three Core Signals

Reactive Streams defines three signal types from publisher to subscriber:

- **onNext(value):** emits an element.
- **onComplete():** terminates normally.
- **onError(error):** terminates due to an error.

After onComplete or onError, the stream has ended and emits no further elements. A subscription can also be canceled from the subscriber side. Cancellation is a lifecycle-control signal, not a data element.

## 2. Creating Data Sources

Creation operators build a Mono or Flux from existing values, collections, deferred tasks, or another publisher.

| Operator | Purpose | Example |
|---|---|---|
| just | Emit an already available value | Mono.just(status) |
| empty | Complete with no elements | Mono.empty() |
| error | Terminate with an error | Mono.error(exception) |
| fromIterable | Emit elements from a collection | Flux.fromIterable(items) |
| defer | Create a new publisher per subscriber | Mono.defer(this::loadStatus) |
| fromCallable | Wrap a Callable as a Mono | Mono.fromCallable(this::readValue) |

### just and defer Differ in When Values Are Evaluated

Mono.just(value) captures the value immediately when the expression executes. If the value must be computed fresh for each subscriber, use defer to postpone publisher creation until subscription time.

~~~java
Mono<Instant> fixedTime = Mono.just(Instant.now());

Mono<Instant> timePerSubscription =
    Mono.defer(() -> Mono.just(Instant.now()));
~~~

fixedTime emits the same Instant to every subscriber. timePerSubscription creates a new Instant for each subscription. This distinction matters for RSocket routes that may be called by many clients at different times.

### fromCallable Does Not Automatically Make a Blocking Call Non-Blocking

~~~java
Mono<DeviceStatus> status =
    Mono.fromCallable(() -> legacyJdbcRepository.loadStatus("sensor-01"))
        .subscribeOn(Schedulers.boundedElastic());
~~~

The example above offloads blocking work to boundedElastic to avoid running it on an event loop. This is a compatibility workaround for existing blocking APIs. For applications needing high throughput, prefer drivers and clients with proper non-blocking APIs.

Never place a blocking operation inside Mono.just(legacyCall()), because legacyCall() runs immediately while evaluating the expression, before any subscriber subscribes.

## 3. Transforming Data: map, flatMap, and concatMap

This is the most frequently used operator group when an RSocket route needs to call services or transform payloads.

### map: Transform One Element into Another Value

Use map when the transformation is synchronous and directly returns a value.

~~~java
Mono<DeviceSummary> summary =
    statusService.findStatus("sensor-01")
        .map(status -> new DeviceSummary(
            status.sensorId(),
            status.online(),
            status.temperature()
        ));
~~~

With Flux, map applies the transformation to each element and preserves the element count unless an error occurs.

### flatMap: Transform into Another Publisher and Merge Results

Use flatMap when each element needs to invoke an operation returning another Mono or Flux, such as querying extra data or calling a remote service.

~~~java
Mono<DeviceView> view =
    statusService.findStatus("sensor-01")
        .flatMap(status ->
            profileService.findProfile(status.sensorId())
                .map(profile -> new DeviceView(status, profile))
        );
~~~

With Flux, flatMap can subscribe to multiple inner publishers concurrently and merge results as they emit. Therefore, output element order does not necessarily match input order.

~~~java
Flux<DeviceStatus> statuses =
    Flux.just("sensor-01", "sensor-02", "sensor-03")
        .flatMap(statusService::findStatus);
~~~

If the calls finish in different orders, results may arrive in completion order. You can limit the number of concurrent inner publishers:

~~~java
Flux<DeviceStatus> statuses =
    sensorIds.flatMap(statusService::findStatus, 8);
~~~

The `8` parameter limits how many inner publishers are processed concurrently. An appropriate value depends on latency, connection limits, and the target service's capacity.

### concatMap: Preserve Order and Process Sequentially

When command order is significant, use concatMap to process the next inner publisher only after the current one completes.

~~~java
Flux<DeviceEvent> events =
    commands.concatMap(deviceService::handle);
~~~

For example, a device receives START, SET_SPEED, and STOP commands. If ordering is part of business semantics, processing commands concurrently could leave device state inconsistent with expectations. concatMap preserves processing order according to input element order.

On the flip side, concatMap can reduce throughput if each operation is slow. Use it only when ordering is genuinely required.

### flatMapSequential: Run Concurrently While Preserving Emission Order

flatMapSequential lets inner publishers run concurrently, yet emits results in the order of the input publishers. Results finishing early may wait in a buffer to maintain order.

| Operator | Inner Publisher Execution | Output Order |
|---|---|---|
| flatMap | Can be concurrent | By result emission time |
| concatMap | Sequential | By input order |
| flatMapSequential | Can be concurrent | By input publisher order |

Choose the operator based on business requirements. Do not use flatMap merely because it is common if command order must be preserved.

## 4. Filtering and Limiting Elements

Filtering operators help remove unneeded data before sending it over RSocket or before business processing.

~~~java
Flux<DeviceStatus> usefulStatuses =
    statusService.allStatuses()
        .filter(DeviceStatus::online)
        .distinct(DeviceStatus::sensorId)
        .take(100);
~~~

Commonly used operators:

- **filter(predicate):** keeps only elements matching the condition.
- **distinct():** removes duplicate elements using equals; `distinct(keySelector)` can compare by key.
- **take(n):** takes at most n elements and then completes.
- **skip(n):** skips the first n elements.
- **takeUntil(predicate):** takes elements until the stop condition is satisfied.
- **next():** takes the first element and returns a Mono.

With unbounded streams, take or takeUntil can impose a finite termination condition. However, if a client needs long-running monitoring, do not arbitrarily cap element counts without a business requirement.

## 5. Combining Multiple Data Sources

A route may need data from multiple services or combine event streams.

### zip: Wait for One Element from Each Source

zip combines elements positionally: the first element from each source forms a tuple, the second elements form the next tuple, and so on.

~~~java
Mono<DeviceDashboard> dashboard =
    Mono.zip(
        statusService.findStatus(sensorId),
        profileService.findProfile(sensorId),
        alertService.findActiveAlert(sensorId)
    ).map(tuple -> new DeviceDashboard(
        tuple.getT1(),
        tuple.getT2(),
        tuple.getT3()
    ));
~~~

With Mono, zip is useful when all individual results are needed before building a response. If one source completes empty, zip can complete without producing a tuple. If business rules allow missing data, specify defaults via defaultIfEmpty or switchIfEmpty before zipping.

### merge: Combine Streams as Data Arrives

~~~java
Flux<DeviceEvent> allEvents =
    Flux.merge(
        alarmService.events(sensorId),
        statusService.events(sensorId),
        maintenanceService.events(sensorId)
    );
~~~

merge emits data in the order the sources emit. There is no guarantee of overall ordering across sources.

### concat: Concatenate Streams Sequentially

~~~java
Flux<LogEntry> history =
    Flux.concat(
        logService.loadArchivedLogs(sensorId),
        logService.liveLogs(sensorId)
    );
~~~

concat waits for the preceding source to complete before subscribing to the next source. With a live source that never completes, subsequent sources will never be subscribed to. Check each source's lifecycle before concatenating.

### combineLatest: Emit Whenever Any Source Updates

combineLatest retains the latest value from each source and produces a new result whenever any source emits a value, once all sources have emitted at least one value. This operator fits updating dashboards from multiple independent states.

When choosing a combining operator, clarify whether you need positional pairing, time-based merging, sequential concatenation, or always the latest values. Each option has distinct semantics.

## 6. Handling Empty Cases and Errors

In a stream, finding no data and encountering an error are two different situations. Mono.empty() indicates no element; onError indicates a failed operation.

### switchIfEmpty and defaultIfEmpty

Use defaultIfEmpty when replacing with a default value:

~~~java
Mono<DeviceStatus> status =
    statusService.findStatus(sensorId)
        .defaultIfEmpty(DeviceStatus.offline(sensorId));
~~~

Use switchIfEmpty when running a fallback publisher:

~~~java
Mono<DeviceProfile> profile =
    profileService.findProfile(sensorId)
        .switchIfEmpty(profileService.createDefaultProfile(sensorId));
~~~

If the fallback publisher should be created lazily, wrap it in Mono.defer to avoid executing work eagerly.

### onErrorReturn, onErrorResume, and onErrorMap

~~~java
Mono<DeviceStatus> status =
    statusService.findStatus(sensorId)
        .onErrorReturn(DeviceStatus.unknown(sensorId));
~~~

onErrorReturn replaces an error with a fallback value. This is appropriate only if the fallback value has business meaning and does not hide errors that should be observed.

~~~java
Mono<DeviceStatus> status =
    statusService.findStatus(sensorId)
        .onErrorResume(TimeoutException.class,
            error -> cacheService.findLastKnownStatus(sensorId));
~~~

onErrorResume switches to another publisher. You can branch by error type to fall back only for transient or well-defined errors.

~~~java
Mono<DeviceStatus> status =
    statusService.findStatus(sensorId)
        .onErrorMap(error ->
            new DeviceLookupException(sensorId, error));
~~~

onErrorMap translates the current error into another domain error, preserving the original cause for diagnostics.

### doOnError Does Not Handle or Replace Errors

~~~java
Mono<DeviceStatus> status =
    statusService.findStatus(sensorId)
        .doOnError(error ->
            metrics.incrementLookupFailure(sensorId));
~~~

doOnError fits logging, metrics, or observation. The error still propagates downstream. If fallback recovery is needed, use onErrorResume or an appropriate error-handling operator.

### retry and retryWhen

Retry resubscribes upstream on error. This can help with transient network errors, but can also repeat side effects.

~~~java
Mono<DeviceStatus> status =
    statusService.findStatus(sensorId)
        .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .filter(this::isTransientFailure));
~~~

The example retries up to 3 times with increasing backoff, only when the error is considered transient. Set an overall timeout and retry limit to avoid holding requests for too long.

Never blindly retry write operations or control commands. If the server already executed the command and the response was lost, a retry could execute the command a second time. For operations with side effects, design idempotency keys or deduplication mechanisms.

## 7. Timeouts, Fallbacks, and Subscription Lifecycle

A realtime interaction can be long-lived, yet a request-response interaction usually needs a wait-time limit.

~~~java
Mono<DeviceStatus> status =
    statusService.findStatus(sensorId)
        .timeout(Duration.ofSeconds(2))
        .onErrorResume(TimeoutException.class,
            error -> cacheService.findLastKnownStatus(sensorId));
~~~

timeout emits an error if the source emits no data within the specified duration. For Mono, this duration normally applies to waiting for the result. For Flux, timeout can apply between elements; understand the chosen overload and set timeouts according to the stream's requirements.

Common lifecycle observation operators:

- **doOnSubscribe:** observes when a subscriber subscribes.
- **doOnNext:** observes each element.
- **doOnComplete:** observes normal completion.
- **doOnError:** observes errors.
- **doFinally:** runs when terminating via complete, error, or cancel.

~~~java
Flux<Reading> readings =
    sensorService.readings(sensorId)
        .doOnSubscribe(subscription -> metrics.streamStarted(sensorId))
        .doOnNext(reading -> metrics.readingReceived(sensorId))
        .doOnError(error -> logger.warn("Reading stream failed", error))
        .doFinally(signal -> metrics.streamEnded(sensorId, signal));
~~~

doFinally is useful for recording cases where the client cancels the stream as well. Do not use doOnNext to mutate data or perform long blocking tasks; use transformation operators or design dedicated tasks appropriately.

## 8. Flow Control: Backpressure, Buffer, Window, and Sample

RSocket supports protocol-level flow control for streaming interaction models. In Reactor, subscribers express demand via request(n), while operators can adjust how upstream is requested and how data is held when downstream is slow.

These two layers are related but should not be treated as a single concept. RSocket flow control regulates payload transmission over the protocol; Reactor operators handle demand and queues inside the application pipeline. An unbounded buffer operator can grow memory even when the connection has flow control.

### limitRate

limitRate splits downstream requests into smaller batches when requesting from upstream. This operator helps regulate request sizing inside a pipeline.

~~~java
Flux<Reading> readings =
    sensorService.readings(sensorId)
        .limitRate(64);
~~~

limitRate is not a per-second element rate limiter and does not replace resource limits at the producer.

### onBackpressureBuffer, onBackpressureDrop, and onBackpressureLatest

These operators are useful when upstream cannot or does not follow downstream's demand pace, such as when connecting to a hot source or callback API. They often request unbounded emission from upstream and then manage buffers or dropped elements at the operator boundary. Therefore, place them specifically at sources that cannot honor backpressure and choose overflow policies intentionally; do not add them to every pipeline.

~~~java
Flux<Reading> buffered =
    hotSensorSource()
        .onBackpressureBuffer(
            500,
            dropped -> metrics.bufferOverflow()
        );
~~~

The buffer has a 500-element limit. When full, the application must handle overflow according to the chosen policy; exact overloads and behavior should be checked against your Reactor version.

~~~java
Flux<Reading> latest =
    hotSensorSource().onBackpressureLatest();
~~~

onBackpressureLatest keeps the latest value when downstream is slow. This can be a reasonable choice for dashboards needing only current status.

~~~java
Flux<Reading> lossy =
    hotSensorSource().onBackpressureDrop(
        reading -> metrics.readingDropped()
    );
~~~

onBackpressureDrop discards elements that cannot be forwarded immediately. Use only when business rules tolerate data loss, and track the count of dropped elements.

### buffer, window, and sample

- **buffer(n):** groups n elements into a collection and emits that collection.
- **window(n):** splits the stream into inner Fluxes, each containing a group of elements.
- **sample(duration):** periodically emits the most recent element within each time window.
- **debounce(duration):** emits an element only after no new elements arrive for a specified duration.

Example batching telemetry:

~~~java
Flux<List<Reading>> batches =
    sensorService.readings(sensorId)
        .bufferTimeout(100, Duration.ofSeconds(1));
~~~

Each batch is emitted upon reaching 100 elements or after one second, whichever comes first. This can reduce write or transmission overhead in batches, while increasing per-element latency.

Example of a dashboard needing only the latest update every 250 ms:

~~~java
Flux<Reading> displayUpdates =
    sensorService.readings(sensorId)
        .sample(Duration.ofMillis(250));
~~~

Do not use sample or drop for data requiring complete auditing, such as transactions, payment commands, or security logs. Flow-control policies must match the business value of each event.

## 9. Schedulers and Blocking Operations

Reactor normally runs on runtime-managed threads. In Spring WebFlux and RSocket applications, do not assume every request has a dedicated thread. Event loops must remain free to handle many connections.

### subscribeOn and publishOn

subscribeOn affects the scheduler used to perform subscription and upstream work. publishOn shifts subsequent downstream signals to the specified scheduler.

~~~java
Mono<DeviceStatus> status =
    Mono.fromCallable(() -> legacyRepository.loadStatus(sensorId))
        .subscribeOn(Schedulers.boundedElastic())
        .map(this::toDeviceStatus)
        .publishOn(Schedulers.parallel())
        .map(this::calculateDisplayScore);
~~~

In this example:

- The blocking repository call runs on boundedElastic.
- Steps after publishOn are handled on the parallel scheduler.
- Switching schedulers adds handoff overhead and should not be added arbitrarily.

Do not use Schedulers.parallel() to run blocking JDBC or long I/O waits. For blocking APIs, boundedElastic is generally more suitable; the better long-term solution is using non-blocking clients.

### Avoid Blocking Inside Pipelines

~~~java
// Avoid in controllers or reactive pipelines:
DeviceStatus status = statusService.findStatus(sensorId).block();
~~~

block() turns asynchronous processing into synchronous waiting. If executed on an event loop, it can stall multiple requests or fail with an error depending on context. Return Mono or Flux from controllers/services and compose operations using reactive operators.

Likewise, avoid calling subscribe() arbitrarily inside a service to "run in the background". Doing so detaches a subscription from the request lifecycle, making errors, cancellation, timeouts, and resources hard for the caller to control. Return the publisher to the layer that owns the consumption lifecycle.

## 10. Hot Publishers, Cold Publishers, and Stream Sharing

A cold publisher typically creates dedicated data per subscriber. For example, a Mono calling a service may re-execute the call for each subscription. A hot publisher emits data independently of a specific subscriber; a subscriber joining late may miss earlier elements.

~~~java
Flux<Reading> cold =
    Flux.defer(() -> sensorService.readings(sensorId));
~~~

Each subscriber creates a new read stream. This fits when each RSocket client needs an independent subscription or its own filter.

~~~java
Flux<Reading> shared =
    sensorService.readings(sensorId).share();
~~~

share() lets multiple subscribers share a single source while subscribers remain active. Reconnection behavior and sharing lifecycle depend on subscriber state; do not treat share as a persistent store or durable replay mechanism.

Related operators:

- **share():** shares a subscription among active participating subscribers.
- **publish().refCount(n):** connects to the source only once the configured number of subscribers is reached.
- **cache():** stores and replays received signals for later subscribers; watch expiration and memory usage.
- **replay():** shares a source with configurable replay of a number of stored elements.

With an RSocket server emitting telemetry to multiple clients, decide whether each client gets its own stream or multiple clients listen to one shared source. If sharing a source, define access permissions, tenant/device filtering, lifecycle when the last subscriber leaves, and replay policy. Do not use unbounded cache on an infinite stream.

## 11. Reactor Context and RSocket Metadata

Reactor Context is a data carrier attached to the subscriber, commonly used to propagate information across a pipeline such as correlation IDs, tenant info, or tracing context. It differs from RSocket metadata: metadata is data transmitted over the protocol between peers, whereas Reactor Context is context within reactive execution on one side.

~~~java
String requestId = UUID.randomUUID().toString();

Mono<DeviceStatus> status =
    Mono.deferContextual(context -> {
        String contextRequestId = context.get("requestId");
        return statusService.findStatus(sensorId)
            .doOnNext(value -> logger.debug(
                "requestId={} sensor={}",
                contextRequestId,
                value.sensorId()
            ));
    })
    .contextWrite(context -> context.put("requestId", requestId));
~~~

The example generates a requestId to illustrate writing and reading Reactor Context. In real applications, this value is often extracted from RSocket metadata after validation and authentication, then placed into Reactor Context for end-to-end pipeline tracing.

Never log secrets or sensitive data. Client-sent metadata must be treated as untrusted input; the server must authenticate and authorize independently of any tenant or user ID appearing in metadata.

## 12. Applying Operators to the Four RSocket Interaction Models

Spring RSocket can map routes using @MessageMapping. Reactive parameter and return types express the interaction shape.

~~~java
@Controller
class SensorController {

    private final SensorService sensorService;
    private final DeviceService deviceService;

    SensorController(
            SensorService sensorService,
            DeviceService deviceService) {
        this.sensorService = sensorService;
        this.deviceService = deviceService;
    }

    // Request-response: one query, one status.
    @MessageMapping("sensor.status")
    Mono<DeviceStatus> status(SensorQuery query) {
        return sensorService.findStatus(query.sensorId())
            .switchIfEmpty(Mono.error(
                new SensorNotFoundException(query.sensorId())
            ))
            .timeout(Duration.ofSeconds(2));
    }

    // Request-stream: one query, many readings.
    @MessageMapping("sensor.readings")
    Flux<Reading> readings(SensorQuery query) {
        return sensorService.readings(query.sensorId())
            .filter(Reading::isValid)
            // Use only if the dashboard can skip intermediate values.
            .onBackpressureLatest();
    }

    // Request-channel: receive many commands and emit many events.
    @MessageMapping("sensor.control")
    Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
        return commands
            .filter(DeviceCommand::isValid)
            .concatMap(command -> deviceService.handle(command)
                .onErrorResume(
                    DeviceCommandException.class,
                    error -> Mono.just(DeviceEvent.rejected(error.getMessage()))
                ));
    }

    // Fire-and-forget: send an event without needing a business response.
    @MessageMapping("sensor.telemetry")
    Mono<Void> telemetry(Reading reading) {
        return sensorService.record(reading);
    }
}
~~~

Points to note:

- Request-response normally returns Mono<T>; errors and not-found cases need explicit semantics.
- Request-stream normally returns Flux<T>; account for cancellation, backpressure, and mid-stream errors.
- Request-channel accepts a Flux<T> and can return a Flux<R>; concatMap fits when command order must be preserved.
- Fire-and-forget returns no business result to the caller. Mono<Void> represents completion of server-side pipeline processing, but the client does not receive a business response confirming the outcome.

The code snippet is an illustrative example. DTOs, services, exceptions, and RSocket configuration must be defined in the application. With fire-and-forget, decide how server-side errors are observed because the client has no business response to receive processing failures.

## 13. Testing Pipelines with StepVerifier

StepVerifier belongs to Reactor Test and helps verify signals emitted by a publisher without manually subscribing and recording them.

~~~java
@Test
void filtersInvalidReadings() {
    Flux<Reading> source = Flux.just(
        new Reading("sensor-01", 28.4, true),
        new Reading("sensor-01", -1.0, false),
        new Reading("sensor-01", 29.1, true)
    );

    StepVerifier.create(source.filter(Reading::isValid))
        .expectNextMatches(reading -> reading.temperature() == 28.4)
        .expectNextMatches(reading -> reading.temperature() == 29.1)
        .verifyComplete();
}
~~~

You can test errors and fallbacks:

~~~java
@Test
void usesFallbackWhenLookupIsEmpty() {
    Mono<String> result = Mono.<String>empty()
        .switchIfEmpty(Mono.just("offline"));

    StepVerifier.create(result)
        .expectNext("offline")
        .verifyComplete();
}
~~~

For publishers with delays or timeouts, StepVerifier.withVirtualTime helps test time-based behavior without real waiting. For end-to-end RSocket, beyond operator unit tests, include integration tests covering connections, routes, metadata, cancellation, and error handling when a peer disconnects.

## 14. Common Pitfalls When Using Reactor in RSocket Applications

| Error-Prone Practice | Consequence | Fix |
|---|---|---|
| Using map when the function returns Mono/Flux | Produces Mono<Mono<T>> or Flux<Mono<T>> | Use flatMap or concatMap |
| Using flatMap for commands requiring strict order | Results may arrive out of input order | Use concatMap or flatMapSequential where appropriate |
| Calling block() on an event loop | Blocks processing for other connections | Keep the pipeline reactive or offload blocking APIs to boundedElastic |
| Calling subscribe() inside a service to run in background | Caller loses control over errors and cancellation | Return the publisher to the layer owning the subscription |
| Retrying writes without idempotency | May apply side effects multiple times | Design idempotency and cap retries |
| Using unbounded buffers | Memory can grow continuously when consumer is slow | Use bounds and an explicit overflow policy |
| Using onErrorReturn for all errors | Hides failures and fabricates fallback data | Fall back only for identified errors and record the rest |
| Caching an infinite Flux | Retains data and resources without bound | Use appropriate sharing or a bounded/expiring cache |
| Ignoring cancellation | Work keeps running after client leaves stream | Propagate cancellation and release resources |
| Running blocking I/O on parallel/event loop | Stalls the scheduler | Use boundedElastic temporarily or a non-blocking client |

## Conclusion

When building RSocket applications with Reactor, start with the interaction shape: Mono for a single result, Flux for a sequence of elements. Use map for value transformation, flatMap to chain asynchronous operations, concatMap to preserve order, and combination operators to coordinate multiple sources.

Then design the pipeline lifecycle: handle empty results, errors, timeouts, retries, and cancellation; regulate data with backpressure and bounded buffers; avoid blocking on event loops; and control how publishers are shared across clients. When these decisions are clear, request-response, fire-and-forget, request-stream, and request-channel routes become far easier to operate and test.
