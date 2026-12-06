# Tracking Latency, Traffic, Errors, and Active Streams

## Lesson Objectives

An RSocket system can sustain many asynchronous interactions over a single connection. Looking solely at open TCP connections does not reveal how many requests the system is processing, which streams are slow, which routes are producing errors, or which consumers are putting pressure on the server.

To operate RSocket effectively, track at least four groups of signals:

- **Latency:** request processing time, time to first response, and stream duration.
- **Traffic:** request count, payload count, byte count, and send/receive rates.
- **Errors:** connection errors, SETUP errors, decode errors, handler errors, timeouts, and cancellations.
- **Active streams:** the number of RSocket interactions or publishers currently being processed at a given point in time.

After this lesson, you will be able to:

- Distinguish connections, streams, requests, and payloads.
- Choose appropriate metrics for latency, traffic, errors, and active streams.
- Instrument reactive handlers using Micrometer Timer, Counter, and Gauge.
- Track request-response, request-stream, and request-channel across their full lifecycles.
- Distinguish application-layer metrics from protocol/transport-layer metrics.
- Design dashboards, alerts, and tags with safe cardinality.
- Combine metrics, logs, and distributed tracing to diagnose root causes.

## Connections, Streams, Requests, and Payloads Are Distinct Quantities

RSocket multiplexes multiple streams over a single connection. Therefore, one connection is not equivalent to one request or one stream.

| Concept | Meaning | Metrics to Track |
|---|---|---|
| Connection | TCP or WebSocket transport channel between two peers | Open connections, connect/disconnect counts |
| Stream | An RSocket interaction identified by a stream ID within a session | Active streams, stream duration |
| Request | Message initiating an interaction or a business command | Requests by route and interaction model |
| Payload | Data and metadata transmitted inside frames | Payload count, payload size |
| Frame | RSocket protocol unit | Frame count by type, frame bytes, protocol errors |

A single client can open one connection and simultaneously issue multiple request-response, request-stream, or request-channel interactions. When a request-response completes, the connection can continue serving other streams.

Consequently, a dashboard showing only connection counts will miss situations where a route spawns thousands of streams or a stream hangs indefinitely.

## Four Signal Groups to Monitor

~~~mermaid
flowchart TB
    A[RSocket Service] --> B[Latency]
    A --> C[Traffic]
    A --> D[Errors]
    A --> E[Active streams]
    B --> F[Timer / Histogram]
    C --> G[Counter / DistributionSummary]
    D --> H[Counters by error category]
    E --> I[Gauge / LongTaskTimer]
    F --> J[Dashboard / Alerts]
    G --> J
    H --> J
    I --> J
~~~

### Latency

Latency answers how long an interaction takes. In RSocket, distinguish:

- **Request-response latency:** from when the client sends the request or the server receives it until the response completes.
- **Time to first response:** time from opening a request-stream/request-channel until the first response payload.
- **Stream duration:** from subscribing/opening the stream until complete, error, or cancel.
- **Handler processing time:** time spent in business logic, which can be shorter than end-to-end latency if queuing, network, or serialization overhead exists.

Do not merge these into a single metric. A request-stream can emit its first payload quickly and stay alive for hours. If you only measure total stream duration, dashboards will fail to reflect the latency users feel while waiting for the first item.

Observe the p50, p95, and p99 percentiles. Averages can hide a group of slow requests. With histograms, you can analyze distributions and compare routes or interaction models with bounded cardinality.

### Traffic

Traffic answers how much data the system is receiving and emitting:

- Requests started per second.
- Inbound/outbound payloads per second.
- Inbound/outbound bytes per second.
- Number of events emitted per stream.
- Frame count by type if instrumented at the protocol layer.
- Requests rejected due to quotas or resource limits.

Counters are typically suited for cumulative event counts. On dashboards, view the counter rate of increase over a time window rather than just the total since process startup.

Timer and DistributionSummary also record counts. There is no need to create a second counter for the same event solely to count occurrences already captured by a Timer.

### Errors

Do not lump all errors into one number. Categorize them by source:

- Transport: connection reset, connection timeout, abnormal WebSocket close.
- Setup/protocol: rejected SETUP, incompatible MIME type, invalid frame.
- Decode/encode: payload or metadata cannot be converted.
- Application: exception in a handler or business service.
- Timeout: request did not finish within SLA.
- Resource/flow control: quota exceeded, oversized payload, queue full, or rejected.
- Cancellation: subscriber actively cancelled or stream ended because data is no longer needed.

Cancellation is often a normal lifecycle signal and should not automatically be counted as an application error. Track it separately to detect clients closing pages, slow subscribers, or abnormal stream cancellations.

Error rate should be computed over the number of finished requests in the same time window. Looking only at cumulative error counts makes it impossible to compare a service running for one hour against one running for a month.

### Active Streams

Active streams represent the number of unfinished interactions at a given moment. This differs from:

- Number of open connections.
- Number of requests received in one minute.
- Number of running threads.
- Number of subscribers to an arbitrary Flux.

You can track active interactions at the handler or interceptor boundary. Increment a gauge when the publisher is subscribed to, and decrement it when the publisher completes, errors, or cancels.

For long-lived request-streams, a high active stream count can be normal. What matters is comparing against a baseline, resource limits, and stream durations. Distinguish expected long-lived streams from hung streams that neither emit data nor get cancelled.

## Setting Up Micrometer and Spring Boot Actuator

Spring Boot Actuator provides auto-configuration and dependency management for Micrometer. Add Actuator and the registry backend your system uses, such as Prometheus:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Configure management endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
  metrics:
    tags:
      application: inventory-rsocket
~~~

When a registry is present on the runtime classpath, Spring Boot automatically configures the corresponding MeterRegistry. The `/actuator/metrics` endpoint helps inspect meters in secured environments; `/actuator/prometheus` exports metrics in Prometheus scrape format when the Prometheus registry is configured.

Do not expose management endpoints publicly without proper network protection and authentication. If the application uses a different backend, add the corresponding registry and configure export per environment.

Spring Boot also provides JVM and system metrics such as heap, garbage collection, threads, CPU, and buffer pools. These metrics help explain why latency or stream counts are rising—for instance, rising direct memory, long GC pauses, or saturated event-loop/thread pools.

If the application uses Spring Integration and has a MeterRegistry, Spring Integration automatically provides Micrometer metrics under the `spring.integration.` namespace. These metrics complement application-instrumented RSocket metrics.

### Do Not Assume All RSocket Metrics Are Available Out of the Box

Actuator automatically supplies the registry and many foundational metrics. That does not mean every RSocket route, interaction model, active stream, or payload byte is automatically measured according to your business contract.

Inspect the actual metrics provided by your versions of Spring Boot, Spring Framework, and RSocket Java. RSocket Java has an `rsocket-micrometer` module and supports Micrometer Observation in certain versions; exact APIs and meters depend on library versions. Even with protocol-level instrumentation, measure latency and business outcomes at the handler to know which route is slow or failing.

## Choosing Meter Types for Each Goal

| Meter | Used to Measure | Examples |
|---|---|---|
| Counter | Cumulative event count | Requests started, errors, payloads emitted |
| Timer | Duration and completion count | Request-response latency, stream duration |
| DistributionSummary | Distribution of numeric values | Payload size in bytes |
| Gauge | Value at the current moment | Active streams, open connections, queue depth |
| LongTaskTimer | Running task count and current elapsed duration | Long-lived handlers/streams |

Timer automatically provides count, total time, and statistics/histograms depending on backend configuration. DistributionSummary also provides count and value distribution. Avoid double-counting the same event across multiple redundant meters.

A Gauge should read from a long-lived state object such as `AtomicInteger`. Do not create a new gauge per request or point a gauge at an object that only exists within a single method call.

## Instrumenting Request-Response with Timer and Counter

The example below measures request-response publisher duration at the handler boundary. Each subscription starts a new sample; when the publisher completes, errors, or cancels, the Timer is recorded and the active gauge is decremented.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

@Component
class RSocketInteractionMetrics {

    private final MeterRegistry registry;
    private final AtomicInteger activeInteractions = new AtomicInteger();

    RSocketInteractionMetrics(MeterRegistry registry) {
        this.registry = registry;

        Gauge.builder(
                "rsocket.interactions.active",
                activeInteractions,
                AtomicInteger::get
            )
            .description("Active RSocket interactions at the handler")
            .register(registry);
    }

    <T> Mono<T> observeMono(
            String route,
            String interaction,
            Mono<T> source) {

        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            activeInteractions.incrementAndGet();

            registry.counter(
                "rsocket.interactions.started",
                "route", route,
                "interaction", interaction
            ).increment();

            return source
                .doOnError(error -> recordError(route, interaction, error))
                .doFinally(signal -> {
                    activeInteractions.decrementAndGet();
                    sample.stop(
                        Timer.builder("rsocket.interactions.duration")
                            .description("RSocket interaction duration")
                            .publishPercentileHistogram()
                            .tag("route", route)
                            .tag("interaction", interaction)
                            .tag("outcome", outcome(signal))
                            .register(registry)
                    );
                });
        });
    }

    private void recordError(
            String route,
            String interaction,
            Throwable error) {

        registry.counter(
            "rsocket.interactions.errors",
            "route", route,
            "interaction", interaction,
            "error", classify(error)
        ).increment();
    }

    private String outcome(SignalType signal) {
        if (signal == SignalType.ON_COMPLETE) {
            return "completed";
        }
        if (signal == SignalType.ON_ERROR) {
            return "error";
        }
        if (signal == SignalType.CANCEL) {
            return "cancelled";
        }
        return "other";
    }

    private String classify(Throwable error) {
        if (error instanceof java.util.concurrent.TimeoutException) {
            return "timeout";
        }
        return "application";
    }
}
~~~

You can simplify this by pre-creating and caching Timers per route/interaction if the route list is fixed. In the example, the builder is registered inline to illustrate tags and histograms; in production code, centralize meter configuration and avoid inconsistent meter settings across calls.

Inject the metrics component into the controller via constructor, then wrap the returned publisher:

~~~java
@Controller
class InventoryController {

    private final InventoryService inventoryService;
    private final RSocketInteractionMetrics metrics;

    InventoryController(
            InventoryService inventoryService,
            RSocketInteractionMetrics metrics) {
        this.inventoryService = inventoryService;
        this.metrics = metrics;
    }

    @MessageMapping("inventory.lookup")
    Mono<InventoryView> lookup(InventoryRequest request) {
        return metrics.observeMono(
            "inventory.lookup",
            "request_response",
            inventoryService.find(request.sku())
        );
    }
}
~~~

Here the Timer measures from when the handler publisher is subscribed to until the terminal signal. It includes wait time inside reactive operators within the publisher, but excludes WebSocket/TCP handshake time or client wait time before sending the request. If end-to-end latency is required, instrument the client as well or use distributed tracing.

## Tracking Request-Stream and Request-Channel

For streams, time to first payload and total stream duration are two distinct measurements.

Example Flux wrapper measuring active interactions and duration until terminal signal:

~~~java
<T> Flux<T> observeFlux(
        String route,
        String interaction,
        Flux<T> source) {

    return Flux.defer(() -> {
        Timer.Sample sample = Timer.start(registry);
        activeInteractions.incrementAndGet();

        registry.counter(
            "rsocket.interactions.started",
            "route", route,
            "interaction", interaction
        ).increment();

        return source
            .doOnNext(value ->
                registry.counter(
                    "rsocket.payloads.out",
                    "route", route,
                    "interaction", interaction
                ).increment()
            )
            .doOnError(error -> recordError(route, interaction, error))
            .doFinally(signal -> {
                activeInteractions.decrementAndGet();

                sample.stop(
                    Timer.builder("rsocket.interactions.duration")
                        .tag("route", route)
                        .tag("interaction", interaction)
                        .tag("outcome", outcome(signal))
                        .register(registry)
                );
            });
    });
}
~~~

In the example, `payloads.out` counts items emitted by the publisher at the instrumented boundary. If you want to measure inbound payloads, place a counter on the receiving side accordingly. The item count at the handler does not necessarily equal the wire frame count because fragmentation, metadata, and control frames can change the number of frames.

To measure time-to-first-item, start a Timer.Sample on subscribe and stop it on the first `doOnNext`. For a Flux that completes empty or errors before the first element, record a separate outcome such as `empty` or `error_before_first`; do not leave the sample dangling. A stream can emit many items, so record time-to-first-item only once per subscription.

Request-channel requires observing both directions:

- Number of commands the client sends to the server.
- Number of events the server emits back to the client.
- Per-command processing duration if needed.
- Total channel lifetime.
- Number of active channels and cancelled channels.

Do not measure only responses to infer how many requests were processed. A request-channel may receive commands without emitting a response for each command, depending on the business contract.

## Counting Active Streams Accurately

To count active interactions at the handler layer, increment the counter when the publisher is subscribed to and decrement it in `doFinally`. `doFinally` runs on complete, error, or cancel, making it the right place to reclaim the count.

Key points:

- Wrap the publisher with `Mono.defer` or `Flux.defer` so each subscription has its own increment/decrement pair.
- Do not increment when merely creating the publisher; the publisher might never be subscribed to.
- Do not decrement only in `doOnComplete`, because errors and cancellations must also decrement.
- Do not rely on `doOnTerminate` alone to handle cancellations.
- If a retry creates a new subscription, each subscription is a new lifecycle and must be counted consistently.
- Keep the Gauge's state object alive for the lifetime of the bean/application context.

The `rsocket.interactions.active` metric in the example represents active publishers at the handler boundary. It is not the protocol-level stream count across the entire transport. If you need to count streams at the RSocket layer, instrument the responder/requester interceptor or the corresponding protocol API of your RSocket Java version.

Connection count must also be measured separately from the connection lifecycle. Do not add active streams to connection counts, as the two quantities have different units.

## Tracking Traffic and Payload Size

You can use a Counter for payload counts and a DistributionSummary for encoded payload sizes:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;

DistributionSummary payloadSize = DistributionSummary
    .builder("rsocket.payload.size")
    .baseUnit("bytes")
    .description("Payload size at the application boundary")
    .tag("direction", "out")
    .register(registry);

Counter payloadsOut = registry.counter(
    "rsocket.payloads.out",
    "route", "inventory.lookup"
);

void recordEncodedPayload(byte[] encoded) {
    payloadsOut.increment();
    payloadSize.record(encoded.length);
}
~~~

`encoded.length` here represents the encoded Data byte count as shown in the example. If you need wire bytes, measure at the transport/protocol layer and include frame headers, metadata, fragmentation, and control frames. Do not call Java object size or pre-serialization string length wire bytes.

Useful traffic metrics:

| Metric | Unit | Purpose |
|---|---|---|
| Request started | request/second | Rate of new interactions |
| Payload count | payload/second | Event/message rate |
| Payload size | bytes | Data size distribution |
| Wire bytes in/out | bytes/second | Actual bandwidth |
| Frame count by type | frames/second | Understanding protocol load |
| Rejected requests | requests/second | Detecting quotas or saturation |

If protocol-level instrumentation is unavailable, name the metric accurately for the measurement boundary, e.g., `application_payload_bytes`, rather than `network_bytes`.

## Classifying Errors and Calculating Error Rate

A useful error metric needs route, interaction model, and an error category from a finite value set:

~~~java
registry.counter(
    "rsocket.interactions.errors",
    "route", "inventory.lookup",
    "interaction", "request_response",
    "error", "timeout"
).increment();
~~~

Recommended error categories:

| Category | Examples |
|---|---|
| `transport` | Connection reset, WebSocket closed |
| `setup` | Rejected SETUP, mismatched MIME type |
| `decode` | JSON or metadata cannot be decoded |
| `timeout` | Wait time expired |
| `application` | Exception in business service |
| `resource_limit` | Payload too large, quota or queue full |

Do not put free-form exception messages into tags. Messages often contain variable data and can explode the number of time series. Classify into fixed categories and keep stack traces and error details in logs.

Error rate:

```text
error rate = interactions ending in error / total finished interactions
```

Calculate over the same time window and the same route/interaction scope. You can track cancellation rate separately; do not automatically lump cancellations into application errors if cancellation is normal subscriber behavior.

## Avoiding Cardinality Explosion

Metric tags are used to group time series. If a tag has unbounded values, the backend must store and process too many series.

Tags are generally safe when values come from a finite set:

- `route`: routes registered in the application.
- `interaction`: request_response, fire_and_forget, request_stream, request_channel.
- `transport`: tcp, websocket.
- `outcome`: completed, error, cancelled.
- `error`: fixed error category.
- `service` or `region`: managed set of values.

Do not use the following values as metric tags:

- Stream ID or connection ID.
- Request ID, correlation ID, or trace ID.
- Arbitrary user ID, email, or tenant ID.
- Parameterized URL/path or user-supplied route.
- Exception messages or payload contents.

High-cardinality values remain valuable in traces and logs. Use a trace ID to locate a specific request, and use metrics by route/interaction to understand overall trends.

## RSocket Operational Dashboard

A dashboard should answer questions in order:

1. Is the service receiving requests?
2. Are request and payload rates rising or falling?
3. Are p95/p99 latencies exceeding SLA?
4. On which route or interaction is the error rate rising?
5. Are active streams increasing abnormally?
6. Do connection count, queue depth, CPU, heap, direct memory, and event-loops show signs of saturation?

Suggested layout:

| Panel | Content |
|---|---|
| Traffic | Requests/s, payloads/s, bytes/s by direction |
| Latency | p50/p95/p99 request-response, time-to-first-item, stream duration |
| Errors | Error rate by route and error category; cancellations separately |
| Active | Active interactions, active connections, stream duration |
| Saturation | Queue depth, CPU, heap/direct memory, GC pause, thread/event-loop |
| Dependency | Latency and errors of databases/services called by handlers |

Do not plot only a single line for active streams. Place it alongside traffic, latency, and error rate to tell whether stream growth comes from valid load or from streams being held open too long.

## Alerting on Behavior, Not Just Absolute Thresholds

Commonly used alerts:

- p95 request-response latency continuously exceeding SLA over a time window.
- Error rate exceeding a threshold with sufficient request volume to avoid alerting on tiny samples.
- Active streams steadily increasing while request rate drops or stream duration rises.
- Sudden spike in connection resets or SETUP failures.
- Queue depth or pending requests continuously increasing.
- Direct memory, heap, or GC pauses approaching operational limits.
- Zero traffic outside maintenance windows for a service expected to receive continuous requests.

Illustrative PromQL expressions:

~~~promql
sum(rate(rsocket_interactions_started_total[5m]))
~~~

Computes the rate of started requests across the service.

~~~promql
sum(rate(rsocket_interactions_errors_total[5m]))
/
sum(rate(rsocket_interactions_duration_seconds_count[5m]))
~~~

Estimates the error rate over interactions finished in the same time interval. Actual metric names depend on the registry and backend naming conventions; verify `/actuator/prometheus` before putting expressions into alerts.

With duration histograms, p95 can be calculated from buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(rsocket_interactions_duration_seconds_bucket[5m])
  )
)
~~~

Use histogram queries only when the timer publishes histogram buckets and the backend receives the corresponding series.

## Combining Metrics, Logs, and Distributed Tracing

The three telemetry types answer three different questions:

| Telemetry | Question | Example |
|---|---|---|
| Metric | How frequently is the problem occurring? | p99 latency rising on route inventory.lookup |
| Log | What happened during a specific execution? | Timeout while calling inventory database |
| Trace | Which service/span spent the time? | 20 ms in gateway, 900 ms in database |

Micrometer Observation can generate both metrics and spans from the same instrumentation when ObservationRegistry is configured with the appropriate handlers. When instrumenting code, record errors and stop the Observation along the proper lifecycle; only low-cardinality keys are used as meter tags.

Example Observation wrapping a business operation:

~~~java
import io.micrometer.observation.ObservationRegistry;
import reactor.core.observability.micrometer.Micrometer;
import reactor.core.publisher.Mono;

Mono<InventoryView> find(
        String sku,
        ObservationRegistry observationRegistry) {

    return inventoryRepository.find(sku)
        .name("rsocket.inventory.lookup")
        .tap(Micrometer.observation(observationRegistry));
}
~~~

The example uses the `reactor-core-micrometer` module compatible with the running Reactor version. The `tap` operator attaches the Observation to the publisher's subscription lifecycle, so duration is recorded until the sequence completes, errors, or cancels. Observation handlers can emit metrics, spans, or both. Calling only `Observation.observe(() -> publisher)` may only time the creation of the publisher rather than its completion.

Do not make trace ID a metric tag. Trace backends already provide lookup by trace ID.

## Monitoring RSocket and Downstream Dependencies

A handler can respond slowly because of a database, cache, another service, or a queue rather than RSocket transport. Instrument dependency boundaries:

- Connection pool wait time.
- Database query latency and timeouts.
- Outbound RSocket latency to target services.
- Queue depth and consumer lag.
- Retry counts and circuit breaker open events.
- Serialization/deserialization time when payloads are large.

For example, if handler p99 rises alongside database p99, the issue may lie in storage. If the database is steady while active streams and queue depth climb, check demand, cancellation, and downstream consumers.

## Testing Instrumentation

Do not just check that the metrics endpoint exists. Verify lifecycles and values:

1. A successful request-response increments request count and records a Timer.
2. A failed request increments the error counter with a fixed error category.
3. A cancelled request decrements the active gauge and records a cancelled outcome.
4. An active Flux increments the active gauge.
5. Flux complete/error/cancel all return the active gauge to its initial value.
6. Two subscriptions sharing one publisher are counted as two independent lifecycles if the source allows it.
7. Request-stream records time-to-first-item once and stream duration upon termination.
8. Payload size is measured after serialization if the metric represents encoded bytes.
9. Tags use only finite value sets.
10. Metric export works through the registry backend in a test environment.

Use `SimpleMeterRegistry` in unit tests to check Counters, Timers, and Gauges. With Prometheus or a real backend, write integration tests to verify meter names and buckets are exported properly.

## System Observability Checklist

Before deploying RSocket to production, verify:

1. Are there separate metrics for connections and active streams?
2. Is request-response latency measured at a clear boundary?
3. Does request-stream have both time-to-first-item and stream duration?
4. Do traffic counts distinguish requests, payloads, and wire frames?
5. Is payload size measured before or after serialization?
6. Are errors categorized and cancellations tracked separately?
7. Does the active gauge decrement on complete, error, and cancel?
8. Do route/interaction tags have bounded cardinality?
9. Does the dashboard include traffic, latency, errors, active counts, and saturation?
10. Are alerts based on rates/percentiles with sufficient sample sizes?
11. Do logs and traces carry correlation context to investigate individual requests?
12. Is instrumentation tested under error, timeout, and cancel scenarios?

Latency, traffic, errors, and active streams form the core view of RSocket health. Use Timers for durations, Counters for events, Gauges for current state, and clearly distinguish application-layer metrics from protocol metrics. Combined with logs, traces, and JVM metrics, operations teams can spot slow routes, rising errors, long-held streams, and backend bottlenecks before impact spreads.

## References

- [Spring Boot Reference: Metrics and Micrometer](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot Reference: Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Framework Reference: Observability support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Micrometer Reference: Observation components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Reference: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer Reference: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer Reference: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Reactor Reference: Micrometer metrics and Observation](https://projectreactor.io/docs/core/release/reference/metrics.html)
- [RSocket Java repository and rsocket-micrometer module](https://github.com/rsocket/rsocket-java)
